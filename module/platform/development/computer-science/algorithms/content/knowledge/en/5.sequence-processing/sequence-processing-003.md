# Prefix Sums and Range Sum Queries

**Prefix sum** is a preprocessing technique that enables fast computation of the sum of any contiguous subarray. Instead of summing all elements every time a query arrives, we store cumulative sums from the start of the array. For a **static** (immutable) array, after O(n) construction time, any range sum query can be answered with a single subtraction between two precomputed values—O(1) under the standard RAM model.

This technique appears in sequence processing, window statistics, multi-range queries, frequency counting, matrix sums, and serves as a foundation for understanding more complex query structures.

**Objectives:** build a prefix sum array yourself; convert accurately between 0-based/1-based indexing and closed/half-open intervals; prove the query formula; analyze complexity; choose numeric types to avoid overflow; and recognize when a Fenwick tree, segment tree, or difference array is needed instead of static prefix sums.

## 1. Why Are Prefix Sums Needed?

Given an array of `n` elements:

`a = [3, -2, 5, 1, -4, 6]`

Suppose there are many queries: "what is the sum of elements from position `L` to `R`?" Using the direct approach, for each query we sum all elements in the requested range.

For example, the segment from position `2` to `5` in 1-based indexing is:

`(-2) + 5 + 1 + (-4) = 0`.

A query of length `k` takes Θ(k) additions. In the worst case, the range has `n` elements, costing Θ(n) per query. For `q` queries, total time can reach **Θ(nq)** if many queries cover most of the array; counting array input reading as well, the cost is Θ(n + sum of queried range lengths).

When the array is not modified between queries, we repeatedly sum overlapping segments. Prefix sums turn that repeated work into a single preprocessing step.

## 2. Definition with 0-Based Indexing and Half-Open Ranges

Use the safe, standard convention in programming:

- The original array `a[0], a[1], ..., a[n-1]` has `n` elements.
- The `prefix` array has **n + 1** elements, indexed from `0` to `n`.
- Set `prefix[0] = 0`, representing the sum of an **empty range**.
- For `0 ≤ i < n`, build `prefix[i+1] = prefix[i] + a[i]`.

Equivalently:

`prefix[k] = a[0] + a[1] + ... + a[k-1]` for `1 ≤ k ≤ n`.

Thus, `prefix[k]` holds the sum of the **first `k` elements**, not the sum "up to index `k`". Having `n + 1` slots avoids special-case handling for ranges starting at index `0`.

Example:

| Index `k` | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `a[k]` (if exists) | 3 | -2 | 5 | 1 | -4 | 6 | — |
| `prefix[k]` | 0 | 3 | 1 | 6 | 7 | 3 | 9 |

For a **half-open** interval `[l, r)`, consisting of elements at indices `l` through `r - 1` and satisfying `0 ≤ l ≤ r ≤ n`:

**`sum(l, r) = prefix[r] − prefix[l]`.**

Examples:

- `[0, 4)` contains `3, -2, 5, 1` ⇒ `prefix[4] − prefix[0] = 7 − 0 = 7`.
- `[2, 6)` contains `5, 1, -4, 6` ⇒ `prefix[6] − prefix[2] = 9 − 1 = 8`.
- `[3, 5)` contains `1, -4` ⇒ `prefix[5] − prefix[3] = 3 − 6 = -3`.
- `[4, 4)` is an empty interval ⇒ `prefix[4] − prefix[4] = 0`.

**Advantages of half-open intervals:** length is always `r − l`; merging two adjacent intervals `[l, m)` and `[m, r)` yields `[l, r)` with no duplicate elements; an empty range is naturally represented when `l = r`.

## 3. Formulas for Three Common Indexing Conventions

Problem statements may use different indexing and interval conventions. Read the exact definition of `L, R` before coding.

| Query convention | Elements in range | Valid condition | Formula with `prefix[0]=0` |
|---|---|---|---|
| 0-based, half-open `[l, r)` | `a[l]..a[r-1]` | `0 ≤ l ≤ r ≤ n` | `prefix[r] − prefix[l]` |
| 0-based, inclusive `[l, r]` | `a[l]..a[r]` | `0 ≤ l ≤ r < n` | `prefix[r+1] − prefix[l]` |
| 1-based, inclusive `[L, R]` | `L`-th to `R`-th element | `1 ≤ L ≤ R ≤ n` | `prefix[R] − prefix[L−1]` |

For example, on array `[3, -2, 5, 1, -4, 6]`, the segment containing elements `5, 1, -4` can be written as:

- 0-based half-open `[2, 5)`: `prefix[5] − prefix[2] = 3 − 1 = 2`.
- 0-based closed `[2, 4]`: `prefix[4+1] − prefix[2] = 2`.
- 1-based closed `[3, 5]`: `prefix[5] − prefix[3−1] = 2`.

All three formulas describe **the exact same physical segment**. Off-by-one errors typically happen when memorizing one formula and applying it to a different convention.

If a specification defines an empty range as valid, half-open intervals allow `l = r` with result `0`. For closed intervals, usually only `l ≤ r` is considered; do not assume `L > R` is valid unless the specification explicitly states so.

## 4. Proof of Correctness

### 4.1. Construction Invariant

After processing the first `i` elements, the invariant is:

`prefix[i] = Σ_{j=0}^{i−1} a[j]`.

**Base case:** before reading any element, `i = 0` and `prefix[0] = 0`, which equals the empty sum.

**Inductive step:** assume `prefix[i]` is correct. When processing `a[i]`, the program sets `prefix[i+1] = prefix[i] + a[i]`. Substituting the inductive hypothesis gives the exact sum of the first `i + 1` elements. Therefore the invariant continues to hold.

**Conclusion:** after `n` steps, every entry `prefix[0..n]` accurately represents the prefix sum by definition, assuming addition does not overflow or lose precision in the numeric type.

### 4.2. Query Proof via Difference of Two Prefixes

For `0 ≤ l ≤ r ≤ n`:

`prefix[r] = a[0] + ... + a[l−1] + a[l] + ... + a[r−1]`;

`prefix[l] = a[0] + ... + a[l−1]`.

Subtracting the two expressions cancels all elements before `l`, leaving:

`prefix[r] − prefix[l] = a[l] + ... + a[r−1]`.

This is precisely the sum of `[l, r)`. The proof does not require elements to be positive, sorted, or distinct. **Negative numbers are completely valid.**

Note: taking the difference is mathematically exact; when implementing with finite-precision numeric types, ensure intermediate sums and subtractions do not overflow.

## 5. Building and Answering Queries in Java

Minimalist snippet:

~~~java
long[] prefix = new long[a.length + 1];
for (int i = 0; i < a.length; i++) {
    prefix[i + 1] = prefix[i] + a[i];
}

// Sum of the half-open interval [l, r):
long sum = prefix[r] - prefix[l];
~~~

This is an **illustrative snippet**, not a standalone program; it assumes `a` and valid indices `l, r` are provided.

Even when every original element fits in `int`, sums can exceed `int`. Use `long[] prefix` if you can prove prefix sums and range sums stay within `long`. For data with extremely large values or very long arrays, analyze bounds more carefully or use arbitrary-precision integers such as `BigInteger`, in which case operation costs can no longer be treated as unconditionally constant.

**A memory benefit:** storing the original array `a` separately is not mandatory if only range sums are needed and all queries appear after all data is read. We can read values one by one, update `prefix`, and discard each original value, thus using only a single `long[n+1]` array.

## 6. Complexity Analysis

Assuming `long` addition/subtraction and array element access cost O(1) under the RAM model:

- **Construction:** loop over `n` elements, updating one sum each time ⇒ Θ(n) time.
- **Single query:** read two cells and subtract ⇒ Θ(1) time.
- **`q` queries:** Θ(q) time after preprocessing.
- **Total:** Θ(n + q) time to build and answer `q` queries.
- **Space:** Θ(n) for the `prefix` array; retaining the original array uses an extra Θ(n), still the same asymptotic order.

Summing each range directly costs Θ(r − l) for one query `[l, r)`; total time is Θ(n + Σ_k (r_k − l_k)) including reading input. When ranges are all nearly length `n`, cost becomes Θ(nq). However, if there is only **one query** and the data does not need to be reused, a direct scan may be simpler and save memory. Prefix sums pay off most when there are **many queries on a static array**.

**Time and space represent a trade-off:** saving query time by spending Θ(n) space on preprocessed data. If memory is tightly constrained or queries arrive before sufficient data is available, another option is needed.

When the output consists of `q` integers, printing `q` lines itself requires processing at least the corresponding number of characters. The Θ(n + q) bound typically assumes each `long` answer has bounded character length and I/O is buffered.

## 7. Complete Java 17+ Example: Multiple Range Queries

**Input/output contract for the example:**

- First line contains two integers `n q`: number of elements and number of queries.
- Next come `n` signed integers, across one or more lines.
- Each query consists of `L R`, using **1-based inclusive indexing**, with `1 ≤ L ≤ R ≤ n`.
- Print one line per query, in order.
- Assume `n, q` are non-negative integers fitting in `int`, the array fits in memory, each input element fits in `long`, and all prefix sums and subtractions for queries fit in `long`. If `n = 0`, then `q = 0` by contract.

Save file as **`PrefixSumQueries.java`**:

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.util.StringTokenizer;

public class PrefixSumQueries {
    private static final class FastScanner {
        private final BufferedReader reader =
                new BufferedReader(new InputStreamReader(System.in));
        private StringTokenizer tokens = new StringTokenizer("");

        String next() throws IOException {
            while (!tokens.hasMoreTokens()) {
                String line = reader.readLine();
                if (line == null) {
                    throw new EOFException("Unexpected end of input");
                }
                tokens = new StringTokenizer(line);
            }
            return tokens.nextToken();
        }

        int nextInt() throws IOException {
            return Integer.parseInt(next());
        }

        long nextLong() throws IOException {
            return Long.parseLong(next());
        }
    }

    public static void main(String[] args) throws Exception {
        FastScanner in = new FastScanner();
        int n = in.nextInt();
        int q = in.nextInt();

        if (n < 0 || q < 0 || (n == 0 && q > 0)) {
            throw new IllegalArgumentException("Invalid n or q");
        }

        long[] prefix = new long[n + 1];
        for (int i = 0; i < n; i++) {
            long value = in.nextLong();
            prefix[i + 1] = Math.addExact(prefix[i], value);
        }

        BufferedWriter out =
                new BufferedWriter(new OutputStreamWriter(System.out));

        for (int k = 0; k < q; k++) {
            int left = in.nextInt();
            int right = in.nextInt();

            if (left < 1 || left > right || right > n) {
                throw new IllegalArgumentException("Invalid query range");
            }

            long answer =
                    Math.subtractExact(prefix[right], prefix[left - 1]);
            out.write(Long.toString(answer));
            out.newLine();
        }

        out.flush();
    }
}
~~~

Compile and run:

~~~bash
javac PrefixSumQueries.java
java PrefixSumQueries
~~~

Sample input:

~~~text
6 5
3 -2 5 1 -4 6
1 4
2 2
3 6
4 5
1 6
~~~

Exact printed output:

~~~text
7
-2
8
-3
9
~~~

**Verifying each answer** against array `a = [3, -2, 5, 1, -4, 6]` and `prefix = [0, 3, 1, 6, 7, 3, 9]`:

| 1-based query | Difference of two prefixes | Sum |
|---|---|---:|
| `[1, 4]` | `prefix[4] - prefix[0] = 7 - 0` | 7 |
| `[2, 2]` | `prefix[2] - prefix[1] = 1 - 3` | -2 |
| `[3, 6]` | `prefix[6] - prefix[2] = 9 - 1` | 8 |
| `[4, 5]` | `prefix[5] - prefix[3] = 3 - 6` | -3 |
| `[1, 6]` | `prefix[6] - prefix[0] = 9 - 0` | 9 |

**Implementation decisions to understand:**

1. `prefix` has `n + 1` slots; `prefix[0]` defaults to `0` because Java initializes integer arrays to `0`.
2. Query indices are **1-based inclusive**, so we use `prefix[right] - prefix[left - 1]`. If a problem uses 0-based inclusive indexing, the formula must change.
3. `Math.addExact` and `Math.subtractExact` throw `ArithmeticException` if a `long` operation overflows. This catches violations of numeric type assumptions; it does **not** provide arbitrary-precision arithmetic.
4. `BufferedReader`/`StringTokenizer` reads tokens across multiple lines, while `BufferedWriter` outputs many results without holding the entire output in a single `StringBuilder`.
5. Preprocessing takes Θ(n) time, each query takes Θ(1) arithmetic time, and auxiliary space is Θ(n) for `prefix` plus fixed I/O buffers. The program does not need to store the original array separately.

## 8. Overflow Errors and Value Domains

Given `1 ≤ n ≤ 200_000` and `|a[i]| ≤ 10^9`, each element fits in `int`, but a prefix sum can reach an absolute magnitude of:

`n × 10^9 = 2 × 10^14`.

Thus `int[] prefix` is insufficient; `long[]` is appropriate for these constraints. You must consider **intermediate values**, not just the final query result.

Special example:

`a = [Long.MAX_VALUE, 1, -Long.MAX_VALUE, -1]`

Mathematically, the sum of the entire array is `0`. However, the second prefix sum equals `Long.MAX_VALUE + 1`, exceeding the `long` range, so prefixes **cannot** be stored accurately in `long[]`. The example program will throw an overflow error at `Math.addExact`. Do not argue that "because the queried range sums are small, all prefixes are safe."

If a problem's constraints allow sums exceeding `long`, a wider representation (such as `BigInteger`) is required and cost assumptions must be adjusted. When only **sums modulo `m`** are needed, prefix sums modulo `m` can be stored if the problem wants exact remainders, but negative signs must be handled and overflow avoided during modular addition/subtraction. Never replace exact sums with modular arithmetic if the problem requires true sum values.

In particular, **negative numbers do not invalidate the prefix sum formula**. They only affect prefix monotonicity: when elements can be negative, `prefix[i]` is not guaranteed to increase. Consequently, techniques relying on monotonicity (such as binary searching on `prefix` to find a threshold) cannot be applied without proving separate conditions.

## 9. Many Range Queries, Preprocessing Cost, and Choosing an Approach

Suppose `n = 100,000` and `q = 100,000`, with many queries asking about ranges nearly of length `n`. Direct scanning may require operations on the order of `nq = 10^10`. Prefix sums only read `n` elements, perform `n` prefix updates, and execute `q` subtractions: on the order of `n + q = 200,000` high-level operations, excluding I/O and runtime details.

However, if `q = 1` and only the sum of one short segment is needed, a single direct scan is reasonable: no `prefix[n+1]` array needs to be allocated, and other positions do not need preprocessing.

To choose properly, determine:

- **Is the data static?** Do all queries operate on the same unchanging array?
- **How many queries are there?** One query, a few queries, or hundreds of thousands?
- **Is there enough RAM for `n + 1` sums?** `long` uses roughly `8(n + 1)` bytes just for element data, excluding array headers and I/O.
- **Is an exact answer or modulo needed?** Can the value range overflow the chosen type?
- **Are only sums needed, or also `min`/`max`, counts, k-th elements, updates, etc.?** Not every range operation can be handled via the difference of two prefix sums.
- **Does input arrive online?** If queries arrive interleaved with updates, static prefix sums may not fit.

## 10. With Element Updates: Why Are Static Prefix Sums No Longer O(1) Everywhere?

Suppose `a[i]` increases by `delta`. Then every `prefix[k]` with `k > i` must also increase by `delta`. If the prefix array is stored explicitly, updating a single element can take Θ(n) time in the worst case, even though range sum queries afterward remain O(1).

For example, `a = [3, -2, 5, 1]` has `prefix = [0, 3, 1, 6, 7]`. If `a[1]` changes from `-2` to `4` (`delta = 6`), then `prefix[2]`, `prefix[3]`, and `prefix[4]` must all increase by `6`; the new prefix array becomes `[0, 3, 7, 12, 13]`.

With many updates interleaved with many queries, consider:

| Required operations | Structure / strategy | Typical cost |
|---|---|---|
| Read-only, many range sums, no updates | Prefix sum array | Build O(n), query O(1), space O(n) |
| Very few updates, very many queries between updates | Rebuild prefixes after each batch of updates | Each rebuild O(n), query O(1) |
| Interleaved point updates + range sums | **Fenwick tree (Binary Indexed Tree)** | Update O(log n), prefix sum O(log n), range sum from two prefixes O(log n) |
| Point updates + various associative range queries | **Segment tree** with suitable associative operation | Build O(n), update and query O(log n), usually O(n) space |
| Many **range-add** operations, final array needed only at the end | **Difference array** | Each range-add O(1), reconstruct array O(n) |

Important caveat: this table describes scenarios with different operation contracts. It is not true that "Fenwick is always faster than prefix"; on an immutable array, prefix sums answer in O(1) and are simpler.

## 11. Connection to Difference Arrays and Range Updates

A **difference array** has nearly the opposite goal of prefix sums:

- Prefix sums preprocess to **read a range sum quickly**.
- Difference arrays record boundary changes to **add a value to an entire range quickly**, then reconstruct the result when needed.

With 0-based indexing and an update adding `delta` to the half-open interval `[l, r)`, we record:

`diff[l] += delta` and `diff[r] -= delta`,

using a `diff` array of at least `n + 1` slots. After recording all updates, run a cumulative pass:

`running += diff[i]`; `a[i] += running` for `i = 0..n−1`.

For example, starting from an array of five zeros and adding `3` to `[1, 4)`:

`diff = [0, 3, 0, 0, -3, 0]`

Taking cumulative sums at positions `0..4` yields `[0, 3, 3, 3, 0]`.

Recording one update in a difference array takes O(1) operations, but querying the value at an arbitrary position **before reconstructing the array** may require accumulating many elements. Do not conclude that a difference array automatically supports both **O(1) range updates** and **O(1) range sum queries** in an arbitrary stream of interleaved updates and queries.

When updates and queries are mixed, check the exact update type (range add, range assign, point add, etc.) to select a Fenwick tree, segment tree, or another technique.

## 12. Extension: Two-Dimensional Prefix Sums

Given a matrix `a` with `R` rows and `C` columns, the sum of any subrectangle can be computed with a 2D prefix sum table. Use **1-based** indexing for `a[i][j]` (`1 ≤ i ≤ R, 1 ≤ j ≤ C`) and a table `P` whose row `0` and column `0` are all zeros.

Construction formula:

**`P[i][j] = a[i][j] + P[i−1][j] + P[i][j−1] − P[i−1][j−1]`.**

This follows the principle of adding the rectangles "above" and "to the left", then subtracting the region counted twice.

Sum of the closed rectangle from top-left `(r1, c1)` to bottom-right `(r2, c2)`:

**`S = P[r2][c2] − P[r1−1][c2] − P[r2][c1−1] + P[r1−1][c1−1]`.**

The extra row/column `0` allows the formula to work seamlessly even when the rectangle touches the top or left border.

Example matrix:

~~~text
1  2  3
4  5  6
7  8  9
~~~

The rectangle spanning rows `2..3` and columns `2..3` contains elements `5, 6, 8, 9`, summing to `28`. The prefix table gives `P[3][3]=45`, `P[1][3]=6`, `P[3][1]=12`, `P[1][1]=1`, so `45 − 6 − 12 + 1 = 28`.

Building the table takes **Θ(RC)** time, each rectangle query takes O(1) under the RAM model, and space is Θ(RC). This is a direct extension of 1D range sums using inclusion–exclusion. If the matrix is updated frequently, a static table will also require updating many cells or switching to an appropriate dynamic structure.

## 13. Extension: Counting Elements Satisfying a Property Using Prefixes

Prefix sums are not restricted to summing raw values. If you want to **count** elements satisfying a condition within a range, set:

`b[i] = 1` if `a[i]` satisfies the condition, otherwise `b[i] = 0`.

Build `countPrefix` over `b`. Then the number of elements satisfying the condition in `[l, r)` is:

`countPrefix[r] − countPrefix[l]`.

For example, counting even elements in `[3, 2, 6, 1, 8]`: the indicator array is `[0, 1, 1, 0, 1]`; the count prefix array is `[0, 0, 1, 2, 2, 3]`. Range `[1, 4)` contains `2, 6, 1`, which has `2` even numbers; the difference `countPrefix[4] - countPrefix[1] = 2 - 0 = 2`.

The same idea applies to counting negative numbers, numbers above a fixed threshold, occurrences of a specific character, or marked cells in a row. If the condition varies per query (for instance, each query specifies a different threshold), a **single** count prefix array is usually insufficient; multiple conditions must be preprocessed or another data structure/method used.

## 14. Edge-Case Testing and Common Errors

### Cases to Test

| Case | Data / query | Expected result |
|---|---|---|
| Single element | `a=[-7]`, 1-based closed `[1, 1]` | -7 |
| Whole array | `a=[3, -2, 5]`, `[1, 3]` | 6 |
| Segment starting at first element | `a=[3, -2, 5]`, `[1, 2]` | 1 |
| Segment ending at last element | `a=[3, -2, 5]`, `[2, 3]` | 3 |
| Single-element slice | `a=[3, -2, 5]`, `[2, 2]` | -2 |
| All negative numbers | `a=[-3, -1, -2]`, `[1, 3]` | -6 |
| Contains zeros | `a=[0, 5, 0]`, `[1, 3]` | 5 |
| Empty range under half-open convention | `[2, 2)` | 0 |
| Sum exceeding `int` | `a=[10^9, 10^9, 10^9]`, `[1, 3]` | `3,000,000,000` in `long` |
| Large number of queries | Same static array, many random ranges | Correct answers and total time near Θ(n + q) |

You can **cross-check against direct summation** on small random arrays: build prefixes, examine every valid boundary pair `(l, r)`, and compare `prefix[r] - prefix[l]` with a loop-computed sum. This is very effective for catching indexing bugs.

### Common Pitfalls

1. **Wrong prefix array size:** allocating `prefix[n]` instead of `prefix[n+1]` and then accessing `prefix[n]`. Always keep slot `0` for the empty sum when using the half-open formula.
2. **Mixing up 0-based and 1-based indexing:** using `prefix[R] - prefix[L]` for a 1-based closed query drops the element at `L`. Write out concrete elements and test a single-element query.
3. **Mixing up inclusive and half-open intervals:** using `prefix[r] - prefix[l]` for a 0-based closed range `[l, r]` drops `a[r]`.
4. **Subtracting in the wrong order:** `prefix[l] - prefix[r]` returns the negation of the true sum, except when the sum is `0`.
5. **Using `int` for sums:** individual elements fitting in `int` does not guarantee sums fit in `int`; compute the bound `n × max|a[i]|` and check subtraction as well.
6. **Assuming prefixes are increasing:** with negative numbers, `prefix` can decrease, so binary search on prefix values cannot be used without monotonicity.
7. **Keeping stale prefixes after modifying the array:** prefix sums become outdated. Either recompute the affected suffix or switch to a dynamic structure.
8. **Ignoring I/O formatting:** `q` queries can generate large output; use buffering and handle negative numbers properly.
9. **Miscounting memory:** if storing `a`, `prefix`, results, and temporary buffers, actual usage exceeds a single prefix array.
10. **Applying prefix subtraction to operations lacking the right structure:** for instance, range minimum is not the difference of two "prefix minima"; the sum formula relies on addition having subtraction as its inverse.

### Pre-Use Checklist for Algorithmic Problems

- Is the sequence **immutable** across all queries?
- What are the size `n`, query count `q`, and memory limit?
- Do queries use **0-based or 1-based** indexing, and **closed or half-open** intervals?
- Are `prefix[0] = 0`, length `n + 1`, and the construction invariant all right?
- Do all prefix sums, differences of two prefixes, and intermediate values fit within the chosen numeric type?
- Have queries at the start, end, single elements, full array, and (if valid) empty ranges been tested?
- Are there other queries/updates besides range sums? If so, does the static model still apply?
- Have construction cost, per-query cost, memory, and I/O been accounted for separately?

**Key takeaway:** for static sequences, prefix sums turn range sum queries from summing many elements into **the difference of two cumulative sums**. The formula is concise, but requires precise index management and ensuring additions/subtractions cannot overflow the input domain.
