# Designing Return Values to Carry Sufficient Combine Information in Divide and Conquer

A recursive call does not have to return only the **final answer of a subrange**. In many **divide-and-conquer** algorithms, to combine two sub-results into the parent range's answer, each branch must also return **auxiliary information**: total sum, boundaries, height, best prefix, best suffix, constraint state, or another summary.

**Core principle:** A subproblem's return value must be a *sufficient summary* for combining. If you keep only the local answer and discard information about how the subrange interacts with the rest of the array or tree, the combine function cannot deduce the correct answer for the parent.

This lesson explains how to choose return state, prove combine formulas, handle boundaries, and apply the idea through two classic examples:

1. **Maximum subarray:** each branch returns the total range sum, best prefix, best suffix, and best subarray.
2. **Binary tree diameter:** each branch returns both height and diameter simultaneously.

These two examples show that the same mindset applies equally to **splitting arrays** and **branching trees**.

## 1. Looking at the Structure of a Divide-and-Conquer Algorithm

A divide-and-conquer problem typically has three parts:

- **Divide:** split a problem of size `n` into smaller subproblems.
- **Conquer:** solve each subproblem, usually recursively.
- **Combine:** use the subproblem results to construct the larger problem's result.

A general template:

~~~text
solve(problem):
    if problem is a base case:
        return summaryBase(problem)

    leftProblem, rightProblem = split(problem)
    leftSummary  = solve(leftProblem)
    rightSummary = solve(rightProblem)

    return combine(leftSummary, rightSummary)
~~~

In this template, the return type does not need to match the type of the **final answer**. The `solve` function can return a **multi-field record/tuple**, while the outer wrapper extracts only the field requested by the caller.

Distinguish clearly between:

- **Output answer:** the final value the problem asks for, such as the maximum sum.
- **Combine state:** the information propagated upward to compute both the answer and the fields needed at higher levels.
- **Underlying data:** the array or tree is passed or accessed within valid bounds; the return state should avoid copying raw data unless necessary.

The design goal is not "return as much as possible", but rather to return **just enough information**, with suitable size and combine cost.

## 2. Why Returning Only the Local Answer Can Fail

Consider the **maximum non-empty contiguous subarray sum** problem. For each range, you might know the maximum subarray sum *lying entirely inside that range*. Yet when joining two halves, the parent's optimal segment may **start in the left half and end in the right half**.

Example:

~~~text
Left:  [ 4, -1]
Right: [ 2,  1]

Answer inside left:   4
Answer inside right:  3
Answer for whole:     6 from [4, -1, 2, 1]
~~~

If both branches return only **`bestLeft = 4`** and **`bestRight = 3`**, the parent has no way to tell whether a segment crossing the split point sums to 6. To compute the boundary-crossing segment, you need:

- **The maximum-sum suffix of the left half.**
- **The maximum-sum prefix of the right half.**

And so the parent can compute its own prefix/suffix when later merged with another range, you also need the **total sum of each half**.

Another example is **binary tree diameter**: knowing only the diameters of the left and right subtrees is not enough. The longest path in the parent tree can run from the deepest node in the left subtree, **through the root**, to the deepest node in the right subtree; thus you also need the **height of each subtree**.

Both counterexamples prove: **"being able to answer for a subrange" does not mean "being able to combine at the parent."**

## 3. A Systematic Method for Designing a Sufficient Summary

You can approach this systematically using five questions.

### Question 1 — What Forms Can the Parent's Answer Take?

Classify every possibility so nothing is missed. For maximum subarray, the parent's answer either:

1. Lies **entirely in the left half**.
2. Lies **entirely in the right half**.
3. **Crosses the boundary** between the two halves.

For tree diameter, the longest path lies in the left subtree, in the right subtree, or passes through the current root node.

Only after classifying every case should you decide what data must be returned from child branches.

### Question 2 — To Compute Each Case, What Does the Parent Need?

Write the combine formulas first, then list every quantity the formulas read from the children.

- To compute the **boundary-crossing candidate**: need left's best suffix + right's best prefix.
- To compute the **parent's best prefix**: need left's prefix, left's total sum, and right's prefix.
- To compute the **parent's best suffix**: need right's suffix, right's total sum, and left's suffix.
- To compute the **path through the tree root**: need left and right heights.

If a formula tries to read elements outside the returned state, that signals you need to **add a field** or accept rescanning the data (which can raise complexity).

### Question 3 — Is the State Closed Under Combining?

**Closure under combine** means: combining two valid summaries must produce **a summary with the exact same structure and meaning** for the parent.

For instance, if a subrange result has `(total, prefix, suffix, best)`, then `combine` must compute **all four fields** for the larger range, not just `best`. That lets results continue combining at higher levels without knowing how branches were split underneath.

### Question 4 — How Are Base Cases, Empty Ranges, and Ties Defined?

You must decide:

- Does the problem allow **empty subarrays**? If not, on an all-negative array the answer must be the **largest (least negative) negative number**, never `0` by default.
- What does an empty array return: a sentinel value, `Optional`, `null`, or an exception?
- When multiple candidates tie in quality, **which position** wins: earliest start, shortest length, earliest end, or arbitrary?
- What is the state of a `null` tree node? Is height measured by **nodes** or **edges**?

A sound formula with mismatched conventions across layers often causes off-by-one bugs.

### Question 5 — How Expensive Is Combining?

If a summary has **constant size** and `combine` uses only `O(1)` operations, halving an array leads to the recurrence:

**`T(n) = 2T(n/2) + O(1) = O(n)`**.

If `combine` has to rescan a range of length `n` at each level, the recurrence becomes:

**`T(n) = 2T(n/2) + O(n) = O(n log n)`**.

Keeping a few extra fields can drop complexity by **an entire factor**, not just make code cleaner.

## 4. Main Example: Maximum Subarray

Given an integer array `a[0..n−1]`, find a **non-empty contiguous subarray** `a[L..R−1]` with the largest sum, using half-open indices **`[L, R)`**.

Example:

~~~text
a = [4, -1, 2, 1, -5, 4]
     0   1  2  3   4  5

Best subarray: [0,4) = [4, -1, 2, 1]
Maximum sum:   4 - 1 + 2 + 1 = 6
~~~

The convention **disallows empty subarrays**. For `a = [-8, -3, -6, -2, -5, -4]`, the answer is **`−2` at `[3,4)`**, not `0`.

### Summary with Four Core Values

For a non-empty range **`[from, to)`**, store:

| Field | Meaning |
| --- | --- |
| **`total`** | Sum of all elements in the range |
| **`prefix`** | Maximum sum of a **non-empty prefix**, starting at `from` |
| **`suffix`** | Maximum sum of a **non-empty suffix**, ending at `to` |
| **`best`** | Maximum sum of any non-empty contiguous subarray inside `[from, to)` |

If the problem only asks for the **sum value**, four numeric fields suffice. If it requires the **exact positions and subarray**, you must add start/end indices to `prefix`, `suffix`, and `best`; storing only numeric sums is insufficient to reconstruct positions in general.

In the Java code in Section 6, we represent each candidate as **`Range(start, end, sum)`** and the whole summary as **`Summary(from, to, total, prefix, suffix, best)`**. Subranges all use **global array coordinates**, making merging and printing convenient.

### Base Case

A single-element range with value `x` at index `i`:

- `total = x`;
- `prefix = suffix = best =` **`Range(i, i+1, x)`**.

Never take **`max(0, x)`** when **empty subarrays are disallowed**, as that fails on all-negative arrays.

An empty range has no non-empty prefix, suffix, or best subarray. It can use an **empty summary** with `total = 0` and the other three fields `null`, provided `combine` **handles empty ranges explicitly before reading** those fields.

## 5. Formulas for Combining Two Halves' Summaries

Suppose the left half `L` represents `[from, mid)` and the right half `R` represents `[mid, to)`, both non-empty and **already holding valid summaries**.

**Total sum:**

**`total = L.total + R.total`**

**Best prefix:** either lies completely within the left half, or takes **the entire left half** followed by a non-empty prefix of the right half:

**`prefix = max(L.prefix, L.total + R.prefix)`**

**Best suffix:** either lies completely within the right half, or takes a non-empty suffix of the left half followed by **the entire right half**:

**`suffix = max(R.suffix, L.suffix + R.total)`**

**Best subarray:** either lies entirely in the left half, entirely in the right half, or crosses the boundary:

**`best = max(L.best, R.best, L.suffix + R.prefix)`**

These are the four core formulas. All values are computed in **`O(1)`** once each summary carries the fields above.

### Proof That the Three Cases for `best` Are Exhaustive

Any contiguous subarray **`[i, j)`** within `[from, to)` satisfies exactly one of:

1. `j ≤ mid`: lies completely on the left.
2. `i ≥ mid`: lies completely on the right.
3. `i < mid < j`: crosses the boundary.

Case 1's optimum is **`L.best`**; Case 2's optimum is **`R.best`**. In Case 3, the left portion must end at `mid` (a left suffix), while the right portion must start at `mid` (a right prefix). Since the two portions are maximized independently, the optimum is **`L.suffix + R.prefix`**.

No fourth case exists. Taking the maximum among these three candidates therefore returns the true answer.

### Walkthrough Example of Merging

For left **`[4, −1]`**, we have:

- `total = 3`;
- `prefix = 4` (range `[4]`);
- `suffix = 3` (range `[4, −1]`);
- `best = 4`.

For right **`[2, 1]`**, we have:

- `total = 3`;
- `prefix = 3`;
- `suffix = 3`;
- `best = 3`.

Combining:

- `total = 3 + 3 =` **`6`**;
- `prefix = max(4, 3 + 3) =` **`6`**;
- `suffix = max(3, 3 + 3) =` **`6`**;
- `best = max(4, 3, 3 + 3) =` **`6`**.

Even though **left's `best`** is only `4` and **right's `best`** is only `3`, the `suffix`/`prefix` fields reveal the optimal sum `6` **crossing the boundary**. That is why return values must be richer than a single local answer.

## 6. Java 17+: Maximum Subarray with Indices and Tie-Breaking

The program below compiles standalone on JDK 17+. It returns the **maximum sum**, the **range `[start, end)`**, and applies deterministic tie-breaking when multiple subarrays have equal sums:

1. Prefer the **larger sum**.
2. On equal sums, prefer the **smaller start index**.
3. If start indices also match, prefer the **smaller end index** (shorter range).

This rule applies **uniformly** to `prefix`, `suffix`, and `best`. For example, in `[1, −1, 1]`, several subarrays achieve sum `1`, and the program selects **`[0, 1)`**.

~~~java
import java.util.Arrays;

public class SufficientSummaryDemo {

    // Half-open interval [start, end), with sum.
    record Range(int start, int end, long sum) {}

    // Summary for range [from, to).
    // prefix, suffix, best = null only when the range is empty.
    record Summary(int from, int to, long total,
                   Range prefix, Range suffix, Range best) {}

    // Compare two candidates: highest sum, then earliest position.
    private static Range choose(Range a, Range b) {
        if (a.sum() != b.sum()) {
            return a.sum() > b.sum() ? a : b;
        }
        if (a.start() != b.start()) {
            return a.start() < b.start() ? a : b;
        }
        return a.end() <= b.end() ? a : b;
    }

    // Two summaries of two adjacent ranges.
    private static Summary combine(Summary left, Summary right) {
        if (left.to() != right.from()) {
            throw new IllegalArgumentException("Ranges are not adjacent");
        }
        if (left.from() == left.to()) {
            return right;
        }
        if (right.from() == right.to()) {
            return left;
        }

        long total = left.total() + right.total();

        // Prefix: inside left, or all of left + right prefix.
        Range crossPrefix = new Range(
                left.from(), right.prefix().end(),
                left.total() + right.prefix().sum());
        Range prefix = choose(left.prefix(), crossPrefix);

        // Suffix: inside right, or left suffix + all of right.
        Range crossSuffix = new Range(
                left.suffix().start(), right.to(),
                left.suffix().sum() + right.total());
        Range suffix = choose(right.suffix(), crossSuffix);

        // Best: left, right, or left suffix + right prefix.
        Range crossing = new Range(
                left.suffix().start(), right.prefix().end(),
                left.suffix().sum() + right.prefix().sum());
        Range best = choose(
                choose(left.best(), right.best()), crossing);

        return new Summary(
                left.from(), right.to(), total, prefix, suffix, best);
    }

    private static Summary solve(int[] a, int from, int to) {
        if (from == to) {
            return new Summary(from, to, 0L, null, null, null);
        }

        if (to - from == 1) {
            Range one = new Range(from, to, a[from]);
            return new Summary(from, to, a[from], one, one, one);
        }

        int mid = from + (to - from) / 2;
        Summary left = solve(a, from, mid);
        Summary right = solve(a, mid, to);
        return combine(left, right);
    }

    private static void showMaxSubarray(int[] a) {
        Summary answer = solve(a, 0, a.length);
        if (answer.best() == null) {
            System.out.println(Arrays.toString(a)
                    + " -> no non-empty subarray");
            return;
        }

        Range best = answer.best();
        int[] values = Arrays.copyOfRange(
                a, best.start(), best.end());

        System.out.println(Arrays.toString(a)
                + " -> sum=" + best.sum()
                + ", range=[" + best.start()
                + "," + best.end() + ")"
                + ", values=" + Arrays.toString(values));
    }

    // Example 2: tree diameter measured in EDGES.
    static final class Node {
        final String label;
        Node left;
        Node right;

        Node(String label) {
            this.label = label;
        }
    }

    record TreeInfo(int height, int diameter) {}

    private static TreeInfo treeStats(Node node) {
        if (node == null) {
            // Height -1 by edge count; empty tree diameter convention is 0.
            return new TreeInfo(-1, 0);
        }

        TreeInfo left = treeStats(node.left);
        TreeInfo right = treeStats(node.right);

        int height = Math.max(left.height(), right.height()) + 1;
        int throughRoot = left.height() + right.height() + 2;
        int diameter = Math.max(
                throughRoot,
                Math.max(left.diameter(), right.diameter()));

        return new TreeInfo(height, diameter);
    }

    public static void main(String[] args) {
        showMaxSubarray(new int[] {4, -1, 2, 1, -5, 4});
        showMaxSubarray(new int[] {-8, -3, -6, -2, -5, -4});
        showMaxSubarray(new int[] {1, -1, 1, -1, 1});
        showMaxSubarray(new int[] {2, -4, 3, -1, 2, -5, 4, 1});
        showMaxSubarray(new int[] {});

        Node a = new Node("A");
        Node b = new Node("B");
        Node c = new Node("C");
        Node d = new Node("D");
        Node e = new Node("E");
        Node f = new Node("F");
        a.left = b;
        a.right = c;
        b.left = d;
        b.right = e;
        d.left = f;

        TreeInfo result = treeStats(a);
        System.out.println("Tree: height=" + result.height()
                + ", diameter=" + result.diameter());

        TreeInfo emptyTree = treeStats(null);
        System.out.println("Empty tree: height=" + emptyTree.height()
                + ", diameter=" + emptyTree.diameter());
    }
}
~~~

Save to **`SufficientSummaryDemo.java`**, compile, and run with Java 17 or later:

~~~bash
javac SufficientSummaryDemo.java
java SufficientSummaryDemo
~~~

Exact output:

~~~text
[4, -1, 2, 1, -5, 4] -> sum=6, range=[0,4), values=[4, -1, 2, 1]
[-8, -3, -6, -2, -5, -4] -> sum=-2, range=[3,4), values=[-2]
[1, -1, 1, -1, 1] -> sum=1, range=[0,1), values=[1]
[2, -4, 3, -1, 2, -5, 4, 1] -> sum=5, range=[6,8), values=[4, 1]
[] -> no non-empty subarray
Tree: height=3, diameter=4
Empty tree: height=-1, diameter=0
~~~

**Design notes:**

- **`Range`** holds enough indices and sum to recover the exact subarray. Storing only `sum` would prevent printing `[start, end)` without a second search step.
- **`Summary`** holds four kinds of information: `total`, `prefix`, `suffix`, `best`. Fields `from`/`to` enforce adjacency when joining two segments.
- **`choose`** enforces a *single* tie-breaking rule at every level: larger sum, earlier start, then earlier end.
- **`combine`** never rescans the array: it reads only two summaries and builds the parent summary in **`O(1)`**.
- **`solve`** handles empty ranges first; the single-element case constructs a non-empty `Range` even for negative numbers.
- No array concatenation is done while computing summaries. **`Arrays.copyOfRange`** is called only when displaying the winning subarray, never inside recursion.

**Key result:** when code only needs the maximum sum without positions, `Range` can be replaced with four numeric variables. When the exact *subarray* is needed, we include positions while keeping combine cost `O(1)`.

## 7. Second Example: Binary Tree Diameter

The **diameter** of a tree is the length of the longest simple path between any two nodes. Here length is measured in **edges**, not nodes.

Consider this tree:

~~~text
        A
       / \
      B   C
     / \
    D   E
   /
  F
~~~

- The longest path goes **`F → D → B → A → C`**, consisting of **4 edges**.
- The height of the tree, from root `A` to deepest leaf `F`, is **3 edges**.
- Returning only subtree `B`'s diameter (`3`) and subtree `C`'s diameter (`0`) would **miss** the path of length `4` passing through `A`.

Therefore, at each node, the recursive call returns **`TreeInfo(height, diameter)`**.

### Base Case and Combine Formulas

Conventions:

- **`height(null) = −1`** when measuring height in edges.
- **`diameter(null) = 0`** by convention for an empty tree.
- For a single leaf, `height = 0` and `diameter = 0`.

Given left summary `(hL, dL)` and right summary `(hR, dR)`:

**`height(node) = 1 + max(hL, hR)`**

**`throughRoot = hL + hR + 2`**

**`diameter(node) = max(dL, dR, throughRoot)`**

Why `+ 2`? A path through the root combines one downward path in the left subtree and one downward path in the right subtree; the two edges connecting the current node to the roots of its two subtrees are counted by adding 2. When one subtree is empty (`height = −1`), the formula still works for a one-sided path. When both subtrees are empty, `throughRoot = 0`, matching a single leaf.

You must **return both `height` and `diameter`**. Returning only `height` misses long paths wholly contained inside a subtree; returning only `diameter` lacks the depth needed to build a path through the current node.

The Java program in Section 6 implements `treeStats` in full and outputs `height = 3, diameter = 4` for the illustrated tree.

### Time Analysis

Each node is visited once, and combining takes only a few `max`/addition operations. For `n` nodes:

- **`O(n)`** time.
- **`O(h)`** recursion stack, where `h` is tree height; this can reach `O(n)` on a skewed tree, or `O(log n)` on a balanced tree.
- Each summary is a pair of integers. The Java implementation allocates one `TreeInfo` per call; total object allocations scale linearly with node count.

If each node re-traversed its entire subtrees to compute heights for the diameter, work would repeat and could degrade to **`O(n²)`** on skewed trees. Returning `height` and `diameter` together avoids that recomputation.

## 8. Short Bonus Example: Parenthesis Validation via Summary

Consider a string containing only **`'('`** and **`')'`**. Represent `'('` as **`+1`** and `')'` as **`−1`**. A parenthesis string is valid iff:

1. **Final total balance `= 0`**.
2. **Every prefix** has non-negative balance (never closes before opening).

When joining two substrings `L` and `R`, returning only the **total balance** is insufficient:

~~~text
"()"  -> total balance = 0, valid
")("  -> total balance = 0, invalid
~~~

A sufficient summary for substring `S` is:

- **`sum`:** total `+1`/`−1` sum of the substring.
- **`minPrefix`:** the **minimum balance over all prefixes, including the empty prefix**, so `minPrefix ≤ 0`.

Combine formulas:

**`sum(L + R) = L.sum + R.sum`**

**`minPrefix(L + R) = min(L.minPrefix, L.sum + R.minPrefix)`**

Why? A prefix of `L + R` either lies entirely within `L`, or consists of all of `L` followed by a prefix of `R`. The full string is valid iff **`sum = 0` and `minPrefix ≥ 0`**.

For a single `'('`, the summary is `(sum = 1, minPrefix = 0)`; for `')'`, `(sum = −1, minPrefix = −1)`. An empty range is `(0, 0)` and acts as the identity element for combining.

This example illustrates a broader pattern: summaries can store **prefix extrema**, not just sums or local answers. It is also useful when building a segment tree for parenthesis-range queries.

## 9. Summaries, Associativity, and Segment Trees

When a problem operates on contiguous ranges, summaries and `combine` often carry straight over to **segment trees** or **parallel reduction**.

### Associative Combining

A `combine` operation on adjacent range summaries should faithfully reconstruct the summary of the joined range. Provided the state, formulas, and **tie-breaking rule** are defined consistently, we expect:

**`combine(combine(A, B), C) = combine(A, combine(B, C))`**

in terms of the summary meaning of `A + B + C`.

Associativity is powerful: you can partition ranges into arbitrary chunks, reduce them along a binary tree, or merge precomputed blocks and still obtain the exact same result.

For maximum subarray, `total`/`prefix`/`suffix`/`best` are determined **solely by range contents**, independent of how the range was split, so correct combine formulas are content-associative. When tracking indices, a fixed tie-breaking rule (sum, `start`, `end`) ensures the **chosen** range is consistent as well.

### Identity Element and Empty Cases

If empty ranges are supported, the empty-range summary must act as a **neutral element**:

**`combine(empty, S) = S`** and **`combine(S, empty) = S`**.

This does not mean blindly setting `prefix`/`suffix`/`best` of an empty range to `0`. For **non-empty subarray** problems, setting empty `best` to `0` breaks all-negative inputs. A safe design uses an explicit `empty` flag or nullable fields handled first in `combine`, as in the Java code.

### Segment Tree for Maximum Subarray

Each segment tree node can store the exact same `(total, prefix, suffix, best)` summary:

- Leaves store single-element summaries.
- Internal nodes store **`combine(leftSummary, rightSummary)`**.
- Point updates recompute nodes along the path to the root in **`O(log n)`**.
- Range queries combine summaries of blocks covering the query range, typically collecting **`O(log n)`** nodes during traversal and merging them with `O(1)` `combine`.

That is the payoff of designing a sufficient summary: one verified `combine` works for divide-and-conquer recursion, segment trees, and chunked reduction alike. Still, always respect **left-before-right order**: combining contiguous ranges is generally **non-commutative** (you cannot swap `A` and `B` arbitrarily), even though it is associative.

## 10. Memory Cost, Reference Semantics, and Immutability

### Small Return Values, Avoiding Data Copies

If every call allocates new subarrays or copies entire processed lists, memory and runtime can blow up. Instead of copying, describe subranges with **`[from, to)`** and return only a constant-sized summary.

For maximum subarray in the Java code:

- `combine` is **`O(1)`** and never loops over elements.
- There are **`O(n)`** calls corresponding to nodes in the split tree.
- Recursion depth is **`O(log n)`** due to near-halving.
- The code allocates **`O(n)`** `Summary`/`Range` objects over the full run; actual live heap depends on garbage collection.
- Only when printing the winning answer does `Arrays.copyOfRange` copy the chosen slice, costing **`O(k)`** for a slice of length `k`.

If you only need the sum, you can trim allocations to a four-number record without `Range`. If you have repeated queries interleaved with updates on the same array, a segment tree is worth its **`O(n)`** node storage.

### Use Sufficiently Wide Integers

Subarray sums can exceed `int` range even when every element is an `int`. For example, summing several elements near `Integer.MAX_VALUE` exceeds `2,147,483,647`. Thus the Java code uses **`long`** for `total` and all sums. With large `long[]` inputs, `long` overflow must still be considered, or `BigInteger` used if exact results beyond `long` are required.

### Avoid Global State When Explicit Return Values Work

You could use a global variable to track `best` during recursion, yet that does not solve needing each branch's `prefix`/`suffix`; moreover, it invites bugs on repeated calls, parallel execution, or function reuse. Returning a summary via an **explicit result type** makes testing, proving, and composing straightforward.

Java 17 `record` types make clear that every field has a fixed meaning. Record fields are `final`, though if a record holds references to mutable objects, the referenced data can still change; logical immutability of the summary must then be protected separately.

## 11. Summary Table of Common State Patterns

| Problem | What Is Missing If Returning Only... | Sufficient Summary | Combine Idea |
| --- | --- | --- | --- |
| Range sum | Sum alone may suffice | **`sum`** | `sum = L.sum + R.sum` |
| Range maximum | Max alone may suffice | **`max`** | `max = max(L.max, R.max)` |
| Maximum subarray | Only `best` misses boundary-crossing segments | **`total, prefix, suffix, best`** | `best = max(L.best, R.best, L.suffix + R.prefix)` |
| Binary tree diameter | Only `diameter` cannot compute paths through root | **`height, diameter`** | `diameter = max(dL, dR, hL + hR + 2)` |
| Valid parentheses | Only `sum` fails to detect negative prefixes | **`sum, minPrefix`** | `minPrefix = min(L.minPrefix, L.sum + R.minPrefix)` |
| Count matching records in independent ranges | Only boolean misses exact count | **`count`** | `count = L.count + R.count` |
| First index of maximum value | Only `max` misses position and ties | **`max, index`** | Pick by value, then by index |
| Longest strictly increasing contiguous subarray | Only `best` cannot merge across boundary | **`length, first, last, prefixLen, suffixLen, bestLen`** | Merge across boundary if `L.last < R.first` |

**This table is a design guide**, not a fixed schema for every problem. If output requirements change—such as asking for the **count of optimal subarrays**, **all optimal ranges**, or extra constraints—adapt the summary and combine rules accordingly.

## 12. Common Mistakes and Testing Checklist

1. **Returning only the local answer.** Missing `prefix`/`suffix` for boundary-crossing segments, or missing `height` for paths through a node.
2. **Non-closed combine.** Computing the parent's `best` while forgetting to return `prefix`/`suffix` for grandparent levels.
3. **Undefined base cases.** Accessing fields on empty arrays or adding heights wrongly for `null` tree nodes.
4. **Silently allowing empty subarrays.** Setting `best = max(0, x)` when non-empty is required, failing on all-negative arrays.
5. **Wrong boundary indices.** Confusing `[from, mid)` and `[mid, to)`, dropping or duplicating the middle element.
6. **Wrong combine order.** `prefix`/`suffix` and directional states do not allow swapping `L` and `R`.
7. **Inconsistent tie-breaking.** Different array splits could pick different ranges despite equal sums.
8. **Rescanning to recover missing info.** Lengthens code and can raise complexity from `O(n)` to `O(n log n)` or worse.
9. **Abusing global state.** Hurts reuse, prevents parallelization, and risks stale state across invocations.
10. **Integer overflow when summing.** Use an integer type wide enough for the data domain and input size.
11. **Confusing edge count with node count.** Tree diameter measured in edges requires `height(null) = −1` as in the example.
12. **Using an unproven combine formula.** Plausible-looking formulas are not enough; exhaustively classify every way the answer can arise and prove none is omitted.

### Test Suite for Maximum Subarray

| Input | Optimal Sum | Range `[start, end)` Under Chosen Tie-Breaker |
| --- | ---: | --- |
| `[]` | None | No non-empty subarray |
| `[5]` | 5 | `[0,1)` |
| `[-5]` | -5 | `[0,1)` |
| `[-8,-3,-6,-2,-5,-4]` | -2 | `[3,4)` |
| `[4,-1,2,1,-5,4]` | 6 | `[0,4)` |
| `[1,-1,1,-1,1]` | 1 | `[0,1)` |
| `[0,0,0]` | 0 | `[0,1)` |
| `[2,-4,3,-1,2,-5,4,1]` | 5 | `[6,8)` |

These cases test negatives, boundaries, empty arrays, equal extrema, and tie-breaking. For small `n`, compare the divide-and-conquer algorithm against an **`O(n²)` brute-force reference** that checks every non-empty `[i, j)`, computes its sum, and applies the same selection criteria (higher sum, smaller `start`, smaller `end`).

### Test Suite for Tree Diameter

| Structure | Height in Edges | Diameter in Edges |
| --- | ---: | ---: |
| Empty tree | -1 | 0 |
| Single node | 0 | 0 |
| Root with one child | 1 | 1 |
| Four-node chain | 3 | 3 |
| Tree `A/B/C/D/E/F` in Section 7 | 3 | 4 |

For heavily skewed trees, the recursive version consumes **`O(n)`** stack depth; Java can throw `StackOverflowError` if the tree is deep enough. In such cases consider iterative post-order traversal with an explicit stack or another system-appropriate approach.

## 13. Self-Check Questions

**Question 1.** Why is returning only the maximum subarray sum of the left half and right half insufficient for finding the parent's maximum subarray sum?  
**Answer:** The optimal subarray may cross the boundary. You also need the **left's best suffix** and **right's best prefix** to construct the crossing candidate.

**Question 2.** Given `L = [4, −1]` and `R = [2, 1]`, what is the best sum of the joined range?  
**Answer:** `6`; `L`'s best suffix has sum `3`, `R`'s best prefix has sum `3`, and adding them yields `6`.

**Question 3.** Why must the maximum subarray summary also keep **`total`**?  
**Answer:** Computing the parent's `prefix` may require **all of the left half + right's prefix**, and `suffix` may require **left's suffix + all of the right half**. Without `total`, those cannot be computed from local extrema alone.

**Question 4.** For binary trees, why return `(height, diameter)` instead of only `diameter`?  
**Answer:** You need the heights of both subtrees to compute the longest path **passing through the current node** as `hL + hR + 2` edges.

**Question 5.** Both `"()"` and `")("` have total balance `0`. What else does the summary need?  
**Answer:** **`minPrefix`**, because `")("` has a prefix with negative balance and therefore is not a valid parenthesis string.

**Question 6.** For maximum subarray using a constant-size summary and `O(1)` combine, what is the time complexity?  
**Answer:** **`O(n)`**, since `T(n) = 2T(n/2) + O(1)`.

**Question 7.** On an all-negative array, why must `best` not be initialized to `0` if non-empty subarrays are required?  
**Answer:** `0` represents an empty subarray whose sum exceeds every negative subarray, yet empty subarrays are disallowed; the answer must be the largest negative element.

## 14. Key Takeaways

**Designing return values** means designing the interface between subproblems and the combine function. Start by enumerating every way the parent's answer can be formed; from there, deduce what information children must supply. Define base cases, combine formulas, invariants, and tie-breaking rules clearly. Ideally, a summary should be **sufficient**, **compact**, **closed under combining**, and fast to merge without rescanning data.

For maximum subarray, the four fields **`total`/`prefix`/`suffix`/`best`** form the classic pattern. For tree diameter, **`height`/`diameter`** lets you compute root-crossing paths properly. For parenthesis strings, **`sum`/`minPrefix`** distinguishes zero total balance from invalid prefixes. This exact design mindset transfers directly from divide-and-conquer recursion to segment trees, sequence analytics, tree processing, and chunked data aggregation.
