# Identifying Subproblems, the Divide Step, and the Combine Step

## 1. The Big Picture of Divide and Conquer

**Divide and conquer** is a technique for organizing an algorithm into three phases: **dividing** a large problem into smaller subproblems, **solving** the subproblems using the same idea or a base case, and **combining** the sub-results to obtain the correct result for the original problem.

This is not just about splitting an array into two parts. To apply divide and conquer correctly, you must answer three questions: (1) do the sub-results carry the same meaning as the parent result, (2) are all cases of the parent problem handled by the branches or the combine step, and (3) does the problem size strictly decrease so that the recursion terminates?

For example, suppose we need to sort `[8, 3, 5, 1]` in ascending order:

1. **Divide:** split into `[8, 3]` and `[5, 1]`.
2. **Conquer:** solve the two smaller sorting problems, yielding `[3, 8]` and `[1, 5]`.
3. **Combine:** merge the two sorted sequences, yielding `[1, 3, 5, 8]`.
4. **Base case:** a range with at most one element is already sorted.

If you merely concatenate `[3, 8]` and `[1, 5]` into `[3, 8, 1, 5]`, the result is still wrong: the combine step must guarantee the postcondition of the parent problem, rather than simply joining memory blocks together.

In practice, the combine phase can be very cheap, such as taking the minimum of two numbers; take linear time, such as merging two sorted halves; or require examining **candidates that cross the boundary**, as in finding the contiguous subarray with the maximum sum.

## 2. Identifying Subproblems from the Problem Statement

A **subproblem** is a smaller version of the problem being solved, having the same output format and correctness criteria, applied to a subset of the data or value domain.

Examples:

| Parent Problem | Subproblem Input | Required Subproblem Output | Combine Step |
| --- | --- | --- | --- |
| Sum a sequence | Left half and right half | Sum of each half | Add the two sums |
| Find min/max | Two ranges | Extremum of each range | min/min or max/max |
| Merge sort | Two halves of the array | Two sorted halves | Stable merge |
| Binary search | One half of the search space | Search index/result | Return the result directly, no merge |
| Maximum subarray | Two halves of the sequence | Best subarray sum in each half | Compare against the crossing candidate |
| Counting inversions | Two halves of the sequence | Inversion count and sorted sequence of each half | Count cross pairs while merging |
| Quicksort | Two regions after partitioning around a pivot | Two sorted regions | No merge needed if partitioned correctly |

To identify subproblems on your own, specify precisely:

- **Input domain:** index range `[lo, hi)`, subtree, coordinate interval, a set of points, or a candidate range.
- **Answer format:** a single value, sorted array, pair of indices, solution set, or summary statistics.
- **Measure of size reduction:** number of elements, tree height, number of bits, exponent, or interval length.
- **Information needed for combine:** is the sub-result itself sufficient, or do you also need to return prefix sum, suffix sum, positions, or an auxiliary structure?
- **Independence and overlap:** do the two branches process disjoint regions, or do they recompute the same state repeatedly?

Disjoint index halves do not automatically mean the optimal solution lies entirely within one half. In the maximum subarray problem, the best segment may extend from the end of the left half into the beginning of the right half. The combine step must handle this case.

**Distinguishing from dynamic programming:** naive recursive Fibonacci calls `F(n-1)` and `F(n-2)`, causing many states `F(k)` to be computed repeatedly. When subproblems overlap significantly, storing results via memoization or tabulation can be much more efficient. Standard merge sort has two disjoint index ranges at every node and never recomputes the same range.

## 3. The Divide Step and Index Range Representation

For Java arrays, the **half-open interval `[lo, hi)`** is very convenient:

- It contains indices `lo, lo+1, ..., hi-1`.
- Its length is `hi - lo`; empty if `lo == hi`.
- `mid = lo + (hi - lo) / 2`.
- The two halves are `[lo, mid)` and `[mid, hi)`; they are disjoint, and their union is `[lo, hi)`.
- When `hi - lo > 1`, both halves are strictly smaller than the parent range because `mid` lies strictly inside.

~~~text
[lo, hi)             is the parent range
[lo, mid)            is the left subrange
[mid, hi)            is the right subrange

lo <= mid <= hi
length(left) + length(right) = length(parent)
~~~

Use the same convention consistently throughout to avoid skipping or duplicating the element at `mid`. If you use a closed interval `[lo, hi]`, the splitting formula and base case must be adjusted consistently; never mix the two conventions.

The **base case** does not just prevent infinite recursion; it must also return the correct solution for the smallest instance. In merge sort, a range of 0 or 1 element is already sorted. For the maximum subarray sum problem **disallowing empty subarrays**, a single-element range must return that element's value, even if it is negative. Returning 0 would implicitly allow an empty subarray and fail on an all-negative array.

### Balance and Partitioning

You do not always split exactly in half:

- Merge sort typically splits nearly evenly to keep the recursion tree height `O(log n)`.
- Quicksort chooses a pivot and partitions. If the pivot produces two nearly balanced halves, typical runtime is `O(n log n)`; if it repeatedly produces regions of size `0` and `n - 1`, worst-case runtime is `O(n²)`.
- Binary search solves only **one branch** after comparing, so each step cuts the candidate range roughly in half.
- For trees, subproblems can be the left and right subtrees; they are not necessarily balanced in node count.

A valid divide design must ensure every recursive subcall is smaller than its parent, any discarded element or candidate has a valid justification, and the combine step has all required data.

## 4. The Combine Step: Classifying Solutions Before Writing Code

Once you obtain correct sub-results, you must prove that the parent solution can be constructed from them. Start by **enumerating all possible positions of a solution** relative to the split boundary.

### Combining a Single Value

For array sum, `sum(parent) = sum(left) + sum(right)`. For finding the minimum, `min(parent) = min(min(left), min(right))`. Combining takes `O(1)` and has virtually no special boundary-crossing cases.

This alone does not make the algorithm faster than a single linear loop. Its advantage may lie in a recursive structure that is easy to prove or in the ability to process independent parts in parallel.

### Merge: Combining Two Sorted Sequences

Given sorted ascending sequences `L` and `R`, use two pointers `i` and `j`:

1. Compare the current elements `L[i]` and `R[j]`.
2. Write the smaller element to the output buffer and advance that side's pointer.
3. If equal and stability is required, take the element from the **left half first**.
4. Once one side is exhausted, copy the remaining elements from the other side.
5. Copy the merged result back into the parent range.

Invariant during merge: the segment already written to the buffer consists of the smallest elements from the multiset considered so far in non-decreasing order; each element is written exactly once. Because both halves are sorted, the next smallest unused element is always at the front of one of the two halves. Combining takes `O(n)` relative to the parent range size.

### Crossing: Combining Solutions That Cross the Boundary

For **maximum subarray sum**, the subarray must be **contiguous and non-empty**. Every candidate subarray in the parent range falls into exactly one of three categories:

1. Lies entirely to the left of `mid`.
2. Lies entirely to the right of `mid`.
3. Contains elements on both sides of `mid`.

The first two categories are returned by the two recursive calls. The third category is expressed as:

~~~text
bestCross = bestSuffix(left) + bestPrefix(right)
answer    = max(bestLeft, bestRight, bestCross)
~~~

`bestSuffix(left)` is the maximum sum of a **non-empty** suffix ending at `mid - 1`. `bestPrefix(right)` is the maximum sum of a **non-empty** prefix starting at `mid`. Joining these two gives a contiguous subarray crossing the boundary; conversely, every boundary-crossing subarray consists of a left suffix and a right prefix. Thus, the combine step **exhaustively** examines all candidates.

Never replace `bestCross` with `bestLeft + bestRight`: the two individual optimal subarrays may not touch each other, so adding them does not necessarily form a contiguous subarray.

To compute `bestSuffix`, scan from `mid - 1` down to `lo`; to compute `bestPrefix`, scan from `mid` up to `hi - 1`. Each pass is linear, total combine time is `O(hi - lo)`, and local variable memory is `O(1)`.

## 5. When Subproblem Results Are Not Enough: Designing a Stronger Summary

The maximum subarray problem can be solved by scanning for the crossing case at each node. However, if you want to **combine two precomputed ranges in `O(1)`**, you can have each subproblem return four fields:

- **sum**: total sum of the entire range.
- **prefix**: maximum non-empty prefix sum.
- **suffix**: maximum non-empty suffix sum.
- **best**: maximum non-empty contiguous subarray sum.

For two adjacent ranges `A` and `B`, we have:

~~~text
sum(A+B)    = sum(A) + sum(B)
prefix(A+B) = max(prefix(A), sum(A) + prefix(B))
suffix(A+B) = max(suffix(B), sum(B) + suffix(A))
best(A+B)   = max(best(A), best(B), suffix(A) + prefix(B))
~~~

For a single-element range `[x]`, all four values equal `x`. These formulas hold even when `x` is negative, provided the **non-empty subarray** definition is maintained consistently.

This illustrates a crucial skill when identifying subproblems: **subproblem outputs must carry enough information to combine**. Keeping only `best` does not tell you the extreme boundary-crossing subarray; adding `prefix` and `suffix` solves that.

This summary structure is also the foundation for building a segment tree for maximum subarray sum queries over multiple ranges. It demonstrates the connection between divide and conquer and segment-based data structures, though not every divide-and-conquer algorithm requires a segment tree.

## 6. Proving Correctness by Induction

A divide-and-conquer algorithm is usually proved **by induction on input size**:

1. **Base case:** when the input is small enough, the function returns the exact answer.
2. **Inductive hypothesis:** all recursive calls on inputs smaller than `n` return correct results.
3. **Valid division:** the recursive calls receive the exact required sub-domains and each has strictly smaller size.
4. **Complete combination:** using correct sub-results, handle all boundary-crossing cases (if any), preserve the data, and produce the correct parent result.
5. **Termination:** the size strictly decreases, so the recursion eventually reaches the base case.

**For merge sort:** both halves are sorted by the inductive hypothesis. Since the smallest remaining element is always at the head of one of the two sequences, the merge procedure repeatedly picks the true minimum. When both are exhausted, the entire parent range is sorted in non-decreasing order and preserves all original elements. Choosing the left side first when comparing equal keys keeps the sort stable.

**For maximum subarray:** any subarray lies on the left, lies on the right, or crosses `mid`; there is no fourth category. The two recursive branches optimally solve the first two categories, while scanning suffix/prefix solves the last. Taking the maximum of the three answers is therefore optimal over the whole range.

**Termination:** if `hi - lo > 1`, then `mid` lies strictly inside `(lo, hi)`, so both subcalls are shorter. The base case `hi - lo <= 1` in merge sort or `hi - lo == 1` in maximum subarray prevents infinite recursion on the same range.

The proof of **correctness** must be kept separate from the analysis of **complexity**. An algorithm can be correct yet too slow, or fast yet miss boundary-crossing solutions.

## 7. Recurrence Relations and Complexity Estimation

Let `T(n)` be the time to solve a problem of size `n`. If there are `a` equivalent subproblems of size `n / b` and the work outside recursive calls is `f(n)`, a common recurrence is:

~~~text
T(n) = a * T(n/b) + f(n)
~~~

Note that `n` can be odd, so true sizes use floor/ceil. For algorithms with unbalanced splits or data-dependent inputs, do not mechanically apply the `n / b` form.

| Algorithm | Representative Recurrence | Time |
| --- | --- | --- |
| Binary search | `T(n) = T(n/2) + O(1)` | `O(log n)` |
| Computing sum/min/max via two halves | `T(n) = 2T(n/2) + O(1)` | `O(n)` |
| Merge sort | `T(n) = 2T(n/2) + O(n)` | `O(n log n)` |
| Maximum subarray with crossing scan | `T(n) = 2T(n/2) + O(n)` | `O(n log n)` |
| Fast exponentiation, `O(1)` multiplication | `T(n) = T(n/2) + O(1)` | `O(log n)` in the exponent |
| Maximally unbalanced Quicksort | `T(n) = T(n-1) + O(n)` | `O(n²)` |

**Why is merge sort `O(n log n)`?** The nearly balanced recursion tree has `O(log n)` levels; at each level, the ranges are disjoint and the total number of elements merged is `O(n)`; hence total work is `O(n)` multiplied by `O(log n)`. You cannot conclude that every halving algorithm is `O(log n)`: binary search solves **one** half, whereas merge sort solves **both** halves.

**Space complexity** must also be analyzed:

- Merge sort with a single shared `n`-element buffer uses `O(n)` auxiliary memory and `O(log n)` stack space.
- Maximum subarray with a crossing scan needs no auxiliary array, but recursion uses `O(log n)` stack space thanks to balanced splitting.
- Recursive binary search needs `O(log n)` stack space, whereas an iterative variant uses `O(1)`.
- Severely unbalanced Quicksort can reach `O(n)` depth, causing a `StackOverflowError` on large inputs if the implementation lacks depth-limiting safeguards.

The Master theorem can help solve certain standard recurrences, but first you must **accurately count the number of branches, their sizes, and the combine cost**, rather than guessing from the algorithm's name.

## 8. Standalone Java 17 Example: Merge Sort and Maximum Subarray

This example illustrates two genuinely different combine styles: merging ascending sequences and checking boundary-crossing candidates. The code uses half-open ranges `[lo, hi)` and computes midpoints safely within Java array index bounds.

Save as **DivideConquerDemo.java**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public class DivideConquerDemo {
    // Returns a new sorted array; leaves input unchanged.
    static int[] mergeSorted(int[] input) {
        Objects.requireNonNull(input, "input");
        int[] a = input.clone();
        int[] buffer = new int[a.length];
        sortRange(a, buffer, 0, a.length);
        return a;
    }

    private static void sortRange(int[] a, int[] buffer, int lo, int hi) {
        if (hi - lo <= 1) {
            return;
        }

        int mid = lo + (hi - lo) / 2;
        sortRange(a, buffer, lo, mid);
        sortRange(a, buffer, mid, hi);
        merge(a, buffer, lo, mid, hi);
    }

    // Both halves [lo,mid) and [mid,hi) are sorted.
    private static void merge(
            int[] a, int[] buffer, int lo, int mid, int hi) {
        int i = lo, j = mid, w = lo;

        while (i < mid && j < hi) {
            if (a[i] <= a[j]) {
                buffer[w++] = a[i++]; // Take left first on ties.
            } else {
                buffer[w++] = a[j++];
            }
        }
        while (i < mid) {
            buffer[w++] = a[i++];
        }
        while (j < hi) {
            buffer[w++] = a[j++];
        }
        System.arraycopy(buffer, lo, a, lo, hi - lo);
    }

    // Maximum sum of a NON-EMPTY contiguous subarray.
    static long maximumSubarraySum(int[] input) {
        Objects.requireNonNull(input, "input");
        if (input.length == 0) {
            throw new IllegalArgumentException("array must not be empty");
        }
        return bestRange(input, 0, input.length);
    }

    private static long bestRange(int[] a, int lo, int hi) {
        if (hi - lo == 1) {
            return a[lo];
        }

        int mid = lo + (hi - lo) / 2;
        long left = bestRange(a, lo, mid);
        long right = bestRange(a, mid, hi);

        long running = 0L;
        long suffix = Long.MIN_VALUE;
        for (int i = mid - 1; i >= lo; i--) {
            running += a[i];
            suffix = Math.max(suffix, running);
        }

        running = 0L;
        long prefix = Long.MIN_VALUE;
        for (int i = mid; i < hi; i++) {
            running += a[i];
            prefix = Math.max(prefix, running);
        }

        return Math.max(Math.max(left, right), suffix + prefix);
    }

    public static void main(String[] args) {
        int[] source = {8, 3, 5, 1, 3};
        System.out.println("sorted = " +
                Arrays.toString(mergeSorted(source)));
        System.out.println("original = " + Arrays.toString(source));

        int[] data = {-2, 1, -3, 4, -1, 2, 1, -5, 4};
        System.out.println("maximum sum = " + maximumSubarraySum(data));
        System.out.println("all negative = " +
                maximumSubarraySum(new int[]{-8, -3, -5}));
        System.out.println("empty sorted = " +
                Arrays.toString(mergeSorted(new int[0])));

        try {
            maximumSubarraySum(new int[0]);
        } catch (IllegalArgumentException e) {
            System.out.println("empty maximum: " + e.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later** in the directory containing the file:

~~~bash
javac DivideConquerDemo.java
java DivideConquerDemo
~~~

**Exact stdout:**

~~~text
sorted = [1, 3, 3, 5, 8]
original = [8, 3, 5, 1, 3]
maximum sum = 6
all negative = -3
empty sorted = []
empty maximum: array must not be empty
~~~

### Code Walkthrough

**`mergeSorted`** clones the array so the input is not modified. `sortRange` splits `[lo, hi)` into two halves until reaching base cases of length 0 or 1. `merge` uses two pointers and a shared buffer, always placing the next smaller element; on ties, it takes from the left side first. The result is non-decreasing; time complexity is `O(n log n)`, auxiliary memory `O(n)`, and stack `O(log n)`.

**`maximumSubarraySum`** rejects empty arrays because empty subarrays are disallowed. For a single element, the result is that element's value, so all-negative arrays still work correctly. `bestRange` computes the two sub-answers, scans the maximum non-empty suffix on the left and the maximum non-empty prefix on the right, and takes the maximum across all three cases. Time complexity is `O(n log n)`, stack `O(log n)`, with no extra array allocations.

Sum variables use **`long`** to avoid `int` overflow when many elements have large values. For a valid Java `int[]` array, the mathematical sum of any range fits within `long`; this does not automatically hold if the input is `long[]` or an unbounded stream.

For maximum subarray requiring only the optimal sum, there is also **Kadane's algorithm in `O(n)` time and `O(1)` space**; the divide-and-conquer solution here clarifies the role of crossing combination and proof structure, rather than claiming it is optimal for every scenario.

If you also need to return the indices `[start, end)` of the optimal subarray, you must include indices in the subproblem return values and define a clear tie-breaking rule when multiple subarrays share the same sum. Never return only the sum and try to guess the indices from it.

## 9. Differences Between Divide and Conquer, Recursion, and Dynamic Programming

These three concepts are related but not identical:

- **Recursion** is a programming technique where a function calls itself (directly or indirectly); it does not by itself define a splitting or combining strategy.
- **Divide and conquer** is a problem-solving strategy using smaller parts, typically implemented recursively, though it can also be simulated with an explicit stack or processed bottom-up.
- **Dynamic programming** is a strategy that exploits overlapping subproblems and optimal substructure, caching or building results in dependency order to avoid recomputation.

Merge sort divides into two non-overlapping halves; naive recursive Fibonacci has many duplicate states; a one-off maximum subarray query can use divide and conquer, whereas if there are interleaved updates and queries, a segment tree with the four-field summary is more suitable.

When subproblems have heavy data dependencies, "dividing" does not automatically enable parallelization. Even with two independent branches, parallel execution incurs task creation, synchronization, and memory overhead; small sizes must be bounded so overhead does not exceed the benefit.

## 10. Design Workflow for a New Problem

1. **Write the input/output contract.** A number, an array, an index pair, or a summary? Is empty input valid?
2. **Define the problem size measure.** Usually `hi - lo` for arrays or node count for trees.
3. **Determine the base case.** At the smallest size, what result is correct?
4. **Divide with an exact rule.** Specify boundaries clearly and avoid dropped or duplicated elements.
5. **Classify solution locations.** Left-only, right-only, or crossing the boundary?
6. **Design a sufficiently strong sub-result.** Do you need sum, prefix, suffix, index pairs, a result tree, or a buffer?
7. **Prove the combine step.** Given correct sub-results, why is the parent result correct and data-preserving?
8. **Write the recurrence.** Count the number of subcalls, the size of each subcall, and the divide/combine work.
9. **Test edge cases.** Empty, single element, all negatives, duplicates, integer extremes, and odd sizes.
10. **Evaluate alternatives.** Does divide and conquer actually beat a single scan, direct sorting, or dynamic programming?

### Pseudocode Template

~~~text
solve(problem):
    if isBaseCase(problem):
        return solveDirectly(problem)

    subproblems = divide(problem)
    answers = []
    for subproblem in subproblems:
        answers.add(solve(subproblem))
    return combine(problem, answers)
~~~

This is **template pseudocode**, not a complete Java program. A concrete problem must clearly define `isBaseCase`, `divide`, and `combine` along with their invariants; the number of branches may be one, two, or more.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Subcalls do not decrease problem size | Infinite recursion or stack overflow | Prove `hi - lo` shrinks and add base case |
| Mixing closed and half-open intervals | Skipping or duplicating `mid` | Consistently use `[lo, mid)` and `[mid, hi)` |
| Simply concatenating sorted halves | Combined sequence may not be sorted | Perform a proper merge |
| Forgetting boundary-crossing solutions | Incorrect maximum subarray or pair counts | Classify solutions and handle crossing case |
| Adding `bestLeft + bestRight` in max subarray | Joins two non-adjacent segments | Add `bestSuffixLeft + bestPrefixRight` |
| Base case returns 0 for all-negative arrays | Violates non-empty subarray contract | Return the element's value in the base case |
| Sub-results carry too little information | Cannot compute parent result | Add summary fields needed for combining |
| Assuming every halving algorithm is `O(log n)` | Underestimates runtime cost | Count branches and work per level |
| Repeatedly copying subarrays | Wastes memory and time | Pass indices and reuse an appropriate buffer |
| Ignoring stack/buffer memory | Misstates space complexity | Distinguish stack, output, and auxiliary allocations |
| Poor pivot choice in Quicksort | Severely unbalanced partitions | Analyze worst case and improve pivot selection |
| Losing stability on equal keys | Reorders records with equal keys | Pick left side first during merge when needed |

A quick sanity check: in every call, write down the **invariant known before combine** and the **postcondition that must hold after combine**. If you cannot prove the link between these two statements, your algorithm is missing a key argument.

## 12. Property-Based Testing and Exercises

### Properties to Verify

**Merge sort:**

- The output array is non-decreasing across every adjacent pair of elements.
- Multiplicity of every value is preserved, including duplicates and negatives.
- `mergeSorted` does not mutate the input because it clones it first.
- Ranges of length 0 or 1 hit the base case; no boundary bugs when `n` is odd.
- For variants sorting keyed records, using `<=` to take the left side first preserves relative order of equal-key records.

**Maximum subarray:**

- For a single-element array `[x]`, the answer equals `x`.
- For an all-negative array, the answer equals the maximum element, not `0`.
- For small arrays, compare against `O(n²)` brute force checking all non-empty subarrays.
- When positives and negatives are mixed, the crossing candidate must form a contiguous segment.
- Input is not mutated; sums use `long` to handle sums exceeding `int` range.

### Test Suite

| Input | Expected Output |
| --- | --- |
| `[]` | `mergeSorted` returns `[]`; `maximumSubarraySum` throws an error |
| `[5]` | `mergeSorted` returns `[5]`; `maximumSubarraySum` returns `5` |
| `[-8, -3, -5]` | `maximumSubarraySum` returns `-3` |
| `[8, 3, 5, 1, 3]` | `mergeSorted` returns `[1, 3, 3, 5, 8]` |
| `[4, 4, 4]` | `mergeSorted` keeps all three copies |
| `[-2, 1, -3, 4, -1, 2, 1, -5, 4]` | `maximumSubarraySum` returns `6` |
| `[Integer.MAX_VALUE, Integer.MAX_VALUE]` | `maximumSubarraySum` returns `4294967294` as `long` |
| Already sorted / reverse sorted arrays | `mergeSorted` remains correct and `O(n log n)` with this implementation |
| `null` | Both methods reject via `Objects.requireNonNull` |

### Practice Exercises

1. Draw the merge sort recursion tree for `[8, 3, 5, 1, 3]`. Label the `[lo, hi)` range at each node and trace the merges in order. Verify no element is dropped when `n` is odd.
2. Sum an array by splitting in half: write the base case and combine formula, and prove correctness by induction. Compare its complexity with a single linear scan.
3. Trace maximum subarray on `[-2, 1, -3, 4, -1, 2, 1, -5, 4]`; at the root node find `bestLeft`, `bestRight`, and `bestCross`, and explain the final result.
4. Count inversions (`i < j` and `a[i] > a[j]`) using merge sort; when an element is taken from the right half before the current element of the left half, how many new crossing inversions are counted?
5. Analyze `T(n) = T(n/2) + O(1)`, `T(n) = 2T(n/2) + O(1)`, and `T(n) = 2T(n/2) + O(n)` using recursion trees; explain why the branching factor is crucial.
6. Build a `(sum, prefix, suffix, best)` summary structure for each range and prove its combine formulas, including when all numbers are negative.
7. Why can Quicksort degrade to `O(n²)` if the pivot is always the minimum value? Draw the subproblem sizes at each level.

**Conclusion:** before using recursion, identify **which subproblems preserve the contract**, **which division strictly shrinks them**, and **which combine step preserves correctness**, including boundary-crossing cases. Only after proving those properties can recurrence relations accurately evaluate algorithm performance.
