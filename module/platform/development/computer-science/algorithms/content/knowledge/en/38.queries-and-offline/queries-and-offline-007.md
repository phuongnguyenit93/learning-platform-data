# Sparse Tables for Static Queries with Compatible Operations

**Topic:** Computer Science Algorithms · Queries and Offline

## 1. The problem: an immutable array and very many range questions

Given an array \(a[0..n-1]\). After building a data structure, we must answer many queries on **contiguous ranges** \(a[l..r]\), using **0-based indexing with both endpoints inclusive**.

Examples include:

- **Range Minimum Query (RMQ):** minimum value in the range.
- **Range Maximum Query:** maximum value in the range.
- **Range GCD Query:** greatest common divisor of the elements.
- **Range Bitwise AND/OR:** bitwise combination of all elements.
- **Range Sum/XOR:** sum or XOR of all elements.

If every query scans from l to r, the cost is `O(r−l+1)`, worst case **O(n)**. When the array never changes and the number of queries Q is large, total cost can approach **O(nQ)**.

A **sparse table** preprocesses ranges whose lengths are powers of 2. For compatible operations, it answers every query in **O(1)** after **O(n log n)** preprocessing and memory.

However, the **"compatible operation" condition is crucial**:

- **Associativity** lets adjacent ranges merge without depending on parenthesization.
- **Idempotence** lets overlapping data be counted repeatedly without changing the result.
- O(1) querying via **two overlapping blocks** in a classic sparse table requires suitable properties—typically **associative + idempotent**.
- For **sum/XOR**, two overlapping blocks double-count elements, making that query method **wrong**. You can still use the power-of-2 table by decomposing into **disjoint** blocks in O(log n), or use a **disjoint sparse table** supporting any associative merge in O(1) query time.

This lesson implements all three approaches, proves correctness, and provides a **complete Java 17 program**.

## 2. Which operations are compatible?

Suppose we want to compute:

\[
a[l]\circ a[l+1]\circ\cdots\circ a[r].
\]

For merging subranges to make sense, \(\circ\) needs **associativity**:

\[
(x\circ y)\circ z=x\circ(y\circ z).
\]

Then we can precompute half-segments and combine them cleanly.

### 2.1. Idempotence

An operation \(\circ\) is **idempotent** when:

\[
\boxed{x\circ x=x}
\]

for all intermediate result values in the chosen domain.

Examples:
- `min(x,x)=x`.
- `max(x,x)=x`.
- `gcd(x,x)=x` with `gcd` normalized to nonnegative integers.
- `x AND x=x`.
- `x OR x=x`.

Addition is not idempotent, since `x+x` generally differs from `x`. XOR is not idempotent in this sense, since `x XOR x=0`. Integer multiplication is also not idempotent across its domain.

### 2.2. Selection table

| Operation | Associative? | Idempotent? | O(1) two overlapping blocks? |
|---|---|---|---|
| Minimum | Yes | Yes | **Correct** |
| Maximum | Yes | Yes | **Correct** |
| Normalized GCD | Yes | Yes | **Correct** |
| Bitwise AND | Yes | Yes | **Correct** |
| Bitwise OR | Yes | Yes | **Correct** |
| Mathematical integer sum | Yes | No | **Wrong if blocks overlap** |
| XOR | Yes | No | **Wrong if blocks overlap** |
| Product | Yes | Not in general | **Wrong if blocks overlap** |
| Ordered string concatenation | Yes | Not in general | Do not use overlapping blocks |
| Subtraction | **No** | No | Cannot build/merge via associative rule |
| Arithmetic mean of two numbers | **No** in general | Yes for `x=x` | Not eligible |

**An insufficient condition:** `average(x,y)=(x+y)/2` satisfies `average(x,x)=x` yet is not associative; thus arbitrary-length intervals cannot combine this way. To compute a range average, store **`(sum,count)`** and divide afterward; that is a different associative object.

**Commutativity** (`x◦y=y◦x`) usually holds for min/max/gcd/AND/OR, yet is not algebraically mandatory for the two-overlapping-block proof once the operation is **associative + idempotent** and we preserve merge order. For instance, an operation on ordered objects can be associative/idempotent without being commutative. Always separate **associativity, idempotence, and commutativity** when implementing.

### 2.3. Cost of each combine step

O(1) query bounds assume \(\circ\) runs in **O(1)** in the data model. For instance, `min` of two `long`s is O(1) on machines with matching word size.

If \(\circ\) is **concatenating two strings and returning the full string**, the number of merges may be O(1), yet constructing the output string costs proportional to **output length**. Do not claim O(1) wall-clock query time in that case.

With Java `long` and mathematical addition, watch for **overflow**: the demo uses `Math.addExact` so it never silently produces wrong sums. If true sums exceed `long`, `BigInteger` or tighter input bounds are needed.

## 3. Building a classic sparse table

Definition:

\[
\boxed{st[k][i]=
a[i]\circ a[i+1]\circ\cdots\circ a[i+2^k-1]}.
\]

It stores the result of the segment starting at i of length \(2^k\), whenever the segment lies inside the array.

Base case:

\[
st[0][i]=a[i].
\]

Transition:

\[
\boxed{
st[k][i]=
st[k-1][i]\circ st[k-1][i+2^{k-1}]
}.
\]

Both consecutive halves have length \(2^{k-1}\) and do not overlap. Thus **building the table** requires associativity, not yet idempotence.

### 3.1. Illustration on an 8-element array

Consider:

~~~text
index   0  1  2  3  4  5  6  7
value   5  2  7  2  9  1  4  6
~~~

With `min`:

- `st[0]` stores individual values.
- `st[1][i]` is the min of segments of length 2.
- `st[2][i]` is the min of segments of length 4.
- `st[3][0]` is the min of all 8 elements.

Valid cells table:

| k | Length `2^k` | Results of segments with valid start indices |
|---:|---:|---|
| 0 | 1 | 5, 2, 7, 2, 9, 1, 4, 6 |
| 1 | 2 | 2, 2, 2, 2, 1, 1, 4 |
| 2 | 4 | 2, 2, 1, 1, 1 |
| 3 | 8 | 1 |

Examples:
- `st[1][2]=min(7,2)=2`.
- `st[2][2]=min(7,2,9,1)=1`.
- `st[3][0]=1`.

For `n>0`, the number of levels is \(\lfloor\log_2 n\rfloor+1\). Each level stores at most n entries, so:

\[
\boxed{\text{Preprocessing } O(n\log n),\quad\text{memory }O(n\log n)}.
\]

A compact implementation allocates only \(n-2^k+1\) valid entries per level instead of n. The Java code chooses this for both classic tables.

## 4. O(1) query when the operation is associative + idempotent

Given query `[l,r]` of length:

\[
L=r-l+1.
\]

Choose:

\[
k=\lfloor\log_2 L\rfloor,\qquad s=2^k.
\]

Since \(s\le L<2s\), the two length-s segments:

\[
A=[l,l+s-1],
\qquad
B=[r-s+1,r]
\]

**cover all of `[l,r]`**, even though they may **overlap**. Because the operation is idempotent, repeating elements does not change the result.

Therefore:

\[
\boxed{
answer(l,r)=st[k][l]\circ st[k][r-s+1]
}.
\]

Only **two table lookups and one merge**: O(1) per query.

### 4.1. Detailed correctness proof, not just memorizing the formula

Segments A and B cover `[l,r]`. Let:
- P be the part lying only on the left.
- T be the **intersection** of A and B.
- S be the part lying only on the right.

A's result has the form `P◦T`, and B's result has the form `T◦S` (omitting any empty part).

Combining both results in order:

\[
(P\circ T)\circ(T\circ S)
=P\circ(T\circ T)\circ S.
\]

**Associativity** allows regrouping parentheses; **idempotence** gives \(T\circ T=T\), where T here is the **merged result** of the intersection.

Hence:

\[
P\circ T\circ S
\]

is the exact result for `[l,r]`.

**Both properties matter:** associativity to build/merge segments; idempotence to cancel double-counting of the intersection.

### 4.2. A segment of exact length `2^k`

When `L=s`, the two blocks `[l,l+s−1]` and `[r−s+1,r]` **overlap completely**. The formula returns \(x\circ x=x\). This works for min/max/gcd yet doubles sums. Never think "only partial overlap breaks sum"; **complete** overlap breaks sum too.

### 4.3. RMQ queries in the example

On `[5,2,7,2,9,1,4,6]`:
- `min[0,7]=1`.
- `min[1,4]=2`.
- `min[2,5]=1`.
- `min[3,3]=2`.
- `min[5,7]=1`.

For `[2,5]`, `L=4` so `k=2`, and two length-4 blocks coincide: `min(st[2][2],st[2][2])=1`, correct.

For `[0,2]`, `L=3`, `k=1`, and `[0,1]` and `[1,2]` share index 1. `min(min(5,2),min(2,7))=2` remains right because min is idempotent.

## 5. Precomputing logs for true O(1) queries

Avoid floating-point log calls per query. Use an array:

\[
lg[1]=0,\qquad
lg[i]=lg[\lfloor i/2\rfloor]+1\quad(i\ge2).
\]

Then `lg[i]` equals \(\lfloor\log_2 i\rfloor\) and is precomputed in **O(n)** before queries.

Example:

| i | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `lg[i]` | 0 | 1 | 1 | 2 | 2 | 2 | 2 | 3 |

Remember:
- `L=r−l+1`, **not `r−l`**.
- Queries with `r<l` are disallowed in this API.
- Do not use `lg[0]` to represent an empty range; the code rejects empty ranges.
- Some implementations compute `k` via `31−Integer.numberOfLeadingZeros(L)`, also O(1) for positive `int` in Java.

## 6. Why not use two overlapping blocks for SUM?

Consider:

~~~text
a[0..2] = [5, 2, 7]
True sum = 5 + 2 + 7 = 14
~~~

Length `L=3`, choosing `k=1` gives block length 2:
- Left block `[0,1]`: sum `5+2=7`.
- Right block `[1,2]`: sum `2+7=9`.

Applying the RMQ formula:

\[
7+9=16
\]

counts `a[1]=2` **twice**.

\[
\boxed{16\ne14}.
\]

Same issue for:
- XOR: overlapping elements are XORed twice and **cancel out**.
- Product: overlapping elements are **multiplied twice**.
- String concatenation: overlapping content is duplicated.

Associativity **alone is not enough** for the two-overlapping-block query. This is a common design bug when taking RMQ min code and swapping `Math.min` for `+` without changing the query method.

### 6.1. "Can SUM still use a sparse table?"

**Yes**, by changing how queries work:
1. Build the same table `st[k][i]` for lengths `2^k`, since addition is associative.
2. Split `[l,r]` into **disjoint power-of-2 blocks**.
3. Sum each block's entry **once**.

At most O(log L) blocks are used, corresponding to the 1-bits in the binary representation of L. Query complexity becomes O(log n), no longer two-block RMQ O(1).

## 7. Disjoint binary decomposition for associative operations

Given `[l,r]` of length L. Sweep left to right:
1. Take `k=floor(log2 L)`, the largest size `s=2^k≤L`.
2. Merge `st[k][currentStart]`.
3. Advance `currentStart` by `s`; decrease `L` by `s`.
4. Repeat while `L>0`.

The consecutive blocks are **disjoint** and cover the range exactly.

Example `sum[1,5]` on the sample array:
- `[1,5]` has 5 elements.
- Splits into `[1,4]` of length 4 and `[5,5]` of length 1.
- `Sum[1,4]=2+7+2+9=20`.
- `Sum[5,5]=1`.
- Result 21.

For `[0,2]`, splits into `[0,1]` of length 2 and `[2,2]` of length 1, yielding `7+7=14`. No element is added twice.

Each iteration drops the highest set bit of the remaining length, so there are O(log n) iterations.

### 7.1. Commutativity is not needed if order is preserved

If \(\circ\) is associative yet **noncommutative** (such as fixed-size matrix multiplication), blocks must be merged **in strict left-to-right order**. Reversing block order can produce wrong results.

Binary decomposition with the `currentStart` pointer naturally preserves order. It relies only on **associativity**, not commutativity.

### 7.2. If the operation lacks an identity element

For sum, start `accumulator=0` since `0+x=x+0=x`. For min, identity can be `+∞` if the domain accepts it. For an **associative semigroup without an obvious identity**, initialize the accumulator with the first block's result and merge subsequent blocks instead of inventing a faulty identity.

## 8. For SUM, Prefix Sums are even better

Although sums can be computed via sparse table decomposition in O(log n), a **prefix sum** is usually simpler and faster for static sum queries.

Define:

\[
prefix[0]=0,
\qquad
prefix[i+1]=prefix[i]+a[i].
\]

Then:

\[
\boxed{
sum(l,r)=prefix[r+1]-prefix[l]
}.
\]

- Preprocessing O(n).
- Memory O(n).
- Query O(1).

Why does this work? Integer addition has **subtraction as its inverse**. Prefix `0..l−1` cancels cleanly from prefix `0..r`.

For XOR, the same works because `x XOR x=0`; prefix XOR gives O(1) queries.

However, for **min/max**, no inverse cancels an arbitrary prefix; from `min(a[0..r])` and `min(a[0..l−1])`, you cannot deduce `min(a[l..r])`. That is why min sparse tables remain essential.

### 8.1. Prefix sums and overflow

When using `long`, a prefix total may exceed `Long.MAX_VALUE` even when a specific subrange sum fits inside `long`. The Java demo uses **`Math.addExact`** and **`Math.subtractExact`** to report clearly when inputs exceed representable bounds rather than silently returning mathematically wrong integers.

For data with massive totals, `BigInteger` or an explicit modular arithmetic model is required. In particular, floating-point `double` addition is not bitwise associative due to rounding; consider precision requirements before applying exact algebraic proofs.

## 9. Disjoint Sparse Table: associative, O(1) query

A **Disjoint Sparse Table (DST)** is a valuable variant when the operation is associative yet **not idempotent**, or lacks a convenient inverse like prefix sums.

Different idea from a classic sparse table:
- Precompute **prefix and suffix aggregates** inside power-of-2 blocks.
- For each query `[l,r]`, pick a level where l and r lie **in opposite halves of the same block**.
- Join the suffix from l to mid with the prefix from mid+1 to r.
- Both halves are **disjoint** and cover `[l,r]` completely.

If merging costs O(1), finding the level and performing one merge takes **O(1)** per query, after O(n log n) build time and O(n log n) memory.

### 9.1. Structure at level k

For `k≥0`, partition indices into blocks starting at `b` of maximum width:

\[
B=2^{k+1}.
\]

Block midpoint is:

\[
mid=b+2^k.
\]

Each block has left half `[b,mid−1]` and right half `[mid,b+B−1]`, clipped at n if the last block is shorter.

Preprocessing:
- In the **left half**, store suffix aggregates from each i up to `mid−1`.
- In the **right half**, store prefix aggregates from `mid` down/up to each i.
- Values need not be stored for indices without a valid opposing half; allocating a full width-n row may leave some entries unused.

Pseudocode for any associative operation:

~~~text
for each level k:
    half = 2^k
    blockLength = 2^(k+1)

    for each block [start, end):
        mid = min(start + half, n)
        end = min(start + blockLength, n)

        if mid == end:
            continue

        suffix[mid - 1] = a[mid - 1]
        for i from mid - 2 down to start:
            suffix[i] = a[i] combine suffix[i + 1]

        prefix[mid] = a[mid]
        for i from mid + 1 up to end - 1:
            prefix[i] = prefix[i - 1] combine a[i]
~~~

**Order matters:** suffix must be `a[i]◦a[i+1]◦...`, while prefix must be `...◦a[i]`. Do not swap operands if the operation is noncommutative.

### 9.2. Choosing the level from the two endpoints

For **`l<r`**, compute:

\[
\boxed{
k=\lfloor\log_2(l\operatorname{XOR}r)\rfloor
}.
\]

This finds the **highest bit position where the two indices differ**.

- Bits above k match in l and r ⇒ both belong to the same width-\(2^{k+1}\) block.
- Bit k differs. Since `l<r`, l lies in the **left half** and r lies in the **right half** of that block.
- Hence we can fetch l's suffix and r's prefix at level k.

Query:

\[
\boxed{
answer(l,r)=suffix[k][l]\circ prefix[k][r]
}.
\]

One side runs up to `mid−1` and the other starts at `mid`, so **no element is counted twice**.

The case **`l=r`** must return `a[l]` immediately — do not take the highest set bit of \(l\operatorname{XOR}r=0\).

### 9.3. Example on `[5,2,7,2,9,1,4,6]`

Query `sum[0,2]`:
- `l XOR r = 0 XOR 2 = 2` (binary `10`).
- Highest differing bit is `k=1`.
- Block width `2^(1+1)=4`, splitting `[0,1]` and `[2,3]`.
- Suffix from `l=0` to `mid−1=1`: `5+2=7`.
- Prefix from `mid=2` to `r=2`: `7`.
- Merge: `7+7=`**14**.

Query `sum[2,5]`:
- `2 XOR 5 = 7` (binary `111`).
- `k=2` ⇒ block width 8, split at `mid=4`.
- Suffix `[2,3]=7+2=9`.
- Prefix `[4,5]=9+1=10`.
- Merge: `9+10=`**19**.

Query `sum[0,7]`:
- `k=2`, suffix `[0,3]=5+2+7+2=16`.
- Prefix `[4,7]=9+1+4+6=20`.
- Sum = **36**.

### 9.4. Proof of correctness and complexity

Each level partitions the array into contiguous blocks. Inside each block having two halves, suffixes and prefixes are built via the associative operation left-to-right in **original array order**. By XOR bit properties, any query `l<r` picks the unique level where l lies in the left half and r lies in the right half of the same block.

Then:

\[
[l,r]=[l,mid-1]\;\cup\;[mid,r]
\]

and the two segments are **disjoint**. Merging `suffix[k][l]` and `prefix[k][r]` yields the exact aggregate of `[l,r]`. Neither idempotence nor an inverse is required.

At each level, total elements scanned to build suffixes/prefixes is **O(n)**; there are O(log n) levels. Hence preprocessing and memory are **O(n log n)**. Any query `l<r` needs only the highest differing bit and one O(1) merge, taking **O(1)** when merging is O(1).

### 9.5. When n is not a power of two

The last block on a level may be clipped at the end of the array:
- If there is no right half (`mid>=end`), no query pair at that level can span both halves of that block.
- If both halves exist, use `mid` and `end` clipped at n.
- Any valid query `l<r` still has a highest differing bit k, and preprocessing at level k populates both `suffix[k][l]` and `prefix[k][r]`.

No dummy padding values are needed. This is especially important for operations lacking a natural identity.

## 10. Classic Sparse Table, DST, and prefix: which to use?

| Method | Preprocessing | Query | Memory | Key condition |
|---|---|---|---|---|
| Direct scan | None | O(n) worst case | O(1) | Any valid operation |
| 2-overlapping-block Sparse Table | O(n log n) | **O(1)** | O(n log n) | Associative + idempotent, O(1) combine |
| Disjoint-block decomposition Sparse Table | O(n log n) | **O(log n)** | O(n log n) | Associative, O(1) combine |
| Disjoint Sparse Table | O(n log n) | **O(1)** | O(n log n) | Associative, O(1) combine |
| Prefix Sum | O(n) | **O(1)** | O(n) | Sum with exact subtraction, watch overflow |
| Prefix XOR | O(n) | **O(1)** | O(n) | XOR is self-inverse |
| Segment Tree | O(n) | O(log n) | O(n) | Associative, supports O(log n) updates |

**Recommendation:** for **static RMQ min/max**, the two-block sparse table is usually a great choice. For **static sum**, prefix sums are simpler and use less memory than even DST. For associative operations lacking a prefix inverse that need O(1) queries, **DST** fits well. With interleaved updates, use a segment tree or matching dynamic structure.

A sparse table is not automatically fastest for very tiny arrays or very few queries Q, where preprocessing and cache overhead can outweigh scanning directly.

## 11. What if the array has updates?

Every cell in a sparse table depends on a segment of the original array. If `a[i]` changes, many table cells containing `i` become stale.

A correct fallback is **rebuilding the entire table**, taking O(n log n) per change batch. This generally does not suit continuous update streams.

A **segment tree** with an associative operation provides:
- Build in O(n).
- Range query in O(log n).
- Point update in O(log n).
- Memory O(n) in standard implementations.

A **Fenwick tree** fits sum/prefix sums with updates; range sum via subtracting two prefixes takes O(log n) for updates and queries. Never port a Fenwick sum tree directly to min with a nonexistent subtraction inverse.

If all operations are **offline** and query order can be rearranged, other techniques may apply. However, no special offline reordering is needed when the array is static and min queries already take O(1).

## 12. Complete Java 17: MIN, disjoint-block SUM, DST, and prefix

Save as **`StaticSparseTableDemo.java`**. No external libraries needed; one public class with nested classes.

Includes:
- **`MinSparseTable`:** builds `st[k][i]` via `min`, queries two overlapping blocks in **O(1)**.
- **`SumSparseTable`:** builds `st[k][i]` via `Math.addExact`, queries by decomposing into **disjoint** power-of-2 segments in O(log n).
- **`DisjointSumTable`:** builds block suffixes/prefixes and queries via highest differing bit in **O(1)**.
- **`PrefixSum`:** O(n) build and O(1) query, the minimal choice for static sums.
- **`differentialTest`:** generates short arrays with negative numbers, comparing all four structures against a direct-scan oracle across every subsegment.
- Tests for single-element, negative, empty, invalid ranges, and `long` overflow.

**Conventions:** queries use **0-based inclusive** `[l,r]`, `l≤r`. Empty array inputs are rejected. For addition, `Math.addExact` throws `ArithmeticException` if any intermediate sum overflows `long`; this is intentional so it **never outputs a wrong sum**.

~~~java
import java.util.Arrays;
import java.util.Objects;
import java.util.Random;

public final class StaticSparseTableDemo {
    private StaticSparseTableDemo() {
    }

    private static long[] checkedCopy(long[] input) {
        Objects.requireNonNull(input, "array");
        if (input.length == 0) {
            throw new IllegalArgumentException(
                    "Array must not be empty");
        }
        return input.clone();
    }

    private static void validateRange(
            int n, int left, int right) {
        if (left < 0 || right < left || right >= n) {
            throw new IllegalArgumentException(
                    "Invalid inclusive range");
        }
    }

    private static int[] buildLogs(int n) {
        int[] log = new int[n + 1];
        for (int i = 2; i <= n; i++) {
            log[i] = log[i >>> 1] + 1;
        }
        return log;
    }

    // Idempotent min: two OVERLAPPING blocks give O(1) RMQ.
    public static final class MinSparseTable {
        private final int n;
        private final int[] log;
        private final long[][] table;

        public MinSparseTable(long[] input) {
            long[] a = checkedCopy(input);
            n = a.length;
            log = buildLogs(n);
            table = new long[log[n] + 1][];
            table[0] = a;

            for (int k = 1; k < table.length; k++) {
                int length = 1 << k;
                int half = length >>> 1;
                table[k] = new long[n - length + 1];

                for (int i = 0; i < table[k].length; i++) {
                    table[k][i] = Math.min(
                            table[k - 1][i],
                            table[k - 1][i + half]);
                }
            }
        }

        public long query(int left, int right) {
            validateRange(n, left, right);
            int k = log[right - left + 1];
            int length = 1 << k;

            return Math.min(
                    table[k][left],
                    table[k][right - length + 1]);
        }
    }

    // Associative sum: build the same power-of-two blocks,
    // but query uses DISJOINT blocks in O(log n).
    public static final class SumSparseTable {
        private final int n;
        private final int[] log;
        private final long[][] table;

        public SumSparseTable(long[] input) {
            long[] a = checkedCopy(input);
            n = a.length;
            log = buildLogs(n);
            table = new long[log[n] + 1][];
            table[0] = a;

            for (int k = 1; k < table.length; k++) {
                int length = 1 << k;
                int half = length >>> 1;
                table[k] = new long[n - length + 1];

                for (int i = 0; i < table[k].length; i++) {
                    table[k][i] = Math.addExact(
                            table[k - 1][i],
                            table[k - 1][i + half]);
                }
            }
        }

        public long query(int left, int right) {
            validateRange(n, left, right);
            int start = left;
            int remaining = right - left + 1;
            long answer = 0;

            while (remaining > 0) {
                int k = log[remaining];
                int length = 1 << k;

                answer = Math.addExact(
                        answer, table[k][start]);
                start += length;
                remaining -= length;
            }
            return answer;
        }
    }

    // Associative sum WITHOUT overlap: O(1) query.
    // General idea also handles other associative operations
    // when their combine costs O(1).
    public static final class DisjointSumTable {
        private final int n;
        private final long[] values;
        private final long[][] partial;

        public DisjointSumTable(long[] input) {
            values = checkedCopy(input);
            n = values.length;

            // For n == 1, levels == 0; only singleton query.
            int levels = 32 - Integer.numberOfLeadingZeros(n - 1);
            partial = new long[levels][n];

            for (int k = 0; k < levels; k++) {
                long half = 1L << k;
                long width = half << 1;

                for (long start = 0; start < n; start += width) {
                    int lo = (int) start;
                    int mid = (int) Math.min(start + half, n);
                    int end = (int) Math.min(start + width, n);

                    if (mid >= end) {
                        continue; // No right half at this level.
                    }

                    // Left half: suffix from each index to mid-1.
                    partial[k][mid - 1] = values[mid - 1];
                    for (int i = mid - 2; i >= lo; i--) {
                        partial[k][i] = Math.addExact(
                                values[i], partial[k][i + 1]);
                    }

                    // Right half: prefix from mid to each index.
                    partial[k][mid] = values[mid];
                    for (int i = mid + 1; i < end; i++) {
                        partial[k][i] = Math.addExact(
                                partial[k][i - 1], values[i]);
                    }
                }
            }
        }

        public long query(int left, int right) {
            validateRange(n, left, right);

            if (left == right) {
                return values[left];
            }

            int differingBits = left ^ right;
            int k = 31 - Integer.numberOfLeadingZeros(
                    differingBits);

            return Math.addExact(
                    partial[k][left], partial[k][right]);
        }
    }

    // Sum-specific alternative: O(n) build, O(1) query.
    public static final class PrefixSum {
        private final int n;
        private final long[] prefix;

        public PrefixSum(long[] input) {
            long[] a = checkedCopy(input);
            n = a.length;
            prefix = new long[n + 1];

            for (int i = 0; i < n; i++) {
                prefix[i + 1] = Math.addExact(
                        prefix[i], a[i]);
            }
        }

        public long query(int left, int right) {
            validateRange(n, left, right);
            return Math.subtractExact(
                    prefix[right + 1], prefix[left]);
        }
    }

    private static void require(boolean ok, String reason) {
        if (!ok) {
            throw new AssertionError(reason);
        }
    }

    // Test every [left,right] against an independent scan.
    // 500 reproducible arrays with negatives, zero, duplicates,
    // odd lengths, and sizes that are/not powers of two.
    private static int differentialTest() {
        Random rng = new Random(5032026L);

        for (int test = 0; test < 500; test++) {
            int n = 1 + rng.nextInt(32);
            long[] a = new long[n];

            for (int i = 0; i < n; i++) {
                a[i] = rng.nextInt(201) - 100;
            }

            MinSparseTable min = new MinSparseTable(a);
            SumSparseTable sums = new SumSparseTable(a);
            DisjointSumTable disjoint = new DisjointSumTable(a);
            PrefixSum prefix = new PrefixSum(a);

            for (int left = 0; left < n; left++) {
                long expectedMin = Long.MAX_VALUE;
                long expectedSum = 0;

                for (int right = left; right < n; right++) {
                    expectedMin = Math.min(
                            expectedMin, a[right]);
                    expectedSum = Math.addExact(
                            expectedSum, a[right]);

                    require(
                            min.query(left, right) == expectedMin,
                            "Min mismatch");
                    require(
                            sums.query(left, right) == expectedSum,
                            "Sum blocks mismatch");
                    require(
                            disjoint.query(left, right) == expectedSum,
                            "Disjoint table mismatch");
                    require(
                            prefix.query(left, right) == expectedSum,
                            "Prefix sum mismatch");
                }
            }
        }
        return 500;
    }

    public static void main(String[] args) {
        long[] a = {5, 2, 7, 2, 9, 1, 4, 6};
        MinSparseTable min = new MinSparseTable(a);
        SumSparseTable sums = new SumSparseTable(a);
        DisjointSumTable disjoint = new DisjointSumTable(a);
        PrefixSum prefix = new PrefixSum(a);

        System.out.println("Array: " + Arrays.toString(a));
        System.out.println("Min [0,7]: " + min.query(0, 7));
        System.out.println("Min [1,4]: " + min.query(1, 4));
        System.out.println("Min [2,5]: " + min.query(2, 5));
        System.out.println("Min [3,3]: " + min.query(3, 3));

        System.out.println("Sum blocks [0,7]: "
                + sums.query(0, 7));
        System.out.println("Sum disjoint [0,7]: "
                + disjoint.query(0, 7));
        System.out.println("Sum prefix [0,7]: "
                + prefix.query(0, 7));

        System.out.println("Sum blocks [0,2]: "
                + sums.query(0, 2));
        System.out.println("Sum disjoint [0,2]: "
                + disjoint.query(0, 2));
        System.out.println("Sum prefix [0,2]: "
                + prefix.query(0, 2));

        // ANTI-PATTERN: the overlapping a[1] is counted twice!
        long wrongOverlap =
                (a[0] + a[1]) + (a[1] + a[2]);
        System.out.println("Wrong overlap [0,2]: "
                + wrongOverlap);

        System.out.println("Sum [2,5]: "
                + disjoint.query(2, 5));
        System.out.println("Sum [5,7]: "
                + disjoint.query(5, 7));
        System.out.println("Singleton disjoint [3,3]: "
                + disjoint.query(3, 3));

        long[] signed = {-5, 0, 8, -2, 3};
        System.out.println("Negative min [0,4]: "
                + new MinSparseTable(signed).query(0, 4));
        System.out.println("Negative sum [0,4]: "
                + new DisjointSumTable(signed).query(0, 4));

        long[] one = {42};
        System.out.println("One-element min: "
                + new MinSparseTable(one).query(0, 0));
        System.out.println("One-element disjoint sum: "
                + new DisjointSumTable(one).query(0, 0));

        try {
            new MinSparseTable(new long[0]);
            System.out.println("Empty rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Empty rejected: true");
        }

        try {
            min.query(4, 2);
            System.out.println("Out-of-range rejected: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Out-of-range rejected: true");
        }

        try {
            new SumSparseTable(
                    new long[]{Long.MAX_VALUE, 1});
            System.out.println("Overflow detected: false");
        } catch (ArithmeticException expected) {
            System.out.println("Overflow detected: true");
        }

        System.out.println(
                "Differential test: "
                + differentialTest() + " arrays PASS");
    }
}
~~~

### 12.1. Compile and run

Use **JDK 17 or newer**, saved with exact filename `StaticSparseTableDemo.java`:

~~~bash
javac -encoding UTF-8 StaticSparseTableDemo.java
java StaticSparseTableDemo
~~~

**Expected stdout:**

~~~text
Array: [5, 2, 7, 2, 9, 1, 4, 6]
Min [0,7]: 1
Min [1,4]: 2
Min [2,5]: 1
Min [3,3]: 2
Sum blocks [0,7]: 36
Sum disjoint [0,7]: 36
Sum prefix [0,7]: 36
Sum blocks [0,2]: 14
Sum disjoint [0,2]: 14
Sum prefix [0,2]: 14
Wrong overlap [0,2]: 16
Sum [2,5]: 19
Sum [5,7]: 11
Singleton disjoint [3,3]: 2
Negative min [0,4]: -5
Negative sum [0,4]: 4
One-element min: 42
One-element disjoint sum: 42
Empty rejected: true
Out-of-range rejected: true
Overflow detected: true
Differential test: 500 arrays PASS
~~~

### 12.2. Meaning of each part of the code

**MinSparseTable:** each `table[k][i]` is the minimum on a segment of length `2^k`. On query, two length-`s` segments may coincide or overlap. Because min is associative + idempotent, results are always right.

**SumSparseTable:** the table builds from two **disjoint** halves, completely valid since addition is associative. Queries do not use two RMQ blocks; they split the length into **disjoint** power-of-2 blocks left-to-right, returning the right sum in O(log n).

**DisjointSumTable:** each level builds left-half suffixes and right-half prefixes. When `l<r`, the highest differing bit identifies the midpoint separating them; the two merged parts are disjoint and cover `[l,r]`. When `l=r`, return the element directly since `l XOR r=0`.

**PrefixSum:** precomputes cumulative sums from the array start and subtracts to evaluate `sum(l,r)` in O(1). It requires no sparse table; for static range sums, it is usually cleaner.

**Input array is cloned:** after constructing any structure, mutating the source array does not partially corrupt the table. This keeps the **static array** contract transparent.

**Non-power-of-two arrays:** DST uses `blockStart` and `min(...,n)` when building, so the last block is clipped yet works for all valid queries.

**`Math.addExact`/`subtractExact`:** prevents silent `long` overflow. For instance, building the sum table on `[Long.MAX_VALUE,1]` throws `ArithmeticException` when constructing a length-2 segment. Promising "exact mathematical range sum" only makes sense when all intermediate operations are representable or `BigInteger` is used.

**Differential test:** 500 reproducible random arrays, `n` from 1 to 32, values in `[-100,100]`. Each test checks **every subsegment** against a direct-scan oracle rather than merely comparing two table structures against each other.

### 12.3. Complexity bounds in the code

- `MinSparseTable`: O(n log n) build; **O(1)** query; O(n log n) memory.
- `SumSparseTable`: O(n log n) build; **O(log n)** query; O(n log n) memory.
- `DisjointSumTable`: O(n log n) build; **O(1)** query; O(n log n) memory.
- `PrefixSum`: **O(n)** build; **O(1)** query; O(n) memory.
- Oracle scan: `O(r−l+1)` per range.
- `differentialTest`: small-array QA only, **not part of production query APIs**.

These bounds apply to exact `long` min/addition within the chosen representable domain, assuming O(1) combine.

## 13. Invariant proofs and corner cases

### 13.1. Invariant when building the sparse table

At level 0, `table[0][i]` holds `a[i]` accurately. Assume all `table[k−1][i]` hold the aggregate of \(2^{k-1}\) consecutive elements. Segments \([i,i+2^{k-1}-1]\) and \([i+2^{k-1},i+2^k-1]\) are disjoint and cover the length-\(2^k\) segment exactly. Associativity proves `table[k][i]` is correct. Induction on k completes the proof.

### 13.2. Invariant for min queries

Two blocks of length \(s=2^{\lfloor\log_2L\rfloor}\) cover `[l,r]`. The overlap is merged twice, yet min is idempotent, so the result equals the minimum of the entire range. The same proof applies to max/gcd/AND/OR.

### 13.3. Invariant for disjoint-block sum queries

Each step processes one block starting at `currentStart`. Blocks are contiguous and disjoint; addition is associative, so summing their aggregates equals the whole range sum. When `remaining=0`, every element has been counted once.

### 13.4. DST invariant

In every block at level k, suffixes/prefixes store exact aggregates in original order. For `l<r`, the highest differing bit of `l` and `r` picks the exact block having `l` on the left and `r` on the right. `suffix(l..mid−1)` and `prefix(mid..r)` are disjoint and unite to `[l,r]`, so merging them yields the exact answer. Idempotence is never used.

### 13.5. Corner cases

- **`n=1`:** `log[1]=0`, sparse table has only level 0; DST needs 0 levels since every valid query is a singleton.
- **Non-power-of-two `n`:** classic tables allocate only valid entries; DST handles clipped trailing blocks.
- **`l=r`:** min query still works; DST returns `a[l]` directly.
- **`l=0, r=n−1`:** full-array query.
- **Negative/zero values:** min and sum remain accurate absent overflow.
- **Duplicate values:** min is idempotent; sum must still count every position despite duplicates.
- **Empty array:** rejected by the API, as no valid `[l,r]` exists.
- **`l<0`, `r≥n`, or `l>r`:** rejected by the API.
- **Very large values:** check overflow risk or use `BigInteger`.
- **Mutating source data:** built tables keep snapshots and do not reflect subsequent mutations.

## 14. Testing with an independent oracle

A simple test far stronger than inspecting a few stdout lines: on small arrays of size n, iterate all \(n(n+1)/2\) ranges `[l,r]`, run a direct loop for min/sum as an **oracle**, and compare against each structure.

### 14.1. Cases to include

1. `n=1`, single query `[0,0]`.
2. `n=2`, all three ranges `[0,0],[1,1],[0,1]`.
3. `n=3` to catch `[0,2]` sum overlap bugs.
4. `n=7,8,9` to test DST blocks right around power-of-two boundaries.
5. Strictly increasing, decreasing, and constant arrays.
6. Arrays with many negative numbers and zeros.
7. Arrays with duplicate minimums placed at start/middle/end.
8. Every segment of length \(2^k\), \(2^k-1\), \(2^k+1\).
9. DST queries crossing block boundaries; `l XOR r` exercising different highest bits k.
10. DST singleton queries so `highestSetBit(0)` is never taken.
11. Invalid ranges, empty array, and null.
12. `long` sum overflow, ensuring no silent wrong answer.

### 14.2. Why must the oracle use a different algorithm?

Comparing only `SumSparseTable` against `DisjointSumTable` risks both sharing the **same bug** in indexing or length. A direct-loop array oracle is simple and independent of table preprocessing.

Test lengths from 1 to 32 across multiple random seeds; on mismatch, print the array, `l`, `r`, expected, and actual values. A tiny counterexample can expose:
- Off-by-one in `r+1`.
- Choosing `k=lg[r-l]` instead of `lg[r-l+1]`.
- Reading `st[k][r−s]` instead of `st[k][r−s+1]`.
- Wrong `1<<k` shift or `n=1` edge case.
- DST reading an unbuilt cell due to wrong level selection.
- Sum using overlap instead of decomposition.
- Wrong merge order on associative noncommutative operations.

### 14.3. Testing noncommutativity in DST

The Java code demonstrates DST with sum, which is commutative. To test a truly **generic associative** DST, add a test with **2×2 matrix multiplication modulo a small prime**, which is associative yet noncommutative.

Use a sequential matrix-multiplication oracle from `l` to `r` and verify DST across all ranges. Reversing suffix/prefix order or building backwards will fail immediately. For strings, concatenation is also associative, yet materializing outputs scales with length, so avoid using it to claim O(1) wall-clock time.

## 15. Common mistakes

1. **Calling every sparse table query O(1)** without checking the operation.
2. **Using two overlapping blocks for sum**, double-counting the intersection.
3. **Replacing min with XOR** while keeping the two-block query.
4. **Assuming associative implies idempotent**.
5. **Assuming idempotent alone suffices**, when an operation may lack associativity.
6. **Confusing commutative with associative**; swapping operands and regrouping parentheses are distinct properties.
7. **Failing to preserve order** when an associative operation is noncommutative.
8. **Computing `k=log2(r−l)`** instead of `log2(r−l+1)`.
9. **Taking `log` via `double`** without guarding power-of-two rounding boundaries.
10. **Reading the right block at `r−2^k`** instead of `r−2^k+1`.
11. **Reading `st[k][i]` when length `2^k` extends past `n`**.
12. **Forgetting to initialize level 0 from the input array**.
13. **Swapping the two halves in the transition** for noncommutative operations.
14. **Using a wrong identity** to initialize an accumulator on a semigroup lacking an identity.
15. **Not handling singletons** in DST; `l XOR l=0`.
16. **Taking the lowest differing bit of `l XOR r`** instead of the highest bit.
17. **Confusing highest set bit with popcount (number of set bits)**.
18. **Building DST suffixes in wrong `right◦left` order**.
19. **Building DST prefixes in wrong `new◦old` order** for noncommutative operations.
20. **Wrong `mid` boundary** in an incomplete trailing block of fewer than \(2^{k+1}\) elements.
21. **Skipping `n=1`** where DST has 0 levels.
22. **Confusing inclusive `[l,r]` queries with exclusive `[l,r)`**.
23. **Skipping `l≤r` or `r<n` checks**, letting Java throw confusing array bounds errors.
24. **Believing modifying `a[i]` updates the sparse table automatically**.
25. **Building an O(n log n) table solely for sum queries** when O(n) prefix sums are usually better.
26. **Using prefix min like prefix sum**, despite min lacking prefix cancellation.
27. **Not budgeting O(n log n) RAM** across many arrays/datasets.
28. **Assuming combine is always O(1)** when outputs are long strings or arrays.
29. **Assuming `double` addition is strictly associative** despite rounding differences.
30. **Allowing silent `long` overflow**, corrupting mathematical sums.
31. **Not testing negative/duplicate/zero values**, missing cases where bugs appear.
32. **Testing only full-array queries**, missing length-3 sum overlap and DST boundary bugs.
33. **Comparing two table implementations without an independent oracle**, missing shared root-cause bugs.
34. **Confusing sparse tables with segment trees** regarding dynamic update support.
35. **Claiming O(1) on string concatenation producing long strings**, ignoring output size.

## 16. Self-check questions

**Q1.** Which segment lengths does a classic sparse table preprocess?

**Answer:** Contiguous segments of length \(2^k\), for `k≥0`, staying within `n`.

**Q2.** What is the build formula for `st[k][i]`?

**Answer:** `st[k−1][i]◦st[k−1][i+2^(k−1)]`.

**Q3.** What does associativity mean?

**Answer:** Parenthesization among consecutive results can change without changing the outcome.

**Q4.** What is idempotence?

**Answer:** `x◦x=x` for all x in the result domain.

**Q5.** Name three operations compatible with O(1) two-block queries.

**Answer:** Min, max, gcd; also bitwise AND and OR.

**Q6.** Why do two overlapping blocks work for min?

**Answer:** Min is associative and idempotent; the overlap is processed twice without changing the minimum.

**Q7.** How is `k` chosen for query `[l,r]`?

**Answer:** `k=floor(log2(r−l+1))`.

**Q8.** Which two table entries are read for min?

**Answer:** `st[k][l]` and `st[k][r−2^k+1]`.

**Q9.** Why isn't `sum[0,2]` of `[5,2,7]` equal to 16?

**Answer:** The right answer is 14; blocks `[0,1]` and `[1,2]` both contain `a[1]=2`, double-counting it.

**Q10.** What must change to query sum using a classic sparse table?

**Answer:** Queries must split into disjoint power-of-two blocks so each block is summed once.

**Q11.** What is the query bound for sum via decomposition?

**Answer:** O(log n) merges, after O(n log n) preprocessing.

**Q12.** What is a simpler method for static sum?

**Answer:** Prefix sum: O(n) build, O(1) query via `prefix[r+1]−prefix[l]`.

**Q13.** Why can't prefix mins deduce range min?

**Answer:** There is no inverse operation to cancel a prefix minimum.

**Q14.** How does DST differ from a two-block sparse table?

**Answer:** It precomputes disjoint suffixes/prefixes per block and picks the level from the highest differing bit of l and r.

**Q15.** What level does a DST query use when `l<r`?

**Answer:** `k=floor(log2(l XOR r))`.

**Q16.** How does DST handle `l=r`?

**Answer:** Returns `a[l]` immediately without computing a differing bit of 0.

**Q17.** Does DST require idempotence?

**Answer:** No, only associativity and suitable combine cost; the two merged halves are disjoint.

**Q18.** What is the complexity of DST?

**Answer:** O(n log n) build and memory, O(1) query when combine is O(1).

**Q19.** What should be used if the array receives many updates?

**Answer:** A segment tree for associative operations, O(log n) update and query; for sums, also Fenwick.

**Q20.** Does `n=1` need any DST table levels?

**Answer:** No; every valid query is a singleton, returning the element directly.

**Q21.** To test noncommutative generic DST, which operation should be tried?

**Answer:** Fixed-size modular matrix multiplication or another order-sensitive associative operation.

**Q22.** Why is `Math.addExact` used for sum?

**Answer:** To detect `long` overflow instead of silently outputting wrong integer sums.

**Q23.** If there are only 2 very short queries, is sparse table preprocessing needed?

**Answer:** Not necessarily; scanning the range directly can be simpler and cheaper.

**Q24.** When announcing O(1) queries, which assumptions must be stated?

**Answer:** O(1) combine, completed preprocessing, static data, and valid queries.

## 17. Practice exercises

**Exercise 1 — Static GCD:** replace `Math.min` in `MinSparseTable` with `gcd` over nonnegative integers. Verify associativity + idempotence; for negative inputs, normalize signs and watch `Long.MIN_VALUE`.

**Exercise 2 — XOR:** build an XOR table like `SumSparseTable` and query via disjoint blocks; prove two overlapping blocks fail. Compare with prefix XOR.

**Exercise 3 — Noncommutative Disjoint Table:** write a generic version for 2×2 matrices modulo a prime. Check every query against a sequential multiplication oracle to catch ordering bugs.

**Exercise 4 — Array `n=9`:** draw DST blocks at levels `k=0,1,2,3`. Trace `[0,8]`, `[5,8]`, `[8,8]` and find the level from `l XOR r`.

**Exercise 5 — Choosing structure by Q:** for `n=10^5` and `Q=10^5`, estimate O(n log n) cells vs. O(nQ) scan cost. For tiny Q, compare actual runtime against direct scanning.

**Exercise 6 — Floating-point error test:** use `double` for sums and compare results across different summation orders. Explain why rounding can break strict associativity in machine representation.

**Exercise 7 — Snapshot and update:** after building the table, modify one element of the source array. Show the sparse structure does not see the new value; decide whether to rebuild or switch to a segment tree.

## 18. Key Takeaways

A **classic sparse table** precomputes results for segments of length \(2^k\) in **O(n log n)**. For **associative + idempotent** operations, two blocks may overlap to answer queries in **O(1)**—such as min/max/gcd/AND/OR.

**Sum/XOR are not idempotent**, so overlapping blocks double-count elements and give wrong answers. You can query a sparse table via **disjoint blocks in O(log n)**, use an **O(1) prefix sum** specifically for addition, or build a **Disjoint Sparse Table in O(1)** for associative operations under O(1) combine.

Always inspect **operation properties**, **static data constraints**, **`[l,r]` conventions**, **memory/preprocessing costs**, and **overflow risk** before choosing a structure. An RMQ formula that works for `min` **does not automatically work for every merge**.
