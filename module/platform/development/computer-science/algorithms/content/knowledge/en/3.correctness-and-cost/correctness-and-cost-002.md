# Induction on Input Size and Solution Structure

> **Topic:** Computer Science Algorithms → Correctness and Cost.  
> **Goal:** Know how to write correctness proofs for algorithms based on input size, data structure, and solution structure; identify the necessary induction hypothesis, termination, and responsibility of the combine step.

## 1. What Does Induction Prove?

Running an algorithm on a few test datasets only shows that those datasets yield expected results. A **correctness proof** must guarantee that the conclusion holds for *every input satisfying the preconditions*. Induction is the natural tool when the solution to a problem is built from solutions to smaller problems.

A recursive algorithm typically has three layers that need explanation:

1. **Base case:** the smallest problem is handled directly and correctly.
2. **Recursive step:** every subcall receives a smaller and valid problem, so it is permitted to use the conclusion of the induction hypothesis.
3. **Result construction step:** combine the results of subcalls in a way that guarantees the postcondition of the larger problem.

Saying "the recursive calls are correct so the whole algorithm is correct" misses step 3. For example, even if both halves of an array are already sorted properly, a merge function that drops an element is still wrong.

Three concepts must be kept separate:

- **Partial correctness:** if the algorithm terminates, the output satisfies the specification.
- **Termination:** every valid run finishes in a finite number of steps.
- **Total correctness:** both partial correctness and termination.

An algorithm that always terminates can still return wrong answers; an algorithm that only returns right answers when it terminates can still loop infinitely. Furthermore, **time/space complexity** is a separate issue: a correct and terminating algorithm may not be fast enough.

## 2. How to State the Induction Predicate

Suppose `solve` processes inputs of nonnegative integer size `n`. We commonly choose the statement:

> `P(n)`: For **every** valid input of size `n`, `solve` terminates and returns the correct result according to the specification.

The word **"every"** is critical. A recursive input is often a subsegment not starting at `0`, a subtree not having the shape of the root tree, or a DP state different from the initial state. The induction hypothesis can only be applied if the statement is sufficiently general.

### 2.1. Ordinary Induction

- **Base case:** prove `P(0)` or `P(1)` depending on the input domain.
- **Hypothesis:** assume `P(k)` holds.
- **Step:** use `P(k)` and the algorithm's structure to prove `P(k+1)`.

This style fits when a size `k+1` problem depends only on a size `k` problem. If the formula relies on `n-1` and `n-2`, sufficient base cases and hypotheses are needed.

### 2.2. Strong Induction

- **Base case:** prove all smallest cases.
- **Hypothesis:** assume `P(m)` holds for **all** valid sizes `m < n`.
- **Step:** from the correct solutions of problems with sizes smaller than `n`, prove `P(n)`.

This is a convenient presentation for divide-and-conquer, dynamic programming, and tree recursion where branches have different sizes. Ordinary and strong induction are equivalent in proof power for statements over natural numbers; the main difference lies in convenience when expressing the hypothesis.

### 2.3. Choosing a Decreasing Measure

"Size" does not have to be a variable named `n`. For example:

| Problem | Measure for induction / termination proof |
|---|---|
| Processing array `[lo, hi)` | Number of elements `hi - lo` |
| Binary search | Length of uneliminated domain `hi - lo` |
| Recursion on a tree | Number of subtree nodes or subtree structure |
| Splitting a sequence into smaller segments | Length of each subsegment |
| State-space problem | Number of remaining decisions, or a directed state ordering |
| Multi-parameter recursion | Nonnegative sum or parameter tuple under a bounded-below lexicographic order |

The measure used to prove termination must **strictly decrease in every recursive call**, belonging to a set with no infinite descending chains (such as nonnegative integers). If an algorithm calls the exact same state again, induction cannot be invoked on that state.

## 3. Induction on Length: Sum of an Array Segment

Problem: given an array `a` and a half-open segment `[lo, hi)`, return the sum of elements from index `lo` to `hi-1`. An empty segment has sum `0`.

Save as **RangeSumProof.java**:

```java
public class RangeSumProof {
    static long sum(int[] a, int lo, int hi) {
        if (a == null || lo < 0 || hi < lo || hi > a.length) {
            throw new IllegalArgumentException("Invalid array range");
        }
        if (lo == hi) {
            return 0L;
        }
        return (long) a[lo] + sum(a, lo + 1, hi);
    }

    public static void main(String[] args) {
        int[] a = {4, -1, 7};
        System.out.println("Sum: " + sum(a, 0, a.length));
        System.out.println("Empty: " + sum(a, 1, 1));
    }
}
```

```bash
javac -encoding UTF-8 RangeSumProof.java
java RangeSumProof
```

```text
Sum: 10
Empty: 0
```

**Statement:** `P(n)` states that for every array and every valid segment of length `n = hi-lo`, `sum(a, lo, hi)` returns the exact sum of the elements on that segment.

**Base case (`n=0`):** `lo==hi`, returns `0`, matching the sum of an empty segment.

**Induction hypothesis:** `P(n-1)` holds for every segment of length `n-1`.

**Step (`n>0`):** the function returns `a[lo] + sum(a, lo+1, hi)`. The subsegment `[lo+1, hi)` is still valid and has `n-1` elements. By the hypothesis, the subcall returns the exact sum from `a[lo+1]` to `a[hi-1]`. Adding `a[lo]` gives the desired sum. Thus `P(n)` holds.

**Termination:** on each call, `hi-lo` decreases by exactly `1`, eventually reaching `0`.

**Cost:** each call performs `O(1)` work outside the subcall; `T(n)=T(n-1)+O(1)`, so time is `O(n)` and call stack space is `O(n)`.

**Lesson:** if the statement were stated only for segments of the form `[0,n)`, the hypothesis would not be strong enough to apply to `[lo+1,hi)`. When proving an algorithm, you must choose a postcondition that matches the **actual arguments passed to subcalls**.

## 4. Structural Induction on Recursive Data

**Structural induction** is suitable when data is built from smaller components of the same kind. A finite binary tree consists of:

- `Empty`: an empty tree; or
- `Node(value, left, right)`: a root and two finite subtrees.

To prove property `Q(t)` holds for **every** tree `t`, proceed as follows:

1. Prove `Q(Empty)`.
2. Assume `Q(left)` and `Q(right)` hold, and prove `Q(Node(value,left,right))`.

The two subtrees do not need to have equal size. This is induction on **how the tree is constructed**, which can be equivalently written as strong induction on the number of nodes.

### 4.1. Example: Counting Nodes

Save as **TreeSizeProof.java** (using `record` available in Java 17):

```java
public class TreeSizeProof {
    record Node(int value, Node left, Node right) {}

    static int size(Node tree) {
        if (tree == null) {
            return 0;
        }
        return 1 + size(tree.left()) + size(tree.right());
    }

    public static void main(String[] args) {
        Node tree = new Node(
            8,
            new Node(3, null, null),
            new Node(10, new Node(9, null, null), null)
        );
        System.out.println("Nodes: " + size(tree));
        System.out.println("Empty nodes: " + size(null));
    }
}
```

```bash
javac -encoding UTF-8 TreeSizeProof.java
java TreeSizeProof
```

```text
Nodes: 4
Empty nodes: 0
```

Example tree:

```text
      8
     / \
    3  10
       /
      9
```

**Statement `Q(t)`:** `size(t)` returns the exact number of nodes in finite tree `t`.

- **Base case:** the empty tree has `0` nodes; the function returns `0`.
- **Hypothesis:** the function counts the nodes of `left` and `right` accurately.
- **Structural step:** a `Node` tree has `1` root, the nodes of the left subtree, and the nodes of the right subtree. These three parts are disjoint. Therefore `1 + size(left) + size(right)` is the node count of the entire tree.

**Termination:** on a finite tree, each call receives a proper subtree; depth decreases along paths from root to leaves. For `N` nodes, time is `O(N)` and stack space is `O(h)` where `h` is tree height (`O(N)` for a skewed tree).

**Required precondition:** the data must actually be a finite tree, not a graph with cycles; if a node points back to an ancestor, this recursive code may fail to terminate. For extremely large trees, representing the result with `int` must also be checked for bounds.

Structural induction is also used for expression syntax trees, recursive linked lists, JSON/AST, and other algebraic data types. For types with multiple node variants, there must be a **proof case for each constructor**.

## 5. Divide and Conquer: Proving the Combine Step Too

For merge sort, each call splits a segment into two halves, sorts both halves, and then merges them. A complete correctness statement needs **both properties**:

1. The resulting segment is sorted in nondecreasing order.
2. The resulting segment contains the **exact original multiset of elements**, including the multiplicity of each value; positions outside the segment remain unchanged.

If only the first property were proven, a program replacing all elements with `0` could still satisfy "nondecreasing" while completely failing to sort properly.

Save as **MergeSortProof.java**:

```java
import java.util.Arrays;

public class MergeSortProof {
    static void mergeSort(int[] a) {
        int[] buffer = new int[a.length];
        sort(a, buffer, 0, a.length);
    }

    // The segment under consideration is [lo, hi).
    static void sort(int[] a, int[] buffer, int lo, int hi) {
        if (hi - lo <= 1) {
            return;
        }

        int mid = lo + (hi - lo) / 2;
        sort(a, buffer, lo, mid);
        sort(a, buffer, mid, hi);

        int i = lo, j = mid, write = lo;
        while (i < mid && j < hi) {
            if (a[i] <= a[j]) {
                buffer[write++] = a[i++];
            } else {
                buffer[write++] = a[j++];
            }
        }
        while (i < mid) buffer[write++] = a[i++];
        while (j < hi) buffer[write++] = a[j++];

        System.arraycopy(buffer, lo, a, lo, hi - lo);
    }

    public static void main(String[] args) {
        int[] a = {5, -1, 5, 2, 0};
        mergeSort(a);
        System.out.println(Arrays.toString(a));
    }
}
```

```bash
javac -encoding UTF-8 MergeSortProof.java
java MergeSortProof
```

```text
[-1, 0, 2, 5, 5]
```

### 5.1. Proof by Strong Induction on Length

Let `P(n)` be:

> For every array and valid segment `[lo,hi)` with `hi-lo=n`, `sort(a,buffer,lo,hi)` terminates, produces a nondecreasing segment, preserves the multiset of elements, and does not alter values outside the segment.

**Base cases `n=0` or `n=1`:** the segment is already sorted and the function leaves the data unchanged.

**Hypothesis:** `P(k)` holds for all `k<n`.

**Step `n>=2`:**

1. `mid` splits the segment into two segments of length `floor(n/2)` and `ceil(n/2)`. Both are between `1` and `n-1`, so the hypothesis applies.
2. After the two recursive calls, each half is ordered and contains the exact elements of its initial half.
3. During merging, the two pointers `i` and `j` point to the smallest unpicked element of each half. Choosing the smaller element at the two fronts means choosing the smallest unpicked element of the **entire** segment.
4. Each merge step copies only one element and advances exactly one pointer; the trailing loops copy all remaining elements. Thus no element is lost or duplicated.
5. `System.arraycopy` writes only into `[lo,hi)`. The result is both sorted and element-preserving, so `P(n)` holds.

**Merge loop invariant:** the written portion of `buffer` is always the elements taken from the two halves, in exact counts, and in nondecreasing order. This invariant proves the **combine step** on which the higher-level induction relies.

**Termination:** for `n>=2`, both calls are strictly smaller than `n`, and the `while` loops advance pointers finitely.

**Cost:** `T(n)=T(floor(n/2))+T(ceil(n/2))+O(n)`, giving `O(n log n)` time. The buffer of size `n` uses `O(n)` auxiliary memory; stack depth is `O(log n)`. The time recurrence must be proven separately from the correctness statement about the result.

## 6. Induction on the Structure of an Optimal Solution

In dynamic programming, states typically describe subproblems, but **why does the transition formula give an optimal solution?** The argument must pass through how a *complete solution* is constructed.

Example: given **positive** integer coin denominations, each usable an unlimited number of times, find the fewest coins needed to make sum `x`. Let `OPT(x)` be the minimum number of coins, or `+∞` if `x` cannot be formed.

Formula:

- `OPT(0) = 0`.
- For `x > 0`, `OPT(x) = 1 + min { OPT(x-c) | c is a denomination, c <= x }`; using the convention `1 + ∞ = ∞`.

### 6.1. Why Is the Recurrence Correct? Two Directions Are Needed

**Solution construction direction:** given a denomination `c` and an optimal solution for `x-c`, adding one coin `c` produces a valid solution for `x`, so `OPT(x)` is no larger than the coin count of any finite candidate formed this way.

**Solution coverage direction:** given any optimal solution for `x>0` using `k` coins, pick one coin `c` from that solution. Removing that coin leaves a solution for `x-c` with `k-1` coins. Since `OPT(x-c) <= k-1`, the candidate `1+OPT(x-c) <= k=OPT(x)`. Thus the `min` considers an option at least as good as the optimal solution.

Both directions together imply equality in the formula. If no solution exists, there is no decision `c` leading to a feasible substate, so the value is `∞`. The **positive denomination** condition ensures `x-c<x`, serving as the anchor for both induction and termination.

### 6.2. Why Is Filling the DP Table Correct?

Suppose we compute `dp[0]`, `dp[1]`, ..., `dp[W]` sequentially using the formula above:

- Base case: `dp[0]=0=OPT(0)`.
- Strong induction hypothesis: `dp[y]=OPT(y)` for all `0<=y<x`.
- Step: all `c>0` so `x-c<x`; by the hypothesis, each `dp[x-c]` is already correct. The `min` operation in code therefore evaluates the right-hand side of the recurrence accurately, yielding `OPT(x)`.

Thus, the proof has **two layers**: (1) the formula models all optimal solutions; (2) the program evaluates the formula accurately in state order.

**Counterexample for greedy:** with coins `{1,3,4}` and sum `6`, picking the largest coin first yields `4+1+1` (3 coins), whereas optimal is `3+3` (2 coins). Induction cannot rescue a wrong transition formula or a strategy that arbitrarily discards possibilities.

**Model limitations:** if each coin can be used at most once, the state must include the index of remaining available items/coins. The formula above describes the *unlimited-use* problem and cannot be applied verbatim to the 0/1 version. If "infinity" is represented by a large integer in code, overflow in `+ 1` must be avoided.

## 7. Binary Search: Invariant and Decreasing Measure

Recursion on size is not the only way to express induction. For loops, an **invariant** is a statement that holds after any number of steps, proven by induction on the iteration count. A decreasing measure supplements the termination proof.

Example: find the first index where `a[i] >= target` in an array already **sorted in nondecreasing order**. If none exists, return `a.length`.

Save as **LowerBoundProof.java**:

```java
public class LowerBoundProof {
    static int lowerBound(int[] a, int target) {
        int lo = 0;
        int hi = a.length;

        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (a[mid] < target) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }
        return lo;
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 2, 2, 5, 9};
        System.out.println(lowerBound(a, 2));
        System.out.println(lowerBound(a, 4));
        System.out.println(lowerBound(a, 10));
    }
}
```

```bash
javac -encoding UTF-8 LowerBoundProof.java
java LowerBoundProof
```

```text
1
4
6
```

**Invariant at the start of each iteration:**

- Every position with index `i < lo` holds a value `< target`.
- Every position with index `i >= hi` holds a value `>= target`.

**Initialization:** `lo=0`, `hi=n`; both excluded regions are empty, so the invariant holds.

**Maintenance:** if `a[mid]<target`, because the array is ordered, all elements from `lo` to `mid` are smaller than `target`; setting `lo=mid+1` is safe. Conversely, if `a[mid]>=target`, all elements from `mid` to `hi-1` are `>=target`; setting `hi=mid` is safe.

**Termination:** when `lo<hi`, `mid` lies in `[lo,hi)`, and both branches decrease `hi-lo` by at least `1`. Eventually `lo==hi`.

**Correctness at termination:** elements before `lo` are all `<target`, and elements at/after `hi` are all `>=target`; since `lo==hi`, this is the first position satisfying the condition, or `n` when none exists.

**Cost:** `O(log(n+1))` time, `O(1)` space. If the input is unsorted, the step deducing "this entire half shares the same relation" breaks down, so the proof does not apply.

## 8. Situations Requiring Strengthening the Statement

**Statement too weak:** "Merge sort creates an ordered segment" is insufficient if data preservation is required. Strengthen the statement to "ordered, is a permutation of the initial segment, and does not write outside the segment."

**Wrong quantifier:** knowing an algorithm works for *one* array of length `n-1` does not allow deducing it works for every subsegment; the hypothesis must hold for all valid inputs of the same size.

**Precondition not preserved:** a function proven on sorted arrays recursively passes an unsorted array; or a recurrence requires positive denominations yet allows `0`.

**Subproblem not strictly smaller:** a faulty quicksort partition may recurse on the exact original segment; then both length induction and the termination proof fail.

**Missing base case:** a function is tested for `n=1`, yet valid inputs include `n=0`; the empty branch may cause invalid access or infinite recursion.

**One-directional optimality argument:** finding a way to build *a valid solution* does not prove it is the best solution. For `min` or `max` formulas, you must prove that every optimal solution is represented by at least one branch of the formula.

**Conflating correctness with cost:** proving subcalls are correct does not automatically imply `O(n log n)`. You must count calls, combine-step cost, and memory. An `O(2^n)` algorithm can still be completely correct.

**Graphs with cycles:** "recursing to an adjacent vertex" does not obviously reduce size. For DFS, a visited state is needed, and you must prove each vertex/edge is processed finitely many times.

**Mutual recursion:** two functions `f` and `g` calling each other require proving a shared measure decreases across every branch, or simultaneous induction on the statements of both functions.

**Execution failures:** a proof over mathematical integers does not prevent `int` overflow, `null` exceptions, out-of-bounds indices, or deep recursion causing `StackOverflowError`. State preconditions and environment limits when needed.

## 9. Map for Choosing a Proof Method

| Algorithm pattern | Usually suitable induction style | Crucial part to prove |
|---|---|---|
| Recursion reducing by one element | Induction on size `n` | Adding the element restores the right answer |
| Divide-and-conquer on arrays | Strong induction on length | All branches are smaller and merging is correct |
| Tree data, AST | Structural induction by constructor | Empty case and each node variant |
| DP by sum/index | Strong induction on state order | Transition formula is accurate, omits no solutions |
| Combinatorial optimization | Decomposition of solution structure | Every optimal solution is considered, candidates are valid |
| Search loop | Invariant over iteration count | Initialization, maintenance, conclusion upon exit |
| Multi-variable recursion | Finite measure / lexicographic order | Every call is strictly smaller |

Do not force every proof into a single template. If the program processes a **tree structure**, induction by constructor is usually easiest to read. If the algorithm builds an **optimal solution**, you must describe the decisions forming the solution. If the algorithm uses a **loop**, a loop invariant is usually the most direct approach.

## 10. Practical Workflow for Proving an Algorithm

1. **Specify:** which inputs are valid, and what properties must the output satisfy? Explicitly handle empty inputs, duplicates, missing solutions, negative values, and index ranges.
2. **Choose a measure:** segment length, node count, unprocessed states, or solution structure; verify every subcall strictly decreases it.
3. **Write the predicate `P(n)` or `Q(t)`:** quantify over **all valid inputs**, and include all properties needed for the combine step.
4. **Check base cases:** cover all minimal cases; do not silently skip `n=0` if valid.
5. **State the hypothesis:** specify clearly which sizes/subtrees the conclusion can be invoked on.
6. **Prove the step:** describe subcalls, merging, invariants, or final solution decisions; ensure all valid solutions are covered if optimizing.
7. **Prove termination:** the decreasing measure is bounded below; for loops, identify the progress variable and exit condition.
8. **Compute cost:** set up a time recurrence or count states, edges, and operations; analyze memory/stack.
9. **Cross-check against code:** do data types, indices, comparison operators, and overflow behavior match the reasoning?
10. **Test counterexamples:** empty, single-element, all-equal elements, arrays with negatives, skewed trees, cyclic graphs, and large boundary arrays.

### Short Self-Check Exercises

**A. Counting leaves of a binary tree.** Define: an empty tree has `0` leaves; a node with no children has `1` leaf; a node with at least one child has leaves equal to the sum of its children's leaves. Use structural induction to prove the counting program is correct. Notice that the leaf-node case is a **separate structural base case** in the calculation, even though the constructor is still `Node`.

**B. Finding max in a nonempty segment.** State `P(n)` for every segment of length `n>=1`, base case `n=1`, step `max(a[lo], max(rest))`. Do not use a default value `0` because the array may contain only negative numbers.

**C. Counting ways to climb 1 or 2 steps up stairs.** With `ways(0)=1`, `ways(1)=1`, `ways(n)=ways(n-1)+ways(n-2)` for `n>=2`: prove by partitioning all paths by the **last** step, then use strong induction to prove the DP table computes accurately. The last-step groups must be disjoint and cover all paths.

**D. Spotting a flawed proof.** A quicksort recurses on a segment of the same length as the original when elements are duplicated. Can we say "by induction on `n`, the program terminates"? No: the subcall is not smaller than `n`, so the induction hypothesis cannot be applied.

**Learning conclusion:** an inductive algorithm proof must answer: **what holds at the base case, why subproblems fall within the proven domain, why subresults combine into the global result, and what guarantees the algorithm terminates**. Once those conditions are clear, complexity analysis rests on a solid foundation.
