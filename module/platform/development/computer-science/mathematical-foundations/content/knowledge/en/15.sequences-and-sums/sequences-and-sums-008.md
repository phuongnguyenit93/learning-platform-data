# Index shifting and summation range transformations

In the **Computer Science Mathematical Foundations** module, summation notation helps describe loop counts, total algorithm costs, numbers of choices, and many other discrete quantities. When shifting indices or transforming a summation range, we are rewriting the same collection of terms in another way. For the transformation to be valid, three factors must be tracked simultaneously: **the index range**, **the expression of the term**, and **how each element of the range is paired with the corresponding term**. For finite sums, a bijection between two index ranges is a safe basis for changing variables; for infinite series, convergence conditions must also be considered.

## 1. Summation notation and dummy indices

For a sequence `(a_k)` and two integers `m ≤ n`, a finite sum is written:

```text
Σ_{k=m}^{n} a_k = a_m + a_{m+1} + ... + a_n
```

`k` is the **summation index**; it runs through the integer values from `m` to `n`, inclusive of both endpoints. `a_k` is the term corresponding to index `k`.

The index `k` is a dummy variable in summation notation: renaming it to another symbol does not change the sum, provided the expression and index range are updated consistently.

```text
Σ_{k=1}^{n} k² = Σ_{j=1}^{n} j²
```

The two sums above are equal because `k` and `j` are just names for the running variable. However, if the index is renamed without updating part of the expression or bounds, a different sum may be created.

By convention, a sum over an empty range equals `0`. Therefore if `m > n` then:

```text
Σ_{k=m}^{n} a_k = 0
```

This convention is useful when splitting an index range into segments and when writing formulas with boundary cases.

## 2. Principle of index transformation via bijection

Suppose `I` and `J` are two finite index sets, and `φ: J → I` is a **bijection**. For each `j ∈ J`, the new term is taken from the old term with index `φ(j)`. Then:

```text
Σ_{i∈I} a_i = Σ_{j∈J} a_{φ(j)}
```

A bijection guarantees two things:

- Every old term is included in the new sum exactly once.
- No new term is added outside the original domain.

This is the general principle behind index shifting, reversing order, changing from `0`-based to `1`-based indexing, or re-describing the domain with another variable.

For example, with `I = {3,4,5,6,7}` and `J = {1,2,3,4,5}`, the mapping `φ(j)=j+2` is a bijection. Therefore:

```text
Σ_{k=3}^{7} a_k = Σ_{j=1}^{5} a_{j+2}
```

We shifted the index while preserving the same five terms.

## 3. Index shifting

### 3.1. Shifting the index forward

Let `j = k + c`, with `c` an integer constant. As `k` runs from `m` to `n`, `j` runs from `m+c` to `n+c`, and `k = j-c`. Therefore:

```text
Σ_{k=m}^{n} a_{k+c} = Σ_{j=m+c}^{n+c} a_j
```

Example:

```text
Σ_{k=0}^{n-1} a_{k+1} = Σ_{j=1}^{n} a_j
```

The left-hand side takes the terms `a₁, a₂, ..., aₙ`; the right-hand side lists those exact same terms.

### 3.2. Shifting the index backward

Let `j = k - c`, so `k = j + c`. Then:

```text
Σ_{k=m}^{n} a_{k-c} = Σ_{j=m-c}^{n-c} a_j
```

Example:

```text
Σ_{k=3}^{7} (k-2)²
= Σ_{j=1}^{5} j²
```

Here `j=k-2`; the lower bound changes from `3` to `1`, the upper bound changes from `7` to `5`, while the expression `(k-2)²` becomes `j²`.

### 3.3. Shifting both range and terms

One must distinguish two forms:

```text
Σ_{k=m}^{n} a_{k+c} = Σ_{j=m+c}^{n+c} a_j
Σ_{k=m}^{n} a_k     = Σ_{j=m+c}^{n+c} a_{j-c}
```

The first line transforms the index appearing in the term; the second line changes the index name so that the range is shifted. Write out the variable substitution and inverse expression clearly before changing bounds to avoid mismatches.

## 4. Reversing the index direction

For a finite sum, we can list the same terms in reverse order without changing the value of the sum. Let:

```text
j = m + n - k
k = m + n - j
```

When `k=m`, `j=n`; when `k=n`, `j=m`. Therefore:

```text
Σ_{k=m}^{n} a_k = Σ_{j=m}^{n} a_{m+n-j}
```

Example:

```text
Σ_{k=1}^{4} k · 2^k
= Σ_{j=1}^{4} (5-j) · 2^(5-j)
```

The two sums contain the exact four corresponding terms, differing only in listing order.

Index reversal is often useful when the term depends on the distance to the upper bound, e.g., `a_{n-k}`, or when wanting to turn a sum starting at `0` into a sum starting at `1`.

## 5. Changing indices by stride

Not every index change turns the range into a segment of consecutive integers. If we set `j = ck + d` with `c > 1`, the values of `j` belong only to an arithmetic progression.

```text
Σ_{k=m}^{n} a_{ck+d}
= a_{cm+d} + a_{c(m+1)+d} + ... + a_{cn+d}
```

Example:

```text
Σ_{k=1}^{4} a_{2k} = a₂ + a₄ + a₆ + a₈
```

It must not be written as `Σ_{j=2}^{8} a_j`, because that notation also includes `a₃, a₅, a₇`.

A familiar application is splitting a sum into even and odd indices:

```text
Σ_{k=0}^{2n-1} a_k
= Σ_{j=0}^{n-1} a_{2j} + Σ_{j=0}^{n-1} a_{2j+1}
```

The two index sets `{0,2,...,2n-2}` and `{1,3,...,2n-1}` are disjoint, and their union equals `{0,1,...,2n-1}`. Each index appears exactly once.

## 6. Splitting the summation range into disjoint parts

If a finite index domain `I` is partitioned into pairwise disjoint subsets `I₁, I₂, ..., I_r`, then:

```text
I = I₁ ∪ I₂ ∪ ... ∪ I_r
I_p ∩ I_q = ∅ khi p ≠ q
```

and:

```text
Σ_{i∈I} a_i = Σ_{i∈I₁} a_i + Σ_{i∈I₂} a_i + ... + Σ_{i∈I_r} a_i
```

The disjointness condition guarantees no term is double-counted. The condition that the union equals `I` guarantees no term is omitted.

### 6.1. Splitting a range into two adjacent ranges

For `m ≤ r < n`:

```text
Σ_{k=m}^{n} a_k = Σ_{k=m}^{r} a_k + Σ_{k=r+1}^{n} a_k
```

Example:

```text
Σ_{k=1}^{10} k = Σ_{k=1}^{4} k + Σ_{k=5}^{10} k
```

This is the range-splitting operation commonly used in induction proofs, recursive algorithm analysis, and block-wise data processing.

### 6.2. Splitting by parity or condition

A domain can be split according to a property instead of a cut point. For instance, for `n ≥ 1`:

```text
Σ_{k=1}^{2n} a_k
= Σ_{j=1}^{n} a_{2j-1} + Σ_{j=1}^{n} a_{2j}
```

We can also split according to a condition `P(k)` and its negation:

```text
Σ_{k∈I} a_k
= Σ_{k∈I, P(k)} a_k + Σ_{k∈I, not P(k)} a_k
```

For example, the total cost of operations can be split into read operations and write operations if these two groups cover all operations and each operation belongs to exactly one group.

## 7. Merging sums over different domains

If two domains `A` and `B` are disjoint, the two sums can be merged:

```text
Σ_{i∈A} a_i + Σ_{i∈B} a_i = Σ_{i∈A∪B} a_i
```

If two domains overlap, terms in the intersection will be counted twice on the left-hand side. When merging, the intersection must be subtracted:

```text
Σ_{i∈A} a_i + Σ_{i∈B} a_i
= Σ_{i∈A∪B} a_i + Σ_{i∈A∩B} a_i
```

Therefore:

```text
Σ_{i∈A∪B} a_i
= Σ_{i∈A} a_i + Σ_{i∈B} a_i - Σ_{i∈A∩B} a_i
```

This is the weighted version of the principle of inclusion-exclusion for two sets.

## 8. Transforming nested sums

Nested sums have multiple indices. When changing the order of summation, the **domain of index tuples** must be preserved.

### 8.1. Rectangular domain

With an index domain that is a Cartesian product `{1,...,m} × {1,...,n}`, we can swap the order of the two finite sums:

```text
Σ_{i=1}^{m} Σ_{j=1}^{n} a_{i,j}
= Σ_{j=1}^{n} Σ_{i=1}^{m} a_{i,j}
```

For example, summing all elements of an `m × n` matrix can be done row by row or column by column. Both ways take every pair `(i,j)` exactly once.

### 8.2. Triangular domain

With the domain `1 ≤ j ≤ i ≤ n`, we have:

```text
Σ_{i=1}^{n} Σ_{j=1}^{i} a_{i,j}
= Σ_{j=1}^{n} Σ_{i=j}^{n} a_{i,j}
```

The left-hand side fixes `i`, then lets `j` run from `1` to `i`. The right-hand side fixes `j`, then lets `i` run from `j` to `n`. Both describe the same set of index pairs:

```text
D = {(i,j) ∈ ℤ² | 1 ≤ j ≤ i ≤ n}
```

For example, with `n=3`, the pairs are:

```text
(1,1), (2,1), (2,2), (3,1), (3,2), (3,3)
```

Swapping summation order does not mean just exchanging the two `Σ` symbols while keeping the bounds unchanged. One must re-describe the inner bounds of the second sum according to the domain of index pairs.

### 8.3. Pair-counting example

The number of integer pairs `(i,j)` satisfying `1 ≤ j ≤ i ≤ n` equals:

```text
Σ_{i=1}^{n} i = Σ_{j=1}^{n} (n-j+1)
```

The left-hand side counts by the value `i`: for fixed `i` there are `i` choices for `j`. The right-hand side counts by `j`: for fixed `j` there are `n-j+1` choices for `i`.

Therefore:

```text
1 + 2 + ... + n = n + (n-1) + ... + 1
                   = n(n+1)/2
```

This is an example of counting the same set of objects in two different ways.

## 9. Sums of differences and telescoping sums

Index shifting often helps terms cancel out. Consider:

```text
S = Σ_{k=1}^{n} (a_k - a_{k-1})
  = Σ_{k=1}^{n} a_k - Σ_{k=1}^{n} a_{k-1}
```

In the second sum, let `j=k-1`, so `j` runs from `0` to `n-1`:

```text
S = Σ_{k=1}^{n} a_k - Σ_{j=0}^{n-1} a_j
  = (a₁ + a₂ + ... + aₙ)
    - (a₀ + a₁ + ... + aₙ₋₁)
  = aₙ - a₀
```

This type of sum is called a **telescoping sum**. It appears in finite difference analysis, summation formula proofs, algorithm analysis, and approximation methods.

## 10. Sums over general index domains

A summation domain does not always have to be an integer segment. We can sum over any finite set:

```text
Σ_{x∈A} f(x)
```

For example, if `A` is the set of vertices of a graph, the sum `Σ_{v∈A} degree(v)` is the sum of vertex degrees. If vertex names are replaced by an index set `J` via a bijection `φ:J→A`, we have:

```text
Σ_{v∈A} degree(v) = Σ_{j∈J} degree(φ(j))
```

If a mapping is only surjective and not injective, an element of `A` may appear multiple times in the new sum. In that case, one must account for multiplicity or group indices with the same image; one cannot mechanically apply the bijection formula.

## 11. Infinite sums and convergence conditions

For an infinite series:

```text
Σ_{k=m}^{∞} a_k
```

it is understood as the limit of partial sums:

```text
S_N = Σ_{k=m}^{N} a_k
Σ_{k=m}^{∞} a_k = lim_{N→∞} S_N
```

Index shifting in infinite series requires more care than in finite sums.

### 11.1. Index shifting can introduce or drop boundary terms

Example:

```text
Σ_{k=1}^{∞} a_{k+1} = Σ_{j=2}^{∞} a_j
```

This is not `Σ_{j=1}^{∞} a_j`; the term `a₁` does not appear on the left-hand side. If the series converges, we have:

```text
Σ_{k=1}^{∞} a_{k+1} = Σ_{j=1}^{∞} a_j - a₁
```

The range after shifting must be preserved accurately, especially the starting bound and any terms removed or added.

### 11.2. Reordering a series

For an absolutely convergent series, permuting the terms does not change the sum. For a conditionally convergent series, changing the order can change the sum or cause the series to diverge. Therefore one must not arbitrarily apply the permutation property of finite sums to infinite series.

For multi-index series, theorems on changing summation order usually require conditions such as all terms being non-negative or the sum of absolute values converging. Without proving an appropriate condition, keep the original summation order.

## 12. Applications in algorithm analysis

**Shifting indices from `0` to `1`.** An array-processing loop may run `i=0,...,n-1`, while mathematical formulas are often written `k=1,...,n`. Setting `k=i+1` helps compare the two descriptions without missing elements.

**Analyzing divide-and-conquer algorithms.** The total cost can be split into processing subgroups and combining. Splitting the index range into disjoint segments helps prove that the total cost equals the sum of its components.

**Counting pairs and nested operations.** Swapping the summation order over a triangular domain helps count the number of pairs, iterations, or traversed edges in a more convenient way.

**Summing by equivalence classes.** Data can be grouped by parity, remainder modulo `m`, or object type. Splitting the range into disjoint classes helps compute the sum of each group and then merge them.

**Optimizing parallel processing.** When a summation range is partitioned into disjoint blocks and the combining operation is associative, each block's sum can be computed independently and the results merged. If the combining operation is not commutative, one must still pay attention to the merge order.

## 13. Safe index transformation procedure

When transforming a sum, follow these steps sequentially:

1. Write down the original index range, including bounds and stride.
2. Define the new variable using a clear formula, e.g., `j=k-c`.
3. Solve inversely to express the old index in terms of the new index.
4. Recompute the lower bound, upper bound, and stride of the new range.
5. Replace the old index throughout the entire term with the expression in the new index.
6. Check whether the mapping is one-to-one and covers the entire range to be summed.
7. If splitting the domain, check that the parts are disjoint and their union equals the original domain.
8. If swapping nested sum order, write down the set of index tuples before and after.
9. If it is an infinite series, check convergence and boundary terms before shifting indices or reordering.

## 14. Common mistakes

1. **Changing the variable only in the term while forgetting to change bounds:** this causes the new sum to cover the wrong domain.
2. **Changing bounds without changing the expression:** the new terms no longer correspond to the old terms.
3. **Off-by-one errors in bounds:** sums from `1` to `n` and from `0` to `n-1` have the same number of elements but not the same indices.
4. **Ignoring stride:** `a₂+a₄+a₆` does not equal the sum of all `a_j` from `j=2` to `6`.
5. **Splitting a domain with overlapping parts:** elements in the overlap are counted twice.
6. **Splitting a domain but missing elements:** the union of subdomains must cover the entire original domain.
7. **Swapping nested sum order while keeping bounds unchanged:** for triangular domains, the inner bounds depend on the outer index.
8. **Treating a many-to-one mapping as a bijection:** some terms may be repeated or undercounted.
9. **Arbitrarily reordering an infinite series:** conditionally convergent series do not have sum invariance under arbitrary permutations.
10. **Forgetting boundary terms when shifting a series:** shifting bounds of an infinite series can drop or add finitely many terms.

## 15. Self-check

1. In `Σ_{k=1}^{n} a_k`, what is the role of index `k`? Answer: dummy variable running across the index range from `1` to `n`.
2. If we set `j=k+2`, what do bounds `k=3,...,7` become? Answer: `j=5,...,9`, and we must substitute `k=j-2` in the term.
3. Which terms are in `Σ_{k=1}^{4} a_{2k}`? Answer: `a₂+a₄+a₆+a₈`.
4. Why can a sum be split by even and odd indices? Because the two index sets are disjoint and their union is the entire original domain.
5. When can two sums be merged into a sum over the union of two domains without adjustment? When the two domains are disjoint.
6. When swapping the summation order over the domain `1≤j≤i≤n`, what are the new bounds? Answer: `j=1,...,n`, then `i=j,...,n`.
7. What does the sum `Σ_{k=1}^{n}(a_k-a_{k-1})` simplify to? Answer: `a_n-a_0`.
8. Why cannot a conditionally convergent series be arbitrarily permuted? Because changing the order can alter the sum or convergence behavior.
9. What does index transformation via a bijection guarantee? Every term of the old domain appears exactly once and no out-of-domain term is added.

Index shifting and summation range transformation are operations that preserve the collection of terms, not merely variable renaming. Always identify the domain, the mapping between indices, and the term expression; for finite sums, check the bijection or partition; for infinite series, additionally check convergence and boundary terms. This approach keeps formula transformations accurate in proofs and algorithm analysis.
