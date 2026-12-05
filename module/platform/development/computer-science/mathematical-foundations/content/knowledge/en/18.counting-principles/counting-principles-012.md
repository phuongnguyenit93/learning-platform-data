# Double counting and bijective proofs

In the **Computer Science Mathematical Foundations** module, counting principles not only help calculate the number of possibilities but also provide ways to prove combinatorial identities. There are two especially useful techniques: **double counting** and **bijective proofs**. Double counting views the same set of objects from two perspectives and equates the two results; a bijective proof constructs a one-to-one pairing between two sets to show they have the same cardinality. Both methods appear in combinatorics, graphs, algorithm analysis, and verifying counting formulas.

## 1. Foundation: cardinality of finite sets

For a finite set `A`, denote `|A|` as the number of elements in the set. If `A` and `B` are two disjoint finite sets, then:

```text
|A ∪ B| = |A| + |B|
```

If two sets share common elements, double counting must be avoided:

```text
|A ∪ B| = |A| + |B| - |A ∩ B|
```

A **bijection** from `A` to `B` is a function `f: A → B` that is both injective and surjective:

- Injective: if `f(a₁)=f(a₂)` then `a₁=a₂`; two distinct elements are not mapped to the same element.
- Surjective: for every `b∈B`, there exists `a∈A` such that `f(a)=b`; no element of `B` is left out.

For two finite sets, a bijection exists between them if and only if they have the same number of elements. Therefore, to prove `|A|=|B|`, we can construct an explicit bijection instead of counting each set directly.

## 2. Bijective proofs

The idea of a bijective proof is to pair each object of one set with exactly one object of the other set, according to a reversible rule.

To prove two finite sets `A` and `B` have the same cardinality, we carry out:

1. Clearly identify the objects belonging to `A` and the objects belonging to `B`.
2. Define a function `f: A → B` by an explicit rule.
3. Prove `f` is injective.
4. Prove `f` is surjective, often by constructing the inverse function.
5. Conclude `|A|=|B|`.

### 2.1. Example: subsets and binary strings

Let the ground set be `[n]={1,2,...,n}`. Each subset `S⊆[n]` determines a binary string of length `n`:

- The `i`-th bit is `1` if `i∈S`.
- The `i`-th bit is `0` if `i∉S`.

For example with `[4]`, the set `S={1,3}` corresponds to the string `1010`.

This rule is a bijection: from the binary string we uniquely recover the set consisting of the positions that have bit `1`. Since there are `2^n` binary strings of length `n`, the number of subsets of `[n]` also equals:

```text
|P([n])| = 2ⁿ
```

This is a bijective proof between two representations of the same kind of information.

### 2.2. Example: subsets of size k and chosen positions

Consider two sets of objects:

- `A`: subsets `S⊆[n]` having exactly `k` elements.
- `B`: pairs `(T,x)` where `T⊆[n]` has `k−1` elements and `x∈[n]\T`.

We can pair `S∈A` with the pair `(S\{x},x)` by choosing an element `x∈S`. However, if we do not specify how to choose `x`, one set `S` has `k` ways to be paired. Thus, this pairing is not yet a bijection from `A` to `B`.

This point reminds us to define the function precisely. A valid approach is to consider the extended set `A'` consisting of pairs `(S,x)` where `S` is a `k`-element set and `x∈S`; the mapping:

```text
(S,x) ↦ (S\{x}, x)
```

is a bijection from `A'` to `B`. We will use this exact set of pairs in the double counting technique later.

## 3. Double counting

Double counting is forming a finite set `X` of easily described objects, then computing `|X|` in two different ways. Since both ways count the same set `X`, the two resulting expressions must be equal.

General procedure:

1. Define the set of objects `X` precisely.
2. First count: group the objects according to a first property.
3. Second count: group that same set according to another property.
4. Write the two expressions for `|X|` and set them equal.
5. Derive the identity to be proved.

The essential point is that both counts must cover all of `X`, without missing any element or counting any twice.

## 4. Example: sum of degrees in a graph

Consider a finite undirected graph `G=(V,E)` without loops. Consider the set:

```text
X = {(v,e) | v∈V, e∈E và v là một đầu mút của e}
```

Each element of `X` is an incidence relation between a vertex and an edge.

**Counting by vertices:** for a vertex `v`, there are `degree(v)` edges incident to it. Summing over all vertices:

```text
|X| = Σ_{v∈V} degree(v)
```

**Counting by edges:** each undirected edge without loops has exactly two endpoints, so it contributes exactly two pairs to `X`. Since there are `|E|` edges:

```text
|X| = 2|E|
```

Equating the two results:

```text
Σ_{v∈V} degree(v) = 2|E|
```

This is the **handshaking lemma**. It is called so because each edge is like a handshake, counted once at each endpoint.

For example, if a graph has vertex degrees `2, 3, 1, 2`, the sum of degrees is `8`, so the graph has `8/2=4` edges.

The no-loop condition ensures each edge contributes two distinct endpoints. If loops are allowed and the degree of a vertex with a loop counts the loop twice, the formula still holds under that convention; the convention should be stated clearly when working with multigraphs.

## 5. Example: total number of subsets by size

We already know a set with `n` elements has `2^n` subsets. We can also count subsets by their number of elements:

```text
2ⁿ = Σ_{k=0}^{n} C(n,k)
```

Here `C(n,k)` or `binom(n,k)` is the number of ways to choose `k` elements from `n` elements.

**First way:** each element has two independent choices: belong to or not belong to the subset. There are `2^n` subsets.

**Second way:** partition the subsets by size `k`. For each `k`, there are `C(n,k)` subsets. Summing from `k=0` to `n` gives the total number of subsets.

Since both ways count the same set of all subsets of `[n]`, the identity above follows. This is also a consequence of the binomial expansion when setting both variables to `1`.

## 6. Example: weighted sum by subset size

We prove the identity:

```text
Σ_{k=0}^{n} k C(n,k) = n 2ⁿ⁻¹,  n ≥ 1
```

Consider the set of pairs:

```text
X = {(S,x) | S⊆[n], x∈S}
```

An element of `X` consists of a subset `S` and a marked element `x` inside `S`.

**Counting by subset size:** if `|S|=k`, there are `C(n,k)` ways to choose `S`, and then `k` ways to choose the element `x∈S`. Total number of pairs:

```text
|X| = Σ_{k=0}^{n} k C(n,k)
```

**Counting by the marked element:** there are `n` ways to choose `x∈[n]`. After fixing `x`, each remaining element in `[n]\{x}` has two choices: belong to or not belong to `S`. Therefore, there are `2ⁿ⁻¹` ways to choose `S` containing `x`. Hence:

```text
|X| = n 2ⁿ⁻¹
```

Equating the two counts gives the result:

```text
Σ_{k=0}^{n} k C(n,k) = n 2ⁿ⁻¹
```

Example with `n=3`:

```text
0·C(3,0) + 1·C(3,1) + 2·C(3,2) + 3·C(3,3)
= 0 + 3 + 6 + 3
= 12

3·2² = 12
```

## 7. Pascal's identity by counting two cases

For `0 < k < n`, we have:

```text
C(n,k) = C(n-1,k) + C(n-1,k-1)
```

Consider all subsets `S⊆[n]` with exactly `k` elements. Split into two disjoint cases:

- **Not containing element `n`:** choose all `k` elements from `[n−1]`, giving `C(n−1,k)` ways.
- **Containing element `n`:** since `n` is already chosen, choose `k−1` more elements from `[n−1]`, giving `C(n−1,k−1)` ways.

The two cases do not overlap and cover every set `S`. Adding the counts of the two cases yields Pascal's identity.

This is double counting via a partition: classifying objects based on whether a fixed element appears or not.

## 8. Vandermonde's identity

For two disjoint sets `A`, `B` having `m`, `n` elements respectively, the number of ways to choose `r` elements from `A∪B` is:

```text
C(m+n,r) = Σ_k C(m,k) C(n,r-k)
```

In the sum, we only need to take `k` satisfying `0≤k≤m` and `0≤r−k≤n`; we can adopt the convention `C(u,v)=0` if `v<0` or `v>u` to write the sum over all integers `k`.

**Direct count:** `A∪B` has `m+n` elements, so there are `C(m+n,r)` subsets of `r` elements.

**Counting by the number of elements taken from `A`:** if we choose exactly `k` elements from `A`, we must choose `r−k` elements from `B`. There are `C(m,k)C(n,r−k)` ways. Summing over all valid `k`:

```text
|X| = Σ_k C(m,k) C(n,r-k)
```

Both ways count the same set of all `r`-element subsets of `A∪B`, yielding Vandermonde's identity.

For example, split `8` objects into two groups of `4` elements each; the number of ways to choose `3` objects is:

```text
C(8,3) = C(4,0)C(4,3)
       + C(4,1)C(4,2)
       + C(4,2)C(4,1)
       + C(4,3)C(4,0)
       = 4 + 24 + 24 + 4
       = 56
```

## 9. Symmetry identity of binomial coefficients by bijection

We have:

```text
C(n,k) = C(n,n-k)
```

Consider the set `A` of `k`-element subsets of `[n]`, and the set `B` of `n−k`-element subsets of `[n]`. Define:

```text
f(S) = [n] \ S
```

Since `|S|=k`, the complement has `n−k` elements, so `f(S)∈B`. The mapping is a bijection because applying the complement operation a second time returns the original set:

```text
f(f(S)) = [n] \ ([n] \ S) = S
```

Therefore `A` and `B` have the same cardinality, implying `C(n,k)=C(n,n−k)`.

This is a classic bijective proof: a simple rule, defined on every object, and self-inverting.

## 10. Sum of squares of binomial coefficients

Another identity is:

```text
Σ_{k=0}^{n} C(n,k)² = C(2n,n)
```

**Direct count:** there are `2n` elements in two disjoint groups, each with `n` elements. The number of ways to choose `n` elements from the union of the two groups is `C(2n,n)`.

**Counting by the number of elements taken from the first group:** if `k` elements are chosen from the first group, `n−k` elements must be chosen from the second group. The number of ways is:

```text
C(n,k) C(n,n-k) = C(n,k)²
```

Summing over `k=0,...,n` gives the sum on the left-hand side. Since both ways count the same `n`-element subsets, the identity is proved.

## 11. How do double counting and bijection differ?

The two techniques are related but have different focuses:

| Aspect | Double counting | Bijective proof |
|---|---|---|
| Main subject | One set `X` counted in two ways | Two sets `A`, `B` to be proved of equal cardinality |
| Approach | Partition or group `X` by two properties | Construct a pairing function `f:A→B` |
| What must be proved | Each count covers `X` exactly once | The function `f` is injective and surjective |
| Result | Two expressions counting the same `|X|` are equal | `|A|=|B|` |

In practice, a double counting proof can be interpreted as a bijection between two descriptions of the same object. Conversely, a bijection can also be viewed as a way to prove two sets have the same number of elements without listing them directly.

## 12. Applications in computer science

**Graph analysis.** The handshaking lemma relates the sum of degrees to the number of edges. From this it follows that the number of vertices of odd degree is always even: the sum of degrees equals `2|E|`, which is even, so the number of odd terms in the sum must be even.

**Verifying combinatorial formulas.** Formulas about subsets, combinations, and partitions can be proved by counting the same set by size, marked element, or group containing an element.

**Analyzing brute-force algorithms.** Counting pairs `(S,x)` or configurations with a marked element helps compute how many times a loop executes, how many edges are traversed, or how many states are examined.

**Data structure design.** A bijection between two encodings helps prove that a storage representation has the same number of states or can be converted back and forth without losing information.

**State counting and testing.** Double counting can determine the number of valid configurations, strings satisfying a condition, or cases to test; bijections help build input generators from a representation that is easier to enumerate.

## 13. How to choose the right technique

When you need to prove two counting formulas are equal, try the following questions:

1. Do both sides count the same kind of object but by different classifications? If yes, use double counting.
2. Can an object of the first set be uniquely described by an object of the second set? If yes, try constructing a bijection.
3. Is there a special element to split objects into two disjoint cases? If yes, try partitioning by that element as in Pascal's proof.
4. Can an element, edge, position, or component within an object be marked? The set of pairs consisting of an object and a mark often produces a weighted sum identity.
5. Is the pairing rule reversible? If not, check whether the mapping is many-to-one or misses objects.

## 14. Common mistakes

1. **Not defining the set being counted:** without knowing precisely what an object is, it is easy to miss elements or count twice.
2. **The two counts actually count two different sets:** it must be proved that both describe the same set `X`.
3. **Non-disjoint partition:** an object belonging to multiple cases will be counted multiple times.
4. **Incomplete partition:** an object belonging to no case will be missed.
5. **Calling a mapping a bijection after only proving injectivity:** surjectivity is also needed.
6. **Not clearly defining the inverse function:** an explicit inverse function is often a concise way to prove bijectivity.
7. **Choosing a marked element but forgetting the number of choices:** a `k`-element set has `k` ways to choose a marked element, not just one way.
8. **Confusing `C(n,k)` with `C(n,n-k)`:** the two numbers are equal but represent two different ways of choosing; the complement bijection should be stated to explain why.
9. **Ignoring boundary conditions:** combinatorial formulas require specifying the valid domain of `n`, `k` and coefficients outside the domain.
10. **Using numerical examples in place of a proof:** checking a few values helps detect errors but does not prove the identity holds for all parameters.

## 15. Procedure for writing a counting proof

1. State the identity to be proved and the parameter domain.
2. Define the relevant finite set of objects.
3. If using a bijection, clearly state the two sets and the mapping formula.
4. If using double counting, describe the two ways of counting the same set in turn.
5. Prove there are no omissions and no double counts; for a bijection, prove injectivity and surjectivity.
6. Write the two expressions for the same cardinality and equate them.
7. Check a small example to confirm the interpretation, while keeping the general proof as the basis for the conclusion.

## 16. Self-check

1. What two properties must a bijection satisfy? Answer: injective and surjective.
2. Why does `[n]` have `2^n` subsets? Answer: there is a bijection with binary strings of length `n`.
3. What does the handshaking lemma state? Answer: `Σ_{v∈V} degree(v)=2|E|` for an undirected graph without loops under the standard convention.
4. Why is the sum of vertex degrees even? Answer: each edge contributes two to the sum.
5. How is the identity `Σ C(n,k)=2^n` proved? Answer: counting subsets directly and grouping them by size.
6. What does the set of pairs `(S,x)` in `Σ kC(n,k)=n2^(n−1)` consist of? Answer: `S⊆[n]` and `x∈S`.
7. Why is `C(n,k)=C(n,n−k)`? Answer: taking the complement is a bijection between `k`-element subsets and `n−k`-element subsets.
8. In Vandermonde's identity, what does `k` represent? Answer: the number of elements chosen from the first group.
9. Why must surjectivity be checked when proving a bijection? Answer: to ensure every element of the target set is mapped to.
10. When should double counting be used? Answer: when the same set of objects can be naturally classified and counted from two different viewpoints.

Double counting and bijective proofs turn a combinatorial identity into an argument about concrete objects. Define the set to be counted, ensure every object is counted exactly once, and choose an appropriate grouping or pairing rule. When you do that, many formulas that look like mere algebraic manipulations will have a clear combinatorial explanation.
