# Roadmap from a Direct Solution to Choosing the Right Approach

An algorithmic problem often has multiple correct solutions. The goal is not always to jump straight to the solution with the smallest Big-O complexity, but to move from an easily verifiable solution to one that is **true to the specification, fast enough within limits, acceptable in memory, and maintainable**. This is a decision-making roadmap applicable to searching, array processing, strings, graphs, dynamic programming, and many other problem families.

## 1. Read the Problem Before Choosing an Algorithm

Restate the problem in four parts:

1. **Input:** Data types, size `n`, value domain, whether data can be empty/duplicated/negative, whether it is sorted.
2. **Output:** Must it return existence, one solution or all solutions, a value or an index, an exact or approximate result?
3. **Constraints:** Time limit, memory limit, whether mutating the input is allowed, how many queries `q`, static data or continuous updates.
4. **Correctness condition:** Statements that must hold for **every** valid input, including edge cases; never infer unstated conditions (e.g., "usually sorted ascending").

Example: "Given an integer array and `target`, determine whether there are **two elements at two distinct positions** summing to `target`." The phrase "two distinct positions" dictates that a single `3` does not form a pair summing to `6`, whereas two elements `3, 3` do. If the problem asks for **original indices**, sorting in place can destroy the required information.

When outputs or preconditions change, the appropriate algorithm can change too. Choose techniques only after clarifying these details.

## 2. Start with a Direct Solution (Baseline)

A direct solution typically mirrors the problem definition: try valid candidates/possibilities, test the condition, and return the result. For the two-sum problem, check every pair of indices `i < j`.

Benefits of a baseline:

- **Easy to prove correct:** If a valid pair exists, the loops will inspect it; if `true` is returned, the inspected pair genuinely has two distinct indices.
- **Clear cost benchmark:** Two nested loops inspect at most `n(n−1)/2` pairs: `O(n²)` time, `O(1)` auxiliary space.
- **Reference oracle:** On small inputs, baseline outputs can validate optimized solutions via automated tests.

A baseline does not mean "wrong" or "throwaway." If `n` is small, query count is tiny, or memory is tight, `O(n²)` is sometimes the most sensible choice. Conversely, at `n = 100,000`, checking nearly five billion pairs in the worst case signals the need for another approach.

Do not optimize before identifying the **bottleneck**. Ask: what lookup is the program repeating, what quantity is it recomputing, which states does it revisit, and what property of the data is going unused?

## 3. From Bottleneck to Technique Family

| Clue in the Problem | Often Useful Candidate | Conditions and Pitfalls to Check |
| --- | --- | --- |
| Look up a value in a sorted collection, or find a monotonic threshold | Binary search | Data/predicate must have order or monotonicity; never apply blindly to unsorted arrays |
| Many checks asking "have we seen this value?" | `HashSet` / `HashMap` | Trades memory for time; average time depends on hash quality and key distribution |
| Two ends of a sorted sequence can move toward each other | Two pointers | Must justify that moving a pointer never discards a valid solution |
| Examining a contiguous segment whose bounds move monotonically | Sliding window | Condition must allow safe window shrinking/expanding; for subarray sums with negative numbers, rules relying on monotonic sums usually fail |
| Asking for range sums or subarrays with a given prefix difference | Prefix sum, sometimes paired with a hash map | Distinguish fixed range sums from subarray counting; guard against overflow when accumulating |
| Overlapping subproblems with optimal substructure | Dynamic programming / memoization | Define exact state, transitions, base cases, and evaluation order |
| Visiting vertices/edges, exploring connectivity | DFS/BFS | BFS finds fewest-edge paths in unweighted graphs; DFS does not guarantee shortest paths |
| Weighted shortest paths | Dijkstra for non-negative weights; Bellman–Ford where negative edges apply | Do not run standard Dijkstra with negative edges without extra guarantees; watch for negative cycles |
| Making local choices for a global optimum | Greedy | Must prove the greedy choice is safe; e.g., coins `{1, 3, 4}` for `6`: `4+1+1` uses 3 coins while `3+3` uses 2 |
| Large choice space with early branch elimination | Backtracking, branch-and-bound | Worst-case complexity can still grow exponentially; assess `n` limits and pruning effectiveness |

This is a **suggestion map**, not keyword-to-algorithm matching. Seeing "contiguous subarray" alone is not enough to pick sliding window: on `[4, -1]` with target sum `3`, a rule like "drop the left element when sum exceeds target" (valid in some non-negative problems) drops `4` before seeing `-1` and misses the valid subarray. With negative numbers, prefix sum plus a hash map is usually worth considering for subarray-sum problems.

## 4. Running Example: Two Elements Summing to Target

**Fixed specification:** Input is `int[] values` (may be empty, negative, or contain duplicates) and `int target`; output is `boolean`. The two elements must be at two distinct indices. Do not mutate the input array.

### Approach A — Check Every Pair

Loop `i` from start to end; for each `i`, loop `j = i + 1` onward. This is the simple correctness reference requiring no extra data structures.

### Approach B — Sort a Copy, Then Two Pointers

Copy the array, sort ascending, place `left` at the start and `right` at the end. If the sum is too small, increment `left`; if too large, decrement `right`.

Exclusion argument: when `a[left] + a[right] < target`, pairing `left` with any index from `left+1` to `right` cannot reach `target` (since `right` holds the largest remaining value), so discarding `left` is safe. The case where the sum exceeds `target` is symmetric. The condition `left < right` prevents reusing the same index twice.

Cost includes sorting (typically `O(n log n)`), scanning `O(n)`, and `O(n)` space for the copy. If **the input is already guaranteed sorted** and no copy is needed, the two-pointer pass alone takes `O(n)` time and `O(1)` auxiliary space.

### Approach C — Complement Lookup with `HashSet`

For each `value`, check whether `target - value` is already in the set of **previously visited** elements; insert `value` only after checking. Thus any found complement strictly comes from an earlier index, never reusing the current element. A pair `3, 3` is still detected upon reaching the second `3`.

Average time is `O(n)`, space `O(n)`. Hash structure timing is expected/average, not an absolute `O(1)` guarantee on every operation. This is a strong choice for unsorted arrays when sufficient memory is available.

### Standalone Java 17+ Program

Save file **`AlgorithmChoiceDemo.java`**:

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

public class AlgorithmChoiceDemo {
    static boolean direct(int[] values, int target) {
        for (int i = 0; i < values.length; i++) {
            for (int j = i + 1; j < values.length; j++) {
                if ((long) values[i] + values[j] == target) {
                    return true;
                }
            }
        }
        return false;
    }

    static boolean sortedTwoPointers(int[] values, int target) {
        int[] sorted = values.clone(); // Keep input unmodified.
        Arrays.sort(sorted);
        int left = 0;
        int right = sorted.length - 1;

        while (left < right) {
            long sum = (long) sorted[left] + sorted[right];
            if (sum == target) {
                return true;
            }
            if (sum < target) {
                left++;
            } else {
                right--;
            }
        }
        return false;
    }

    static boolean seenSet(int[] values, int target) {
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

    public static void main(String[] args) {
        int[] sample = {7, 2, 11, 3, 8};
        int target = 10;

        System.out.println("Direct: " + direct(sample, target));
        System.out.println("Sort + two pointers: " + sortedTwoPointers(sample, target));
        System.out.println("HashSet: " + seenSet(sample, target));
        System.out.println("Original: " + Arrays.toString(sample));
        System.out.println("Duplicates: " + seenSet(new int[]{3, 3}, 6));
        System.out.println("Single element: " + seenSet(new int[]{3}, 6));
        System.out.println("No solution: " + seenSet(new int[]{1, 2, 3}, 100));
        System.out.println("Overflow guard: "
                + direct(new int[]{Integer.MAX_VALUE, Integer.MAX_VALUE}, -2));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 AlgorithmChoiceDemo.java
java AlgorithmChoiceDemo
```

Stdout:

```text
Direct: true
Sort + two pointers: true
HashSet: true
Original: [7, 2, 11, 3, 8]
Duplicates: true
Single element: false
No solution: false
Overflow guard: false
```

**Why cast to `long`?** Adding two large `int` values in `int` arithmetic can overflow and accidentally equal a wrong `target`. The expression `(long) values[i] + values[j]` performs 64-bit addition. In `seenSet`, `(long) target - value` and `Set<Long>` keep complement lookup numerically consistent. The "Overflow guard" line rightly returns `false` because the mathematical sum of two `Integer.MAX_VALUE`s is not `-2`.

### Comparing Under the Same Specification

| Solution | Time | Auxiliary Space | Strengths | Conditions/Costs |
| --- | --- | --- | --- | --- |
| Check every pair | `O(n²)` | `O(1)` | Simple, serves as test oracle | Slow for large `n` |
| Copy + sort + two pointers | Usually `O(n log n)` | `O(n)` for copy | No hash table needed; leverages order | Sorting step; if original indices needed, must pair with indices |
| Complement `HashSet` | `O(n)` average | `O(n)` | Single pass, unsorted input allowed | Needs set memory, depends on hashing behavior |
| Two pointers on **already sorted** input | `O(n)` | `O(1)` | Low memory and fast | Applies only when sorted precondition is guaranteed |

If the problem asks to **return indices**, you can use a `HashMap` mapping value → seen index. Never return indices of a sorted array in place of original indices. If **all** pairs are requested (especially with many duplicates), complexity also depends on output size; clarify whether "value pairs" or "index pairs" are meant.

## 5. How to Choose a Solution Under Real Constraints

Evaluate candidates in order:

1. **Correctness and preconditions:** Is there a proof/invariant? Do negative values, duplicates, empty inputs, overflow, or unsorted data break assumptions?
2. **Complexity at scale:** Compare relative operation counts at maximum input size, not just on one nice sample. At `n = 100,000`, `n²` dwarfs `n log n`; for tiny `n`, building a data structure may not pay off.
3. **Memory and data mutability:** `HashSet` uses extra memory, in-place sorting alters order, sorting a copy preserves input while costing RAM.
4. **Query and update counts:** One search differs from thousands of lookups on the same static set. Building an index once can save total time. If data changes constantly, include update costs too.
5. **Maintainability and reliability:** Among approaches meeting all limits, prefer the one with clear reasoning, tests, and readable code. Lower asymptotic complexity does not guarantee faster runtime on every small input.

Decision example for two-sum: small `n` and single check → pairwise scan may suffice; already sorted → two pointers; unsorted, large `n`, enough RAM → `HashSet`; immutable input and choosing sort → must use a copy. This is **constraint-driven selection**, not a fixed ranking of algorithms.

## 6. How to Verify the Optimization Process

A repeatable practical workflow:

1. **Establish a correct baseline.** Write or describe the direct algorithm, state its invariant, and compute `O(...)`.
2. **Pinpoint repeated work.** For instance, each element re-scans the entire remainder for its complement.
3. **Propose a concrete improvement.** `HashSet` caches seen values to replace repeated scans; or sorting leverages order to prune search space.
4. **Prove equivalence.** `HashSet` only inspects earlier elements; two pointers only discard pairs guaranteed not to hit the target.
5. **Cross-check against baseline on small cases.** Test empty arrays, single element, two equal elements, negative numbers, large numbers, no solution, multiple solutions; if possible, fuzz small random inputs and compare outputs of both methods.
6. **Evaluate on realistic data.** Measure time and memory at realistic sizes, distributions, and query volumes. Avoid drawing conclusions from a single measurement skewed by JVM JIT/GC.

In the sample program, all three methods share the exact `boolean` contract, enabling direct output comparison. Matching on a few tests **does not replace a correctness proof**; tests help catch counterexamples to faulty assumptions.

## 7. Common Mistakes

- **Forcing a technique name onto the problem:** "Search" does not automatically mean binary search; "contiguous subarray" does not automatically mean sliding window.
- **Overlooking required output details:** Sorting an array for two-sum works for a boolean return, yet fails if original indices must be preserved.
- **Treating Big-O as real runtime:** `O(n)` with hash tables carries allocation costs and key-distribution sensitivity; `O(n log n)` may fit better under certain RAM limits.
- **Forgetting tricky inputs:** Duplicates, negatives, empty input, single element, values near `int` limits, infeasible cases.
- **Optimizing at the expense of correctness:** Moving pointers or greedy choices must rest on exclusion/correctness proofs, never guesswork from a couple of examples.
- **Measuring single runs while forgetting preprocessing:** For `q` queries on static data, include index construction + all queries; with heavy updates, include index maintenance costs.

## 8. Self-Practice Exercises to Build Selection Reflexes

1. Two-sum with a single query, `n = 30`, very tight RAM limit. Why is the direct scan still a strong candidate?
2. Same problem, `n = 1,000,000`, array already sorted ascending, boolean output only. Choose two pointers or `HashSet`? Explain via preconditions and memory.
3. If the problem changes to "return the two original indices," what must change in the sort-based or hash-based solution?
4. If the problem changes to "is there a contiguous subarray summing to `k`" with possibly negative elements, try breaking a sliding window based on "shrink when sum is too large." Then consider prefix sums.
5. Weighted shortest paths: why must you ask whether negative edges exist before choosing Dijkstra?

**Completion Criteria:** Given a new problem, you can clearly state inputs/outputs/constraints, provide a correct baseline, identify the bottleneck, pick a technique family based on data properties, prove no solutions are missed, compare time–space–update costs, and test edge cases. Only with full justification do you conclude which solution **best fits the specific problem**.
