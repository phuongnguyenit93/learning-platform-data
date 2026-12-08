# Building a Brute-Force Solution as a Reference Baseline

When approaching an algorithmic problem, we naturally want to find a fast solution right away. However, before optimizing, it is wise to have a **simple, easy-to-verify** solution as a reference baseline. A brute-force (exhaustive search) solution is a common way to build this baseline: systematically enumerate candidates in the search domain, check each candidate against the specification, and return the result.

The core point: **a brute-force solution serves as a reference baseline for correctness, not necessarily for performance**. It helps detect whether an optimized solution returns wrong answers on inputs small enough to run both.

In the **Models and Specifications** track, the workflow should be:

**Input/output specification → Define full candidate set → Validity check → Write brute-force solution → Prove completeness → Use as test oracle → Optimize and compare.**

## 1. What Does "Brute Force" Mean and When Is It Used as a Baseline?

A problem may ask for **existence** of a valid candidate, **counting** valid candidates, or **finding the best candidate** under an optimization criterion. The brute-force solution must adhere to the exact requirement type:

- **Existence problem:** iterate candidates one by one; upon finding a valid candidate, return true; after checking all with none found, return false.
- **Counting problem:** inspect each candidate once and increment a counter for each candidate meeting the condition.
- **Optimization problem:** inspect all feasible candidates and track the best value; never stop at the first valid candidate when a better one might exist.

Typical examples: inspecting all index pairs, all subarrays, all subsets, or all permutations. Brute force does not always look like two nested loops; the candidate count can be n², 2ⁿ, or n! depending on the problem.

**Reference baseline (reference implementation / oracle):** a program whose output can be trusted over the test input domain. Brute force is a strong candidate because it is usually short, easy to explain, and close to the specification. Still, a brute-force program **can contain bugs**, so you must prove its coverage and test it against cases with known answers.

## 2. Running Example: Do Two Distinct Positions Sum to Target?

Given an integer array values and an integer target, determine whether there exist **two distinct indices** i, j such that values[i] + values[j] = target.

| Specification Element | Convention |
| --- | --- |
| Input | values is a non-null int array; target is an int |
| Output | boolean: true if two **distinct positions** sum to target, otherwise false |
| Index domain | 0 ≤ i < j < values.length |
| Empty or single-element array | false, because fewer than two positions exist |
| Two equal values | Permitted, as long as they sit at **two distinct indices** |
| Null array | Throw IllegalArgumentException |
| Side effects | Do not mutate the input array |
| Sum comparison | Use long for addition to prevent int overflow |

Take values = **[4, 1, 7, 3]**, target = **10**. We want **true** because the pair at indices 2 and 3 sums to 7 + 3 = 10. The pair (0, 0) is excluded, even though reusing the same position might be allowed in other problems.

Before coding, clearly separate **value** from **position**: [5, 5] has two positions containing 5 and thus satisfies target = 10; [5] has only one position and does not.

## 3. Turning the Specification into Candidate Enumeration

For an array of length n, the exact candidate set is **every pair (i, j) satisfying 0 ≤ i < j < n**. We pick i < j to avoid pairing a position with itself and avoid checking symmetric pairs (i, j) and (j, i) twice.

For [4, 1, 7, 3], all candidates are:

| Index Pair | Values Added | Sum |
| --- | --- | ---: |
| (0, 1) | 4 + 1 | 5 |
| (0, 2) | 4 + 7 | 11 |
| (0, 3) | 4 + 3 | 7 |
| (1, 2) | 1 + 7 | 8 |
| (1, 3) | 1 + 3 | 4 |
| (2, 3) | 7 + 3 | 10 |

There are 6 pairs, equal to n(n − 1)/2 for n = 4. Since the last pair sums to target, the solution returns true. For an input with no matching pair, we must inspect **all** pairs before returning false.

General pattern of brute force:

1. **Generate candidates:** enumerate valid index pairs.
2. **Check condition:** compute the sum of the two values and compare to target.
3. **Aggregate result:** return true immediately when found; return false only after exhausting all pairs without finding one.

Pseudocode:

~~~text
HAS_PAIR_BRUTE_FORCE(values, target):
    if values is null: report input error
    for i from 0 to length(values) - 1:
        for j from i + 1 to length(values) - 1:
            sum ← add values[i] and values[j] using a wide enough integer type
            if sum = target:
                return true
    return false
~~~

Here, "generate all candidates" does not mean allocating and storing an entire list in memory. Two loops generate each pair on demand.

## 4. Proving the Brute-Force Solution Is a Sound Baseline

A brute-force algorithm used to validate another algorithm needs its own correctness argument.

**Soundness:** if it returns true, the algorithm genuinely found an index pair i < j whose values sum to target. Because i < j, the pair uses two distinct positions. Thus a true result always has a valid witness.

**Completeness:** suppose a valid pair (p, q) exists with p < q. The outer loop assigns i every value from 0 to n − 1 in turn. When i = p, the inner loop checks every j from p + 1 to n − 1, so eventually j = q. At that moment the check detects the valid pair and returns true. Thus no matching pair can be missed.

**When returning false:** both loops have finished without any pair satisfying the condition. Since every valid pair was checked, by completeness no pair sums to target.

**Termination:** n is the finite array length; i and j increase within loop bounds. Each check takes finite time, so the algorithm halts. For n = 0 or n = 1, the inner loop performs zero iterations and the result is false, matching the specification.

The number of pairs checked when not found is:

\[
\frac{n(n-1)}{2}
\]

Hence worst-case time complexity is **O(n²)** and auxiliary space is **O(1)**. Lucky inputs that find a match early can finish sooner, but standard evaluation must account for the worst case.

## 5. Java 17+: One Program with Both Baseline and Fast Solution

The following program includes both implementations under the same specification:

- **hasPairBruteForce:** uses two loops independent of optimization data structures.
- **hasPairOptimized:** uses a HashSet to ask whether the complement has appeared **at an earlier position**. On average, this takes O(n) time and O(n) auxiliary space.

Notably, addition and subtraction involving target cast to **long** beforehand, because adding two ints can overflow and produce wrong results.

Save the code below as **PairSumOracle.java**:

~~~java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

public final class PairSumOracle {
    private PairSumOracle() {
    }

    public static boolean hasPairBruteForce(int[] values, int target) {
        if (values == null) {
            throw new IllegalArgumentException("values must not be null");
        }

        for (int i = 0; i < values.length; i++) {
            for (int j = i + 1; j < values.length; j++) {
                long sum = (long) values[i] + values[j];
                if (sum == (long) target) {
                    return true;
                }
            }
        }
        return false;
    }

    public static boolean hasPairOptimized(int[] values, int target) {
        if (values == null) {
            throw new IllegalArgumentException("values must not be null");
        }

        Set<Long> seen = new HashSet<>();
        for (int value : values) {
            long complement = (long) target - value;
            if (seen.contains(complement)) {
                return true;
            }
            seen.add((long) value);
        }
        return false;
    }

    private static void checkAllSmallCases() {
        int[] alphabet = {-2, -1, 0, 1, 2};
        long checked = 0L;

        for (int length = 0; length <= 5; length++) {
            int arrangements = 1;
            for (int k = 0; k < length; k++) {
                arrangements *= alphabet.length;
            }

            for (int encoded = 0; encoded < arrangements; encoded++) {
                int[] values = new int[length];
                int remainder = encoded;
                for (int i = 0; i < length; i++) {
                    values[i] = alphabet[remainder % alphabet.length];
                    remainder /= alphabet.length;
                }

                for (int target = -4; target <= 4; target++) {
                    boolean expected = hasPairBruteForce(values, target);
                    boolean actual = hasPairOptimized(values, target);
                    if (actual != expected) {
                        throw new AssertionError(
                            "Mismatch: values=" + Arrays.toString(values)
                            + ", target=" + target
                            + ", bruteForce=" + expected
                            + ", optimized=" + actual
                        );
                    }
                    checked++;
                }
            }
        }
        System.out.println("Checked " + checked + " cases: PASS");
    }

    public static void main(String[] args) {
        System.out.println(hasPairBruteForce(new int[] {4, 1, 7, 3}, 10));
        System.out.println(hasPairBruteForce(new int[] {5, 5}, 10));
        System.out.println(hasPairBruteForce(new int[] {5}, 10));
        System.out.println(hasPairBruteForce(
            new int[] {Integer.MAX_VALUE, Integer.MAX_VALUE}, -2
        ));
        checkAllSmallCases();
    }
}
~~~

In the directory containing the file, run:

~~~bash
javac PairSumOracle.java
java PairSumOracle
~~~

Expected output:

~~~text
true
true
false
false
Checked 35154 cases: PASS
~~~

The four boolean lines illustrate: a normal matching pair; two 5s at distinct positions; a single-element array; and an overflow counterexample. Specifically, Integer.MAX_VALUE + Integer.MAX_VALUE computed in int overflows to -2, yet the mathematical sum of those two numbers **is not -2**. Both solutions use long to conclude false for target = -2.

The last line reports that the program compared both implementations across **35,154 small cases** and found no discrepancies. This is systematic testing evidence, not a substitute for a correctness proof.

## 6. Why Does Comparing Tens of Thousands of Cases Work?

In checkAllSmallCases, the test alphabet is {-2, -1, 0, 1, 2}. Every array of length 0 to 5 over this alphabet is generated, covering empty arrays, duplicates, negative numbers, and 0. Each array is tested against every integer target from -4 to 4.

The number of distinct arrays by length (ordered) is:

\[
5^0 + 5^1 + 5^2 + 5^3 + 5^4 + 5^5
= 1 + 5 + 25 + 125 + 625 + 3125
= 3906.
\]

With 9 target values, the total number of output comparisons is **3906 × 9 = 35,154**. Each test computes:

- expected = hasPairBruteForce(values, target);
- actual = hasPairOptimized(values, target);
- if expected differs from actual, throw AssertionError with the array, target, and both outputs to reproduce the failing case.

This is **differential testing**: on the same input, two different implementations must produce matching results under the same specification. For problems returning boolean, direct equality works. If a problem returns **any matching index pair**, two implementations may return different yet equally valid pairs; then you must verify validity conditions or canonicalize outputs before comparing, rather than demanding identical indices.

The data generation in this program is **exhaustive over a small test domain**, not over the entire int range or arbitrary array lengths. Testing evidence covers only that bounded scope.

## 7. How to Build a Trustworthy Baseline

**Step 1 — Lock down a shared contract.** Define inputs, outputs, no-solution results, candidate validity, and null handling. If baseline and optimized versions follow different contracts, differential comparisons mislead you.

**Step 2 — Prioritize clarity.** In the brute-force baseline, two index loops closely mirror "there exist two distinct positions." Avoid adding clever pruning or optimizations that are hard to prove, making the baseline itself complex.

**Step 3 — Prove completeness.** Exhibit a mapping from **every valid candidate** to **a specific check iteration** in the program. Here, every pair (p, q) with p < q is checked at i = p, j = q.

**Step 4 — Test obvious-answer cases.** For empty arrays, single elements, duplicate values, and negative sums, you can deduce answers directly without trusting any implementation.

**Step 5 — Run differential checks on small inputs.** First test fixed and boundary cases, then systematically generate small cases or random data with a fixed seed for reproducibility.

**Step 6 — Minimize counterexamples.** If the two versions disagree, find a shorter array or simpler values that still trigger the bug. Save it as a regression test, inspect both baseline and optimized code, and re-check the specification.

**Step 7 — Measure performance separately.** Once correctness tests pass, benchmark on large inputs, separating input generation from measurement and never running brute force at sizes with prohibitive cost.

## 8. Edge Cases Needed Beyond Differential Testing

| Case | Example | Expected | Common Bug |
| --- | --- | --- | --- |
| Empty array | [], target = 0 | false | Accessing values[0] |
| Single element | [5], target = 10 | false | Reusing same position |
| Duplicate values | [5, 5], target = 10 | true | Deduplicating by value |
| Negative numbers | [-4, 7, 1], target = 3 | true | Assuming positive-only data |
| Zeroes | [0, 0], target = 0 | true | Skipping 0 or second position |
| No pair | [1, 2, 4], target = 8 | false | Returning true without a witness |
| int boundary | [MAX_VALUE, MAX_VALUE], target = -2 | false | int sum overflowing to -2 |
| Valid negative sum | [MIN_VALUE, MAX_VALUE], target = -1 | true | Failing at boundary values |
| Permuted order | [3, 7, 4, 1], target = 10 | true | Accidental order dependence |
| Null | null | IllegalArgumentException | Inconsistent error contract |

You can also check **independent properties**: permuting the array does not change the boolean result; if a pair is found, the two positions must differ; if the array has two elements, the test depends solely on the sum of those two elements. Independent properties are especially valuable for catching bugs where **both baseline and optimized implementations share the same mistake**.

## 9. Counterexamples for Faulty "Optimizations"

A common buggy HashSet version **adds value to seen first, and only then checks whether seen contains target − value**. On array [5] and target = 10, that finds the 5 just inserted and returns true, even though there are not two distinct indices. The right version must **check first, insert afterward** as shown in the program.

Another version uses HashSet<Integer> and computes complement = target - value in int. With target and value near int bounds, subtraction can overflow; the wrong value can still accidentally match an existing element. Using long prevents this bug.

A brute-force version can also be wrong if the inner loop starts at j = i, allowing an element to pair with itself. Starting j at i + 1 + 1 (i.e., i + 2) skips adjacent pairs. These bugs explain why you must **verify the oracle's correctness** via specification and counterexamples before trusting differential results.

## 10. Applying the Brute-Force Baseline Idea to Other Problem Classes

| Problem | Brute-Force Candidate Space | Baseline Idea | Reference Cost |
| --- | --- | --- | --- |
| Find two elements summing to target | All index pairs i < j | Check each sum | O(n²) |
| Find maximum subarray sum | All endpoint pairs (l, r) | Sum elements in each subarray, take max | O(n³) if recomputing sum from scratch per subarray |
| Choose subset satisfying constraint | All subsets of n elements | Generate subsets, check condition | 2ⁿ subsets; total time also depends on per-subset check |
| Ordering problem | All permutations of n elements | Check/score each permutation | n! permutations; total time also depends on scoring cost |
| Find a simple path in a small graph | All non-repeating-vertex paths within limits | Generate and validate paths | Can grow exponentially; must bound to avoid infinite loops |

For instance, when testing an O(n) maximum subarray algorithm, an O(n³) solution serves as an oracle on very short arrays. When testing a dynamic programming subset algorithm, enumerating all 2ⁿ subsets for small n provides a comparison baseline. The brute-force baseline is usually straightforward to formulate, while the optimized algorithm may use greedy, divide-and-conquer, dynamic programming, data structures, or mathematical transformations.

**Practical limit:** for problems scaling as 2ⁿ or n!, never mechanically scale up test sizes. The oracle's purpose is to run **enough small inputs to catch bugs**, not to process production-scale data.

## 11. Distinguishing Types of "Correctness" Before Trusting Comparisons

There are three separate questions:

1. **Right specification:** does the program solve the problem actually intended? For example, do "two elements" allow the same index?
2. **Right oracle:** does it generate all candidates and verify the condition? Does any loop skip pairs or miscompute arithmetic?
3. **Right optimized version:** does it preserve output semantics? While saving time, did it accidentally prune valid candidates?

Matching the oracle on 35,154 cases **does not automatically prove** correctness for all int[] inputs; logical reasoning and boundary tests outside the small test table, such as Integer.MIN_VALUE and Integer.MAX_VALUE, remain necessary. Moreover, if oracle and optimized versions share a common bug, cross-checking alone will not catch it. Therefore combine **proofs + independent known-answer tests + differential testing**.

## 12. Practice Exercise and Checklist

**Exercise:** Given an integer array a, find the **length of the longest contiguous subarray summing to k**. Write a specification for the case where no valid subarray exists, then write an oracle: iterate every l from 0 to n − 1, every r from l to n − 1, sum a[l..r], and update the maximum length if the sum equals k. For an empty array, you can specify 0 if empty subarrays are excluded as candidates. Never use the optimized algorithm's result to define the oracle's answer.

Self-check an oracle before using it as a baseline:

- Are inputs and outputs clearly specified, including unsolvable and boundary cases?
- Can you show that **every valid candidate** is examined by some iteration?
- Whenever the program accepts a candidate, does that candidate definitely satisfy all conditions?
- Do arithmetic, indexing, and duplicate handling follow the specification?
- Is the baseline simple enough to inspect independently and runnable on small test sizes?
- Does the optimized version share the **exact same output contract**, and are outputs compared with the right semantics?
- When a discrepancy is found, is the minimal failing input saved as a regression test to prevent recurrence?

The most valuable skill here is turning a specification into **a verifiable reference procedure**. Once you have that procedure, every optimization made for speed has a concrete correctness baseline to retest against.
