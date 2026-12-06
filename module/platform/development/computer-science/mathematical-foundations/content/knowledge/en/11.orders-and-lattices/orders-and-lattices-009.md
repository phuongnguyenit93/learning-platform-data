# Monotone maps between ordered sets

When comparing objects, we often know that one object is “not greater than” another, one subset lies inside another, or one number divides another. Such relations create an order structure on a set. When a function transforms ordered objects, we can ask whether it preserves the order relation.

A function is called **monotone** (order-preserving) if whenever the first input precedes the second input in the given order, the corresponding outputs also precede each other in the target set's order. This idea generalizes the concept of a non-decreasing function on the number line to partially ordered sets, where not every pair of elements is comparable.

Monotone maps are an important tool in order and lattice theory. In computer science, they help prove that data transformations preserve inclusion relations, analyze dataflow, construct fixed-point algorithms, and verify computations on ordered structures.

This lesson belongs to the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, building the mathematical foundation for modeling relations, ordered structures, and reasoning about algorithm correctness.

## Learning objectives

After this lesson, the learner can:

- Recall the concepts of a partially ordered set and a totally ordered set.
- State the definition of a monotone map between two ordered sets.
- Check whether a function preserves order using the definition.
- Distinguish monotone maps, strictly monotone maps, order-reversing maps, and order isomorphisms.
- Identify pairs of incomparable elements in a partial order.
- Prove that the composition of monotone maps is still a monotone map.
- Analyze the effect of monotone maps on order and lattice operations.
- Apply monotonicity to subset mappings, dataflow analysis, and fixed-point computation on finite lattices.

## 1. Ordered sets

Before defining monotone maps, we must specify the orders on the source set and the target set. A function may be monotone with respect to one order yet not monotone with respect to another.

### 1.1. Partial order relations

A relation \(\leq\) on a set P is a **partial order** if it satisfies three properties:

1. **Reflexivity:** \(x\leq x\) for all \(x\in P\).
2. **Antisymmetry:** if \(x\leq y\) and \(y\leq x\), then \(x=y\).
3. **Transitivity:** if \(x\leq y\) and \(y\leq z\), then \(x\leq z\).

A set together with a partial order relation is called a **partially ordered set** (abbreviated as poset).

Examples:

- Integers with the less-than-or-equal-to relation.
- Subsets of a set U with the inclusion relation \(\subseteq\).
- Positive integers with the divisibility relation: \(a\leq_{\mid}b\) when \(a\mid b\).
- States or configurations ordered by information level, permission level, or set of known properties.

### 1.2. Total orders and partial orders

A partial order is a **total order** (linear order) if every pair x, y is comparable: either \(x\leq y\), or \(y\leq x\).

On the real numbers, every pair of numbers is comparable under the usual order. However, on subsets of U with the inclusion relation, the two sets \(\{a\}\) and \(\{b\}\) are incomparable if a differs from b: neither set contains the other.

This distinction matters when examining monotonicity. With a total order, we can speak of inputs increasing or decreasing along a single axis. With a poset, the function only needs to preserve pairs that already have an order relation; it is not required to create relations between pairs that were originally incomparable.

### 1.3. Example of the inclusion order

Let \(U=\{a,b\}\). The set of subsets \(\mathcal P(U)\) with the inclusion relation has four elements:

\[
\mathcal P(U)=\{\varnothing,\{a\},\{b\},\{a,b\}\}
\]

We have:

\[
\varnothing\subseteq\{a\}\subseteq\{a,b\}
\]

and:

\[
\varnothing\subseteq\{b\}\subseteq\{a,b\}
\]

However, \(\{a\}\) and \(\{b\}\) are incomparable. This is a poset, not a total order.

Hasse diagram:

~~~mermaid
flowchart BT
    E["∅"] --> A["{a}"]
    E --> B["{b}"]
    A --> T["{a,b}"]
    B --> T
~~~

The diagram only draws direct inclusion relations; the upward direction represents larger sets under inclusion.

## 2. Definition of a monotone map

Given two posets \((P,\leq_P)\) and \((Q,\leq_Q)\), along with a function:

\[
f:P\rightarrow Q
\]

The function f is called **monotone** or **order-preserving** if:

\[
\boxed{\forall x,y\in P,\quad
x\leq_P y\Rightarrow f(x)\leq_Q f(y)}
\]

In other words, if x precedes or equals y in the source order, then f(x) must precede or equal f(y) in the target order.

This definition depends on both order relations. One cannot conclude that f is monotone merely by looking at the formula of f without knowing the orders on P and Q.

### 2.1. Case of the usual order on real numbers

When P and Q are subsets of the real numbers with the order \(\leq\), the definition becomes:

\[
x\leq y\Rightarrow f(x)\leq f(y)
\]

This is precisely the familiar concept of a non-decreasing function.

Example:

\[
f:\mathbb R\rightarrow\mathbb R,\qquad f(x)=3x+2
\]

If \(x\leq y\), multiplying both sides by 3 and adding 2 yields:

\[
3x+2\leq3y+2
\]

Therefore f is monotone on \(\mathbb R\).

### 2.2. Example of a function monotone on one domain but not on another

Consider:

\[
f(x)=x^2
\]

On the domain \([0,\infty)\), if \(0\leq x\leq y\), then:

\[
x^2\leq y^2
\]

Therefore f is monotone on \([0,\infty)\).

However, on all of \(\mathbb R\), f is not monotone. For instance:

\[
-2\leq-1
\]

yet:

\[
f(-2)=4>1=f(-1)
\]

A function can be monotone on one domain and not monotone on a larger domain. The domain is part of the statement to be proved.

### 2.3. Constant functions are always monotone

Let \(c\in Q\) and define:

\[
f(x)=c\quad\text{for all }x\in P
\]

If \(x\leq_P y\), then \(f(x)=c=f(y)\), so \(f(x)\leq_Q f(y)\) by reflexivity of the order on Q.

Therefore, every constant function is monotone. However, a constant function is usually not strictly monotone and is not injective if the domain has more than one element.

## 3. How to check monotonicity

To prove a function f is monotone, we must prove the implication according to the definition:

\[
x\leq_P y\Rightarrow f(x)\leq_Q f(y)
\]

A practical procedure:

1. State clearly the orders on the source set P and the target set Q.
2. Take two arbitrary elements x, y in P.
3. Assume \(x\leq_P y\).
4. Use the definition or properties of the orders to deduce the relation between f(x) and f(y).
5. Conclude that the condition holds for all pairs x, y.

If you want to prove a function is **not** monotone, you only need to find a counterexample consisting of two elements:

\[
x\leq_P y\quad\text{but}\quad f(x)\not\leq_Q f(y)
\]

### 3.1. Example: squaring function on non-negative numbers

Consider \(f:[0,\infty)\rightarrow[0,\infty)\), \(f(x)=x^2\).

Take \(x,y\in[0,\infty)\) and assume \(x\leq y\). Because x, y are non-negative:

\[
y^2-x^2=(y-x)(y+x)\geq0
\]

It follows that \(x^2\leq y^2\), i.e., \(f(x)\leq f(y)\). Thus f is monotone.

The proof uses the condition that x, y are non-negative. If this condition is removed, the product \((y-x)(y+x)\) is not necessarily non-negative.

### 3.2. Example: direct image function preserves inclusion

Given an arbitrary function \(h:U\rightarrow V\). We have a function on subsets:

\[
\widehat h:\mathcal P(U)\rightarrow\mathcal P(V),
\qquad \widehat h(S)=h(S)
\]

Where:

\[
h(S)=\{h(x)\mid x\in S\}
\]

Consider the inclusion order on both \(\mathcal P(U)\) and \(\mathcal P(V)\). If \(S\subseteq T\), then every element of S also belongs to T. Therefore, every image h(x) with x in S also appears in h(T):

\[
h(S)\subseteq h(T)
\]

Thus, \(\widehat h\) is a monotone map with respect to the inclusion order.

This holds for every function h, without needing h to be injective or surjective.

### 3.3. Example: preimage function also preserves inclusion

With the same function \(h:U\rightarrow V\), consider:

\[
\widehat{h^{-1}}:\mathcal P(V)\rightarrow\mathcal P(U)
\]

defined by:

\[
\widehat{h^{-1}}(T)=h^{-1}(T)
=\{x\in U\mid h(x)\in T\}
\]

If \(T_1\subseteq T_2\), every x having h(x) in T1 also has h(x) in T2. Hence:

\[
h^{-1}(T_1)\subseteq h^{-1}(T_2)
\]

The preimage is also a monotone map under the inclusion order.

## 4. Monotone, strictly monotone, and order-reversing maps

These concepts are related but not synonymous.

### 4.1. Non-decreasing monotone

A function f is monotone if:

\[
x\leq_P y\Rightarrow f(x)\leq_Q f(y)
\]

Outputs may be equal even when the two inputs are distinct.

### 4.2. Strictly order-preserving

One way to strengthen the monotonicity condition is to require:

\[
x<_P y\Rightarrow f(x)<_Q f(y)
\]

where \(x<_P y\) is understood as \(x\leq_P y\) and \(x\ne y\). Then f preserves the strict order relation.

On totally ordered sets, this condition corresponds to a strictly increasing function. It implies monotonicity and injectivity.

On general posets, this condition only constrains strictly comparable pairs; two incomparable elements can still have the same image. Therefore, on general posets, preserving strict order does not necessarily imply injectivity.

### 4.3. Order-reversing maps

A function f is called **order-reversing** (antitone) if:

\[
x\leq_P y\Rightarrow f(y)\leq_Q f(x)
\]

For example, on \(\mathbb R\), the function \(f(x)=-x\) is order-reversing:

\[
x\leq y\Rightarrow -y\leq-x
\]

An order-reversing map is not a monotone map under the order-preserving definition, except in special cases where the output relations simultaneously hold in both directions.

### 4.4. Constant functions and strictly monotone maps

A constant function is always monotone, yet does not preserve strict order if the domain has two distinct comparable elements. For example, \(f(x)=5\) for all x makes all outputs equal.

This shows that monotone is not synonymous with strictly increasing.

## 5. Order isomorphism and order embedding

A monotone map only guarantees the direction from the source order to the target order. It does not necessarily retain all information about the order.

### 5.1. Order-reflecting maps

A function f is called **order-reflecting** if:

\[
f(x)\leq_Q f(y)\Rightarrow x\leq_P y
\]

If f both preserves and reflects order, we have:

\[
x\leq_P y
\quad\Longleftrightarrow\quad
f(x)\leq_Q f(y)
\]

Then f is an **order embedding**. For posets, an order embedding is injective: if f(x) = f(y), we have both \(f(x)\leq f(y)\) and \(f(y)\leq f(x)\); order reflection gives \(x\leq y\) and \(y\leq x\), and then antisymmetry yields x = y.

### 5.2. Order isomorphism

An **order isomorphism** is a bijection that preserves order and whose inverse function also preserves order. Equivalently, f is a bijection and:

\[
x\leq_P y
\quad\Longleftrightarrow\quad
f(x)\leq_Q f(y)
\]

Two order-isomorphic posets have the same order structure; they may use different element names yet have the same arrangement and comparison relations.

For example, the set \(\{1,2,3\}\) with the usual order and the set \(\{a,b,c\}\) with the order \(a\preceq b\preceq c\) are isomorphic via the map 1 to a, 2 to b, and 3 to c.

### 5.3. Comparing types of maps

| Type of map | Condition | Meaning |
|---|---|---|
| Monotone | \(x\leq y\Rightarrow f(x)\leq f(y)\) | Order-preserving |
| Strictly preserving | \(x<y\Rightarrow f(x)<f(y)\) | Preserves strict order |
| Order-reversing | \(x\leq y\Rightarrow f(y)\leq f(x)\) | Reverses order direction |
| Order-reflecting | \(f(x)\leq f(y)\Rightarrow x\leq y\) | Does not create spurious order relations |
| Order embedding | Preserves and reflects | Preserves the comparison structure intact |
| Order isomorphism | Bijection and two-way preservation | Two posets have the same order structure |

## 6. Properties of monotone maps

### 6.1. Composition of monotone maps

Given three posets P, Q, R and two functions:

\[
f:P\rightarrow Q,\qquad g:Q\rightarrow R
\]

If f and g are both monotone, then the composite function \(g\circ f\) is also monotone.

**Proof.** Take \(x,y\in P\) and assume \(x\leq_P y\). Because f is monotone:

\[
f(x)\leq_Q f(y)
\]

Because g is monotone:

\[
g(f(x))\leq_R g(f(y))
\]

By the definition of function composition:

\[
(g\circ f)(x)\leq_R(g\circ f)(y)
\]

Thus \(g\circ f\) is monotone. \(\square\)

This property allows splitting a complex transformation into multiple small steps. If each step preserves order, the entire transformation sequence also preserves order.

### 6.2. Identity function and constant functions

The identity function:

\[
id_P:P\rightarrow P,\qquad id_P(x)=x
\]

is always monotone because it keeps every element and every order relation unchanged.

Constant functions are also always monotone as proved. These two examples are useful when constructing basic monotone transformations.

### 6.3. Images of least and greatest elements

Suppose P has a least element \(\bot\), meaning:

\[
\bot\leq_P x\quad\text{for all }x\in P
\]

If f is monotone, we have:

\[
f(\bot)\leq_Q f(x)\quad\text{for all }x\in P
\]

Therefore, f(\(\bot\)) is the least element of the image set f(P), though not necessarily the least element of all of Q.

Similarly, if P has a greatest element \(\top\), then f(\(\top\)) is the greatest element of f(P).

One cannot conclude that f(\(\bot\)) equals the least element of Q if f is not surjective or without additional conditions.

### 6.4. Monotone maps do not necessarily preserve join and meet

If P and Q are lattices, they have meet and join operations. A monotone map only needs to preserve order; it does not necessarily preserve these two operations.

Consider:

\[
P=\mathcal P(\{a,b\}),\qquad Q=\{0,1\}
\]

with the inclusion order on P and \(0<1\) on Q. Define:

\[
f(S)=
\begin{cases}
0 & \text{if }S=\varnothing,\\
1 & \text{if }S\ne\varnothing.
\end{cases}
\]

If \(S\subseteq T\), S being non-empty implies T is non-empty; hence \(f(S)\leq f(T)\). If S is empty then \(f(S)=0\leq f(T)\). Thus f is monotone.

However, for \(S=\{a\}\), \(T=\{b\}\):

\[
S\cap T=\varnothing,\qquad f(S\cap T)=0
\]

whereas:

\[
f(S)\wedge f(T)=1\wedge1=1
\]

Therefore:

\[
f(S\cap T)\ne f(S)\wedge f(T)
\]

The function f preserves order yet does not preserve meet. To obtain the property of preserving meet or join, a stronger requirement than monotonicity is needed.

## 7. Monotone maps between lattices

A **lattice** is a poset in which every pair of elements x, y has:

- **Meet** \(x\wedge y\): the greatest lower bound of x and y.
- **Join** \(x\vee y\): the least upper bound of x and y.

For example, the power set \(\mathcal P(U)\) with the inclusion order is a lattice:

\[
S\wedge T=S\cap T,\qquad S\vee T=S\cup T
\]

The set of integers with the divisibility order is also a lattice when considering positive integers: meet is the greatest common divisor and join is the least common multiple.

### 7.1. Order preservation and lattice structure preservation

Given two lattices P and Q. A function f is monotone if:

\[
x\leq_P y\Rightarrow f(x)\leq_Q f(y)
\]

A function f is called meet-preserving if:

\[
f(x\wedge y)=f(x)\wedge f(y)
\]

and join-preserving if:

\[
f(x\vee y)=f(x)\vee f(y)
\]

The two operation-preserving conditions are stronger than monotonicity in many structures. If f preserves meet and join, then f is monotone: from \(x\leq y\), we have \(x\wedge y=x\), so:

\[
f(x)=f(x\wedge y)=f(x)\wedge f(y)
\]

It follows that \(f(x)\leq f(y)\).

The converse is false in general, as in the example of the function checking whether a set is empty in the previous section.

### 7.2. Monotone mappings on sets of subsets

The power set \(\mathcal P(U)\) is a familiar model of a lattice. A function:

\[
F:\mathcal P(U)\rightarrow\mathcal P(U)
\]

is monotone when:

\[
S\subseteq T\Rightarrow F(S)\subseteq F(T)
\]

Meaning: if T contains at least all the information of S, then the result F(T) must not lose the inclusion relations already present in F(S).

This is a useful condition when F represents an inference step, a data analysis step, or an expansion of an information set.

## 8. Fixed points of monotone maps

For a function \(f:P\rightarrow P\), an element x is called a **fixed point** if:

\[
f(x)=x
\]

We can find a fixed point by iterating:

\[
x_0=\bot,\qquad x_{n+1}=f(x_n)
\]

where \(\bot\) is the least element of P.

If P is a finite lattice and f is monotone, this iterative sequence increases in the order and eventually stabilizes at a fixed point.

### 8.1. Why is the iterative sequence non-decreasing?

Because \(\bot\) is the least element:

\[
x_0=\bot\leq f(\bot)=x_1
\]

Assume \(x_n\leq x_{n+1}\). Since f is monotone:

\[
f(x_n)\leq f(x_{n+1})
\]

By the definition of the sequence:

\[
x_{n+1}\leq x_{n+2}
\]

By induction, we have:

\[
x_0\leq x_1\leq x_2\leq\cdots
\]

### 8.2. Why must the sequence stabilize?

P is finite, so there cannot be an infinite strictly increasing sequence of distinct elements. Because the sequence is non-decreasing, at some index k we must have:

\[
x_k=x_{k+1}
\]

Yet \(x_{k+1}=f(x_k)\), so:

\[
f(x_k)=x_k
\]

Thus \(x_k\) is a fixed point.

### 8.3. The least fixed point

In a finite lattice, the fixed point obtained when starting from \(\bot\) is also the least fixed point.

Indeed, take any fixed point y, i.e., \(f(y)=y\). Because \(\bot\leq y\), we have \(x_0\leq y\). If \(x_n\leq y\), monotonicity gives:

\[
x_{n+1}=f(x_n)\leq f(y)=y
\]

By induction, every \(x_n\leq y\). When the sequence stabilizes at \(x_k\), we still have \(x_k\leq y\). Since y is an arbitrary fixed point, \(x_k\) is the least fixed point.

This result is the finite version of the idea of finding fixed points in order theory. For infinite lattices, to guarantee the existence and attainment of a fixed point by iteration, we need appropriate additional conditions on completeness and function continuity.

## 9. Applications in computer science

Monotonicity is especially useful when program states or data are ordered by information level, permission level, or set of known facts.

### 9.1. Dataflow analysis

In static dataflow analysis, we often compute properties that may hold at each point of a program. For example, a set of variables that have definitely been assigned values, a set of expressions that may be available, or a set of access permissions that can be inferred.

We can model the analysis state by an element of a lattice, usually a subset of a finite set U. The inclusion order represents information level:

\[
S\subseteq T
\]

means T contains at least the properties present in S.

A state-transition function F is designed to be monotone if:

\[
S\subseteq T\Rightarrow F(S)\subseteq F(T)
\]

When the input information increases, the analysis result must not arbitrarily lose conclusions already inferred from a smaller state. Monotonicity helps ensure the iterative update process is structured and can be analyzed using fixed-point theory.

### 9.2. Example: access permission propagation

Suppose U is a finite set of permissions. A state S is the current set of permissions. Rule F adds permissions inferred from existing permissions. If the rule is designed so that adding permissions to the input does not remove previously inferred permissions, we have:

\[
S\subseteq T\Rightarrow F(S)\subseteq F(T)
\]

F is monotone.

We can start from the initial permission set and iterate F until no new permissions are added. If the set U is finite and each iteration executes finitely, the increasing process will stabilize after finitely many updates.

This does not mean every authorization policy is monotone. A rule that revokes permissions or prioritizes denial can cause the result to shrink when the input grows. In that case, one must choose an order model and analysis method suited to the policy semantics.

### 9.3. Composing analysis steps

An analysis pipeline may consist of multiple functions:

\[
F_1:P\rightarrow Q,\qquad
F_2:Q\rightarrow R,\qquad
F_3:R\rightarrow S
\]

If each function is monotone, the composite function:

\[
F_3\circ F_2\circ F_1
\]

is also monotone. Therefore, we can prove each step locally rather than having to analyze the entire pipeline all at once.

### 9.4. Checking monotonicity on finite posets

If P and Q are finite and the order relation tables are known, one can check the definition directly by iterating over every pair of elements:

~~~text
isMonotone(P, Q, orderP, orderQ, f):
    for x in P:
        for y in P:
            if orderP(x, y):
                if not orderQ(f(x), f(y)):
                    return false
    return true
~~~

If P has n elements, the direct check examines \(n^2\) input pairs. For small posets, this method is simple and easy to verify. For large structures, we can leverage the Hasse representation or check only covering pairs (cover relations): if every direct edge of the Hasse diagram is preserved and the order relation is transitive, then every order relation is also preserved.

## 10. Common mistakes

**Failing to state the orders of the source and target sets.** Monotonicity is always considered relative to two specific order relations. The same function can be monotone under one order and not monotone under another.

**Checking only adjacent input values without justification.** The definition requires all pairs x, y satisfying \(x\leq y\). One can only reduce the number of pairs to check if it is proved that the order relation is generated from covering pairs or an equivalent structure.

**Confusing monotone with injective.** A constant function is monotone yet not injective if the domain has multiple elements.

**Confusing monotone with strictly increasing.** Monotonicity allows \(f(x)=f(y)\) even when \(x<y\).

**Assuming every pair in a poset is comparable.** In a partial order, there are incomparable pairs. The definition of monotonicity places no extra condition on those pairs.

**Confusing order-preserving with order-reflecting.** Preserving is the direction from x ≤ y to f(x) ≤ f(y); reflecting is the reverse direction. To have an order embedding, both are required.

**Confusing order-reversing maps with monotone maps.** An order-reversing map sends the relation in the opposite direction. For example, \(f(x)=-x\) on real numbers.

**Assuming a monotone map must preserve meet and join.** Monotonicity only requires preserving the order. Preserving lattice operations is a stronger condition.

**Using fixed-point results when hypotheses are missing.** The stabilizing ascending-sequence argument above relies on a finite poset with a least element and a monotone map. For infinite posets, additional conditions are required.

## 11. Procedure for solving monotone map problems

When checking or constructing a monotone map, follow these steps:

1. **Identify the source and target posets.** Record the base sets along with the order relation on each set.
2. **Write the order-preserving definition.** Clearly identify the hypothesis \(x\leq_P y\) and the conclusion to be proved.
3. **Choose an arbitrary pair of elements.** Do not check only individual examples when a general proof is needed.
4. **Use the structure of the order.** One can use inequalities, set inclusion, divisibility relations, or covering pairs in a Hasse diagram.
5. **If aiming to refute, find a counterexample.** Only one pair x, y violating the condition is needed.
6. **Check stronger requirements.** Determine whether the problem only needs monotonicity or needs injectivity, surjectivity, strict preservation, order reflection, or meet/join preservation.
7. **When composition is involved, check each component.** Composition of monotone maps remains monotone.
8. **If using fixed-point iteration, state hypotheses clearly.** Check whether the poset is finite or has an appropriate completeness condition, whether there is a least starting element, and whether the function is monotone.

## 12. Self-check exercises

### Exercise 1: Checking a function on real numbers

Given \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=5x-1\). Prove that f is monotone.

**Answer:** If \(x\leq y\), multiplying both sides by 5 and subtracting 1 gives \(5x-1\leq5y-1\). Therefore f is monotone.

### Exercise 2: Finding a monotone domain

Is the function \(f(x)=x^2\) monotone on \(\mathbb R\)? Is the function monotone on \([0,\infty)\)?

**Answer:** Not monotone on all of \(\mathbb R\), because \(-2\leq-1\) yet \(4>1\). The function is monotone on \([0,\infty)\), because for \(0\leq x\leq y\), we have \(x^2\leq y^2\).

### Exercise 3: Function on a power set

Let \(h:U\rightarrow V\) be an arbitrary function. Prove that the mapping \(S\mapsto h(S)\) is monotone under the inclusion order.

**Answer:** If \(S\subseteq T\), every x in S also belongs to T. Therefore every h(x) in h(S) also belongs to h(T), implying \(h(S)\subseteq h(T)\).

### Exercise 4: Distinguishing monotone and strict

Is the constant function \(f(x)=7\) on \(\mathbb R\) monotone? Does it preserve strict order?

**Answer:** It is monotone because all outputs are equal. It does not preserve strict order, because if \(x<y\) then \(f(x)=f(y)=7\), without \(f(x)<f(y)\).

### Exercise 5: Order-reversing map

Given \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=-3x\). If \(x\leq y\), what is the relation between f(x) and f(y)?

**Answer:** Multiplying an inequality by -3 reverses the direction, so \(-3y\leq-3x\), i.e., \(f(y)\leq f(x)\). The function is order-reversing.

### Exercise 6: Checking the inclusion order

Given \(P=\mathcal P(\{a,b\})\) with the inclusion order and \(f(S)=1\) if S is non-empty, \(f(S)=0\) if S is empty. Is f monotone from P to \(\{0<1\}\)?

**Answer:** Yes. If \(S\subseteq T\) and S is non-empty then T is also non-empty, so f(S) = f(T) = 1. If S is empty then f(S) = 0 ≤ f(T). Thus f is monotone.

### Exercise 7: Fixed point

Given the finite poset \(P=\{0,1,2,3\}\) with the usual order and the function \(f(x)=\min(x+1,3)\). Starting from the least element 0, list the iterative sequence until it stabilizes.

**Answer:** \(x_0=0\), \(x_1=1\), \(x_2=2\), \(x_3=3\), \(x_4=3\). The sequence stabilizes at 3 and \(f(3)=3\), so 3 is a fixed point.

## Conclusion

A monotone map between two ordered sets is a function that preserves the order relation: if x ≤ y in the source set, then f(x) ≤ f(y) in the target set. This concept applies to both total orders and partial orders, so the order relations must be clearly specified before checking a function. Monotone maps differ from strictly increasing functions, order-reversing maps, order embeddings, and order isomorphisms. The composition property allows proving that a multi-step pipeline still preserves order; on finite lattices, monotone maps also support iterating to find fixed points. These ideas form the foundation for dataflow analysis, information propagation, and verifying transformations in computer science.
