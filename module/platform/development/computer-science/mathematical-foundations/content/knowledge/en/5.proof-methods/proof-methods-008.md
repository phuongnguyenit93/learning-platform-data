# Non-constructive existence proofs

In mathematics, a statement of the form \(\exists x\,P(x)\) asserts that there is at least one object \(x\) satisfying property \(P\). There are many ways to prove this statement. We can exhibit a concrete object and check that it satisfies the condition; we can also prove that if no such object existed a contradiction would follow, or use a counting argument to force a satisfying object to exist.

A **non-constructive existence proof** proves that the desired object must exist, yet the argument itself does not provide a concrete object or an effective procedure to find that object. This method helps prove many results in arithmetic, combinatorics, graphs, and data structures. However, when translating mathematical results into algorithms, one must distinguish knowing a solution exists from actually finding the solution.

## 1. Proving an object exists

Consider the statement:

\[
\exists x\in D:\ P(x),
\]

where \(D\) is the object domain and \(P(x)\) is the condition to be satisfied. The goal is to prove the set:

\[
\{x\in D\mid P(x)\}
\]

is nonempty.

There are two basic approaches:

- **Constructive proof:** choose an object \(c\in D\), then directly prove \(P(c)\). The object \(c\) is a witness for the existence statement.
- **Non-constructive proof:** deduce that at least one object satisfies \(P\), without identifying a concrete witness from the argument itself.

Simple constructive example: the statement "there exists an even integer greater than 10" is proved by choosing \(12\). We have \(12>10\) and \(12=2\cdot6\), so \(12\) is an even number satisfying the condition.

This example shows that a constructive proof not only asserts that an object exists, but also provides an object to check. With a non-constructive proof, we may know the solution set is nonempty without yet having a concrete element to pass into a program.

## 2. Proving existence by contradiction

To prove \(\exists x\in D:P(x)\), a commonly used approach is to assume the opposite:

\[
\neg\exists x\in D:P(x).
\]

By the quantifier negation law, this assumption is equivalent to:

\[
\forall x\in D:\neg P(x).
\]

We seek to derive a contradiction with a theorem, a given hypothesis, or a known property. When the assumption "no witness exists" leads to a contradiction, we conclude:

\[
\exists x\in D:P(x).
\]

An argument template:

1. State clearly the domain \(D\) and property \(P\).
2. Assume no \(x\in D\) satisfies \(P(x)\).
3. Use the hypotheses and known theorems to reason.
4. Point out a concrete contradiction.
5. Reject the assumption and conclude the existence statement is true.

**Note:** not every proof by contradiction is non-constructive. Some proofs by contradiction can help identify or recover a witness. The distinction lies in whether the proof provides a concrete witness or an effective way to find a witness.

### 2.1. Example: existence of an irrational number in an interval

We prove there exists an irrational number in the interval \((0,1)\). One could use a direct witness such as \(\sqrt{2}/2\), but to illustrate contradiction, assume there is no irrational number in this interval.

Then every real number in \((0,1)\) would have to be rational. However, \(\sqrt{2}/2\) belongs to \((0,1)\) because \(1<\sqrt{2}<2\), and it is irrational: if \(\sqrt{2}/2\) were rational then multiplying by 2 would give \(\sqrt{2}\) rational, contradicting the irrationality of \(\sqrt{2}\).

We have a contradiction. Therefore there exists at least one irrational number in \((0,1)\).

This example illustrates the contradiction structure, yet one can still read the witness \(\sqrt{2}/2\) out of the argument. Hence, it is not a typical example of a non-constructive existence proof.

## 3. Classic example: two irrational numbers whose power is rational

We prove the statement:

> There exist two irrational numbers \(a,b\) such that \(a^b\) is rational.

Set:

\[
x=(\sqrt{2})^{\sqrt{2}}.
\]

We consider two cases, based on the law of excluded middle (for any proposition, that proposition is either true or false).

**Case 1: \(x\) is rational.**

Choose:

\[
a=\sqrt{2},\qquad b=\sqrt{2}.
\]

Both \(a\) and \(b\) are irrational, while:

\[
a^b=(\sqrt{2})^{\sqrt{2}}=x
\]

is rational by the hypothesis of this case.

**Case 2: \(x\) is irrational.**

Choose:

\[
a=x=(\sqrt{2})^{\sqrt{2}},\qquad b=\sqrt{2}.
\]

By the case hypothesis, \(a\) is irrational; \(b=\sqrt{2}\) is also irrational. Then:

\[
\begin{aligned}
a^b
&=\left((\sqrt{2})^{\sqrt{2}}\right)^{\sqrt{2}}\\
&=(\sqrt{2})^{\sqrt{2}\cdot\sqrt{2}}\\
&=(\sqrt{2})^2\\
&=2,
\end{aligned}
\]

which is rational.

In both cases, we have proved there exist two irrational numbers whose power is rational. Thus the existence statement is true.

The notable point is that the argument does not need to determine beforehand whether \(x=(\sqrt{2})^{\sqrt{2}}\) is rational or irrational. It splits into two possibilities and exhibits a suitable pair in each possibility. Because it does not resolve which branch actually occurs, this is a classic example of a non-constructive existence proof in its classical presentation.

## 4. Proving existence by counting arguments

An important source of non-constructive existence proofs is the Dirichlet principle, also called the pigeonhole principle.

**Pigeonhole principle:** if \(n+1\) objects are placed into \(n\) boxes, then at least one box contains two or more objects.

In other words, one cannot place \(n+1\) objects into \(n\) boxes so that each box contains at most one object. If every box contained at most one object, the total number of objects would not exceed \(n\), contradicting the assumption of \(n+1\) objects.

### 4.1. Example: two numbers with the same remainder

Given any \(n+1\) integers. When dividing each number by \(n\), the remainder can only be one of \(n\) values:

\[
0,1,2,\ldots,n-1.
\]

Treat the remainders as \(n\) boxes and the \(n+1\) integers as the objects. By the pigeonhole principle, there are at least two numbers with the same remainder when divided by \(n\).

If those two numbers are \(a\) and \(b\), we have:

\[
a\equiv b\pmod n
\]

or:

\[
n\mid(a-b).
\]

The argument proves such a pair exists without knowing beforehand which two numbers in the list have the same remainder. When given concrete data, we can find that pair by computing and grouping the remainders.

### 4.2. Example: two people in a group share a birth month

Suppose a group has 13 people and we consider only birth months, not days. There are 12 months in a year. Treat each month as a box; 13 people are placed into 12 boxes by birth month. By the pigeonhole principle, at least two people are born in the same month.

The argument guarantees the existence of that pair of people even when each person's birth month is not yet known. This is a conclusion about counts and does not identify specific individuals.

## 5. Proving existence by set cardinality

A deeper way to prove existence is by comparing the cardinalities of sets. We use two concepts:

- A set is **countable** if it is finite or its elements can be listed as a sequence \(a_1,a_2,\ldots\).
- A set is **uncountable** if all of its elements cannot be listed as such a sequence.

The set of real numbers \(\mathbb{R}\) is uncountable, whereas the set of rational numbers \(\mathbb{Q}\) is countable. From that one can prove the existence of non-rational real numbers. However, we want a stronger result: the existence of transcendental real numbers.

A real number is called **algebraic** if it is a root of a nonzero polynomial with integer coefficients. A real number that is not algebraic is called **transcendental**.

### 5.1. The set of algebraic numbers is countable

Each polynomial with integer coefficients is determined by a finite sequence of integers:

\[
p(x)=a_0+a_1x+\cdots+a_dx^d.
\]

The set of finite sequences of integers is countable, so the set of polynomials with integer coefficients is also countable. Each nonzero polynomial has finite degree and therefore has only finitely many real roots.

Therefore, the set of all real roots of all nonzero polynomials with integer coefficients is a countable union of finite sets. This union remains countable. In other words, the set of algebraic real numbers is countable.

### 5.2. Deducing the existence of transcendental numbers

The set of real numbers \(\mathbb{R}\) is uncountable, while the set of algebraic real numbers is only countable. Therefore not every real number can be algebraic. There must be at least one non-algebraic real number, i.e., a transcendental number:

\[
\exists x\in\mathbb{R}:\ x\text{ is transcendental}.
\]

This argument does not name a concrete value of \(x\). It proves that transcendental numbers must exist by showing the set of algebraic numbers is too small to contain all of \(\mathbb{R}\). This is an important example of a non-constructive existence proof.

We know specific examples such as \(\pi\) and \(e\) are transcendental thanks to deeper theorems. However, the counting argument above by itself does not identify \(\pi\), \(e\), or any concrete number.

## 6. Role of the law of excluded middle

In classical logic, for a proposition \(Q\), the law of excluded middle asserts:

\[
Q\lor\neg Q.
\]

A two-case proof like the exponentiation example in Section 3 uses this principle. We do not need to know whether \(Q\) is true or false; we only need to prove the goal in both cases.

For existence statements, a common structure is:

\[
(Q\rightarrow\exists x\,P(x))
\land
(\neg Q\rightarrow\exists x\,P(x)).
\]

Combined with \(Q\lor\neg Q\), it follows that \(\exists x\,P(x)\).

In classical logic, we also have:

\[
\neg\forall x\,\neg P(x)
\equiv
\exists x\,P(x).
\]

In constructive logic systems, the inference from \(\neg\forall x\,\neg P(x)\) to \(\exists x\,P(x)\) is not accepted in general without additional information. Hence, a classical existence proof may not provide a witness as required by constructive mathematics.

One does not need to apply this foundational distinction in every basic exercise, but it explains why certain existence proofs are called non-constructive.

## 7. Distinguishing existence, uniqueness, and findability

The following three requirements are different:

1. **Existence:** there is at least one \(x\) satisfying \(P(x)\):
   \[
   \exists x\,P(x).
   \]
2. **Unique existence:** there is exactly one \(x\) satisfying \(P(x)\):
   \[
   \exists x\,(P(x)\land\forall y(P(y)\rightarrow y=x)).
   \]
3. **Finding a witness:** there is a concrete method that produces \(x\) and verifies \(P(x)\).

Proving existence does not automatically prove uniqueness. Similarly, knowing a solution exists does not mean an efficient algorithm is already available to find the solution.

A constructive proof usually provides a witness or a method to generate a witness, though not necessarily efficiently. For example, a brute-force algorithm may be guaranteed to find a solution in a very long time. Conversely, a non-constructive proof can guarantee a solution exists without providing a way to compute it.

| Question | What must be proved |
|---|---|
| Is there a solution? | At least one object satisfies the condition |
| Is there exactly one solution? | There is a solution and all solutions are equal |
| What is the solution? | Identify a concrete witness |
| Can a solution be found efficiently? | There is an algorithm with time/resource guarantees |

## 8. Applications in computer science

Non-constructive existence proofs are often used to prove that a structure or a special case must inevitably appear.

### 8.1. Proving collisions exist in a hash function

Suppose a hash function maps \(N+1\) distinct keys into \(N\) possible hash values:

\[
h:K\rightarrow\{0,1,\ldots,N-1\}.
\]

By the pigeonhole principle, there exist two distinct keys \(k_1,k_2\) such that:

\[
k_1\ne k_2,\qquad h(k_1)=h(k_2).
\]

This is a proof that collisions exist when the number of input keys is greater than the number of output hash values. The argument does not indicate the colliding pair of keys in advance. In an actual system, one can store keys by hash value to detect a concrete pair.

### 8.2. Proving two elements have duplicate values

If \(n+1\) integer values are stored in a domain that has only \(n\) distinct values, at least two elements must have duplicate values. This is a direct conclusion from the pigeonhole principle.

This result is useful when checking limits of identifiers, data partitioning, or mappings from a large input set into a small label space. If a duplicate pair needs to be detected in a program, one still must design a data structure or algorithm to find that pair.

### 8.3. Proving a graph has a high-degree vertex

In a simple undirected graph with \(n\) vertices and \(m\) edges, the sum of vertex degrees equals \(2m\):

\[
\sum_{v\in V}\deg(v)=2m.
\]

Therefore, the average degree is \(2m/n\). There must exist at least one vertex whose degree is no smaller than the average degree:

\[
\exists v\in V:\deg(v)\ge\frac{2m}{n}.
\]

If every vertex had degree smaller than \(2m/n\), the sum of degrees would be smaller than \(2m\), contradicting the handshaking lemma. This argument ensures there is a vertex of sufficient degree without having to identify which vertex beforehand.

## 9. When to use and limitations of the method

Non-constructive existence proofs are suitable when the goal is to assert that a structure must be present, prove bounds, or rule out the possibility that "no such object exists". Some common situations:

- Using the pigeonhole principle to prove collisions exist or two objects fall into the same group.
- Using contradiction to prove a solution or structure must exist.
- Using cardinality comparisons to prove a set cannot be completely enumerated by a sequence.
- Using case-analysis reasoning to prove one of several possibilities must satisfy the goal.

This method has limitations when the problem requires implementation:

- If a concrete value is needed, an extra step to find or identify the witness is required.
- If an algorithm is needed, one must prove the search procedure terminates and returns a correct result.
- If performance is needed, one must analyze the time and memory of the witness-finding procedure.
- If uniqueness is needed, one must prove all witnesses coincide.

In software specifications, the sentence "there exists a matching record" is a logical condition. Yet to process that record, the program needs a concrete query or search algorithm. An existence proof does not replace that design part.

## 10. Process for writing a non-constructive existence proof

When solving a problem, one can proceed through these steps:

1. **Write the goal clearly:** identify the domain \(D\) and property \(P(x)\) in the statement \(\exists x\in D:P(x)\).
2. **Check constructibility:** see whether a witness can be chosen right away or generated by a simple procedure.
3. **Choose an appropriate principle:** contradiction, pigeonhole principle, proof by cases, cardinality comparison, or a known existence theorem.
4. **State hypotheses completely:** number of objects, value domain, finiteness/infiniteness conditions, and theorems permitted to be used.
5. **Connect the argument to the goal:** show why the intermediate result forces an object satisfying \(P\) to exist.
6. **Evaluate the witness:** state clearly whether the proof exhibits a witness or only guarantees existence.
7. **Relate to computational requirements:** if implementation is needed, additionally determine how to search, termination conditions, and complexity.

A good proof must make clear which step creates the contradiction or which step forces the count to exceed the bound. Merely writing "by the pigeonhole principle" without stating the number of objects and number of boxes leaves the argument unsubstantiated.

## 11. Self-check exercises

**Question 1.** Distinguish constructive proofs from non-constructive existence proofs. Does an existence proof necessarily have to prove uniqueness?

**Question 2.** Given 25 arbitrary integers. Prove there exist two numbers with the same remainder when divided by 24.

**Question 3.** A system maps 101 distinct user IDs into 100 group IDs. Prove at least two users receive the same group ID.

**Question 4.** Explain why the argument that the set of algebraic numbers is countable while the set of real numbers is uncountable leads to the conclusion that transcendental numbers exist.

**Question 5.** In a simple undirected graph with \(n\) vertices and \(m\) edges, prove there exists a vertex of degree at least \(2m/n\).

**Question 6.** A proof has shown that at least one element in an array satisfies condition \(P\), without stating the index. Can we conclude the program already knows which position that element is at? Why?

### Suggested answers

1. A constructive proof gives a concrete witness or a way to construct a witness; a non-constructive proof only deduces existence. Existence does not imply uniqueness.
2. There are 24 possible remainders: \(0\) through \(23\). Place the 25 numbers into 24 groups by remainder; the pigeonhole principle guarantees two numbers in the same group.
3. There are 101 objects and 100 group-ID boxes, so at least two objects go into the same box.
4. If every real number were algebraic, \(\mathbb{R}\) would be countable, contradicting the uncountability of \(\mathbb{R}\). Therefore the complement of the set of algebraic numbers in \(\mathbb{R}\) is nonempty.
5. The sum of degrees equals \(2m\). If every vertex had degree smaller than \(2m/n\), the sum of degrees would be smaller than \(2m\), a contradiction.
6. No. The result only asserts that a satisfying index exists; an additional algorithm or data is needed to search for and identify that index.

## Conclusion

Non-constructive existence proofs allow us to conclude that an object satisfying a condition must exist without immediately exhibiting that object. We can use contradiction, proof by cases, the pigeonhole principle, or set cardinality comparisons to establish the conclusion. In computer science, these proofs are useful for asserting that collisions, duplicate elements, or structures with certain properties exist. When implementation is needed, finding the witness, checking correctness, and evaluating performance must still be addressed separately.
