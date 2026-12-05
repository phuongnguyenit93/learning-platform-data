# Deriving recurrences from combinatorial structure

In the **Computer Science Mathematical Foundations** module, a recurrence is not merely a formula describing a sequence of numbers. We can construct recurrences by analyzing the structure of the objects being counted: strings, subsets, tilings, paths, expressions, or graph configurations. When an object of size `n` is built from smaller objects according to disjoint cases, the count of objects of size `n` can be expressed as sums or products of counts at smaller sizes. This approach helps prove counting formulas, design dynamic programming algorithms, and understand why a recurrence is correct.

## 1. From combinatorial objects to counting sequences

Suppose `Aₙ` is the set of all objects of size `n`, and let:

```text
aₙ = |Aₙ|
```

The goal is to find a formula for `aₙ` by describing how to construct or decompose an object belonging to `Aₙ`.

For example:

- `Aₙ` is the set of binary strings of length `n`.
- `Aₙ` is the set of tilings of a `1 × n` board using tiles of length `1` and `2`.
- `Aₙ` is the set of binary strings of length `n` containing no two consecutive `1` bits.
- `Aₙ` is the set of Dyck paths of semilength `n`, i.e., up/down paths that never go below level `0` and end at level `0`.

Each choice of object, size, and validity condition leads to a different counting sequence. Therefore, before setting up a recurrence, one must define precisely which objects are being counted.

## 2. Decomposition principles: disjoint union and Cartesian product

Two counting rules form the foundation for turning object structure into a recurrence.

### 2.1. Splitting into disjoint cases

If every object in `Aₙ` belongs to exactly one of the cases `B₁, B₂, ..., Bᵣ`, then:

```text
Aₙ = B₁ ⊔ B₂ ⊔ ... ⊔ Bᵣ
```

The symbol `⊔` emphasizes pairwise disjoint subsets. Then:

```text
|Aₙ| = |B₁| + |B₂| + ... + |Bᵣ|
```

If the number of objects in each case is described using earlier terms, we obtain a sum-type recurrence.

### 2.2. Combining independent components

If each object in `Aₙ` corresponds uniquely to a pair `(x,y)` in `B × C`, and every such pair forms a valid object, then:

```text
Aₙ ↔ B × C
|Aₙ| = |B| · |C|
```

This is the source of products in recurrences. For instance, if a structure consists of a left part with `p` ways and a right part with `q` ways, and the two parts are chosen independently, the number of combined structures is `pq`.

### 2.3. General formula by decomposition

If a structure of size `n` decomposes into disjoint cases, where case `i` is formed from an object in `Bᵢ` and an object in `Cᵢ`, we have the form:

```text
aₙ = Σᵢ |Bᵢ| · |Cᵢ|
```

If `Bᵢ`, `Cᵢ` are classes of objects of smaller sizes, this formula becomes a recurrence in terms of counts at smaller sizes. The key part of the proof is showing that the decomposition is complete and unique.

## 3. Basic example: counting binary strings

Consider `Aₙ`, the set of binary strings of length `n`. Each string can be classified by its last bit:

- If the last bit is `0`, removing the last bit leaves a binary string of length `n−1`.
- If the last bit is `1`, removing the last bit also leaves a binary string of length `n−1`.

The two cases are disjoint and every string belongs to one of the two cases. Each case has `aₙ₋₁` elements, so:

```text
aₙ = aₙ₋₁ + aₙ₋₁ = 2aₙ₋₁
a₀ = 1
```

`a₀=1` because there is exactly one string of length `0`, which is the empty string. Hence `aₙ=2ⁿ`.

Notice that the recurrence is derived from how the objects are classified, not guessed from a few initial values.

## 4. Counting subsets: recurrence from adding the last element

Given the ground set `[n]={1,2,...,n}`, let `Sₙ` be the set of all subsets of `[n]`. Set `sₙ=|Sₙ|`.

Classify a subset according to whether it contains element `n`:

- **Does not contain `n`:** it is an arbitrary subset of `[n−1]`, giving `sₙ₋₁` ways.
- **Contains `n`:** removing `n` yields an arbitrary subset of `[n−1]`; conversely, adding `n` to each such subset produces a unique subset containing `n`. There are `sₙ₋₁` ways.

The two cases are disjoint, so:

```text
sₙ = sₙ₋₁ + sₙ₋₁ = 2sₙ₋₁
s₀ = 1
```

Hence `sₙ=2ⁿ`.

### 4.1. Subsets with exactly k elements

Let `c(n,k)` be the number of subsets of `[n]` having exactly `k` elements. Still considering element `n`:

- If not containing `n`, choose `k` elements from `[n−1]`: there are `c(n−1,k)` ways.
- If containing `n`, choose `k−1` more elements from `[n−1]`: there are `c(n−1,k−1)` ways.

Since the two cases are disjoint:

```text
c(n,k) = c(n−1,k) + c(n−1,k−1)
```

This is precisely Pascal's recurrence for binomial coefficients. The boundary conditions are:

```text
c(n,0) = 1
c(n,n) = 1
c(n,k) = 0 nếu k < 0 hoặc k > n
```

The recurrence is derived from the structure of subsets and simultaneously provides a way to construct Pascal's triangle.

## 5. Strings with no two consecutive 1 bits

Let `aₙ` be the number of binary strings of length `n` containing no two consecutive `1` bits. Consider the last bit of a valid string:

**Case 1: ends with `0`.** Removing the final `0` bit leaves a valid string of length `n−1`. There are `aₙ₋₁` ways.

**Case 2: ends with `1`.** Because two consecutive `1` bits are not allowed, the bit immediately before it must be `0`. The string has the form `u01`, where `u` is a valid string of length `n−2`. There are `aₙ₋₂` ways.

The two cases are disjoint and cover all valid strings. Therefore:

```text
aₙ = aₙ₋₁ + aₙ₋₂, n ≥ 2
a₀ = 1, a₁ = 2
```

We obtain the values:

| `n` | `aₙ` | Valid strings (for small `n`) |
|---:|---:|---|
| 0 | 1 | Empty string |
| 1 | 2 | `0`, `1` |
| 2 | 3 | `00`, `01`, `10` |
| 3 | 5 | `000`, `001`, `010`, `100`, `101` |
| 4 | 8 | There are 8 strings |

This sequence is related to Fibonacci numbers. With the Fibonacci indexing `F₀=0`, `F₁=1`, we have `aₙ=Fₙ₊₂`.

## 6. Tiling a board with tiles of length 1 and 2

Let `tₙ` be the number of ways to tile a `1 × n` board using `1 × 1` and `1 × 2` tiles, where the tiles do not overlap and completely cover the board.

Consider the tile at the leftmost position:

- If the first piece is a `1 × 1` tile, the remaining part is a `1 × (n−1)` board, giving `tₙ₋₁` tilings.
- If the first two cells are covered by a `1 × 2` tile, the remaining part is a `1 × (n−2)` board, giving `tₙ₋₂` tilings.

These are two disjoint cases and every tiling begins with exactly one of the two tile types. Therefore:

```text
tₙ = tₙ₋₁ + tₙ₋₂, n ≥ 2
t₀ = 1, t₁ = 1
```

`t₀=1` because the empty board has one empty tiling; `t₁=1` because there is only a single tile.

The recurrence is the same as the case of strings without two consecutive `1` bits, yet the two problems have different sets of objects. A direct bijection pairs each tiling with a composition of `n` having parts `1` or `2`: read the tile lengths from left to right. Conversely, each such composition uniquely determines a tiling. Hence the two problems have the same count, even though their object interpretations differ.

## 7. Decomposition by the first component: compositions of n

A **composition** of a positive integer `n` is an ordered way of writing `n` as a sum of positive integers. For example, the compositions of `3` are:

```text
3
1 + 2
2 + 1
1 + 1 + 1
```

Let `pₙ` be the number of compositions of `n` using only parts `1` and `2`. Classify by the first part:

- If the first part is `1`, the remainder is a composition of `n−1`.
- If the first part is `2`, the remainder is a composition of `n−2`.

Because the first part can only be `1` or `2`, the two cases are disjoint and:

```text
pₙ = pₙ₋₁ + pₙ₋₂, n ≥ 2
p₀ = 1, p₁ = 1
```

For `n=3`, the recurrence gives `p₃=p₂+p₁=2+1=3`. The three corresponding compositions are `1+1+1`, `1+2`, and `2+1`.

Decomposing by the first component is a common technique when the object is an ordered sequence: consider the first choice, then count the remaining part.

## 8. Dyck paths and the Catalan recurrence

A Dyck path of semilength `n` is a path consisting of `n` up steps `U` and `n` down steps `D` that never goes below height `0` and ends at height `0`.

Let `Cₙ` be the number of Dyck paths of semilength `n`. We have `C₀=1` because the empty path is the unique Dyck path of semilength `0`.

For `n≥1`, every nonempty Dyck path begins with an up step `U`. Consider the first down step that brings the path back to height `0`. The path has the unique structure:

```text
U P D Q
```

Where:

- `P` is a Dyck path lying between the first up step and the first down step returning to height `0`.
- `Q` is the remaining Dyck path after that first return.

If `P` has semilength `k`, then `Q` has semilength `n−1−k`. There are `Cₖ` ways to choose `P` and `Cₙ₋₁₋ₖ` ways to choose `Q`. The two parts are chosen independently, so for fixed `k` there are `CₖCₙ₋₁₋ₖ` paths.

The values `k=0,...,n−1` form disjoint cases because the position of the first return down step uniquely determines `k`. Therefore:

```text
Cₙ = Σ_{k=0}^{n-1} Cₖ Cₙ₋₁₋ₖ, n ≥ 1
C₀ = 1
```

This is the Catalan recurrence. The first few numbers are:

| `n` | `Cₙ` |
|---:|---:|
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 5 |
| 4 | 14 |
| 5 | 42 |

The recurrence has a sum of products because the object is assembled from two independent substructures, and the size of the inner part `P` can vary.

## 9. Counting full binary trees by root decomposition

An ordered binary tree is a tree in which each node may have a left subtree and a right subtree; the left and right positions are distinguished. Consider full binary trees, where every internal node has exactly two children, and count by the number of internal nodes.

Let `bₙ` be the number of such trees with `n` internal nodes. For `n=0`, there is only the empty tree, so `b₀=1`.

If `n≥1`, the root is an internal node and the rest consists of a left subtree with `i` internal nodes and a right subtree with `n−1−i` internal nodes. For fixed `i`, there are `bᵢbₙ₋₁₋ᵢ` ways to choose the pair of subtrees. Summing over all left subtree sizes:

```text
bₙ = Σ_{i=0}^{n-1} bᵢ bₙ₋₁₋ᵢ
```

This is also the Catalan recurrence. The similarity is not coincidental: Dyck paths and ordered binary trees can be placed in bijection by encoding branching structure into up/down steps.

## 10. Recurrences with multiple states

Sometimes knowing only the size `n` is not enough to describe what remains after decomposition. We need additional states, such as notation `aₙ⁽⁰⁾`, `aₙ⁽¹⁾`, to remember a boundary condition.

For example, when counting binary strings without two consecutive `1` bits, we can set:

- `zₙ`: number of valid strings of length `n` ending with `0`.
- `oₙ`: number of valid strings of length `n` ending with `1`.

To form a string ending with `0`, we can append `0` to any valid string of length `n−1`; to end with `1`, the previous string must end with `0`. Therefore:

```text
zₙ = zₙ₋₁ + oₙ₋₁
oₙ = zₙ₋₁
aₙ = zₙ + oₙ
```

With `z₀=1`, `o₀=0`, we recover `aₙ=aₙ₋₁+aₙ₋₂`. Using states helps describe local constraints and easily extends when more forbidden patterns are present.

For instance, if three consecutive `1` bits are not allowed, we can use three states according to the number of consecutive `1` bits at the end: `0`, `1`, or `2`. The state must record enough information to determine which choices remain valid at the next step.

## 11. Correctness of a recurrence: three things to prove

A counting recurrence is only valid when the object decomposition satisfies three conditions:

1. **Completeness:** every valid object belongs to at least one listed case.
2. **Disjointness:** an object does not belong to two different cases simultaneously, unless there is a rule to subtract the overlap.
3. **Exact correspondence:** each case is paired one-to-one with the stated substructures, or has a count equal to the product/sum being used.

For example, with strings having no two consecutive `1` bits, classifying by the last bit is complete because the last bit is always `0` or `1`; the two cases are disjoint because a string cannot end with both bits simultaneously. In the case ending with `1`, the requirement that the preceding bit must be `0` allows dropping the suffix `01` to uniquely obtain a valid string of length `n−2`.

If one only writes a recurrence without explaining the decomposition, the counting formula has not been proved.

## 12. Initial conditions and empty-object conventions

A recurrence usually applies only from a certain size onward, so initial values must be specified.

For example:

- `a₀=1` when the object of size `0` is the unique empty structure.
- `a₀=0` if the problem requires an object that cannot exist at size `0`.
- For a recurrence of order `k`, at least `k` initial values are usually needed.

The convention of counting an empty object as `1` is very common because it is the unique way to assemble a structure without adding any component. However, it must not be applied mechanically: one must check whether the empty object belongs to the problem's definition.

In the Catalan recurrence, `C₀=1` because the empty Dyck path and the tree with no internal nodes are each a unique valid structure. In subset counting, the empty set is a subset, so `s₀=1`.

## 13. From recurrence to dynamic programming algorithm

When a recurrence expresses counts in terms of smaller structures, values can be computed in increasing order of size. This is the foundation of dynamic programming:

```python
def count_no_adjacent_ones(n):
    if n == 0:
        return 1
    if n == 1:
        return 2

    a0, a1 = 1, 2
    for _ in range(2, n + 1):
        a0, a1 = a1, a0 + a1
    return a1
```

The algorithm uses `O(n)` integer additions and `O(1)` auxiliary storage variables. If counts are very large, the bit cost of addition must also be accounted for in an exact analysis.

For the Catalan recurrence:

```python
def catalan(n):
    c = [0] * (n + 1)
    c[0] = 1
    for size in range(1, n + 1):
        c[size] = sum(
            c[k] * c[size - 1 - k]
            for k in range(size)
        )
    return c[n]
```

This direct algorithm requires `O(n²)` arithmetic operations to compute all `C₀,...,Cₙ`, not counting the cost of representing integers that grow with `n`.

Importantly, the recurrence indicates the dependency relation among values; the order of computation and how results are stored determine the algorithm's efficiency.

## 14. When structures have weights or multiple component types

We can count not only the number of objects but also their total weight. If each object `x` has weight `w(x)`, set:

```text
Wₙ = Σ_{x∈Cₙ} w(x)
```

If `Cₙ` decomposes into disjoint cases, the total weight also decomposes into a sum over the cases. If the weight of a combined object is the product of the weights of its components, independent combination produces the product of the sums.

For example, if each `1` bit has weight `u` and each `0` bit has weight `v`, the total weight of all binary strings of length `n` satisfies the recurrence:

```text
Wₙ = (u + v)Wₙ₋₁
W₀ = 1
```

because the last bit has two disjoint choices: append `0` with weight `v`, or append `1` with weight `u`. Hence `Wₙ=(u+v)ⁿ`.

With forbidden-substring conditions, one can build a stateful recurrence and attach weights to each state transition. This approach appears in string counting, probability analysis, and finite-automaton modeling.

## 15. Recurrences need not be linear or low-order

Not every combinatorial decomposition produces a linear recurrence with a few preceding terms.

- The Fibonacci recurrence `aₙ=aₙ₋₁+aₙ₋₂` is linear and has order `2`.
- The Catalan recurrence `Cₙ=Σ CₖCₙ₋₁₋ₖ` is nonlinear in the terms because it has products and sums over multiple indices.
- A stateful recurrence can be a system of multiple coupled equations.
- If sub-objects have varying sizes depending on choices, the summation bounds must range over all valid sizes.

Choose the form of the recurrence based on the actual structure. Forcing a structure with multiple decomposition ways into a simple one-step formula can lose cases or overcount.

## 16. Common mistakes

1. **Not clearly defining the objects being counted:** missing definitions of size or validity conditions makes the recurrence ambiguous.
2. **Incomplete classification:** omitting a way to start or a boundary case.
3. **Non-disjoint cases:** the same object is counted multiple times.
4. **Using multiplication when two components are not independent:** the product `|B||C|` holds only when every pair of components produces a unique valid object.
5. **Forgetting order:** compositions `1+2` and `2+1` are two distinct objects.
6. **Forgetting boundary conditions:** a recurrence does not uniquely determine a sequence if necessary initial values are missing.
7. **Mishandling empty structures:** the value `a₀` depends on the object definition and is not always automatically `1`.
8. **Using insufficient state:** if validity depends on a suffix, enough information about that suffix must be recorded.
9. **Confusing counting recurrences with time recurrences:** the number of structures and the number of operations to compute that count are two different quantities.
10. **Checking only a few initial values:** numerical examples help detect errors but do not replace a decomposition proof.

## 17. Procedure for deriving a recurrence from structure

1. Define the set `Aₙ` and precisely what size `n` means.
2. Choose a feature that can classify every object, such as the first/last element, a special position, or the root component.
3. Split into disjoint cases covering all objects.
4. Describe the mapping from each case to one or more smaller objects.
5. Verify that the mapping is invertible to ensure no information is lost and no overcounting occurs.
6. Use the addition rule for disjoint cases and the multiplication rule for independent choices.
7. Write the recurrence with a clear index domain.
8. Determine initial conditions and conventions for empty structures.
9. Check small values by direct enumeration.
10. Choose a computation method: memoized recursion, dynamic programming, matrices, or generating functions depending on the recurrence structure.

## 18. Self-check

1. If `Aₙ` is partitioned into two disjoint cases `Bₙ` and `Cₙ`, what is the counting formula? Answer: `|Aₙ|=|Bₙ|+|Cₙ|`.
2. When is the number of ways to combine two components the product `|B||C|`? When each pair `(b,c)` forms a unique valid object and every object is formed in that way.
3. Why does the number of binary strings of length `n` satisfy `aₙ=2aₙ₋₁`? Because classifying by the last bit `0` or `1` gives two cases with the same number of strings of length `n−1`.
4. What is the recurrence for the number of subsets with exactly `k` elements? Answer: `c(n,k)=c(n−1,k)+c(n−1,k−1)`.
5. Why do strings without two consecutive `1` bits satisfy `aₙ=aₙ₋₁+aₙ₋₂`? Ending with `0` leaves a prefix of length `n−1`; ending with `1` forces the suffix `01` and a prefix of length `n−2`.
6. Which decomposition gives rise to the Catalan recurrence? Answer: a nonempty Dyck path has the form `U P D Q`, where `P`, `Q` are two smaller Dyck paths.
7. Why must the cases be proved disjoint? So that each object is counted exactly once.
8. When are multiple states needed? When the current size alone is insufficient to determine subsequent valid choices; additional information such as a suffix or boundary state must be recorded.
9. Is the Catalan recurrence linear? Not in the usual linear form, because the formula contains the product `CₖCₙ₋₁₋ₖ`.
10. What role do initial conditions play? They determine values for the smallest structures and make the recurrence uniquely define the counting sequence.

Deriving a recurrence from combinatorial structure is the process of describing how an object is built from smaller components. Define the object, decompose into disjoint cases, verify that the combination mapping is one-to-one, and determine initial conditions. When those steps are clear, the recurrence is no longer a guessed formula but becomes a direct consequence of the structure being counted.
