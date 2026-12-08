# Proving Completeness and Avoiding Duplicate Results

When a problem asks to **enumerate solutions**, a program that outputs many valid results can still be **wrong**: it might omit a solution or print the same solution multiple times. For combinatorics, recurrences, graph traversal, and option generation, we must simultaneously prove **soundness, completeness, uniqueness, and termination**. Deduplication is safe only when we clearly know what makes *two solutions the same* according to the specification.

## 1. Four Obligations of an Enumeration Algorithm

Let `S` be the set of all valid solutions **distinct according to the problem statement**; let `R` be the list of results emitted by the algorithm (a list may contain duplicates).

1. **Soundness:** Every result `r∈R` is a valid solution in `S`. Never emit an invalid result.
2. **Completeness:** For **every** `s∈S`, the algorithm emits at least one result representing `s`. Never omit a solution.
3. **Uniqueness (no duplicates):** Each distinct solution in `S` is emitted **exactly once**. A list such as `[(1,2),(1,2)]` may be sound and complete if `S={(1,2)}`, yet it is not unique.
4. **Termination:** Loops or recursive calls reach a finite stopping state. If a branch runs infinitely before reaching another solution, practical completeness is not guaranteed.

Proving **soundness + completeness** may only show that the **set** of results is right. We must also prove **no duplicates** because the algorithm emits a **list**, where multiplicity matters.

### "Duplicate" by Index, Value, or Order?

Consider the array `[1,1,2]` at positions `0,1,2` and the requirement that the sum equals `3`:

| Meaning of a solution | Distinct solutions | Count |
| --- | --- | --- |
| **Index pair** `(i,j)`, `i<j` | `(0,2)`, `(1,2)` | 2 |
| **Unordered value pair** | Only `(1,2)` | 1 |
| **Ordered position pair** `(i,j)`, `i≠j` | `(0,2),(2,0),(1,2),(2,1)` | 4 |

Using a `Set` to merge two pairs with the same values is right in the second row, yet **loses solutions** in the first row. Therefore we must define the equivalence relation `x~y` (when two representations count as the same solution) **before** deciding how to deduplicate.

Questions to answer: does order matter; how many times may each position be used; do two positions holding equal values create two separate solutions; is the output a set of values, an ordered sequence, a list of indices, or a path? For example, the **combinations** `[1,2]` and `[2,1]` are considered one, whereas **permutations** may consider them two.

## 2. Choosing a Canonical Representation

A canonical representation gives each mathematical object a unique "name":

- Unordered index pair: require `i<j`.
- Unordered value pair: write `(min(x,y),max(x,y))`.
- Combination: chosen positions strictly increase; printed value sequence is in nondecreasing order after sorting the input.
- Path: represent by the **entire sequence of vertices/edges** if the path itself is the solution. Two different paths do not become one merely because they share the same destination.

Defining a canonical representation **does not automatically guarantee completeness**. It merely paves the way to prove each solution has one canonical generation path and no two canonical paths emit the same result.

Two common approaches exist:

1. **Prevent duplicates during generation:** Enforce index ordering constraints, or pick one representative per group of duplicate values at the same recursion level. Reduces useless branches, yet requires proving no solutions are dropped.
2. **Generate then deduplicate:** Canonicalize results and store them in a `Set`. Often easy to use as a verification baseline, yet still spends time generating duplicate branches and memory holding results; the key type must have appropriate equality semantics.

Do not apply the same strategy to every problem when the definition of a solution differs.

## 3. Loop Proof: All Index Pairs `i<j`

The space of index pairs is `{(i,j) | 0≤i<j<n}`. The direct enumeration is:

```java
// Illustrative traversal structure; n and isValid are defined by the problem.
for (int i = 0; i < n; i++) {
    for (int j = i + 1; j < n; j++) {
        if (isValid(i, j)) {
            // Emit index pair (i, j).
        }
    }
}
```

**Soundness:** Emits only when `isValid` is true; the inner loop condition guarantees two distinct positions with `i<j`.

**Completeness:** Take an **arbitrary valid pair** `(p,q)` with `p<q`. The outer loop passes through `i=p`; during that iteration, the inner loop passes through `j=q`. Thus `(p,q)` is guaranteed to be checked and emitted.

**No duplicates by index:** Each iteration corresponds to a unique pair `(i,j)`. Two distinct iterations cannot share the same index tuple. The reversed pair `(j,i)` is not generated because it violates `i<j`.

**Termination:** Integer variables `i,j` increase within finite bounds; a full traversal performs `n(n−1)/2=Θ(n²)` checks, with `O(1)` auxiliary traversal memory if printed incrementally.

This is **not** a proof of deduplication **by value**. For `[1,1,2]`, the two index pairs `(0,2)` and `(1,2)` are distinct yet both yield the value pair `(1,2)`. When unique value pairs are required, an additional merging/skipping rule is needed.

On the other hand, if the problem requires outputting **all index pairs** regardless of value, the output has `Θ(n²)` pairs, so writing the output alone takes `Ω(n²)` time. No algorithm can print that entire output in `O(n)`.

## 4. General Proof Template: One Solution, One Generation Path

To prove a solution generator, think of a mapping from **execution paths reaching an emit statement** to **emitted solutions**.

**Soundness:** Identify an invariant maintained after each step. For example, "currently chosen indices strictly increase," "current path does not repeat vertices," "running sum equals the sum of actually chosen values." At `emit`, the invariant together with the stopping condition must imply all solution constraints.

**Completeness:** Take an **arbitrary** valid solution `s`. Construct a specific choice path guiding the algorithm to `s`: at each step take the next element in the canonical representation of `s`. Prove that branching conditions do not block this path. If the algorithm discards candidate regions, prove **no unemitted solutions remain** in the discarded region. For recursion trees, one can argue by induction on the number of remaining choices.

**No duplicates:** Suppose two different execution paths emit the same solution. Find the **first depth/iteration** where they make different choices, then prove the canonical rule allows only one of the two representative choices. That is, two solution-emitting paths cannot collide under the problem's equivalence definition.

**Termination:** Identify a finite strictly decreasing quantity (remaining elements to pick, two-pointer interval size, unvisited positions...) or an index increasing within a finite range.

Saying "all cases were tested" cannot replace the completeness step: you must show exactly **where each arbitrary solution appears**.

## 5. Example A: Enumerate Each **Value** Pair Summing to Target Exactly Once

**Specification:** non-null `int[] input`, possibly empty, negative, or containing duplicates; `int target`. Print each value pair `(x,y)` with `x≤y` such that two **distinct** positions hold values `x,y` with mathematical sum `x+y=target`. Do not modify input.

Reference baseline: traverse all `i<j`; if the sum matches, canonicalize `(min,max)` and insert into `Set<Pair>`. The baseline takes `Θ(n²)` checks yet is transparent regarding completeness.

Faster approach when only **value pairs** are needed: copy the array, sort ascending; set `left=0`, `right=n−1`; inspect `sum=(long)a[left]+a[right]`.

| Condition | Update | Why it is safe |
| --- | --- | --- |
| `sum<target` | `left++` | Since the array is ascending, for any `j` between `left` and `right`, `a[left]+a[j]≤sum<target`. No solution uses the left-end value in the remaining segment |
| `sum>target` | `right--` | For any `i` in the remaining segment, `a[i]+a[right]≥sum>target`. No solution uses the right-end value in the remaining segment |
| `sum==target` | Emit `(x,y)=(a[left],a[right])`; skip all copies of `x` from the left and `y` from the right | With `x` fixed, only `y=target−x` achieves the right sum. Any copies of `x` or `y` only recreate the same **value pair** already emitted |

**Completeness proof:** Take an unemitted valid value pair `(x,y)`. At a step with too small a sum, the discarded left-end value cannot pair with any remaining value to reach target; hence `(x,y)` cannot be lost. A step with too large a sum behaves symmetrically for the right-end value. At a step with exact sum, any pair using `x` or `y` and reaching target must have the same value pair `(x,y)` just emitted, so skipping duplicates only removes duplicate representations. Thus an unemitted solution can never vanish via these steps. The interval keeps shrinking, so every solution is eventually emitted or does not exist.

**Soundness proof:** Emits only when the sum matches; `left<right` ensures two distinct **positions**. Because the array is sorted ascending, pairs always satisfy `x≤y`. When `x=y`, there must still be at least two copies at two positions for the loop to permit emission.

**Uniqueness proof:** After emitting `(x,y)`, all copies of `x` on the left are skipped. Thereafter the left-end value can never be `x` again. Since the partner of each `x` is uniquely `target−x`, the value pair `(x,y)` can never appear again.

**Termination:** Each iteration increases `left` or decreases `right` by at least one, shrinking `right-left` until `left≥right`.

Complexity includes copying `O(n)`, sorting `T_sort(n)` (typically `O(n log n)`), two-pointer phase `O(n)`, and storing `k` results `O(k)`. The copy uses `O(n)` memory while preserving input. If **original indices** are needed instead of **values**, this method must change to retain index information; deduplicating by value **violates the specification** if distinct index pairs all count as solutions.

**Overflow:** Two `int` values can overflow when added before comparing to target. Cast one operand to `long` before addition to evaluate the exact mathematical sum. Computing the complement `target−x` can also overflow if done in `int`.

## 6. Example B: Backtracking Combinations with Duplicate Elements

Given `[1,1,2]` and `k=2`. The problem asks for all unordered **value** combinations, yet allows using two copies of `1` because they occupy **two positions**:

```text
[1, 1]
[1, 2]
```

Do not print `[1,2]` twice, yet also do not drop `[1,1]`.

Rule: sort the array; recurse with `start` as the smallest index allowed next; inside the loop of **one call** from `i=start`, skip `a[i]` if `i>start && a[i]==a[i-1]`; after choosing at `i`, recurse with `start=i+1`. **Skip duplicates at the same depth**, not copies across the whole tree.

Specifically, at the first depth `start=0`, only the branch starting with `1` at index 0 is chosen; the branch picking `1` at index 1 would duplicate the representative. Yet inside the branch that already picked index 0, the next step has `start=1` and is allowed to pick `1` at index 1: thus `[1,1]` is not lost.

**Soundness:** Chosen indices strictly increase, so no position is used twice; emits only when `k` elements are chosen. Because input is sorted ascending, output value sequences are nondecreasing.

**Completeness:** Take an arbitrary valid value combination, written in nondecreasing order. At the first depth, pick the **first still-available copy** of the needed value. Choosing the earliest copy leaves at least as many remaining positions as any later copy, so the entire tail of the combination can still be constructed. Repeating at the next depth reaches that combination. The skip condition only discards later copies at the **same depth**, never this canonical path.

**No duplicates:** Suppose two distinct recursive paths emit the same value sequence. At the first depth where they differ, they pick different indices, yet the chosen values must be equal since the outputs match. The same-depth skip rule allows **only one** representative index per value — a contradiction. Thus each combination is emitted exactly once.

**Termination:** Each subcall increases `start` and decreases the number of remaining elements needed, so recursion is finite. `k=0` has exactly **one empty combination** `[]`; `k>n` has no combinations.

The worst case (all distinct values) has `C(n,k)` combinations. Copying each `k`-element solution alone takes `Ω(k·C(n,k))` time; if all results are stored, output memory is of the same order. No "optimization" can beat the lower bound of producing that very output.

**Typical mistake:** Changing the condition to `i>0 && a[i]==a[i-1]` forbids picking copies at deeper depths, losing `[1,1]`. Conversely, failing to skip at the same depth prints the same combination from multiple positions holding equal values.

## 7. Complete Java 17+ Program

The program includes the unique value-pair generator, unique combination generator, and an all-pairs baseline for verification. The code uses `record Pair`, which has **field-value** equality semantics suitable for `HashSet`. Save as **UniqueEnumerationDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class UniqueEnumerationDemo {
    // Pair in canonical form low <= high.
    record Pair(int low, int high) {
        @Override
        public String toString() {
            return "(" + low + ", " + high + ")";
        }
    }

    static List<Pair> uniqueValuePairs(int[] input, int target) {
        int[] a = input.clone(); // Do not mutate input.
        Arrays.sort(a);
        List<Pair> answer = new ArrayList<>();
        int left = 0;
        int right = a.length - 1;

        while (left < right) {
            long sum = (long) a[left] + a[right];
            if (sum < target) {
                left++;
            } else if (sum > target) {
                right--;
            } else {
                int x = a[left];
                int y = a[right];
                answer.add(new Pair(x, y));

                // Skip all copies of the emitted value pair.
                while (left < right && a[left] == x) {
                    left++;
                }
                while (left < right && a[right] == y) {
                    right--;
                }
            }
        }
        return answer;
    }

    static List<List<Integer>> uniqueCombinations(int[] input, int k) {
        if (k < 0) {
            throw new IllegalArgumentException("k must be nonnegative");
        }
        int[] a = input.clone();
        Arrays.sort(a);
        List<List<Integer>> answer = new ArrayList<>();
        choose(a, 0, k, new ArrayList<>(), answer);
        return answer;
    }

    private static void choose(int[] a, int start, int missing,
                               List<Integer> path,
                               List<List<Integer>> answer) {
        if (missing == 0) {
            answer.add(new ArrayList<>(path));
            return;
        }
        // Leave enough positions for the remaining elements to choose.
        for (int i = start; i <= a.length - missing; i++) {
            if (i > start && a[i] == a[i - 1]) {
                continue; // Only skip duplicates at the same depth.
            }
            path.add(a[i]);
            choose(a, i + 1, missing - 1, path, answer);
            path.remove(path.size() - 1); // Backtrack.
        }
    }

    // Oracle: try all index pairs, canonicalize, and merge by value.
    static List<Pair> bruteOracle(int[] a, int target) {
        Set<Pair> found = new HashSet<>();
        for (int i = 0; i < a.length; i++) {
            for (int j = i + 1; j < a.length; j++) {
                if ((long) a[i] + a[j] == target) {
                    found.add(new Pair(Math.min(a[i], a[j]),
                                       Math.max(a[i], a[j])));
                }
            }
        }
        List<Pair> answer = new ArrayList<>(found);
        answer.sort(Comparator.comparingInt(Pair::low)
                              .thenComparingInt(Pair::high));
        return answer;
    }

    // All arrays of length 0..5 from values {-2,-1,0,1,2}
    // and target in [-4,4]: 35_154 total cases.
    static void checkSmallCases() {
        int variations = 1;
        for (int n = 0; n <= 5; n++) {
            for (int encoded = 0; encoded < variations; encoded++) {
                int[] a = new int[n];
                int code = encoded;
                for (int i = 0; i < n; i++) {
                    a[i] = code % 5 - 2;
                    code /= 5;
                }
                for (int target = -4; target <= 4; target++) {
                    List<Pair> expected = bruteOracle(a, target);
                    List<Pair> actual = uniqueValuePairs(a, target);
                    if (!expected.equals(actual)) {
                        throw new AssertionError(
                            Arrays.toString(a) + ", target=" + target);
                    }
                }
            }
            variations *= 5;
        }
    }

    public static void main(String[] args) {
        System.out.println("Value pairs: "
            + uniqueValuePairs(
                new int[]{-2, 5, 5, 0, 3, 1, 2, -2, 0, 3, 1}, 3));
        System.out.println("Repeated value: "
            + uniqueValuePairs(new int[]{2, 2, 2}, 4));
        System.out.println("Single position: "
            + uniqueValuePairs(new int[]{2}, 4));
        System.out.println("Unique 2-combinations: "
            + uniqueCombinations(new int[]{1, 1, 2}, 2));
        System.out.println("Choose zero: "
            + uniqueCombinations(new int[]{1, 1, 2}, 0));
        System.out.println("Overflow guard: "
            + uniqueValuePairs(
                new int[]{Integer.MAX_VALUE, Integer.MAX_VALUE}, -2));

        checkSmallCases();
        System.out.println("Small exhaustive check: OK (35154 cases)");
    }
}
```

Using JDK 17 or later:

```bash
javac -encoding UTF-8 UniqueEnumerationDemo.java
java UniqueEnumerationDemo
```

Stdout:

```text
Value pairs: [(-2, 5), (0, 3), (1, 2)]
Repeated value: [(2, 2)]
Single position: []
Unique 2-combinations: [[1, 1], [1, 2]]
Choose zero: [[]]
Overflow guard: []
Small exhaustive check: OK (35154 cases)
```

**Output interpretation:**

- The three value pairs in the first example each appear **once** even though each value may occur at multiple positions.
- Array `[2,2,2]` produces exactly one pair `(2,2)`, because **at least two positions** exist; array `[2]` cannot form the same pair.
- Combination `[1,1]` is kept thanks to *same-depth* skipping; `[1,2]` is not repeated.
- `k=0` yields a list containing one empty combination `[[]]`. This differs from an empty solution list `[]`.
- Two `Integer.MAX_VALUE` values have a very large mathematical sum, not `-2`; `long` arithmetic prevents wrong results from `int` overflow.
- The number of input cases in the cross-check is `(1+5+25+125+625+3125)×9=35,154`. Tests can uncover counterexamples, yet **do not replace** a proof for all inputs.

**Java note:** `HashSet<Pair>` operates on the `low, high` fields because `record` automatically provides `equals` and `hashCode`. `HashSet<int[]>` compares arrays by reference by default, so do not use it to deduplicate arrays with identical contents without wrapping them in a content-comparing type.

## 8. Safe Pruning Differs from Deduplication

In backtracking, a branch can be discarded because:

- **No solution is possible:** For instance, needing to pick `r` more elements when fewer than `r` positions remain — exploring that branch is fruitless. That is why the bound `i <= a.length - missing` appears in the program.
- **It only creates solutions already represented:** For instance, picking the second copy of value `1` at the **same depth** in the value-combination generation tree.
- **It cannot improve the optimal solution:** Valid only if the problem asks for the best solution and a bound proves the branch cannot beat the current best. If the problem asks for **all solutions**, you must not discard a valid solution just because it is "suboptimal."

A pruning condition must be backed by a definite statement: "Every extension of this state is invalid, or every possible solution is already represented by a retained branch." You cannot prune based merely on an intuition of "low probability."

**Counterexample:** When finding combinations summing to `target` with values that may be negative, pruning as soon as the running sum exceeds target will miss solutions. A negative element picked later can lower the sum. Sum-based pruning rules are safe only with assumptions/inequalities guaranteeing the sum cannot return to target.

### Warning About `visited` in Graphs

If you only check **whether a path exists**, marking a global `visited[vertex]` is usually reasonable. However, when enumerating **all simple paths** from `s` to `t`, two distinct valid paths may pass through the same intermediate vertex. Using a global `visited` can block the second path and **lose completeness**.

When enumerating all simple paths, the state forbidding vertex repetition must be tied to the **current path**, and undone on backtrack. "Duplicate intermediate state" does not mean "duplicate complete result"; to deduplicate paths, you must compare by the exact sequence of vertices/edges if that defines a solution.

Similarly, `memo[state]` may be right for **counting** ways if the recurrence aggregates completely, yet it does not permit skipping distinct branches when **enumerating** every concrete way.

## 9. Cost Must Include Output Size

A solution can generate unique results and still be very slow simply because there are **many solutions to output**.

| Problem | Volume to inspect or output | What to note |
| --- | --- | --- |
| All index pairs `i<j` | `C(n,2)=n(n−1)/2` | If all must be output, output time alone is `Ω(n²)` |
| Unique value pairs summing to target | At most `O(n)` distinct pairs after sorting | Two-pointer scan `O(n)`; add sorting and output cost |
| Combinations choosing `k` from `n` distinct elements | `C(n,k)` solutions, each of length `k` | Copying/outputting solutions alone requires `Ω(k·C(n,k))` |
| Generate broadly then merge with `Set` | Number of **generated branches** may far exceed unique solutions | Account for copying, canonicalizing, hashing, and set memory |

If all `K` results, each of length `L` elements, must be retained, answer storage needs at least `Ω(K·L)`. If results can be streamed/processed one by one, extra memory can be lower, yet **output time** does not vanish. You should not write `O(n)` for a solution whose output volume alone is combinatorial.

## 10. Common Mistakes and Self-Check

- **Failing to define the equivalence relation.** Merging distinct index pairs into one value pair even when the problem asks for all index pairs.
- **Equating "visited" with "already yielded all solutions."** Especially dangerous when enumerating paths or listing all ways to reach a state.
- **Skipping duplicate values at all depths.** When generating combinations from `[1,1,2]`, this can drop `[1,1]`. The right rule must depend on `start` of the current call.
- **Merely claiming "nothing missed" without constructing a path to an arbitrary solution.** Completeness proofs require separate justification for every skip/prune condition.
- **Using a Set structure with wrong semantics.** Java arrays do not compare by content automatically; use `record`, lists with suitable `equals`, or a wrapper.
- **Forgetting equal-value cases.** A pair `(x,x)` needs two positions if reusing one position is forbidden.
- **Overlooking integer overflow.** Comparing `int` sums/differences can produce false positives/negatives.
- **Forgetting output and copying cost.** Avoiding duplicates cannot bypass the output-size lower bound.

**Pre-submission proof checklist:**

1. Write down the exact solution set and the problem's duplicate definition.
2. State the loop/recursion invariant; prove emitted results are sound.
3. Take an **arbitrary solution** and exhibit a non-skipped traversal path, proving completeness.
4. Suppose two different paths emit the same solution, find the first differing choice, and prove the canonical rule prevents it.
5. Identify a progress measure guaranteeing termination.
6. Test empty input, single element, all equal elements, negative numbers, numeric bounds, `k=0`, `k>n`, many solutions/no solutions.
7. Cross-check against a baseline on small inputs and estimate time and memory in terms of **output size**.

## 11. Self-Practice

**Exercise 1 — Right object to enumerate.** With `[1,1,2,2]` and target `3`, show there are **four** index pairs `i<j` yet only **one** value pair `(1,2)`. Why would `Set<Pair>` be wrong if the problem asks for index pairs?

**Exercise 2 — Depth-based skipping.** With `[1,1,2,2]` and `k=2`, list `[1,1]`, `[1,2]`, `[2,2]`. Build the choice tree and explain why `i>start` is essential.

**Exercise 3 — Exclusion proof.** For an ascending array, from `a[left]+a[right]<target`, prove there is no `j` in the current segment such that `a[left]+a[j]=target`. Show why the same inference cannot be used when input is unsorted.

**Exercise 4 — Paths.** Construct a graph with at least two distinct simple paths from `s` to `t` passing through the same vertex. Prove that using a global `visited` can lose a path; state the invariant needed when backtracking.

**Exercise 5 — Output lower bound.** There are `C(20,10)=184,756` combinations of 10 chosen from 20 distinct elements. Explain why it is impossible to print every combination in `O(20)` time.

**Completion criteria:** For any enumeration algorithm, you can verifiably explain **why there are no wrong solutions, no missing solutions, no duplicate solutions, and why the algorithm always terminates**, while evaluating traversal, deduplication, and output costs according to the exact problem definition.
