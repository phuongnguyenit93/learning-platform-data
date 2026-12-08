# Shell Sort and the Role of the Gap Sequence

## Learning Objectives

After this lesson, you can:

1. Describe **Shell sort** as a sequence of **gapped insertion sort** passes and distinguish it from standard insertion sort.
2. Understand how the **gap sequence** governs index grouping, processing order, and element movement cost.
3. Trace a `gap = h` pass by hand, check the **h-sorted** invariant, and explain why the final `gap = 1` pass guarantees the array is sorted.
4. Implement ascending Shell sort in Java 17+, test empty arrays, duplicate values, and negative numbers, and explain the output of each pass.
5. Distinguish its properties: **in-place**, **not guaranteed stable**, gap-dependent running time, and `O(1)` auxiliary memory.
6. Compare common gap-sequence choices without confusing empirical efficiency with a theoretical guarantee.

## 1. Intuition: Fixing Insertion Sort's Weakness with Long-Distance Moves

Standard **insertion sort** scans elements from left to right, placing each element into its proper spot in the sorted prefix by shifting larger values right. It is very efficient on nearly sorted data, yet on a reversed array, a small element near the end may have to shift across nearly the entire array. Standard insertion sort's worst-case complexity is `Θ(n²)` comparisons/moves.

**Shell sort** improves this idea by allowing elements to **move across distances larger than one position in early passes**, then gradually shrinking the distance:

```text
Standard insertion sort: distance between two compared elements = 1.

Shell sort:
     gap = 4  -> sort elements spaced 4 apart
     gap = 2  -> sort elements spaced 2 apart
     gap = 1  -> insertion sort finishes the array
```

When `gap` is large, an element near the back can move forward quickly because each shift jumps across multiple indices. Subsequent passes with smaller gaps bring the array progressively closer to its final order. The `gap=1` pass finishes sorting completely.

Shell sort is a **comparison sorting algorithm** on sequences, commonly implemented **in-place** on arrays. It does not allocate an extra length-`n` array; it needs only a few temporary variables. The name "Shell" honors Donald Shell, who proposed the algorithm in 1959.

The problem specified here:

- **Input:** a non-`null` array `int[] a`, length `n≥0`, possibly containing negative numbers, duplicates, and extreme `int` values.
- **Output:** the same array `a` sorted **non-decreasingly**, i.e., `a[0] ≤ a[1] ≤ ... ≤ a[n-1]`.
- **Preservation:** no elements added or removed, and the multiplicity of each value stays unchanged.
- **Equality policy:** requires only value ordering; the algorithm **does not guarantee preserving the relative order of records with equal keys**.

If descending order or sorting records by a Comparator is required, update the comparison consistently and define the ordering relation clearly.

## 2. What Does a Gap-h Pass Do?

Suppose `h` is a positive integer. Indices are partitioned by their **remainder modulo h**. Each group consists of positions spaced exactly `h` apart:

```text
n = 8, h = 4

Group 0: indices 0, 4
Group 1: indices 1, 5
Group 2: indices 2, 6
Group 3: indices 3, 7
```

One **h-insertion sort** pass sorts each group in ascending order, yet **writes directly back into those same positions of the original array**. There is no need to extract groups into auxiliary arrays.

Example:

```text
Before gap = 4:
Indices: 0  1  2  3  4  5  6  7
Values:  9  8  3  7  5  6  4  1

Group 0: [9,5] -> [5,9]
Group 1: [8,6] -> [6,8]
Group 2: [3,4] -> [3,4]
Group 3: [7,1] -> [1,7]

After gap = 4:
Values:  5  6  3  1  9  8  4  7
```

The array is not yet ascending left to right because `5 > 3` and `6 > 1`. However, it satisfies the **4-sorted** property: every element at index `i≥4` is greater than or equal to the element at `i-4`.

### Definition of h-Sorted

For an array `a` and `h≥1`, the array is called **h-sorted** if:

\[
\forall i\in[h,n-1],\qquad a[i-h]\le a[i].
\]

Equivalently, all subsequences:

\[
a[r],a[r+h],a[r+2h],\ldots
\]

for `r=0,1,\ldots,h-1` (where indices are valid) are non-decreasing.

- `h=4`: only groups spaced 4 apart need to be ordered.
- `h=2`: even positions form one sorted sequence and odd positions form one sorted sequence.
- **`h=1`:** the entire array itself must be non-decreasing. Therefore, **one insertion sort pass with gap 1 suffices to complete sorting**, regardless of the initial array.

This is the **post-pass invariant** for a gap pass; it does not mean subsequent passes always preserve the `h-sorted` property for every previously used gap. What we need to prove the output is right is that the final `h=1` pass sorts the whole array.

## 3. Mechanics of Gapped Insertion Sort

For a gap `h`, iterate index `i` from `h` to `n-1`:

1. Save `temp = a[i]` so the element being inserted is not lost.
2. Start `j=i`.
3. While `j≥h` and `a[j-h]>temp`, shift `a[j-h]` to `a[j]`; then decrease `j` by `h`.
4. Write `temp` into `a[j]` once the proper slot **within the residue class modulo h** is found.
5. Advance to the next `i`.

Pseudocode for one pass:

```text
GAPPED_INSERTION(a, h):
    require: 1 <= h < n  (for n >= 2)
    for i from h to n-1:
        temp <- a[i]
        j <- i

        while j >= h and a[j-h] > temp:
            a[j] <- a[j-h]
            j <- j-h

        a[j] <- temp
```

The difference from standard insertion sort is that `j` decreases by **h**, not 1. Each insertion only compares and shifts within one congruence class `j mod h`.

Comparing `a[j-h] > temp` rather than `>=` keeps a single pass from actively reordering **equal-key elements within the same group**; however, **Shell sort as a whole can still be unstable**, because groups interleave across different gaps in subsequent passes.

### Insertion Example with h = 2

Suppose at some point in the gap-2 pass the even positions are:

```text
Even indices:  0    2    4    6
Values:        3    5    9    4
                              ^
                            temp=4
```

When inserting 4 into the group: shift 9 to index 6, shift 5 to index 4, then write 4 at index 2. The even-index sequence becomes `[3,4,5,9]`. Elements at odd positions are untouched by this insertion.

Because Shell sort uses multiple gap passes, an element can travel far in just a few shifts. That is why choosing initial distances and a gap-reduction schedule can substantially improve performance over direct insertion sort on highly scrambled arrays.

## 4. The Gap Sequence Governs the Sorting Process

A **gap sequence** is a sequence of positive integers `h_1,h_2,...,h_t`, normally applied in **descending order**, ending with **`h_t=1`** to guarantee complete sorting.

Each gap determines:

- Which pairs of positions are compared and can exchange elements in a pass.
- The number of **congruence groups** under the gap and the length of each group.
- How quickly elements can move close to their final positions.
- Total passes, comparisons, shifts, and memory access patterns.

A gap sequence cannot be judged solely by **pass count**. A sequence with fewer passes can leave too many inversions for the `gap=1` pass to fix; a sequence with helpful intermediate steps can reduce total work.

### Halving Sequence (Original Shell)

An easy-to-understand and easy-to-implement choice:

\[
h_1=\lfloor n/2\rfloor,\quad
h_{k+1}=\lfloor h_k/2\rfloor
\]

until reaching `1`, after which it stops. Examples:

| Size `n` | Gap Sequence Executed |
| ---: | --- |
| 0 or 1 | No passes needed |
| 5 | `2,1` |
| 8 | `4,2,1` |
| 10 | `5,2,1` |
| 16 | `8,4,2,1` |
| 25 | `12,6,3,1` |

Pros: very easy to generate, no gap list to store, `O(log n)` passes for `n≥2`. Cons: worst-case performance can reach quadratic; gaps are repeated multiples/halvings so across several passes positions are paired in fairly similar patterns.

**Do not conclude halving is "always bad" or another sequence is "always best"** based on just one short array or a single benchmark.

### Some Common Gap Sequences

The sequences below are often **listed ascending in literature**, yet must be **filtered to values smaller than `n` and run in descending order** in Shell sort:

| Sequence Name | Initial Ascending Values | Idea / Notes |
| --- | --- | --- |
| **Hibbard** | `1,3,7,15,31,...` as `2^k-1`, `k≥1` | Produces gaps that are not mere successive halvings; use `gap<n`. |
| **Knuth** | `1,4,13,40,121,...` via `h_{k+1}=3h_k+1` from `h_1=1` | Simple and common; for `n=20`, executes `13,4,1`. |
| **Ciura** | `1,4,10,23,57,132,301,701,1750` | Empirical gaps commonly used for matching data sizes; extending to larger sizes requires explicitly stating the extension rule. |
| **Halving** | Generated from `⌊n/2⌋` dividing by 2 repeatedly | Depends directly on `n`; e.g., `n=20` gives `10,5,2,1`. |

Software may use other sequences as long as the correctness contract holds. There is no guarantee that Ciura, Knuth, or Hibbard runs fastest across **every** input type, size, hardware, and comparison cost.

### Rules for a Valid Gap Schedule

For `n≥2`, a controllable schedule should:

1. Use only positive integer gaps; typically skip `h≥n` since that pass performs zero insertions.
2. Run from largest to smallest gap, normally **strictly decreasing** to avoid redundantly reprocessing the same gap.
3. **End with gap 1**; stopping at gap 2 can leave even/odd groups sorted while the overall array is still unsorted.
4. Be well-defined for small `n`, when gaps might coincide, or when gap generation risks integer overflow.
5. Be measured/tested on the actual target data distribution, while distinguishing empirical findings from mathematical bounds.

Correctness does not require gaps to be multiples of each other. That is one reason many gap sequences have been studied: **the order and structure of gaps change which elements meet one another** in passes before the final pass.

## 5. Full Walkthrough: gap 4 → 2 → 1

Consider the input:

```text
a = [9, 8, 3, 7, 5, 6, 4, 1]
n = 8
gap = floor(n/2) = 4
```

### Pass 1 — gap = 4

Groups of two elements:

- Indices `0,4`: `[9,5]` → `[5,9]`.
- Indices `1,5`: `[8,6]` → `[6,8]`.
- Indices `2,6`: `[3,4]` → unchanged.
- Indices `3,7`: `[7,1]` → `[1,7]`.

Result:

```text
[5, 6, 3, 1, 9, 8, 4, 7]
```

Every element at index `i≥4` is no smaller than the element at index `i-4`. The array is **4-sorted**, though not yet fully sorted.

### Pass 2 — gap = 2

Split into two groups by index:

- **Even positions** `0,2,4,6`: `[5,3,9,4]` → `[3,4,5,9]`.
- **Odd positions** `1,3,5,7`: `[6,1,8,7]` → `[1,6,7,8]`.

Placed back at their indices:

```text
[3, 1, 4, 6, 5, 7, 9, 8]
```

The array is now **2-sorted**: even indices and odd indices separately have non-decreasing values. Adjacent out-of-order pairs remain, such as `3>1` and `6>5`.

### Pass 3 — gap = 1

All positions belong to a single group. Element-by-element insertion sort completes the ordering:

```text
[1, 3, 4, 5, 6, 7, 8, 9]
```

Simply remember that **each gap pass orders its corresponding groups**; the `gap 1` pass is what directly certifies the whole array is ordered. Do not mistake "looks closer to sorted after gap 4" for "sorting is complete."

| Pass | Gap | Array After Pass | Invariant Established |
| ---: | ---: | --- | --- |
| Before | — | `[9,8,3,7,5,6,4,1]` | None yet |
| 1 | 4 | `[5,6,3,1,9,8,4,7]` | 4-sorted |
| 2 | 2 | `[3,1,4,6,5,7,9,8]` | 2-sorted |
| 3 | 1 | `[1,3,4,5,6,7,8,9]` | 1-sorted = sorted |

## 6. Java 17+: Shell Sort with Halving Gap Sequence

This example is a complete program saved as **`ShellSortDemo.java`**. It sorts an `int[]` array **in-place**, prints the array after each gap pass, and checks the postcondition. The method requires a non-`null` input.

```java
import java.util.Arrays;
import java.util.Objects;

public class ShellSortDemo {
    public static void shellSort(int[] a) {
        Objects.requireNonNull(a, "a");

        for (int gap = a.length / 2; gap > 0; gap /= 2) {
            for (int i = gap; i < a.length; i++) {
                int value = a[i];
                int j = i;

                while (j >= gap && a[j - gap] > value) {
                    a[j] = a[j - gap];
                    j -= gap;
                }

                a[j] = value;
            }

            System.out.println(
                    "gap=" + gap + ": " + Arrays.toString(a));
        }
    }

    public static boolean isSorted(int[] a) {
        Objects.requireNonNull(a, "a");

        for (int i = 1; i < a.length; i++) {
            if (a[i - 1] > a[i]) {
                return false;
            }
        }

        return true;
    }

    public static void main(String[] args) {
        int[] a = {9, 8, 3, 7, 5, 6, 4, 1};
        System.out.println("before: " + Arrays.toString(a));

        shellSort(a);

        System.out.println("after: " + Arrays.toString(a));
        System.out.println("sorted: " + isSorted(a));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac ShellSortDemo.java
java ShellSortDemo
```

Exact standard output:

```text
before: [9, 8, 3, 7, 5, 6, 4, 1]
gap=4: [5, 6, 3, 1, 9, 8, 4, 7]
gap=2: [3, 1, 4, 6, 5, 7, 9, 8]
gap=1: [1, 3, 4, 5, 6, 7, 8, 9]
after: [1, 3, 4, 5, 6, 7, 8, 9]
sorted: true
```

**Explanation of each part of the code:**

- `for (gap = n/2; gap > 0; gap /= 2)` generates the halving gap sequence and finishes after gap 1. For `n=0` or `n=1`, the loop does not execute; the array is already ordered.
- `i` runs from `gap`, because only elements with at least one preceding element in the same group need insertion.
- `value=a[i]` holds the element to place into its proper spot while larger elements shift right by `gap`.
- `j>=gap` ensures `j-gap` is always a valid index.
- `a[j-gap]>value` sorts **ascending**. Do not use subtraction `a[j-gap]-value` as a comparison condition because subtracting two `int` values can overflow.
- `a[j]=value` writes the saved element into its proper slot after shifting; if already in place, this simply reassigns the same value.
- `shellSort` mutates **the input array itself**, without returning a new array. Printing each gap is for study; in a real library, printing would be omitted.
- `isSorted` checks only the ordering relation, not **multiset preservation**. For full testing, compare against a clone sorted with `Arrays.sort`.

This is pure Java 17+, using standard `Arrays` and `Objects` APIs. For negative elements, duplicate elements, or `Integer.MIN_VALUE` and `Integer.MAX_VALUE`, the `>` comparison remains valid. If the array is `null`, the program throws `NullPointerException` via `Objects.requireNonNull`; that is part of the example method's contract.

## 7. Proving Correctness and Termination

### Invariant Within a Gap-h Pass

For fixed `h>0`, when processing `i` in ascending order, we only insert `a[i]` into the group of indices:

\[
i\bmod h,\; i\bmod h+h,\; i\bmod h+2h,\ldots,i.
\]

**Invariant:** before inserting the element at `i`, the previously processed elements of that same group form a non-decreasing sequence; after inserting by shifting larger elements right, that group remains non-decreasing.

- **Initialization:** the first element of each group (one element) is trivially ordered.
- **Maintenance:** `value` is placed after elements `≤value` and before elements `>value` in the group's prefix. Other elements are merely shifted by one group position, so prefix order is preserved.
- **Pass termination:** every element of every group has been placed into its sorted spot within the group; thus the entire array is **h-sorted**.

### Why Does Full Shell Sort Sort Correctly?

In the **final pass `h=1`**, there is only one group containing all indices `0,1,...,n-1`. The invariant of gapped insertion sort for `h=1` concludes that the whole group is sorted non-decreasingly, satisfying the sorting postcondition.

Furthermore, each step only **shifts and reinserts existing elements**, neither creating new values nor dropping elements, so the value multiset is preserved.

Therefore, **any finite sequence of positive integer gaps, validly processed and ending with `gap=1`, produces a correctly sorted result** if each gapped insertion pass is implemented properly. Performance can vary widely, yet this basic correctness property does not depend on choosing halving, Knuth, or Ciura.

### Termination

- The number of gaps in the halving sequence is finite: `gap` starts at `⌊n/2⌋`, undergoes integer division by 2 each step, and eventually reaches 0.
- In each gap pass, `i` increases from `gap` to `n-1`, taking finitely many steps.
- In the `while` loop, `j` decreases by `gap>0` and always remains non-negative; it cannot loop forever.

The algorithm therefore terminates on every valid finite `int[]` array.

## 8. Complexity: What Is Certain vs. What Depends on Gaps?

### Cost of One Gap Pass

For a gap `h`, the sequence splits into `h` groups (some may be empty if `h>n`). Each group has roughly `n/h` elements. Insertion sort on a group of length `m` has worst-case cost `O(m²)` comparisons/shifts.

Summing costs across groups for one pass:

\[
O\!\left(\sum_{r=0}^{h-1}m_r^2\right)
=O\!\left(n+\frac{n^2}{h}\right)
\quad (1\le h<n).
\]

When `h` is large, each group is shorter, so that pass can run relatively quickly. When `h=1`, the single-pass upper bound is the standard `O(n²)` of insertion sort. However, earlier large-gap passes **can make the gap-1 pass substantially lighter** on real data.

### Case of the Halving Sequence

- There are `O(log n)` gap passes when `n≥2`.
- Summing per-pass bounds for the halving sequence yields a worst-case upper bound of **`O(n²)`**.
- On an already sorted array, each pass still scans indices while the shift loop barely executes; total work in this implementation is **`O(n log n)`**.
- **Auxiliary space `O(1)`**: variables `gap`, `i`, `j`, `value`; the input array is mutated in-place.
- For other gap sequences, pass counts and cost bounds change; do not claim "all Shell sort variants are `O(n log n)` worst-case."

**Note on phrasing:** `O(n²)` here is a safe **upper bound** for the halving version. Stating a tight bound `Θ(...)` for another gap family requires dedicated analysis, not extrapolating from a few benchmark runs.

### Why Can the Gap Sequence Have Such a Strong Impact?

1. **Large gaps move elements far:** a small element near the end can jump forward many positions in just a few shifts.
2. **Intermediate gaps mix groups:** a schedule full of strongly divisible gaps can leave inversion patterns hard to fix in pass 1; varied intervals introduce more diverse comparison pairs.
3. **Gaps shrinking too quickly:** resembles plain insertion sort on still-scrambled data, causing many shifts.
4. **Too-large or repeated gaps:** if `h≥n`, zero insertions happen; repeating `h` finds the array already h-sorted, so the second pass does little.
5. **Memory access and CPU behavior:** large gaps cause strided accesses; pass count, shift volume, and memory locality all affect wall-clock time.
6. **Data distribution and size:** nearly sorted, reversed, random, many duplicate keys, or nearly distinct keys can yield different measurements.

Empirical performance must measure **the entire run**. A sequence with fewer comparisons might not always win if it trades away cache locality; nor can it be judged solely by the number of gaps.

## 9. Is Shell Sort Stable?

**Not guaranteed stable.** A stable sort means that if two records have **equal keys**, their relative order in the output must match their order in the input.

Counterexample with `n=4`, halving gaps `2,1`. Denote `2A` and `2B` as two distinct records sharing numeric key `2`:

```text
Input:               [2A, 3, 1, 2B]
                          gap=2
Index group 0,2:     [2A,1] -> [1,2A]
Index group 1,3:     [3,2B] -> [2B,3]

After gap=2:         [1, 2B, 2A, 3]
After gap=1:         [1, 2B, 2A, 3]
```

In the input, `2A` came before `2B`; in the output, `2B` comes before `2A`, even though both records have the same key. The `gap=1` pass can use strict `>` comparison and never directly swap equal keys, yet **the order inversion already happened during the `gap=2` pass**. Hence using `>` instead of `>=` cannot make Shell sort as a whole stable.

- For **plain integers**, two `2`s carry no distinct identity, so the output is still a valid sorted value sequence.
- For **records**, if business rules require preserving equal-key order, choose a stable algorithm or add the input index to the comparison key (when that extra cost/specification is acceptable).

An algorithm can be right on **value order** yet fail a business contract requiring **stability**. Stability must therefore be stated explicitly in the specification.

## 10. Comparing Shell Sort with Related Algorithms

| Algorithm | Idea | Key Characteristics |
| --- | --- | --- |
| **Insertion sort** | Insert each element into sorted prefix, step 1 | Simple, stable when using strict comparison and proper setup; worst `Θ(n²)` |
| **Shell sort** | Multiple insertion sort passes with decreasing gaps ending at 1 | In-place `O(1)` auxiliary space, unstable; time depends on gap sequence |
| **Merge sort** | Split and merge ordered segments | Can be stable; `O(n log n)` time with standard design; array version typically needs `O(n)` auxiliary space |
| **Heap sort** | Build heap and repeatedly extract extremum | `O(n log n)` worst-case time and has `O(1)` auxiliary space implementation; usually unstable |

**When to consider Shell sort:** good for studying how preprocessing passes affect sorting cost, or in settings needing small code size, in-place execution, and moderate data size. Do not default to it for very large datasets or systems requiring `O(n log n)` worst-case / stability; compare against actual requirements and standard library algorithms.

A practical choice in Java to sort `int[]` is `Arrays.sort(a)`; that is a library API, **not Shell sort**. It can serve as a correctness reference in tests, though you should not ascribe internal traits of one specific algorithm to every library implementation without checking its contract.

## 11. Common Implementation Bugs and Misconceptions

1. **Forgetting the final gap of 1.** Ending at gap 2 leaves even/odd elements separately ordered while the full array can remain scrambled.
2. **Decrementing `j` by 1 instead of `gap`.** The insertion loop then leaves its congruence group, breaking the h-sorted property.
3. **Starting `i=0` on every pass and accessing `a[i-gap]` out of bounds.** Start at `i=gap` and check `j>=gap`.
4. **Using `j>gap` instead of `j>=gap`.** When `j=gap`, element `a[0]` still needs a chance to be compared; skipping it can leave the group unsorted.
5. **Forgetting to save `value` before shifting.** Shifting elements can overwrite the value being inserted.
6. **Reducing gaps in a way that fails to reach 1.** Custom sequences with gap 0, negative gaps, repeated gaps, or no gap 1 can misbehave, do nothing, or fail to finish sorting.
7. **Concluding the algorithm is stable because the while loop uses `>`.** Different gap passes can reorder equal-key records, as shown in Section 9's counterexample.
8. **Claiming `O(n log n)` worst-case for all gap sequences.** Unproven; bounds depend on the specific gap sequence.
9. **Seeing one `while` loop that can run long and immediately claiming every pass is quadratic.** Account for individual group lengths `n/h` and the whole gap schedule.
10. **Benchmarking with console printing enabled.** Printing the array after every pass distorts timings; remove `println` when benchmarking.
11. **Changing inputs between algorithm tests.** For fair performance comparisons, use clones of identical arrays under the same JVM configuration and measurement environment.
12. **Skipping tests for duplicates, negatives, empty, or reversed data.** Those cases expose indexing, comparison, and contract bugs.

## 12. Verifying Results and Selecting a Gap Sequence

To test correctness, use these input categories:

| Case | Example Input | Expected Output |
| --- | --- | --- |
| Empty | `[]` | `[]` |
| Singleton | `[5]` | `[5]` |
| Already ascending | `[1,2,3,4]` | `[1,2,3,4]` |
| Reversed | `[5,4,3,2,1]` | `[1,2,3,4,5]` |
| Negative numbers | `[0,-4,2,-1]` | `[-4,-1,0,2]` |
| Many duplicates | `[4,2,4,2,4]` | `[2,2,4,4,4]` |
| All identical | `[7,7,7]` | `[7,7,7]` |
| Integer extremes | `[2147483647,-2147483648,0]` | `[-2147483648,0,2147483647]` |

Beyond comparing the entire array against a clone sorted with `Arrays.sort`, verify:

- **Ordered:** `a[i-1]<=a[i]` for all `i` from 1 to `n-1`.
- **Data preservation:** the count of each value in the output equals its count in the input.
- **Independence from valid gap choice:** valid gap sequences may differ in cost and intermediate states, yet for `int[]` the final ascending output must be the exact same value sequence.
- **Instability:** if the problem uses records with equal keys, tests must explicitly check relative-order requirements; `Arrays.toString` on an integer array does not show identities.

To measure gap impact:

1. Fix the size `n` and input dataset.
2. Run halving, Knuth, or Ciura on **identical copies**; remove console printing while measuring.
3. Repeat enough times and consider JIT effects, JVM warmup, GC, and system noise.
4. Record comparisons and shifts (if studying mechanics) alongside consistent wall-clock measurements.
5. Test diverse data shapes: random, nearly ascending, reversed, many duplicate keys, small/large sizes.
6. Report findings **for the measured datasets and environment**, without extrapolating worst-case proofs from a few benchmarks.

If using object types with expensive comparisons (such as long strings), **each comparison may not cost `O(1)`**; comparison-count analysis must be combined with actual key-comparison cost.

## 13. Self-Check Exercises

**Exercise 1 — Grouping by gap.** Given `a=[9,8,3,7,5,6,4,1]` and `h=4`, list the index groups modulo 4 and the array state after all groups are sorted.

**Exercise 2 — Why is gap 1 mandatory?** Given `a=[2,1,4,3]`, if you only run gap 2 and stop, is the full array sorted? Why?

**Exercise 3 — Gap sequences.** For `n=20`, write the halving gap sequence and the Knuth gap sequence used after discarding all gaps `h≥n`, running remaining gaps in descending order.

**Exercise 4 — Tracing.** Given `a=[9,8,3,7,5,6,4,1]`, trace gap 2 after gap 4; check every pair `a[i-2]<=a[i]` for `i≥2`.

**Exercise 5 — Invariant.** Why is proving that each pass yields an h-sorted array sufficient to prove correctness of Shell sort ending with gap 1? What extra argument is needed regarding element preservation?

**Exercise 6 — Instability.** With records `[2A,3,1,2B]` and gaps `2,1`, find the final order. Does record A still precede B when both share key 2?

**Exercise 7 — Cost.** Why can a gap-h pass be viewed as `h` insertion sorts on groups of length roughly `n/h`? What does that say about the cost of very large gaps vs. gap 1?

**Exercise 8 — Algorithm selection.** An application requires preserving input order of records sharing the same score and needs an `O(n log n)` worst-case bound for very large arrays. Should halving Shell sort be chosen as the default? Explain based on requirements, not personal preference.

### Suggested Answers

1. Groups `(0,4):[9,5]`, `(1,5):[8,6]`, `(2,6):[3,4]`, `(3,7):[7,1]`. After pass: `[5,6,3,1,9,8,4,7]`.
2. Not yet. Both groups `(0,2):[2,4]` and `(1,3):[1,3]` are ordered; yet `[2,1,4,3]` still has `2>1`. A gap-1 pass is needed.
3. Halving: `10,5,2,1`. Knuth: `13,4,1` (ascending sequence `1,4,13,40,...`, dropping 40 since `40≥20`).
4. After gap 2: `[3,1,4,6,5,7,9,8]`. Even positions `[3,4,5,9]` and odd positions `[1,6,7,8]` are both ascending.
5. For gap 1, h-sorted means `a[i-1]<=a[i]` for all `i≥1`. Each insertion only shifts and reassigns existing values, so the multiset is preserved.
6. After gap 2 and gap 1: `[1,2B,2A,3]`. `2B` now precedes `2A`, so it is unstable.
7. Each group has length about `n/h`, and insertion sort on a group takes at most quadratic time in group length. Summing gives an `O(n+n²/h)` bound for one pass; gap 1 is full-array insertion sort.
8. Do not choose it as default when those two requirements are mandatory: Shell sort does not guarantee stability, and halving provides no `O(n log n)` worst-case guarantee. Choose an algorithm/implementation meeting both stability and time bounds.

## Remember

Shell sort performs **gapped insertion sort** across multiple step sizes, typically from large to small and **ending at 1**. After each gap-h pass, subsequences of elements spaced `h` apart are sorted; the **gap-1** pass completes the ordering of the entire array. **The gap sequence is the most important choice governing pass counts, comparison patterns, and practical cost**. The algorithm uses `O(1)` auxiliary space and runs in-place, yet **does not guarantee stability** and has no single general time complexity across all gap choices. Prove correctness separately from performance, then evaluate gap sequences against your specific data and requirements.