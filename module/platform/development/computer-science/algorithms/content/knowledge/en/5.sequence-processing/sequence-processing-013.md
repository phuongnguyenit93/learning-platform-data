# Finding the Majority Candidate with Boyer–Moore and Verification

## 1. Problem: What Does "Majority" Mean?

Given an integer sequence `a` of `n` elements, a value `m` is called a **majority element** if the number of times `m` appears is **strictly greater than half** the number of elements:

~~~text
frequency(m, a) > n / 2
~~~

The **>** sign is strict. For `n = 7`, a value must appear at least `4` times; for `n = 6`, it must appear at least `4` times, because `3` times is only `n / 2`. If a majority element exists, it is **unique**: two distinct values cannot simultaneously appear more than `n / 2` times.

Examples:

| Sequence | `n` | Conclusion |
| --- | ---: | --- |
| `[2, 2, 1, 1, 1, 2, 2]` | 7 | `2` appears 4 times, is majority |
| `[7, 7, 7]` | 3 | `7` appears 3 times, is majority |
| `[4]` | 1 | `4` appears 1 time, is majority |
| `[9, 9, 1, 1]` | 4 | No majority: each value appears 2 times |
| `[1, 2, 3, 3, 4]` | 5 | No majority: `3` appears only 2 times |
| `[]` | 0 | No majority element |

**Majority does not mean "most frequent".** In `[1, 2, 3, 3, 4]`, `3` is the most frequent value, yet its frequency `2 / 5` does not exceed `1 / 2`. Distinguishing these two concepts is essential when designing the algorithm.

Boyer–Moore Majority Vote solves finding a **potential majority candidate** using one value variable and one counter variable. However, when the problem **does not guarantee a majority exists**, a **verification step** must be added; skipping it causes wrong answers.

## 2. Input–Output Contract of the Solution

We adopt the following contract for Java 17:

- Input is a non-null `int[]` array, not required to be sorted; negative values, `0`, and duplicates are all valid.
- An empty array is valid and has **no majority**.
- When a value appears **more than ⌊n / 2⌋ times**, return that exact value.
- When no value satisfies the condition, return a result indicating **not found**, instead of returning an unverified candidate.
- The method does not mutate the input array; auxiliary space is bounded to a few variables.
- If input is `null`, fail per contract; in the Java example, throw `NullPointerException`.

Return type `OptionalInt` is better than a magic sentinel such as `-1`, because **any `int` value can be a valid majority element**, including `-1` and `Integer.MIN_VALUE`. With `OptionalInt.empty()`, absence is cleanly separated from an actual `-1` result.

The algorithm has **two phases**:

1. **Vote** for a candidate in O(n) time and O(1) auxiliary space.
2. **Count actual occurrences** of the candidate and accept it only if it exceeds `n / 2`.

The single most important point to remember: **after phase 1, `candidate` is only a candidate; `votes` is not the true frequency**.

## 3. Idea of Canceling Pairs of Distinct Elements

Consider a sequence where `m` is the majority. If we remove **a pair consisting of two distinct values**, `m` remains the majority in the remaining elements, provided the remainder is non-empty:

- If the removed pair consists of `m` and a non-`m` value, both the count of `m` and the count of non-`m` elements decrease by `1`.
- If the pair does not contain `m`, the count of `m` stays unchanged while the count of non-`m` elements decreases by `2`.
- Because the count of `m` exceeded the total count of all other elements before removal, that surplus remains positive after every removal.

Example:

~~~text
Data:          2  2  1  1  1  2  2
Count of 2:    4
Non-2 count:   3

We can cancel 3 pairs (2, 1).
At least one 2 remains at the end.
~~~

We do not need to actually construct a list and delete pairs. Boyer–Moore represents **the uncancelled elements** with two variables:

- `candidate`: the value currently representing the uncancelled portion.
- `votes`: the number of uncancelled copies of `candidate`, **not the total occurrences of `candidate` seen in the sequence**.

For each element `x`:

- If `votes == 0`, set `candidate = x` and `votes = 1`: start a new candidate group.
- If `x` equals `candidate`, increment `votes`: one more copy of the same value.
- If `x` differs from `candidate`, decrement `votes`: cancel one copy of the candidate against `x`.

When `votes` hits `0`, the elements processed so far can be paired off as unequal pairs under the algorithm's interpretation. The `candidate` variable may still hold an old value, yet **no candidate is actively held**; the next element will pick a new candidate.

This is a "voting/cancellation" idea rather than "counting votes" in the per-value frequency sense. Cancellation preserves the **mandatory candidate** whenever a true majority exists.

## 4. Phase 1: Candidate Selection

Pseudocode for a non-empty sequence:

~~~text
candidate = 0        // arbitrary initial value, not yet meaningful
votes = 0

for each x in a:
    if votes == 0:
        candidate = x
        votes = 1
    else if x == candidate:
        votes = votes + 1
    else:
        votes = votes - 1

// candidate is a candidate, not yet the final answer
~~~

Initializing `candidate = 0` causes no confusion with a real `0` element, because whenever `votes == 0`, the old `candidate` is ignored and replaced by the current element.

### Trace When a Majority Exists

With `a = [2, 2, 1, 1, 1, 2, 2]`:

| Index `i` | `x` | Operation | `candidate` after step | `votes` after step |
| ---: | ---: | --- | ---: | ---: |
| 0 | 2 | Set new candidate | 2 | 1 |
| 1 | 2 | Matches candidate, increment | 2 | 2 |
| 2 | 1 | Differs from candidate, decrement | 2 | 1 |
| 3 | 1 | Differs from candidate, decrement | 2 | 0 |
| 4 | 1 | Set new candidate | 1 | 1 |
| 5 | 2 | Differs from candidate, decrement | 1 | 0 |
| 6 | 2 | Set new candidate | 2 | 1 |

At the end of phase 1, `candidate = 2` and `votes = 1`. In the full array, `2` appears **4 times**, not `1` time. Therefore, **never use `votes` to test for majority**.

### Trace When No Majority Exists

With `a = [1, 2, 3, 3, 4]`:

| Index `i` | `x` | `candidate` after step | `votes` after step |
| ---: | ---: | ---: | ---: |
| 0 | 1 | 1 | 1 |
| 1 | 2 | 1 | 0 |
| 2 | 3 | 3 | 1 |
| 3 | 3 | 3 | 2 |
| 4 | 4 | 3 | 1 |

The algorithm produces candidate `3` with `votes = 1`, yet in the original sequence `3` appears only `2` times. Majority for `n = 5` requires **at least 3 occurrences**. Returning `candidate` immediately would be wrong.

## 5. Phase 2: Candidate Verification

After selecting `candidate`, scan the original input array again to compute **its true occurrence count**:

~~~text
count = 0

for each x in a:
    if x == candidate:
        count = count + 1

if count > floor(n / 2):
    return candidate
else:
    return "no majority"
~~~

For non-negative integer `n`, integer division `n / 2` in Java equals `⌊n / 2⌋`; thus `count > n / 2` expresses the majority condition accurately. This also avoids multiplying `2 * count`, which could overflow `int` on huge arrays.

**Do not check `votes > 0` instead of verifying.** `[1, 2, 3, 3, 4]` showed `votes > 0` even with no majority. Nor should you check `count >= n / 2`: for `[9, 9, 1, 1]`, `count` of `9` is `2` and `n / 2` is `2`, yet there is no majority.

When `n = 0`, no meaningful candidate exists; return "no majority" immediately before the voting loop. When `n > 0` and no majority exists, phase 2 rejects the candidate regardless of what value it holds.

The two phases solve two distinct logical subproblems:

| Phase | Output | What is proved |
| --- | --- | --- |
| Voting | One candidate value | **If** a majority exists, the majority value must be this candidate |
| Verification | Majority or no majority | Whether the candidate actually appears more than `n / 2` times in the original data |

"If a majority exists then the candidate is right" **does not imply** "the candidate is always a majority." Verification cannot be omitted when inputs are not guaranteed to have a majority.

## 6. Proving Correctness via Cancellation Invariant

We prove the two parts separately.

### 6.1. Voting Pass Invariant

After reading any prefix of the array, all elements read so far can be partitioned into:

1. A collection of **cancelled pairs of two distinct values**.
2. A group of `votes` uncancelled elements, all equal to `candidate` when `votes > 0`; this group is empty when `votes == 0`.

Before reading any elements, the uncancelled group is empty and the invariant holds.

Assume the invariant holds before reading `x`:

- If the group is empty, put `x` into a new group; candidate becomes `x`, `votes = 1`.
- If `x` equals the candidate, grow the group size by one; the invariant holds.
- If `x` differs from the candidate, pair `x` with one candidate copy from the group to form an unequal pair, and decrement `votes` by one. The remaining group still consists purely of candidate copies.

Thus the invariant is preserved element by element.

### 6.2. If a Majority Exists, It Must Be the Candidate

Suppose `m` appears `M` times among `n` elements with `M > n / 2`, or `M > n − M`. Before cancellation, the count of `m` **exceeds** the total count of all non-`m` elements.

In each cancelled pair, there is at most one `m`. If the pair contains `m`, it must also contain one non-`m`, so the surplus of `m` over non-`m` does not decrease. If the pair contains no `m`, the surplus increases. Therefore, after all unequal pairs are cancelled, at least one `m` remains.

By the invariant, all remaining uncancelled elements are equal to `candidate`. Since an `m` remains, `candidate = m`. Thus if the data has a majority, the voting pass cannot eliminate it.

This argument **does not** prove the candidate is a majority when none exists. In that case, distinct elements can cancel out to leave an arbitrary value. Phase 2 checks the exact original condition and rejects any candidate falling short of the threshold.

### 6.3. Correctness of the Complete Algorithm

- **If the algorithm returns `m`:** the verification pass counted all positions and confirmed `m` appears `> n / 2` times. Hence `m` is genuinely a majority.
- **If the data has majority `m`:** the voting proof guarantees `candidate = m`; the verification pass will count more than `n / 2` and return `m`.
- **If the data has no majority:** every value appears at most `n / 2` times, so any candidate fails verification; the algorithm reports no majority.

Both the voting loop and counting loop traverse finite `n` elements, so the algorithm terminates. These three claims prove correctness for all valid inputs, including when no majority exists.

## 7. Standalone Java 17+ Program

The program below uses `OptionalInt` to distinguish a majority value from the absence of a result. It handles empty arrays, never modifies the array, and avoids sentinel values that conflict with valid data.

Save as **MajorityVoteExample.java**:

~~~java
import java.util.Arrays;
import java.util.Objects;
import java.util.OptionalInt;

public final class MajorityVoteExample {
    private MajorityVoteExample() {}

    /**
     * Returns the value occurring more than floor(n / 2) times.
     * Returns OptionalInt.empty() when no majority exists, including
     * for an empty array. Null input throws NullPointerException.
     * The input array is not modified.
     */
    public static OptionalInt majority(int[] values) {
        Objects.requireNonNull(values, "values");

        if (values.length == 0) {
            return OptionalInt.empty();
        }

        // Phase 1: select a candidate by cancelling unequal pairs.
        int candidate = 0;
        int votes = 0;

        for (int value : values) {
            if (votes == 0) {
                candidate = value;
                votes = 1;
            } else if (value == candidate) {
                votes++;
            } else {
                votes--;
            }
        }

        // Phase 2: verify the candidate's actual frequency.
        int actualCount = 0;
        for (int value : values) {
            if (value == candidate) {
                actualCount++;
            }
        }

        if (actualCount > values.length / 2) {
            return OptionalInt.of(candidate);
        }
        return OptionalInt.empty();
    }

    private static void show(int[] values) {
        OptionalInt result = majority(values);
        String answer = result.isPresent()
                ? Integer.toString(result.getAsInt())
                : "none";
        System.out.println(Arrays.toString(values)
                + " -> majority=" + answer);
    }

    public static void main(String[] args) {
        show(new int[] {2, 2, 1, 1, 1, 2, 2});
        show(new int[] {1, 2, 3, 3, 4});
        show(new int[] {9, 9, 1, 1});
        show(new int[] {-3, -3, 1, -3});
        show(new int[] {7});
        show(new int[] {});

        try {
            majority(null);
        } catch (NullPointerException ex) {
            System.out.println("null -> NullPointerException");
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac MajorityVoteExample.java
java MajorityVoteExample
~~~

Exact stdout:

~~~text
[2, 2, 1, 1, 1, 2, 2] -> majority=2
[1, 2, 3, 3, 4] -> majority=none
[9, 9, 1, 1] -> majority=none
[-3, -3, 1, -3] -> majority=-3
[7] -> majority=7
[] -> majority=none
null -> NullPointerException
~~~

**Interpretation:** the first sequence has four `2`s out of `7` elements; the next two have no value exceeding `n / 2`; negative numbers are valid candidates; a single-element array always has a majority; an empty array returns an empty `OptionalInt`; `null` is rejected by `Objects.requireNonNull`.

Both `for` loops are linear passes. `main` also calls `Arrays.toString` to **print the full array** for demonstration; string construction and console printing costs are not part of the complexity analysis of `majority` itself.

## 8. Complexity Analysis and Streaming Capability

For `n` elements:

| Stage | Time | Auxiliary space |
| --- | --- | --- |
| Candidate selection | Θ(n) | Θ(1) |
| Verification by counting | Θ(n) | Θ(1) |
| Entire method | Θ(n) | Θ(1) |

Two passes of `n + n` have total cost Θ(n), not Θ(n²). Variables `candidate`, `votes`, and `actualCount` are independent of `n`, so auxiliary space is constant. The method reads the supplied array without copying or sorting the data.

**Claiming O(1) auxiliary space does not mean the data is read only once.** The implementation must scan the array a second time to verify. If the data source is a one-way stream that cannot be re-read, a **replay** mechanism, external storage, or altered problem/assumption is needed. Keeping only `candidate` and `votes` on an arbitrary stream is insufficient to reliably report whether a majority exists in one read.

If the problem **guarantees upfront that a majority element exists**, the candidate can be returned right after pass 1. That is a different contract, and callers must truly rely on the guarantee. Without that guarantee, omitting verification turns the output into a guess.

### Comparison with Alternatives

| Approach | Typical time | Auxiliary space | Key notes |
| --- | --- | --- | --- |
| Frequency counting with `HashMap` | O(n) expected | O(k) for `k` distinct values | Gives true frequencies, needs space for keys |
| Sort and inspect middle element | O(n log n) with comparison sort | Depends on sort | May alter order; still must verify middle candidate |
| Boyer–Moore + verification | Θ(n) | Θ(1) | No sorting needed, two passes, works for arbitrary integer values |

In the sorting approach, if a majority exists, it must occupy the middle position of the sorted array; however, the middle value **is not automatically a majority**, so verification is still required. Preserving the original array requires making a copy or another approach, adding copy cost.

## 9. Edge Cases, Risks, and Common Pitfalls

1. **Forgetting the verification pass.** For `[1, 2, 3, 3, 4]`, `candidate` is `3` yet its frequency is only `2 / 5`; returning `3` directly is wrong.
2. **Using `votes` as `actualCount`.** `votes` reflects uncancelled copies, not total occurrences; e.g., `[2, 2, 1, 1, 1, 2, 2]` ends with `votes = 1` even though `frequency(2) = 4`.
3. **Using `>= n / 2`.** "Majority" must be **strictly greater than** `n / 2`, not equal. For even `n`, exactly `n / 2` occurrences is not enough.
4. **Confusing the mode (most frequent) with majority.** A value with the highest frequency can still fail to exceed `50%`.
5. **Mishandling empty arrays.** There is no element to form a meaningful candidate. Return empty or throw per contract; the example returns `OptionalInt.empty()`.
6. **Using `-1` as "no result".** `-1` can be a valid majority; use `OptionalInt` to avoid ambiguity.
7. **Not distinguishing `null` from empty.** `null` is an absent array reference, whereas `[]` is a valid 0-element array; the example handles them differently.
8. **Initializing `candidate = 0` and ignoring `votes == 0`.** When no candidate is active, the actual element must be adopted as `candidate`. The initial `0` is merely an internal placeholder.
9. **Assuming data must be sorted.** Boyer–Moore Majority Vote requires no ordering and handles negative numbers and duplicates.
10. **Claiming "one pass" for the verified algorithm.** Candidate selection is one pass; the complete general-input solution here takes **two passes**, though still Θ(n).
11. **Mutating the array mid-check.** The counting pass must inspect the exact same data used for voting; if data changes between passes, the contract no longer holds. Callers must keep the array stable during the call.
12. **Confusing Majority Vote with Boyer–Moore string search.** Both techniques bear Boyer and Moore's names yet solve different problems: this one finds a majority element, whereas the string algorithm performs pattern matching in text.

A simple sanity check for your logic: if you do not know for sure whether a sequence has a majority, any solution returning a value from the data **without a verification step or frequency information** must be reconsidered.

## 10. Contract-Based Test Suite

Cases that should be tested include:

| Input | Expected output | Test goal |
| --- | --- | --- |
| `[]` | empty | Empty sequence |
| `[5]` | `5` | Single element |
| `[3, 3, 3, 3]` | `3` | All elements equal |
| `[2, 2, 1, 1, 1, 2, 2]` | `2` | Majority just over `n / 2` by one |
| `[1, 2, 3, 3, 4]` | empty | Candidate exists yet is not majority |
| `[9, 9, 1, 1]` | empty | Exactly `n / 2` is insufficient |
| `[-3, -3, 1, -3]` | `-3` | Negative value is majority |
| `[-1, -1, 8]` | `-1` | Do not confuse `-1` with "not found" |
| `[Integer.MIN_VALUE, 0, Integer.MIN_VALUE]` | `Integer.MIN_VALUE` | `int` boundary values |
| `null` | `NullPointerException` | Invalid input |

Beyond fixed examples, you can generate many short arrays and use a slow, easily verified solution as an **oracle**:

~~~text
oracle(a):
    if a is empty:
        return "no majority"
    for each distinct value x in a:
        count occurrences of x in all of a
        if count(x) > floor(n / 2):
            return x
    return "no majority"
~~~

On short arrays, the oracle can use two nested loops in O(n²) time to avoid sharing the same implementation logic. Compare oracle output with Boyer–Moore on small random arrays. Because the majority element is unique when it exists, both solutions must match on value and both report no result in all remaining cases.

**Properties** that must also hold:

- Whenever a result is present, the true frequency of the returned value is always **> n / 2**.
- Whenever no result is present, every value appears **≤ n / 2** times.
- Permuting elements in the sequence never changes the final answer (the majority value or absence of majority), even though intermediate `candidate` and `votes` may change.
- Neither pass modifies the contents of the array.
- Results work for all 32-bit integers; no sentinel value is required.

Note: passing a few tests is not a proof of correctness for all `n`. The cancellation invariant in Section 6 explains general correctness; the test suite catches implementation bugs or mismatches between code and contract.

## 11. Application Guide and Checklist

When encountering a "find the element appearing more than half the time" or "majority element" problem, follow this process:

1. Verify the exact threshold is **> n / 2** and check whether the problem **guarantees** a majority exists.
2. Lock in policies for empty arrays, `null`, allowed values, and the return representation when not found.
3. Vote using `candidate` and `votes` by cancelling an unequal pair upon encountering a value different from the candidate.
4. When the first pass finishes, treat the resulting value strictly as a **candidate**.
5. Unless a majority is guaranteed, count the exact occurrences of the candidate in **the same data** and return it only if `count > n / 2`.
6. Test cases with a majority, without a majority, at exact half frequency, negative numbers, and empty arrays.
7. State the true cost: **two passes Θ(n), auxiliary space Θ(1)** for the complete solution on a re-readable array.

**Key takeaway:** Boyer–Moore Majority Vote cancels pairs of unequal values to isolate the mandatory candidate if a majority exists. **The verification pass turns that candidate into a provably accurate conclusion**, even when the sequence has no majority element.
