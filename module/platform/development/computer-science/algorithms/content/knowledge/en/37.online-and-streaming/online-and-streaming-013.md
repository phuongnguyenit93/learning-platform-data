# Mergeable State and Multi-Partition Data Processing

In **online/streaming algorithms**, data may be too large for one array, arrive gradually over time, or be split across thousands of chunks on many machines. We often want to process each partition independently and retain only a **summary state**, then **merge those states** to obtain the same result as processing the entire dataset together.

For example, instead of reading all invoices to compute a total, each worker can store `(count, totalAmount)` for a chunk of data; those states are summed to yield the global total. Yet not every statistic merges by **averaging chunk averages**; not every merge permits **reordering chunks**; and splitting a stream into many chunks does not automatically reduce memory.

This lesson belongs to the **Online and Streaming** group of **Computer Science Algorithms**, focusing on **mergeable state/summary** and **chunked processing, streaming, parallel reduction, and MapReduce**. We build merge algebra from **identity elements and associativity**, distinguish **commutativity from order preservation**, and apply it to:
- Exact count, sum, min/max, mean, and variance;
- Frequency tables / distinct element counting;
- **Top-k** with bounded memory preserving multiplicity;
- **Contiguous run length** (prefix/suffix/best) depending on data order;
- Approximate sketches, uncertainty, and correctness when chunks arrive late or get retried.

The lesson includes a **standalone Java 17** program using `BigInteger` for integer sums and squares to prevent overflow, state-merging code, and expected stdout. Independent verification exhaustively checks **1,093 sequences of length 0..6** over `{-1,0,1}`, corresponding to **27,064 three-way splits**, testing both merge parenthesizations against direct traversal. Finite tests catch implementation bugs; **associativity proofs** establish the foundation for merging arbitrary numbers of valid chunks.

## 1. Problem: One Stream, Multiple Chunks, Multiple Workers

Given an input sequence:

\[
X=[x_0,x_1,\ldots,x_{n-1}].
\]

Data may arrive in parts:

\[
X=A\mathbin{\|}B\mathbin{\|}C,
\]

where `\|` denotes **ordered sequence concatenation**, not logical OR. A summary function `h` is **mergeable** if there exists an operator `\oplus` such that:

\[
\boxed{h(A\mathbin{\|}B)=h(A)\oplus h(B).}
\]

If there is an **empty state** `e=h([])` satisfying:

\[
e\oplus s=s\oplus e=s
\]

and the merge is **associative**:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c),
\]

then chunks can be processed and merged across different reduction trees without changing the mathematical result — provided order is preserved whenever the merge is non-commutative.

**Two key levels:**
1. **Streaming algorithm:** updates state as each record arrives; no need to retain all raw data.
2. **Mergeable algorithm:** two separately computed states can merge without replaying individual records; ideal for parallelization, checkpointing, distributed aggregation, and chunked processing.

An online-updating algorithm **does not necessarily** have a small mergeable state. For example, a structure retaining the whole history can ingest items step by step yet offers no memory benefit.

## 2. Necessary Algebra: Monoid, Not "Arbitrary Addition"

A **monoid** consists of a state set `S`, binary operation `\oplus:S×S→S`, and identity element `e`, with:
- **Closure:** merging two valid states yields a valid state;
- **Associativity:** `(a⊕b)⊕c=a⊕(b⊕c)`;
- **Identity:** `e⊕a=a⊕e=a`.

**Commutativity** `a⊕b=b⊕a` is an **extra** property, not required for a monoid.

| State | Merge operation | Identity | Associative | Commutative |
| --- | --- | --- | --- | --- |
| Count | `a+b` | 0 | Yes without overflow | Yes |
| Exact integer sum | `a+b` | 0 | Yes | Yes |
| Min / max | `min(a,b)` / `max(a,b)` | +∞ / −∞ per model | Yes | Yes |
| Set of seen values | Set union | Empty set | Yes | Yes |
| Frequency table | Add counts per key | Empty map | Yes | Yes |
| Strings | Concatenate `a||b` | Empty string | Yes | **No** |
| Multiset top-k | Take top-k of multiset union | Empty list | Yes | Yes with suitable order/ties |
| Contiguous 1s run | Merge `len,prefix,suffix,best` | Empty state | Yes | **No** |

**Fundamental merge theorem:** if `h([x])` is the singleton state and `h([])=e`, with an associative merge:

\[
h([x_0,\ldots,x_{n-1}])
=h([x_0])\oplus\cdots\oplus h([x_{n-1}]).
\]

Grouping terms into chunks and re-parenthesizing still produces the **exact same state** in exact algebra.

**Never confuse "re-parenthesizing" with "reordering":** associativity lets `(A⊕B)⊕C=A⊕(B⊕C)`, yet only commutativity allows swapping `A⊕B` into `B⊕A`. Time-ordered data often demands **preserving chunk order**.

## 3. From Single-Pass to MapReduce

A chunked processing pipeline:

1. **Partition:** split data into chunks `C_0,C_1,\ldots,C_{p-1}` by a clear rule.
2. **Map/summarize:** each worker takes a chunk and computes state `S_i=h(C_i)`.
3. **Combine/reduce:** compute `S=S_0\oplus S_1\oplus\cdots\oplus S_{p-1}`.
4. **Finalize/query:** convert `S` into the target output, e.g., `mean=sum/count` or a top-k list.

Diagram:

~~~text
Input stream
      |
  partition by offset / chunk ID
      |
   +--+------+-----------+
   |         |           |
 Chunk A   Chunk B     Chunk C
   |         |           |
 state A   state B     state C
   |         |           |
   +---- merge tree -----+
             |
      merged summary
             |
       finalize/query
~~~

If the merge is **commutative**, chunks may arrive in any order without affecting algebraic meaning. If merely **associative**, the reduction tree may re-parenthesize yet **must preserve chunk concatenation order**. For instance, "longest contiguous run" requires knowing which chunk precedes which.

Worker retries sending duplicate messages also matter: associativity and commutativity **do not prevent duplicate merges from double-counting**. Distinguish **data aggregation** from **delivery semantics**.

## 4. Simple States: Count, Sum, Min, Max

For integer sequences, use:

\[
S=(n,\Sigma,\min,\max).
\]

State of a partition:
- `n`: record count;
- `\Sigma`: sum of values;
- `min` and `max`: smallest/largest values.

Merging two non-empty states:

\[
(n_A,\Sigma_A,m_A,M_A)\oplus(n_B,\Sigma_B,m_B,M_B)
=(n_A+n_B,\Sigma_A+\Sigma_B,\min(m_A,m_B),\max(M_A,M_B)).
\]

**Empty state** uses `n=0,\Sigma=0` and **undefined min/max**. In Java, the lesson uses `Integer min,max` nullable for empty streams. Merging empty with non-empty returns the non-empty state; never compute `min(0,...)`, which breaks when all values are positive.

Example:

~~~text
A = [4,-2,7]        n=3  sum=9   min=-2 max=7
B = [7,0,3,-5]      n=4  sum=5   min=-5 max=7
C = [9,1,9]         n=3  sum=19  min=1  max=9

Merge A+B+C:        n=10 sum=33  min=-5 max=9
~~~

These values do not depend on merge parenthesization. Sums/frequencies must preserve multiplicity; 7 and 9 appear **twice** each, never deduplicating when computing record statistics.

**Complexity:** summarizing n elements takes O(n) arithmetic updates and stores O(1) numeric fields. However, exact integers grow in bit-length; O(1) state by **field count** does not mean O(1) bounded bytes forever.

## 5. Mean: Never Naively Average Chunk Averages

**Common mistake:**

~~~text
A = [0]          mean(A)=0
B = [10,20,30]   mean(B)=20

(mean(A)+mean(B))/2 = 10     // WRONG
mean(A||B) = 60/4 = 15      // RIGHT
~~~

Reason: the two chunks have **different sizes**. Means cannot be merged by taking the unweighted arithmetic average of chunk means.

Store `(n,sum)`, then compute:

\[
\mu=\frac{\Sigma}{n},\quad n>0.
\]

If only `(n,\mu)` is available, the right formula is:

\[
\mu_{A\cup B}=\frac{n_A\mu_A+n_B\mu_B}{n_A+n_B}.
\]

**Note:** formulas using `double` means can accumulate rounding error. For integer data, storing `sum` as `BigInteger` and dividing at the end with an explicit rounding mode makes verification more exact.

**Empty streams** have count 0: `mean` is **undefined**; never return 0 and pretend it is a true mean. The API should throw or return an `Optional`/absent sentinel per contract.

## 6. Exact Variance with Count, Sum, and Sum of Squares

For integer data `x_1,\ldots,x_n`, also store:

\[
Q=\sum_{i=1}^{n}x_i^2.
\]

State:

\[
S=(n,\Sigma,Q,\min,\max).
\]

`n`, `\Sigma`, and `Q` all merge via **addition**, since concatenating chunks forms the multiset union of elements. After merging, population variance is:

\[
\sigma^2=\frac{Q}{n}-\left(\frac{\Sigma}{n}\right)^2
=\frac{nQ-\Sigma^2}{n^2},\qquad n>0.
\]

Sample variance with Bessel's correction:

\[
s^2=\frac{nQ-\Sigma^2}{n(n-1)},\qquad n>1.
\]

The lesson uses `BigInteger` for `\Sigma` and `Q`, computing the numerator `nQ−\Sigma^2` **exactly**, rounding to `BigDecimal` only during **finalize**.

Full-data example:

~~~text
X = [4,-2,7,7,0,3,-5,9,1,9]
n=10
sum=33
sumSquares=315
n*sumSquares - sum^2 = 10*315 - 33^2 = 2061

mean=33/10=3.3
populationVariance=2061/100=20.61
sampleVariance=2061/90=22.9
~~~

Computing `x*x` in `int` before widening can **overflow**. In the code, `BigInteger.valueOf(x)` is constructed **before** calling `b.multiply(b)`. `Math.addExact` is used on `long` counts to catch overflow instead of silently wrapping negative.

### Warning: `sumSquares` in `double` Risks Numerical Instability

The formula `Q/n-(sum/n)^2` can suffer **catastrophic cancellation** when data has a huge mean and tiny variance. Using `BigInteger` solves **exact integer arithmetic** in this illustrative lesson, yet does not suit all floating-point streams or cases needing relative precision where samples cannot be represented exactly.

For floating-point data, use **Welford** in a single pass and **Chan–Golub–LeVeque** to merge states:

\[
S=(n,\mu,M_2),\qquad M_2=\sum_i(x_i-\mu)^2.
\]

For two non-empty groups A, B:

\[
\delta=\mu_B-\mu_A,\quad n=n_A+n_B,
\]

\[
\mu=\mu_A+\delta\frac{n_B}{n},
\]

\[
M_2=M_{2,A}+M_{2,B}+
\delta^2\frac{n_An_B}{n}.
\]

This formula is generally **more numerically stable** than subtracting two nearly equal huge numbers. Still, floating-point addition is **not bitwise associative**; different merge trees can differ by a few ULPs even though the mathematical formulas are equivalent.

## 7. Top-k: Keeping Very Few Elements While Merging Correctly

If we want only the **k largest values** allowing duplicates, each chunk need not keep all elements. We store the **top-k largest as a multiset**, without deduplicating.

Definition:

\[
Top_k(A\mathbin{\|}B)
=Top_k(Top_k(A)\uplus Top_k(B)),
\]

where `\uplus` is **multiset** union (preserving multiplicity). Any element dropped from chunk A's top-k already had at least k elements in A greater than or equal to it under the standard order; adding data from B can never force that dropped element into the global top-k. Hence merging only the two short lists suffices.

**Example:**

~~~text
A = [4,-2,7]       top3(A)=[7,4,-2]
B = [7,0,3,-5]     top3(B)=[7,3,0]
C = [9,1,9]        top3(C)=[9,9,1]

top3(A||B||C) = [9,9,7]
~~~

Both 9s appear: using a `Set` to store top-k would **lose multiplicities** and return the wrong answer.

**Complexity:** scanning m elements in a chunk with a k-element min-heap takes O(m log k) when k>0; space is O(k). Merging two top-k lists has at most 2k elements, taking O(k log k) via min-heap and final sort. `k=0` is defined to return an empty list.

**States must be compatible:** same k, same comparator, same duplicate and tie-breaking rules. For records with equal scores, deterministic output requires a stable tie-breaker like a unique ID rather than letting worker scheduling order pick the winner.

## 8. Frequency Tables and Distinct Counts

For each chunk, store the map:

\[
F_A(v)=\#\{i\in A:x_i=v\}.
\]

Merge:

\[
F_{A\cup B}(v)=F_A(v)+F_B(v).
\]

Main dataset example:

~~~text
X = [4,-2,7,7,0,3,-5,9,1,9]

frequency =
{-5=1, -2=1, 0=1, 1=1, 3=1, 4=1, 7=2, 9=2}

distinct = 8
~~~

**Distinguishing distinct from count:**
- Total records = 10;
- Keys with positive count = 8;
- The map stores counts, not merely a single `distinct(A)` integer.

Knowing only `distinct(A)` and `distinct(B)` **cannot** recover `distinct(A∪B)` exactly by simple addition, because the two chunks may share keys. For example, `A=[1,2]`, `B=[2,3]`: `distinct(A)=2`, `distinct(B)=2`, yet `distinct(A∪B)=3`, not 4.

A **set of keys** is an exact state mergeable via set union; a frequency map additionally tracks counts. Yet memory is O(D) for D distinct keys, **not a constant-size summary**. This is a critical example: "mergeable" does not imply "small."

### When Less Than O(D) Memory Is Needed

Approximate sketches exist:
- **HyperLogLog (HLL):** register array based on hashing, mergeable via register-wise `max` given **identical precision, hash, and configuration**. Distinct result is an **estimate** with statistical error; never call it exact.
- **Count–Min Sketch:** add corresponding counter tables given **identical dimensions and hash family**, estimating frequencies under matching assumptions. Has collision error; cannot store all exact frequencies in constant memory over an unbounded key domain.
- **Bloom filter:** OR-ing compatible bitsets represents combined membership, yet has **false positives** and does not directly give exact distinct counts.
- **Quantile sketches** such as KLL/t-digest: have designs supporting merges, yet quality and conditions depend on the specific sketch/implementation; never assume every sketch is mergeable or shares identical guarantees.

If two sketches with **different hash seeds/precisions** have raw bytes merged or registers added blindly, output becomes nonsense. Always record state **format version and configuration**.

## 9. A Non-Commutative State: Longest Contiguous Run of 1s

Not all streaming problems are sums, mins, or maxes. Suppose data is a 0/1 sequence and we want the **longest contiguous run of 1s**.

Each chunk must store:

\[
S=(len,prefix,suffix,best),
\]

where:
- `len`: chunk length;
- `prefix`: contiguous 1s from the **start** of the chunk;
- `suffix`: contiguous 1s reaching the **end** of the chunk;
- `best`: longest contiguous run of 1s anywhere inside the chunk.

Merging **left** chunk A and **right** chunk B:

\[
len=len_A+len_B,
\]

\[
prefix=
\begin{cases}
len_A+prefix_B & \text{if }prefix_A=len_A,\\
prefix_A & \text{otherwise},
\end{cases}
\]

\[
suffix=
\begin{cases}
len_B+suffix_A & \text{if }suffix_B=len_B,\\
suffix_B & \text{otherwise},
\end{cases}
\]

\[
\boxed{best=\max(best_A,best_B,suffix_A+prefix_B).}
\]

**Why:** the longest run of 1s in `A||B` lies wholly inside A, wholly inside B, or **crosses the boundary** between A's suffix and B's prefix. Those three cases are exhaustive.

Example:

~~~text
A = [1,1,0,1]   len=4 prefix=2 suffix=1 best=2
B = [1,1,1]     len=3 prefix=3 suffix=3 best=3
C = [0,1]       len=2 prefix=0 suffix=1 best=1

A||B||C = [1,1,0,1,1,1,1,0,1]
best = 4
~~~

The longest run **bridges the A/B boundary**: one trailing 1 in A + three leading 1s in B = 4. Merging via only `max(best_A,best_B,best_C)` would return 3 and **miss** the cross-boundary run.

### Associative Yet Non-Commutative

Take `A=[1,1]` and `B=[1,0]`:

~~~text
A||B = [1,1,1,0]    best=3
B||A = [1,0,1,1]    best=2
~~~

`Runs` state is **associative** when merged in sequence order, yet **not commutative**. Never shuffle chunks by arbitrary worker completion order when output depends on chronological order.

The **empty state** is `(0,0,0,0)` and must act as a two-sided identity. For huge lengths, use `Math.addExact` or appropriate numeric types so count/prefix/suffix never overflow.

## 10. Modifying or Inverting: Mergeable Does Not Imply Deletable

When a time window slides and an old chunk expires out of the window, mergeability does not automatically allow "subtracting a chunk":
- **Count/sum:** can be subtracted algebraically if numbers are preserved accurately.
- **Min/max:** has no general inverse from a single min value; if the min element expires, auxiliary structures (monotonic deque, multiset, blocks) are needed.
- **Top-k:** if a top-k item is deleted, the previously discarded (k+1)-th item may be needed; the top-k state alone **cannot restore** the result.
- **Exact distinct set:** deleting an item when it still exists in another chunk requires **reference counting**, not plain set union.
- **Runs:** deleting from the middle differs from trimming a prefix/suffix; contiguous chunk merging does not handle arbitrary deletions.

**Mergeability** is a contract for **appending/combining data**, not automatically **invertibility**, range updates, sliding windows, or retractions.

In event streaming, distinguish:
- **Event time** (when the event occurred) vs. **processing time** (when the system read it);
- **Late events** and watermark/window policies;
- **Checkpoints/restarts** and already-processed chunks;
- **Retried deliveries** and idempotency.

If the same chunk arrives **twice**, merging count/sum twice **double-counts**. A system needs chunk IDs/offsets, deduplication, transactional sinks, or architectural exactly-once guarantees; **associativity alone does not solve delivery semantics**.

## 11. States That Cannot Be Merged Naively

| Target | Wrong/incomplete state | Suitable state or approach |
| --- | --- | --- |
| Mean | Only chunk mean, then averaging means | `(count,sum)` or weighted `(count,mean)` |
| Variance | Averaging chunk variances | Exact `(n,sum,sumSquares)` for ints; Chan/Welford for floats |
| Exact distinct | Only per-chunk distinct count, then adding | Set union or frequency map, O(D) |
| Global top-k | Only max per chunk when k>1 | Per-chunk top-k with same k, multiset merge |
| Longest run | Only `max run` per chunk | `len,prefix,suffix,best` |
| Exact median | Only per-chunk median | Needs more info; can use approximate quantile sketch |
| Uniform reservoir sample | Merging equal-size samples and picking one uniformly | Must weight by chunk size / proved mergeable reservoir |
| Sliding window min | Storing only full-history min | Window structure / deque or recomputable blocks |
| Ordered output | Merging chunks in arbitrary completion order | Track offsets and merge in logical order |
| Record count across retries | Re-adding duplicate summary | Chunk/offset dedup, consistent semantics |

**Reservoir k=1 counterexample:** chunk A has 1 element, chunk B has 99 elements. Picking a uniform sample from A and one from B and then **choosing between the two with probability 1/2** gives A's element probability 1/2, whereas uniform sampling over 100 records requires probability 1/100. With only k=1 per chunk, you must pick the **chunk weighted by record count** and then take that chunk's sample, or use a proved mergeable reservoir design.

**Median:** keeping one median per chunk cannot reconstruct the median of the union when chunk sizes and distributions vary. **Exact quantiles** over unbounded domains can demand large memory; approximate sketches must state error bounds, assumptions, and merge configurations.

## 12. Choosing Precision: Integers, Floats, and Extremes

Numeric type selection is part of the merge contract.

**Integer overflow:** with `Integer.MAX_VALUE=2147483647`, its square already overflows `int`. Three such values produce:

~~~text
input=[2147483647,2147483647,2147483647]
sum=6442450941
sumSquares=13835058042397261827
~~~

`sumSquares` even **exceeds `Long.MAX_VALUE`**. Adding or multiplying in `long` before converting to `BigInteger` produces a corrupted value beyond saving by a later cast. The code constructs `BigInteger b=BigInteger.valueOf(x)` first and then computes `b.multiply(b)`.

**Long count overflow:** use `Math.addExact` to detect overflow rather than silently wrapping positive to negative. If a state may exceed `Long.MAX_VALUE` records, consider `BigInteger` counts or appropriate system caps.

**Double is not bitwise associative:** example in IEEE-754 `double`:

~~~text
(1e16 + (-1e16)) + 1.0 = 1.0
1e16 + ((-1e16) + 1.0) = 0.0
~~~

Because `(-1e16)+1.0` rounds to `-1e16`. This does not refute **mathematical associativity of ideal real addition**; it means **machine floating-point addition** can yield different results across merge trees. Reproducible replay needs **fixed reduction order**, numerically stable algorithms, or exact/compensated summation per requirements.

**`BigInteger` and `BigDecimal`:** `BigInteger` computes exact integers; `BigDecimal` controls rounding at finalization. Never confuse `new BigDecimal(double)` with the original decimal before it was rounded to `double`.

## 13. Associativity, Commutativity, Idempotency, and Parallel Safety

To design a `merge` actually usable in distributed systems, check:

**Closure:** merged states must share schema versions and parameters. Never merge top-3 with top-5 and silently drop one; the lesson's code throws on mismatched k.

**Associativity:** for all valid A, B, C, `merge(merge(A,B),C)` must equal `merge(A,merge(B,C))` under the defined result equivalence. This is the core requirement for reduction trees.

**Identity:** the empty chunk's state must leave any state unchanged. Empty chunks are common when partitions are skewed or a worker receives zero records.

**Commutativity:** if the system reorders chunks, is that valid? Numeric stats, frequencies, and top-k (with standard tie-breaking) are commutative; `Runs` and string concatenation are **not**.

**Idempotency:** does `merge(s,s)=s` hold? For sum/count/frequency, **no**; merging twice double-counts data. For set union, `A∪A=A`, though that alone does not make the whole pipeline exactly-once.

**Order stability:** merging via Java parallel streams or arbitrary worker completion order can alter reduction order. For non-commutative operations, preserve encounter order; for floating-point, even mathematically commutative operations can differ bitwise due to rounding.

**Sketch compatibility:** hash functions, seeds, precisions, comparators, and schema versions must match. Having a `merge` method in an API does not automatically mean states across versions can be merged.

## 14. Java 17 Program: Four Mergeable States

The program **MergeableStreamStatesDemo.java** includes four reducers:

1. **`Numeric`** — `(count,sum,sumSquares,min,max)`, exact using `BigInteger`.
2. **`TopK`** — retains k largest values as a multiset, allowing k=0.
3. **`Frequencies`** — exact frequency table, mergeable per key.
4. **`Runs`** — `(length,prefix,suffix,best)` for contiguous 1s, **must preserve order**.

Each reducer provides `merge`; `State` merges all four together. An `int[]` serves as a sample source; in real applications, `fromRange` can be replaced by a chunk reader from a file, socket, Kafka partition, or `Iterator` without holding the whole stream.

**Design rule:** states are immutable via record APIs (with immutable copies for lists/maps). This prevents bugs where a worker accidentally mutates a state shared by another merge branch. The implementation allocates some intermediate objects for clarity; performance-critical code can use mutable accumulators internally and **freeze** state at chunk boundaries.

### Full Java 17 Code

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.TreeMap;

public class MergeableStreamStatesDemo {
    static void range(int[] a, int from, int to) {
        Objects.requireNonNull(a, "data");
        if (from < 0 || to < from || to > a.length)
            throw new IllegalArgumentException("Invalid range");
    }

    // Exact numeric summary. min/max = null only if count == 0.
    record Numeric(long count, BigInteger sum,
                   BigInteger sumSquares,
                   Integer min, Integer max) {
        static Numeric empty() {
            return new Numeric(0L, BigInteger.ZERO,
                    BigInteger.ZERO, null, null);
        }

        static Numeric ofRange(int[] a, int from, int to) {
            range(a, from, to);
            long count = 0L;
            BigInteger sum = BigInteger.ZERO;
            BigInteger sq = BigInteger.ZERO;
            Integer min = null, max = null;
            for (int i = from; i < to; i++) {
                int x = a[i];
                BigInteger b = BigInteger.valueOf(x);
                count = Math.addExact(count, 1L);
                sum = sum.add(b);
                sq = sq.add(b.multiply(b));
                min = min == null ? x : Math.min(min, x);
                max = max == null ? x : Math.max(max, x);
            }
            return new Numeric(count, sum, sq, min, max);
        }

        Numeric merge(Numeric other) {
            Objects.requireNonNull(other);
            if (count == 0) return other;
            if (other.count == 0) return this;
            return new Numeric(
                    Math.addExact(count, other.count),
                    sum.add(other.sum),
                    sumSquares.add(other.sumSquares),
                    Math.min(min, other.min),
                    Math.max(max, other.max));
        }

        BigInteger varianceNumerator() {
            return BigInteger.valueOf(count)
                    .multiply(sumSquares)
                    .subtract(sum.multiply(sum));
        }

        BigDecimal mean(int scale) {
            if (count == 0)
                throw new IllegalStateException(
                        "Mean undefined for empty stream");
            return new BigDecimal(sum).divide(
                    BigDecimal.valueOf(count),
                    scale, RoundingMode.HALF_UP);
        }

        BigDecimal populationVariance(int scale) {
            if (count == 0)
                throw new IllegalStateException(
                        "Population variance undefined");
            BigInteger n = BigInteger.valueOf(count);
            return new BigDecimal(varianceNumerator())
                    .divide(new BigDecimal(n.multiply(n)),
                            scale, RoundingMode.HALF_UP);
        }

        BigDecimal sampleVariance(int scale) {
            if (count < 2)
                throw new IllegalStateException(
                        "Sample variance requires n >= 2");
            BigInteger n = BigInteger.valueOf(count);
            return new BigDecimal(varianceNumerator())
                    .divide(new BigDecimal(
                            n.multiply(n.subtract(BigInteger.ONE))),
                            scale, RoundingMode.HALF_UP);
        }
    }

    // Top-k of a MULTISET: duplicates count as occurrences.
    record TopK(int k, List<Integer> values) {
        TopK {
            if (k < 0) throw new IllegalArgumentException("k < 0");
            values = List.copyOf(values);
            if (values.size() > k)
                throw new IllegalArgumentException("Too many values");
        }

        static void offer(PriorityQueue<Integer> pq,
                          int k, int x) {
            if (k == 0) return;
            pq.offer(x);
            if (pq.size() > k) pq.poll();
        }

        static TopK fromHeap(int k, PriorityQueue<Integer> pq) {
            List<Integer> vals = new ArrayList<>(pq);
            vals.sort(Comparator.reverseOrder());
            return new TopK(k, vals);
        }

        static TopK ofRange(int[] a, int from, int to, int k) {
            range(a, from, to);
            if (k < 0) throw new IllegalArgumentException("k < 0");
            PriorityQueue<Integer> pq = new PriorityQueue<>();
            for (int i = from; i < to; i++)
                offer(pq, k, a[i]);
            return fromHeap(k, pq);
        }

        TopK merge(TopK other) {
            Objects.requireNonNull(other);
            if (k != other.k)
                throw new IllegalArgumentException(
                        "TopK parameter mismatch");
            PriorityQueue<Integer> pq = new PriorityQueue<>();
            for (int v : values) offer(pq, k, v);
            for (int v : other.values) offer(pq, k, v);
            return fromHeap(k, pq);
        }
    }

    // Exact frequency table. Uses O(number of distinct keys).
    record Frequencies(Map<Integer, Long> counts) {
        Frequencies {
            counts = Map.copyOf(counts);
        }

        static Frequencies ofRange(int[] a, int from, int to) {
            range(a, from, to);
            Map<Integer, Long> freq = new TreeMap<>();
            for (int i = from; i < to; i++) {
                freq.merge(a[i], 1L,
                        (left, right) -> Math.addExact(left, right));
            }
            return new Frequencies(freq);
        }

        Frequencies merge(Frequencies other) {
            Objects.requireNonNull(other);
            Map<Integer, Long> result = new TreeMap<>(counts);
            for (Map.Entry<Integer, Long> e
                    : other.counts.entrySet()) {
                result.merge(e.getKey(), e.getValue(),
                        (left, right) -> Math.addExact(left, right));
            }
            return new Frequencies(result);
        }

        int distinct() {
            return counts.size();
        }
    }

    // Longest consecutive run of value == 1.
    // Order matters: left.merge(right) means left || right.
    record Runs(long length, long prefix,
                long suffix, long best) {
        static Runs empty() {
            return new Runs(0, 0, 0, 0);
        }

        static Runs ofRange(int[] a, int from, int to) {
            range(a, from, to);
            Runs result = empty();
            for (int i = from; i < to; i++) {
                long bit = a[i] == 1 ? 1L : 0L;
                result = result.merge(new Runs(1, bit, bit, bit));
            }
            return result;
        }

        Runs merge(Runs right) {
            Objects.requireNonNull(right);
            long newLength = Math.addExact(length, right.length);
            long newPrefix = prefix == length
                    ? Math.addExact(length, right.prefix)
                    : prefix;
            long newSuffix = right.suffix == right.length
                    ? Math.addExact(right.length, suffix)
                    : right.suffix;
            long across = Math.addExact(suffix, right.prefix);
            long newBest = Math.max(
                    Math.max(best, right.best), across);
            return new Runs(newLength, newPrefix,
                            newSuffix, newBest);
        }
    }

    // Product of four mergeable summaries.
    record State(Numeric numeric, TopK top,
                 Frequencies frequency, Runs runs) {
        static State ofRange(int[] a, int from,
                             int to, int k) {
            range(a, from, to);
            return new State(
                    Numeric.ofRange(a, from, to),
                    TopK.ofRange(a, from, to, k),
                    Frequencies.ofRange(a, from, to),
                    Runs.ofRange(a, from, to));
        }

        State merge(State other) {
            Objects.requireNonNull(other);
            return new State(
                    numeric.merge(other.numeric),
                    top.merge(other.top),
                    frequency.merge(other.frequency),
                    runs.merge(other.runs));
        }
    }

    static int bruteBestRun(int[] a) {
        int best = 0, current = 0;
        for (int x : a) {
            current = x == 1 ? current + 1 : 0;
            best = Math.max(best, current);
        }
        return best;
    }

    static List<Integer> bruteTop3(int[] a) {
        int[] sorted = a.clone();
        Arrays.sort(sorted);
        List<Integer> out = new ArrayList<>();
        for (int i = sorted.length - 1;
                i >= 0 && out.size() < 3; i--)
            out.add(sorted[i]);
        return out;
    }

    static Map<Integer, Long> bruteFrequency(int[] a) {
        Map<Integer, Long> out = new TreeMap<>();
        for (int x : a)
            out.merge(x, 1L, (u, v) -> Math.addExact(u, v));
        return out;
    }

    static void assertDirectOracles(int[] a, State s) {
        long n = 0L;
        BigInteger sum = BigInteger.ZERO;
        BigInteger sq = BigInteger.ZERO;
        Integer min = null, max = null;
        for (int x : a) {
            n++;
            BigInteger b = BigInteger.valueOf(x);
            sum = sum.add(b);
            sq = sq.add(b.multiply(b));
            min = min == null ? x : Math.min(min, x);
            max = max == null ? x : Math.max(max, x);
        }
        Numeric expected = new Numeric(n, sum, sq, min, max);
        if (!s.numeric.equals(expected)
                || !s.top.values.equals(bruteTop3(a))
                || !s.frequency.counts.equals(bruteFrequency(a))
                || s.runs.best != bruteBestRun(a))
            throw new AssertionError("Direct oracle mismatch");
    }

    static class Checked {
        int arrays;
        int partitions;
    }

    // All arrays length 0..6 over {-1,0,1};
    // all ordered 3-way partitions, including empty chunks.
    static void enumerate(int[] a, int at, Checked checked) {
        if (at == a.length) {
            checked.arrays++;
            State full = State.ofRange(a, 0, a.length, 3);
            assertDirectOracles(a, full);

            for (int cut1 = 0; cut1 <= a.length; cut1++) {
                for (int cut2 = cut1;
                        cut2 <= a.length; cut2++) {
                    State left = State.ofRange(a, 0, cut1, 3);
                    State mid = State.ofRange(
                            a, cut1, cut2, 3);
                    State right = State.ofRange(
                            a, cut2, a.length, 3);

                    State leftGrouped =
                            left.merge(mid).merge(right);
                    State rightGrouped =
                            left.merge(mid.merge(right));
                    if (!leftGrouped.equals(rightGrouped)
                            || !leftGrouped.equals(full))
                        throw new AssertionError(
                                "Associativity/direct mismatch");
                    checked.partitions++;
                }
            }
            return;
        }

        for (int x = -1; x <= 1; x++) {
            a[at] = x;
            enumerate(a, at + 1, checked);
        }
    }

    static Checked verify() {
        Checked checked = new Checked();
        for (int n = 0; n <= 6; n++)
            enumerate(new int[n], 0, checked);

        if (checked.arrays != 1093
                || checked.partitions != 27064)
            throw new AssertionError("Unexpected case count");
        return checked;
    }

    public static void main(String[] args) {
        int[] data = {4,-2,7,7,0,3,-5,9,1,9};
        State a = State.ofRange(data, 0, 3, 3);
        State b = State.ofRange(data, 3, 7, 3);
        State c = State.ofRange(data, 7, 10, 3);
        State merged = a.merge(b).merge(c);
        State regrouped = a.merge(b.merge(c));
        State whole = State.ofRange(data, 0, data.length, 3);

        Numeric n = merged.numeric();
        System.out.println("data=" + Arrays.toString(data));
        System.out.println("chunks.counts="
                + Arrays.toString(new long[]{
                    a.numeric().count(),
                    b.numeric().count(),
                    c.numeric().count()}));
        System.out.println("chunks.sums="
                + Arrays.asList(
                    a.numeric().sum(),
                    b.numeric().sum(),
                    c.numeric().sum()));
        System.out.println("merge.equalDirect="
                + merged.equals(whole));
        System.out.println("merge.associativeExample="
                + merged.equals(regrouped));
        System.out.println("numeric.count=" + n.count());
        System.out.println("numeric.sum=" + n.sum());
        System.out.println("numeric.sumSquares=" + n.sumSquares());
        System.out.println("numeric.min=" + n.min());
        System.out.println("numeric.max=" + n.max());
        System.out.println("numeric.mean4="
                + n.mean(4).toPlainString());
        System.out.println("numeric.populationVariance4="
                + n.populationVariance(4).toPlainString());
        System.out.println("numeric.sampleVariance4="
                + n.sampleVariance(4).toPlainString());
        System.out.println("top3=" + merged.top().values());
        System.out.println("frequency="
                + new TreeMap<>(merged.frequency().counts()));
        System.out.println("distinct="
                + merged.frequency().distinct());

        State empty = State.ofRange(data, 0, 0, 3);
        System.out.println("empty.identity="
                + empty.merge(merged).equals(merged)
                + ","
                + merged.merge(empty).equals(merged));
        System.out.println("empty.meanUndefined="
                + (empty.numeric().count() == 0));

        int[] bits = {1,1,0,1,1,1,1,0,1};
        Runs ra = Runs.ofRange(bits, 0, 4);
        Runs rb = Runs.ofRange(bits, 4, 7);
        Runs rc = Runs.ofRange(bits, 7, 9);
        Runs combined = ra.merge(rb).merge(rc);
        System.out.println("runs.chunkBest="
                + Arrays.toString(new long[]{
                    ra.best(), rb.best(), rc.best()}));
        System.out.println("runs.combinedBest="
                + combined.best());
        System.out.println("runs.associative="
                + combined.equals(ra.merge(rb.merge(rc))));

        Runs x = Runs.ofRange(new int[]{1,1}, 0, 2);
        Runs y = Runs.ofRange(new int[]{1,0}, 0, 2);
        System.out.println("runs.orderMatters="
                + !x.merge(y).equals(y.merge(x)));
        System.out.println("runs.AB.best=" + x.merge(y).best());
        System.out.println("runs.BA.best=" + y.merge(x).best());

        int high = Integer.MAX_VALUE;
        Numeric extreme = Numeric.ofRange(
                new int[]{high,high,high}, 0, 3);
        System.out.println("extreme.sum=" + extreme.sum());
        System.out.println("extreme.sumSquares="
                + extreme.sumSquares());

        Checked checked = verify();
        System.out.println("verified.arrays=" + checked.arrays);
        System.out.println("verified.partitions="
                + checked.partitions);
        System.out.println("verification=PASS");
    }
}
~~~

Save file as **MergeableStreamStatesDemo.java**, compile and run on **JDK 17 or newer**:

~~~bash
javac MergeableStreamStatesDemo.java
java MergeableStreamStatesDemo
~~~

### Expected Output

~~~text
data=[4, -2, 7, 7, 0, 3, -5, 9, 1, 9]
chunks.counts=[3, 4, 3]
chunks.sums=[9, 5, 19]
merge.equalDirect=true
merge.associativeExample=true
numeric.count=10
numeric.sum=33
numeric.sumSquares=315
numeric.min=-5
numeric.max=9
numeric.mean4=3.3000
numeric.populationVariance4=20.6100
numeric.sampleVariance4=22.9000
top3=[9, 9, 7]
frequency={-5=1, -2=1, 0=1, 1=1, 3=1, 4=1, 7=2, 9=2}
distinct=8
empty.identity=true,true
empty.meanUndefined=true
runs.chunkBest=[2, 3, 1]
runs.combinedBest=4
runs.associative=true
runs.orderMatters=true
runs.AB.best=3
runs.BA.best=2
extreme.sum=6442450941
extreme.sumSquares=13835058042397261827
verified.arrays=1093
verified.partitions=27064
verification=PASS
~~~

### Reading the Results Correctly

- `merge.equalDirect=true` confirms three chunk states merge to the same result as processing the entire sample array. That is **one example**, not by itself a theorem for all chunks.
- `merge.associativeExample=true` checks both parenthesizations on the sample dataset.
- `numeric.mean4=3.3000` is `33/10` rounded to four decimal places; not the "average of three chunk means."
- `numeric.populationVariance4=20.6100` differs from `numeric.sampleVariance4=22.9000` due to differing denominators.
- `top3=[9,9,7]` keeps **two occurrences of 9**, true multiset behavior.
- `frequency` gives 8 distinct values, while the sum of counts is 10.
- `empty.identity=true,true` confirms the empty state is a **two-sided** merge identity in the example.
- `runs.chunkBest=[2,3,1]` is insufficient if taking individual maxima: the global answer is **4** by bridging chunk boundaries.
- `runs.orderMatters=true` highlights **non-commutativity**, even though merging is associative.
- `extreme.sumSquares` exceeds `Long.MAX_VALUE`, showing why the code uses `BigInteger`.
- `verified.partitions=27064` is the count of three-way splits tested over all 1,093 small arrays; it does not claim to have tested all infinite sequences or distributed topologies.

## 15. Exhaustive Verification of 27,064 Partitions

`verify()` generates **every** sequence of length `n=0..6` over the three-value domain `{-1,0,1}`:

\[
\sum_{n=0}^6 3^n
=1+3+9+27+81+243+729
=\boxed{1093}.
\]

For a sequence of length n, picking two cut points `0≤cut1≤cut2≤n` splits it into **three contiguous chunks**, allowing empty chunks. The count of ways is:

\[
\binom{n+2}{2}.
\]

Total partitions across all sequences:

\[
\sum_{n=0}^{6}3^n\binom{n+2}{2}
=1+9+54+270+1215+5103+20412
=\boxed{27064}.
\]

For every split `A||B||C`:
1. Build states A, B, C independently.
2. Compare `(A⊕B)⊕C` and `A⊕(B⊕C)` by **record equality**.
3. Compare that state with a state built by a **single full pass over the data**.
4. Cross-check top-3, frequency table, and longest run of 1s against direct-scan/sort oracles.
5. Covers **n=0**, empty chunks at start/middle/end, duplicate values, negatives, zeros, all 1s, scattered 1s, and long cross-boundary runs.

Independent result: **1,093 sequences**, **27,064 partitions**, **0 discrepancies** for proper ordered merging.

This is a **small-domain exhaustive property-based test**. It is far stronger than checking a few random examples, yet does not replace **algebraic proofs** for all n, all `int` values, or real distributed systems with network faults.

### Separate Extreme-Value Checks

Three maximum integers verify exact `sumSquares` beyond `long`. **Top-k with duplicates** checks no deduplication; empty state checks identity. For production systems, also test count overflow, serialization, multi-node/JVM runs, retries, huge inputs, and schema consistency.

## 16. Why Are These Merges Correct?

### 16.1. Count, Sum, `sumSquares`

Concatenation has record count equal to the sum of the two chunks. Value sum and sum of squares are likewise **sums over disjoint parts**, so field-wise addition is valid. Exact integer addition is associative and commutative, forming a monoid with zero. `BigInteger` prevents overflow on sum fields; count uses `long` with `Math.addExact`.

Min/max behave similarly since min/min and max/max are associative. Empty chunks must be handled specially to avoid mistaking "empty min" for 0.

### 16.2. Top-k

Suppose an element x was dropped from chunk A's top-k. Within A there exist at least k occurrences ordered greater than or equal to x (with standard tie-breaking if needed), so x cannot be a **mandatory** member of the global top-k when B is added. Thus only A's top-k and B's top-k are needed to find the combined top-k. Iterating `Top_k(Top_k(A)⊎Top_k(B))` scales to many chunks; the empty state is the empty list.

### 16.3. Frequencies

For each key v, occurrences in `A||B` equal occurrences in A plus occurrences in B. Thus key-wise map addition is exact and commutative. Distinct count after merging is the **number of keys with positive count**, not the sum of chunk distinct counts.

### 16.4. Runs

Every contiguous run of all 1s lies wholly in A, wholly in B, or crosses the boundary with length `suffix_A+prefix_B`. The merge formula accounts for all three cases. State `(len,prefix,suffix,best)` captures everything needed when appending another segment; since both parenthesizations represent the same sequence `A||B||C`, mathematical results match. Swapping A and B represents a **different sequence**, so order must never be flipped arbitrarily.

## 17. Complexity and Memory Trade-offs

| State | Build on m elements | Merge two states | Memory per state |
| --- | --- | --- | --- |
| Count/sum/min/max/sumSquares | O(m) arithmetic updates | O(1) fields and big-int adds | O(1) fields, bit-length grows |
| Mean via `(n,sum)` | O(m) | O(1) big-int ops | O(1) fields |
| Top-k via heap | O(m log k), k>0 | O(k log k) | O(k) |
| Exact frequency map | O(m log D) with `TreeMap` | O(D log D) typical | O(D) |
| Exact distinct set | O(m log D) with `TreeSet` | O(D log D) typical | O(D) |
| Runs `len,prefix,suffix,best` | O(m) | O(1) | O(1) fields |
| Exact full-data oracle | O(m) reads | May take O(m) to concatenate | O(m) |
| Compatible HLL/sketch | Depends on sketch | Depends on register count | Small/fixed per config, **approximate** |

**Distinguish bit-arithmetic cost:** with `BigInteger`, additions/multiplications are not O(1) in bit-length; the table lists O(1) by **field count / structural properties**. In the illustrative code, building `Runs` from singleton records and `TopK` via heaps prioritizes **verifiability** over allocation tuning; performance-critical code should benchmark, cut object churn, and use suitable reducers.

**Not every statistic has a constant-size summary.** Exact median, exact distinct count, or frequency tables can require memory scaling with record/key counts; state clearly whether **exact or approximate** is required alongside memory budgets.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Averaging chunk averages | Wrong when chunk sizes differ | Merge count and sum |
| Computing variance by averaging chunk variances | Misses inter-group mean differences | Merge exact raw moments or Chan |
| Computing `x*x` in `int` before widening | Overflows right at multiplication | `BigInteger` before multiplying |
| Unchecked `long` count overflow | Negative/wrong counts | `Math.addExact` or `BigInteger` count |
| Using `min=0` for empty state | Wrong on all-positive sequences | `null`/`Optional` or proper identity |
| Merging top-k via `Set` | Drops duplicate occurrences | Multiset / k-sized min-heap |
| Arbitrarily merging top-3 with top-5 | Violates spec | Validate k/schema compatibility |
| Adding `distinct(A)+distinct(B)` | Double-counts shared keys across chunks | Set/map union |
| Treating frequency map as O(1) memory | Grows with key count | Budget O(D) or approximate sketch |
| Keeping only `best` run per chunk | Misses cross-boundary runs | `len,prefix,suffix,best` |
| Reordering chunks when merging `Runs` | Computes wrong sequence | Track offsets and preserve order |
| Mistaking associativity for commutativity | Scrambles ordered data | Check commutativity separately |
| Thinking merge implies deletion | Min/top-k hard to invert | Design dedicated sliding-window structure |
| Merging retried chunk twice | Double-counts count/sum | Dedup/idempotency/offsets |
| Merging HLLs with mismatched seeds/precisions | Incompatible states | Validate version/hash/precision |
| Merging two reservoirs by 50/50 coin flip | Biased when chunk sizes differ | Weight by chunk sizes / proved merge |
| Assuming `double` addition is bitwise associative | Output varies by reduction tree | Fixed reduction order or suitable arithmetic |
| Small test results = general proof | Misses uncovered inputs | Prove invariants + test |
| Skipping empty chunk handling | Null/mean divide-by-0 or broken identity | Define empty state explicitly |
| Benchmarking only on one machine | Misses distributed overhead | Measure CPU, memory, network, GC, throughput |

## 19. Exercises with Answers

**Exercise 1.** When is a summary considered mergeable?

*Answer:* When a valid state merge operation exists such that `h(A||B)=h(A)⊕h(B)`; stable multi-tree reduction also requires associativity and an identity element.

**Exercise 2.** How do associativity and commutativity differ?

*Answer:* Associativity changes **parenthesization** without altering order; commutativity allows **swapping two operands**.

**Exercise 3.** Is string concatenation associative? Is it commutative?

*Answer:* Associative yes, commutative no. `"ab"+"cd"` differs from `"cd"+"ab"`.

**Exercise 4.** What should the empty state for count/sum be?

*Answer:* `(0,0)`, the field-wise additive identity.

**Exercise 5.** For min over an empty stream, is `min=0` correct?

*Answer:* Not for all-positive data; represent absent value or +∞ appropriately.

**Exercise 6.** `A=[0]`, `B=[10,20,30]`. What does unweighted averaging of the two means yield, and what is the true mean?

*Answer:* Wrongly gives 10; true overall mean = 15.

**Exercise 7.** What is the minimal state for exact mean of integer data?

*Answer:* Exact count and exact sum; divide at the end.

**Exercise 8.** For `[4,-2,7,7,0,3,-5,9,1,9]`, what are n and sum?

*Answer:* n=10, sum=33.

**Exercise 9.** What is `sumSquares` of Exercise 8's data?

*Answer:* 315.

**Exercise 10.** What is population variance of Exercise 8?

*Answer:* `(10·315−33²)/10²=20.61`.

**Exercise 11.** What is sample variance of Exercise 8?

*Answer:* `2061/(10·9)=22.9`.

**Exercise 12.** Why not merge variance by averaging chunk variances?

*Answer:* Misses differences between group means; use exact raw moments or Chan's formula.

**Exercise 13.** For three `Integer.MAX_VALUE` numbers, what is `sumSquares`?

*Answer:* `13835058042397261827`, exceeding `Long.MAX_VALUE`.

**Exercise 14.** What is top-3 of Exercise 8's data keeping multiplicity?

*Answer:* `[9,9,7]`.

**Exercise 15.** Why would using a `HashSet` for top-3 fail?

*Answer:* A `Set` drops duplicates, whereas occurrence-based top-k must retain them.

**Exercise 16.** What is distinct count of Exercise 8?

*Answer:* 8.

**Exercise 17.** Why is `distinct(A)+distinct(B)` not the union distinct count?

*Answer:* A key can appear in both A and B; deduplication/union is needed.

**Exercise 18.** By what operation do frequency maps merge?

*Answer:* Adding counts per key, keeping keys appearing on only one side.

**Exercise 19.** Does an exact frequency map use O(1) memory?

*Answer:* No; O(D) for D distinct keys.

**Exercise 20.** When can HLL states merge?

*Answer:* When hash seed/algorithm, precision, and format match compatibly; output remains an estimate.

**Exercise 21.** To find longest consecutive ones, is keeping only `best` per chunk enough?

*Answer:* No; `len,prefix,suffix` are also needed to detect cross-boundary runs.

**Exercise 22.** With `A=[1,1,0,1]`, `B=[1,1,1]`, `C=[0,1]`, what is global best?

*Answer:* 4, from A's suffix of one 1 joining B's prefix of three 1s.

**Exercise 23.** Is the `Runs` state commutative?

*Answer:* No; `A||B` and `B||A` can yield different `best` values.

**Exercise 24.** With `A=[1,1]`, `B=[1,0]`, what are `best(A||B)` and `best(B||A)`?

*Answer:* 3 and 2.

**Exercise 25.** Why must an empty chunk have a valid summary?

*Answer:* Skewed partitions can produce empty chunks; the empty state serves as identity, leaving reductions unchanged.

**Exercise 26.** Is merging a count summary twice idempotent?

*Answer:* No; counts get doubled. Retries require dedup or exactly-once semantics.

**Exercise 27.** Why can't an old chunk's min simply be subtracted from the global min?

*Answer:* If the old chunk held the min, the state kept no next-smallest candidate; auxiliary structures are needed.

**Exercise 28.** With reservoir k=1 from chunks of size 1 and 99, is picking one of the two samples with probability 1/2 uniform?

*Answer:* No; the tiny chunk's element gets probability 1/2 instead of 1/100. Must weight by chunk size or use a valid merge algorithm.

**Exercise 29.** In `double` arithmetic, why can `(a+b)+c` differ from `a+(b+c)`?

*Answer:* Rounding occurs at each addition; e.g., `a=1e16,b=-1e16,c=1` yields 1 vs. 0.

**Exercise 30.** What is gained and lost by using `BigInteger` for `sumSquares`?

*Answer:* Avoids overflow and gives exact integer results; operation cost and bit-width grow with data size and magnitudes.

**Exercise 31.** How many sequences of length 0..6 exist over three values?

*Answer:* `1+3+...+3^6=1093`.

**Exercise 32.** In how many ways can a length-n sequence be split into three contiguous chunks (allowing empty)?

*Answer:* `C(n+2,2)`, choosing two non-decreasing cut positions.

**Exercise 33.** How many total partitions were tested across the lesson's 1,093 sequences?

*Answer:* 27,064.

**Exercise 34.** Do 27,064 passing tests replace a general associativity proof?

*Answer:* No; they verify only tested small inputs. Algebraic proof applies generally.

**Exercise 35.** When must chunk order be preserved in parallel reduction?

*Answer:* Whenever the merge is non-commutative or the problem requires encounter order; e.g., `Runs` or string concatenation.

**Exercise 36.** Does matching sketch configuration guarantee a retried chunk merged twice won't corrupt results?

*Answer:* Not automatically; check merge idempotency and delivery semantics. Sum/count get double-counted.

**Exercise 37.** Why is exact median hard to summarize via one median per chunk?

*Answer:* Per-chunk medians lose rank-position details upon concatenation; more info or bounded approximate sketches are needed.

**Exercise 38.** What is the minimum data count needed for sample variance?

*Answer:* n≥2; when n<2, sample variance with denominator n−1 is undefined.

## 20. Pre-Implementation Checklist

1. Identify the target query and the summary state that **truly retains enough information**.
2. Write out `h(A||B)=h(A)⊕h(B)` before coding.
3. Prove **associativity** and define the **empty state**.
4. Check **commutativity** separately; if absent, preserve chunk order/offsets.
5. Determine whether duplicate merges are idempotent or need exactly-once dedup.
6. For mean, store count+sum; for variance, use exact raw moments or Chan/Welford as appropriate.
7. For top-k, preserve duplicate occurrences, identical k, comparator, and deterministic tie-breaking.
8. For exact distinct/frequency, document O(D) memory scaling.
9. For sketches, verify seed/hash/precision and label **approximate + error bounds**.
10. For large integers, avoid overflow before widening; pick appropriate numeric types.
11. For floating-point, avoid assuming bitwise associativity across reduction trees.
12. Test empty input, all-equal, negatives, duplicates, varying chunk lengths, and long boundaries.
13. For ordered states, test that reversed concatenation can produce different outputs.
14. For sliding windows, distinguish merge from inverse/retract.
15. For retries, late events, and checkpoints, design delivery semantics and watermarks.
16. Benchmark actual memory, throughput, latency, network, and serialization costs.
17. Use independent/exhaustive small-domain oracles alongside general proofs.
18. Document assumptions, reducer configs, state formats, and implementation versions.

## Summary

A **mergeable state** turns large datasets into summaries whose merge operation **preserves the semantics of data concatenation**. **Associativity** and an **identity element** enable parallel reduction trees; **commutativity** is required only if chunk order may change. Adding count/sum, merging frequency maps, taking top-k of a multiset union, and prefix/suffix states for longest runs are structurally distinct examples united by the same algebra.

Safe implementations distinguish **exact states** from **approximate sketches**, **mergeable** from **invertible**, **associative** from **commutative**, and **valid merge logic** from **valid delivery semantics**. The Java 17 program demonstrates exact integer summaries via `BigInteger`, duplicate-preserving top-k, exact frequencies, and order-sensitive `Runs` state; **27,064 chunk partitions** are independently verified, while general correctness rests on algebra.

When designing a streaming algorithm or MapReduce pipeline, the first question should be: **"What exact information must I retain so the merged result matches processing the entire dataset?"** — and only then select partitioning, state structures, merge protocols, and operational safeguards.
