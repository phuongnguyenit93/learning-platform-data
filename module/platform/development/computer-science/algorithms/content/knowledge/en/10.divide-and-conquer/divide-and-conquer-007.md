# Finding the Majority Element by Combining Candidates

The **majority element** of an `n`-element sequence is a value appearing **more than half** the time, meaning its frequency satisfies **`count(x) > n / 2`**. The **`>`** condition is strict: a value occurring exactly `n / 2` times is **not** a majority element.

For example, `[2, 2, 1, 2, 3, 2, 2]` has `7` elements and `2` appears `5` times; since `5 > 7 / 2`, `2` is the majority element. Conversely, `[1, 1, 2, 2]` has no majority element: both values occur `2` times out of `4`, and `2` is **not strictly greater** than `4 / 2`.

Within **divide and conquer**, this problem exhibits a key property: **if a value is the majority element of the whole sequence, it must be the majority element of at least one half**. Hence we can solve both halves, **combine candidates** from sub-results, and check only the candidates capable of being the overall majority.

This lesson presents two combining approaches: one that **verifies majority at every merge** and one that **combines cancellation balances** and verifies once at the end. Their correctness arguments are closely linked, yet their time complexities differ. The Java 17+ example below implements direct divide and conquer alongside linear voting for comparison.

## 1. Problem Specification and Easily Confused Concepts

**Input:** a possibly empty integer array `A` of length `n`. **Output:** value `v` if `count(v) > n / 2`; otherwise return **`NONE`** (modeled as `OptionalInt.empty()` in Java).

Key facts to keep in mind:

- **There is at most one majority element.** If two distinct values each appeared more than `n / 2` times, their combined count would exceed `n`, which is impossible.
- **Majority is not simply the most frequent element (mode).** In `[1, 1, 2, 2, 3]`, two values tie for most frequent, yet neither exceeds `5 / 2`.
- **Sorting is not required.** Divide and conquer only reads and counts values over subranges without altering input order.
- **An empty array has no majority element.** When `n = 0`, no array element can satisfy the requirement.
- **`0`, negatives, and `Integer.MIN_VALUE` are all valid values.** Never use a magic integer as a "no result" sentinel if that integer can appear in the input.

Finding **all values appearing more than `n / 3` times** is a different problem: up to two candidates may exist, so you cannot directly apply the "at most one value" argument of `n / 2` without adaptation.

## 2. Foundational Property: Global Candidate Appears in at Least One Half

Suppose range `A[l..r)` is split into two adjacent halves `A[l..m)` and `A[m..r)` of lengths `L = m - l` and `R = r - m`, with total length `N = L + R`.

Let `cL(x)` and `cR(x)` denote the occurrences of `x` in each half. Suppose `x` is the **overall** majority:

```text
cL(x) + cR(x) > (L + R) / 2
```

If `x` were **not** a majority in either half, both would hold simultaneously:

```text
cL(x) <= L / 2
cR(x) <= R / 2
Therefore cL(x) + cR(x) <= (L + R) / 2.
```

This contradicts `x` being the overall majority. Thus **at least one of the two halves has `x` as its majority element**.

This lemma lets us **narrow the candidate set**. If each half returns its own majority (or `NONE`), then the overall majority—**if one exists**—must be one of the **at most two candidates** returned.

**The converse does not always hold:** a majority in **one half** is not guaranteed to be the **overall** majority. For example, left half `[1, 1]` has majority `1` and right half `[2, 2]` has majority `2`, yet `[1, 1, 2, 2]` has no majority. You must never blindly pick left or right without verifying.

## 3. Divide and Conquer: Return Each Range's Majority, Then Combine

Use half-open ranges `[lo, hi)` covering indices `lo` through `hi - 1`. When `hi - lo = 1`, the single element is **guaranteed** to be the majority of that length-1 range.

**Divide step:** set `mid = lo + floor((hi - lo) / 2)` and recursively solve both non-empty halves.

**Combine step:**

1. Obtain `leftCandidate` from the left half and `rightCandidate` from the right half.
2. If both candidates are **identical**, return that candidate immediately. If both are `NONE`, return `NONE`; if both equal `v`, then `v` is majority in **both halves**, and hence majority over the entire range.
3. If they differ, count occurrences **across the entire parent range** for each non-`NONE` candidate.
4. Return a candidate only if its count satisfies **`> (hi - lo) / 2`**; if neither meets the threshold, return `NONE`.

Complete pseudocode:

```text
ALGORITHM MAJORITY(A)
    IF LENGTH(A) = 0 THEN
        RETURN NONE
    END IF
    RETURN SOLVE(A, 0, LENGTH(A))
END ALGORITHM

ALGORITHM SOLVE(A, lo, hi)
    REQUIRE 0 <= lo < hi <= LENGTH(A)

    IF hi - lo = 1 THEN
        RETURN A[lo]
    END IF

    mid <- lo + FLOOR((hi - lo) / 2)
    left <- SOLVE(A, lo, mid)
    right <- SOLVE(A, mid, hi)

    IF left = right THEN
        RETURN left
    END IF

    threshold <- FLOOR((hi - lo) / 2)

    IF left != NONE AND COUNT(A, lo, hi, left) > threshold THEN
        RETURN left
    END IF

    IF right != NONE AND COUNT(A, lo, hi, right) > threshold THEN
        RETURN right
    END IF

    RETURN NONE
END ALGORITHM
```

In the pseudocode, `COUNT(A, lo, hi, v)` scans positions `lo, lo + 1, ..., hi - 1` and counts exact matches for `v`. `NONE` denotes **no candidate**, not an integer. With this split, only the wrapper `MAJORITY` handles empty arrays: every call to `SOLVE` operates on a **non-empty** range.

### Why Must We Re-Count Over the Entire Range?

Consider `A = [1, 1, 2, 2, 2]`:

```text
Left range [1,1]     -> majority 1
Right range [2,2,2]  -> majority 2
Whole range          -> count(1)=2, count(2)=3
Strict threshold     -> N/2 = 5/2 = 2.5
Result               -> 2, since 3 > 2.5
```

If ties between distinct candidates always favored the left candidate, the algorithm would wrongly return **`1`**. Counting across the whole range is mandatory. On `[1, 1, 2, 2]`, both candidates appear twice and neither exceeds `4 / 2`, so the result is `NONE`.

Even if one half returns `NONE`, the other half's candidate can still be the overall majority and must still be **counted across the whole range**. For example, `[3, 4, 3, 3, 3]` has left `[3, 4]` with `NONE` and right `[3, 3, 3]` with majority `3`; overall, `3` occurs `4/5` times and is the answer.

## 4. Proving Correctness by Induction

**Proposition:** for every non-empty range `[lo, hi)`, `SOLVE` returns its exact majority element if one exists, or `NONE` otherwise.

**Base case:** a single-element range `[x]`. `x` appears once, which exceeds `1 / 2`; returning `x` is correct.

**Inductive hypothesis:** both recursive calls on the left and right halves return their true majority elements, or `NONE`.

**Inductive step:** by Section 2's property, if the whole range has a majority `x`, `x` must be the candidate of at least one half. Therefore `{left, right}` **never omits** the true answer.

- If both candidates equal `x`, then `x` is majority in each half, meaning `cL(x) > L / 2` and `cR(x) > R / 2`; summing gives `c(x) > N / 2`, so returning `x` is correct.
- If both are `NONE`, by the lemma no overall majority can exist; returning `NONE` is correct.
- If they differ, counting accurately across the whole range against threshold `N / 2` returns only a genuine majority. If neither exceeds the threshold, since no answer can exist outside `{left, right}`, returning `NONE` is correct.

Thus `SOLVE` is correct for every non-empty range; the wrapper handles empty arrays per specification.

**Termination:** every call on length `n > 1` splits into two non-empty ranges strictly shorter than `n`. Length shrinks down to `1`, so recursion always terminates.

**Data preservation:** the algorithm only reads and counts elements; it never swaps, removes, or adds elements. Input order remains intact.

## 5. Time and Space Analysis

Let `T(n)` be the time to process an `n`-element range. Two recursive calls solve the halves and, when candidates differ, each candidate is counted across length `n`. At most two scans take **`O(n)`**:

```text
T(n) = T(floor(n/2)) + T(ceil(n/2)) + O(n)
T(1) = O(1)
```

At any recursion level, ranges are disjoint and sum to length `n`, so total counting cost per level is `O(n)`. There are **`O(log n)`** levels, yielding **`O(n log n)` worst-case time**.

When all elements are identical, both candidates match at every node; no combine scans run, reducing time to **`Θ(n)`** for this early-return variant. Still, never substitute that favorable best case for the worst-case `O(n log n)` guarantee.

**Auxiliary space:** the array is never copied. Each call keeps a constant number of locals (`lo, hi, mid, left, right`, and loop counters). Recursion depth is `O(log n)`, giving **`O(log n)` stack space** beyond the input. Candidates are a single value or `NONE`; no `O(n)` auxiliary array is needed.

This beats the `O(n²)` approach of **testing every element and counting across the array**, though it is slower than voting or hash counting under suitable conditions. Divide and conquer's distinct advantage is that **candidates can be combined from subrange results**, which is easy to prove by induction and generalizes cleanly to data aggregation.

## 6. Combining Candidates via Cancellation: A Stronger Summary

There is another perspective: whenever two **different** values meet, we can **cancel out a pair** without ever losing a true majority element. Because if `x` occurs more often than all other values combined, removing one `x` and one non-`x` preserves `x`'s lead; removing a pair containing no `x` cannot hurt `x` either.

We can summarize any range with a pair:

`Summary = (candidate, balance)`

- `candidate` is the surviving value after cancelling out differing pairs.
- `balance` is the **remaining uncancelled surplus count**, **not** the total count of `candidate` in the original range.
- `balance = 0` represents an empty summary with no candidate.

### Rules for Combining Two Summaries

Given `L = (candidateL, balanceL)` and `R = (candidateR, balanceR)`:

1. If one side has `balance = 0`, return the other side.
2. If both candidates are equal, keep that candidate with `balance = balanceL + balanceR`.
3. If candidates differ, cancel `min(balanceL, balanceR)` pairs; the side with larger balance survives with the difference as its new balance.
4. If both cancel out evenly, return `EMPTY`.

```text
ALGORITHM COMBINE(L, R)
    IF L.balance = 0 THEN RETURN R END IF
    IF R.balance = 0 THEN RETURN L END IF

    IF L.candidate = R.candidate THEN
        RETURN (L.candidate, L.balance + R.balance)
    END IF

    IF L.balance > R.balance THEN
        RETURN (L.candidate, L.balance - R.balance)
    ELSE IF R.balance > L.balance THEN
        RETURN (R.candidate, R.balance - L.balance)
    ELSE
        RETURN (NONE, 0)
    END IF
END ALGORITHM
```

Each initial element corresponds to a leaf summary `(A[i], 1)`. You can split the sequence in half and combine child summaries at each node. If a **true majority exists**, it cannot be completely cancelled out by differing pairs, so it **must emerge as the final candidate**.

**Yet a surviving candidate is not guaranteed to be a majority.** For example, `[1, 2, 3]` can leave a candidate with `balance = 1` after cancellation, even though every value appears only `1/3` of the time. Therefore you must **scan the entire array once more**, count the final candidate, and accept it only if `count(candidate) > n / 2`.

With this approach, each node uses only **`O(1)`** work to combine two summaries without rescanning its range. A balanced split tree has `O(n)` leaves and internal nodes, so candidate aggregation takes **`O(n)` time**; the final verification scan adds `O(n)`, keeping total time **`O(n)`**. With balanced recursion, stack depth is `O(log n)` plus active summary state; a Java implementation allocating a summary object at every node incurs temporary allocations, so keep algorithmic space analysis distinct from runtime allocation behavior.

### Connection to Boyer–Moore Majority Vote

The **Boyer–Moore majority vote** algorithm folds the running summary sequentially with each single element `(x, 1)`. Seeing the current candidate increments `balance`; seeing a different value decrements `balance`; when `balance` hits `0`, a new candidate can take over.

A single voting pass only **finds a candidate**. Unless the problem **guarantees** a majority always exists, a **second verification pass** is mandatory. Because it processes sequentially, Boyer–Moore uses **`O(n)` time and `O(1)` auxiliary space**—a space improvement over a recursion tree built on the same cancellation principle.

**Key differences between the two combine styles:**

| Feature | Merging Verified Half Majorities | Merging Cancellation Summaries |
| --- | --- | --- |
| Output of each range | **Verified** majority or `NONE` | Candidate with balance, **not yet verified** |
| Work at combine node | May scan `O(k)` elements on length `k` | `O(1)` operations on two summaries |
| Final verification needed? | No, every node already verifies | **Yes**, unless spec guarantees majority exists |
| Time | `O(n log n)` worst-case | `O(n)` including final verification |
| Extra space | `O(log n)` stack in balanced divide | `O(log n)` stack in divide-and-conquer; `O(1)` in sequential voting |

Both algorithms can be called "combining candidates", yet **never treat a cancellation summary's output as a verified majority**. Clarifying what intermediate results mean is essential in proofs.

## 7. Java 17+: Two Runnable Majority Implementations

The program below implements:

- `majorityDivideConquer`: splits ranges, finds each half's **verified** majority, and combines by recounting across the parent range when candidates differ.
- `majorityVoting`: Boyer–Moore sequential cancellation followed by one verification pass.
- `OptionalInt`: safely represents presence/absence even when the majority value is **`0`, negative, or `Integer.MIN_VALUE`**.

Create **`MajorityCandidateDemo.java`**:

```java
import java.util.Objects;
import java.util.OptionalInt;

public class MajorityCandidateDemo {
    public static OptionalInt majorityDivideConquer(int[] a) {
        Objects.requireNonNull(a, "array");
        if (a.length == 0) {
            return OptionalInt.empty();
        }

        Integer result = solve(a, 0, a.length);
        return result == null
                ? OptionalInt.empty()
                : OptionalInt.of(result);
    }

    private static Integer solve(int[] a, int lo, int hi) {
        // Precondition: lo < hi.
        if (hi - lo == 1) {
            return a[lo];
        }

        int mid = lo + (hi - lo) / 2;
        Integer left = solve(a, lo, mid);
        Integer right = solve(a, mid, hi);

        // Identical verified candidates, including both null.
        if (Objects.equals(left, right)) {
            return left;
        }

        int threshold = (hi - lo) / 2;

        if (left != null &&
                countRange(a, lo, hi, left) > threshold) {
            return left;
        }

        if (right != null &&
                countRange(a, lo, hi, right) > threshold) {
            return right;
        }

        return null; // No majority element in this range.
    }

    private static int countRange(
            int[] a, int lo, int hi, int candidate) {
        int count = 0;
        for (int i = lo; i < hi; i++) {
            if (a[i] == candidate) {
                count++;
            }
        }
        return count;
    }

    public static OptionalInt majorityVoting(int[] a) {
        Objects.requireNonNull(a, "array");

        int candidate = 0;
        int balance = 0;

        for (int x : a) {
            if (balance == 0) {
                candidate = x;
                balance = 1;
            } else if (candidate == x) {
                balance++;
            } else {
                balance--;
            }
        }

        if (balance == 0) {
            return OptionalInt.empty();
        }

        // Must verify since input might lack a majority.
        int occurrences = countRange(a, 0, a.length, candidate);
        return occurrences > a.length / 2
                ? OptionalInt.of(candidate)
                : OptionalInt.empty();
    }

    private static String show(OptionalInt result) {
        return result.isPresent()
                ? Integer.toString(result.getAsInt())
                : "none";
    }

    public static void main(String[] args) {
        String[] names = {
            "mixed", "tie", "repeated", "uniform",
            "empty", "negative", "single", "minValue"
        };

        int[][] samples = {
            {1, 1, 2, 2, 2},
            {1, 1, 2, 2},
            {2, 2, 1, 2, 3, 2, 2},
            {7, 7, 7, 7},
            {},
            {-1, -1, 0, 0, -1},
            {0},
            {Integer.MIN_VALUE, 2, Integer.MIN_VALUE}
        };

        for (int i = 0; i < samples.length; i++) {
            OptionalInt dc = majorityDivideConquer(samples[i]);
            OptionalInt vote = majorityVoting(samples[i]);
            System.out.println(names[i] + ": dc=" + show(dc)
                    + ", vote=" + show(vote));
        }
    }
}
```

With JDK 17 or later, in the file's directory:

```bash
javac MajorityCandidateDemo.java
java MajorityCandidateDemo
```

**Exact output:**

```text
mixed: dc=2, vote=2
tie: dc=none, vote=none
repeated: dc=2, vote=2
uniform: dc=7, vote=7
empty: dc=none, vote=none
negative: dc=-1, vote=-1
single: dc=0, vote=0
minValue: dc=-2147483648, vote=-2147483648
```

**Reading the code and output:**

1. `mixed` has different left and right sub-candidates, yet counting across the range shows `2` occurs `3/5` times, so both return `2`.
2. `tie` has two values appearing exactly half the time; both return `none` rather than blindly picking the first candidate.
3. `repeated` has multiple copies of `2`, illustrating that the majority element need not sit contiguously.
4. `uniform` has all equal elements. In divide and conquer, both halves return the same candidate and it is returned directly without recounting.
5. `empty` returns `none`; `single` returns `0` because `1` occurrence out of `1` is a majority.
6. `negative` and `minValue` show why negative numbers or `Integer.MIN_VALUE` cannot serve as a "no majority" sentinel. `OptionalInt.empty()` and internal `null` `Integer` distinguish absence accurately.
7. Neither algorithm **mutates the input array**. `Objects.equals(left, right)` compares `Integer` values or `null` safely; never use `==` between boxed `Integer` objects due to boxing/caching behavior.

### Why Do Both Methods Return Identical Answers?

The divide-and-conquer version only returns a value once it has been verified as the majority of the current range. The voting version can retain a non-majority candidate after the first pass, yet the **final verification pass** ensures only values with `occurrences > n / 2` are returned. Thus both obey the same output specification despite different strategies and costs.

**Data type note:** the code operates on `int[]`, where `==` is appropriate. For object arrays, clearly define the **equality relation** (`equals`, comparator, or identity) and use the exact same rule in every counting and combining step. Never conflate value equality with reference identity.

## 8. Other Solutions and When to Choose Each

| Approach | Idea | Time | Auxiliary Space | Notes |
|---|---|---|---|---|
| Check each value and count globally | Try every element from input as candidate | `O(n²)` | `O(1)` | Simple to write, repeats lots of counting |
| Sort, inspect middle value, verify | If majority exists, middle element of sorted array is a candidate | `O(n log n)` with suitable sort | Depends on sort | May mutate input order |
| `HashMap` frequency counting | Increment counts per key, find any exceeding `n/2` | `O(n)` expected | `O(u)` | `u` is distinct values; depends on hashing |
| **Divide and conquer, verify on merge** | Take at most two half candidates, count in parent | `O(n log n)` worst-case | `O(log n)` stack | Easy to prove via candidate lemma |
| **Divide and conquer, cancellation balance merge** | Merge candidate and balance in `O(1)` per node | `O(n)` including final check | `O(log n)` stack structurally | Must not forget final counting pass |
| **Boyer–Moore majority vote** | Fold candidate with each element, then verify | `O(n)` | `O(1)` | Best when tight memory and two passes are allowed |

Sorting gives a simple corollary: if a majority exists, it must occupy the **middle** position of the sorted sequence (index `floor(n/2)`). Yet **the middle element is not guaranteed to be a majority** when no majority exists; verification is still required.

For small arrays, any method is fast enough. For large inputs, ask **whether input mutation is allowed**, **how tight auxiliary memory is**, **whether two passes are acceptable**, and **whether existence of a majority is guaranteed**. Without an existence guarantee, an unverified candidate is insufficient.

## 9. Edge Cases, Counterexamples, and Common Mistakes

**Edge cases to handle:** empty array, single element, all equal, two values split evenly, many values with small frequencies, negatives/`0`/`Integer.MIN_VALUE`, odd/even lengths, and a candidate dominating one half without being a global majority.

Frequent pitfalls:

1. **Using `>= n / 2` instead of `> n / 2`.** On `[1, 1, 2, 2]`, this bug returns a nonexistent "majority".
2. **Not handling empty arrays.** You cannot recurse to length-1 leaves if array length is `0`; the wrapper must return `NONE`.
3. **Picking one side without counting when candidates differ.** Left's majority is not automatically the parent's majority.
4. **Counting a candidate only in the half that produced it.** Deciding overall majority requires counting across the **whole range** or using a proven equivalent aggregation.
5. **Assuming different half candidates imply no overall majority.** `[1, 1, 2, 2, 2]` disproves this: halves return `1` and `2`, yet `2` is the overall majority.
6. **Confusing a candidate with a verified majority.** Cancellation summaries and Boyer–Moore can leave a candidate when no majority exists; always verify.
7. **Using an integer value as `NONE`.** If that value appears in the array, the result becomes ambiguous.
8. **Wrong subrange bounds.** With half-open `[lo, hi)`, left is `[lo, mid)` and right is `[mid, hi)`; never drop or double-count `mid`.
9. **Using `Integer == Integer` for value comparison.** Use `Objects.equals` for boxed candidates; use `==` only on primitive `int`s.
10. **Claiming `O(n)` for node-rescanning divide and conquer.** Cost across levels is `O(n log n)`, unless combine is `O(1)` like cancellation balance.
11. **Assuming voting guarantees a majority exists.** It guarantees finding the candidate if one exists; it cannot conjure a valid answer when none exists.
12. **Skipping invariant or termination proofs.** Recursion must shrink range length, and merging must preserve candidate completeness.

## 10. Practice Exercises with Answers

**Exercise 1.** For `A = [1, 1, 2, 2, 2]`, what candidate does each half of the first split return, and what does the whole array return? **Answer:** left `[1, 1]` returns `1`; right `[2, 2, 2]` returns `2`. Counting globally: `count(1) = 2`, `count(2) = 3`, so return `2`.

**Exercise 2.** For `A = [1, 1, 2, 2]`, why return `NONE`? **Answer:** each value has frequency `2`, equal to `n / 2` rather than strictly greater. Combining the two candidates yields no majority element.

**Exercise 3.** Why must an overall majority `x` be the majority in at least one half? **Answer:** if `count(x) ≤ length / 2` in both halves, summing gives `count(x) ≤ n / 2`, contradicting the majority definition.

**Exercise 4.** Is a value appearing `6` times in a `12`-element array a majority element? **Answer:** no, because `6` equals `12 / 2`. It needs at least `7` occurrences to be a majority.

**Exercise 5.** Does `[0, 0, 0, 1, 2]` have a majority? **Answer:** yes, `0` appears `3/5` times. You must not use `0` as a "no candidate" sentinel.

**Exercise 6.** If cancelling differing pairs leaves a candidate `v`, can you immediately conclude `v` is the majority? **Answer:** no. `[1, 2, 3]` leaves a candidate even though each value occurs only `1/3` of the time; you must recount.

**Exercise 7.** For the divide-and-conquer version that scans each range during merge, why is worst-case complexity `O(n log n)`? **Answer:** each level has total subrange length `O(n)`, and there are `O(log n)` levels, totaling `O(n log n)`.

**Exercise 8.** If the problem guarantees a majority element **always exists**, what can Boyer–Moore skip? **Answer:** after one cancellation pass, the surviving candidate is guaranteed to be the majority element, so the verification pass can be skipped. Without that guarantee, recounting is required.

**Exercise 9.** When both halves return the same verified candidate `x`, why is recounting over the whole range unnecessary? **Answer:** `x` occurs more than half the length of each half; adding the inequalities implies `x` occurs more than half the combined length.

**Exercise 10.** An algorithm returns the most frequent value even when it accounts for only `40%` of the data. Has it solved the "majority element" problem? **Answer:** no. It found the **mode** without enforcing `count(x) > n / 2`; majority element must return `NONE` in that case.

**Exercise 11.** If you must combine candidates over data partitioned into multiple chunks while minimizing rescans per chunk, what works best? **Answer:** summarize each chunk as `(candidate, balance)`, merge summaries via `O(1)` cancellation, then run a single verification pass over the full data. Never treat `balance` as an exact frequency.

## 11. Checklist for Solving Majority via Candidates

1. **Check the threshold:** is it **`> n / 2`** or something else? Is majority existence guaranteed?
2. **Check the return format:** value or `NONE`, never conflating `NONE` with a valid value.
3. **Split halves cleanly:** half-open bounds and midpoint must partition the data with no skips or overlaps.
4. **Understand sub-result meaning:** verified subrange majority or unverified cancellation candidate? Never swap them while omitting verification.
5. **Prove candidate completeness:** overall majority must be a majority in at least one half, or survive cancellation under balance summaries.
6. **Enforce strict check:** return a value only when occurrences exceed `n / 2`; count over the exact target domain.
7. **Analyze true cost:** per-node recounting is `O(n log n)`; `O(1)` summary merge plus final verification is `O(n)`.
8. **Test edges:** empty, single element, all duplicates, even ties, no majority, negative numbers, and `Integer.MIN_VALUE`.
9. **Check mutation:** for read-only/recursive versions, ensure the original array is untouched if required.
10. **Compare strategies:** divide and conquer illuminates sub-result combination; Boyer–Moore excels when `O(1)` space and two passes are suitable.

**Key takeaway:** combining candidates is sound only when you know whether **candidates are already verified per range or remain unverified surpluses**. The property that "an overall majority must be a majority in at least one half" underpins divide and conquer; cancelling differing pairs unlocks linear-time algorithms. In both approaches, the strict **`>`** in `count(x) > n / 2` determines whether an answer truly qualifies as a majority element.
