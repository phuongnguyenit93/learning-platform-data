# Bubble Sort and Early-Exit Condition

**Bubble sort** is a comparison sorting algorithm based on scanning a sequence and **swapping two adjacent elements if they are out of order**. Each full pass moves a largest element of the unfixed region to the end, as if "bubbling" it up into its right spot. The algorithm is simple for learning how to construct **loop invariants**, count comparisons/swaps, and understand how an **early-exit condition when no swaps occur** improves running time on nearly sorted data.

In practice, bubble sort is generally **not the algorithm to choose for sorting large arrays** because its worst-case time is `Θ(n²)`. Its pedagogical value lies in a solution that can be explained and verified step by step, its stability, in-place execution, and the technique of tracking progress to skip unnecessary work.

## 1. Problem Specification and Assumptions

The input is an array `a` of `n` elements to be sorted **non-decreasingly**:

```text
a[0] <= a[1] <= ... <= a[n-1]
```

We consider `int[]` arrays in Java. Elements can be negative, equal, already sorted, or completely reversed. The sample method **modifies the input array directly**; if the contract requires preserving the input, copy it first.

Definitions of elementary operations:

- **One comparison:** checking the adjacent pair `a[i]` and `a[i+1]` with the condition `a[i] > a[i+1]`.
- **One swap:** occurs only when `a[i] > a[i+1]`. After swapping, the larger element moves one position to the **right**.
- **One pass:** moving left to right across adjacent pairs in the active region.
- **Fixed tail:** after each required pass, the largest element of the unfixed region rests at the end of that region. Subsequent passes do not need to re-compare elements already fixed on the right.

For `n=0` or `n=1`, the sequence is already sorted: **zero comparisons, zero swaps**.

Two different notations must be distinguished: `O(n²)` describes the **asymptotic time growth bound**; `n(n−1)/2` is the **exact comparison count** of standard bubble sort running all `n−1` passes of decreasing length, regardless of the data.

## 2. Observing a "Bubbling" Pass

Given the initial array:

```text
[5, 1, 4, 2, 8]
```

Scan from left to right and swap only when an adjacent pair is out of order:

| Step in Pass 1 | Adjacent Pair Compared | Result |
| --- | --- | --- |
| 1 | `5 > 1` | Swap → `[1, 5, 4, 2, 8]` |
| 2 | `5 > 4` | Swap → `[1, 4, 5, 2, 8]` |
| 3 | `5 > 2` | Swap → `[1, 4, 2, 5, 8]` |
| 4 | `5 > 8` false | No swap → `[1, 4, 2, 5, 8]` |

During one full pass, the largest element of the unfixed region is pushed past smaller elements, ending at the **end of the region**. In this example `8` was already at the end, so it still holds that after pass 1, the element at the end `8` is the largest.

Subsequent passes inspect only the portion to the left of fixed elements:

| Pass | Comparison Region | Array After Pass | Comparisons | Swaps |
| --- | --- | --- | ---: | ---: |
| 1 | Indices `0..4` | `[1, 4, 2, 5, 8]` | 4 | 3 |
| 2 | Indices `0..3` | `[1, 2, 4, 5, 8]` | 3 | 1 |
| 3 | Indices `0..2` | `[1, 2, 4, 5, 8]` | 2 | 0 → **early exit** |

Total for this example: **9 comparisons, 4 swaps, 3 passes**. The sequence is already sorted after pass 2, yet the algorithm cannot certify the rest is ordered solely from a pass where swaps occurred; pass 3 having **zero swaps** provides the proof to stop immediately.

If we kept running a fixed number of passes, a fourth pass would still compare one pair unnecessarily. For large nearly sorted arrays, early exit can save substantial work.

## 3. Standard Bubble Sort with Early Exit

Below is the core logic for `int[] a`; `end` is the **last index of the unfixed part**, and `swapped` indicates whether any swap occurred in the current pass:

```java
for (int end = a.length - 1; end > 0; end--) {
    boolean swapped = false;

    for (int i = 0; i < end; i++) {
        if (a[i] > a[i + 1]) {
            int temp = a[i];
            a[i] = a[i + 1];
            a[i + 1] = temp;
            swapped = true;
        }
    }

    if (!swapped) {
        break;
    }
}
```

*The snippet above is the algorithm core; a complete Java program with `main` is in Section 9.*

Update rules:

1. Initialize `end=n−1` because no tail is guaranteed to be in its final position yet.
2. Within a pass, compare all pairs `(i,i+1)` for `i=0..end−1`. Swap only when `a[i]>a[i+1]`.
3. After the pass, `a[end]` is the largest element of the scanned slice `a[0..end]`. Thus the next pass only needs to scan up to `end−1`.
4. If an entire pass has **no swaps at all**, all adjacent pairs in the inspected range satisfy `a[i]≤a[i+1]`. Combined with the fixed tail, **the entire array is non-decreasing** and we can `break`.
5. If `end` reaches `0`, the remaining single element is automatically in its right place. No length-0 pass is needed.

The `swapped` flag must be reset to **`false` at the start of every pass**, not initialized once before all loops. Forgetting to reset it prevents the early-exit condition from ever triggering after a swap in the first pass.

Use `>`, not `>=`, so two **equal** elements are not swapped; this is the key condition for sorting **stability**.

## 4. Proving Bubble Sort Correct with a Loop Invariant

To prove correctness, we do not rely on the intuitive "floating bubbles" picture. We need a proposition preserved after every pass.

**Invariant before pass `end`:** The tail `a[end+1..n−1]` is non-decreasing, and **every element in that tail is greater than or equal to every element still in `a[0..end]`**. Thus the tail elements already occupy their final sorted positions at the end.

**Initialization:** When `end=n−1`, the tail is empty, so the invariant holds trivially.

**Single-pass lemma:** After sequentially comparing/swapping pairs `(0,1),(1,2),...,(end−1,end)`, the value at `a[end]` equals **the largest value originally in `a[0..end]` at the start of the pass**. This is proved by induction on position: after processing the pair up to index `i`, the element at `a[i+1]` is the largest among the initial elements of the prefix `a[0..i+1]`; the larger element always ends on the right of the processed pair.

**Maintenance:** The lemma shows `a[end]` moves into the final position of the unfixed region. The old tail was already non-decreasing and no smaller than the active region; prepending `a[end]` to the tail yields a new tail that remains non-decreasing and no smaller than any element remaining on the left. The invariant holds for the next pass with `end−1`.

**Normal termination:** After at most `n−1` passes, only one element remains unfixed, and the tail is guaranteed to sit at the end positions. All elements are in non-decreasing order.

**Early termination:** If a pass makes no swaps, for every `i=0..end−1` we had `a[i]≤a[i+1]` when compared. Because no swap occurred at any step, no element changed value/position during the pass, so **the entire prefix `a[0..end]` is non-decreasing**. The invariant states the right tail is also non-decreasing and no smaller than the prefix. Therefore **the whole sequence is sorted**; `break` is safe.

**Termination guarantee:** `end` decreases by one each pass, and the inner loop makes at most `end` comparisons; additionally, early exit can occur. The number of steps is finite for every `n≥0`.

This proof does not depend on specific values, so it applies to negative elements, equal elements, or any initial ordering.

## 5. Which Cases Does Early Exit Improve?

Compare two versions:

- **Without early exit:** Always runs passes with `end=n−1,n−2,...,1`. Makes exactly `(n−1)+(n−2)+...+1=n(n−1)/2` comparisons, even if the input data is already ordered.
- **With early exit:** After each pass, exits if no swap occurred. For an already non-decreasing input, only **one pass of `n−1` comparisons** is needed when `n≥2`; `0` for `n≤1`. Worst case remains `n(n−1)/2` comparisons, e.g., a descending array of distinct elements.

Example `[1,2,3,4,5]`: one pass compares four pairs, makes zero swaps, and stops immediately. From `Θ(n²)` in the fixed-pass version, the **best case** of the early-exit version becomes `Θ(n)` for `n≥2`.

Example `[2,1,3,4,5]`: the first pass swaps `(2,1)` and continues checking subsequent pairs, yielding `[1,2,3,4,5]`. Because one swap occurred, the basic early-exit version **must run a second pass** to detect zero swaps: total **7 comparisons, 1 swap, 2 passes**. This is where we can improve further by recording the **last swap position**.

Early exit does not mean every "nearly sorted" input runs in `O(n)`. A very small element near the end can require many passes to shift left one slot at a time, keeping total comparisons quadratic. Conclusions require analyzing the specific data layout rather than just counting misplaced elements.

## 6. Further Optimization: Scan Only Up to the Last Swap Position

During a left-to-right pass, pairs **after the last swap position** were already compared **without needing a swap**, and they sit within a region verified to be ordered. We can shrink the scan bound more aggressively than decreasing by one.

One implementation uses `bound` as the **length of the segment still needing inspection**; the inner loop compares pairs `a[i−1],a[i]` with `i` running from `1` to `bound−1`:

```java
int bound = a.length;
while (bound > 1) {
    int lastSwap = 1; // If no swap: finishes with bound = 1.

    for (int i = 1; i < bound; i++) {
        if (a[i - 1] > a[i]) {
            int temp = a[i - 1];
            a[i - 1] = a[i];
            a[i] = temp;
            lastSwap = i; // Right-side index of the swapped pair.
        }
    }

    bound = lastSwap;
}
```

*This is the core illustration; the complete program below also tracks passes and comparisons.*

**Why is updating `bound=lastSwap` safe?** At the end of the pass, positions **from `lastSwap` onward** already belong to the ordered tail: from the final swap onward no inverted pair remains; the value moved to `lastSwap` is the largest encountered in the prefix up to there, and the old tail invariant still holds. Pairs needing inspection in the next pass only have right-hand index `i<lastSwap`. If no swaps occurred, the entire current region is non-decreasing and setting `bound=1` terminates the loop.

**Especially:** Do not use `bound=lastSwap−1` in this exact loop pattern because `bound` is an **exclusive upper bound** on the right-hand index `i`. Subtracting one more can skip the pair with right-hand index `lastSwap−1` that still needs checking. Do not mix the `i=0..end−1` convention of the previous snippet with `i=1..bound−1` here.

For `[2,1,3,4,5]`, the last (and only) swap occurs at `i=1`. After the first pass, `lastSwap=1`, `bound=1`, and the loop stops immediately: **4 comparisons, 1 swap, 1 pass**. The flag-only `swapped` version needs **7 comparisons**. Both versions sort correctly, are stable, and use `O(1)` auxiliary space. This optimization does not change the **`Θ(n²)` worst case**.

## 7. Comparisons, Swaps, and Complexity

Let `n` be the number of elements:

| Property | Fixed-Pass Bubble | Early-Exit Bubble | Last-Swap Bubble |
| --- | --- | --- | --- |
| Best time when already sorted | `Θ(n²)` if forced to run all passes | `Θ(n)` for `n≥2` | `Θ(n)` for `n≥2` |
| Worst time | `Θ(n²)` | `Θ(n²)` | `Θ(n²)` |
| Worst-case comparisons | `n(n−1)/2` | At most `n(n−1)/2` | At most `n(n−1)/2` |
| Auxiliary space for in-place primitive array | `O(1)` | `O(1)` | `O(1)` |
| Stable if swapping only on `>` | Yes | Yes | Yes |
| Mutates input order | Can | Can | Can |

With early exit, the **best case** is one pass of `n−1` comparisons (for `n≥2`). The **worst case** on reversed input makes `n(n−1)/2` comparisons and can also make that exact number of swaps. Even with early exit, the reversed array `[5,4,3,2,1]` still requires `10` comparisons, `10` swaps, and `4` passes.

### Relationship to Inversions

An **inversion** is a pair of indices `(i,j)` with `i<j` yet `a[i]>a[j]`. A non-decreasing sequence has **0 inversions**; a descending sequence of `n` distinct values has the maximum `n(n−1)/2` inversions.

Each time bubble sort swaps **an adjacent inverted pair**, the inversion count decreases by **exactly 1**: the relative order of those two adjacent elements changes, while the relative positions between them and all other elements are unchanged. Because the algorithm stops only when no inversions remain:

**The number of swaps performed equals the exact number of inversions in the initial input** (given `>` comparison and adjacent swaps as above), regardless of early exit or shrinking via the last swap.

For example, `[5,1,4,2,8]` has four inversions: `(5,1)`, `(5,4)`, `(5,2)`, `(4,2)`, so it takes exactly **4 swaps**; this does not depend on how passes are counted. This provides a sanity check for implementations: if code only swaps inverted adjacent pairs yet the swap count differs from the initial inversion count, there is likely a logic bug.

Note that **comparison count** does not simply equal inversion count: elements must still be checked even when no swap occurs. An already sorted array has 0 inversions, yet the early-exit version still makes `n−1` comparisons to verify it.

### Do Not Confuse "Few Swaps" with "Little Time"

An input with very few inversions may result in few swaps while still requiring many comparisons. The `lastSwap` optimization trims regions guaranteed to be ordered, yet bubble sort still offers no `O(n log n)` guarantee on general inputs.

In practice, for sufficiently large arrays consider `Arrays.sort` or another algorithm suited to the data type, stability requirements, size, and memory budget. Bubble sort is a good choice for **learning invariants and analyzing behavior**, or for tiny datasets in suitable situations.

## 8. Stability and Input Mutation Contract

A sorting algorithm is **stable** if elements with **equal comparison keys** retain their relative order. This matters when each record carries additional fields besides the key.

Example:

```text
Before: [(2,A), (1,X), (2,B), (1,Y)]
After:  [(1,X), (1,Y), (2,A), (2,B)]
```

In a stable result, the two key-`1` records keep `X` before `Y`; the two key-`2` records keep `A` before `B`. Bubble sort using **`left.key > right.key`** never directly swaps two equal keys. Because it only swaps **adjacent** elements, two equal-key records cannot pass one another without being directly swapped; therefore the algorithm is **stable**.

Changing the condition to `>=` swaps equal-key elements as well. That breaks stability, adds useless swaps, and can prevent the "no swaps so stop" condition from triggering even when the sequence is already non-decreasing.

**In-place:** The initial examples modify `int[] a` directly: `O(1)` auxiliary space for index and temporary variables. If a caller must preserve the input, it can do:

```java
int[] copy = original.clone();
bubbleEarly(copy); // Function operates on the copy.
```

Cloning a one-dimensional `int[]` takes `O(n)` time and `O(n)` space; sorting `copy` does not change elements of `original`. Arrays holding **mutable** objects require care regarding aliasing: `clone()` only copies the array of references, without deep-copying each object.

## 9. Java 17+ — Complete Program with Metrics and Verification

The program **BubbleSortDemo.java** implements both early-exit versions, a stability example on tagged records, and an exhaustive check over all arrays of length 0 to 6 formed from the three values `−1,0,1`. Each input is checked against `Arrays.sort` and verified that **swaps equal the initial inversion count**.

```java
import java.util.Arrays;

public class BubbleSortDemo {
    record Metrics(long comparisons, long swaps, int passes) {}

    // Sorts the array in-place, stopping when a full pass makes no swaps.
    static Metrics bubbleEarly(int[] a) {
        long comparisons = 0;
        long swaps = 0;
        int passes = 0;

        for (int end = a.length - 1; end > 0; end--) {
            boolean swapped = false;
            for (int i = 0; i < end; i++) {
                comparisons++;
                if (a[i] > a[i + 1]) {
                    int temp = a[i];
                    a[i] = a[i + 1];
                    a[i + 1] = temp;
                    swaps++;
                    swapped = true;
                }
            }
            passes++;
            if (!swapped) {
                break;
            }
        }

        return new Metrics(comparisons, swaps, passes);
    }

    // Optimizes the bound using the right index of the last swap.
    static Metrics bubbleLastSwap(int[] a) {
        long comparisons = 0;
        long swaps = 0;
        int passes = 0;
        int bound = a.length;

        while (bound > 1) {
            int lastSwap = 1;
            for (int i = 1; i < bound; i++) {
                comparisons++;
                if (a[i - 1] > a[i]) {
                    int temp = a[i - 1];
                    a[i - 1] = a[i];
                    a[i] = temp;
                    swaps++;
                    lastSwap = i;
                }
            }
            passes++;
            bound = lastSwap;
        }

        return new Metrics(comparisons, swaps, passes);
    }

    record Tagged(int key, String tag) {
        @Override
        public String toString() {
            return key + ":" + tag;
        }
    }

    // Intentionally swaps only when left key is STRICTLY GREATER than right key.
    static void stableBubble(Tagged[] a) {
        for (int end = a.length - 1; end > 0; end--) {
            boolean swapped = false;
            for (int i = 0; i < end; i++) {
                if (a[i].key() > a[i + 1].key()) {
                    Tagged temp = a[i];
                    a[i] = a[i + 1];
                    a[i + 1] = temp;
                    swapped = true;
                }
            }
            if (!swapped) {
                break;
            }
        }
    }

    // Direct inversion count, used only for small tests.
    static long inversions(int[] a) {
        long result = 0;
        for (int i = 0; i < a.length; i++) {
            for (int j = i + 1; j < a.length; j++) {
                if (a[i] > a[j]) {
                    result++;
                }
            }
        }
        return result;
    }

    // Total 1+3+9+27+81+243+729 = 1093 arrays.
    static int checkSmallCases() {
        int variants = 1;
        int checked = 0;
        for (int n = 0; n <= 6; n++) {
            for (int encoded = 0; encoded < variants; encoded++) {
                int[] input = new int[n];
                int code = encoded;
                for (int i = 0; i < n; i++) {
                    input[i] = code % 3 - 1;
                    code /= 3;
                }

                int[] expected = input.clone();
                Arrays.sort(expected);
                long initialInversions = inversions(input);

                int[] a = input.clone();
                int[] b = input.clone();
                Metrics first = bubbleEarly(a);
                Metrics second = bubbleLastSwap(b);

                if (!Arrays.equals(a, expected)
                        || !Arrays.equals(b, expected)
                        || first.swaps() != initialInversions
                        || second.swaps() != initialInversions) {
                    throw new AssertionError(
                        "Failed for " + Arrays.toString(input));
                }
                checked++;
            }
            variants *= 3;
        }
        return checked;
    }

    public static void main(String[] args) {
        int[] sample = {5, 1, 4, 2, 8};
        Metrics sampleMetrics = bubbleEarly(sample);
        System.out.println("Sample: " + Arrays.toString(sample));
        System.out.println("Sample metrics: " + sampleMetrics);

        int[] sorted = {1, 2, 3, 4, 5};
        System.out.println("Already sorted: " + bubbleEarly(sorted));

        int[] reversed = {5, 4, 3, 2, 1};
        System.out.println("Reversed: " + bubbleEarly(reversed));

        int[] near = {2, 1, 3, 4, 5};
        int[] nearCopy = near.clone();
        Metrics basic = bubbleEarly(near);
        Metrics byLastSwap = bubbleLastSwap(nearCopy);
        System.out.println("Near, early stop: " + basic);
        System.out.println("Near, last swap: " + byLastSwap);

        Tagged[] tagged = {
            new Tagged(2, "A"),
            new Tagged(1, "X"),
            new Tagged(2, "B"),
            new Tagged(1, "Y")
        };
        stableBubble(tagged);
        System.out.println("Stable tagged: " + Arrays.toString(tagged));

        int[] original = {3, 1, 2};
        int[] copy = original.clone();
        bubbleEarly(copy);
        System.out.println("Original: " + Arrays.toString(original));
        System.out.println("Sorted copy: " + Arrays.toString(copy));

        System.out.println("Empty: " + bubbleEarly(new int[0]));
        System.out.println("Singleton: " + bubbleLastSwap(new int[]{42}));
        System.out.println("Small exhaustive check: OK ("
                           + checkSmallCases() + " arrays)");
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 BubbleSortDemo.java
java BubbleSortDemo
```

Expected stdout:

```text
Sample: [1, 2, 4, 5, 8]
Sample metrics: Metrics[comparisons=9, swaps=4, passes=3]
Already sorted: Metrics[comparisons=4, swaps=0, passes=1]
Reversed: Metrics[comparisons=10, swaps=10, passes=4]
Near, early stop: Metrics[comparisons=7, swaps=1, passes=2]
Near, last swap: Metrics[comparisons=4, swaps=1, passes=1]
Stable tagged: [1:X, 1:Y, 2:A, 2:B]
Original: [3, 1, 2]
Sorted copy: [1, 2, 3]
Empty: Metrics[comparisons=0, swaps=0, passes=0]
Singleton: Metrics[comparisons=0, swaps=0, passes=0]
Small exhaustive check: OK (1093 arrays)
```

**How to read the program output:**

- `Metrics` is returned after sorting, recording **actual comparisons**, **actual swaps**, and **actual passes**; do not infer these numbers from Big-O.
- Input `sample` has 4 inversions, matching the 4 swaps, even though comparisons equal 9.
- The already non-decreasing array takes one pass with zero swaps; the completely reversed array takes all four passes.
- Both versions return `[1,2,3,4,5]` for the nearly sorted input, yet `lastSwap` skips the unnecessary final check pass.
- The tag order `X` before `Y` and `A` before `B` shows sorting by `key` is stable.
- `checkSmallCases` generates `1+3+9+27+81+243+729=1,093` distinct **input sequences** (sorted outputs may repeat) of lengths 0 through 6. Comparing against `Arrays.sort` and the inversion count helps catch algorithm or metric bugs.
- Despite testing many small cases, the **invariant proof** in Section 4 remains the general justification for correctness.

## 10. Common Implementation Mistakes

**Mistake 1 — Comparing past the tail boundary.** When an array has length `n`, the first pass has `end=n−1` and `i<end`; the last pair checked is `a[n−2]` and `a[n−1]`. Using `i<=end` accesses `a[end+1]` out of bounds; stopping at `i<end−1` on the first pass misses the last pair.

**Mistake 2 — Forgetting to reset the `swapped` flag.** The flag must be reset to `false` at the start of **each pass**. Initializing it only once prevents ever seeing a clean pass after the first swap, losing early exit.

**Mistake 3 — Placing `break` in the wrong spot.** Do not stop as soon as **a single pair needs no swap**, because later pairs may still be out of order. Stop only when an **entire pass** makes zero swaps.

**Mistake 4 — Swapping with `>=`.** Two equal-key elements get swapped pointlessly; on tagged data, stability is lost. Early-exit versions may also keep swapping on arrays containing only identical values.

**Mistake 5 — Misunderstanding "each pass fixes one element."** This allows **shrinking the comparison boundary on the right**; it does not allow skipping middle elements arbitrarily. If you reverse scan direction, the fixed element sits on the **left** and the invariant must be re-proved.

**Mistake 6 — Mixing two indexing conventions.** `end` in the first version is an **inclusive** right index; `bound` in `lastSwap` is an **exclusive** upper bound on the right index `i`. Copying `bound=lastSwap−1` from another snippet can skip a pair that still needs checking.

**Mistake 7 — Miscounting swaps and comparisons.** Comparisons are counted even when `>` is false. Swaps are counted only when an actual exchange happens. For bubble sort that swaps only out-of-order adjacent pairs, swaps equal the initial inversion count, not the pass count.

**Mistake 8 — Forgetting the input-mutation contract.** `bubbleEarly(a)` mutates `a` directly. If preserving input is required, pass `a.clone()` and account for copy cost. If objects contain mutable fields inside, a shallow copy needs further care.

**Mistake 9 — Evaluating performance solely on sorted examples.** Early exit yields `Θ(n)` in the best case yet **does not change** the `Θ(n²)` worst case. You must also test reversed arrays and cases requiring many passes to move a small element leftward.

**Mistake 10 — Using bubble sort for every sorting problem.** Unless there is an academic requirement or special constraint, choose an algorithm/library better suited to larger scales. Having an early-exit optimization does not turn bubble sort into an `O(n log n)` sort.

## 11. Practice Exercises and Reasoning Prompts

**Exercise 1 — Trace states.** For `[4,3,1,2]`, write the exact array after each swap, after each pass, and the total comparisons/swaps under early exit. Identify which pass proves the algorithm can stop.

*Hint:* Pass 1 moves `4` to the end; later passes move each remaining maximum to its spot. Once sorted, check whether another swap-free pass is needed or the outer loop ends naturally.

**Exercise 2 — Invariant proof.** State symbolically that the tail `a[end+1..n−1]` is non-decreasing and holds the largest final values. Prove that after one pass, `a[end]` becomes the largest element of the unfixed segment.

**Exercise 3 — Early exit.** Explain why "no swap during **one comparison**" does not allow stopping, whereas "no swap during an **entire pass**" is sufficient. Give a counterexample if needed.

**Exercise 4 — Last swap.** For `[2,1,3,4,5,6]`, predict comparison counts for the `swapped` version and the `lastSwap` version. Explain why the next loop bound is computed from the **right-hand index** of the last swap.

*Hint:* The basic version makes `5+4=9` comparisons; the optimized version makes only `5`.

**Exercise 5 — Inversions.** Count the inversions of `[3,1,2,1]`, then predict the swap count of bubble sort using `>`. Verify directly with code and explain why each swap reduces inversions by one.

**Exercise 6 — Stability.** Data `[(2,A),(1,X),(2,B),(1,Y)]` must be sorted by numeric key while preserving tag order on equal keys. Why does `>` guarantee a stable result while `>=` does not?

**Exercise 7 — Algorithm choice.** For an array of length `1,000,000` that might be reversed, why is adding `swapped` insufficient to make bubble sort a suitable choice? Compare its `Θ(n²)` worst case against an `O(n log n)` approach.

## 12. Checklist for Applying and Proving Correctness

Before concluding "bubble sort with early exit is correct and fast enough," verify:

1. **Specification:** Ascending or descending; is input mutation allowed; is stability required when keys are equal?
2. **Swap condition:** Swap only when an adjacent pair is out of order (`>` for ascending); never swap equal keys.
3. **Bounds:** The pass checks exact adjacent pairs in the unfixed region without accessing past `a[n−1]`.
4. **Invariant:** After each needed pass, a largest element of the unfixed region sits at the end and the tail is in final position.
5. **Early exit:** Reset the flag each pass; `break` only when an **entire pass** has no swaps, or shrink via **last swap** following the right indexing convention.
6. **Termination:** Bounds shrink, loops are finite, and `n=0` and `n=1` are handled without comparisons.
7. **Complexity:** Best `Θ(n)` with early exit (`n≥2`), worst `Θ(n²)`, in-place auxiliary space `O(1)`; account for clones and output when relevant.
8. **Testing:** Empty array, single element, already ascending, reversed, all equal, negative values, multiple equal keys with tags; compare against `Arrays.sort` and inversion count.

**Completion criteria:** You can rewrite early-exit bubble sort from the principle of adjacent swaps, trace the array and tally comparisons/swaps, explain **via invariants** why a swap-free pass guarantees sortedness, prove stability when swapping strictly with `>`, and recognize the limits of early-exit optimization before choosing an algorithm for real data.