# Divide-and-conquer recurrences and term interpretation

In the **Computer Science Mathematical Foundations** module, a recurrence is a tool for modeling a quantity based on smaller cases. In divide-and-conquer algorithms, we divide the input into subproblems, solve them recursively, and then combine the results. A common form is `T(n) = aT(n/b) + f(n)`. To set up and solve a recurrence properly, one must understand what each component represents, specify the stopping condition, and then sum the costs across all levels of the recursion tree.

## 1. Why do divide-and-conquer algorithms produce recurrences?

The divide-and-conquer strategy usually has three steps:

1. **Divide:** split a problem of size `n` into one or more smaller subproblems.
2. **Conquer:** solve each subproblem, usually by recursively calling the same algorithm.
3. **Combine:** use the results of the subproblems to construct the result for the original problem.

The cost of the divide and combine steps, added to the cost of all recursive calls, makes up the total running time. If we denote by `T(n)` the running time on an input of size `n`, we can express the total cost by a recurrence equation.

For example, Merge Sort splits the array into two halves, sorts each half, and then merges the two sorted halves. If the array has `n` elements:

```text
T(n) = 2T(n/2) + Θ(n),  n > 1
T(1) = Θ(1)
```

Two recursive calls process the two halves, while the merge work takes time linear in the total number of elements.

## 2. Balanced divide-and-conquer recurrence form

A commonly used standard form is:

```text
T(n) = aT(n/b) + f(n),  n > n₀
T(n) = Θ(1),            n ≤ n₀
```

Where:

- `T(n)` is the total cost to solve a problem of size `n`.
- `a` is the number of subproblems solved recursively in each call.
- `n/b` is the size of each subproblem; `b > 1` is the size-reduction factor.
- `f(n)` is the cost at the current call outside the time spent on recursive calls, such as splitting data, choosing a pivot, combining results, or copying elements.
- `n₀` is a size threshold small enough for the algorithm to stop recursing and handle directly.

Typically `a` is a positive integer, `b` is a constant greater than `1`, and `f(n)` is non-negative. This form assumes the subproblems have roughly equal sizes. When `n` is not divisible by `b`, the actual sizes may be `⌊n/b⌋` or `⌈n/b⌉`; rounding usually does not change the asymptotic order if the subproblems remain balanced.

### 2.1. Specific meaning of each component

**`T(n)` — total cost:** this is the quantity to find. When analyzing running time, it may be the number of operations or time under a cost model. When analyzing memory, a separate model is needed for the memory quantity being measured.

**`a` — number of child calls:** each call at a node creates `a` child calls. After two levels, the number of nodes is `a²`; after `i` levels, the number of nodes is `aⁱ` if the tree is full and has not stopped early.

**`b` — reduction factor:** the size of each subproblem decreases from `n` to `n/b`. After `i` levels, the size of each subproblem is approximately `n/bⁱ`.

**`f(n)` — per-node work:** this is the part of the cost not inside the recursive calls. One must not confuse `f(n)` with the total cost of the entire algorithm. For example, in Merge Sort, `f(n)=Θ(n)` is the merge cost at one call; total time must also include the cost of sorting the two halves.

**Stopping condition:** a recurrence is meaningful only when it has a base case. Without a stopping condition, a complete recursive algorithm has not yet been described.

## 3. Constructing a recurrence from an algorithm

To set up a recurrence, identify the work done in a single call properly:

1. Choose the quantity to analyze, usually running time `T(n)`.
2. Count the recursive calls and record the size of each subproblem.
3. Estimate the remaining work at the current call after excluding the cost of the child calls.
4. Sum the components into a recurrence.
5. Clearly state the base case and the domain of `n`.

For example, suppose an algorithm divides the input into three equal parts, solves all three parts, and needs `Θ(n)` operations to divide and combine:

```text
T(n) = 3T(n/3) + Θ(n)
T(1) = Θ(1)
```

Here `a=3`, `b=3`, `f(n)=Θ(n)`. If the algorithm only solves one of two halves and spends constant time on the rest, the recurrence may be `T(n)=T(n/2)+Θ(1)`, not `2T(n/2)+Θ(1)`.

## 4. Recursion tree: viewing a recurrence level by level

A recursion tree represents each call as a node:

- The root node is the problem of size `n`.
- Each non-leaf node spawns `a` child nodes.
- A node at level `i` processes a problem of size approximately `n/bⁱ`.
- The cost at each node at level `i` is `f(n/bⁱ)`.

For a full balanced tree, the number of nodes at level `i` is `aⁱ`. Thus the total cost at level `i` is:

```text
Cᵢ = aⁱ · f(n/bⁱ)
```

The tree stops when subproblem size shrinks to the base threshold:

```text
n/bᴸ ≈ 1
L ≈ log_b n
```

Therefore the tree height has order `Θ(log_b n)`. If each leaf has cost `Θ(1)` and the tree has `aᴸ` leaves, the cost at the leaves is:

```text
aᴸ = a^(log_b n) = n^(log_b a)
```

Total time can be viewed as the sum of costs across all nodes at all levels:

```text
T(n) = Σ (chi phí tại mọi nút ở mọi mức)
```

More precisely, in the balanced model:

```text
T(n) ≈ Σ_{i=0}^{L-1} aⁱ f(n/bⁱ) + Θ(aᴸ)
```

This expression explains why we need to examine both the work at each level and the cost of the leaves.

## 5. Example 1: binary search

Suppose the array is already sorted. Each step of binary search compares against the middle element and continues in only one half of the array. The number of comparisons at the current step is constant:

```text
T(n) = T(n/2) + Θ(1)
T(1) = Θ(1)
```

We have `a=1`, `b=2`, `f(n)=Θ(1)`. At each level there is only one node, so the cost per level is `Θ(1)`. The tree height is `Θ(log n)`, hence:

```text
T(n) = Θ(log n)
```

This reflects the fact that each comparison eliminates roughly half of the elements that could still contain the target value.

## 6. Example 2: Merge Sort

Merge Sort divides the array into two halves, sorts each half, and merges the two results. Recurrence:

```text
T(n) = 2T(n/2) + Θ(n)
T(1) = Θ(1)
```

At level `i`:

- There are `2ⁱ` subproblems.
- Each problem has size `n/2ⁱ`.
- The merge work at each problem is `Θ(n/2ⁱ)`.

Total work at that level:

```text
Cᵢ = 2ⁱ · Θ(n/2ⁱ) = Θ(n)
```

Each level costs `Θ(n)` and there are `Θ(log n)` levels before reaching the leaves. The leaves have total cost `Θ(n)`, so:

```text
T(n) = Θ(n log n)
```

Here the cost `Θ(n)` is not the cost of all of Merge Sort; it is the merge cost at a single node of size `n`. Total time also includes all levels of recursion.

## 7. Example 3: divide-and-conquer with smaller linear work

Consider the recurrence:

```text
T(n) = 3T(n/2) + Θ(n)
T(1) = Θ(1)
```

We have `a=3`, `b=2`. The number of nodes at level `i` is `3ⁱ`, the size of each problem is `n/2ⁱ`, so the cost at that level is:

```text
Cᵢ = 3ⁱ · Θ(n/2ⁱ)
   = Θ(n(3/2)ⁱ)
```

The cost per level grows exponentially because `3/2 > 1`; deeper levels account for most of the total cost. The number of leaves has order:

```text
n^(log₂ 3)
```

Since `log₂ 3 > 1`, the total cost has order:

```text
T(n) = Θ(n^(log₂ 3))
```

This is an example where the number of subproblems grows faster than the size reduction of each subproblem.

## 8. Example 4: per-node work larger than total leaf cost

Consider:

```text
T(n) = 2T(n/2) + Θ(n²)
T(1) = Θ(1)
```

At level `i`, the total cost is:

```text
Cᵢ = 2ⁱ · Θ((n/2ⁱ)²)
   = Θ(n²/2ⁱ)
```

The root-level cost is `Θ(n²)`, and subsequent levels shrink by half each time. The sum of this geometric series is `Θ(n²)`. The leaf cost is `Θ(n)`, smaller than the cost at the upper levels. Therefore:

```text
T(n) = Θ(n²)
```

This example shows that leaves do not always determine total cost; sometimes the work at the root or upper levels dominates.

## 9. Three quantities commonly compared

For the standard recurrence `T(n)=aT(n/b)+f(n)`, an important quantity is:

```text
n^(log_b a)
```

It represents the growth order of the number of leaves in the recursion tree. We commonly compare `f(n)` against this quantity:

| Relation | Recursion tree intuition | Common outcome |
|---|---|---|
| `f(n)` is smaller than `n^(log_b a)` by a polynomial factor | Levels near the leaves have larger total cost | `T(n)` usually has the same order as the number of leaves |
| `f(n)` has the same order as `n^(log_b a)` | Each level has roughly comparable total cost | An extra factor of `log n` appears |
| `f(n)` is larger than `n^(log_b a)` by a polynomial factor | Upper levels, especially near the root, dominate | `T(n)` usually has the same order as `f(n)` if regularity conditions hold |

This is the intuition behind the Master theorem. One should not apply the table merely by looking at exponents; the theorem's conditions must be checked, especially in the case where `f(n)` is larger.

## 10. The Master theorem and how to use it properly

For the standard recurrence:

```text
T(n) = aT(n/b) + f(n)
```

where `a ≥ 1`, `b > 1`, we compare `f(n)` with `n^(log_b a)`. A common version of the Master theorem has three cases:

**Case 1 — smaller per-node work:** if there exists `ε > 0` such that:

```text
f(n) = O(n^(log_b a - ε))
```

then:

```text
T(n) = Θ(n^(log_b a))
```

**Case 2 — same order:** if:

```text
f(n) = Θ(n^(log_b a) log^k n), với k ≥ 0
```

then:

```text
T(n) = Θ(n^(log_b a) log^(k+1) n)
```

**Case 3 — larger per-node work:** if there exists `ε > 0` such that:

```text
f(n) = Ω(n^(log_b a + ε))
```

and the regularity condition `a f(n/b) ≤ c f(n)` holds for some constant `c < 1` and sufficiently large `n`, then:

```text
T(n) = Θ(f(n))
```

This is the form of the Master theorem commonly used in basic problems. More general versions handle additional functions `f`, subproblem sizes, or complex boundary cases.

For example, in Merge Sort, `a=2`, `b=2`, so `n^(log₂2)=n`; `f(n)=Θ(n)`. We are in Case 2 with `k=0`, yielding `T(n)=Θ(n log n)`.

## 11. When subproblems are unequal

Not every divide-and-conquer algorithm creates `a` subproblems of the same size `n/b`. A more general form is:

```text
T(n) = T(n₁) + T(n₂) + ... + T(nₐ) + f(n)
```

where `n₁ + ... + nₐ` may be approximately `n`, yet individual subproblem sizes are not necessarily equal.

Quick Sort example:

```text
T(n) = T(k) + T(n-k-1) + Θ(n)
```

`k` is the number of elements smaller than the pivot in the partition. If the pivot splits near the middle, the tree is usually balanced; if the pivot is always the smallest or largest element, one branch has size near `n` and the other near `0`. Thus running time depends on pivot selection and input shape:

- Repeated balanced-partition case: `Θ(n log n)`.
- Maximally skewed partition at every step: `Θ(n²)`.

One cannot replace this recurrence with `2T(n/2)+Θ(n)` in every case. Subproblem sizes must be described faithfully to the algorithm.

## 12. Size rounding and base cases

In implementations, `n/b` may not be an integer. For example, splitting an array into two parts of sizes `⌊n/2⌋` and `⌈n/2⌉`. Then a more realistic recurrence is:

```text
T(n) = T(⌊n/2⌋) + T(⌈n/2⌉) + f(n)
```

For many asymptotic analyses, a difference of at most one element does not change the growth order. Still, the base case must be clear enough for the recurrence to define a value for every valid input size.

If the algorithm stops when `n ≤ n₀` instead of only when `n=1`, the number of tree levels is approximately `log_b(n/n₀)`. Since `n₀` is a constant, the height still has order `Θ(log n)`.

## 13. Distinguishing running time and memory

A recurrence can describe multiple types of cost, yet they must not be conflated.

**Running time:** `T(n)` usually sums the costs of all child calls and the work at the current node.

**Auxiliary memory:** if child calls execute sequentially and release memory after returning, peak memory may be the cost of one branch plus current storage, rather than the sum of memory across all branches. If calls run in parallel, concurrent memory demand may differ.

For example, Merge Sort requires `Θ(n)` auxiliary memory to store data while merging, even though recursion stack depth is `Θ(log n)`. Simply saying “the tree has `n` leaves” is not enough to conclude auxiliary memory is `Θ(n)` or `Θ(log n)`; one must examine the implementation and when memory is freed.

## 14. From recursion tree to total cost

A recurrence can be solved by writing the sum of costs per level:

```text
T(n) = chi phí mức 0
     + chi phí mức 1
     + ...
     + chi phí mức cuối
     + chi phí các lá
```

For the standard balanced form, the level sum is:

```text
Σ_{i=0}^{L-1} aⁱ f(n/bⁱ)
```

and the number of leaves has order `aᴸ = Θ(n^(log_b a))` when the base size is constant.

To evaluate the sum, identify whether the cost per level:

- Is constant or nearly constant, causing the number of levels to contribute a `log n` factor.
- Grows exponentially, causing deeper levels to dominate.
- Shrinks exponentially, causing upper levels to dominate.

This is the way to explain the Master theorem from the recursion tree and often helps check results rather than merely memorizing formulas.

## 15. Common mistakes

1. **Confusing `a` with `b`:** `a` is the number of subproblems; `b` is the size-reduction factor.
2. **Treating `f(n)` as total time:** `f(n)` is only the work at the current call outside child calls.
3. **Omitting the base case:** without a stopping case, the recurrence does not completely describe the process.
4. **Miscounting the number of subproblems:** if the algorithm recurses on only one half, do not write `2T(n/2)`.
5. **Assuming all subproblems are equal:** Quick Sort can produce two very lopsided parts.
6. **Summing leaf costs wrongly:** the number of leaves depends on the branching factor and tree height; in the standard form it is `a^(log_b n)`.
7. **Using the Master theorem outside its conditions:** recurrences with unequal sizes or `n`-dependent coefficients do not necessarily belong to the standard form.
8. **Confusing time with memory:** total work across all calls does not equate to the amount of memory needed simultaneously.
9. **Ignoring rounding:** array sizes often use `floor` and `ceiling`; the input domain must be properly specified.
10. **Concluding from just one level:** costs of all levels and leaves must be summed, not only examining the root cost.

## 16. Procedure for analyzing a divide-and-conquer recurrence

1. Identify the quantity to analyze: time, comparisons, or memory.
2. Identify input size `n` and base cases.
3. Count the number of child calls `a` and the size of each call.
4. Separate the work at the current node into `f(n)`.
5. Write the recurrence along with the domain of `n` where it applies.
6. If subproblems are balanced, build the recursion tree and determine its height.
7. Compute the number of nodes and the cost at each level.
8. Sum the level costs and leaves; or use the Master theorem after verifying its conditions.
9. If subproblems are unequal, analyze individual sizes or best/worst/average cases.
10. Verify that the result matches the algorithm's structure and initial cost model.

## 17. Self-check

1. In `T(n)=aT(n/b)+f(n)`, what does `a` represent? Answer: the number of subproblems called recursively at each node.
2. What does `b` represent? Answer: the size-reduction factor; each subproblem has size approximately `n/b`.
3. What costs does `f(n)` include? Answer: work at the current call outside the time to solve the subproblems.
4. Why is a base case needed? So that recursion stops and determines the recurrence value at small sizes.
5. What is the recurrence of binary search? Answer: `T(n)=T(n/2)+Θ(1)` with a constant base case.
6. What is the Merge Sort recurrence? Answer: `T(n)=2T(n/2)+Θ(n)`.
7. In Merge Sort, why does each level cost `Θ(n)`? Because there are `2ⁱ` problems of size `n/2ⁱ`, each costing `Θ(n/2ⁱ)` to merge.
8. What order does the number of leaves in a standard tree have? Answer: `n^(log_b a)` when leaf size is constant.
9. Why is `2T(n/2)` not always used for Quick Sort? Because the two parts after partitioning can have very different sizes.
10. Does running time `Θ(n log n)` imply auxiliary memory `Θ(n log n)`? No; time and memory are two different quantities and must be analyzed separately.

Divide-and-conquer recurrences capture the structure of an algorithm: `a` tells how many child calls exist, `b` tells how much smaller each problem gets, `f(n)` is the per-node work, and the base case tells where the process stops. When the meaning of each term is understood correctly, we can construct the recursion tree, sum costs by level, and choose the right solution method.
