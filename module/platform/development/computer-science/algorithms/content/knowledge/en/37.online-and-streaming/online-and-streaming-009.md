# Count-Min Sketch on Streams with Nonnegative Updates

**Count-Min Sketch (CMS)** is a probabilistic data structure for estimating the **frequency of a key** in a huge data stream without storing a separate counter per key. In the **nonnegative update stream** (*cash-register stream*) model, each event has the form `(key, weight)` with `weight>=0`: key `key` increases in frequency by `weight`. Using multiple small rows of counters and different hash functions, CMS processes the stream in memory depending on the **desired error tolerance**, rather than directly on the number of distinct keys seen.

Key properties of CMS under this model:

- The estimate is **never smaller than** the true frequency, provided arithmetic and updates are executed accurately.
- The estimate may be **larger than** the true frequency because other keys collide in the same bucket.
- For a key/query **fixed before randomly choosing the hash functions**, additive error can be bounded probabilistically.
- Increasing **columns** reduces collision noise; increasing **independent rows** lowers the probability that every row suffers large noise.
- Two sketches with **identical dimensions and exact same hash functions** can be merged cell-by-cell to represent concatenated or partitioned streams.
- This is a **point-query estimation** solution, not an exact frequency table and not a self-contained lister of all popular keys.

This lesson belongs to **Online and Streaming Algorithms**. Below we develop definitions, invariants, hand-worked examples, error-bound proofs, hash randomness caveats, and a standalone Java 17+ program comparing against a `Map` counting oracle, testing stream merges, nonnegative inputs, and deliberate collision scenarios.

## 1. Why Not Use an Exact Counting Map Everywhere?

If a stream is:

```text
(7,5), (12,3), (7,2), (101,6), (12,1), ...
```

then exact counting is:

```text
frequency[key] += weight
```

For instance, key 7 receives 5 and then 2, so its current frequency is 7. `HashMap<Integer,Long>` handles updates fast on average yet must store **one entry per distinct key**. If millions of new keys arrive every second and only small RAM is budgeted per processing window, distinct key count can exceed the RAM budget.

Count-Min Sketch replaces the map with a fixed-size table:

```text
depth d rows
width w columns / row

counters[d][w]
```

Each key maps to **one bucket in every row**; every event increments those buckets' counters. No map structure stores the list of all keys seen so far.

In return, CMS does not know which keys landed in a given bucket. A query may receive the **sum of frequencies of colliding keys**, returning an **estimate** rather than an exact value.

### 1.1. Exact Update Model of This Lesson

Let `U` be the key universe and the event stream be:

```text
(key_1, weight_1),
(key_2, weight_2),
...,
(key_t, weight_t)

weight_i >= 0.
```

True frequency at a given point:

```text
f(x) = SUM_{i:key_i=x} weight_i.
```

Total mass of the entire stream:

```text
F1 = SUM_{x in U} f(x)
   = SUM_i weight_i.
```

In the nonnegative-update-only model, `F1` is the **total weight added** and equals the L1 norm of the frequency vector. Multiple events with the same key **accumulate weights**, rather than merely marking "key seen."

Example:

```text
(7,5), (12,3), (7,2), (101,6)

f(7)=7, f(12)=3, f(101)=6
F1=5+3+2+6=16.
```

**Distinguish clearly:**

- `numberOfEvents=4` is the count of update records.
- `F1=16` is the **total weight**.
- `numberOfDistinctKeys=3` is the number of distinct keys.
- CMS estimates `f(x)`; it does not by default return those three quantities as a single data type.

With `weight=0`, state does not change. **Weight decrements do not exist** in this lesson's Java code; if input contains `weight<0`, it is rejected.

### 1.2. Cash-Register vs. Turnstile Streams

The name **cash-register model** typically refers to all nonnegative updates. The **turnstile** model allows both increments and decrements; **strict turnstile** further requires each key's true frequency to remain nonnegative at all times. Some linear-sketch results adapt to strict turnstile, but their invariants, update rules, and arithmetic safety must be proved separately. In **general turnstile**, frequencies can go negative and colliding keys in a bucket no longer ensure the bucket value is ≥f(x).

Because this lesson is titled **"on Streams with Nonnegative Updates"**, all guarantees and implementations here apply solely to **nonnegative weighted updates**. Do not feed negative updates into the program while citing the cash-register overestimate theorem.

## 2. Hash Table Structure and Update Operation

With `d` rows and `w` columns, pick `d` hash functions:

```text
h_0, h_1, ..., h_{d-1}

h_r: U -> {0,...,w-1}
```

Initialize all `counters[r][c]=0`.

For each event `(x,weight)` with `weight>=0`:

```text
for r = 0..d-1:
    counters[r][h_r(x)] += weight
```

A key always enters **one column per row**, yet may share columns with other keys. Two distinct keys may collide in one row, several rows, or **every row**.

### 2.1. Hand-Worked Two-Row Illustration

Given three keys A, B, C with true frequencies:

```text
f(A)=5, f(B)=3, f(C)=2
F1=10.
```

Suppose our example hash functions yield:

| Key | Row 0 | Row 1 |
| --- | ---: | ---: |
| A | bucket 0 | bucket 2 |
| B | bucket 0 | bucket 1 |
| C | bucket 1 | bucket 2 |

Nonzero counter results:

```text
Row 0: bucket 0 = f(A)+f(B)=8
       bucket 1 = f(C)=2

Row 1: bucket 1 = f(B)=3
       bucket 2 = f(A)+f(C)=7.
```

CMS queries take the **minimum** across rows:

```text
estimate(A)=min(8,7)=7   (true 5, noise +2)
estimate(B)=min(8,3)=3   (true 3, exact)
estimate(C)=min(2,7)=2   (true 2, exact).
```

The hash values in this illustration were **pre-chosen to demonstrate collisions**, not generated by the Java hash builder.

### 2.2. Why Take Min Instead of Max or Average?

For a key x, each row gives:

```text
counters[r][h_r(x)]
  = f(x) + noise_r(x),

noise_r(x) =
  SUM_{y != x, h_r(y)=h_r(x)} f(y).
```

Because every `f(y)>=0`:

```text
noise_r(x)>=0
counters[r][h_r(x)]>=f(x).
```

Taking `min` across rows **reduces accumulated collision noise** while staying at least `f(x)`. Taking `max` tends to amplify noise; taking the average likewise fails to exploit the cleanest row as `min` does.

**Exact one-sided invariant:**

```text
For every x and every prefix of nonnegative updates:

    estimate(x) >= f(x).
```

This is a **deterministic** property of the table for any hash functions, **requiring no independence assumption across hashes**. Conditions: counters do not overflow, updates execute accurately, all weights are nonnegative, and the queried value lies within the supported key domain.

## 3. Point Frequency Queries

To estimate the frequency of key x:

```text
query(x):
    answer = +infinity
    for r=0..d-1:
        answer = min(answer, counters[r][h_r(x)])
    return answer.
```

On a freshly initialized table with no updates, all cells are 0, so `query(x)=0` for every valid key.

If a key has **never appeared**, `f(x)=0`; yet `estimate(x)` can be positive if every bucket x probes was incremented by other keys. Hence:

```text
estimate(x)>0  DOES NOT imply x appeared.
estimate(x)=0  IMPLIES f(x)=0
```

The second implication relies on `estimate(x)>=f(x)>=0`. Note: `estimate(x)=0` certifies only **frequency 0** under current data; if weights could decrement as well as increment, the logic would need revision.

### 3.1. Online Updates Without Waiting for Stream End

Each new event is applied to d counters immediately, after which queries work right away. This is the **streaming/online** property: no need to store the full event list or sort it.

For very long streams, the sketch can stay in RAM and emit periodic summaries. Still, CMS is just a data structure: cross-thread synchronization, handling dropped events, event replay, *exactly-once* semantics, and checkpoint consistency are system concerns **outside** pure CMS proofs.

## 4. Additive Error and Probabilistic Guarantees

Count-Min Sketch **does not** guarantee exact estimates per key. The classic guarantee takes the form:

```text
For a fixed key x selected independently of the random hashes:

    f(x) <= estimate(x)

and with probability at least 1-delta:

    estimate(x) <= f(x) + epsilon * F1.
```

Where:

- `epsilon>0` is the **additive error level** relative to total mass `F1`.
- `delta` is the **failure probability of the error bound**, not the percentage of lost data.
- Probability is over the **random hash functions chosen at initialization**, while the stream and query key are fixed in the analysis.
- The guarantee applies to **one fixed key**, not automatically ensuring all keys in a huge domain are simultaneously accurate.

### 4.1. Additive Error Is Not Relative Error

Suppose:

```text
F1=1,000,000
epsilon=0.01

epsilon * F1 = 10,000.
```

The theorem for a fixed query states additive upward noise can be up to roughly 10,000 with bounded failure probability.

- If a key has `f(x)=500,000`, a 10,000 bound is roughly 2% of its true value.
- If a key has `f(x)=10`, a 10,000 bound is huge relative to its true value.
- If a key never appeared, `f(x)=0`, yet it can still receive an estimate >0.

Thus CMS suits **estimating stream frequencies in bounded memory**, especially focusing on keys with large frequency relative to F1. It does not offer **relative error epsilon for tiny keys**.

### 4.2. Classic Formula and the Java Hash Variant

In CMS theory, if each row uses a hash function with a strong enough collision bound, choosing:

```text
width = ceil(e / epsilon)
depth = ceil(ln(1/delta))
```

is a common configuration for the `epsilon*F1`, `delta` guarantee, where e is the natural log base ~2.71828. Constants can vary depending on hash-family assumptions.

**This lesson's Java program deliberately uses a more conservative bound:**

```text
width = ceil(2e / epsilon)
depth = ceil(ln(1/delta)).
```

Not because CMS intrinsically requires the factor of 2, but to keep a simple bound when using **affine hashing modulo a prime followed by modulo `width`**, where prime-field bucket sizes after modulo may not divide evenly.

The code's key domain is:

```text
0 <= key < p,
p = 2,147,483,647 (a prime).
```

Each row uses two random coefficients `a_r,b_r` in `[0,p-1]`:

```text
field_r(x) = (a_r*x + b_r) mod p
h_r(x) = field_r(x) mod width.
```

With ideal **uniform and independent** a, b, values `field_r(x)` and `field_r(y)` at distinct keys x≠y are **uniform and independent over F_p**. After `%width`, a bucket has size at most `ceil(p/width)`, so:

```text
Pr[h_r(x)=h_r(y)]
    <= ceil(p/width)/p
    <= 1/width + 1/p
    <= 2/width,  provided width<=p.
```

The constructor enforces `width<=p`. Setting column count to `ceil(2e/epsilon)` gives:

```text
Pr[collision on a row] <= 2/width <= epsilon/e.
```

**Randomness note:** the Java demo uses `SplittableRandom(seed)` for reproducible test coefficients. Because the seed is fixed, actual runs are **deterministic pseudo-random**; the probabilistic proofs here assume coefficients are drawn **truly uniformly and independently**. Never treat `SplittableRandom` as cryptographic randomness or a theorem that PRNG coefficients are perfectly independent.

## 5. Proof of Per-Row Error Bound

Let row-r noise be:

```text
Z_r(x) = counters[r][h_r(x)] - f(x)

       = SUM_{y != x} f(y) *
           1[h_r(y)=h_r(x)].
```

Since `f(y)>=0` and indicators are nonnegative:

```text
Z_r(x) >= 0.
```

Using **linearity of expectation** (requiring no independence among indicators within the same row):

```text
E[Z_r(x)]
  = SUM_{y != x} f(y) *
          Pr[h_r(y)=h_r(x)]

  <= (2/width) * SUM_{y != x} f(y)

  <= (2/width) * F1
  <= epsilon * F1 / e.
```

This is the core: **expected** single-row noise is small relative to `epsilon*F1`. Yet expectation alone **does not guarantee noise on a single draw is always small**.

### 5.1. Applying Markov's Inequality

With `Z_r(x)>=0` and `F1>0`:

```text
Pr[Z_r(x) >= epsilon*F1]
    <= E[Z_r(x)] / (epsilon*F1)
    <= 1/e.
```

If `F1=0`, no update mass exists and every counter is 0, so the result is exact without dividing by `F1`.

### 5.2. Using Multiple Independent Rows

Count-Min Sketch outputs:

```text
estimate(x) = f(x) + min_r Z_r(x).
```

For the result to suffer large noise, **every row** must suffer large noise. When row hash coefficients are chosen **independently**, row events are independent for fixed stream and x. Hence:

```text
Pr[estimate(x)-f(x) >= epsilon*F1]
   = Pr[ALL rows have Z_r(x)>=epsilon*F1]

   <= (1/e)^depth.
```

Choosing:

```text
depth=ceil(ln(1/delta))

=> (1/e)^depth <= delta.
```

Combining with the one-sided invariant:

```text
f(x) <= estimate(x)

and with probability >= 1-delta:
    estimate(x) < f(x) + epsilon*F1
```

In practice, the common conclusion can be written with `<=` for the additive bound; using strict `<` in the event derivation does not change the guarantee's meaning.

**Roles of the parameters:**

- **`width`** controls expected noise on **a single row**.
- **`depth`** controls the probability that **all rows simultaneously incur too much noise**.
- Increasing rows does not reduce buckets per row.
- Increasing columns does not fully replace the probability amplification of independent rows.

## 6. Practical Parameter Example

Choose:

```text
epsilon = 0.12
delta   = 0.01
```

Under this lesson's conservative formula:

```text
width = ceil(2e/0.12) = 46
depth = ceil(ln(100)) = 5.
```

The table holds:

```text
46 * 5 = 230 long counters.
```

Just the primitive `long` storage of `counters` takes:

```text
230 * 8 = 1,840 bytes,
```

excluding object/array overhead, the two hash coefficient arrays, seed/RNG at initialization, and other JVM variables.

A fixed query enjoys the ideal guarantee:

```text
estimate(x) <= f(x) + 0.12*F1
with probability at least 0.99.
```

This bound is **for a key fixed before drawing the hashes**, not for a key searched adaptively after inspecting all hash functions.

### 6.1. Calculation on the 11-Event Example

Stream in the code:

```text
(7,5)
(12,3)
(7,2)
(101,6)
(0,4)
(12,1)
(99,8)
(33,2)
(101,5)
(200,7)
(7,1)
```

Total weight:

```text
F1 = 5+3+2+6+4+1+8+2+5+7+1
   = 44.
```

Exact frequencies:

| Key | f(x) |
| ---: | ---: |
| 0 | 4 |
| 7 | 8 |
| 12 | 4 |
| 33 | 2 |
| 99 | 8 |
| 101 | 11 |
| 200 | 7 |

On the illustrative seed, printed queries happen to match exact counts on those keys. **That is just one run with negligible noise on those queries**, not a claim that the sketch is always exact.

### 6.2. Choosing Keys After Seeing Hash Functions Can Create False Positives

A separate experiment uses a tiny sketch:

```text
epsilon=0.9
delta=0.1
width=ceil(2e/0.9)=7
depth=ceil(ln(10))=3.
```

There are more keys than possible bucket signatures:

```text
signature(x) =
  (h_0(x),h_1(x),h_2(x))

number of possible signatures <= 7^3=343.
```

By the pigeonhole principle (*Dirichlet*), scanning 344 distinct keys guarantees two keys share **the exact same signature across all three rows**. The code scans valid keys until finding such a pair, which on the fixed seed is:

```text
key 3 and key 12
```

It increments:

```text
update(3,10)
```

and then queries unseen key 12:

```text
f(12)=0
estimate(12)=10.
```

This is an **estimation query false positive**: it does not prove key 12 ever appeared. Nor does it contradict the `(epsilon,delta)` bound, because the pair was **chosen adaptively after seeing the hashes**. The probabilistic guarantee in Section 5 assumes fixed streams/query keys **independent of hash initialization**.

**Do not conflate:** `delta=0.1` does not mean "only 10% of keys across the universe can be wrong," nor does it prevent an adversary who inspects the hashes from picking colliding keys despite the fixed-key bound.

## 7. Memory, Time, and Data Limits

With width `w` and depth `d`:

| Operation | Time | Memory |
| --- | --- | --- |
| Initialize table | `O(w*d)` | `O(w*d)` |
| Update one event `(x,weight)` | `O(d)` | `O(d)` temporary in Java for atomic overflow check |
| Query one key | `O(d)` | `O(1)` temporary |
| Merge two sketches (same schema/hashes) | `O(w*d)` | `O(w*d)` temporary in Java for atomic overflow check |
| Query m known keys | `O(m*d)` | `O(1)` temporary when processed sequentially |
| Sizing by epsilon, delta | `O((1/epsilon)*ln(1/delta))` counters | Same order |

In theory, since `w=Theta(1/epsilon)` and `d=Theta(log(1/delta))`, CMS needs:

```text
O((1/epsilon) * log(1/delta))
```

**counters**, not bits. If total weight is large, each counter needs enough bits (code uses signed 64-bit `long`), plus hash parameters. Claiming "memory completely independent of stream length" is overreaching if counter bit-width must grow to hold unbounded total mass.

### 7.1. Long Limits and Atomic Updates

A stream can contain billions of updates with huge weights. If `long` **overflows**, counters can wrap negative, immediately destroying the one-sidedness of estimates.

The Java code uses:

```java
Math.addExact(current, weight)
```

to **throw `ArithmeticException`** on addition overflow. In `update`, the code precomputes **the new F1 total and all d bucket values** before writing any; if an error occurs anywhere, no partial update occurs. `mergeFrom` likewise computes the whole combined table before committing, avoiding half-merged rows on overflow.

This is atomicity **within one single-threaded call**; it does **not** automatically make the class thread-safe. Concurrent updates across threads require synchronization, per-thread partitioning with merging, or equivalent coordination.

### 7.2. Key Domain and Hash Functions

The demo restricts keys to:

```text
0 <= key < 2,147,483,647.
```

The affine hash uses a prime field and reduces mod `width`. `a*key+b` is evaluated in `long` with operands `<p`, so the largest sum stays well below `Long.MAX_VALUE` and cannot overflow in this range.

If keys are strings, UUIDs, arbitrary 64-bit integers, or complex objects, **do not** blindly cast `(int)key` or call arbitrary `hashCode()` while claiming the affine-family distribution proof still holds. You must properly map the key domain to a suitable hash family with valid guarantees, or label it an empirical heuristic. Keeping a map from all raw keys to compact IDs online could cost O(distinct keys) memory, defeating CMS's memory advantage unless budgeted.

## 8. Merging Sketches in Distributed Stream Processing

Suppose stream `S` is split into two parts `S_A`, `S_B`, both with nonnegative updates. Two sketches with **the same width, depth, and exact same hash functions per row** satisfy:

```text
CMS(S_A concatenated S_B)
   = CMS(S_A) + CMS(S_B)
```

where `+` on the right-hand side is **cell-by-cell counter addition**, assuming no overflow.

### 8.1. Why Is Cell-by-Cell Addition Exact?

Each event `(x,weight)` contributes `weight` to the exact bucket `h_r(x)` in each row. If both sketches use **the same `h_r`**, total contributions from events in A and B to bucket `(r,c)` equal:

```text
counter_AB[r][c]
  = counter_A[r][c] + counter_B[r][c].
```

Total F1 also adds:

```text
F1_AB = F1_A + F1_B.
```

Merging is **linear at the table level**. However, because queries take **min across rows**, you cannot merge point estimates via:

```text
estimate_AB(x) = estimate_A(x) + estimate_B(x)
```

as a general identity. The true rule is **sum tables first, then take min**, never **take min per table and then sum**.

### 8.2. Counterexample to "Adding Estimates"

Suppose two rows carry noise for key x as follows:

```text
A: [10,0]
B: [0,10]
true frequency of x in both shards = 0.

estimate_A(x) = min(10,0)=0
estimate_B(x) = min(0,10)=0

estimate_A(x)+estimate_B(x)=0.

But merged row counters at x:
[10,0]+[0,10]=[10,10]

estimate_merged(x)=min(10,10)=10.
```

Therefore, in distributed systems, send **CMS tables and hash configuration**, not just locally computed estimates. Also record metadata on hash family/seed/rows/columns to validate compatibility.

### 8.3. Same Dimensions Yet Different Seeds?

Not enough. If `h_r^A(x)` differs from `h_r^B(x)`, identical column indices are merely **coincidental bucket indices**, not representing the same key subsets. Adding tables with different hashes no longer corresponds to a sketch of the unified stream.

The Java code permits `mergeFrom(other)` only when:

```text
width == other.width
depth == other.depth
all a_r equal
all b_r equal.
```

With the same seed, the class produces identical coefficients on the used PRNG version/behavior. In real distributed systems, transmit the **chosen hash parameters** or a consistent configuration identifier rather than relying on seed inference across unpinned versions/runtimes.

### 8.4. Merging, Duplication, and Double Counting

If an event is written to both shards, table addition counts it **twice**, not once. CMS does not deduplicate event IDs; *exactly-once* semantics require ingest-side handling or storing dedup state. Merging also cannot recover dropped events.

## 9. Using CMS to Filter Heavy-Hitter Candidates

Call a key a **heavy hitter** if:

```text
f(x) >= phi*F1
```

where `phi` is a fractional threshold, e.g., `phi=0.05`.

From the never-underestimate invariant:

```text
estimate(x) >= f(x).
```

Thus for any queryable key:

```text
if estimate(x) < phi*F1:
    x definitely is NOT a heavy hitter.

if estimate(x) >= phi*F1:
    x is a CANDIDATE, not guaranteed heavy.
```

**No false negatives** occur in threshold screening if computed accurately with no negative updates, yet **false positives** can occur from collisions. If a true key has `f(x) <= (phi-epsilon)*F1`, the CMS bound caps the probability it gets pushed above `phi*F1` under the proved model (mind strict vs. non-strict boundary cases).

### 9.1. CMS Does Not List Keys by Itself

The `counters[d][w]` array **stores no key names**; it cannot scan the table to know which keys are heavy hitters. To enumerate popular keys, pair with a **candidate generation mechanism**: e.g., Space-Saving, Misra–Gries, a candidate stream list, or another processing stage. Then CMS **estimates/screens candidates**.

Storing every seen key in a `Map` just to query CMS can cost nearly as much as exact counting; budget the whole pipeline's memory, not just the sketch size.

### 9.2. Multiple Queries and Union Bound

The `Pr[bad estimate of fixed x] <=delta` guarantee applies to **one fixed x**. For m fixed keys simultaneously, apply the union bound:

```text
Pr[ANY of m fixed queries is bad] <= m*delta.
```

To cap the probability of any failure across m queries at `delta_global`, build the sketch with:

```text
delta_per_query = delta_global / m
depth = ceil(ln(m/delta_global)).
```

The union bound does not require error events across keys to be independent. Yet if **keys are chosen adaptively after observing hashes/estimates**, a separate model/proof is needed; adaptive selection can exploit full-row collisions as in Section 6's experiment.

## 10. Comparison with Other Streaming Structures

| Structure | Typical question solved | Answer type |
| --- | --- | --- |
| `HashMap<Key,Long>` | **Exact** per-key frequency | Exact, remembers every key |
| **Count-Min Sketch** | Point frequency estimate with nonnegative updates | **One-sided upper** estimate |
| **Count Sketch** | Frequency estimate with signed hashes | Typically signed error, bounded by appropriate norm |
| **Misra–Gries** | Finding popular key candidate set | Fixed number of candidate counters, not general point queries |
| **Space-Saving** | Tracking heavy candidates | Candidate list and estimates |
| **HyperLogLog** | Estimating **distinct element** count | Distinct count, not specific key frequencies |
| **Bloom Filter** | Testing possible set membership | Membership with false positives, not weighted counts |

Structures can be combined, yet do not replace each other's semantics by renaming. CMS is neither a Bloom filter nor a distinct counter. When deletions, sliding windows, top-k, or secure hashing are needed, check the exact variant and its limits.

### 10.1. "Conservative Update" Is a Different Variant

Some CMS implementations use **conservative update**: instead of incrementing every counter equally, they increment only counters as much as needed to curb overcounting. This can improve empirical error, yet **breaks direct cell-by-cell addition equivalence** with the linear update structure here. Never switch to conservative update while keeping the `mergeFrom` table-addition proof without re-analyzing it.

## 11. Lesson's Java 17+ Design

File **`CountMinSketchNonnegativeDemo.java`** implements:

- `CountMinSketch(epsilon,delta,seed)` builds `long[depth][width]` with conservative width `ceil(2e/epsilon)` and depth `ceil(ln1/delta)`.
- `update(key,weight)` requires `weight>=0`; checks all additions with `Math.addExact` **before writing**.
- `estimate(key)` takes min across d counters, returning estimated frequency.
- `totalWeight()` returns total stream weight accepted successfully.
- `mergeFrom(other)` merges only when dimensions/hashes match; checks overflow before committing.
- `sameAs(other)` compares entire tables and hash configurations to verify merges.
- `findFullCollision` locates two keys hashing to the same bucket in **every row** of a tiny sketch after inspecting hashes; illustrates an **adaptive/adversarial** case, never to be misread as a "probabilistic failure" of the fixed-input model.
- `checkRandomStreams` compares 300 synthetic streams of 100 events each against an **exact `Map` oracle** and verifies merged tables; totaling **30,000 updates and 42,300 query checks**.
- `overflowAndValidationTests` tests negative updates, out-of-range keys, zero weights, mismatched-hash merges, and atomic overflow preservation.

**Limitations:** this is a **single-threaded** demo. It does not handle time partitioning, sliding windows, concurrent updates, disk persistence, secret seed distribution, or hashing arbitrary data types. `SplittableRandom` is used for test reproducibility, not cryptographic randomness; theoretical probabilistic bounds assume ideal independent uniform hash coefficients.

### 11.1. Complete Java Code

```java
import java.util.*;

public class CountMinSketchNonnegativeDemo {
    static final long PRIME = 2_147_483_647L;

    record Event(int key, long weight) {}

    static final class CountMinSketch {
        final int width, depth;
        final long[] a, b;
        final long[][] counters;
        long total;

        CountMinSketch(double epsilon, double delta, long seed) {
            if (!Double.isFinite(epsilon) || epsilon <= 0
                    || epsilon > 1 || !Double.isFinite(delta)
                    || delta <= 0 || delta >= 1) {
                throw new IllegalArgumentException(
                        "Require 0<epsilon<=1 and 0<delta<1");
            }
            double columns = Math.ceil(2 * Math.E / epsilon);
            double rows = Math.ceil(-Math.log(delta));
            if (columns > PRIME || rows > 10000) {
                throw new IllegalArgumentException(
                        "Parameters exceed this illustrative implementation");
            }
            width = (int) columns;
            depth = Math.max(1, (int) rows);
            counters = new long[depth][width];
            a = new long[depth];
            b = new long[depth];
            SplittableRandom rng = new SplittableRandom(seed);
            for (int r = 0; r < depth; r++) {
                a[r] = rng.nextLong(PRIME); // includes zero
                b[r] = rng.nextLong(PRIME);
            }
        }

        static void checkKey(int key) {
            if (key < 0 || (long) key >= PRIME) {
                throw new IllegalArgumentException(
                        "Require key in [0, PRIME-1]");
            }
        }

        int bucket(int row, int key) {
            checkKey(key);
            long field = (a[row] * key + b[row]) % PRIME;
            return (int) (field % width);
        }

        // Atomic weighted insertion, including overflow validation.
        void update(int key, long weight) {
            checkKey(key);
            if (weight < 0) {
                throw new IllegalArgumentException(
                        "Updates must be nonnegative");
            }
            if (weight == 0) return;
            long nextTotal = Math.addExact(total, weight);
            int[] positions = new int[depth];
            long[] values = new long[depth];
            for (int r = 0; r < depth; r++) {
                positions[r] = bucket(r, key);
                values[r] = Math.addExact(
                        counters[r][positions[r]], weight);
            }
            for (int r = 0; r < depth; r++) {
                counters[r][positions[r]] = values[r];
            }
            total = nextTotal;
        }

        long estimate(int key) {
            checkKey(key);
            long minimum = Long.MAX_VALUE;
            for (int r = 0; r < depth; r++) {
                minimum = Math.min(minimum, counters[r][bucket(r, key)]);
            }
            return minimum;
        }

        long totalWeight() {
            return total;
        }

        // Only sketches with identical hash functions and shape
        // can be added cell by cell. Preflight overflow atomically.
        void mergeFrom(CountMinSketch other) {
            Objects.requireNonNull(other, "other");
            if (width != other.width || depth != other.depth
                    || !Arrays.equals(a, other.a)
                    || !Arrays.equals(b, other.b)) {
                throw new IllegalArgumentException(
                        "Sketches use different hashing");
            }
            long combinedTotal = Math.addExact(total, other.total);
            long[][] combined = new long[depth][width];
            for (int r = 0; r < depth; r++) {
                for (int c = 0; c < width; c++) {
                    combined[r][c] = Math.addExact(
                            counters[r][c], other.counters[r][c]);
                }
            }
            for (int r = 0; r < depth; r++) {
                System.arraycopy(combined[r], 0,
                        counters[r], 0, width);
            }
            total = combinedTotal;
        }

        boolean sameAs(CountMinSketch other) {
            if (width != other.width || depth != other.depth
                    || total != other.total
                    || !Arrays.equals(a, other.a)
                    || !Arrays.equals(b, other.b)) return false;
            for (int r = 0; r < depth; r++) {
                if (!Arrays.equals(counters[r], other.counters[r])) {
                    return false;
                }
            }
            return true;
        }
    }

    static int[] findFullCollision(CountMinSketch sketch) {
        Map<String, Integer> first = new HashMap<>();
        for (int key = 0; key < 10000; key++) {
            int[] signature = new int[sketch.depth];
            for (int row = 0; row < sketch.depth; row++) {
                signature[row] = sketch.bucket(row, key);
            }
            String label = Arrays.toString(signature);
            Integer prior = first.putIfAbsent(label, key);
            if (prior != null) return new int[] {prior, key};
        }
        throw new AssertionError("Pigeonhole collision not found");
    }

    static void expectInvalid(Runnable action) {
        boolean failed = false;
        try {
            action.run();
        } catch (IllegalArgumentException ex) {
            failed = true;
        }
        if (!failed) throw new AssertionError("Expected validation error");
    }

    static void checkRandomStreams() {
        SplittableRandom rng = new SplittableRandom(20261110L);
        for (int trial = 0; trial < 300; trial++) {
            long seed = 9000L + trial;
            CountMinSketch whole = new CountMinSketch(0.12, 0.01, seed);
            CountMinSketch left = new CountMinSketch(0.12, 0.01, seed);
            CountMinSketch right = new CountMinSketch(0.12, 0.01, seed);
            Map<Integer, Long> truth = new HashMap<>();
            long streamWeight = 0;
            for (int i = 0; i < 100; i++) {
                int key = rng.nextInt(100);
                long weight = rng.nextLong(8); // 0,...,7
                whole.update(key, weight);
                (i % 2 == 0 ? left : right).update(key, weight);
                truth.merge(key, weight, Math::addExact);
                streamWeight = Math.addExact(streamWeight, weight);
            }
            left.mergeFrom(right);
            if (!left.sameAs(whole)
                    || left.totalWeight() != streamWeight) {
                throw new AssertionError("Merge mismatch");
            }
            for (int key = 0; key <= 140; key++) {
                long exact = truth.getOrDefault(key, 0L);
                long estimate = left.estimate(key);
                if (estimate < exact
                        || estimate > streamWeight
                        || estimate != whole.estimate(key)) {
                    throw new AssertionError(
                            "Invalid bound at key=" + key);
                }
            }
        }
        System.out.println(
                "Random oracle QA: PASS (300 streams, 30000 updates, "
                + "42300 key checks)");
    }

    static void overflowAndValidationTests() {
        CountMinSketch s = new CountMinSketch(0.5, 0.1, 11L);
        expectInvalid(() -> s.update(5, -1));
        expectInvalid(() -> s.update(-1, 1));
        expectInvalid(() -> s.update(Integer.MAX_VALUE, 1));
        s.update(5, 0);
        if (s.totalWeight() != 0) {
            throw new AssertionError("Zero update changed total");
        }
        s.update(5, Long.MAX_VALUE);
        boolean overflowCaught = false;
        try {
            s.update(5, 1);
        } catch (ArithmeticException ex) {
            overflowCaught = true;
        }
        if (!overflowCaught || s.totalWeight() != Long.MAX_VALUE
                || s.estimate(5) != Long.MAX_VALUE) {
            throw new AssertionError("Overflow was not atomic");
        }
        CountMinSketch t = new CountMinSketch(0.5, 0.1, 12L);
        expectInvalid(() -> s.mergeFrom(t));
        CountMinSketch extra = new CountMinSketch(0.5, 0.1, 11L);
        extra.update(6, 1);
        overflowCaught = false;
        try {
            s.mergeFrom(extra);
        } catch (ArithmeticException ex) {
            overflowCaught = true;
        }
        if (!overflowCaught || s.totalWeight() != Long.MAX_VALUE) {
            throw new AssertionError("Merge overflow was not atomic");
        }
        System.out.println(
                "Validation QA: PASS (negative, key range, "
                + "zero weight, hash mismatch, overflow)");
    }

    public static void main(String[] args) {
        double epsilon = 0.12, delta = 0.01;
        long seed = 20261110L;
        CountMinSketch sketch = new CountMinSketch(
                epsilon, delta, seed);
        System.out.println("Parameters: epsilon=" + epsilon
                + ", delta=" + delta + ", width="
                + sketch.width + ", depth=" + sketch.depth);

        Event[] events = {
            new Event(7, 5), new Event(12, 3),
            new Event(7, 2), new Event(101, 6),
            new Event(0, 4), new Event(12, 1),
            new Event(99, 8), new Event(33, 2),
            new Event(101, 5), new Event(200, 7),
            new Event(7, 1)
        };
        Map<Integer, Long> exact = new TreeMap<>();
        CountMinSketch left = new CountMinSketch(
                epsilon, delta, seed);
        CountMinSketch right = new CountMinSketch(
                epsilon, delta, seed);
        for (int i = 0; i < events.length; i++) {
            Event e = events[i];
            sketch.update(e.key(), e.weight());
            (i % 2 == 0 ? left : right).update(e.key(), e.weight());
            exact.merge(e.key(), e.weight(), Math::addExact);
        }

        System.out.println("Total stream weight F1: "
                + sketch.totalWeight());
        System.out.println("Exact frequencies: " + exact);
        for (int key : new int[] {7, 12, 101, 99, 33, 500}) {
            System.out.println("key=" + key + " true="
                    + exact.getOrDefault(key, 0L)
                    + " estimate=" + sketch.estimate(key));
        }
        left.mergeFrom(right);
        System.out.println(
                "Shard merge equals single stream: "
                + left.sameAs(sketch));

        CountMinSketch tiny = new CountMinSketch(0.9, 0.1, 17L);
        int[] colliding = findFullCollision(tiny);
        tiny.update(colliding[0], 10);
        System.out.println(
                "Adaptive full-hash collision: keys="
                + Arrays.toString(colliding)
                + ", true(other)=0, estimate(other)="
                + tiny.estimate(colliding[1]));
        if (tiny.estimate(colliding[1]) != 10) {
            throw new AssertionError("Expected a visible collision");
        }

        checkRandomStreams();
        overflowAndValidationTests();
    }
}
```

### 11.2. Compiling and Running

Using JDK 17 or later:

```bash
javac CountMinSketchNonnegativeDemo.java
java CountMinSketchNonnegativeDemo
```

**Exact stdout with the program's seeds:**

```text
Parameters: epsilon=0.12, delta=0.01, width=46, depth=5
Total stream weight F1: 44
Exact frequencies: {0=4, 7=8, 12=4, 33=2, 99=8, 101=11, 200=7}
key=7 true=8 estimate=8
key=12 true=4 estimate=4
key=101 true=11 estimate=11
key=99 true=8 estimate=8
key=33 true=2 estimate=2
key=500 true=0 estimate=0
Shard merge equals single stream: true
Adaptive full-hash collision: keys=[3, 12], true(other)=0, estimate(other)=10
Random oracle QA: PASS (300 streams, 30000 updates, 42300 key checks)
Validation QA: PASS (negative, key range, zero weight, hash mismatch, overflow)
```

### 11.3. Explaining Each Output Group

**Parameters:** With epsilon 0.12 and delta 0.01, the demo uses 46 columns by 5 rows. These dimensions come from the proved **conservative bound**, not a unique optimum for all hash families.

**F1=44:** Total weight of the 11 events; not event count or distinct key count.

**Exact frequencies:** `TreeMap` holds **exact** counts of the small dataset for comparison against CMS. Distinct key count is 7, not 44.

**Key lines:** Estimates under this seed match true frequencies for those printed keys. That agrees with the never-underestimate invariant; **do not infer CMS is always an exact Map**. Querying unseen key 500 yields 0 in this run; an unseen key can yield >0 in another run.

**Shard merge:** Sketches of even and odd events sharing the same seed/hashes had their tables summed; all counters and F1 match the sketch updated sequentially by **all 11 events**.

**Adaptive collision:** Found two keys 3 and 12 hashing to the same position in all three rows of the tiny sketch. Updating key 3 with weight 10 makes `estimate(12)=10` even though `f(12)=0`. This demonstrates **false positives from collision and post-hash key choice**.

**Random oracle QA:** 300 streams, each with 100 updates totaling **30,000 updates**; each stream queries 141 keys from 0 to 140, totaling **42,300 query checks**. Each check verifies:

```text
true_frequency(key) <= estimate(key) <= F1
```

and that merging two shards equals sequential processing. This is **QA of deterministic and merge invariants**, not a measurement that every query in every stream achieves the epsilon bound with 99% probability.

**Validation QA:** Negative updates / out-of-range keys are rejected, weight zero is a no-op, mismatched-hash merges are blocked, and overflow is caught before mutating state. These tests do not replace locking/synchronization if the application is multi-threaded.

## 12. Notes on Probability, Error, and Adaptive Queries

### 12.1. How Is "Probability 1-delta" Interpreted?

The guarantee states:

```text
For a fixed stream and a fixed query key x
that do NOT depend on the random hash choices:

Pr_hash[
  estimate(x) <= f(x)+epsilon*F1
] >= 1-delta.
```

It does not mean:

- Exactly `1-delta` percent of keys have exact estimates.
- Out of every 100 queries, strictly 1 query fails.
- A sketch initialized with one fixed seed has probability `delta` of failing on every query.
- A key chosen **after observing all hashes** retains the same guarantee as a pre-fixed key.
- All keys in `[0,p)` hold simultaneously without adjusting delta.

### 12.2. Choosing Keys Only from a Smaller Domain

If the application guarantees keys come from 0..999 and hashes are drawn ideally independently of them, each individual key retains the same proof. Yet if we want **all 1,000 keys** to satisfy the bound simultaneously with probability 0.99, apply a union bound and pick:

```text
delta_per_key = 0.01/1000 = 0.00001

depth = ceil(ln(100000))
      = 12.
```

That differs from using `depth=5` and claiming all 1,000 keys have additive error `<=epsilon F1` with 99% probability.

### 12.3. Adaptive / Adversarial Streaming

In many systems, an adversary can query many keys, observe estimates, infer hashes, or learn the seed. When keys are selected based on those values, **adaptive queries** must be modeled. A full-hash colliding pair definitely exists in any key domain large relative to signature space, even though the event "specific pair x, y collides" has low probability before knowing the hashes.

Keeping hashes secret, rotating hashes periodically, rate-limiting queries, or using mechanisms proved against adaptive adversaries may be necessary. Those are system design measures; never call a seeded PRNG secure merely because its output "looks random."

## 13. Common Mistakes

1. Using CMS as an exact counter and trusting every estimate as exact.
2. Using `max` instead of `min` across rows.
3. Confusing row count d with column count w and their accuracy roles.
4. Not specifying epsilon as **additive error relative to F1**.
5. Writing "relative error epsilon for all keys" instead of additive error `epsilon*F1`.
6. Equating total mass F1 with event count under weighted updates.
7. Confusing distinct key count with total mass F1.
8. Assuming a key with `estimate>0` must have appeared.
9. Thinking `estimate=0` can still miss positive frequency in the nonnegative/no-overflow model.
10. Feeding negative updates into a program supporting only nonnegative updates.
11. Assuming general turnstile still always has nonnegative noise from other keys.
12. Not detecting `long` overflow in counters and F1.
13. Writing some rows before catching overflow, leaving state inconsistent.
14. Using `int` for weighted totals that may exceed 2³¹−1.
15. Claiming a query runs in O(1) as d grows with delta; it is O(d).
16. Using `width=ceil(e/epsilon)` without checking the hash-family assumption of the classic bound.
17. Ignoring bias from `%width` when p is not divisible by `width` while claiming exact bucket uniformity.
18. Picking identical row hashes and still raising the probability to power `depth`.
19. Using the same `(a,b)` coefficients for all rows while calling them independent.
20. Using a fixed seed and claiming ideal independent randomness is proved.
21. Applying a point-query probability bound to a key chosen after inspecting the hashes.
22. Reading "delta=1%" as "at least 99% of all queries are exact."
23. Forgetting the union bound when wanting simultaneous guarantees over many fixed keys.
24. Choosing `width` exceeding prime field p while still applying the `2/width` bound.
25. Computing `a*key+b` in `int` and overflowing before modulo p.
26. Using arbitrary `hashCode` on Strings while citing affine-over-Fp theorems.
27. Merging two sketches merely because their width and depth match, despite different hashes.
28. Adding `estimate_A(x)+estimate_B(x)` and assuming it always equals the merged-stream estimate.
29. Allowing shards to duplicate events without accounting for double counting.
30. Failing to add `totalWeight` properly during merge.
31. Forgetting to check merge overflow before committing.
32. Switching to conservative update while keeping the linear table-addition merge proof.
33. Using CMS to find "all heavy hitters" without any candidate tracking/suggestion mechanism.
34. Treating a large estimate as proof that a key is definitely a heavy hitter.
35. Using CMS to count distinct elements instead of a suitable structure like HyperLogLog.
36. Treating CMS and Bloom filters as having identical membership semantics.
37. Failing to test unseen keys and zero-frequency keys.
38. Running only ordinary random tests without deliberate collision cases.
39. Not checking that shard merges match sequential sketch updates.
40. Not cross-checking `f(x)<=estimate(x)<=F1` against an exact `Map` on small data.
41. Not realizing a `long` counter loses exactness on overflow even if the code does not crash.
42. Assuming the current Java CMS object is thread-safe merely because `update` is short.
43. Claiming total memory is independent of key count while keeping a full-key `Map` in the candidate layer.
44. Calling space `O(1/epsilon log 1/delta)` bits while forgetting bits per counter.
45. Failing to state key domain, weight bounds, and hashing method in real deployments.

## 14. Exercises with Answers

**Exercise 1.** What question does CMS answer?

**Answer:** Estimating a key's frequency from a stream in bounded memory while allowing collision error.

**Exercise 2.** In stream `(5,3),(5,2),(8,7)`, what is `f(5)`?

**Answer:** `3+2=5`.

**Exercise 3.** In the same stream, what is `F1`?

**Answer:** `3+2+7=12`.

**Exercise 4.** How many distinct keys are in that stream?

**Answer:** 2 keys: 5 and 8.

**Exercise 5.** How many buckets does Count-Min Sketch update per event?

**Answer:** One bucket in **each** row, totaling d incremented buckets.

**Exercise 6.** With bucket values across three rows `[10,7,13]`, what is the estimate?

**Answer:** `min(10,7,13)=7`.

**Exercise 7.** If true frequency is 5, can `estimate=7` occur?

**Answer:** Yes, due to collisions, upward error of 2.

**Exercise 8.** In a nonnegative-update stream without overflow, can `estimate` be below `f(x)`?

**Answer:** No; each bucket adds `f(x)` plus nonnegative frequencies of other keys.

**Exercise 9.** If `estimate(x)=0`, can `f(x)` be 3?

**Answer:** Not in this lesson's model, since `estimate(x)>=f(x)>=0`.

**Exercise 10.** If `estimate(x)=3`, did key x definitely appear?

**Answer:** No, other keys can collide in every row.

**Exercise 11.** What is the difference between epsilon and delta?

**Answer:** Epsilon is the **additive error level relative to F1**; delta bounds the failure probability of the epsilon bound for one fixed query under the random hash model.

**Exercise 12.** If F1=1000 and epsilon=0.05, what is the additive error bound?

**Answer:** `epsilon*F1=50`.

**Exercise 13.** Does the bound 50 in Exercise 12 mean 5% relative error for a key with f=2?

**Answer:** No; an additive error of 50 is huge relative to frequency 2.

**Exercise 14.** In this lesson's version, which formula chooses width?

**Answer:** `ceil(2e/epsilon)` to apply the conservative `2/width` collision bound.

**Exercise 15.** How is depth chosen from delta?

**Answer:** `ceil(ln(1/delta))`.

**Exercise 16.** With epsilon=0.12, delta=0.01, what are width and depth?

**Answer:** Width 46, depth 5.

**Exercise 17.** How many `long` counters are in that table?

**Answer:** `46*5=230`.

**Exercise 18.** What is the storage of **just the primitive elements** of 230 `long` counters?

**Answer:** `230*8=1840 bytes`, excluding overhead and hash arrays.

**Exercise 19.** What is the time to update one key in terms of d?

**Answer:** O(d), incrementing one bucket per row.

**Exercise 20.** What is the time to query one key in terms of d?

**Answer:** O(d), reading d buckets and taking min.

**Exercise 21.** Why does Markov's inequality apply to row noise?

**Answer:** Noise is a sum of nonnegative frequencies of colliding keys, so Z≥0.

**Exercise 22.** If each row has large-noise probability ≤1/e, what bound do d independent rows yield?

**Answer:** `<=e^(-d)` for the event that all rows incur large noise.

**Exercise 23.** With delta=0.01 and d=5, roughly what is `e^-d`?

**Answer:** Roughly 0.00674, smaller than 0.01.

**Exercise 24.** Must collisions with all other keys in **the same row** be independent to add expectations?

**Answer:** No; linearity of expectation requires no independence.

**Exercise 25.** Why must the rows be independent to multiply probability bounds?

**Answer:** We need a bound on the intersection of "every row has large noise"; if rows were identical, error would not decay exponentially.

**Exercise 26.** Can two shards with the same width/depth yet different hashes be merged bucket-by-bucket?

**Answer:** No; identical columns no longer represent the same key subsets.

**Exercise 27.** Can two shards with the same hashes, width, and depth be merged?

**Answer:** Yes, add corresponding buckets and total F1 assuming no overflow; remember to handle duplicate events across shards.

**Exercise 28.** Does `estimate(A)+estimate(B)` always equal `estimate(merged)`?

**Answer:** No; row-wise min is nonlinear. Sum tables first, then take min.

**Exercise 29.** For a true heavy key `f(x)>=phi F1`, does screening by `estimate(x)>=phi F1` miss it?

**Answer:** No, since estimate≥f; yet it may produce false positives.

**Exercise 30.** Does CMS automatically know the list of all keys seen?

**Answer:** No; it stores only bucket counters and needs a candidate generator to list heavy hitters.

**Exercise 31.** For m=1000 fixed keys and overall error probability 0.01, what per-key delta should be chosen?

**Answer:** `0.01/1000=0.00001`, via union bound.

**Exercise 32.** Why does crafting key 12 after seeing it collides in every row with key 3 not refute the epsilon, delta theorem?

**Answer:** Because the theorem requires the query key/stream to be fixed independently of the hashes, whereas here the query was chosen **adaptively from the hashes**.

**Exercise 33.** How is a negative update handled in the code?

**Answer:** Throws `IllegalArgumentException` without modifying the table.

**Exercise 34.** When adding weight exceeds `Long.MAX_VALUE`, what does the code do?

**Answer:** `Math.addExact` throws `ArithmeticException` before committing, preserving prior state.

**Exercise 35.** Describe how to verify CMS using an exact oracle.

**Answer:** Generate small streams, update both an exact `Map` and CMS; over many keys, check `f(x)<=estimate(x)<=F1`, and verify shard merges match direct sequential updates over the full stream.

## 15. Implementation Checklist

- [ ] Distinguish `f(x)`, `F1`, event count, and distinct key count.
- [ ] Allow only nonnegative weighted updates in this version.
- [ ] Specify key domain and hash functions with matching probabilistic assumptions.
- [ ] Set `epsilon` for **additive error `epsilon F1`**, not relative error.
- [ ] Choose width/depth from the **collision bound of the actual hash family used**.
- [ ] Rows have independent hash coefficients in the theoretical model.
- [ ] Manage hash coefficients/seeds properly without leaking to adaptive adversaries.
- [ ] Guard against counter or F1 overflow.
- [ ] Make multi-row updates atomic on error.
- [ ] Queries take **min**, never max or sum.
- [ ] Test unseen keys, `weight=0`, and multiple updates to the same key?
- [ ] Test proving overestimation against an exact `Map`?
- [ ] Test deliberate collisions and explain probabilistic scope properly?
- [ ] On merge, enforce identical hash functions and dimensions.
- [ ] Never merge point estimates instead of adding tables then querying.
- [ ] Handle duplicate events across partitions or replays?
- [ ] If listing heavy hitters is required, include a candidate storage/suggestion mechanism?
- [ ] If simultaneous multi-query guarantees are needed, apply a suitable union bound?
- [ ] If concurrent, ensure synchronization or disjoint partitioning?
- [ ] Report memory in **bucket counts and bits per counter**, not solely epsilon, delta?

## Conclusion

Count-Min Sketch is a linear approximation structure suited for **nonnegative weighted update streams**: each update increments **one bucket per row**, and each query takes the **minimum value** among the corresponding buckets.

```text
update(x,weight>=0):
    for each row r:
        counter[r][h_r(x)] += weight

estimate(x):
    return min_r counter[r][h_r(x)].
```

The most important invariant is:

```text
estimate(x) >= f(x)
```

for all nonnegative increment-only streams, provided additions do not overflow. The accompanying probabilistic guarantee is built from **collision bounds**, **Markov's inequality**, and **independent rows**:

```text
Pr[estimate(x) > f(x)+epsilon*F1] <= delta
```

for **a fixed key and stream independent of hash randomness**; table size scales on the order of `O((1/epsilon)*log(1/delta))` counters.

To use it properly, remember **CMS is not an exact counter**, **does not list heavy hitters by itself**, **does not prove all queries hold simultaneously from a single-query bound**, and **must not merge sketches with different hashes**. In Java, overflow-safe design and testing against a `Map` oracle plus shard merges are good practices to uphold these invariants.
