# Uniqueness proofs

In the chapter **Proof Techniques**, this lesson presents how to prove that an object satisfying a condition is unique. The focus is on distinguishing existence from uniqueness, stating quantifiers accurately, and constructing an argument showing that any two objects both satisfying the condition must be the same object.

The lesson belongs to the module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it trains the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. Uniqueness proofs help establish that a specification determines a single result, a structure has exactly one special element, or a problem has a unique solution.

After the lesson, the learner can:

- Distinguish "at least one", "at most one", and "exactly one" object.
- Write unique-existence statements using quantifiers and predicates.
- Split a uniqueness proof into an existence part and an at-most-one part.
- Prove that two arbitrary objects satisfying the same property must be equal.
- Choose direct reasoning, contradiction, or the use of injectivity and structural properties.
- Distinguish uniqueness in the sense of equality from uniqueness up to an equivalence relation.
- Apply uniqueness thinking when proving the correctness of specifications and algorithms.

## 1. Three different requirements: existence, at most one, and uniqueness

Given a domain of objects `D` and a predicate `P(x)`, indicating that `x` has the property under consideration. Three statements must be distinguished:

| Statement | Meaning | Notation |
|---|---|---|
| Existence | At least one object satisfies `P` | `∃x ∈ D: P(x)` |
| At most one | No two different objects both satisfy `P` | `∀x,y ∈ D: (P(x) ∧ P(y)) → x = y` |
| Unique existence | At least one object satisfies `P` and every object satisfying `P` equals it | `∃!x ∈ D: P(x)` |

"At most one" allows there to be no object. "Unique existence" requires one object and no second object different from it.

For example, in an empty set, the statement "there is at most one element satisfying `P`" is vacuously true, whereas the statement "there is a unique element satisfying `P`" is false because there is no element. Therefore, merely proving that any two objects satisfying a condition are equal is not enough to conclude the object exists uniquely.

## 2. Formal definition of unique existence

The notation `∃!x ∈ D: P(x)` is expanded as:

\[
\exists x \in D\;\left(
P(x) \land \forall y \in D\,(P(y) \to y=x)
\right).
\]

Read in words:

> There is an object `x` in `D` satisfying `P`, and every object `y` in `D` that also satisfies `P` must equal `x`.

An equivalent way of writing, clearly separating the two parts, is:

\[
\underbrace{\exists x \in D\;P(x)}_{\text{existence}}
\quad\land\quad
\underbrace{\forall x,y \in D\,
((P(x)\land P(y))\to x=y)}_{\text{at most one}}.
\]

Therefore, the procedure for proving an object exists uniquely always consists of two tasks:

1. **Prove existence:** find or construct a concrete object and verify it satisfies the condition.
2. **Prove uniqueness:** assume two arbitrary objects both satisfy the condition and deduce they are equal.

The two tasks can be presented in the same proof, but one must ensure both are justified.

## 3. How to prove the existence part

The existence part is usually proved by providing a concrete witness. Call the chosen object `a`; we need to confirm:

\[
a \in D \quad\text{and}\quad P(a).
\]

For example, to prove the equation `3x + 5 = 20` has a real solution, choose `x = 5`. We have `3·5 + 5 = 20`, so `5` is a solution in `ℝ`.

In complex problems, a witness may be produced by a construction, an algorithm, or a known existence theorem. Regardless of the method used, state clearly which domain the object belongs to and why it satisfies the condition.

If the problem already gives an object and asks to prove it is unique, there is no need to reprove the existence of that object if existence is already assumed. However, when concluding "unique existence", state clearly whether the existence part is based on the hypothesis or has been proved in the solution.

## 4. How to prove the at-most-one part

This is the core part of a uniqueness proof. We take two arbitrary objects `x` and `y` in the domain `D`, assume both satisfy `P`, and prove `x = y`:

\[
\text{Take arbitrary }x,y\in D.\quad
P(x),P(y)\quad\Rightarrow\quad x=y.
\]

Because `x` and `y` are chosen arbitrarily, the conclusion holds for every pair of objects satisfying the condition. One must not choose two objects having extra special properties not guaranteed by the problem.

A commonly used proof skeleton:

```text
Giả sử x và y đều thuộc miền D và cùng thỏa mãn P.
Từ P(x), suy ra các hệ thức hoặc tính chất cần thiết.
Từ P(y), suy ra các hệ thức hoặc tính chất tương ứng.
Kết hợp các hệ thức để chứng minh x = y.
Vậy có nhiều nhất một đối tượng thỏa mãn P.
```

The endpoint must be **equality** according to the exact concept of equality in the problem. If one only proves that two objects share an auxiliary property, that may not be enough to conclude they are equal.

## 5. Example 1: an equation with a unique solution

Consider the equation over the set of real numbers:

\[
3x+5=20.
\]

We prove the equation has exactly one solution.

**Step 1 — Existence.** Choose `x = 5`. Substituting into the equation:

\[
3\cdot 5+5=20.
\]

Thus `5` is a real solution.

**Step 2 — Uniqueness.** Assume `x` and `y` are both real solutions. Then:

\[
3x+5=20,\qquad 3y+5=20.
\]

Subtracting the two equalities from each other:

\[
3x-3y=0
\quad\Rightarrow\quad
3(x-y)=0.
\]

Since `3 ≠ 0`, it follows that `x-y=0`, i.e., `x=y`.

The two parts above prove that a solution exists and every solution equals `5`. Therefore the equation has a unique real solution `x=5`.

**Remark:** In the uniqueness part, we do not just substitute `x=5` and conclude. Substituting a value proves a solution exists; comparing two arbitrary solutions is what proves there is no other solution.

## 6. Example 2: the identity element of an operation is unique

A **monoid** is a set `M` with a binary operation `⋆` satisfying associativity and having a two-sided identity element. An element `e` is an identity if for all `a ∈ M`:

\[
e\star a=a\quad\text{and}\quad a\star e=a.
\]

We prove the identity element is unique.

Assume `e` and `e'` are both identity elements of the same monoid. Since `e` is an identity, applying the property with `a=e'`:

\[
e\star e'=e'.
\]

Since `e'` is also an identity, applying the property with `a=e`:

\[
e\star e'=e.
\]

The two left-hand sides are the exact same expression, so:

\[
e=e\star e'=e'.
\]

Thus any two identity elements are equal; a monoid has at most one identity element. By the definition of a monoid, an identity element exists, so the identity element is unique.

This example illustrates an important technique: **putting two special objects into the same expression**. From the definition of each object, we prove that expression equals both the first object and the second object.

## 7. Example 3: the greatest element in a partial order is unique

Given a set with a partial order relation `≤`. An element `m` is called the **greatest element** if:

\[
\forall x\in D,\quad x\le m.
\]

Assume `m` and `n` are both greatest elements. Since `m` is greatest and `n ∈ D`, we have `n ≤ m`. Since `n` is greatest and `m ∈ D`, we have `m ≤ n`. Antisymmetry of the partial order relation gives:

\[
m\le n\land n\le m\quad\Rightarrow\quad m=n.
\]

Thus a set has at most one greatest element. This conclusion does not assert that every set has a greatest element; existence must be proved separately.

**Distinguishing greatest element and maximal element:** a greatest element must be greater than or equal to every element. A maximal element merely has no element strictly greater than it. A set can have multiple maximal elements, so the uniqueness proof for the greatest element cannot be applied to all maximal elements.

## 8. Strategies for proving uniqueness

There is no single technique suited to every problem. We choose a strategy based on the definition of the object and the information provided by the hypotheses.

### 8.1. Direct proof using equality

This is the most common approach:

1. Assume `x` and `y` both satisfy the condition.
2. Write the equations or relations deduced from the conditions for `x` and `y`.
3. Manipulate to obtain `x=y`.

This approach suits equations, solutions of systems of equations, identity elements, and objects defined by equalities.

### 8.2. Proof by contradiction

We assume there exist two different objects both satisfying `P`, i.e.:

\[
P(x)\land P(y)\land x\ne y.
\]

Then derive a contradiction with hypotheses, definitions, or a known theorem. Since there cannot be two different objects both satisfying the condition, the at-most-one property is established.

Contradiction is useful when the hypothesis `x ≠ y` creates an easily exploited structure, such as two different solutions leading to conflicting values or two extremal elements violating antisymmetry.

### 8.3. Reducing to injectivity

A function `f: A → B` is injective if:

\[
\forall x,y\in A,\quad f(x)=f(y)\Rightarrow x=y.
\]

If the condition to be proved can be expressed as `f(x)=c`, we can use injectivity to prove there is at most one solution: if `f(x)=c` and `f(y)=c` then `f(x)=f(y)`, hence `x=y`.

For example, the function `f(x)=3x+5` on `ℝ` is injective because:

\[
3x+5=3y+5\Rightarrow 3x=3y\Rightarrow x=y.
\]

Therefore, the equation `f(x)=20` has at most one solution. Combined with the witness `x=5`, we have a unique solution.

### 8.4. Using antisymmetry or structural uniqueness

In a partially ordered set, if two elements are both greatest, each must be less than or equal to the other; antisymmetry yields their equality. In algebraic structures, associativity, identity elements, or inverses can be used to bring two candidates to the same expression.

When using a structural property, cite the exact axiom or theorem that allows concluding equality. For instance, reflexivity and transitivity are not enough to deduce two elements are equal; antisymmetry is required.

## 9. Proving uniqueness of function values and algorithm results

A mathematical function assigns to each input exactly one output. Uniqueness of the output is expressed by:

\[
\forall x\in A,\;\exists!y\in B:\;R(x,y),
\]

where `R(x,y)` describes the relation between input and output. This statement comprises:

- For each `x ∈ A`, there is at least one `y ∈ B` such that `R(x,y)`.
- For each `x ∈ A`, if `y₁` and `y₂` are both related to `x`, then `y₁=y₂`.

Both parts ensure the relation defines a total function from `A` to `B`. If one only proves at most one output without proving an output exists, the relation may be a partial function or undefined at some inputs.

In algorithm verification, one can state:

> For each valid input `x`, there exists a unique result `y` satisfying specification `Spec(x,y)`.

To prove this, one must prove the algorithm always produces a valid result and there cannot be two different results both satisfying the specification. The existence part is usually tied to termination and correctness of the algorithm; the uniqueness part is tied to how deterministic the specification is.

If the specification permits multiple valid results, an algorithm can still be correct by returning one of them. In that case, the requirement is the existence of a valid result, not unique existence of a result.

## 10. Uniqueness up to equality and uniqueness up to equivalence

Not every problem requires two representations to be equal symbol by symbol. Sometimes what needs to be proved is that two objects are equivalent under a defined relation `~`.

For example, the two fractions `1/2` and `2/4` have different written forms yet represent the same rational number. If the objects under consideration are pairs of integers used to represent fractions, there can be many different pairs. If the objects under consideration are equivalence classes of pairs under the same-value relation, they represent the same element of the set of rational numbers.

When a problem requires **uniqueness up to equivalence**, what must be proved is:

\[
P(x)\land P(y)\Rightarrow x\sim y,
\]

not necessarily `x=y` in raw representation. The equivalence relation must be specified before the proof and checked to actually be an equivalence relation (reflexive, symmetric, transitive) if the argument relies on equivalence classes.

Another example is a structure determined uniquely up to isomorphism. Two graphs may have different vertex names or representations yet be isomorphic. When saying "the graph is uniquely determined up to isomorphism", we prove any two structures satisfying the condition are isomorphic, not necessarily equal as labeled sets.

Therefore, before starting a proof, ask "unique under which relation?": equality, same value, same equivalence class, or isomorphism.

## 11. Scope of uniqueness and role of hypotheses

Uniqueness always depends on the domain and conditions of the problem. An object may be unique in one domain yet not unique in a larger domain.

For example, the equation `x²=1` has two solutions in `ℝ`, namely `1` and `-1`. If the condition `x>0` is added, the equation only has the solution `1`. A uniqueness conclusion holds only when the domain and conditions have been clearly stated.

When stating a uniqueness result, specify clearly:

- The domain of the objects under consideration.
- The hypotheses the object must satisfy.
- The notion of equality or equivalence being used.
- Whether the conclusion is unique existence, at most one, or uniqueness up to an equivalence relation.

One must not eliminate a candidate using hypotheses stronger than what the problem provides. Nor may one extend the conclusion beyond the domain that was proved.

## 12. Common mistakes

| Mistake | Why is it insufficient or wrong? | How to fix |
|---|---|---|
| Finding only one object satisfying the condition | Proves existence, has not excluded other objects | Compare two arbitrary objects both satisfying the condition |
| Proving only that two candidates must be equal | Proves at most one; there might be no candidate at all | Add the existence part |
| Choosing a special candidate when proving uniqueness | Does not represent every object satisfying the condition | Take two arbitrary candidates and use only general hypotheses |
| Proving two objects share an auxiliary property and concluding equality | The auxiliary property may not uniquely determine the object | Use definitions or properties strong enough to deduce equality |
| Forgetting the domain | Uniqueness can change with the domain | State the domain and conditions right in the statement |
| Confusing uniqueness with uniqueness up to equivalence | Demands a conclusion stronger or weaker than the problem | Identify the comparison relation before proving |
| Using reflexivity instead of antisymmetry | `x≤y` and `y≤x` are not enough if the relation is not antisymmetric | State clearly the antisymmetry of the order relation |

## 13. Process for writing a uniqueness proof

When encountering a requirement "prove that the object satisfying the condition is unique", you can use the following process:

1. **Identify the predicate:** write the object's condition as `P(x)` and record the domain `D`.
2. **Split the goal:** determine whether the problem requires unique existence or only at most one.
3. **Prove existence if needed:** provide a witness `a ∈ D` and verify `P(a)`.
4. **Take two arbitrary candidates:** assume `x,y ∈ D` and `P(x), P(y)` both hold.
5. **Compare the two candidates:** exploit definitions, equations, injectivity, or structural properties to deduce `x=y` (or `x~y` if the problem asks for uniqueness up to equivalence).
6. **Conclude within the right scope:** state clearly whether existence, at most one, or unique existence was proved and in which domain.

Before finishing, self-check:

- Was it proved that an object exists, or only that there cannot be two different objects?
- Were the two chosen candidates truly arbitrary?
- Does every manipulation step use the right hypotheses and definitions?
- Does the equality conclusion match the type of objects under consideration?
- If only unique up to equivalence, has the equivalence relation been clearly defined?

## 14. Key takeaways

- "Unique existence" consists of two parts: at least one object and at most one object satisfy the condition.
- To prove at most one, take two arbitrary objects both satisfying the condition and deduce they are equal.
- Direct proof, contradiction, injectivity, and structural properties are commonly used strategies.
- Uniqueness depends on the domain, hypotheses, and chosen notion of equality.
- "Uniqueness up to equivalence" only requires two candidates to be equivalent under the stated relation, not necessarily identical in representation.
- In software specifications, one must prove both that a result exists and that no two different results both satisfy the specification if the requirement is a unique result.
