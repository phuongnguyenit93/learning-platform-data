# Enumerating Subsets, Combinations, and Permutations

## Learning Objectives

**Backtracking** is a systematic way to explore a choice space: we **choose an option**, recurse into the new state, and then **undo the choice** to try the next option. Three classic problems using this same pattern are **subset enumeration**, **k-combination enumeration**, and **permutation enumeration**. They differ in whether **order matters**, whether **exactly k elements must be chosen**, whether **a position may be reused**, and **how duplicate elements are interpreted**.

After this lesson, you can:

1. Accurately distinguish **subset**, **combination**, **permutation**, and **subsequence**.
2. State the search tree structure, partial state, and **choose → explore → undo** steps.
3. Implement all three algorithms in **Java 17+**, both position-based and **value-deduplicated**.
4. Prove completeness and no duplicates (under the chosen contract) and that every output is valid.
5. Explain why result counts are `2^n`, `\binom{n}{k}`, and `n!`; analyze time **by output size**, not just recursive call counts.
6. Apply sound **pruning** for combinations, stop early when only a few solutions are needed, and avoid holding all results in RAM.
7. Handle `n=0`, `k=0`, `k=n`, `k>n`, duplicate data, unsorted input, and stack/memory limits.
8. Recognize when to use backtracking, bitmasks, next-generation algorithms, or counting formulas **without enumerating**.

---

## 1. Where Do the Three Concepts Differ?

Suppose we have three **distinct** elements:

```text
a = [1, 2, 3]
n = 3
```

### 1.1. Subset

A subset selects **any number of elements from 0 to n**. Each input position is either chosen or not chosen; **selection order has no meaning**.

The eight subsets of `{1,2,3}`:

```text
[]
[1]
[1,2]
[1,2,3]
[1,3]
[2]
[2,3]
[3]
```

The list above writes a subset with values in increasing order for readability. Sets `{1,2}` and `{2,1}` are **the same subset**, not two results.

There are `2^n` subsets because each of the n elements has two independent choices: chosen or not chosen.

### 1.2. k-Combination

A combination selects **exactly k elements**, disregarding order. With `n=3` and `k=2`:

```text
[1,2]
[1,3]
[2,3]
```

Number of combinations:

\[
\binom nk=\frac{n!}{k!(n-k)!}
\quad\text{for }0\le k\le n.
\]

Every combination is a subset of size exactly k. In other words, enumerating k-combinations means enumerating **one fixed-size layer** out of all subsets.

### 1.3. Permutation

A permutation uses **all n elements**, and **order matters**. For `[1,2,3]`:

```text
[1,2,3]
[1,3,2]
[2,1,3]
[2,3,1]
[3,1,2]
[3,2,1]
```

There are `n!` permutations when the n **positions/elements are distinct**.

### 1.4. Quick Identification Table

| Characteristic | Subset | k-Combination | Full Permutation |
| --- | --- | --- | --- |
| Number of elements chosen | `0..n` | **Exactly k** | **Exactly n** |
| Does order change the result? | No | No | **Yes** |
| Can a position be reused? | No | No | No |
| Number of results for n distinct elements | `2^n` | `\binom nk` | `n!` |
| Typical state used | Start position + chosen path | Start position + chosen count | `used[]` marker array or swaps |
| When result is recorded | Every valid node, or decision-tree leaves | When chosen path has length k | When chosen path has length n |

**Do not automatically equate** permutations with combinations. For example, `[1,2]` and `[2,1]` are **one 2-combination** yet **two permutations** of two elements.

---

## 2. Subsequence vs. Subset: Close, Yet Not Identical

If the input is an **ordered array**, a *subsequence* is a sequence obtained by choosing **increasing indices**:

\[
0\le i_1<i_2<\cdots<i_t<n.
\]

For example, with `[3,1,2]`, the index-based subsequences are `[]`, `[3]`, `[1]`, `[2]`, `[3,1]`, `[3,2]`, `[1,2]`, `[3,1,2]`.

In terms of index selections, there are still `2^n` results. However:

- **Subset** in the mathematical sense is **unordered**.
- **Subsequence** preserves the **relative order of the chosen elements**.
- With data containing **duplicate elements**, multiple different index selections can yield the **same value sequence**.

Example:

```text
a = [1, 1, 2]
Choose index [0] -> [1]
Choose index [1] -> [1]
```

These are **two different position selections**, yet they yield the **same value result** `[1]`.

This creates **two output contracts** that must be distinguished:

1. **Enumerate by index/labeled element:** every position is distinct even if values match. There are exactly `2^n` positional subsets.
2. **Enumerate distinct value subsets:** each value multiset appears once. Proper deduplication is required.

In this lesson, functions without `Unique` default to **distinguishing positions**; functions with `Unique` output only **distinct value lists**.

---

## 3. General Backtracking Mental Framework

Imagine building a solution step by step. Each node of the search tree is a **state**; each edge is a **decision**; leaves (or certain internal nodes) can be results to emit.

Template:

```text
BACKTRACK(state):
    if state satisfies output condition:
        emit(copy(state.path))
        if no further expansion needed:
            return

    for choice in valid choices:
        APPLY(choice)          // choose
        BACKTRACK(newState)    // explore
        UNDO(choice)           // undo
```

Three core steps:

- **Choose:** add an element to the chosen path, or mark a position as used.
- **Explore:** recurse to continue building a longer result.
- **Undo:** reverse every modification made during the choose step.

If forgetting to undo, when returning from one branch, subsequent branches **inherit corrupted state**.

### 3.1. Example of the Path Invariant

Suppose `path` is the list of chosen elements.

Before the recursive call, `path` reflects decisions from the root to the current node. After `path.add(x)`, it reflects the decision to add x. After the recursive call completes, `path.remove(path.size()-1)` restores `path` to **the exact state before choosing x**.

This is the **undo invariant**. It allows reusing **a single mutable list** rather than creating a copy on every edge of the search tree.

### 3.2. When Must We Copy?

If wanting to save a solution:

```java
result.add(new ArrayList<>(path));
```

Do not write:

```java
result.add(path); // Wrong if path continues to be modified afterward.
```

Because then multiple entries in `result` would **point to the same List object**. After `remove` and `add` calls, the "already saved results" would change too.

**Rule:** copy `path` **when recording a result**, not necessarily at every recursive call. If emitting results via a callback, also take a snapshot or explicitly specify that the callback may only inspect immediately and must not retain a reference to the mutating path.

### 3.3. Choosing Minimal Sufficient State

Do not carry full historical information in state if subsequent steps only need:

- `start`: smallest index permitted to choose next — typically used for **subsets/combinations**.
- `path`: solution currently being formed.
- `used[]`: positions already used — typically used for **permutations**.
- `remaining` or `k-path.size()`: number of elements still needed.
- An accumulated value, if the problem has a sum/cost constraint.

Compact state reduces bugs and makes proving invariants clearer.

---

## 4. Enumerating Subsets with DFS and a Start Index

A very convenient approach is to **emit path at every node** and then try adding each element at indices greater than the last chosen index.

```text
SUBSETS(a):
    path = []
    DFS(start=0)

DFS(start):
    output(copy(path))

    for i from start to n-1:
        path.add(a[i])
        DFS(i+1)
        path.removeLast()
```

Invariants:

- The **chosen indices in path are strictly increasing**.
- If the current call has parameter start, every element available to choose next has index `>=start`.
- Each input position is chosen at most once.

Because any later chosen index is strictly larger than the earlier chosen index, we **do not generate both `[1,2]` and `[2,1]`** as two subsets for input `[1,2,3]`. Every positional subset has a **unique representation as an increasing sequence of indices**.

### 4.1. DFS Trace on [1,2,3]

Emissions in increasing `for`-loop traversal order:

```text
[]                 // root node
[1]                // choose i=0
[1,2]              // continue choosing i=1
[1,2,3]            // continue choosing i=2
[1,3]              // undo 2, choose 3
[2]                // undo to root, choose 2
[2,3]              // append 3
[3]                // back to root, choose 3
```

This is **DFS order by input index**, not necessarily **length order**, nor is it the only canonical order to print all subsets.

### 4.2. Proof of Completeness and No Duplicates

Take any index subset:

\[
S=\{i_1<i_2<\cdots<i_t\}.
\]

The algorithm has exactly one path choosing `i_1,i_2,\ldots,i_t` in sequence, because after choosing `i_j`, the new call starts at `i_j+1`. Upon reaching that node, the algorithm outputs `path`, so **no subset is missed**.

Two different paths must differ in at least one chosen index; because the index sequence along every path is strictly increasing, they represent two different positional subsets. Therefore **no duplicates are printed** by index.

For inputs with **equal values**, two positional subsets can still print the **same value sequence**. That is not a bug when the contract distinguishes positions; for unique value output see Section 8.

### 4.3. Another Way: Include/Exclude Each Position

A binary tree can be used:

```text
DFS(i):
    if i == n:
        output(copy(path))
        return

    // Exclude a[i] branch
    DFS(i+1)

    // Include a[i] branch
    path.add(a[i])
    DFS(i+1)
    path.removeLast()
```

This approach creates exactly `2^n` **leaves**. It suits problems where each position is a binary decision or needs custom constraint handling.

**Difference:** the `for/start` approach emits at **every node**, whereas the include/exclude tree emits at **depth n**. Both enumerate the same positional subsets, though traversal order and tree structure differ.

---

## 5. Enumerating k-Combinations

Problem: choose **exactly k increasing indices** from n positions.

Keep state similar to subsets, but record results only when:

\[
path.size()=k.
\]

### 5.1. Basic Pseudocode

```text
COMBINATIONS(a, k):
    require: 0 <= k <= n
    path = []
    DFS(start=0)

DFS(start):
    if path.size() == k:
        output(copy(path))
        return

    for i from start to n-1:
        path.add(a[i])
        DFS(i+1)
        path.removeLast()
```

With `[1,2,3]`, `k=2`:

```text
[1,2]
[1,3]
[2,3]
```

Chosen paths have only `k` elements and strictly increasing indices, so each positional combination is emitted exactly once.

### 5.2. Pruning by Remaining Positions

The basic approach can still enter a branch where **not enough elements remain to reach k**.

Suppose:

- `n` is the number of elements.
- `path.size()=p`.
- We still need `need=k-p` elements.
- We are trying to pick index `i`.

After choosing `i`, `n-i-1` positions remain after it. To complete the combination, we need:

\[
n-i\ge need.
\]

Hence:

\[
\boxed{i\le n-need}.
\]

The loop can be tightened to:

```text
need = k - path.size()
for i from start to n-need:
    choose a[i]
    DFS(i+1)
    undo
```

This is **safe pruning**, because any i greater than `n-need` definitely lacks enough remaining positions to form a length-k combination. We only skip branches **incapable of reaching the goal**, never dropping valid solutions.

### 5.3. Pruning Example

With `n=5`, `k=3`, initially `need=3`, so the first index only needs to be tried up to:

```text
i <= 5-3 = 2
```

That is, only try i=0,1,2. If starting with i=3 or i=4, there are not two more elements behind it to form a 3-element combination, so no DFS call is needed.

After choosing i=1, `path.size()=1`, `need=2`, and `start=2`. Then only `i≤5-2=3` is tried. Subsequent branches continue being pruned by remaining slots.

### 5.4. Special Values of k

- `k=0`: there is **one** empty combination `[]`.
- `k=n`: there is exactly **one** combination containing all n positions.
- `k>n`: no combination exists; an API may return empty results or reject the input. This lesson's Java program **throws an exception** when k is not in `[0,n]` to make the contract explicit.
- `k<0`: invalid.
- `n=0,k=0`: there is exactly one empty result.

Do not conflate "**no results**" and "**one empty result**" into the same value. `[]` (empty list of results) and `[[]]` (list containing one empty result) are **two distinct structures**.

---

## 6. Enumerating Permutations Using `used[]`

Permutations require **choosing all n positions**, each position used once. However, **indices are not constrained to increase**: any unused position may be chosen next.

State:

- `path`: sequence of chosen values.
- `used[i]`: whether position i has been chosen.

Pseudocode:

```text
PERMUTATIONS(a):
    used[0..n-1] = false
    path = []
    DFS()

DFS():
    if path.size() == n:
        output(copy(path))
        return

    for i from 0 to n-1:
        if used[i]:
            continue

        used[i] = true
        path.add(a[i])

        DFS()

        path.removeLast()
        used[i] = false
```

### 6.1. Invariant

In every `DFS` call:

1. `used[i]==true` **if and only if** position i is already in the chosen path.
2. Each position appears **at most once** in path.
3. `path.size()` equals the number of positions marked `true`.
4. After undoing branch i, both `path` and `used[i]` return to their state before selection.

When `path.size()==n`, the chosen path uses **all n positions, each exactly once**, so it is a valid permutation.

Every positional permutation `(i_1,i_2,\ldots,i_n)` corresponds to a unique DFS path choosing those i's in that exact order. Thus there are no missing and no duplicate **positional permutations**.

### 6.2. Trace of [1,2,3]

If loop `i` goes from 0 to n−1:

```text
[1,2,3]
[1,3,2]
[2,1,3]
[2,3,1]
[3,1,2]
[3,2,1]
```

**Difference from subsets/combinations:** at every depth we try **all unused positions**, not just positions after `start`. Using `start=i+1` in permutations would fail to produce reversed orders like `[3,1,2]`.

### 6.3. In-Place Swap Permutations

Another variant swaps elements:

```text
PERMUTE_SWAP(a, depth):
    if depth == n:
        output(copy(a))
        return

    for i from depth to n-1:
        swap(a[depth], a[i])
        PERMUTE_SWAP(a, depth+1)
        swap(a[depth], a[i])   // undo
```

The swap approach needs no separate `used[]` and uses `O(n)` stack memory, but **mutates the input array during execution**, requiring accurate undo and snapshots on emission. With duplicate elements, simple swapping also produces duplicate value sequences.

If the **input must remain untouched at all times** (not merely restored after the function), use `used[]` with `path` or copy before swapping.

---

## 7. Why Backtracking Here Is a Generation Problem, Not Just Search

Some backtracking problems like Sudoku, N-Queens, or finding one path can **stop immediately upon finding one solution**. However, when the user asks to **enumerate all**, we cannot stop at the first solution.

The number of results can be huge:

| n | `2^n` subsets | `n!` permutations |
| ---: | ---: | ---: |
| 5 | 32 | 120 |
| 10 | 1,024 | 3,628,800 |
| 15 | 32,768 | 1,307,674,368,000 |
| 20 | 1,048,576 | 2,432,902,008,176,640,000 |
| 25 | 33,554,432 | Greater than `10^{25}` |

**This is an output-size limit**, not merely an unoptimized implementation. If a problem asks to print every permutation of 20 distinct elements, the output volume itself is already too large for most applications.

### 7.1. Counting Without Enumerating

If only asked:

- How many subsets? → `2^n`.
- How many k-combinations? → `\binom nk`.
- How many permutations of n distinct elements? → `n!`.

One should typically use **counting formulas**, not run DFS to count one by one. For large n, values overflow `int` or `long`, so consider `BigInteger` in Java.

Do not call an algorithm that enumerates `n!` permutations and only return `size()` when the sole requirement is the **count**.

### 7.2. Analyzing by Actually Emitted Elements

When generating a length-k solution and needing to **print or copy all k values**, the output operation itself takes at least `\Omega(k)` time for that solution.

Hence complexity analysis must account for **number of results and result length**, not just the cost of a single DFS node.

---

## 8. Duplicate Elements: Distinguishing Position vs. Value

Consider:

```text
a = [1, 1, 2]
```

The three input positions are still distinct:

```text
index: 0  1  2
value: 1  1  2
```

Enumerating **positional subsets** gives `2³=8` results. Yet there are only **6 distinct value subsets**, because two positions holding 1 can produce the same result sequence.

Similarly:

- Choosing **two positions** gives `\binom32=3` positional choices, yet only **2 distinct value combinations**: `[1,1]` and `[1,2]`.
- Permuting **three positions** gives `3!=6` positional orders, yet only **3 distinct value sequences**: `[1,1,2]`, `[1,2,1]`, `[2,1,1]`.

**Duplicate values in the input are not enough by themselves to decide deduplication.** If elements represent employees with distinct IDs who happen to share a score, keeping each ID may be required; if it is a value sequence requiring each value outcome once, then deduplication is used.

### 8.1. Deduplicating Subsets by Sorting and Skipping at the Same Depth

To emit only distinct value subsets:

1. **Copy the input** if mutating the caller's data is disallowed.
2. Sort the copy in ascending order.
3. In the loop of a `DFS(start)` call, skip element i if:

```java
if (i > start && a[i] == a[i - 1]) {
    continue;
}
```

**Meaning of `i>start`:** at the **same depth/call**, if two adjacent values are equal, try only the first representative. However, once one `1` has been chosen and we recurse to `start=i+1`, we are still **allowed to choose the next `1`** to generate `[1,1]`.

Checking `i>0 && a[i]==a[i-1]` **without checking start** would also discard selecting two `1`s, **missing** the subset `[1,1]`.

Unique subsets in DFS order of the sorted `[1,1,2]`:

```text
[]
[1]
[1,1]
[1,1,2]
[1,2]
[2]
```

### 8.2. Deduplicating k-Combinations

Use the **same skip condition within a DFS call**:

```java
if (i > start && a[i] == a[i - 1]) {
    continue;
}
```

Only emit when `path.size()==k`. With `[1,1,2]`, `k=2`:

```text
[1,1]
[1,2]
```

This condition does not eliminate `[1,1]`, because the two `1`s are chosen at **two different depths**. It only prevents choosing "the second 1" as a starting branch in place of "the first 1" at the same depth, when both would produce the same value combination.

### 8.3. Deduplicating Permutations: Different from Subsets/Combinations

In permutations, every position can be chosen at any depth **as long as it is unused**. The skip rule is different:

```java
if (i > 0 && a[i] == a[i - 1] && !used[i - 1]) {
    continue;
}
```

After **sorting the input**, this rule means:

> If about to choose an element equal in value to its immediate predecessor in the sorted array, require that **the preceding copy was already chosen first** before permitting the current copy.

With `a=[1,1,2]`:

- At the root, position 0 is unused, so we cannot start with **position 1** which also holds 1: that branch would duplicate the branch starting with position 0.
- Once position 0 has been used at an earlier depth, position 1 is allowed at a subsequent depth, so `[1,1,2]` **remains valid**.
- Choosing `2` first is also valid; when reaching the `1`s, the rule preferring the earlier copy still eliminates duplicate value permutations.

Three unique value permutations:

```text
[1,1,2]
[1,2,1]
[2,1,1]
```

**Why not use `i>start` here?** Permutations have no `start` parameter restricting choices to increasing indices, as that would lose all reversed orderings. Instead, `used[]` tracks which elements are already in the permutation prefix.

### 8.4. Mathematical Model for Duplicate Elements

Suppose there are r distinct values, each appearing `f_1,\ldots,f_r` times, totaling `n=\sum f_i`.

- Number of **distinct value subsets**:

\[
\prod_{j=1}^r(f_j+1).
\]

For each value j, choose 0 to `f_j` occurrences of that value.

- Number of **distinct value permutations**:

\[
\frac{n!}{\prod_{j=1}^r f_j!}.
\]

- Number of **distinct k-element value combinations** is the coefficient of `x^k` in:

\[
\prod_{j=1}^r(1+x+x^2+\cdots+x^{f_j}).
\]

For example `[1,1,2]` has `f_1=2,f_2=1`:

\[
\text{Unique subsets}=(2+1)(1+1)=6,
\]

\[
\text{Unique permutations}=\frac{3!}{2!1!}=3.
\]

The coefficient of `x^2` in `(1+x+x²)(1+x)` equals 2, matching the two value combinations `[1,1]` and `[1,2]`.

**Remember:** these formulas count **value-distinct** results, unlike the **index-based** formulas `2^n`, `\binom nk`, and `n!`.

---

## 9. Search Tree Example and the Undo Process

Consider combinations `k=2` of `[1,2,3]`.

```text
                         []
                 /        |         \
             choose 1  choose 2   choose 3
               [1]       [2]        [3]
              /   \        \
           [1,2] [1,3]   [2,3]
            emit  emit    emit
```

In branch `[1]`:

1. Choose `2` → `path=[1,2]`.
2. Path has length k=2 → **copy** and emit `[1,2]`.
3. Return → **remove element 2**, leaving `path=[1]`.
4. Choose `3` → `path=[1,3]` → emit.
5. Return → remove 3, leaving `[1]`.
6. Return to root → remove 1, `path=[]`.
7. Choose `2` → continue branches emitting `[2,3]`.

If step 3 forgot to remove 2, before choosing 3 the path would become `[1,2,3]` and the program would be wrong. If forgetting to undo upon returning to the root, subsequent branches would contain elements from previous branches.

### 9.1. General Invariant

After every child DFS call returns, **the caller's state must be identical to before adding the decision that spawned that branch**.

For subsets and combinations, simply remove the element just `add`ed. For permutations, both remove the element from `path` and set `used[i]=false`. For swap-based permutations, swap back the original two positions.

### 9.2. Why Undo Cannot Be Arbitrary

Suppose choosing element i increments a `sum` variable:

```text
sum += a[i]
path.add(a[i])
DFS(...)
path.removeLast()
sum -= a[i]
```

If popping path without restoring sum, later branches will compute wrong sums. **Every state mutation must be undone**, not just changes to the list of chosen elements.

---

## 10. Java 17+ — Six Standalone Enumeration Functions

The complete program **`EnumerateBacktrackingDemo.java`** below provides six APIs:

1. `subsets` — all **index** subsets, without deduplicating equal-value results.
2. `combinations` — combinations of **k indices**, preserving input order within each result.
3. `permutations` — **positional** permutations, each position used once.
4. `uniqueSubsets` — **value-unique** subsets.
5. `uniqueCombinations` — **value-unique** k-combinations.
6. `uniquePermutations` — **value-unique** permutations.

The unique functions sort a **copy of the input**, leaving the original array untouched. The enumeration APIs store all solutions in RAM, suitable for **small examples**; for large n, design the streaming approach in Section 13.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class EnumerateBacktrackingDemo {

    // All index subsets. Duplicated values may be printed.
    public static List<List<Integer>> subsets(int[] input) {
        Objects.requireNonNull(input, "input");

        List<List<Integer>> result = new ArrayList<>();
        dfsSubsets(input, 0, new ArrayList<>(), result, false);
        return result;
    }

    // Unique value subsets. Input remains unchanged.
    public static List<List<Integer>> uniqueSubsets(int[] input) {
        Objects.requireNonNull(input, "input");

        int[] sorted = input.clone();
        Arrays.sort(sorted);

        List<List<Integer>> result = new ArrayList<>();
        dfsSubsets(sorted, 0, new ArrayList<>(), result, true);
        return result;
    }

    private static void dfsSubsets(
            int[] a,
            int start,
            List<Integer> path,
            List<List<Integer>> result,
            boolean unique) {

        result.add(new ArrayList<>(path));

        for (int i = start; i < a.length; i++) {
            if (unique && i > start && a[i] == a[i - 1]) {
                continue;
            }

            path.add(a[i]);
            dfsSubsets(a, i + 1, path, result, unique);
            path.remove(path.size() - 1);
        }
    }

    // Choose exactly k indices, without regarding their order.
    public static List<List<Integer>> combinations(
            int[] input, int k) {

        Objects.requireNonNull(input, "input");
        checkK(k, input.length);

        List<List<Integer>> result = new ArrayList<>();
        dfsCombinations(
                input, 0, k, new ArrayList<>(), result, false);
        return result;
    }

    // Choose exactly k values, with duplicate value results removed.
    public static List<List<Integer>> uniqueCombinations(
            int[] input, int k) {

        Objects.requireNonNull(input, "input");
        checkK(k, input.length);

        int[] sorted = input.clone();
        Arrays.sort(sorted);

        List<List<Integer>> result = new ArrayList<>();
        dfsCombinations(
                sorted, 0, k, new ArrayList<>(), result, true);
        return result;
    }

    private static void checkK(int k, int n) {
        if (k < 0 || k > n) {
            throw new IllegalArgumentException(
                    "k must be in [0, input.length]");
        }
    }

    private static void dfsCombinations(
            int[] a,
            int start,
            int k,
            List<Integer> path,
            List<List<Integer>> result,
            boolean unique) {

        if (path.size() == k) {
            result.add(new ArrayList<>(path));
            return;
        }

        int need = k - path.size();

        // If i > n - need, not enough positions remain.
        for (int i = start; i <= a.length - need; i++) {
            if (unique && i > start && a[i] == a[i - 1]) {
                continue;
            }

            path.add(a[i]);
            dfsCombinations(
                    a, i + 1, k, path, result, unique);
            path.remove(path.size() - 1);
        }
    }

    // All position permutations, including duplicate value lists
    // if the input contains equal values.
    public static List<List<Integer>> permutations(int[] input) {
        Objects.requireNonNull(input, "input");

        List<List<Integer>> result = new ArrayList<>();
        boolean[] used = new boolean[input.length];

        dfsPermutations(
                input, used, new ArrayList<>(), result, false);
        return result;
    }

    // Unique value permutations, using sorted order and used[].
    public static List<List<Integer>> uniquePermutations(
            int[] input) {

        Objects.requireNonNull(input, "input");

        int[] sorted = input.clone();
        Arrays.sort(sorted);

        List<List<Integer>> result = new ArrayList<>();
        boolean[] used = new boolean[sorted.length];

        dfsPermutations(
                sorted, used, new ArrayList<>(), result, true);
        return result;
    }

    private static void dfsPermutations(
            int[] a,
            boolean[] used,
            List<Integer> path,
            List<List<Integer>> result,
            boolean unique) {

        if (path.size() == a.length) {
            result.add(new ArrayList<>(path));
            return;
        }

        for (int i = 0; i < a.length; i++) {
            if (used[i]) {
                continue;
            }

            // Of equal values, choose earlier unused copy first.
            if (unique && i > 0
                    && a[i] == a[i - 1]
                    && !used[i - 1]) {
                continue;
            }

            used[i] = true;
            path.add(a[i]);

            dfsPermutations(a, used, path, result, unique);

            path.remove(path.size() - 1);
            used[i] = false;
        }
    }

    public static void main(String[] args) {
        int[] different = {1, 2, 3};
        int[] duplicate = {1, 1, 2};

        System.out.println(
                "Subsets: " + subsets(different));
        System.out.println(
                "Combinations k=2: "
                        + combinations(different, 2));
        System.out.println(
                "Permutations: " + permutations(different));

        System.out.println(
                "Unique subsets: " + uniqueSubsets(duplicate));
        System.out.println(
                "Unique combinations k=2: "
                        + uniqueCombinations(duplicate, 2));
        System.out.println(
                "Unique permutations: "
                        + uniquePermutations(duplicate));

        System.out.println(
                "Empty subsets: " + subsets(new int[0]));
        System.out.println(
                "Empty permutations: "
                        + permutations(new int[0]));
        System.out.println(
                "Combinations k=0: "
                        + combinations(different, 0));
        System.out.println(
                "Input unchanged: " + Arrays.toString(duplicate));
    }
}
```

Run with **JDK 17 or later**:

```bash
javac EnumerateBacktrackingDemo.java
java EnumerateBacktrackingDemo
```

**Exact output**, following DFS traversal order and Java's `List.toString()`:

```text
Subsets: [[], [1], [1, 2], [1, 2, 3], [1, 3], [2], [2, 3], [3]]
Combinations k=2: [[1, 2], [1, 3], [2, 3]]
Permutations: [[1, 2, 3], [1, 3, 2], [2, 1, 3], [2, 3, 1], [3, 1, 2], [3, 2, 1]]
Unique subsets: [[], [1], [1, 1], [1, 1, 2], [1, 2], [2]]
Unique combinations k=2: [[1, 1], [1, 2]]
Unique permutations: [[1, 1, 2], [1, 2, 1], [2, 1, 1]]
Empty subsets: [[]]
Empty permutations: [[]]
Combinations k=0: [[]]
Input unchanged: [1, 1, 2]
```

### 10.1. Why Each Function Is Correct

**`subsets`:** state `start` holds the minimum index allowed next. Results are recorded at every node. Every strictly increasing index sequence corresponds to one and only one DFS path.

**`combinations`:** same increasing-index mechanism, but records only at length k. The loop `i<=n-need` prunes branches with insufficient remaining elements, losing no complete combinations.

**`permutations`:** `used[]` marks chosen positions. Every leaf uses all n positions exactly once; each positional ordering leads to a unique DFS path.

**`uniqueSubsets` and `uniqueCombinations`:** input is sorted so equal values sit adjacent. The condition `i>start && a[i]==a[i-1]` prunes only duplicate branches at the **same depth**, still allowing multiple occurrences of that value from **different positions** at deeper depths.

**`uniquePermutations`:** input is sorted; if two equal copies exist, the rule `!used[i-1]` disallows a later copy from appearing before an earlier copy during selection. Choosing one canonical representative per value permutation prevents duplicate output.

### 10.2. Why Copy the Input?

Non-unique functions can traverse the input directly without modifying it. Unique functions need `Arrays.sort(sorted)` to bring equal values together, so they use:

```java
int[] sorted = input.clone();
Arrays.sort(sorted);
```

This keeps the original array unchanged. If the contract permits mutating the input, sorting in place saves a copy, though callers must be informed of that behavior.

### 10.3. API Returns List, Not Set

In `unique...`, "no duplicates" is guaranteed **by algorithm structure**, not by pushing all results into a `HashSet` and removing duplicates. This approach:

- Avoids generating masses of duplicate solutions in the first place.
- Preserves deterministic output order matching DFS on the sorted copy.
- Avoids storing both `Set` and `List` structures just to post-filter all results.

For problems with complex constraints, deduplicating via canonical states or memoization can make sense, but one should not assume using a `Set` to deduplicate **after generating everything** is always sufficiently efficient.

---

## 11. Output-Sensitive Complexity Analysis

Let `n` be the number of input positions, and `k` be the number of elements to pick for a combination.

### 11.1. Subsets

There are exactly:

\[
2^n
\]

positional subsets.

Merely traversing the tree visits `\Theta(2^n)` nodes. However, in the program, each node **copies path**. The total number of values placed into copies is:

\[
\sum_{S\subseteq\{0,\ldots,n-1\}}|S|
=n\,2^{n-1}
\quad(n\ge1).
\]

Because every position belongs to exactly half of all subsets, we get the bounds:

- **Time to generate and store all subsets:** `\Theta(n2^n)` for `n≥1` under element-level basic operations.
- **Memory if storing all:** `\Theta(n2^n)` for output elements (excluding `ArrayList` overhead).
- **Working memory when streaming one subset at a time:** `O(n)` for path and recursion stack, excluding output/callback memory.

For `n=0`, there is only **one empty subset**, constant cost.

### 11.2. k-Combinations

Number of results:

\[
\binom nk.
\]

Each result has length k, so **copying all results** requires at least:

\[
\Omega\left(k\binom nk\right)
\]

element write operations when `k>0`.

With the DFS algorithm pruned to enter only prefixes that can still complete k elements, the number of nodes and traversal cost are bounded on the same order by **maximum depth k** and the combination count. A useful phrasing:

- **Time:** `O((k+1)\binom nk)` for `0≤k≤n`, ignoring formatting output cost and assuming amortized constant `List` operations.
- **Working memory:** `O(k)` for chosen path and DFS stack, excluding input.
- **If storing all:** an additional `O((k+1)\binom nk)` result slots/references (including lists/metadata); element values alone take `\Theta(k\binom nk)`.

For `k=0` there is only one empty solution, taking `O(1)`. If `k=n`, there is only one combination, copying takes `\Theta(n)` time and output space.

**Caution:** `\binom nk` can grow massive even for moderate n when k is near n/2. For example, `\binom{30}{15}` already exceeds 155 million; `n=30` does not mean all combinations can fit in memory.

### 11.3. Permutations

There are `n!` positional permutations. Each solution has length n, so output alone requires:

\[
\Omega(n\cdot n!).
\]

With code using `used[]`, there are up to n candidate checks at each DFS node; total nodes are:

\[
\sum_{j=0}^{n}\frac{n!}{(n-j)!}=O(n!),
\]

and candidate scans across all nodes give an `O(n\cdot n!)` bound. Overall:

- **Time to generate and copy:** `\Theta(n\cdot n!)` for positive n.
- **Working memory:** `O(n)` for `used[]`, path, and stack.
- **If storing all results:** `\Theta(n\cdot n!)` output elements, excluding object metadata.

### 11.4. Unique Functions

When data has duplicates:

- Unique subsets have `\prod_j(f_j+1)` results.
- Unique permutations have `n!/\prod_j f_j!` results.
- Unique combinations of length k have result count equal to the `x^k` coefficient of `\prod_j(1+x+\cdots+x^{f_j})`.

However, because each DFS level may still **scan positions to check skip rules**, **one must not multiply the unique result count by result length and claim it as a tight time bound** for every implementation. The simple bound from the positional algorithm still applies as an upper bound, plus sorting time `O(n log(n+1))`; actual savings depend on the duplicate counts and loop structure.

With heavy duplication, representing by **value frequency** and choosing copy counts per value can reduce check overhead compared to scanning individual positions. That is a helpful advanced optimization when n is large yet the number of distinct value types r is small.

---

## 12. Backtracking with Frequencies: Another Option for Heavy Duplicates

If data has many duplicate elements, we can use arrays:

```text
values = [sorted distinct values]
count  = [occurrence count of each value]
```

Example `[1,1,1,2,2]`:

```text
values = [1,2]
count  = [3,2]
```

For **unique permutations**, at each depth:

1. Choose a value `values[j]` with `count[j]>0`.
2. Decrement `count[j]` by 1.
3. Append that value to path and recurse.
4. Undo: remove value from path and increment `count[j]` by 1.

```text
UNIQUE_PERM_WITH_COUNTS(values, count, path):
    if path.length == n:
        emit(copy(path))
        return

    for j from 0 to r-1:
        if count[j] == 0:
            continue

        count[j]--
        path.add(values[j])
        DFS(...)
        path.removeLast()
        count[j]++
```

Because each distinct value has only **one corresponding branch** in a state, the algorithm avoids spawning branches differing only in identities of equal copies.

For **unique subsets**, one can choose the occurrence count `t_j` for each value j, from `0` to `f_j`, then recurse to the next value. Every count tuple `(t_1,\ldots,t_r)` creates exactly one value multiset.

**Note:** choosing counts per value generates **value multisets**, not enumerating individual positional subsets. If the problem needs individual element identities, positional information must not be compressed away.

---

## 13. Streaming Enumeration and Resource Limits

`List<List<Integer>>` examples are convenient for learning, yet can consume huge RAM. When only needing to print each result, write to a file, or push into a pipeline, **emit each solution upon reaching a complete state**, rather than storing all solutions.

### 13.1. Using Consumer in Java

Below is an **illustrative snippet** to embed into an existing Java class; it is not a standalone program by itself:

```java
static void emitSubsets(
        int[] input,
        java.util.function.Consumer<java.util.List<Integer>> sink) {

    java.util.Objects.requireNonNull(input, "input");
    java.util.Objects.requireNonNull(sink, "sink");

    emitDfs(input, 0, new java.util.ArrayList<>(), sink);
}

private static void emitDfs(
        int[] input,
        int start,
        java.util.List<Integer> path,
        java.util.function.Consumer<java.util.List<Integer>> sink) {

    // Give the consumer a stable snapshot.
    sink.accept(new java.util.ArrayList<>(path));

    for (int i = start; i < input.length; i++) {
        path.add(input[i]);
        emitDfs(input, i + 1, path, sink);
        path.remove(path.size() - 1);
    }
}
```

If the consumer only prints without retaining results, memory for path and stack stays around `O(n)`, excluding output-system buffers. However, **time and output stream size remain exponential**: `2^n` records cannot be produced in polynomial time in n.

### 13.2. Stopping Early When Not All Solutions Are Needed

Sometimes a problem asks to:

- Find only **one** result satisfying constraints.
- Print at most `limit` results.
- Find the first result under a priority order.
- Check whether a solution **exists**.

Then DFS can be converted to return `boolean` to signal found/stop, or use a counter of emitted results. Ensure early stopping still **undoes state** across all active branches, especially when using `used[]` or swaps.

If an API promises to enumerate **all**, silently imposing a limit without notice produces an **incomplete** list. Clearly separate "all", "at most L solutions", and "one solution" modes.

### 13.3. Memory and Stack

- Maximum recursion depth is **n** for subsets/permutations; k for combinations.
- Java has a per-thread stack limit. With very large n, even when output count is capped, deep recursion can trigger `StackOverflowError`.
- Iterative enumeration via bitmasks, increasing combination indices, or next-permutation can partly avoid stack limits, though it does not reduce the **number of solutions to output**.
- Estimate **result count** before storing; if enormous, adjust requirements or compute only the count.

---

## 14. Other Enumeration Methods Beyond DFS

### 14.1. Subsets via Bitmask

If n is small enough and an integer type can represent the bits, iterate:

```text
for mask from 0 to (1<<n)-1:
    subset = []
    for i from 0 to n-1:
        if bit i of mask is set:
            subset.add(a[i])
    emit(subset)
```

Example n=3:

```text
mask 000 -> []
mask 001 -> [1]
mask 010 -> [2]
mask 011 -> [1,2]
mask 100 -> [3]
mask 101 -> [1,3]
mask 110 -> [2,3]
mask 111 -> [1,2,3]
```

This is **increasing mask order**, different from the DFS order in Section 4.

In Java, bounds must be checked:

- With `int`, `1<<n` has issues for large n; `1<<32` does not produce `2^{32}` because shift counts are masked.
- With `long`, more bits fit, yet iterating `2^n` results for large n remains infeasible.
- **Bitmasks do not automatically deduplicate by value**; they distinguish positions only.

### 14.2. Combinations via Increasing Indices

A k-combination can be represented by an index sequence:

\[
0\le c_0<c_1<\cdots<c_{k-1}<n.
\]

Start from:

```text
c = [0,1,...,k-1]
```

To generate the next combination in lexicographical index order:

1. Find the largest position p such that `c_p<n-k+p`.
2. Increment `c_p` by 1.
3. For all `j>p`, set `c_j=c_{j-1}+1`.
4. If no such p exists, we are at the last combination.

Example n=5,k=3:

```text
[0,1,2] -> [0,1,3] -> [0,1,4]
        -> [0,2,3] -> [0,2,4] -> [0,3,4]
        -> [1,2,3] -> [1,2,4] -> [1,3,4]
        -> [2,3,4]
```

This is an **iterative** enumeration, needing no DFS. It still generates exactly `\binom nk` results and needs `O(k)` memory for the active index array.

### 14.3. Next Lexicographical Permutation

If wanting **distinct value permutations** in lexicographical order, start from a **sorted ascending** copy and repeat `nextPermutation`:

1. Find the largest index i such that `a[i]<a[i+1]`.
2. If none exists, we are at the last permutation.
3. Find the largest j to the right with `a[j]>a[i]`.
4. Swap `a[i]` and `a[j]`.
5. Reverse the suffix after i.

Each step processes `O(n)` positions in the basic version. Starting from a non-decreasing sequence, this method generates each **distinct value permutation** once even when input has duplicate values, because the initial non-decreasing sequence and "next greater" rule never repeat a value representation.

**Difference from `used[]`:** `nextPermutation` generates permutations of the **sorted value sequence**, whereas `used[]` can generate **positional** permutations even when values repeat. Choose based on the problem contract.

### 14.4. When to Use Which Approach?

| Requirement | Typically suitable approach |
| --- | --- |
| All positional subsets, want DFS and easy constraints | `start + path` |
| All positional subsets, small n, want iterative loop | Bitmask |
| Exact k combinations, with pruning | DFS with `start` and `need` |
| Exact k combinations, just sequential index generation | Next-combination algorithm |
| Positional permutations | `used[]` or swap |
| Unique value permutations | Sort + `used[]` + skip, or `nextPermutation` |
| Heavy duplicate values | Value frequency table |
| Need count only | Combinatorial formula or counting DP |
| Need one valid solution | Backtracking with early stop |

---

## 15. Adding Constraints and Pruning to Backtracking Problems

The three pure generation problems are the foundation for many constrained search problems:

- Choosing a subset with sum equal to S.
- Choosing exactly k elements with sum at most B.
- Generating permutations satisfying adjacency conditions.
- Scheduling jobs with ordering constraints.
- Placing queens, matching pairs, selecting paths.

When adding constraints, branches can be pruned early if **proven unable to lead to a valid or better solution**.

### 15.1. A Safe Pruning Example

Suppose all input numbers are **non-negative**, we need a subset summing to **exact S**, and at a state the chosen sum is `current`.

If:

\[
current>S,
\]

then choosing additional non-negative numbers **cannot decrease the sum**, so the branch can be pruned immediately.

**However, if the input has negative numbers**, that condition no longer holds: a negative number chosen later could bring a sum above S back down to exact S. Thus pruning is sound only when the **non-negativity assumption is guaranteed**.

### 15.2. Upper/Lower Bounds When Choosing Exactly k

When choosing exactly k elements and still needing `need`, having fewer than `need` positions remaining is a **structural bound** independent of element values. This is why `i<=n-need` is always safe for combinations choosing increasing indices.

To prune further using minimum/maximum achievable sums, bounds must be proven from sorted values or remaining data. One cannot assume a bound from element count while ignoring negative values or extra constraints.

### 15.3. Backtracking Is Not Dynamic Programming

Backtracking **traverses decision branches** with undo; DP typically **merges equivalent states** to avoid recomputation. When required to **enumerate all solutions**, one cannot merely keep an optimal state value and drop other branches if those branches produce distinct results that must be printed.

Memoization/pruning can be combined with backtracking to check feasibility or reduce duplicate work, provided it does not drop distinct solutions the user asked to enumerate.

---

## 16. Proving the Three Algorithms via Invariants

### 16.1. Subsets

**Invariant:** path holds strictly increasing chosen positions before start. All elements eligible to be added next have index ≥start.

- **Soundness:** each position is chosen at most once, and the resulting list is a positional subset.
- **Completeness:** every subset has a unique increasing index list, so it has a corresponding selection path.
- **No positional duplicates:** the increasing index path of any subset is unique.
- **Termination:** each child call increases start and the input size is finite.

### 16.2. Combinations

**Invariant:** path has increasing indices, length not exceeding k.

- **Soundness:** emitted only when path has length exact k.
- **Completeness:** for any positional combination in increasing index order, at every depth enough positions remain to finish. Thus the pruning `i<=n-need` never discards its path.
- **No positional duplicates:** each increasing index tuple determines a unique branch.
- **Termination:** chosen element count increases at each recursion, capped at k.

### 16.3. Permutations

**Invariant:** `used[i]` is true iff position i is in path, each position appearing at most once.

- **Soundness:** when path has length n, it is an ordering of all n positions.
- **Completeness:** any positional ordering can be chosen step by step because at its step, the corresponding position is unused.
- **No positional duplicates:** two different positional orderings must diverge onto different branches.
- **Termination:** number of marked positions increases each step, up to n.

### 16.4. Proving Deduplication on Sorted Data

**Unique subset/combination:** equal-value positions appear consecutively. Within the same call, trying a later copy of a value not yet chosen in path produces value results already reachable from the first copy. Keeping the **first representative branch** for each value at a given depth suffices; remaining copies can still be chosen at subsequent depths.

**Unique permutation:** when equal copies sit adjacent, enforcing the order of using those copies **from smaller to larger index** ensures every value permutation has one index assignment matching this canonical rule, while index assignments differing only in the order of equal copies are pruned. Hence each value permutation is emitted once.

**Warning on the meaning of "unique":** if results must preserve element identities or IDs, value-based deduplication can **lose solutions regarded as distinct by the specification**.

---

## 17. Testing Edge Cases

| Input / requirement | Expected result |
| --- | --- |
| `a=[]`, enumerate subsets | `[[]]` |
| `a=[]`, combination k=0 | `[[]]` |
| `a=[]`, enumerate permutations | `[[]]` |
| `a=[5]`, subsets | `[[],[5]]` |
| `a=[5]`, combination k=1 | `[[5]]` |
| `a=[5]`, permutations | `[[5]]` |
| `a=[1,2,3]`, combination k=2 | `[[1,2],[1,3],[2,3]]` |
| `a=[1,2,3]`, combination k=0 | `[[]]` |
| `a=[1,2,3]`, combination k=3 | `[[1,2,3]]` |
| `a=[1,2,3]`, combination k=4 | Sample code throws exception since k>n |
| `a=[1,1,2]`, unique subsets | 6 value-distinct results |
| `a=[1,1,2]`, unique combinations k=2 | `[[1,1],[1,2]]` |
| `a=[1,1,2]`, unique permutations | 3 results |
| `a=[2,2,2]`, unique subsets | `[],[2],[2,2],[2,2,2]` — 4 results |
| `a=[2,2,2]`, unique permutations | `[[2,2,2]]` — 1 result |
| `a=[-1,0,1]`, permutations | 6 positional results, negative signs have no adverse effect |
| Null array input | Sample code throws `NullPointerException` with parameter message |

### 17.1. Property-Based Testing Instead of Text Comparison Only

If the input has n **distinct** elements:

- `subsets(a).size()==2^n`, within sizes where results can be materialized.
- `combinations(a,k).size()==\binom nk`.
- `permutations(a).size()==n!`.

For **each subset/combination**:

- Original indices must be increasing if stored alongside.
- No position used more than once.
- For combinations, element count must be exactly k.

For **each permutation**:

- Length exactly n.
- Every input position used exactly once.
- If duplicate values exist and only values are stored, verify the **frequency multiset** of the output matches the input multiset rather than checking a set of values.

For `unique...` functions:

- No two result lists are equal by value and canonical order.
- Total count matches the frequency formula or cross-checks against a simple Set-based algorithm on small inputs.
- Original input remains unchanged if specified by contract.

### 17.2. Randomized Oracle Testing

On small n (e.g., 0 to 8), generate random arrays with values in a narrow range `[-2,2]` to induce many duplicates:

1. Enumerate all **index** subsets via bitmask.
2. Filter subsets of size k to form the combination oracle.
3. Enumerate positional permutations via an independent algorithm such as swap.
4. Canonicalize value order when needed and use a Set for the **unique oracle**.
5. Compare the result set of the code under test against the oracle; do not require identical print order unless specified.
6. For every input, verify that unique functions truly leave the input unmodified.

This is **cross-algorithm testing**: an oracle on small n may be slow yet easy to verify. For large n, use properties rather than attempting to materialize all permutations in routine tests.

---

## 18. Common Pitfalls

1. **Confusing subset and permutation:** printing `[1,2]` and `[2,1]` as two distinct subsets.
2. **Confusing k-combination with unrestricted subset:** emitting paths shorter than k.
3. **Forgetting undo:** `path` or `used[]` from one branch leaks into the next.
4. **Storing path reference instead of a copy:** all results point to the same mutating list.
5. **Using increasing start for permutations:** prevents positions from being selected in reverse orders.
6. **Not advancing start for subset/combination:** allows reusing a position or emitting duplicate selections.
7. **Using `i>0 && a[i]==a[i-1]` to skip in subsets:** drops `[1,1]` when input has two `1`s.
8. **Using `i>start` for permutations:** fails to express the right deduplication rule since permutations use `used[]` rather than increasing index order.
9. **Applying duplicate-skip on an unsorted array:** equal values are not necessarily adjacent.
10. **Deduplicating with a Set after generating `n!` records:** already spent most of the time and RAM before filtering.
11. **Confusing duplicate values with distinct-ID elements:** value deduplication drops identity-distinct solutions.
12. **Not handling k=0:** missing the empty solution.
13. **Not handling empty input:** wrongly concluding the empty set has no subsets or no permutations.
14. **Returning `[]` instead of `[[]]`:** losing the single empty solution.
15. **Counting with `int` without checking overflow:** `n!` and `2^n` grow rapidly.
16. **Mixing search complexity and output cost:** listing n! permutations of length n takes at least `\Omega(n n!)` output operations.
17. **Unproven pruning:** pruning when sum exceeds target even when data has negative numbers.
18. **Mutating input by sorting without notice:** violates the contract to preserve the source array.
19. **Holding result lists in RAM for overly large n:** `OutOfMemoryError` or extreme runtime.
20. **Assuming DFS always gives lexicographical value order:** if input is unsorted, DFS order by index is not necessarily sorted by value.
21. **Not distinguishing enumerate-all from find-one:** stopping after the first solution when all are required.
22. **Swap permutations forgetting to swap back:** subsequent branches see a corrupted input order and emit wrong results.

---

## 19. Practical Problem-Solving Checklist

When encountering a "list ways to choose/arrange" problem, walk through this checklist:

1. **How many elements must be chosen?** Any number, exactly k, or all?
2. **Does order matter?** If yes, think permutation; if no, subset/combination.
3. **Distinguish by index or by value?** Do identical values with different IDs count as distinct solutions?
4. **Can an element be reused?** The three standard problems here **never** reselect the same position; if repetition is allowed, use a different algorithm.
5. **What state should be used?** `start` for increasing indices, `used[]` or swap for all orderings.
6. **When to emit results?** Every node for subsets, length k for combinations, length n for permutations.
7. **What are the undo steps?** List every mutated variable and restore all properly.
8. **Are there duplicate elements?** Sort a copy and apply the appropriate skip condition, or use a frequency table.
9. **Is any pruning proven safe?** E.g., insufficient remaining positions for combinations.
10. **What is the estimated solution count?** If huge, only count, stream, stop early per contract, or revisit requirements.
11. **How to test?** Empty input, k=0, duplicates, negatives, small n cross-checked against bitmask/swap.
12. **Is output order mandatory?** If so, ensure traversal/sorting order reflects the required rule.

---

## 20. Self-Check Exercises

**Exercise 1 — Definitions.** For `[1,2,3]`, list all positional subsets, 2-combinations, and full permutations. How many results in each group?

**Exercise 2 — Binary Tree.** Write pseudocode to generate subsets using "exclude/include" choices. Why are there `2^n` leaves? When should results be emitted to avoid duplicates?

**Exercise 3 — Combination Pruning.** With n=7,k=3, at the root what is the maximum first index i to try? If path already has length 2 and start=5, which i values can be tried to reach k=3?

**Exercise 4 — Duplicate Elements.** For `[1,1,2]`, list distinct value subsets, 2-combinations by value, and distinct value permutations. Compute counts using the frequency formulas.

**Exercise 5 — Skip Mistake.** Why does `if (i>0 && a[i]==a[i-1]) continue` lose `[1,1]` when enumerating unique subsets? What is the right condition?

**Exercise 6 — Unique Permutations.** Explain the meaning of `!used[i-1]` in the permutation skip condition with sorted input. What happens if dropping it while keeping only `used[i]`?

**Exercise 7 — Empty Results.** With n=0, how many subset results are there? Empty permutations? Combinations with k=0? Why does `[[]]` differ from `[]`?

**Exercise 8 — Complexity.** Why does an algorithm generating 2^n subsets **and copying each path** cost `\Theta(n2^n)` rather than merely `O(2^n)` for total output work? Similarly for n! permutations of length n.

**Exercise 9 — State Testing.** For a permutation function using `used[]`, write three invariants to check upon entering DFS and after backtracking.

**Exercise 10 — Stream vs. Store.** Is it necessary to store all permutations in `List<List<Integer>>` if the task is merely to print them sequentially to a file? What construct can emit each solution, and what is the auxiliary memory?

**Exercise 11 — Counting Without Enumerating.** Compute the number of 3-element combinations from 8 positions, subsets of 8 positions, and permutations of 8 positions. For very large n, which Java numeric type should be used for exact counts?

**Exercise 12 — Conditional Pruning.** A problem asks for a subset with sum S. If all numbers are non-negative, can we prune when current sum > S? What if negative numbers exist?

**Exercise 13 — Next Combination.** With n=5,k=3 and indices `[0,2,4]`, what is the next combination in lexicographical order? Why must indices after the incremented position be reset?

**Exercise 14 — Heavy Duplicates.** For `[2,2,2,5,5]`, how many distinct value subsets and distinct value permutations exist? What is the benefit of representing input as `values=[2,5], count=[3,2]`?

**Exercise 15 — Determining the Contract.** Data has two employees with different IDs who both scored 10. If the problem asks to list "all combinations of employees", may two results be deduplicated solely because their score lists match?

**Exercise 16 — Choosing a Method.** If a problem asks to choose exactly 4 elements regardless of order with a sum constraint, would you pick bitmask, `start` DFS, or permutation? Explain based on branch count and pruning.

### Suggested Answers

1. There are `2³=8` subsets, `\binom32=3` combinations for k=2, and `3!=6` permutations. Full lists are in Sections 1 and 10.
2. Each i has two independent branches (include or exclude), producing `2^n` leaves. Emit only at `i==n` so each complete decision emits once.
3. At root `need=3`, try only `i≤7-3=4`. When path length is 2, `need=1`, `start=5`, try i=5 and i=6.
4. Unique subsets: `[],[1],[1,1],[1,1,2],[1,2],[2]`; k=2 combinations: `[1,1],[1,2]`; permutations: `[1,1,2],[1,2,1],[2,1,1]`. Counts are 6, 2, 3 respectively.
5. That condition drops every subsequent copy of value 1, even when two copies must be chosen across two depths. Use `i>start && a[i]==a[i-1]` on the sorted array.
6. It allows choosing a duplicate value copy **only after** the preceding copy is already used, fixing the ID assignment of equal copies. Dropping it generates multiple distinct positional permutations with duplicate value sequences.
7. Each case has **one** empty solution, so the result list is `[[]]`. `[]` means zero solutions.
8. There are n2^{n-1} value entries written when copying all subsets; for n! permutations of length n, there are n·n! values to emit. Output cost cannot be ignored.
9. Count of true entries in used equals path.size; no position is chosen twice; after undo, path and used match their pre-branch state.
10. Not needed. Use a callback/Consumer, iterator, or write each copy directly to output; stack and path take about `O(n)` auxiliary memory excluding output buffers.
11. `\binom83=56`, `2^8=256`, `8!=40320`. For large counts, use `BigInteger` instead of `int`/`long` when overflow is unacceptable.
12. With all non-negative numbers, sum can only stay the same or increase, so current>S cannot reach S. With negatives, that conclusion is unsafe.
13. `[0,3,4]`. Find the rightmost incrementable position and reset the tail to the smallest consecutive indices greater than the incremented value to preserve increasing order without skipping combinations.
14. Unique subsets `(3+1)(2+1)=12`; unique permutations `5!/(3!2!)=10`. Frequency representation avoids trying equal-value copies as separate equivalent branches.
15. **No.** Two employees with different IDs are distinct entities; matching scores do not make employee combinations the same result when the contract distinguishes identity.
16. Choose DFS with `start` and `path` of length k=4 so no duplicate-order permutations are generated, branches with insufficient positions can be pruned, and proven sum bounds can apply. Bitmask is valid but checks many subsets not of size 4; permutation creates redundant orderings.

---

## Key Takeaways

**Enumerating subsets, combinations, and permutations** shares the **choose → explore → undo** pattern, differing in state and emission conditions:

- **Subsets:** each position is included or excluded, `2^n` results; `start` DFS emits at **every node**.
- **k-Combinations:** choose exactly k positions in **increasing index order**, `\binom nk` results; emit only at depth k, pruning when remaining positions are insufficient.
- **Permutations:** choose all n positions in **all orders**, `n!` results; use `used[]` or swap, emitting only at depth n.
- **Duplicate data:** distinguish **position/ID** from **value**; for unique output, subsets/combinations use `i>start && a[i]==a[i-1]` on sorted data, while permutations use `used[]` combined with `i>0 && a[i]==a[i-1] && !used[i-1]`.
- **Correctness:** maintain invariants, undo all changes, copy path on emission; prove completeness and uniqueness per contract.
- **Limits:** result counts grow exponentially/factorially; account for **output cost** and choose streaming or counting when storing all is unnecessary.
