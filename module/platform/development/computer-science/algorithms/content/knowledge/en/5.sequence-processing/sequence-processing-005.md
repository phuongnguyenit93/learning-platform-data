# Difference Arrays and Batch Range Updates

A common requirement in sequence processing algorithms is: **there are many operations that add a value to every element in a range**, yet we only need to know the full result after all operations have completed. Running a loop over every element in the range for each update can take too much total time. A **difference array** turns each range update into a couple of additions at **the two endpoints**, then reconstructs the final values with **a single prefix sum pass**.

This technique is also known as the *difference-array technique* or the *Imos method* in problems involving coverage counting, interval accumulation, or batch updates. It is a classic example of **changing the data representation to make the dominant operation cheap**.

## 1. Problem and When to Use a Difference Array

Given an integer array `a` of `n` elements indexed from `0` to `n − 1`, there are `q` operations:

**Add `delta` to every `a[i]` with `l ≤ i ≤ r`.**

Each operation is specified by a triple `(l, r, delta)` satisfying `0 ≤ l ≤ r < n`. `delta` may be positive, zero, or negative. After performing **all** operations, output the entire final array.

By definition, the result at position `i` is:

~~~text
result[i] = a[i] + sum of delta across all updates (l, r, delta)
                      satisfying l <= i <= r
~~~

### Direct Approach

For each update, run a loop over all elements in `[l, r]`. One update takes O(r − l + 1), which is O(n) in the worst case. If `q` ranges are all nearly length `n`, total time can reach **O(nq)**; auxiliary space is only O(1) beyond the array being modified.

### Difference Array Idea

Instead of immediately writing new values to every element, we record **changes at the boundaries**. Each range update requires only O(1) operations. Finally, scan from left to right to compute all values.

Total time is **O(n + q)**, with O(n) space for the difference array if preserving the original array. The benefit is greatest when `q` is large, ranges are long, and **reading intermediate values between updates is unnecessary**.

## 2. What Is a Difference Array?

Given array `a = [a[0], a[1], ..., a[n−1]]`, define the difference array `d`:

~~~text
d[0] = a[0]
d[i] = a[i] - a[i-1], for 1 <= i < n
~~~

If `n = 0`, the difference array has no data elements.

Example:

~~~text
a = [5,  2,  7,  1,  4]
d = [5, -3,  5, -6,  3]
~~~

We can recover `a` by taking cumulative sums of `d`:

~~~text
a[0] = d[0]
a[1] = d[0] + d[1]
a[2] = d[0] + d[1] + d[2]
...
a[i] = d[0] + d[1] + ... + d[i]
~~~

Reason: consecutive differences cancel each other when summed:

~~~text
d[0] + ... + d[i]
= a[0] + (a[1]-a[0]) + ... + (a[i]-a[i-1])
= a[i]
~~~

This is a **telescoping sum**. Difference arrays and prefix sums are inverses in this context: the difference array holds the "change from the previous element", while the prefix sum turns those changes back into values at each position.

**Note on the first element:** `d[0]` must hold `a[0]`, not `0`, if the goal is to recover the original array accurately. If `a` starts as all zeros, `d` can be initialized to all zeros.

## 3. Why Does Updating a Range Only Need Two Endpoints?

Consider an operation adding `delta` to **every element from `l` to `r`, inclusive**.

In the difference representation, we only need:

~~~text
d[l]     += delta
d[r + 1] -= delta   (if r + 1 < n)
~~~

If `d` is allocated with `n + 1` slots instead of `n`, we can always write `d[r + 1]` without checking the `r = n − 1` case. The final slot `d[n]` is a **padding cell** and must not be included when reconstructing the `n` output elements.

Why does this work?

- Before `l`, the prefix sum has not encountered any change, so values remain unchanged.
- From `l` to `r`, the prefix sum has added `delta` at `d[l]` and not yet hit the `-delta` subtraction, so every element in the range increases by `delta`.
- From `r + 1` onward, the prefix sum has encountered both `+delta` and `−delta`, netting `0`; elements outside the range are unchanged.

The effect of a single update can be summarized as:

| Index `i` | `i < l` | `l ≤ i ≤ r` | `i > r` |
| --- | ---: | ---: | ---: |
| Effect on `a[i]` | `0` | `+delta` | `0` |

Because addition is associative and commutative, independent updates can accumulate into the same difference array in any order, provided all updates are valid and no overflow occurs. Afterward, a single prefix sum scan yields the exact combined effect of all ranges.

**This is the greatest strength of the technique:** the cost of an update does not depend on the length of the range, even when the range spans millions of elements.

## 4. Step-by-Step Walkthrough on a Complete Example

Given initial array:

~~~text
a = [5, 2, 7, 1, 4]
~~~

Perform three closed-range updates:
1. Add `3` to `[1, 3]`.
2. Add `−2` to `[0, 2]`.
3. Add `4` to `[3, 4]`.

If updated directly:

~~~text
Initial         [5, 2, 7, 1, 4]
After +3 [1, 3] [5, 5, 10, 4, 4]
After -2 [0, 2] [3, 3,  8, 4, 4]
After +4 [3, 4] [3, 3,  8, 8, 8]
~~~

Using a difference array with **6 slots**, where only the first 5 represent data:

~~~text
Initial d            [5, -3, 5, -6, 3,  0]
After +3 to [1, 3]   [5,  0, 5, -6, 0,  0]
After -2 to [0, 2]   [3,  0, 5, -4, 0,  0]
After +4 to [3, 4]   [3,  0, 5,  0, 0, -4]
~~~

Prefix sums of the **first 5 slots**:

~~~text
3
3 + 0       = 3
3 + 0 + 5   = 8
3 + 0 + 5 + 0 = 8
3 + 0 + 5 + 0 + 0 = 8

Result: [3, 3, 8, 8, 8]
~~~

Slot `d[5]` received `−4` from the update ending at `r = 4`, but it does not belong to `a[0]` through `a[4]`. Allocating an extra cell is merely a technique to write updates uniformly; it is **not a sixth result element**.

### Key Observations

- Updates can **overlap**, and their effects add together automatically.
- Negative `delta` decreases the elements in the range.
- Updating the entire array `[0, n − 1]` still writes only to `d[0]` and the padding slot `d[n]`.
- `a` does not need to be rebuilt after each update; it is reconstructed once at the end.

## 5. Procedure for Implementing a 1D Difference Array

Given any initial array of length `n`:

1. Allocate `d` with `n + 1` elements, initialized to `0`.
2. If `n > 0`, set `d[0] = a[0]`; for `i` from `1` to `n − 1`, set `d[i] = a[i] − a[i−1]`.
3. For each valid update `[l, r]`, `delta`: perform `d[l] += delta` and `d[r+1] -= delta`.
4. After all `q` updates are processed, compute `running = 0`, scan `i` from `0` to `n − 1`: `running += d[i]`; `result[i] = running`.
5. Return `result`. Do not include `d[n]` in reconstruction.

Pseudocode:

~~~text
buildDifference(a):
    n = length(a)
    d = array(n + 1, filledWith = 0)
    for i = 0 .. n-1:
        if i == 0:
            d[i] = a[i]
        else:
            d[i] = a[i] - a[i-1]
    return d

rangeAdd(d, l, r, delta):
    d[l]     += delta
    d[r + 1] -= delta

reconstruct(d, n):
    result = array(n)
    running = 0
    for i = 0 .. n-1:
        running += d[i]
        result[i] = running
    return result
~~~

The pseudocode assumes it receives only updates with **0 ≤ l ≤ r < n**. It does not validate indices itself.

If all elements start as `0`, skip building differences from `a` and allocate `d` filled with `0`. This variant is very common in problems **counting how many intervals cover each position**, occupancy over time, or cumulative fluctuations.

## 6. Runnable Java 17 Example: 1D Range and 2D Rectangle Updates

The complete Java program below applies the exact three updates from Section 4, then demonstrates the 2D matrix extension. All elements and deltas use `long` for a wider range than `int`.

~~~java
import java.util.Arrays;

public class DifferenceArrayDemo {
    static long[] buildDifference(long[] original) {
        int n = original.length;
        long[] diff = new long[n + 1];

        for (int i = 0; i < n; i++) {
            diff[i] = original[i] - (i == 0 ? 0 : original[i - 1]);
        }
        return diff;
    }

    // Closed range [left, right], 0-based indexing.
    static void addRange(
            long[] diff, int n, int left, int right, long delta) {
        if (left < 0 || right < left || right >= n) {
            throw new IllegalArgumentException("Invalid range");
        }
        diff[left] += delta;
        diff[right + 1] -= delta;
    }

    static long[] reconstruct(long[] diff, int n) {
        long[] result = new long[n];
        long running = 0;

        for (int i = 0; i < n; i++) {
            running += diff[i];
            result[i] = running;
        }
        return result;
    }

    // Closed rectangle [top, bottom] x [left, right].
    static void addRectangle(
            long[][] diff, int rows, int cols,
            int top, int left, int bottom, int right, long delta) {
        if (top < 0 || top > bottom || bottom >= rows
                || left < 0 || left > right || right >= cols) {
            throw new IllegalArgumentException("Invalid rectangle");
        }

        diff[top][left] += delta;
        diff[bottom + 1][left] -= delta;
        diff[top][right + 1] -= delta;
        diff[bottom + 1][right + 1] += delta;
    }

    static long[][] reconstructGrid(long[][] diff, int rows, int cols) {
        long[][] result = new long[rows][cols];

        for (int row = 0; row < rows; row++) {
            for (int col = 0; col < cols; col++) {
                long up = row > 0 ? result[row - 1][col] : 0;
                long left = col > 0 ? result[row][col - 1] : 0;
                long diagonal = row > 0 && col > 0
                        ? result[row - 1][col - 1] : 0;

                result[row][col] = diff[row][col] + up
                        + left - diagonal;
            }
        }
        return result;
    }

    public static void main(String[] args) {
        long[] original = {5, 2, 7, 1, 4};
        long[] diff = buildDifference(original);

        addRange(diff, original.length, 1, 3, 3);
        addRange(diff, original.length, 0, 2, -2);
        addRange(diff, original.length, 3, 4, 4);

        System.out.println("1D: "
                + Arrays.toString(reconstruct(diff, original.length)));

        int rows = 2;
        int cols = 3;
        long[][] diff2D = new long[rows + 1][cols + 1];

        addRectangle(diff2D, rows, cols, 0, 0, 1, 1, 2);
        addRectangle(diff2D, rows, cols, 1, 1, 1, 2, 3);

        System.out.println("2D:");
        for (long[] row : reconstructGrid(diff2D, rows, cols)) {
            System.out.println(Arrays.toString(row));
        }
    }
}
~~~

Save the code as **DifferenceArrayDemo.java** and run with JDK 17+:

~~~bash
javac DifferenceArrayDemo.java
java DifferenceArrayDemo
~~~

Output:

~~~text
1D: [3, 3, 8, 8, 8]
2D:
[2, 2, 0]
[2, 5, 3]
~~~

**2D Explanation:** the matrix starts as all zeros and receives two rectangle updates:
- Add `2` to cells in rows `0` to `1` and columns `0` to `1`.
- Add `3` to cells in row `1` to `1` and columns `1` to `2`.

Cell `(1, 1)` receives both updates, becoming `5`; cell `(0, 2)` belongs to neither update, remaining `0`. `reconstructGrid` recovers the 2D prefix sums, which will be explained fully in the next section.

The code intentionally uses one padding slot on the right in 1D and an extra padding row/column in 2D; the reconstruction loops always iterate only over the original data dimensions. The methods validate update indices, while assuming allocated arrays match `n` or `rows`/`cols`. `long` arithmetic can still overflow if inputs exceed the `long` range; using `long` does not replace checking the problem's maximum possible sum.

## 7. Extending to a 2D Difference Array

2D problem: given an `R`-row, `C`-column matrix initially filled with zeros, each operation adds `delta` to every cell in a **closed rectangle** from `(r1, c1)` to `(r2, c2)`:

~~~text
r1 <= row <= r2
c1 <= col <= c2
~~~

Updating cell by cell takes O((r2 − r1 + 1) × (c2 − c1 + 1)) per operation; in the worst case, `q` operations take O(qRC).

Using a difference matrix `d` of size **(R + 1) × (C + 1)**, each update modifies only four corners:

~~~text
d[r1][c1]         += delta
d[r2 + 1][c1]     -= delta
d[r1][c2 + 1]     -= delta
d[r2 + 1][c2 + 1] += delta
~~~

These four updates are the 2D analog of "add at start, subtract past end" in 1D difference arrays. The two subtractions cancel the effect outside the bottom and right borders; the addition at the bottom-right corner compensates for the region subtracted twice.

### Reconstruction via 2D Prefix Sums

For `0 ≤ row < R`, `0 ≤ col < C`:

~~~text
result[row][col]
    = d[row][col]
    + result[row - 1][col]          (if row > 0)
    + result[row][col - 1]          (if col > 0)
    - result[row - 1][col - 1]      (if row > 0 and col > 0)
~~~

Terms with negative indices are treated as `0`. This is the standard 2D prefix sum formula using the **inclusion–exclusion** principle: add the prefix sums above and to the left, then subtract the overlap counted twice.

**Complexity:** each rectangle update is O(1); reconstructing the entire matrix is O(RC), giving **O(q + RC)** total time and **O(RC)** space. If the problem provides a non-zero initial matrix, build the 2D differences from the initial values before applying updates using:

~~~text
d[r][c] = a[r][c]
        - (r > 0 ? a[r-1][c] : 0)
        - (c > 0 ? a[r][c-1] : 0)
        + (r > 0 && c > 0 ? a[r-1][c-1] : 0)
~~~

This is formula pseudocode, not full Java method syntax. After building the 2D difference matrix as above, you can still update four corners and reconstruct via 2D prefix sums. The padding cells in row `R` and column `C` only allow writing end markers without boundary checks; they do not belong to the output matrix.

## 8. Complexity Analysis and Choosing the Right Tool

Assume `n` elements and `q` updates over closed intervals.

| Approach | Single range-add | Value at one index after updates | Full final array | Auxiliary space |
| --- | --- | --- | --- | --- |
| Modify each element directly | O(r − l + 1) | O(1) | O(n) to output | O(1) |
| Difference array, not yet reconstructed | O(1) | O(n) if summing from start to `i` | O(n) once | O(n) if separate `d` array |
| Fenwick tree over differences | O(log n) | O(log n) | O(n log n) if querying each index; can optimize via internal traversal | O(n) |
| Segment tree with lazy propagation | O(log n) | O(log n) | O(n) with proper full tree traversal | O(n) |

The table lists typical costs; specific constructions/implementations can alter certain operations. With a difference array, the value at index `i` equals the sum from `d[0]` to `d[i]`. If you need to query the current value of an index after each update, repeatedly recomputing the prefix loses the advantage.

### Requirement Patterns to Distinguish

**All updates arrive first, result needed only at the end:** a difference array is ideal, O(n + q).

**Range updates interleaved with point value queries:** use a **Fenwick tree (BIT)** storing differences; add at `l` and subtract at `r + 1` using two O(log n) point updates, and query the prefix sum up to `i` to get the value at `i` in O(log n). Initialize properly for non-zero initial values.

**Range updates interleaved with range sum queries:** a single BIT over differences cannot support O(log n) range sum queries in the same way. Typically two BITs (using a range-add/range-sum formula) or a **segment tree with lazy propagation** is used, keeping formulas and indexing conventions consistent.

**Range sum queries only, no updates:** use a **prefix sum array**. Build O(n), each range sum query O(1).

**`q` batch updates followed by `t` range sum queries:** build the updated array with a difference array in O(n + q), then build a prefix sum array over it in O(n), answering each query in O(1); total **O(n + q + t)**, if queries only occur after all updates finish.

### How Do Difference Arrays and Prefix Sums Differ?

- **Difference array:** makes **range updates** cheap, but requires accumulation to inspect full values.
- **Prefix sum:** makes **range sum queries on static data** cheap, whereas a single update can affect many prefix sums.

Both structures are tied via addition and differencing, yet they solve **two distinct classes of operations**. Never confuse "range addition" with "range sum query".

## 9. Closed Ranges, Half-Open Ranges, and Off-by-One Errors

Both conventions are common and valid if used consistently.

### Closed Range `[l, r]`

Updates positions `l, l + 1, ..., r`:

~~~text
d[l]     += delta
d[r + 1] -= delta
~~~

Constraint: `0 ≤ l ≤ r < n`. When `r = n − 1`, `r + 1 = n`, requiring a padding slot to write unconditionally.

### Half-Open Range `[l, r)`

Updates positions `l, l + 1, ..., r − 1`:

~~~text
d[l] += delta
d[r] -= delta
~~~

Constraint: `0 ≤ l ≤ r ≤ n`. When `l = r`, the range is empty: the two updates at the same index cancel out. The half-open convention fits Java array indices, slicing operations, and time intervals `[start, end)` especially well.

For example, with `n = 5`, "add 3 to indices 1, 2, 3" can be written `[1, 3]` as a closed interval or `[1, 4)` as a half-open interval. Applying the half-open formula when input specifies closed intervals leaves element `r` untouched.

**Useful habit:** write a single comment at the top of your solution stating "0-based indexing; closed interval `[l, r]` updates" or "half-open `[l, r)`", and test both single-element updates and updates touching the end of the array.

## 10. Edge Cases, Common Pitfalls, and Limits

### Cases to Test

1. **`n = 0, q = 0`:** result is an empty array. No non-empty closed-range update is valid when `n = 0`.
2. **`n = 1`:** the only valid update is `[0, 0]`; with a padding slot, subtract `delta` at `d[1]`, outputting one element.
3. **`q = 0`:** reconstructed array must match the original array exactly.
4. **`delta = 0`:** result remains unchanged.
5. **Negative `delta`:** must subtract properly from elements, not be treated as a count or length.
6. **Overlapping ranges:** effects accumulate on the overlap.
7. **Updating the same range multiple times:** total effect equals the sum of all deltas.
8. **Updating the whole array `[0, n − 1]`:** left endpoint is `0`, end marker goes to padding index `n`.
9. **Single-element range `[i, i]`:** only index `i` changes; all other indices stay unchanged.
10. **Large values and many additions:** calculate an upper bound on achievable sums beforehand; `long` also has limits.

### Common Mistakes

**Forgetting `d[r + 1] -= delta`.** Without the subtraction at `r + 1`, the effect extends to the end of the array instead of stopping at `r`.

**Writing `d[r] -= delta` when input is a closed interval.** Element `r` will miss the update.

**Using a `d` array of length `n` without checking `r + 1 < n`.** An update reaching the end causes an out-of-bounds access. Use `n + 1` padding slots to simplify.

**Initializing `d` to all `0`s when `a` is not initially all `0`s.** Reconstruction yields only the sum of deltas and loses the original array; either build differences from `a` or add the delta result back onto `a` when restoring.

**Reconstructing after every update and continuing to edit `d` inconsistently.** Gather all updates into `d` and reconstruct once. If current values must be read interleaved with updates, consider another data structure.

**Reading `d[i]` and thinking it is `a[i]`.** `d[i]` is *the change relative to the previous element*; the actual value is the prefix sum up to `i`.

**Overflow in differences or sums.** For example, `a[i] − a[i−1]` can overflow `int` even when each `a[i]` fits in `int`. Determine overall constraints and choose `long` where appropriate; if values exceed `long`, use wider types or explicit overflow checks.

**Choosing the wrong tool for online queries.** If tens of thousands of range sum queries arrive between updates, rebuilding the whole array per query degrades to O(nq); use a BIT or segment tree suited to the operations.

**Confusing rows and columns in 2D.** Keep `(row, column)` pairs, `top`/`left`/`bottom`/`right` ordering, and the four corner signs `+, −, −, +` consistent.

## 11. Brief Proof of Correctness

We prove the 1D difference array algorithm for closed-range updates.

**Construction invariant:** after building `d` from `a`, `d[0] + ... + d[i] = a[i]` for all `0 ≤ i < n`, by telescoping sum.

**Update invariant:** for an update `[l, r]`, `delta`, the two modifications to `d` increase the prefix sum at index `i` by `delta` when `l ≤ i ≤ r`, and by `0` when `i` is outside the range. This holds even when `r = n − 1`, because the subtraction is placed at padding slot `n` and affects no valid element.

**Multiple updates:** modifications to `d` combine linearly. Hence after `q` updates, the prefix sum at `i` equals `a[i]` plus the sum of `delta` for **all** updates containing `i`, matching the specification.

**Termination:** the reconstruction loop runs over `n` positions and takes the prefix sum at each position, outputting the entire final array accurately. If `n = 0`, the loop does not execute and the result is empty, matching the specification.

The proof shows **every operation preserves the semantics of the data**, rather than relying on a few passing test cases.

## 12. Event Variants and Very Large Index Domains

A problem might ask **how many intervals cover each point in time**, given half-open time intervals `[start, end)`. If time has integer indices in a small range, set:
- `d[start] += 1`
- `d[end] -= 1`

The prefix sum at time `t` gives the number of intervals containing `t`. If each event has weight `w`, use `+w` and `−w` instead of `±1`.

If coordinates can reach `10^9`, allocating an array of length `10^9` just for a few thousand endpoints is wasteful. Use **sparse events**: store changes at `start`/`end` in a map, sort coordinates that have events, and sweep in ascending order. Between two consecutive events, the running total remains constant.

Distinctions to keep in mind:
- If you only need **coverage at query points**, sort the event milestones and answer queries by coordinate or binary search over milestones.
- If you need **total covered time units**, multiply the coverage count by the **actual length** between two consecutive milestones; do not assume each compressed milestone represents one unit of time.
- For closed integer intervals, place the end event at `r + 1`; use a wide enough type to avoid overflow when `r` is near the maximum bound, or adapt the milestone convention.

This uses the same "record changes at boundaries, then accumulate" idea over a sparse domain with an ordered structure rather than a contiguous array.

## 13. Testing Against a Direct Solution on Small Inputs

To verify a difference array implementation, build a simple **oracle**:

1. Generate small initial arrays, e.g., `n` from `0` to `6`, values from `−3` to `3`.
2. Generate `q` valid updates; for `n = 0`, allow only `q = 0`.
3. On the first copy, update every element in `[l, r]` directly.
4. On the second copy, build `d`, apply the two endpoint updates for each operation, and reconstruct once.
5. Compare element by element. On mismatch, print `n`, original array, update list, direct answer, and difference-array answer.

High-priority small cases:
- Array `[7]`, update `[0, 0]` add `−4` → `[3]`.
- Array `[0, 0, 0]`, update `[0, 2]` add `5` → `[5, 5, 5]`.
- Array `[1, 1, 1, 1]`, update `[1, 2]` add `2`, then `[2, 3]` add `−1` → `[1, 3, 2, 0]`.
- Array `[2, −2, 2]` with `q = 0` → unchanged result.
- Empty array with no updates → `[]`.

Differential testing is effective for catching off-by-one indexing bugs, though it **does not replace proving** correctness for all valid inputs. Whenever a test uncovers a bug, keep that case for regression testing after fixing.

## 14. Practice Exercises and Guided Solutions

**Exercise 1 — Interval coverage count.** Given `n = 6` positions initially `0`, three closed intervals `[0, 2]`, `[1, 4]`, and `[3, 5]` each add `1`. Find the coverage count at each position.

*Answer:* `[1, 2, 2, 2, 2, 1]`. Position `2` is covered by the first two intervals; position `3` is covered by the last two.

**Exercise 2 — Negative updates.** Given `a = [4, 4, 4, 4]`. Add `−2` to `[1, 3]`, then add `5` to `[0, 1]`. Find the final array using a difference array.

*Answer:* `[9, 7, 2, 2]`. From `[4, 4, 4, 4]` → `[4, 2, 2, 2]` → `[9, 7, 2, 2]`.

**Exercise 3 — Distinguishing interval types.** To add `3` to indices `2, 3, 4` in an array of length `7`, write the two equivalent update formulas for closed and half-open intervals.

*Answer:* Closed interval `[2, 4]` writes `d[2] += 3`, `d[5] -= 3`. Half-open interval `[2, 5)` writes the exact same two changes. The interval notation differs, while the updated index set is identical.

**Exercise 4 — Choosing a structure.** There are `200,000` elements, `200,000` range updates, and then the whole final array is printed. Is a segment tree needed?

*Answer:* If there are no interleaved queries or other requirements, an O(n + q) difference array is simpler and sufficient. A segment tree is more useful when online updates and queries are needed.

**Exercise 5 — 2D matrix.** A `2 × 3` matrix starts at `0`. Add `2` to rectangle `[0, 0]` through `[1, 1]`, then add `3` to `[1, 1]` through `[1, 2]`. Compute cells `(1, 1)` and `(0, 2)`.

*Answer:* `(1, 1) = 5` because it is covered by both rectangles; `(0, 2) = 0`. The full matrix is `[2, 2, 0]` in row 0 and `[2, 5, 3]` in row 1.

## Key Takeaways

- A **difference array** stores differences between the current element and the previous element; **prefix sums** recover the values.
- Adding `delta` to a **closed interval `[l, r]`** only requires `d[l] += delta` and `d[r+1] -= delta`.
- Batching **`q` updates first and reconstructing once** achieves O(n + q) total time.
- In 2D, a rectangle update touches **four corners** with signs `+, −, −, +`; total cost is O(q + RC).
- Difference arrays are especially well-suited for **batch/offline updates**; if queries and updates interleave, consider a Fenwick tree or segment tree.
- Indexing conventions, closed vs. half-open intervals, padding slots, initial values, and integer bounds must be clearly established from the specification.
