# Avoiding Duplicate Results When Input Contains Repeated Elements

## 1. The Problem of Backtracking on Data with Duplicates

**Backtracking** explores choices step by step, building a temporary solution and undoing the previous choice to try another branch. This approach is commonly used for **subsets, combinations, permutations, partitions**, and constrained search problems.

When the input has elements **equal in value**, multiple sequences of **distinct indices** can produce the same result. For example, array [1,2,2] has two 2s at two separate positions:

~~~text
Choose position 1: value [2]
Choose position 2: value [2]

Choose positions 0,1: value [1,2]
Choose positions 0,2: value [1,2]
~~~

If the problem asks for **value-distinct subsets**, printing both branches produces duplicate results. If the problem asks for **index-position combinations**, these two selections may be distinct results. Therefore, before deduplicating, one must determine the problem's **definition of two results being equal**.

In this lesson, by default two results are considered duplicates when they have the same **output value sequence**. For subsets/combinations, we use non-decreasing order after sorting; for permutations, **position order in the output matters**, e.g. [1,2,1] differs from [2,1,1].

Three ideas must be distinguished:
1. **Sort to place equal values adjacent** — makes duplicate detection via the previous element possible.
2. **Skip choices creating equivalent branches at the same depth** — prevents generating duplicates at the source.
3. **Do not forbid valid copies at different depths** — since [2,2] can be a valid result when the input has two 2s.

The goal is for **each valid result to appear exactly once**: neither duplicated nor omitted.

## 2. Two Result Types: Subsets/Combinations vs. Permutations

Backtracking problems that look similar use different duplication rules.

| Problem | Does output order matter? | How many times can one position be used? | Main deduplication rule |
|---|---|---|---|
| Unique subsets | No | At most once | Sort, skip equal values within the **same loop of a call** |
| Target sum combinations, once per item | No | At most once | Same same-depth skip rule, plus pruning by sum |
| Unique permutations | Yes | At most once | `used` array + force equal copies to be picked in index order |
| Combinations allowing value reuse | No | Multiple times | Different problem, typically recursing at **i** rather than i+1 |

**Subsets** can have length 0 to n and must keep each value up to its available copy count. **Permutations** use all n elements to form length-n sequences whose order can vary. **Target-sum combinations** pick a subset of elements summing to a given number.

Do not mechanically copy permutation rules to subsets. For subsets we use **start** index restricting subsequent elements; for permutations we have **used** array tracking which positions are already in the current path.

## 3. Common Tools: Sorting and Call State

Let `a` be a copy of the input array sorted in **non-decreasing** order.

With [2,1,2], after sorting:

~~~text
a = [1,2,2]
index: 0 1 2
~~~

Because of sorting, if two values are equal, they sit next to each other. Only then is checking `a[i]==a[i−1]` meaningful to detect **adjacent** duplicate groups. Without sorting, two `2`s could be separated by a `1`, and checking only the preceding element would miss duplicates.

**Copy before sorting** if you do not want to mutate the caller's array. The Java example below uses `Arrays.copyOf(input,input.length)` followed by `Arrays.sort(copy)`.

A backtracking call typically has:
- **path**: list of values chosen on the current path.
- **start**: smallest index allowed to be considered in the next step (subsets/combinations).
- **used[i]**: whether position i is already chosen in path (permutations).
- **remaining**: remaining target sum yet to be reached (sum combinations).

**Invariant principle:** every time recursion returns, path and used must be restored to their exact state before entering the branch. The general pattern is **choose → recurse → unchoose**. If undo is forgotten, data from a previous branch corrupts subsequent branches.

**Do not confuse duplicate values with duplicate positions:** different positions can share the same value. We do not ban the same value from appearing multiple times in a single result when the input supplies enough copies; we only forbid **two equivalent branches producing the same result**.

## 4. Generating Unique Subsets: Skipping Duplicates at the Same Level

### 4.1. Algorithm

With sorted array `a`, start at `dfs(start=0, path=[])`. At each call:
1. **Record a copy of path** because every valid prefix is a subset.
2. Iterate i from start to n−1.
3. If **i>start** and `a[i]==a[i−1]`, skip **choice i in this loop**.
4. Otherwise, append `a[i]`, recurse `dfs(i+1)`, then remove the just-added element.

Pseudocode:

~~~text
subsets(start, path):
    output.add(copy(path))

    for i = start .. n-1:
        if i > start AND a[i] == a[i-1]:
            continue

        path.add(a[i])
        subsets(i+1, path)
        path.removeLast()
~~~

**The most important condition:**

~~~java
if (i > start && a[i] == a[i - 1]) {
    continue;
}
~~~

The clause **i>start** means skipping copies only in the **same call's choice list**. It must never be replaced unconditionally with **i>0**, because in a deeper call, a duplicate element can be another **valid copy**.

### 4.2. Trace on [1,2,2]

After sorting, the algorithm traverses in order:

~~~text
path=[]
  record []
  choose 1 at i=0
    record [1]
    choose 2 at i=1
      record [1,2]
      choose 2 at i=2 (i==start==2, allowed)
        record [1,2,2]
    try 2 at i=2 same level as 2 at i=1 -> SKIP
  choose 2 at i=1
    record [2]
    choose 2 at i=2 (i==start==2, allowed)
      record [2,2]
  try 2 at i=2 same root level as 2 at i=1 -> SKIP
~~~

Results in DFS order:

~~~text
[[], [1], [1, 2], [1, 2, 2], [2], [2, 2]]
~~~

Notice **[2,2] is not lost**: the first 2 is chosen at the root level, then the second 2 is chosen **at the child level**. This situation distinguishes the right rule from an overly aggressive deduplication rule.

### 4.3. Why Neither Duplicates Nor Omissions Occur

In a call with fixed `start`, if `a[i]==a[i−1]` and `i>start`, the two first choices "pick this value at position i−1" and "pick the same value at position i" are **equivalent by value**. The branch picking the earlier copy can produce every value set that the branch picking the later copy can produce, because it still has **at least as many copies of that value** and all larger elements afterward.

Therefore, skipping the branch starting with the later copy at the same level loses no **distinct value set**. Repeating this rule at every level yields a canonical representation: at any choice level, always try the **unused copy with the smallest index** within an equal-value group.

On the other hand, distinct branches chosen at the same level pick **distinct values**. When the first differing position differs in value, non-decreasing output sequences cannot be identical. Induction on path length guarantees each value-based subset appears once.

**A counting check:** if number x appears f_x times, a subset can contain 0,1,...,f_x copies of x, i.e., f_x+1 quantity choices. Value groups are independent, so total distinct subsets are:

\[
U_{\text{subsets}}=\prod_x(f_x+1).
\]

With [1,2,2], f_1=1, f_2=2, giving (1+1)(2+1)=**6** subsets, matching the trace.

## 5. Generating Unique Permutations: `used` and Copy Order

### 5.1. Why Can't the Subset Rule Be Reused Directly?

When generating permutations, each step can take an element at **any unused position**, not simply indices from start onward. Array `a` is sorted, and **used[i]** records whether position i is already in the current permutation.

With [1,1,2], using only "if i>0 and a[i]==a[i−1] then skip" at every level means the second copy of 1 **is never chosen**, preventing the algorithm from forming length-3 permutations.

Conversely, without deduplication, swapping the roles of the two 1s at positions 0 and 1 produces the same value sequence multiple times.

### 5.2. Canonical Choice Rule

After sorting, when inspecting index i:
1. If `used[i]` is true, that position cannot be chosen again.
2. If `i>0`, `a[i]==a[i−1]`, **and `used[i−1]` is false**, skip i.
3. Otherwise, choose `a[i]`, set `used[i]=true`, recurse, then undo `used[i]=false`.

Deduplication condition:

~~~java
if (i > 0 && a[i] == a[i - 1] && !used[i - 1]) {
    continue;
}
~~~

Meaning: **do not pick a later copy of the same value before its immediately preceding copy has been picked in the prefix**. Along any path, equal copies are used **in increasing index order**. Thus invisible index swaps between identical copies do not create repeated permutations.

### 5.3. Trace [1,1,2]

~~~text
a=[1(index 0), 1(index 1), 2(index 2)]

Root level:
  i=0: first 1 chosen.
    Next level:
      i=1: second 1 chosen because used[0]==true.
        i=2: 2 chosen -> [1,1,2].
      i=2: 2 chosen, then second 1 -> [1,2,1].
  i=1: SKIP because a[1]==a[0] and used[0]==false.
  i=2: 2 chosen, then first 1, second 1 -> [2,1,1].
~~~

List of distinct permutations:

~~~text
[[1, 1, 2], [1, 2, 1], [2, 1, 1]]
~~~

**Why is [1,1,2] still created?** After choosing copy 1 at index 0, `used[0]=true`; when examining the second copy at index 1, the skip condition is false, so it **is permitted at the next depth**.

### 5.4. Proof of Completeness and No Duplicates

Every value permutation of a multiset can be assigned source indices canonically: for each group of equal values, the first occurrence gets the smallest index in the group, the second gets the next index, and so on. The condition **!used[i−1]** ensures the algorithm generates precisely those canonical index assignments.

- **Completeness:** every value permutation has a canonical index assignment and that assignment is always permitted.
- **No duplicates:** two different paths cannot produce the same value sequence if both follow the canonical index assignment. At the first position where the paths differ in index yet share the same value, one path must have picked a later copy before an earlier copy, violating the skip condition.

With n elements having frequencies f_x, the number of distinct permutations is:

\[
U_{\text{permutations}}=\frac{n!}{\prod_x f_x!}.
\]

For [1,1,2], this equals \(3!/2!=3\).

## 6. Target-Sum Combinations, Each Position At Most Once

Another classic problem: given n **positive** integers (possibly repeated) and integer target≥0. List distinct value combinations summing to exactly target, using each **input position only once**.

Example input:

~~~text
nums = [10, 1, 2, 7, 6, 1, 5]
target = 8
sorted = [1, 1, 2, 5, 6, 7, 10]
~~~

Expected result:

~~~text
[[1, 1, 6], [1, 2, 5], [1, 7], [2, 6]]
~~~

This is commonly known as **Combination Sum II**: the same value may appear multiple times in a combination if the input has multiple copies, yet **a single position may never be reused**.

### 6.1. State and Transitions

Define **dfs(start, remaining, path)**:
- start: only consider elements with index ≥start.
- remaining: remaining sum needed to reach target.
- path: chosen values, non-decreasing because `a` is sorted and indices increase.

If `remaining==0`, record a copy of `path` as a solution and return.

In the loop i from start..n−1:
- If `i>start` and `a[i]==a[i−1]`, skip the same-level branch.
- If `a[i]>remaining`, we can **break** because `a` is sorted ascending and all numbers are positive, so no later number is smaller to fit remaining.
- If choosing, reduce remaining by `a[i]` and recurse at **i+1**.
- Undo the just-chosen element.

Pseudocode:

~~~text
sumOnce(start, remaining, path):
    if remaining == 0:
        output.add(copy(path))
        return

    for i = start .. n-1:
        if i > start AND a[i] == a[i-1]:
            continue
        if a[i] > remaining:
            break

        path.add(a[i])
        sumOnce(i+1, remaining-a[i], path)
        path.removeLast()
~~~

**The break condition is valid only under the positive-numbers and sorted-array contract.** If negative numbers exist, a number larger than remaining could still be offset by later negative numbers (depending on search order). When allowing 0 or negatives, stopping and pruning conditions must be re-analyzed.

### 6.2. Why Same-Level Duplicate Skipping is Correct

A combination is represented by a non-decreasing sequence of values. If at a level there are two choices of the same value x, choosing the earlier copy of x loses no combination that choosing the later copy of x could produce: it even allows picking subsequent copies of x at deeper levels. Hence **same-level branches** starting with the later copy can be skipped.

Yet we still allow picking two 1s at successive levels to form [1,1,6], because two copies at two **distinct positions** exist in the input. Using `start=i+1` ensures **each position at most once**.

With target=0 and positive numbers, the empty combination is the unique solution, so the output is **[[]]**. With target>0 and no way to choose, the output is **[]**.

## 7. Complete Java 17+: Three Distinct-Result Generators

The program below illustrates:
- **subsetsUnique**: all value-distinct subsets.
- **permutationsUnique**: distinct permutations, each position used once.
- **combinationSumOnce**: distinct combinations reaching target with each position used at most once.

All three functions make a **copy of the array before sorting**, leaving the caller's data untouched. Every result is an immutable copy of path, so subsequent **backtrack** steps do not alter recorded results.

Save file **DuplicateAwareBacktrackingDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class DuplicateAwareBacktrackingDemo {
    private DuplicateAwareBacktrackingDemo() {
    }

    private static int[] sortedCopy(int[] input) {
        if (input == null) {
            throw new IllegalArgumentException("Null input");
        }
        int[] a = Arrays.copyOf(input, input.length);
        Arrays.sort(a);
        return a;
    }

    public static List<List<Integer>> subsetsUnique(int[] input) {
        int[] a = sortedCopy(input);
        List<List<Integer>> answer = new ArrayList<>();
        dfsSubsets(a, 0, new ArrayList<>(), answer);
        return answer;
    }

    private static void dfsSubsets(
            int[] a, int start, List<Integer> path,
            List<List<Integer>> answer) {
        answer.add(List.copyOf(path));

        for (int i = start; i < a.length; i++) {
            // Skip duplicate value choice at same level, not deeper levels.
            if (i > start && a[i] == a[i - 1]) {
                continue;
            }

            path.add(a[i]);
            dfsSubsets(a, i + 1, path, answer);
            path.remove(path.size() - 1);
        }
    }

    public static List<List<Integer>> permutationsUnique(int[] input) {
        int[] a = sortedCopy(input);
        List<List<Integer>> answer = new ArrayList<>();
        boolean[] used = new boolean[a.length];

        dfsPermutations(a, used, new ArrayList<>(), answer);
        return answer;
    }

    private static void dfsPermutations(
            int[] a, boolean[] used, List<Integer> path,
            List<List<Integer>> answer) {
        if (path.size() == a.length) {
            answer.add(List.copyOf(path));
            return;
        }

        for (int i = 0; i < a.length; i++) {
            if (used[i]) {
                continue;
            }
            // Equal copies are chosen in increasing index order.
            if (i > 0 && a[i] == a[i - 1] && !used[i - 1]) {
                continue;
            }

            used[i] = true;
            path.add(a[i]);
            dfsPermutations(a, used, path, answer);
            path.remove(path.size() - 1);
            used[i] = false;
        }
    }

    public static List<List<Integer>> combinationSumOnce(
            int[] input, int target) {
        int[] a = sortedCopy(input);
        if (target < 0) {
            throw new IllegalArgumentException("Negative target");
        }
        for (int x : a) {
            if (x <= 0) {
                throw new IllegalArgumentException(
                        "Combination candidates must be positive");
            }
        }

        List<List<Integer>> answer = new ArrayList<>();
        dfsCombinationSum(a, 0, target, new ArrayList<>(), answer);
        return answer;
    }

    private static void dfsCombinationSum(
            int[] a, int start, int remaining,
            List<Integer> path, List<List<Integer>> answer) {
        if (remaining == 0) {
            answer.add(List.copyOf(path));
            return;
        }

        for (int i = start; i < a.length; i++) {
            if (i > start && a[i] == a[i - 1]) {
                continue;
            }
            // All numbers are positive and sorted: later numbers are even larger.
            if (a[i] > remaining) {
                break;
            }

            path.add(a[i]);
            dfsCombinationSum(
                    a, i + 1, remaining - a[i], path, answer);
            path.remove(path.size() - 1);
        }
    }

    public static void main(String[] args) {
        int[] subsetInput = {2, 1, 2};
        System.out.println("Subsets: "
                + subsetsUnique(subsetInput));
        System.out.println("Original: "
                + Arrays.toString(subsetInput));

        System.out.println("Permutations: "
                + permutationsUnique(new int[] {1, 1, 2}));

        System.out.println("Target 8: "
                + combinationSumOnce(
                        new int[] {10, 1, 2, 7, 6, 1, 5}, 8));

        System.out.println("Two zeros: "
                + subsetsUnique(new int[] {0, 0}));
        System.out.println("Empty permutation: "
                + permutationsUnique(new int[] {}));
        System.out.println("Target zero: "
                + combinationSumOnce(new int[] {1, 1, 2}, 0));
        System.out.println("Three twos, target 4: "
                + combinationSumOnce(new int[] {2, 2, 2}, 4));
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 DuplicateAwareBacktrackingDemo.java
java DuplicateAwareBacktrackingDemo
~~~

**Exact stdout:**

~~~text
Subsets: [[], [1], [1, 2], [1, 2, 2], [2], [2, 2]]
Original: [2, 1, 2]
Permutations: [[1, 1, 2], [1, 2, 1], [2, 1, 1]]
Target 8: [[1, 1, 6], [1, 2, 5], [1, 7], [2, 6]]
Two zeros: [[], [0], [0, 0]]
Empty permutation: [[]]
Target zero: [[]]
Three twos, target 4: [[2, 2]]
~~~

### Explaining the Java Details

**1. Array sort and input preservation.** `sortedCopy` uses `Arrays.copyOf`, then `Arrays.sort`. Therefore `subsetInput` still prints `[2,1,2]`. Sorting `input` directly would mutate caller data.

**2. `List.copyOf(path)` when recording results.** Using `answer.add(path)` would leave all results referencing the same `path` list undergoing additions/removals; after backtracking ends, many results become empty or identical. `List.copyOf` creates an **unmodifiable copy**, capturing the exact values at record time.

**3. Backtracking needs symmetric undo.** For subsets/combinations: `path.add`, recurse, then `path.remove(path.size()−1)`. For permutations, `used[i]=false` must also be restored upon exiting the branch.

**4. Permutations do not use `start`.** In permutations, after picking the element at position i, an element with index smaller than i may still be needed later as long as it is not `used`. Using `start=i+1` as in subsets would miss valid orderings.

**5. Sum combinations accept only positive numbers.** Because `a[i]>0`, when `remaining==0` we can record and finish the branch; when `a[i]>remaining` we can `break`. Supporting negatives or item-reuse variants requires changing the model.

**6. Empty input and target=0.** Subsets of an empty array contain one empty set, and permutations of an empty array also have one empty sequence by mathematical convention, so these generators return **[[]]**. Target=0 with positive items has the empty set as its unique solution.

**7. Unique by value, not by position.** The code returns each value sequence once. If the problem requires reporting every distinct **index** combination, value-based deduplication is inappropriate.

**8. Intentional output order.** Sorting `a` ascending and iterating `i` upward stabilizes DFS output, making testing easier. Whole-list result order is not always part of the specification; if lexicographical order is required, verify whether DFS order matches the comparison definition used.

## 8. Distinguishing Same-Level Skipping from Deeper-Level Value Reuse

This is the most error-prone part.

### 8.1. Correct Rule for Subsets/Combinations

~~~java
if (i > start && a[i] == a[i - 1]) {
    continue;
}
~~~

Each `dfs` call has its own **start**, so `start` marks the **beginning of the same-level choice list**.

Example `a=[2,2]`:
- Root level has `start=0`. Pick `i=0`, then enter child level `start=1`.
- At the child level, `i=1` equals `start` so it is **not skipped**, creating `[2,2]`.
- Returning to the root level, trying `i=1` has `i>start` and `a[1]==a[0]`, so **skip**, avoiding another duplicate `[2]`.

Replacing with `i>0` causes the child level to skip `i=1` too, making `[2,2]` impossible to form; that is **losing solutions**, not better deduplication.

### 8.2. Correct Rule for Permutations

~~~java
if (i > 0 && a[i] == a[i - 1] && !used[i - 1]) {
    continue;
}
~~~

If the previous copy of the same value is already in `path`, the **later copy is allowed**. If the previous copy is not in `path`, picking the later copy first would create a branch equivalent to picking the earlier copy, so skip.

Dropping **`!used[i−1]`** prevents `[1,1,2]` from generating length-3 permutations.

Forgetting **`a[i]==a[i−1]`** causes the algorithm to block even distinct values depending on `used` state, missing valid permutations.

**Warning on incorrect skip styles:** some variants write the `used[i−1]` condition in the opposite direction paired with a separate same-level deduplication mechanism; never swap individual condition fragments between variants without proving the whole algorithm. The template above is a canonical rule consistent with picking equal copies in index order.

## 9. Alternative Deduplication Approaches and Trade-Offs

### 9.1. Generating All Branches Then Deduplicating with a Set

One can generate all results via naive backtracking and then insert them into a `Set` to remove duplicates.

**Pros:** easy to describe for small problems. **Cons:** still traverses duplicate branches, wasting time; needs extra memory for the Set, and requires an **immutable copy** of path as key. Using a still-mutating list as a hash-based Set key makes lookup unreliable because `hashCode` changes after insertion.

For permutations of n elements with many duplicate values, generating all positional permutations visits up to n! leaves even when distinct permutations number only \(n!/\prod f_x!\). Skipping at branch expansion avoids most wasted work.

A Set remains useful as a **verification tool** for small n, or when duplicate structure is complex and lacks a simple canonical rule.

### 9.2. Counting Frequencies Instead of an Index Array

For permutations, another approach compresses data into:
- A list of **distinct values** x_1,...,x_k.
- Remaining counts `count[x_i]` for each value.

Each level picks a value with `count>0`, decrements count, recurses, and restores count. This **naturally avoids duplicates**, since each value has only one branch per level, though it requires an appropriate frequency structure.

For subsets, one can pick the **copy count** of each value (0..f_x) and move to the next group. This produces exact \(\prod(f_x+1)\) subsets without comparing adjacent elements at each call.

**When to use?** If frequencies are high and the number of distinct values is low, a frequency-table algorithm can be cleaner. If original indices of individual copies are needed, extra mappings must be stored and distinctness redefined.

### 9.3. Why Not Use a Single Global Set of Chosen Values?

If using a `Set<Integer> usedValues` across **all depths**, picking the first value `2` would block picking any second value `2`, even when the input has two copies and `[2,2]` is valid.

Only when the problem explicitly specifies **each distinct value may be used once regardless of frequency** is such a restriction valid. In our problem, the constraint is **each source position at most once**, which is completely different.

## 10. Complexity Analysis by Distinct Result Count

Because this is an **enumeration** problem, output time and memory can be huge even when duplicate generation is avoided perfectly.

### Unique Subsets

If value x appears f_x times, the number of distinct subsets is:

\[
U=\prod_x(f_x+1)\le 2^n.
\]

When all elements are distinct, U=2^n; **emitting all** results alone takes time proportional to the total length of all subsets, which in the worst case is \(\Theta(n2^n)\).

Every DFS node copies path, and every loop inspects remaining positions. A simple upper bound for the demo program is **O(n2^n)** time including result copying and traversal loops, after O(n log n) to sort; recursion depth O(n), path O(n), excluding output list memory. **Output** memory can be O(nU).

### Unique Permutations

Number of distinct permutations:

\[
P=\frac{n!}{\prod_x f_x!}.
\]

Each result has n elements, so merely outputting them needs \(\Omega(nP)\) time/output storage. The `for` loop at each state scans up to n positions and valid prefixes can be bounded by O(nP), so an easy upper bound is **O(n²P)** time for DFS (beyond O(n log n) sorting). This bound is safe though not always tight.

If all elements are distinct, P=n! and enumeration cost is factorial. Working memory for path, used, and stack is **O(n)**; storing all results requires O(nP).

### Target-Sum Combinations, Once per Position

Each branch takes or skips a position without reuse; index subsets can reach 2^n. Pruning by `remaining` and skipping same-level duplicates often cuts practical branches dramatically, yet the worst-case upper bound can still be **O(n2^n)** time including traversal and result copying, besides O(n log n) sorting. Working memory is O(n), output memory proportional to total emitted elements.

**Important:** avoiding duplicates does not turn an enumeration problem with many solutions into a polynomial problem. Results can grow exponentially/factorially, and outputting them itself incurs high cost.

## 11. Testing Correctness with Brute Force and Small Datasets

**QA criteria for every generator:**
1. Each result uses at most as many copies of each value as present in the input.
2. Each result satisfies problem constraints: non-decreasing subsets/combinations, length-n permutations, combinations summing to target.
3. No **two results share the same value sequence**.
4. No omissions: for small n, compare against the set of distinct results generated by brute force over source positions.

Recommended test cases:

| Input | Problem | Notable distinct results |
|---|---|---|
| [] | Subsets | [[]] |
| [] | Permutations | [[]] |
| [2,2] | Subsets | [[],[2],[2,2]] |
| [1,1,2] | Permutations | 3 permutations |
| [0,0] | Subsets | [[],[0],[0,0]] |
| [1,2,3] | Subsets | 8 subsets |
| [3,3,3] | Permutations | Only [[3,3,3]] |
| [2,2,2], target=4 | Sum once | Only [[2,2]] |
| [1,1,2], target=0 | Sum once | [[]] |
| [1,1,2], target=5 | Sum once | [] |
| [10,1,2,7,6,1,5], target=8 | Sum once | 4 combinations per example |
| [-1,-1,2] | Subsets/permutations | Still deduplicates properly by value comparison, even negatives |

For small n, iterate all masks from 0 to \(2^n-1\), convert chosen positions into sorted value sequences, insert into `Set<List<Integer>>`, and compare against `subsetsUnique`. For permutations, generate all position swaps, map to value sequences, and deduplicate as a reference set. For sum-once, filter subsets summing to target.

Brute-force checks catch both **duplicates** and **omissions**. However, they cover only finite cases and **do not replace the proofs** of equivalent-branch elimination in Sections 4–6.

## 12. Common Mistakes When Deduplicating in Backtracking

1. **Forgetting to sort before comparing `a[i]` with `a[i−1]`.** Equal values may not be adjacent.
2. **Skipping every element equal to the previous one across the whole tree.** Loses valid results like [2,2].
3. **Changing `i>start` to `i>0` in subsets.** A copy at a deeper level gets skipped even though needed for full multiplicity.
4. **In permutations checking only `used` without checking duplicate values.** Equal copies at different indices produce duplicate permutations.
5. **In permutations skipping all `a[i]==a[i−1]` without checking `!used[i−1]`.** Equal copies can never all be used.
6. **Using `start=i+1` in permutations.** Loses orderings where smaller-index elements appear later.
7. **Forgetting to undo `used[i]` or `path`.** Later branch state gets corrupted by earlier branches.
8. **Recording `answer.add(path)` instead of a copy.** Saved results share a mutating `path` list.
9. **Confusing value-equal results with position-equal results.** Follow the problem's duplicate definition.
10. **Allowing reuse of a position when each position is allowed once.** For sum-once, recurse with `i+1`, not `i`.
11. **Breaking on `a[i]>remaining` when negatives exist.** Pruning rule can fail since negatives can offset excess.
12. **Using a global value Set to prevent duplicates.** Blocks valid copies at deeper levels.
13. **Overlooking empty array and target=0.** The convention of one empty choice must be handled cleanly.
14. **Forgetting to preserve input when sorting.** Copy if the function contract forbids modifying the source array.
15. **Thinking a deduplicating Set avoids traversing duplicate branches.** Filtering only at leaves still pays the traversal cost of duplicate branches.
16. **Testing only counts and not contents.** Matching count is insufficient if two results are duplicates while another is missed.
17. **Ignoring result recording cost.** Enumerating millions of subsets can exhaust RAM even with correct backtracking logic.
18. **Confusing DFS order with lexicographical order.** Verify the sequence comparison rule if output order is specified.

## 13. Self-Check Exercises

**Question 1.** Why must subsets of `[2,2]` include `[2,2]` without having two `[2]` results?

**Answer:** The input has two copies, so both can be used across **two levels** to form `[2,2]`. Yet picking either the first or second copy **at the root level** creates the same `[2]` by value, so only one branch is needed.

**Question 2.** In subsets, which condition properly avoids duplicate results?

**Answer:** After sorting, use `i>start && a[i]==a[i−1]` to skip **duplicate choices at the same level**. Never use `i>0` unconditionally.

**Question 3.** In permuting `[1,1,2]`, why can the second `1` be chosen after the first `1` has been chosen?

**Answer:** Because `used[index of first copy]` is true, making the `!used[i−1]` clause in the skip condition false. Both copies are used in increasing index order along the path, still creating `[1,1,2]`.

**Question 4.** What is the formula for the number of distinct subsets of a multiset?

**Answer:** The product \(\prod_x(f_x+1)\), because for value x appearing f_x times, there are f_x+1 choices of how many copies to take.

**Question 5.** How many distinct permutations does `[1,1,1,2,2]` have?

**Answer:** \(5!/(3!\cdot2!)=10\). Relabeling the three `1`s or the two `2`s creates no new value permutation.

**Question 6.** Why can target-sum 8 from `[10,1,2,7,6,1,5]` take two `1`s yet never take one position twice?

**Answer:** There are two input positions holding value 1, so both can be picked. However, recursion uses `start=i+1` so the exact same position is never revisited.

**Question 7.** When is it valid to `break` if `a[i]>remaining` in the sum-combination problem?

**Answer:** When `a` is sorted ascending and candidate numbers are **positive**, so all subsequent numbers are no smaller than `a[i]`. If negatives are allowed or the model changes, re-prove the pruning condition.

**Question 8.** If all input elements are equal, how many results will the unique permutation algorithm generate?

**Answer:** Only one, because every positional permutation yields the same value sequence.

**Question 9.** Why is `List.copyOf(path)` or an equivalent copy needed when recording a solution?

**Answer:** `path` is shared state undergoing additions/removals across branches; without copying, saved results mutate during backtracking.

**Question 10.** Is using a Set to filter duplicates at the end always as good as skipping at choice time?

**Answer:** No. A Set can remove duplicates in the final output, yet duplicate branches have already been traversed costing time, plus memory to store keys. Skipping properly at the same level avoids generating equivalent branches upfront.

**Remember:** When input has repeated elements, **sort and deduplicate at branch-choice time**. In subsets/combinations, skip **same-level duplicate values** via `i>start` and `a[i]==a[i−1]`. In permutations, use **used** and skip a later copy only if the immediately preceding equal-value copy **has not been chosen**. Valid copies must still be permitted at deeper levels, and each emitted result must be an **independent copy** of `path`.
