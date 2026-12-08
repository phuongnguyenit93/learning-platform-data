# Distinct Element Estimation with HyperLogLog

**Topic:** Computer Science Algorithms · Online and Streaming

## 1. The Distinct Counting Problem in Data Streams

A service receives millions of events per minute: users opening an app, devices sending messages, visiting IP addresses, or viewed product IDs. A single key can appear many times. A frequent question is:

> Over a time period, **how many distinct keys** appeared?

Let the stream be \(x_1,x_2,\ldots,x_N\); the true number of distinct elements is:

\[
D=\left|\{x_1,x_2,\ldots,x_N\}\right|.
\]

If the stream is `A,A,B,A,C,B`, there are N=6 events yet **D=3** distinct values. This is **COUNT DISTINCT**, not total event counting.

The direct `HashSet` approach:
- For each key, insert into a `Set`.
- At the end, return `Set.size()`.
- Completely exact if key identification and equality are right.
- Memory grows with distinct key count D and key/metadata sizes.

When D reaches tens or hundreds of millions, holding all keys may not fit in process RAM, especially when tracking thousands of groups simultaneously.

**HyperLogLog (HLL)** is a probabilistic **sketch** data structure: instead of storing individual keys, it updates a small array of registers and estimates D from bit patterns of a hash function. HLL is especially useful when:
- Data arrives **continuously** and storing full key history is undesired.
- Multiple shards/partitions must **merge statistics**.
- **Statistical error** is acceptable instead of requiring exact counts.
- Memory must stay nearly fixed by **chosen accuracy**, rather than growing linearly with D.

HLL **does not return a key set** and does not produce exact answers on every stream. It estimates the count of distinct elements.

## 2. Comparing Approaches

| Approach | Result | Typical memory | Characteristics |
|---|---|---|---|
| `HashSet` of all keys | **Exact** | O(D) items plus key storage | Can enumerate, check membership |
| Sort + deduplicate | **Exact** | Depends on data / external sort | Requires storing or re-reading stream |
| Direct bitmap | Exact if small finite key domain and collision-free mapping | O(U) bits for domain U | Great when IDs lie in a small known integer range |
| Bloom filter | Membership estimate, has false positives | Per filter size/design | Not a direct distinct counter |
| Linear Counting | **Estimate** | m bits | Useful when many empty bits remain; saturates at high load |
| HyperLogLog | **Estimate** | m registers, m=2^p | Huge streams, mergeable, relative standard error ~1.04/√m |

A system can use a `Set` when D is small and switch to HLL when exact storage becomes impractical. However, switching, merging results, and reporting error require explicit definition; one cannot simply sum counts from groups sharing overlapping keys.

## 3. Probabilistic Idea: Leading Zero Bits

Suppose a good hash function maps each key to a sufficiently long bit string whose bits are nearly uniformly distributed. Reading left to right, the probability a string starts with:
- At least 1 zero bit is roughly 1/2.
- At least 2 zero bits is roughly 1/4.
- At least 3 zero bits is roughly 1/8.
- At least k zero bits is roughly \(2^{-k}\).

A hash string with many consecutive leading zeros is **rare**. Observing a string with 10 leading zeros suggests far more distinct trials occurred than when the maximum is only 1–2 leading zeros.

Let \(\rho(w)\) be the **1-based position of the first 1 bit** in bit string w. If w starts with k zero bits followed by a 1, then \(\rho(w)=k+1\).

~~~text
w = 1........   => rho(w) = 1
w = 01.......   => rho(w) = 2
w = 0001.....   => rho(w) = 4
~~~

If the remaining q bits are all zero, define \(\rho(w)=q+1\).

**Note:** `2^rho` alone is a very rough intuition; using just the maximum over a single hash stream has **huge variance**. HLL stabilizes estimates by splitting samples into many buckets and combining them with a bias-corrected estimator.

### 3.1. Why Must Keys Be Hashed?

If keys are sequential integers or strings with repeated prefixes, raw bits lack random distribution. Using raw key bits directly for rho causes severe bias.

The hash must be:
- **Deterministic:** same key and hash config always produce the same 64 bits.
- **Well-dispersed:** bits used for bucket index and rho are nearly uniform.
- **Consistent:** every partition uses the same key normalization, encoding, hash algorithm, and seed.

A poor hash function violates the statistical assumptions even when the HLL formulas are coded accurately.

## 4. Register Architecture of HyperLogLog

Choose **precision** p, giving register count:

\[
\boxed{m=2^p}.
\]

For each key:
1. Convert the key to normalized bytes, e.g., UTF-8.
2. Compute a 64-bit hash \(h(x)\).
3. Take the **high p bits** of the hash as register index \(j\in[0,m-1]\).
4. Use the **remaining q=64−p bits** to compute \(\rho(w)\).
5. Update:

\[
\boxed{M[j]\leftarrow\max(M[j],\rho(w))}.
\]

Initialize all M[j]=0.

**Meaning:** each register stores the largest first-1-bit position ever observed among hashes landing in bucket j. Neither keys, full hashes, nor occurrence counts are stored.

### 4.1. Example p=4 on a 64-Bit Hash

With p=4, there are m=16 registers and q=60 remaining bits.

Suppose the high bits of a hash look like:

~~~text
0101 | 0001........................................................
^^^^   ^^^^
index  suffix starts with 0001...
~~~

- Prefix `0101₂` gives bucket index **5**.
- Suffix begins with **three 0 bits then a 1**, so rho=4.
- Update `M[5]=max(M[5],4)`.

If the same key repeats, hash, bucket, and rho stay identical, so M[5] does not change. If another key lands in bucket 5 with rho=2, M[5] remains 4; if rho=7, M[5] rises to 7.

### 4.2. Capping rho When the Suffix Is All Zeros

With a 64-bit hash and p bucket bits, the suffix has only q=64−p bits. When the suffix is all zeros, **rho=q+1**. Without capping, counting leading zeros across the full shifted word could return too large a value due to the p low zero bits introduced by shifting.

The Java code uses:

~~~text
shifted = hash << p
rank = min(numberOfLeadingZeros(shifted) + 1, 65 - p)
~~~

With p=10, q=54, maximum rank is **55**. With p=14, maximum rank is **51**. Rank fits in one byte whenever p is chosen appropriately.

### 4.3. Three Update Invariants

Because it uses `max`:
- **Repeated same key:** never alters registers — *idempotent*.
- **Reordering events:** produces identical registers — *order independent*.
- **Adding keys:** registers never decrease — *register monotonicity*.

However, the **estimate is an approximate floating-point number** computed from all registers and a correction rule; never treat it as an integer counter stepping by exactly 1 per new key.

## 5. Estimating Cardinality: The Raw Estimator

After reading a stream, given m registers M[0..m−1], HLL computes:

\[
Z=\left(\sum_{j=0}^{m-1}2^{-M[j]}\right)^{-1}.
\]

The raw estimate is:

\[
\boxed{E_{\rm raw}=\alpha_m\,m^2\,Z
=\frac{\alpha_m\,m^2}{\sum_j 2^{-M[j]}}}.
\]

\(\alpha_m\) is a bias-correction constant depending on register count:

\[
\alpha_m=
\begin{cases}
0.673,&m=16,\\
0.697,&m=32,\\
0.709,&m=64,\\
0.7213/(1+1.079/m),&m\ge128.
\end{cases}
\]

This formula combines registers via a **normalized harmonic mean**, curbing fluctuations compared to relying on a single overall maximum rho.

**Intuition:** when registers hold larger ranks, more terms \(2^{-M[j]}\) shrink, the denominator drops, and the estimate grows. Splitting the stream into m buckets yields many roughly independent observations under good hashing.

### 5.1. Why Not Just Take the Global Max Rank?

Suppose one hash happens to have a long all-zero suffix. Using a single global maximum would swing the estimate wildly. HLL keeps many registers, each tracking an extreme value of a substream, and combines them. Statistically, this stabilizes extreme-value measurements.

Yet HLL is **not an exact deterministic algorithm**. Any specific stream can still receive an estimate above or below true D.

## 6. Small-Cardinality Correction via Linear Counting

When no elements have arrived, all M[j]=0, so the denominator sum is m. The raw estimator gives roughly \(0.7m\), **not 0**. Hence the raw estimator cannot be used unaltered at very small cardinalities.

Let:

\[
V=\#\{j:M[j]=0\},
\]

the number of registers **never updated**.

When the raw estimate is small—specifically under the classic rule:

\[
E_{\rm raw}\le\frac52m
\quad\text{and}\quad V>0,
\]

apply Linear Counting:

\[
\boxed{E_{\rm small}=m\ln(m/V)}.
\]

If V=m (all buckets empty):

\[
m\ln(m/m)=m\ln1=0.
\]

If V=0, do not divide by 0 or take `log(+Infinity)`; fall back to the raw estimate.

### 6.1. Why Does the Formula Have a Logarithm?

Suppose D distinct key hashes spread roughly uniformly across m buckets. The probability a bucket stays empty is near:

\[
(1-1/m)^D\approx e^{-D/m}.
\]

Thus the expected count of empty buckets is roughly:

\[
V\approx me^{-D/m}.
\]

Solving for D yields:

\[
D\approx m\ln(m/V).
\]

This is a **probabilistic estimate**, not an exact identity for any specific stream.

### 6.2. Scope of the Correction Rule

The threshold \(5m/2\) is the mode-switching rule of **classic HLL**, based on analysis and experiments. Modern libraries like **HyperLogLog++** use different empirical bias-correction tables and sparse representations. Do not claim this threshold is the sole standard across all HLL variants.

In the demo program, when `Eraw≤2.5m` and `V>0`, Linear Counting is used; otherwise `Eraw` is returned. The code does **not** implement full HLL++, has no bias-correction lookup tables, and has no sparse encoding.

## 7. Relative Error, Precision, and Memory

Under near-ideal hashing and cardinalities in the operating regime, classic HLL has **relative standard error (RSE)** approximately:

\[
\boxed{\operatorname{RSE}\approx\frac{1.04}{\sqrt m}
=\frac{1.04}{\sqrt{2^p}}}.
\]

**RSE is a relative standard deviation**, not a promise that every estimate lies within ±RSE. A single run can deviate further; tail probabilities and bias require separate analysis.

| Precision p | Registers m | Demo `byte[]` memory | Approx theoretical RSE |
|---:|---:|---:|---:|
| 4 | 16 | 16 bytes | 26.00% |
| 8 | 256 | 256 bytes | 6.50% |
| 10 | 1,024 | 1,024 bytes | 3.25% |
| 12 | 4,096 | 4,096 bytes | 1.625% |
| 14 | 16,384 | 16,384 bytes | 0.8125% |
| 16 | 65,536 | 65,536 bytes | 0.40625% |

Memory listed in the `byte[]` column is **register array payload only**, excluding array/object headers, seed, temporary objects, and JVM overhead.

With **packed 6-bit registers**, m=16,384 needs `16,384×6/8=12,288` bytes ≈ 12 KiB, compared to **16 KiB** for a simple `byte[]`. HLL++ implementations can save substantially more at low cardinalities via sparse representation.

### 7.1. Trading RAM for Accuracy

To cut standard error **in half**:

\[
\frac{1.04}{\sqrt{4m}}=\frac12\frac{1.04}{\sqrt m}.
\]

Requires **quadrupling** register count, i.e., increasing p by **2**. HLL fits well when many streams each need their own counter and per-counter RAM budgets must stay controlled.

For instance, p=10 gives RSE≈3.25% and m=1024. Moving to p=12 increases registers from 1024 to 4096, cutting RSE to ≈1.625%.

### 7.2. Never Invent Absolute Confidence Intervals

Saying "RSE is 3.25%, so the result is guaranteed within 3.25%" is **wrong**. RSE characterizes dispersion in a probabilistic model, not a deterministic worst-case error bound.

If a system needs formal confidence intervals, state distribution/bias assumptions, estimator version, cardinality regime, hash quality, and confidence level. Taking 2×RSE as a "95% confidence interval" does not automatically carry a valid proof in every setting.

## 8. Merging Multiple Streams: Register-Wise Max

This is a major advantage of HLL in **distributed stream processing**.

Suppose stream A has sketch M_A and stream B has sketch M_B. To estimate the distinct count of **union A∪B**, form:

\[
\boxed{M_{A\cup B}[j]=\max(M_A[j],M_B[j])}.
\]

Because single-key updates also use `max`, the merged sketch has registers **identical to** feeding all keys of A and B into one single sketch with **the same hash**.

### 8.1. Algebraic Properties

Because merging is register-wise `max`:

- **Commutative:** `merge(A,B)` and `merge(B,A)` yield identical registers.
- **Associative:** `merge(merge(A,B),C)` equals `merge(A,merge(B,C))`.
- **Idempotent:** `merge(A,A)=A`.
- **Duplicate-tolerant:** a key appearing in both A and B is not "double-counted" at the sketch level.

These properties suit HLL for:
- Merging Kafka partitions over time.
- Aggregating workers into an aggregator.
- Unifying distinct users across multiple servers.
- Retries / at-least-once delivery without corrupting registers.

**Crucial:** these properties hold only when sketches are **compatible**: same p, same hash width and algorithm, same seed/salt, and same key representation/normalization.

### 8.2. Why Not Add Estimates of A and B?

If A has 1,000 users, B has 1,000 users, and 500 overlap, the true union has:

\[
|A\cup B|=1000+1000-500=1500.
\]

Adding A's and B's cardinality estimates gives near 2,000, double-counting overlaps. The right way to estimate a union with HLL is **merge registers first, estimate once**.

After merging, the estimate still carries statistical error, so it need not return exact 1500.

### 8.3. Mergeability Does Not Imply Subtractability

There is no simple "inverse max" to remove one partition's keys cleanly from a merged sketch. Each register retains only the max rho; it does not know which source produced that max or how many other keys hit that rank.

Hence:
- Standard HLL **does not support exact deletion** of an added key.
- You cannot compute `HLL(A∪B)−HLL(B)` via register subtraction to get `HLL(A\B)`.
- Estimating intersection via inclusion–exclusion:

\[
|A\cap B|\approx\hat D_A+\hat D_B-\hat D_{A\cup B}
\]

can be **very noisy**, especially when the intersection is small relative to the union; the estimate can even go negative due to estimation variance.

For sharper intersection/Jaccard estimates, consider sketches designed for those set operations, such as MinHash/KMV depending on requirements.

## 9. Time-Window Problems (Sliding Windows)

An HLL accumulating from startup **cannot automatically forget** old keys. If you need distinct users in the last 1 hour:
- One continuous HLL from the start of the day will not drop pre-window keys.
- Individual hashes cannot easily be deleted from HLL.
- Data can be split into **time buckets**, each with its own sketch.
- On query, merge sketches covering the window.
- When a bucket expires, drop **the whole bucket**, rather than subtracting keys.

This has bucket-level granularity: a window misaligned with bucket boundaries may include extra data outside the target span or drop boundary-bucket data. Exact time-window semantics require boundary handling, suitable bucket granularity, or dedicated sliding-window structures.

Sketch memory scales with time-bucket count times group count. HLL has small memory per sketch yet is **not free** when multiplied across millions of groups.

### 9.1. Event-Time vs. Processing-Time

In distributed streaming:
- **Event time:** when the event actually occurred.
- **Processing time:** when the system processes it.

Late events may belong to an already "closed" bucket. Define watermarks, allowed lateness, update policies, and emission times. HLL solves the distinct sketch, not time-window grouping by itself.

## 10. Choosing Hashing, Identity, and Compatibility

### 10.1. What Defines the Same "User" Key?

HLL counts **hashes of input keys**. If a system has:
- numeric vs. string `userId`,
- composed vs. decomposed Unicode,
- uppercase vs. lowercase,
- tenant prefixes,
- normalized vs. unnormalized emails,

then decide explicitly whether they share one identity. If two services normalize differently, merging sketches yields uninterpretable results.

For example, the same account having ID `"User-17"` in service A and `"user-17"` in service B: if business rules treat them as one user yet systems hash them differently, HLL **estimates two distinct keys** instead of one user.

### 10.2. Hash Collisions and Saturation

A 64-bit hash has a finite range. Two distinct keys **can collide to the same hash**. HLL cannot separate colliding keys; probabilistic formulas assume good dispersion and key counts far below hash-space saturation.

At cardinalities huge relative to 2^64, collisions and **saturation** skew estimates. Classic 32-bit HLL used a large-range correction near hash-space limits. This demo uses a 64-bit hash and **implements no large-range correction**, so accuracy is not promised at extreme scales.

### 10.3. Demo Hash vs. Production Hash

The Java code uses **64-bit FNV-1a** over UTF-8 followed by a MurmurHash3-style `fmix64` avalanche with a 64-bit seed:
- Pros: concise, zero external dependencies, reproducible across JVMs.
- Cons: **not proved** to yield ideal independent uniform bits, unsafe against an adversary knowing the seed, and not cryptographic.
- Suited for **illustration and exercises**, not an automatic production HLL recommendation in adversarial settings.

In production, consider vetted sketch libraries, distribution-tested 64/128-bit hashes, explicit versioning, and merge protocols. Changing hash/seed mid-stream makes old and new sketches **unsafe to merge**.

## 11. Time and Space Complexity

With m=2^p registers and a key of k UTF-8 bytes:

| Operation | Cost | Notes |
|---|---|---|
| Hash key | O(k) | Depends on key byte length |
| Add a precomputed hash | O(1) | One bucket, one max |
| Add a String | O(k) | Hash + one register update |
| Estimate whole sketch | O(m) | Scans all m registers |
| Merge two sketches | O(m) | Elementwise max |
| Copy a sketch | O(m) | Copies register array |
| Register memory | O(m) | Independent of event count and D |
| Retrieve all keys | Unsupported | HLL does not store raw keys |

Exact distinct counting with `HashSet` needs O(D) entries plus key storage. HLL trades exactness for O(m) registers.

**Note:** if a system calls `estimate` **after every event**, each query scans O(m), turning total time into O(Nm) even though `add` after hashing is O(1). Usually cache estimates and recompute periodically or on demand.

### 11.1. Choosing p from an SLA

For a target relative standard error around r, estimate:

\[
m\approx(1.04/r)^2.
\]

Then pick p so \(m=2^p\) is large enough, factoring in total RAM across all sketches, low-cardinality accuracy, and bias corrections.

For example, targeting ~1% RSE needs roughly m≈10,816 registers; picking m=16,384 (p=14) yields theoretical RSE≈0.8125%.

This formula is for **statistical accuracy planning**, not an absolute error guarantee on every single run.

## 12. Complete Java 17: Basic HLL with Merge

Save file **HyperLogLogDemo.java**. This program is an **educational HLL implementation**, not a production-optimized HLL++ library.

Features:
- Select precision p from 4 to 16, m=2^p registers.
- Hash UTF-8 `String` deterministically into a seeded 64-bit `long`.
- High p bits select bucket; rank comes from remaining 64−p bits, capped at q+1.
- Update register via `max`.
- Compute raw estimate, `alpha_m`, and Linear Counting when `Eraw≤2.5m` and zero registers remain.
- Merge two sketches with matching p and seed, copy sketches, check register equality.
- Demonstrate empty/duplicates/order, two overlapping streams, union, and rejection on incompatible merge.
- Uses `HashSet` as an **exact oracle on small data**; production does not retain a `HashSet`.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

public final class HyperLogLogDemo {
    private HyperLogLogDemo() {
    }

    private static final long SEED = 0x1234ABCD5678EF90L;

    public static final class HyperLogLog {
        private static final long FNV_OFFSET =
                0xcbf29ce484222325L;
        private static final long FNV_PRIME =
                0x100000001b3L;
        private static final long MIX1 =
                0xff51afd7ed558ccdL;
        private static final long MIX2 =
                0xc4ceb9fe1a85ec53L;

        private final int precision;
        private final int m;
        private final long seed;
        private final byte[] registers;

        public HyperLogLog(int precision, long seed) {
            if (precision < 4 || precision > 16) {
                throw new IllegalArgumentException(
                        "precision must be in [4, 16]");
            }
            this.precision = precision;
            this.m = 1 << precision;
            this.seed = seed;
            this.registers = new byte[m];
        }

        public int registerCount() {
            return m;
        }

        public int registerBytes() {
            return registers.length;
        }

        public double relativeStandardError() {
            return 1.04 / Math.sqrt(m);
        }

        private static long mix64(long x) {
            x ^= x >>> 33;
            x *= MIX1;
            x ^= x >>> 33;
            x *= MIX2;
            x ^= x >>> 33;
            return x;
        }

        // FNV-1a over UTF-8 followed by avalanche; illustrative,
        // NOT an ideal or cryptographic hash guarantee.
        private long hash(String value) {
            Objects.requireNonNull(value, "value");
            long h = FNV_OFFSET ^ seed;

            for (byte b : value.getBytes(
                    StandardCharsets.UTF_8)) {
                h ^= (b & 0xffL);
                h *= FNV_PRIME;
            }
            return mix64(h);
        }

        public void add(String value) {
            long h = hash(value);
            int index = (int) (h >>> (64 - precision));

            // Drop p prefix bits; 64-p suffix bits
            // are shifted to the top of the word.
            long shifted = h << precision;
            int rank = Math.min(
                    Long.numberOfLeadingZeros(shifted) + 1,
                    65 - precision);

            if (rank > (registers[index] & 0xff)) {
                registers[index] = (byte) rank;
            }
        }

        public int zeroRegisters() {
            int zeros = 0;
            for (byte register : registers) {
                if (register == 0) {
                    zeros++;
                }
            }
            return zeros;
        }

        private double alpha() {
            return switch (m) {
                case 16 -> 0.673;
                case 32 -> 0.697;
                case 64 -> 0.709;
                default -> 0.7213 / (1.0 + 1.079 / m);
            };
        }

        public double estimate() {
            double inverseSum = 0.0;
            int zeros = 0;

            for (byte register : registers) {
                int rank = register & 0xff;
                inverseSum += Math.scalb(1.0, -rank);
                if (rank == 0) {
                    zeros++;
                }
            }

            double raw = alpha() * m * (double) m
                    / inverseSum;

            if (raw <= 2.5 * m && zeros > 0) {
                return m * Math.log(
                        (double) m / zeros);
            }
            return raw;
        }

        public HyperLogLog copy() {
            HyperLogLog result =
                    new HyperLogLog(precision, seed);
            System.arraycopy(registers, 0,
                    result.registers, 0, m);
            return result;
        }

        public void mergeFrom(HyperLogLog other) {
            Objects.requireNonNull(other, "other");

            if (precision != other.precision
                    || seed != other.seed) {
                throw new IllegalArgumentException(
                        "Incompatible HLL precision or seed");
            }

            for (int i = 0; i < m; i++) {
                if ((registers[i] & 0xff)
                        < (other.registers[i] & 0xff)) {
                    registers[i] = other.registers[i];
                }
            }
        }

        public boolean sameRegisters(HyperLogLog other) {
            return other != null
                    && precision == other.precision
                    && seed == other.seed
                    && Arrays.equals(
                        registers, other.registers);
        }
    }

    private static String twoDecimals(double value) {
        return String.format(
                Locale.ROOT, "%.2f", value);
    }

    private static void require(boolean condition, String msg) {
        if (!condition) {
            throw new AssertionError(msg);
        }
    }

    public static void main(String[] args) {
        HyperLogLog empty = new HyperLogLog(10, SEED);
        System.out.println("Empty estimate: "
                + twoDecimals(empty.estimate()));
        System.out.println("Register count: "
                + empty.registerCount());
        System.out.println("Raw register bytes: "
                + empty.registerBytes());
        System.out.println("Theoretical RSE: "
                + twoDecimals(
                    100.0 * empty.relativeStandardError())
                + "%");

        String[] sample = {
            "alpha", "beta", "alpha",
            "gamma", "delta", "gamma"
        };
        HyperLogLog small = new HyperLogLog(10, SEED);
        for (String value : sample) {
            small.add(value);
        }

        Set<String> smallExact =
                new HashSet<>(Arrays.asList(sample));
        System.out.println("Small exact distinct: "
                + smallExact.size());
        System.out.println("Small estimate: "
                + twoDecimals(small.estimate()));
        System.out.println("Small zero registers: "
                + small.zeroRegisters());

        HyperLogLog beforeDuplicates = small.copy();
        small.add("alpha");
        small.add("gamma");
        small.add("alpha");
        System.out.println("Duplicates unchanged: "
                + small.sameRegisters(beforeDuplicates));

        HyperLogLog backwards =
                new HyperLogLog(10, SEED);
        for (int i = sample.length - 1; i >= 0; i--) {
            backwards.add(sample[i]);
        }
        System.out.println("Order independent: "
                + small.sameRegisters(backwards));

        HyperLogLog left = new HyperLogLog(10, SEED);
        HyperLogLog right = new HyperLogLog(10, SEED);
        Set<String> exactA = new HashSet<>();
        Set<String> exactB = new HashSet<>();
        Set<String> exactUnion = new HashSet<>();

        for (int i = 0; i < 1000; i++) {
            String id = "user-" + i;
            left.add(id);
            exactA.add(id);
            exactUnion.add(id);
        }

        for (int i = 500; i < 1500; i++) {
            String id = "user-" + i;
            right.add(id);
            exactB.add(id);
            exactUnion.add(id);
        }

        HyperLogLog union = left.copy();
        union.mergeFrom(right);

        HyperLogLog direct =
                new HyperLogLog(10, SEED);
        for (int i = 0; i < 1500; i++) {
            direct.add("user-" + i);
        }

        HyperLogLog reverseMerge = right.copy();
        reverseMerge.mergeFrom(left);
        HyperLogLog repeatedMerge = union.copy();
        repeatedMerge.mergeFrom(right);

        require(union.sameRegisters(direct),
                "Merge must equal direct union");
        require(reverseMerge.sameRegisters(union),
                "Merge must be commutative");
        require(repeatedMerge.sameRegisters(union),
                "Merge must be idempotent");

        System.out.println("A exact: " + exactA.size());
        System.out.println("B exact: " + exactB.size());
        System.out.println("Union exact: "
                + exactUnion.size());
        System.out.println("A HLL estimate: "
                + twoDecimals(left.estimate()));
        System.out.println("B HLL estimate: "
                + twoDecimals(right.estimate()));
        System.out.println("Union HLL estimate: "
                + twoDecimals(union.estimate()));
        System.out.println("Merged equals direct: "
                + union.sameRegisters(direct));
        System.out.println("Merge commutative: "
                + union.sameRegisters(reverseMerge));
        System.out.println("Merge idempotent: "
                + union.sameRegisters(repeatedMerge));

        try {
            union.mergeFrom(new HyperLogLog(11, SEED));
            System.out.println(
                    "Incompatible precision rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println(
                    "Incompatible precision rejected: true");
        }

        try {
            union.mergeFrom(new HyperLogLog(10, SEED + 1));
            System.out.println(
                    "Incompatible seed rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println(
                    "Incompatible seed rejected: true");
        }

        try {
            new HyperLogLog(3, SEED);
            System.out.println("Invalid p rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Invalid p rejected: true");
        }

        try {
            small.add(null);
            System.out.println("Null key rejected: false");
        } catch (NullPointerException expected) {
            System.out.println("Null key rejected: true");
        }
    }
}
~~~

### 12.1. Compiling and Running

Use **JDK 17 or newer**, saved as `HyperLogLogDemo.java`:

~~~bash
javac -encoding UTF-8 HyperLogLogDemo.java
java HyperLogLogDemo
~~~

**Expected stdout with the hash function and seed in the code:**

~~~text
Empty estimate: 0.00
Register count: 1024
Raw register bytes: 1024
Theoretical RSE: 3.25%
Small exact distinct: 4
Small estimate: 4.01
Small zero registers: 1020
Duplicates unchanged: true
Order independent: true
A exact: 1000
B exact: 1000
Union exact: 1500
A HLL estimate: 1017.79
B HLL estimate: 988.49
Union HLL estimate: 1481.40
Merged equals direct: true
Merge commutative: true
Merge idempotent: true
Incompatible precision rejected: true
Incompatible seed rejected: true
Invalid p rejected: true
Null key rejected: true
~~~

### 12.2. Reading the Output Correctly

**`Small exact distinct: 4`:** the six-event stream `alpha,beta,alpha,gamma,delta,gamma` has only four distinct keys. `HashSet` gives exact 4.

**`Small estimate: 4.01`:** HLL produces a **floating-point** number near 4, not exact integer 4. With p=10, there are m=1024 registers and only four nonzero buckets, so Linear Counting with V=1020 gives:

\[
1024\ln(1024/1020)\approx4.0078.
\]

Printed to two decimal places, that is 4.01.

**`A exact/B exact/Union exact`:** A holds `user-0` to `user-999` (1,000 keys), B holds `user-500` to `user-1499` (1,000 keys), 500 overlap, union has 1,500 keys.

**`A/B/Union HLL estimates`:** roughly 1017.79, 988.49, and 1481.40 with the demo's specific hash function. None of the three **need to match exact integers**; being close is a property of this data and illustrative seed, not a theorem that every HLL run stays within 2% error.

**`Merge equals direct`:** the union's register array after register-wise `max` matches **byte-for-byte** with a sketch fed `user-0` to `user-1499` directly. This is **exactness at the sketch level**, distinct from cardinality estimates matching true D.

**`Merge commutative/idempotent`:** merged branches yield identical registers regardless of merge order or repeated merging.

**`Reject incompatible`:** different precisions change register count/meaning, while different seeds change hash mappings. The code rejects them to avoid returning a plausible-looking yet semantically broken estimate.

**`Empty estimate`:** Linear Counting returns 0 when all m buckets are empty. HLL does not hallucinate hundreds of keys on an empty stream from the raw formula.

### 12.3. Explaining the Java Code Piece by Piece

**Hash:** uses seeded 64-bit FNV-1a over UTF-8 bytes followed by an avalanche step. Java `long` overflow behaves as modulo 2^64 during multiplications/bit-mixing; here that is expected hash behavior, **not an arithmetic overflow bug to guard against** as when summing money or counts.

**`index`:** `h >>> (64-p)` unsigned right shift extracts the high p bits cleanly. Never use signed `>>` for bucket indexing, as a 1 sign bit creates negative/invalid indices.

**`rank`:** `h << p` shifts the suffix to the top; `Long.numberOfLeadingZeros` counts leading zeros; `min(...,65-p)` avoids counting artificial trailing zeros pulled in by the shift. When p=10, maximum rho is 55.

**`register`:** `byte[]` stores small nonnegative ranks; updates occur only when the new rank is larger. There is no addition of counts into registers — HLL is not m frequency counters.

**`estimate`:** scans all registers, sums `2^(−rank)` via `Math.scalb`, applies `alpha_m` for the raw estimator; when raw is small and empty buckets remain, switches to Linear Counting.

**`mergeFrom`:** validates matching p and seed before taking elementwise `max`. Matching **hash algorithm, encoding, and normalization** is ensured by using the same class/demo version; production should check explicit versions/protocols across services.

**`sameRegisters`:** compares byte arrays to verify algebraic properties rather than comparing rounded estimates, since two distinct register arrays can coincidentally yield the same estimate.

**Seed:** fixed for reproducible output. Never interpret a fixed seed as making bits ideally distributed against an adversary knowing the algorithm.

### 12.4. What Does the Code Omit?

This is not full HLL++:
- No sparse representation or empirical bias tables from HLL++.
- No large-range correction when cardinality approaches 64-bit hash space.
- No serialization/deserialization or versioned merge protocol.
- No thread-safety for concurrent updates.
- No TTL, exact deletion, or event-time sliding windows.
- No proof of ideal bit distribution for FNV+fmix.

Keep these limitations in mind when adapting the code for large-scale systems, especially adversarial data or huge sketch fleets.

## 13. How Should HLL Be Tested?

Because HLL is probabilistic, a single naive **`assert estimate == exact`** test is inappropriate, except for special cases like an empty stream.

Separate two testing categories:

### 13.1. Deterministic Properties That Must Always Hold

These are invariants **never allowed to fail**:
1. Adding the same key repeatedly does not alter registers.
2. Reordering insertions does not alter registers.
3. `Merge(A,B)` has registers identical to a single sketch fed all of A and B under the same hash/seed/p.
4. `Merge(A,B)=Merge(B,A)` at the register level.
5. `Merge(A,A)=A`.
6. Merging three sketches associatively yields identical registers.
7. No register ever decreases after `add` or `merge`.
8. Every rank stays within `[0,65-p]`.
9. Empty data returns estimate 0 after small-range correction.
10. Merging mismatched precision/seed is rejected.
11. Estimates are finite and nonnegative across the demo domain.
12. Same valid `String` and seed yield the same hash and sketch state.

Verify these via property-based tests with reproducible seeds and duplicate-heavy streams. Any failure here indicates an implementation bug, **never excusable as "probabilistic error."**

### 13.2. Estimator Error Must Be Tested Statistically

Across many distinct-key sets with known exact D:
- Generate datasets with appropriate hashes/seeds.
- Compute \(\hat D\) from the sketch.
- Measure \((\hat D-D)/D\) for D>0.
- Aggregate **bias**, sample standard deviation, and quantiles.
- Compare against expected RSE for that cardinality, avoiding demanding any single draw fall within ±RSE.

The ~`1.04/√m` error level is a **statistical property under the hash model**, not a per-instance assertion. Very small datasets, weak hashes, and near-saturation regimes can exhibit different bias.

### 13.3. Datasets to Include

- Empty stream and one key repeated hundreds of times.
- 2, 4, 10, 100, 1,000, 10,000 distinct keys.
- Shared keys across partitions; merged in different orders.
- Empty string `""` and multi-byte UTF-8 keys.
- Keys differing only in letter case or Unicode normalization.
- Long strings, shared-prefix strings, and consecutive integers.
- Precisions p=4, p=10, p=16, and out-of-bounds p.
- Matching and mismatched seeds on merge.
- Maximum rank when suffix is all zeros (testable via an internal helper accepting a manual hash).
- Round-trip serialization if used in a real system.

An essential test: if two streams each have 1,000 keys with 500 overlapping, true union is 1,500. Merged HLL must have **registers identical to directly inserting the union**, while the estimate might be 1481.40 as in the demo rather than exactly 1,500.

## 14. Common Mistakes

1. **Counting total events N instead of distinct elements D.**
2. **Using a `HashSet` and calling it HyperLogLog**, even though memory scales with keys.
3. **Keeping all 64-bit hashes** and calling it HLL; HLL needs only registers.
4. **Inconsistent identity definitions** across partitions.
5. **Hashing with 32-bit `String.hashCode()`** while applying 64-bit formulas and expectations without accounting for collisions and dispersion.
6. **Using low p bits for bucket yet shifting as if using high bits**, making rho/index inconsistent.
7. **Using signed right shift `>>` instead of `>>>`** when extracting the high bucket bits.
8. **Forgetting to cap `rho=q+1`** for all-zero suffixes.
9. **Using addition instead of `max`** on register updates, multi-counting duplicates.
10. **Storing key occurrence counts in registers**, misunderstanding the algorithm.
11. **Evaluating raw estimate on an empty stream** and getting ~0.7m.
12. **Skipping small-range correction** when D is tiny relative to m.
13. **Taking log when V=0**, causing infinity or arithmetic faults.
14. **Computing `2^rank` instead of `2^(−rank)`** in the estimator denominator.
15. **Not selecting the right `alpha_m` for m**, introducing bias.
16. **Claiming every HLL uses threshold `5m/2`**, ignoring HLL++ differences.
17. **Treating RSE as the maximum error per run**.
18. **Claiming `estimate ± RSE` is a 95% confidence interval** without distribution proofs.
19. **Ignoring hash collisions/weakness**, even if register updates are bug-free.
20. **Changing seed/hash/encoding and merging old sketches**, corrupting union semantics.
21. **Adding two group estimates to get union distinct count**, double-counting overlaps.
22. **Directly subtracting two sketches to handle deletions/windows**, as max-register sketches lack valid subtraction.
23. **Estimating intersection via inclusion–exclusion and treating negative values as real counts**, ignoring statistical noise.
24. **Forgetting many groups mean many register arrays**, blowing up RAM at high group cardinality.
25. **Calling `estimate` O(1)** when it scans m registers.
26. **Ignoring O(k) key-hashing cost**, counting only the bucket update.
27. **Replacing the `HashSet` oracle with another HLL and checking they match**, losing ground truth.
28. **Asserting `estimate == exact D` in every test**, turning valid probabilistic variance into false failures.
29. **Testing only one seed or one key pattern**, failing to measure bias across samples.
30. **Not versioning sketches in distributed setups**, making merges non-reproducible.
31. **Unsynchronized multi-threaded updates**, dropping register maxes under races.
32. **Lacking late-event/window policies** for event-time statistics.
33. **Reusing one sketch forever for a sliding window**, retaining expired keys.
34. **Misreporting units 1KiB/12KiB**, omitting overhead or mixing bytes and bits.
35. **Calling HLL an exact counter**, when it is a probabilistic sketch.

## 15. Self-Check Questions

**Q1.** What is HyperLogLog used for?

**Answer:** Estimating distinct key count D in a stream using small memory fixed by precision, without storing all keys.

**Q2.** How does HLL differ from `HashSet`?

**Answer:** `HashSet` counts exactly by storing keys; HLL keeps a small register array and returns an estimate with statistical error.

**Q3.** How many registers does p=10 have?

**Answer:** \(m=2^{10}=1024\).

**Q4.** Which bits of the hash pick the bucket in the demo?

**Answer:** The high p bits of the 64-bit hash.

**Q5.** What is rho?

**Answer:** The 1-based position of the first 1 bit in the hash suffix; an all-zero suffix has rho=q+1.

**Q6.** What is the largest rank when p=10 with a 64-bit hash?

**Answer:** 64−10+1=55.

**Q7.** How does each `add` update a register?

**Answer:** `M[j]=max(M[j],rho)`.

**Q8.** Why do duplicate keys leave the sketch unchanged?

**Answer:** Hash, bucket, and rho are identical; taking `max` against the existing value is idempotent.

**Q9.** What is the raw estimate formula?

**Answer:** \(\alpha_m m^2/\sum_j 2^{-M[j]}\).

**Q10.** Why does an empty stream need correction?

**Answer:** When all registers are 0, the raw estimator still gives ~0.7m instead of 0.

**Q11.** Which formula does small-range correction use?

**Answer:** \(m\ln(m/V)\), where V is the count of zero registers, when raw is small and V>0.

**Q12.** What is HLL's approximate RSE?

**Answer:** \(1.04/\sqrt m\) under suitable statistical assumptions.

**Q13.** Roughly what RSE does p=10 give?

**Answer:** 3.25% (relative standard deviation, not maximum error).

**Q14.** To halve RSE, how must m change?

**Answer:** Quadruple register count, i.e., increase p by 2.

**Q15.** How are two HLLs merged for union?

**Answer:** Elementwise `max` of corresponding registers, given matching precision and hash configuration.

**Q16.** Why not just add `estimate(A)+estimate(B)`?

**Answer:** The two groups may share overlapping keys, so adding estimates double-counts; merge sketches instead.

**Q17.** Should two sketches with different seeds be merged?

**Answer:** No, because the same key can map to different buckets/rho; hash family, seed, and canonicalization must match.

**Q18.** Can a key be deleted from basic HLL?

**Answer:** Not via simple operations; registers keep only maxima, discarding key/source info.

**Q19.** Does HLL automatically support sliding windows?

**Answer:** No; time-bucketed sketches with bucket expiration or a specialized structure are typically needed.

**Q20.** Why is `union=1481.40` when true union is 1500 not a bug?

**Answer:** HLL returns a probabilistic estimate; nonzero error is expected. The mandatory invariant is that merged registers match directly inserting the union, not that estimate equals true D.

**Q21.** Can HLL list all `userId`s seen so far?

**Answer:** No; sketches do not store key lists.

**Q22.** What is `>>>` used for in Java?

**Answer:** Extracting the high p bits of the `long` hash via unsigned right shift, avoiding sign extension.

**Q23.** Which tests must always PASS regardless of statistical error?

**Answer:** Duplicate idempotence, order independence, merge associativity/commutativity/idempotence, and register equality with direct union.

**Q24.** Does 3.25% RSE mean every estimate is within 3.25%?

**Answer:** No; it is a relative standard deviation measure, not a deterministic worst-case guarantee.

**Q25.** Is the Java code already production-ready HLL++?

**Answer:** Not yet. It lacks sparse/advanced bias corrections, serialization, concurrency control, window management, and a vetted production hash.

## 16. Practice Exercises

**Exercise 1 — Varying precision:** run p=8, 10, 12, 14 on the same set `user-0..user-1499`, keeping hash/seed fixed. Record m, estimate, relative error vs. `HashSet`, and theoretical RSE. Do not conclude "larger p is always closer" from one run; measure across many seeds.

**Exercise 2 — Three-way merge check:** build A with `user-0..user-999`, B with `user-500..user-1499`, C with `user-1200..user-1999`. Verify `(A merge B) merge C` and `A merge (B merge C)` yield **identical registers**, and match a sketch fed all 2,000 keys directly.

**Exercise 3 — Hash consistency:** change sketch B's seed and attempt merging; code must reject it. Explain why skipping the seed check produces bogus estimates even when arrays have equal size.

**Exercise 4 — Unicode data:** test Unicode keys, empty strings, case variations, and differing normalization forms. Fix business identity rules before comparing with `HashSet`.

**Exercise 5 — Sliding window:** create 6 sketches, each tracking distinct keys in a 10-minute bucket. To query the last 1 hour, merge the 6 buckets. Describe boundary error when a window starts mid-bucket.

**Exercise 6 — Performance measurement:** compare `HashSet` and HLL on 10^3, 10^4, 10^5 keys; measure add time, query time, and peak memory. Separate O(k) hashing, O(1) post-hash add, and O(m) estimate. Never draw statistical conclusions from a single run.

**Exercise 7 — Degenerate case:** construct a terrible hash function always returning the same 64-bit value. Observe that millions of keys update at most one register; explain why the error stems from broken hash assumptions rather than the `alpha` formula.

## 17. References and Scope of Applicability

- Philippe Flajolet, Éric Fusy, Olivier Gandouet, Frédéric Meunier (2007), *HyperLogLog: the analysis of a near-optimal cardinality estimation algorithm*. DOI: https://doi.org/10.46298/dmtcs.3545.
- Stefan Heule, Marc Nunkesser, Alexander Hall (2013), *HyperLogLog in Practice: Algorithmic Engineering of a State of the Art Cardinality Estimation Algorithm*. DOI: https://doi.org/10.1145/2452376.2452456.

The demo follows the **basic HLL mechanism** with `alpha_m` and Linear Counting at low counts so learners can read and run a single complete Java 17 class. Modern HLL++ implementations add empirical bias corrections, sparse representations, and major optimizations; do not compare digit-by-digit outputs between two implementations without knowing their estimator and hash versions.

**Takeaway:** HyperLogLog approximately counts **distinct keys**, not event counts. Each key is hashed to 64 bits; the first p bits pick a bucket and the suffix determines rho; registers update via **`max`**, then estimate via \(\alpha_m m^2/\sum2^{-M[j]}\) with Linear Counting correction at small counts. With m=2^p, RSE is near **1.04/√m**, not a guaranteed error cap. Merging unions via **elementwise register `max`** is exact at the sketch level given identical hash/seed/precision; merged cardinality estimates still carry error. In real systems, control **hash quality, key identity, sketch versioning, multi-group storage cost, and window semantics**.
