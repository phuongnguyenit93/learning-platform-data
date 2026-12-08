# Completing a Solution with Proof, Cost Analysis, and Testing

A complete algorithmic solution must answer four questions: **how is the problem defined precisely, why is the algorithm always correct, how many resources does it consume, and what evidence shows the program obeys the contract?** Working code alone is not enough. A solid solution unifies specification, idea, proof, complexity, implementation, and testing into a single coherent argument.

This lesson belongs to **Integrated Practice** in Computer Science Algorithms, titled **"Completing a Solution with Proof, Cost Analysis, and Testing"**. It presents an end-to-end solving workflow: defining input and output domains, building a brute-force baseline, selecting data structures, proving via invariants and induction, counting time and space, designing a Java API, testing against an independent oracle, and checking adversarial cases. The running example is **maximum non-empty contiguous subarray sum** using Kadane's algorithm, with an O(n) proof, Java 17+ implementation, O(n²) oracle, randomized testing, and deterministic output.

## 1. What Makes a Complete Solution?

A solution can be structured in the following order:

1. **Specification:** restate inputs, outputs, constraints, edge cases, and what counts as valid.
2. **Model:** pick data types, indexing, data structures, and result definitions.
3. **Idea:** explain why the approach solves the problem.
4. **Algorithm:** write unambiguous steps or pseudocode.
5. **Proof:** state invariants, base case, inductive step, and correctness conclusion.
6. **Cost analysis:** count work/time, auxiliary memory, and significant overheads.
7. **Implementation:** turn pseudocode into a contracted API with error handling and overflow protection.
8. **Testing:** compare against an independent oracle, boundary, random, property, and adversarial tests.
9. **Evaluation:** distinguish correctness evidence, benchmark measurements, and the limits of each form of evidence.
10. **Report:** document assumptions, results, complexity, and run commands so others can reproduce them.

Every section must **align**. If the proof states non-empty subarrays while code returns 0 for an empty array, the solution violates the spec. If the analysis claims O(n) while code calls O(n log n) sorting, the analysis mismatches the implementation. If tests check only one sample, they fail to verify general postconditions.

## 2. Finalize the Specification Before Choosing an Algorithm

Read the prompt and list these questions:

- What are the input types and maximum sizes?
- Can values be negative, zero, duplicate, or extreme?
- Is output a value, a position, a sequence, or possibly absent?
- Does order matter? May inputs be mutated?
- What do "contiguous", "distinct", "shortest", and "largest" mean precisely?
- When multiple answers tie for optimal, what is the tie-breaking rule?
- Is empty input valid?
- What are the time and memory limits?
- Is an exact result required, or is approximation acceptable?
- Which inputs count as errors rather than "no result"?

**Never leave these answers hidden in code.** A clear spec determines return types and guides targeted testing.

### Example Specification: Maximum Subarray

Given integer array `a[0..n)`. Find a **contiguous, non-empty** slice `[l,r)` such that:

- 0 ≤ l < r ≤ n.
- Sum S(l,r) = sum of `a[i]` for l ≤ i < r is maximized across all valid slices.

Tie-breaking rules:

1. Prefer **larger sum**.
2. On equal sum, pick **shorter slice**.
3. On equal sum and length, pick **smaller starting index l**.

If n=0, no non-empty slice exists, so the function returns an absent result. If n>0, at least one valid slice always exists.

Example `a=[-2,1,-3,4,-1,2,1,-5,4]` has answer `[3,7)`, containing `[4,−1,2,1]`, sum 6.

**Distinguish subarray from subsequence:** a subarray keeps elements contiguous; a subsequence may skip intermediate positions. For `[4,−100,5]`, maximum subarray sum is 5, whereas maximum subsequence sum is 9 by picking 4 and 5. Never swap concepts mid-solution.

## 3. Start with a Brute-Force Algorithm

Before optimizing, write a simple baseline serving as an **executable definition** of the problem.

For each start l, try every end r>l, accumulate the sum incrementally, and keep the best slice:

~~~text
best = no result
for l = 0 .. n-1:
    sum = 0
    for r = l+1 .. n:
        sum += a[r-1]
        candidate = [l,r) with this sum
        if candidate is better than best:
            best = candidate
return best
~~~

The number of non-empty slices in an n-element array is `n+(n−1)+...+1 = n(n+1)/2`. Each slice is examined once; hence time is O(n²), auxiliary space is O(1) keeping only running sum and best.

Brute force plays three roles: an easy-to-audit model of the spec, an independent oracle for small inputs, and a reference showing what repeated work the optimization eliminates. An oracle need not run on production-scale data; it needs to be simple, clear, and fast enough on small tests. Never copy Kadane's algorithm verbatim and call it an independent check.

## 4. Spot Structure to Optimize: Kadane's Algorithm

Consider an optimal slice ending at index i. It must have one of two forms:

- Just the single element `a[i]`.
- An optimal slice ending at i−1, extended by `a[i]`.

Let `ending[i]` be the maximum sum of a **non-empty slice ending exactly at i**. Then:

`ending[i] = max(a[i], ending[i−1] + a[i])`.

We do not need to store the full `ending` array. Only the previous position's best value is needed, so a single variable suffices. The global answer is the better of the previous global `best` and the current `ending` candidate.

This is Kadane's idea. Each element is read and processed once.

### Tie-Breaking Rule

When extending the old slice and starting a new slice yield the same sum, starting fresh produces a strictly shorter slice and wins the tie.

- If `currentSum + a[i] > a[i]`, keep the current slice and append `a[i]`.
- If `currentSum + a[i] <= a[i]`, start a new slice at i. Equality also restarts because sums match while the new slice is shorter.

Then compare the candidate ending here against the global `best` by: larger sum, shorter length, smaller start index.

**The equality condition is critical:** using `<` instead of `<=` still finds the maximum sum, yet breaks the "shortest slice" tie-breaking rule.

## 5. Complete Pseudocode

~~~text
MAXIMUM_SUBARRAY(a):
    if length(a) == 0:
        return NO_RESULT

    currentSum = a[0]
    currentStart = 0
    best = (sum=a[0], start=0, end=1)

    for i = 1 .. length(a)-1:
        extended = currentSum + a[i]

        if extended <= a[i]:
            currentSum = a[i]
            currentStart = i
        else:
            currentSum = extended

        candidate = (
            sum=currentSum,
            start=currentStart,
            end=i+1
        )

        if candidate is better than best:
            best = candidate

    return best
~~~

Empty arrays are handled explicitly because no first element exists for initialization. For non-empty arrays, initializing from `a[0]` ensures the algorithm considers **only non-empty slices**, even when all elements are negative.

## 6. Proof of Correctness via Invariants

To prove Kadane's algorithm, separate two statements:

1. After processing i, `currentSum` is the maximum sum among all non-empty slices **ending at i**; among slices of that sum, it has the shortest length.
2. `best` is the optimal slice under the defined priority order across all slices ending at positions 0..i.

### Base Case

At i=0, only one non-empty slice ends at 0: `[0,1)`. We initialize `current` and `best` to `[0,1)`, so both statements hold.

### Inductive Step: Proving `current`

Consider any non-empty slice ending at i.

- If it contains only `a[i]`, its sum is `a[i]`.
- If its length exceeds one, dropping the last element `a[i]` leaves a non-empty slice ending at i−1. By the inductive hypothesis, the best sum of such a prefix slice is the old `currentSum`. Appending `a[i]` yields `currentSum + a[i]`.

Thus the maximum sum ending at i is `max(a[i], currentSum_old + a[i])`.

When both choices tie in sum, starting fresh is shorter. When extending yields a strictly larger sum, extending wins. Hence `extended <= a[i]` selects the optimal and shortest slice ending at i.

### Inductive Step: Proving `best`

Every slice in prefix `[0,i+1)` either ended before i or ends exactly at i.

- By the inductive hypothesis, the old `best` is the optimal slice in the first group.
- By the `current` invariant just proved, `candidate` is the optimal slice ending at i.

Comparing the two under the exact same total ordering (larger sum, shorter, further left) returns the optimal slice across their union. Therefore `best` remains valid.

### Conclusion

By induction, after the final iteration, `best` is the maximum-sum non-empty slice across the entire array, honoring both tie-breakers. On empty arrays, the function returns no result per specification. Thus the algorithm is correct for all valid `int` arrays.

**A complete proof needs both parts:** `current` accurate per endpoint and `best` accurate across the prefix. Proving only the `current` recurrence does not establish the final global result.

## 7. Cost Analysis Directly from the Code

For n=0, the function checks length and returns in O(1). For n≥1:

- Initializing `current` and `best`: O(1).
- The loop runs exactly n−1 times.
- Each iteration performs one addition, one branch selection, and builds/compares a fixed-field candidate.
- No inner loop depends on n.

Hence T(n)=c0+c1(n−1)=Θ(n) for n≥1.

**Best, worst, and all inputs:** this Kadane implementation scans all n−1 remaining elements, so iteration count is always n−1. Element values affect branch outcomes, not iteration count.

**Auxiliary space:** only a constant number of variables (`currentSum`, `currentStart`, `best`, `candidate`), hence O(1). The result record holds three primitive fields; no subarray copies occur in the loop.

| Method | Time | Auxiliary space | Role |
| --- | --- | --- | --- |
| Brute force over all slices | O(n²) | O(1) | Understandable oracle |
| Kadane | O(n) | O(1) | Production solution |

Doubling n roughly quadruples brute-force slices while roughly doubling Kadane iterations. This is an asymptotic model prediction, not a wall-clock runtime guarantee due to caching, JIT, and constant overheads.

## 8. Choosing Numeric Types and Controlling Overflow

Input is `int[]`, yet sums can exceed `int`. For instance, `[2147483647,2147483647]` sums to 4,294,967,294, exceeding `Integer.MAX_VALUE`.

Use `long currentSum` and widen elements to `long` when adding:

~~~java
long extended = currentSum + (long) values[i];
~~~

In Java, `int` widens to `long` before addition in this expression. Assigning the result of an `int` multiplication to a `long` after multiplying still overflows beforehand.

For an `int[]` whose length itself fits in `int`, the theoretical maximum absolute sum stays below `Long.MAX_VALUE`, because each element has magnitude at most 2^31 and length is at most 2^31−1. Thus `long` suffices for the sum of any Java `int[]`. If changing the API to `long[]`, summing across multiple arrays, or accumulating unboundedly, guard overflow with `Math.addExact` or use `BigInteger`.

**Never initialize the answer to 0** for non-empty subarrays: for `[-8,-3,-6]`, the answer must be −3, not 0.

## 9. API Contract and Return Type

Use a result type with clear field names:

`record Subarray(long sum,int fromInclusive,int toExclusive)`.

Meaning: `sum` is the slice sum, `fromInclusive` is the included start index, `toExclusive` is the excluded end boundary. Slices are always non-empty: `0<=fromInclusive<toExclusive<=n`. `length()` returns `toExclusive−fromInclusive`.

Signature:

`static Optional<Subarray> maximumSubarray(int[] values)`.

**Precondition:** `values != null`.

**Postconditions:**

- If `values` is empty, return `Optional.empty()`.
- If non-empty, return a valid non-empty slice.
- The sum of the slice equals `sum`.
- No non-empty slice has a larger sum.
- If multiple slices tie for maximum sum, return the shortest; if still tied, return the smallest starting index.
- Input is not mutated.

`null` violates the contract and is rejected with `Objects.requireNonNull`. Empty array is a valid input with no slice to return.

## 10. Brute-Force Oracle Must Use Independent Tie-Breaking

To verify Kadane, write an O(n²) function testing every slice. Each slice accumulates incrementally; build a candidate and compare: larger sum; on tie, shorter length; on tie, smaller start index.

In tests, the oracle should have its own separate comparison logic. Reusing Kadane's `better()` helper in the oracle allows a shared tie-breaking bug to go undetected in both.

For small n, slice count is `n(n+1)/2`, so the oracle runs thousands of tests quickly. For large n, never use the O(n²) oracle to benchmark the optimal algorithm.

## 11. What Should the Test Suite Cover?

| Input | Max sum | Slice by tie-break |
| --- | ---: | --- |
| [-2,1,-3,4,-1,2,1,-5,4] | 6 | [3,7) |
| [-8,-3,-6] | −3 | [1,2) |
| [0,0,0] | 0 | [0,1) |
| [1,-1,1] | 1 | [0,1) |
| [] | None | Optional.empty |
| [Integer.MIN_VALUE] | −2147483648 | [0,1) |
| [MAX,MAX] | 4294967294 | [0,2) |

**Boundary cases:** empty array; single negative/zero/positive element; all negative; all zero; all positive; negative prefix then positive suffix; multiple tied slices; `int` extremes; increasing/decreasing, alternating signs, duplicates.

**Adversarial cases:** `[-5,-1,-9]` catches `best=0` initialization; `[0,0,0]` catches tie-breaking and empty slices; `[1,-1,1]` catches leftmost rule; `[Integer.MAX_VALUE,Integer.MAX_VALUE]` catches `int` accumulator overflow; `[5,-5,5,-5,5]` creates many tied optimal slices.

Generate small arrays mixing negatives, zeros, positives, duplicates, and extremes; compare all Kadane outputs against the brute-force oracle. Fix the random seed so failures reproduce.

**Random testing does not replace a proof:** it catches implementation bugs and gaps when translating proofs to code, yet finitely many tests cannot prove correctness over all arrays.

## 12. Property-Based and Metamorphic Testing

Beyond oracle checks, test properties that must hold on every result:

1. If input is empty, result is absent.
2. If input is non-empty, result is present.
3. `0<=l<r<=n`.
4. Recomputed sum over `a[l..r)` equals `result.sum`.
5. No slice has sum greater than `result.sum` (oracle check on small inputs).
6. Input remains unchanged after the call.

Useful metamorphic transformations:

- **Multiplying all elements by a positive constant k** scales maximum sum by k while preserving sum order; length/position tie-breakers stay identical. Guard against overflow.
- **Appending a negative element** preserves the old answer only if every slice ending at the new element is worse than the old best; do not assert unconditionally.
- **Adding a constant c to all elements** does not preserve the optimal slice in general because slice sums shift by `c * length`.

Metamorphic testing is trustworthy only when the before/after relationship is proved, never guessed intuitively.

## 13. Java 17+ — Complete Program

Filename: **`MaximumSubarraySolution.java`**. The program provides `Subarray` record, non-mutating O(n) Kadane, larger-sum / shorter-slice / smaller-start tie-breaking, independent O(n²) oracle comparison, boundary examples, and 2,000 cross-checked random arrays.

### Source Code

~~~java
import java.util.Arrays;
import java.util.Objects;
import java.util.Optional;
import java.util.Random;

public class MaximumSubarraySolution {

    // A non-empty half-open interval [fromInclusive, toExclusive).
    record Subarray(long sum,
                    int fromInclusive,
                    int toExclusive) {
        Subarray {
            if (fromInclusive < 0
                    || toExclusive <= fromInclusive)
                throw new IllegalArgumentException(
                        "Subarray must be non-empty");
        }

        int length() {
            return toExclusive - fromInclusive;
        }
    }

    // Ordering: larger sum, then shorter interval,
    // then smaller starting index.
    static boolean better(Subarray candidate, Subarray current) {
        if (candidate.sum() != current.sum())
            return candidate.sum() > current.sum();
        if (candidate.length() != current.length())
            return candidate.length() < current.length();
        return candidate.fromInclusive()
                < current.fromInclusive();
    }

    static Optional<Subarray> maximumSubarray(int[] values) {
        Objects.requireNonNull(values, "values");
        if (values.length == 0)
            return Optional.empty();

        long currentSum = values[0];
        int currentStart = 0;
        Subarray best = new Subarray(values[0], 0, 1);

        for (int i = 1; i < values.length; i++) {
            long extended = currentSum + (long) values[i];

            // Restart on equality too: same sum, shorter interval.
            if (extended <= values[i]) {
                currentSum = values[i];
                currentStart = i;
            } else {
                currentSum = extended;
            }

            Subarray candidate =
                    new Subarray(currentSum, currentStart, i + 1);
            if (better(candidate, best))
                best = candidate;
        }
        return Optional.of(best);
    }

    // Independent O(n^2) oracle with its own tie comparison.
    static Optional<Subarray> bruteForceOracle(int[] values) {
        Objects.requireNonNull(values, "values");
        Subarray best = null;

        for (int left = 0; left < values.length; left++) {
            long sum = 0L;
            for (int right = left + 1;
                    right <= values.length; right++) {
                sum += (long) values[right - 1];
                Subarray candidate =
                        new Subarray(sum, left, right);

                boolean choose;
                if (best == null) {
                    choose = true;
                } else if (candidate.sum() > best.sum()) {
                    choose = true;
                } else if (candidate.sum() < best.sum()) {
                    choose = false;
                } else if (candidate.length() < best.length()) {
                    choose = true;
                } else if (candidate.length() > best.length()) {
                    choose = false;
                } else {
                    choose = candidate.fromInclusive()
                            < best.fromInclusive();
                }

                if (choose) best = candidate;
            }
        }
        return Optional.ofNullable(best);
    }

    static String describe(String label, int[] values) {
        Optional<Subarray> answer = maximumSubarray(values);
        if (answer.isEmpty())
            return label + " empty=empty";

        Subarray result = answer.orElseThrow();
        int[] selected = Arrays.copyOfRange(
                values, result.fromInclusive(), result.toExclusive());

        return label + " sum=" + result.sum()
                + " range=[" + result.fromInclusive()
                + "," + result.toExclusive() + ")"
                + " values=" + Arrays.toString(selected);
    }

    static void require(boolean condition, String message) {
        if (!condition)
            throw new AssertionError(message);
    }

    static void randomizedOracleTests() {
        Random random = new Random(5612026L);

        for (int trial = 0; trial < 2000; trial++) {
            int n = random.nextInt(41);
            int[] values = new int[n];

            for (int i = 0; i < n; i++) {
                int choice = random.nextInt(30);
                if (choice == 0) {
                    values[i] = Integer.MIN_VALUE;
                } else if (choice == 1) {
                    values[i] = Integer.MAX_VALUE;
                } else {
                    values[i] = random.nextInt(101) - 50;
                }
            }

            int[] original = values.clone();
            Optional<Subarray> fast = maximumSubarray(values);
            Optional<Subarray> slow = bruteForceOracle(values);

            require(fast.equals(slow),
                    "Kadane differs from oracle at trial " + trial);
            require(Arrays.equals(values, original),
                    "Algorithm modified input at trial " + trial);

            if (values.length == 0) {
                require(fast.isEmpty(),
                        "Empty input must have no non-empty subarray");
            } else {
                Subarray result = fast.orElseThrow();
                require(result.fromInclusive() >= 0
                                && result.fromInclusive()
                                   < result.toExclusive()
                                && result.toExclusive() <= values.length,
                        "Invalid returned interval");

                long recomputed = 0L;
                for (int i = result.fromInclusive();
                        i < result.toExclusive(); i++)
                    recomputed += (long) values[i];
                require(recomputed == result.sum(),
                        "Returned sum does not match interval");
            }
        }
        System.out.println(
                "randomizedOracle=PASS (2000 arrays)");
    }

    public static void main(String[] args) {
        System.out.println(describe("canonical", new int[]{
                -2, 1, -3, 4, -1, 2, 1, -5, 4
        }));
        System.out.println(describe(
                "allNegative", new int[]{-8, -3, -6}));
        System.out.println(describe(
                "allZero", new int[]{0, 0, 0}));
        System.out.println(describe(
                "tie", new int[]{1, -1, 1}));
        System.out.println(describe("empty", new int[0]));
        System.out.println(describe(
                "singletonMin", new int[]{Integer.MIN_VALUE}));
        System.out.println(describe("wideSum", new int[]{
                Integer.MAX_VALUE, Integer.MAX_VALUE
        }));

        randomizedOracleTests();

        int[] original = {3, -4, 5, -1};
        int[] snapshot = original.clone();
        maximumSubarray(original);
        require(Arrays.equals(original, snapshot),
                "Input was modified");
        System.out.println("immutability=PASS");

        try {
            maximumSubarray(null);
            throw new AssertionError("Expected null rejection");
        } catch (NullPointerException expected) {
            System.out.println("invalidInput=rejected");
        }
    }
}
~~~

### Compile and Run

~~~bash
javac -encoding UTF-8 MaximumSubarraySolution.java
java MaximumSubarraySolution
~~~

### Expected Output

~~~text
canonical sum=6 range=[3,7) values=[4, -1, 2, 1]
allNegative sum=-3 range=[1,2) values=[-3]
allZero sum=0 range=[0,1) values=[0]
tie sum=1 range=[0,1) values=[1]
empty empty=empty
singletonMin sum=-2147483648 range=[0,1) values=[-2147483648]
wideSum sum=4294967294 range=[0,2) values=[2147483647, 2147483647]
randomizedOracle=PASS (2000 arrays)
immutability=PASS
invalidInput=rejected
~~~

### Output Explanation

- **canonical:** slice `[3,7)` holds `[4,−1,2,1]`, sum 6.
- **allNegative:** no empty slice permitted; largest element −3 is the answer.
- **allZero:** every slice sums to 0, so shortest and leftmost `[0,1)` wins.
- **tie:** two singletons at index 0 and index 2 both sum to 1; index 0 wins.
- **empty:** no non-empty slice exists, returns `Optional.empty`.
- **singletonMin:** `long` represents `Integer.MIN_VALUE` exactly.
- **wideSum:** two `Integer.MAX_VALUE` elements summed in `long`, totaling 4,294,967,294.
- **randomizedOracle:** 2,000 small arrays including empty, duplicates, negative/positive values, and `int` extremes; Kadane matches the brute-force oracle on both sum and range.
- **immutability:** input stays unchanged after invocation.
- **invalidInput:** `null` rejected per contract.

## 14. Correctness and Performance Are Separate Checks

A program can pass all test runs yet miss its time budget. Conversely, a blazing-fast program can still fail on boundary inputs.

**Correctness validation** verifies adherence to the specification, valid slice bounds, sum matching elements, correct tie-breaking, unmutated input, and proper separation of empty vs. null.

**Complexity validation** checks whether code truly scans linearly without hidden nested loops or copies, per-element object allocations, repeated prefix recomputation, or overflow-prone numeric types.

**Benchmarking** measures timing in a real environment:

- Vary sizes n and input patterns (all positive, all negative, random, alternating).
- Warm up the JVM and use JMH for rigorous measurements.
- Repeat many times and report median/percentiles rather than a single sample.
- Keep seeds and inputs for reproducibility.
- Avoid console I/O inside timed sections.
- Compare algorithms on identical inputs and identical outputs.
- Record CPU/JDK/heap/GC when numbers drive engineering decisions.

Do not cite benchmarks on a few small arrays to claim an asymptotic bound. For Kadane, proving the loop executes n−1 iterations establishes O(n); benchmarking answers how fast it runs on specific hardware.

## 15. Choosing Proof Techniques by Algorithm Structure

| Algorithm pattern | Common proof technique | What to show |
| --- | --- | --- |
| Loops | Loop invariant | Initialization, maintenance, termination |
| Recursion / divide-and-conquer | Induction on size | Base case and inductive step |
| Greedy | Exchange argument / cut property | Optimal solution can be transformed to include greedy choice |
| BFS/DFS | Frontier / visit invariant | Every reachable vertex visited / depth matches rule |
| Dynamic programming | Induction on states | Recurrence covers all valid choices |
| Binary search | Candidate interval | Answer never discarded and interval shrinks |
| Minimum spanning tree | Cut/cycle property | Chosen edge belongs to some MST |
| Dijkstra | Non-decreasing distance order | Once settled, no shorter path exists through unsettled vertices |
| Hashing | Collision probability & table invariant | Keys remain findable per probe rule |

**Kadane example:** an endpoint invariant proves the recurrence; global `best` is maintained by comparing candidates.

**Binary search example:** invariant keeps answer inside `[lo,hi]`, each step shrinks the range, and termination returns the exact target position.

**Greedy example:** picking what "looks best right now" in code is not a proof. You must argue an optimal solution exists containing that choice, or can be transformed to contain it without worsening the objective.

## 16. Analyzing Recurrences and Total Cost

For recursive algorithms, derive recurrences from **actual work performed**:

`T(n)=aT(n/b)+f(n)`

when each call spawns `a` subproblems of size roughly `n/b` and does `f(n)` non-recursive work.

Merge sort example:

`T(n)=2T(n/2)+Θ(n)=Θ(n log n)`.

Binary search example:

`T(n)=T(n/2)+Θ(1)=Θ(log n)`.

Kadane needs no recursive recurrence: n−1 iterations, O(1) each, hence Θ(n).

If an outer loop runs n times and an inner loop runs i times at step i, total work is `n(n+1)/2=Θ(n²)`. If the inner loop halves problem size, work may form a geometric series `1+1/2+1/4+...<2`. Sum the actual work rather than counting visible loop depth.

### Best, Worst, and Average

State the input distribution whenever analyzing average case. Kadane's loop runs all n−1 iterations on every input, so best/worst/average **iteration counts** are all Θ(n). For early-exit algorithms, iteration count depends on input, requiring separate case analysis.

## 17. Memory Analysis Beyond Counting Variables

Distinguish input space, auxiliary space, output space, call stack, and allocation/GC pressure.

Kadane uses O(1) auxiliary space: no n-element DP array is needed. Output is three primitive fields; no subarrays are copied during execution. Brute force can also use O(1) auxiliary space using just an accumulator and best, despite O(n²) time.

Merge sort typically needs O(n) auxiliary space for merging. In-place Quicksort modifies the array in place yet uses recursion stack; worst-case stack can hit O(n) on skewed partitions.

**Never claim "O(1) space" while hiding an array copy** inside the implementation. Copying an n-element input makes the overall API use O(n) extra space even if the core loop uses O(1).

## 18. When to Use Property Testing, Fuzzing, and Benchmarking

- **Unit tests:** fixed examples for contracts and boundary cases.
- **Property-based tests:** generate many inputs and assert invariants/postconditions.
- **Differential tests:** compare two independent implementations, e.g., Kadane vs. brute force.
- **Fuzzing:** generate diverse, sometimes malformed inputs to uncover crashes and parsing bugs.
- **Metamorphic tests:** transform inputs by proven laws and check output relations.
- **Stress tests:** large inputs to observe memory and performance.
- **Benchmarks:** measure performance in controlled environments.

Each answers a different question. Fuzzing finds bugs without proving correctness; benchmarking measures speed without checking postconditions; brute-force oracles check outputs without proving O(n).

When a random array reveals a discrepancy between Kadane and the oracle, save the seed and input. Then drop half the array, drop individual elements, or shrink magnitudes to find a **minimal counterexample**. A tiny input like `[0,0]` is far easier to understand and fix than a 40-element array.

## 19. Writing a Solution So Reviewers Can Verify It

A technical write-up should contain:

**Problem:** describe inputs/outputs and assumptions.

**Approach:** one paragraph explaining the idea and why it eliminates redundant work.

**Algorithm:** clear pseudocode or execution steps.

**Correctness:** theorem and proof; avoid saying "obvious" where reasoning is needed.

**Complexity:** time/space in n and the cost model.

**Implementation:** language, version, API signature, and error handling.

**Validation:** example, boundary, oracle, random/property tests, and run commands.

**Limitations:** distribution assumptions, numeric bounds, input sizes, tie-breaking, and benchmark scope.

A reviewer should be able to say: "I understand why the algorithm is correct, why it fits within resource bounds, and how to reproduce the tests" without guessing hidden assumptions.

## 20. Mistakes That Leave a Solution Incomplete

1. Failing to define inputs, outputs, and empty cases clearly.
2. Confusing contiguous subarray with subsequence.
3. Omitting tie-breaking rules when multiple optimal answers exist.
4. Presenting an idea without concrete implementable steps.
5. Writing a recurrence without explaining what work each term represents.
6. Proving an intermediate variable without linking it to the final output.
7. Claiming "greedy is always optimal" without an exchange argument.
8. Using an average-case formula without stating the distribution.
9. Writing Big-O without stating best/worst/expected case.
10. Analyzing time while forgetting auxiliary space and call stack.
11. Failing to check accumulator overflow.
12. Initializing maximum sum to 0 when non-empty slices are required.
13. Miscounting loop iterations by forgetting the final condition check.
14. Writing code whose boundary behavior diverges from pseudocode.
15. Testing only one sample from the problem statement.
16. Reusing the same implementation to generate expected outputs.
17. Running random tests without saving seeds, making failures unreproducible.
18. Enforcing a unique parent/path even when the problem allows any optimal witness.
19. Benchmarking cold JVM or with console I/O inside the loop.
20. Drawing performance conclusions from a single measurement.
21. Copying arrays in code while claiming O(1) space.
22. Omitting JDK version or build/run commands.
23. Conflating empty and null inputs.
24. Leaving code blocks unlabeled or mismatched with stdout.
25. Leaving placeholders in a supposedly finished solution.

## 21. Exercises with Solutions

**Ex 1.** What are the four main components of a complete solution? **Answer:** specification, proof, cost analysis, and testing; the implementation must align with all of them.

**Ex 2.** Why finalize the specification before coding? **Answer:** to lock down inputs, outputs, boundaries, and semantics so code does not invent silent assumptions.

**Ex 3.** How does subarray differ from subsequence? **Answer:** subarray is contiguous; subsequence keeps order while allowed to skip intermediate elements.

**Ex 4.** For `[-2,1,-3,4,-1,2,1,-5,4]`, what is the maximum subarray sum? **Answer:** 6 from `[3,7)`, slice `[4,−1,2,1]`.

**Ex 5.** Why not initialize `best=0` when slices must be non-empty? **Answer:** all-negative arrays have negative answers; 0 would represent an invalid empty slice.

**Ex 6.** How many non-empty slices does an n-element array have? **Answer:** `n(n+1)/2`.

**Ex 7.** What is the time complexity of brute-force maximum subarray? **Answer:** Θ(n²).

**Ex 8.** What does Kadane track for each position? **Answer:** the best sum of a non-empty slice ending exactly at that position.

**Ex 9.** Recurrence for ending sum? **Answer:** `max(a[i], ending[i−1]+a[i])`.

**Ex 10.** Why is a global `best` needed? **Answer:** the optimal slice can end at any position.

**Ex 11.** For shorter-slice tie-breaking, why use `extended<=a[i]`? **Answer:** on a tie, the singleton slice has the same sum and is shorter.

**Ex 12.** For `[-8,-3,-6]`, what is the answer? **Answer:** −3, slice `[1,2)`.

**Ex 13.** For `[0,0,0]`, which slice wins tie-breaking? **Answer:** `[0,1)`, sum 0.

**Ex 14.** For `[1,−1,1]`, which slice wins leftmost tie-breaking? **Answer:** `[0,1)`.

**Ex 15.** Does Kadane require sorting the array? **Answer:** no.

**Ex 16.** How many loop iterations does Kadane run after initialization? **Answer:** n−1 when n≥1.

**Ex 17.** Best/worst iteration counts of this Kadane implementation? **Answer:** both Θ(n), since it always scans the whole array.

**Ex 18.** Auxiliary space of Kadane? **Answer:** O(1).

**Ex 19.** Why use `long` for `int[]`? **Answer:** summing multiple `int` elements can overflow `int`.

**Ex 20.** What is the sum of two `Integer.MAX_VALUE`s? **Answer:** 4,294,967,294.

**Ex 21.** How should the maximum-subarray oracle work? **Answer:** try every slice in O(n²), accumulating sums incrementally.

**Ex 22.** Why must the oracle be independent? **Answer:** avoids sharing the same logic bugs with the fast implementation.

**Ex 23.** What harm can a buggy oracle do? **Answer:** report false failures or share the same bug so defects slip through.

**Ex 24.** Do randomized tests prove correctness for all inputs? **Answer:** no; they complement proofs and uncover counterexamples.

**Ex 25.** Which property verifies the returned slice? **Answer:** `0<=l<r<=n` and the recomputed sum equals `sum`.

**Ex 26.** Why test all-negative arrays? **Answer:** catches wrong initialization and empty-slice handling.

**Ex 27.** Why test all-zero arrays? **Answer:** catches tie-breaking and empty/overlong slice bugs.

**Ex 28.** How do you verify input is unmutated? **Answer:** clone before the call and compare afterward.

**Ex 29.** Does null differ from empty? **Answer:** null violates the contract; empty is valid input with no slice.

**Ex 30.** Does a best-case input make Kadane exit early? **Answer:** no, this implementation scans the full array.

**Ex 31.** Which two cases prove `current` correct? **Answer:** a slice containing only `a[i]` or extending a slice ending at `i−1`.

**Ex 32.** Which two groups are compared to prove global `best`? **Answer:** slices ending before i and slices ending at i.

**Ex 33.** If code copies the entire input, what is overall space? **Answer:** O(n), even if core Kadane uses O(1).

**Ex 34.** Does a benchmark replace an O(n) proof? **Answer:** no.

**Ex 35.** What does JMH address? **Answer:** supports JVM benchmarking with warm-up, JIT handling, and avoiding common measurement pitfalls.

**Ex 36.** When is a recurrence needed? **Answer:** when an algorithm is recursive/divide-and-conquer or has size-dependent dependencies.

**Ex 37.** Merge sort recurrence? **Answer:** `2T(n/2)+Θ(n)=Θ(n log n)`.

**Ex 38.** Binary search recurrence? **Answer:** `T(n/2)+Θ(1)=Θ(log n)`.

**Ex 39.** Does auxiliary space include input? **Answer:** typically no; state the convention explicitly and separate input/output/stack.

**Ex 40.** Can a solution be correct yet slow? **Answer:** yes; correctness and complexity/performance are distinct criteria.

**Ex 41.** Can a solution be fast yet wrong? **Answer:** yes; benchmarks do not prove correctness.

**Ex 42.** If multiple optimal answers exist, what is needed? **Answer:** define a tie-breaking rule or accept any valid optimal answer.

**Ex 43.** When a random test fails, what should be saved? **Answer:** seed, input, configuration, and failure details for reproduction.

**Ex 44.** When is metamorphic testing useful? **Answer:** when input transformations have a proved output relationship.

**Ex 45.** Can maximum-subarray brute force run on huge n? **Answer:** typically no, because it is O(n²); use it as an oracle for small n.

**Ex 46.** Why must reports state assumptions? **Answer:** so reviewers know the exact scope where proofs and metrics apply.

## 22. Pre-Submission Solution Checklist

1. Restated input/output in precise terms?
2. Recorded size limits and value domains?
3. Defined empty, null, duplicates, and tie-breaking?
4. Distinguished subarray, subsequence, or similar concepts?
5. Built a simple baseline/oracle?
6. Identified what repeated work the optimization eliminates?
7. Does pseudocode cover all branches and edge cases?
8. Does the invariant/induction proof cover base case and maintenance step?
9. Does the proof conclusion connect directly to the returned output?
10. Proved loop/recursion termination?
11. Does time analysis count actual iterations/operations?
12. Distinguished best/worst/average/expected where applicable?
13. Stated input distribution if analyzing average case?
14. Analyzed auxiliary space, stack depth, and copies?
15. Are numeric types wide enough without overflow?
16. Does code preserve exact tie-breaking and empty semantics?
17. Kept input safe from unintended mutation?
18. Built an independent oracle for small inputs?
19. Tested examples, boundaries, duplicates, extremes, and adversarial cases?
20. Used reproducible random tests with a fixed seed?
21. Verified properties/postconditions directly?
22. Separated correctness tests from benchmarks?
23. Measured performance under proper JVM benchmark conditions?
24. Included complete compile/run commands?
25. Is expected output exactly reproducible?
26. Documented test and benchmark limitations?

**Conclusion:** A complete solution forms a closed chain of reasoning: **specification defines what to compute; algorithm turns specification into steps; proof guarantees those steps are right; cost analysis establishes scalability; implementation honors the contract; independent testing catches translation bugs from theory to code**. For maximum subarray, Kadane achieves Θ(n) time and O(1) space by tracking only the best slice ending at the current position and the global optimum. Invariant proofs, a brute-force oracle, tie/negative/empty/overflow tests, and proper benchmarking make the solution verifiable and reproducible.
