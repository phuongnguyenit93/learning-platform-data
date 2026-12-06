# Proving set equality via mutual inclusion

In the **Set Theory** chapter, this lesson presents the method of proving two sets equal by proving each set is a subset of the other. This is a foundational technique of discrete mathematics: instead of comparing two sets directly, we take an arbitrary element and prove it belongs to the second set, then perform the reverse direction.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it trains reasoning about correctness, analyzing algorithm growth, and modeling problems with mathematical notation and structures. The mutual inclusion method is used to prove set identities, verify query results, analyze datasets, and check transformations on mathematical structures.

After this lesson, learners can:

- State the definition of subset and equality of two sets.
- Convert the goal `A = B` into two goals `A ⊆ B` and `B ⊆ A`.
- Write inclusion proofs by taking an arbitrary element and reasoning from membership conditions.
- Prove basic set identities using the element method.
- Distinguish inclusion from proper inclusion and identify arguments missing one direction.
- Use this method to verify specifications and data transformations in computer science.

## 1. Subsets and the inclusion relation

Given two sets `A` and `B`. We say `A` is a **subset** of `B`, denoted `A ⊆ B`, if every element belonging to `A` also belongs to `B`:

\[
A\subseteq B
\quad\Longleftrightarrow\quad
\forall x\,(x\in A\Rightarrow x\in B).
\]

To prove `A ⊆ B`, we do not need to list every element of `A`. We take an arbitrary element `x`, assume `x ∈ A`, and then prove `x ∈ B`. Because `x` was chosen arbitrarily, the conclusion holds for every element of `A`.

Some basic properties:

- **Reflexive:** `A ⊆ A` for every set `A`.
- **Transitive:** if `A ⊆ B` and `B ⊆ C`, then `A ⊆ C`.
- **Empty set:** `∅ ⊆ A` for every set `A`, because no element of `∅` can serve as a counterexample.

If `A ⊆ B` but `A ≠ B`, we say `A` is a **proper subset** of `B`, denoted `A ⊊ B` (some texts use `A ⊂ B`; check the notation convention of the text). Proper inclusion requires at least one element belonging to `B` that does not belong to `A`.

## 2. Equality of two sets and the principle of extensionality

Two sets `A` and `B` are equal when they have the exact same elements. This principle is called the **principle of extensionality of sets**:

\[
A=B
\quad\Longleftrightarrow\quad
\forall x\,(x\in A\Longleftrightarrow x\in B).
\]

From the definition of a subset, we have the equivalent criterion:

\[
\boxed{A=B\quad\Longleftrightarrow\quad
(A\subseteq B)\land(B\subseteq A).}
\]

This is the method of **proof by mutual inclusion** or **two-way proof**. We split the goal into two parts:

1. Prove `A ⊆ B`: every element of `A` belongs to `B`.
2. Prove `B ⊆ A`: every element of `B` belongs to `A`.

When both directions hold, each set contains all elements of the other. Therefore, they have the same elements and are equal.

The key point to remember is that one direction of inclusion alone is not sufficient. `A ⊆ B` only tells us that `A` lies inside `B`; `B` can still contain additional elements. To conclude equality, the reverse direction must also be proved.

## 3. Template for a proof by mutual inclusion

When proving `A = B`, one can present it following this template:

```text
Ta chứng minh A = B.

Chiều 1: A ⊆ B.
Lấy x tùy ý và giả sử x ∈ A.
Từ định nghĩa của A và các giả thiết, suy ra x ∈ B.
Vậy A ⊆ B.

Chiều 2: B ⊆ A.
Lấy x tùy ý và giả sử x ∈ B.
Từ định nghĩa của B và các giả thiết, suy ra x ∈ A.
Vậy B ⊆ A.

Từ hai chiều bao hàm, kết luận A = B.
```

In each direction, the element `x` must be chosen **arbitrarily**. One should not pick a specific value and treat it as a proof for all elements, unless the set under consideration actually has only one element and this has already been established.

A shorter way of writing is to start from `x ∈ A` and prove equivalence to `x ∈ B`, but one must ensure all transformation steps are reversible. If only one direction of implication is derived, only one inclusion relation has been proved.

## 4. Example 1: two ways to describe the set of even numbers

Consider two subsets of integers:

\[
A=\{n\in\mathbb Z\mid n\text{ is even}\},
\]

\[
B=\{2k\mid k\in\mathbb Z\}.
\]

We prove `A = B`.

**Direction 1: prove `A ⊆ B`.** Take an arbitrary `n` in `A`. By definition of `A`, `n` is an even integer. Therefore, there exists `k ∈ ℤ` such that `n=2k`. By definition of `B`, we have `n ∈ B`. Thus `A ⊆ B`.

**Direction 2: prove `B ⊆ A`.** Take an arbitrary `n` in `B`. By definition of `B`, there exists `k ∈ ℤ` such that `n=2k`. Because `k` is an integer, `n` is an even integer. Therefore `n ∈ A`. Thus `B ⊆ A`.

From both directions, it follows that:

\[
\boxed{A=B.}
\]

This example shows that two sets can be described using different wording: one set uses the property "even number", while the other uses the representation form `2k`. The two-way proof confirms that the two descriptions produce the same set.

## 5. Example 2: proving the distributive law of intersection over union

For three sets `A`, `B`, `C`, we prove:

\[
\boxed{A\cap(B\cup C)=(A\cap B)\cup(A\cap C).}
\]

By definition:

- `x ∈ A ∩ (B ∪ C)` if and only if `x ∈ A` and (`x ∈ B` or `x ∈ C`).
- `x ∈ (A ∩ B) ∪ (A ∩ C)` if and only if (`x ∈ A` and `x ∈ B`) or (`x ∈ A` and `x ∈ C`).

We present it in two directions.

**Direction 1:** assume `x ∈ A ∩ (B ∪ C)`. Then `x ∈ A` and `x ∈ B ∪ C`. Since `x ∈ B ∪ C`, we have `x ∈ B` or `x ∈ C`.

- If `x ∈ B`, then `x ∈ A ∩ B`, so `x ∈ (A ∩ B) ∪ (A ∩ C)`.
- If `x ∈ C`, then `x ∈ A ∩ C`, so `x ∈ (A ∩ B) ∪ (A ∩ C)`.

In both cases, the conclusion holds. Thus:

\[
A\cap(B\cup C)\subseteq(A\cap B)\cup(A\cap C).
\]

**Direction 2:** assume `x ∈ (A ∩ B) ∪ (A ∩ C)`. Then at least one of two cases occurs:

- `x ∈ A ∩ B`, which implies `x ∈ A` and `x ∈ B`. Therefore `x ∈ B ∪ C`, so `x ∈ A ∩ (B ∪ C)`.
- `x ∈ A ∩ C`, which implies `x ∈ A` and `x ∈ C`. Therefore `x ∈ B ∪ C`, so `x ∈ A ∩ (B ∪ C)`.

Thus:

\[
(A\cap B)\cup(A\cap C)\subseteq A\cap(B\cup C).
\]

From both directions of inclusion, we obtain the desired identity.

## 6. Example 3: difference of two sets and intersection with complement

Let `U` be the universal set, `A,B ⊆ U`, and `Bᶜ = U \ B` be the complement of `B` in `U`. The difference of two sets is defined as:

\[
A\setminus B=\{x\in U\mid x\in A\land x\notin B\}.
\]

We prove:

\[
\boxed{A\setminus B=A\cap B^c.}
\]

**Direction 1:** take `x ∈ A \ B`. By definition, `x ∈ A` and `x ∉ B`. Because `x ∈ U` and does not belong to `B`, we have `x ∈ Bᶜ`. Therefore `x ∈ A ∩ Bᶜ`. It follows that `A \ B ⊆ A ∩ Bᶜ`.

**Direction 2:** take `x ∈ A ∩ Bᶜ`. Then `x ∈ A` and `x ∈ Bᶜ`. By definition of complement, `x ∈ U` and `x ∉ B`. Thus `x ∈ A \ B`. It follows that `A ∩ Bᶜ ⊆ A \ B`.

Hence the two sets are equal. This example emphasizes that when using complements, the universal set `U` must be specified; without stating the universal set, complement notation may be ambiguous.

## 7. Example 4: image of a union under a function

Given a function `f: X → Y` and two subsets `A,B ⊆ X`. The image of set `A` is:

\[
f(A)=\{f(x)\mid x\in A\}.
\]

We prove:

\[
\boxed{f(A\cup B)=f(A)\cup f(B).}
\]

**Direction 1:** take `y ∈ f(A ∪ B)`. By definition of image, there exists `x ∈ A ∪ B` such that `y=f(x)`. Since `x ∈ A ∪ B`, we have `x ∈ A` or `x ∈ B`.

- If `x ∈ A`, then `y=f(x) ∈ f(A)`.
- If `x ∈ B`, then `y=f(x) ∈ f(B)`.

Therefore `y ∈ f(A) ∪ f(B)`, which implies `f(A ∪ B) ⊆ f(A) ∪ f(B)`.

**Direction 2:** take `y ∈ f(A) ∪ f(B)`. Then `y ∈ f(A)` or `y ∈ f(B)`.

- If `y ∈ f(A)`, there exists `x ∈ A` such that `y=f(x)`. Since `A ⊆ A ∪ B`, we have `x ∈ A ∪ B`, so `y ∈ f(A ∪ B)`.
- If `y ∈ f(B)`, there exists `x ∈ B` such that `y=f(x)`. Since `B ⊆ A ∪ B`, we also have `y ∈ f(A ∪ B)`.

Thus `f(A) ∪ f(B) ⊆ f(A ∪ B)`. Combining both directions, we have equality.

This identity holds for every function `f`, without requiring injectivity or surjectivity assumptions. When working with the intersection of two sets, the image of an intersection is always included in the intersection of the images; the reverse direction generally requires an additional condition such as injectivity. One should not mechanically apply the distributive law of image over union to intersection.

## 8. Using logical equivalence to shorten proofs

An element-wise proof can be written as a chain of equivalences:

\[
x\in A
\Longleftrightarrow P(x)
\Longleftrightarrow Q(x)
\Longleftrightarrow x\in B.
\]

If every `⇔` symbol is justified by a definition or valid logical law, we can conclude `A=B` by the principle of extensionality.

For example, for sets `A,B,C`:

\[
\begin{aligned}
x\in A\cap(B\cup C)
&\Longleftrightarrow x\in A\land(x\in B\lor x\in C)\\
&\Longleftrightarrow (x\in A\land x\in B)\lor
                    (x\in A\land x\in C)\\
&\Longleftrightarrow x\in(A\cap B)\cup(A\cap C).
\end{aligned}
\]

This equivalence chain condenses both directions of inclusion into a single line of reasoning. However, if any step is only an implication `⇒` rather than an equivalence `⇔`, one cannot conclude that the two sets are equal from that chain alone.

## 9. Proving proper inclusion

To prove `A ⊊ B`, both are needed:

\[
A\subseteq B
\quad\text{and}\quad
\exists x\,(x\in B\land x\notin A).
\]

The first part proves every element of `A` lies in `B`. The second part provides a witness belonging to `B` but not belonging to `A`, thereby proving the two sets are not equal.

For example, `2ℤ ⊊ ℤ`:

- Every even integer is an integer, so `2ℤ ⊆ ℤ`.
- The number `1` belongs to `ℤ` but does not belong to `2ℤ`, so `ℤ` has an element not belonging to `2ℤ`.

Therefore `2ℤ` is a proper subset of `ℤ`.

## 10. Common mistakes

| Mistake | Why is it insufficient or wrong? | How to fix |
|---|---|---|
| Proving only `A ⊆ B` and concluding `A = B` | `B` may contain elements not belonging to `A` | Also prove `B ⊆ A` |
| Picking a specific element to prove inclusion | One example does not represent all elements | Take an arbitrary element from the source set |
| Starting from `x ∈ A` but using what is to be proved `x ∈ B` | Circular reasoning | Use only definitions, hypotheses, and already-proved results |
| Reversing a non-equivalent implication | May lose one direction of inclusion | Check reversibility conditions or prove separately |
| Omitting the domain of a variable | May use the wrong universal set, especially with complements | Explicitly state `x ∈ U` or the domain under consideration |
| Confusing `⊆` with `⊊` | Inclusion is not necessarily proper inclusion | To prove proper inclusion, find an element of the larger set not belonging to the smaller set |
| Relying on Venn diagrams as a proof | Diagrams illustrate one arrangement, not all sets | Write an argument for an arbitrary element |

Another mistake is using element counts to completely replace inclusion proofs. For finite sets, if `A ⊆ B` and `|A|=|B|` have already been proved, we can deduce `A=B`. However, finiteness and cardinality equality must be established. Merely knowing two sets have the same number of elements is not enough to conclude they are equal; for example, `{1,2}` and `{3,4}` have the same cardinality but are not equal.

## 11. Connection to specifications and data processing

The mutual inclusion method is useful when two expressions describe the same dataset in two different ways.

**Data filtering example.** Suppose `A` is the set of records with status `active`, while `B` is the set of records queried by the condition `status = ACTIVE`. To prove the two filtering methods give the same result, we need:

- Every record included in `A` satisfies the query condition of `B`.
- Every record included in `B` by the query satisfies the definition of `A`.

If only the first direction is proved, the query may miss valid records. If only the second direction is proved, the query may return extra records. Both directions ensure the two result sets match.

**Access permission example.** Let `A` be the set of users permitted access according to policy, and `B` be the set of users for whom the permission-checking function returns `true`. Proving `A=B` requires confirming that the function accepts every valid user and accepts no user outside the policy.

In both cases, the element `x` can be a record, user, identifier, or any object. The proof structure does not change: take an arbitrary element, expand the definitions, and prove the corresponding membership condition.

## 12. Procedure for execution

When proving two sets `A` and `B` are equal, follow these steps:

1. **Write the definitions of the two sets:** convert verbal descriptions into membership conditions `P(x)` and `Q(x)`.
2. **Identify the domain:** clearly state which universal set or domain element `x` is drawn from.
3. **Prove the first direction:** assume `x ∈ A`, use definitions to deduce `x ∈ B`.
4. **Prove the second direction:** assume `x ∈ B`, use definitions to deduce `x ∈ A`.
5. **Conclude:** invoke the extensionality criterion or mutual inclusion criterion to conclude `A=B`.
6. **Check edge cases:** examine the empty set, universal set, boundary elements, and complement conditions if applicable.

Before finishing, ask yourself:

- Does each direction start from the correct assumption of belonging to the source set?
- Is the chosen element arbitrary?
- Is the definition of the target set used to prove membership?
- Is every transformation step reversible, or only an implication?
- Do both sets share the same universal set and the same interpretation of elements?
- If the conclusion is proper inclusion, has a witness proving the two sets differ been provided?

## 13. Key takeaways

- `A ⊆ B` means every element of `A` belongs to `B`.
- Two sets are equal if and only if each set is a subset of the other.
- To prove one direction of inclusion, take an arbitrary element of the source set and prove it belongs to the target set.
- To prove equality, both directions must be completed; one direction proves only inclusion.
- A chain of logical equivalences on membership conditions can be used to write a concise proof.
- Proper inclusion additionally requires an element belonging to the larger set that does not belong to the smaller set.
- The two-way method helps verify two ways of defining, filtering, or representing the same dataset.