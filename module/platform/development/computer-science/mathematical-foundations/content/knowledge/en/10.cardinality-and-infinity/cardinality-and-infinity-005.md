# Countable unions, finite products, and countability preservation

In computer science, many sets are formed by combining smaller sets: the set of files across multiple directories, the set of reachable states, the set of finite strings over an alphabet, or the set of data pairs drawn from two domains. An important question is: if each component set can be enumerated, can the resulting set still be enumerated? The concept of **countability** helps answer this question and indicates when a construction yields a finite or countable set, as well as when it may yield an uncountable set.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Understanding countable unions, finite products, and countability preservation conditions helps reason about the sizes of state spaces, datasets, finite strings, and combinatorial structures.

## 1. Finite, countable, and uncountable sets

Two sets \(A\) and \(B\) have the same cardinality if there exists a bijection between them. For infinite sets, we use this comparison to distinguish infinite sizes.

In this lesson, a **countable set** is understood in the sense of *at most countable*: a finite set or a set that can be listed as an infinite sequence. An infinite set that can be put in one-to-one correspondence with \(\mathbb{N}_0=\{0,1,2,\ldots\}\) is called **countably infinite**.

Some examples:

- \(\varnothing\) and every finite set are countable.
- \(\mathbb{N}_0\) is countably infinite.
- \(\mathbb{Z}\) is countably infinite, because it can be listed as \(0,1,-1,2,-2,\ldots\).
- \(\mathbb{Q}\) is countably infinite, even though between any two rational numbers there are infinitely many other rational numbers.
- \(\mathbb{R}\) is uncountable.

A set \(A\) is countable if and only if an injection can be constructed from \(A\) into \(\mathbb{N}_0\). For countably infinite sets, this is equivalent to having a bijection from \(\mathbb{N}_0\) to \(A\). The injective function perspective is especially useful when proving that a subset or a set built from countable sets remains countable.

## 2. Countable unions

Given a family of sets \((A_i)_{i\in I}\). The union of the family of sets is:

\[
\bigcup_{i\in I}A_i
=\{x\mid \exists i\in I:\ x\in A_i\}.
\]

If \(I\) is a countable set and each \(A_i\) is countable, then in standard mathematics with the axiom of countable choice, their union is countable:

\[
\boxed{
I\text{ countable},\quad
\forall i\in I,\ A_i\text{ countable}
\ \Longrightarrow\
\bigcup_{i\in I}A_i\text{ countable}.
}
\]

This result is called the **countable union theorem**. The finite union case is a direct corollary of it.

### Proof idea via enumeration

Suppose \(I=\mathbb{N}_0\), and for each \(i\), we already have an enumeration of the elements of \(A_i\):

\[
A_i=\{a_{i,0},a_{i,1},a_{i,2},\ldots\}.
\]

If a set \(A_i\) is finite and non-empty, we can list its elements and then repeat an already listed element to form an infinite sequence; if the set is empty, omit the corresponding row. We can imagine the elements arranged in a table:

\[
\begin{array}{cccc}
a_{0,0}&a_{0,1}&a_{0,2}&\cdots\\
a_{1,0}&a_{1,1}&a_{1,2}&\cdots\\
a_{2,0}&a_{2,1}&a_{2,2}&\cdots\\
\vdots&\vdots&\vdots&\ddots
\end{array}
\]

We cannot list the entire first row before moving to the second row, because the first row may be infinite. Instead, we traverse along diagonals of constant index sum:

~~~text
(0,0)

(1,0) (0,1)

(2,0) (1,1) (0,2)

(3,0) (2,1) (1,2) (0,3)

...
~~~

Each index pair \((i,j)\in\mathbb{N}_0\times\mathbb{N}_0\) will appear after finitely many steps. Reading the elements \(a_{i,j}\) in this order yields a sequence containing every element of the union. An element may appear multiple times if it belongs to multiple sets or appears multiple times in the enumerations; removing duplicate occurrences loses no elements. Therefore the union is countable.

This argument relies on being able to choose an enumeration for each set \(A_i\). In discrete problems and computer science, enumerations are usually given explicitly or constructed from data; in that case we immediately have a combined enumeration. In general set theory, the statement “a countable union of countable sets is countable” is tied to the axiom of countable choice, so one should understand the underlying assumption when working in different axiomatic systems.

### Cantor pairing function

Diagonal enumeration also shows that \(\mathbb{N}_0\times\mathbb{N}_0\) is countable. One way to number the pairs is the Cantor pairing function:

\[
\pi(i,j)=\frac{(i+j)(i+j+1)}{2}+j.
\]

This function assigns a distinct natural number to each pair \((i,j)\), and every natural number is obtained from exactly one pair. Thus:

\[
\mathbb{N}_0\times\mathbb{N}_0\sim\mathbb{N}_0.
\]

If each element of the union is associated with a pair of indices appearing in the table, we can use this pairing numbering to arrange all candidates into a sequence.

## 3. Example: the set of rational numbers is countable

Every rational number can be written in the form:

\[
\frac{p}{q},\quad p\in\mathbb{Z},\ q\in\mathbb{N},\ q>0.
\]

For each positive denominator \(q\), set:

\[
A_q=\left\{\frac{p}{q}\mid p\in\mathbb{Z}\right\}.
\]

Since \(\mathbb{Z}\) is countable and the mapping \(p\mapsto p/q\) has a countable image, each \(A_q\) is countable. Furthermore:

\[
\mathbb{Q}=\bigcup_{q=1}^{\infty}A_q.
\]

Because \(\mathbb{N}\) is a countable index set, the countable union theorem implies \(\mathbb{Q}\) is countable.

A rational number may appear in multiple sets \(A_q\), for example \(1/2=2/4\). This repetition does not affect countability; we only need a sequence containing every rational number, not that each number appears exactly once. If a duplicate-free enumeration is desired, one can reduce fractions and select a canonical representation.

## 4. Cartesian product of two countable sets

For two sets \(A,B\), the Cartesian product is:

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}.
\]

If \(A\) and \(B\) are countable, then \(A\times B\) is also countable.

### Proof using the pairing function

Since \(A,B\) are countable, there exist injections:

\[
f:A\rightarrow\mathbb{N}_0,\qquad
g:B\rightarrow\mathbb{N}_0.
\]

Define:

\[
h:A\times B\rightarrow\mathbb{N}_0,
\qquad
h(a,b)=\pi(f(a),g(b)).
\]

If \(h(a_1,b_1)=h(a_2,b_2)\), the injectivity of the pairing function gives:

\[
f(a_1)=f(a_2),\qquad g(b_1)=g(b_2).
\]

Since \(f\) and \(g\) are both injective, it follows that \(a_1=a_2\) and \(b_1=b_2\). Hence \(h\) is injective. Thus \(A\times B\) can be injectively embedded into \(\mathbb{N}_0\), so it is a countable set.

If one of the two sets is empty, the Cartesian product is empty and the result still holds. If both sets are finite, the product is also finite.

### Example

Since \(\mathbb{Z}\) and \(\mathbb{N}_0\) are both countable, the set of pairs of a non-negative integer and an integer:

\[
\mathbb{N}_0\times\mathbb{Z}
\]

is countable. This allows enumerating configurations consisting of two components, such as a position and an integer value, or a pair of integer coordinates.

## 5. Finite products of countable sets

The result for two sets can be extended to any finite number of countable sets:

\[
\boxed{
A_1,A_2,\ldots,A_k\text{ countable}
\Longrightarrow
\prod_{i=1}^{k}A_i\text{ countable}.
}
\]

Here:

\[
\prod_{i=1}^{k}A_i
=A_1\times A_2\times\cdots\times A_k
\]

is the set of \(k\)-tuples \((a_1,\ldots,a_k)\), with \(a_i\in A_i\).

### Proof by induction on the number of factors

- **Base case \(k=1\):** the product is just \(A_1\), which is countable.
- **Inductive step:** assume \(A_1\times\cdots\times A_k\) is countable. Since \(A_{k+1}\) is also countable and the product of two countable sets is countable,

\[
(A_1\times\cdots\times A_k)\times A_{k+1}
\]

is countable. This is the product of \(k+1\) sets.

By the principle of induction, the product of any finite number of countable sets is countable.

In particular, if \(A\) is countable, then every finite power:

\[
A^k=\underbrace{A\times A\times\cdots\times A}_{k\text{ times}}
\]

is countable. If \(A\) is finite with \(|A|=n\), we have \(|A^k|=n^k\). If \(A\) is countably infinite, \(A^k\) remains countably infinite when \(k\geq1\).

## 6. Constructions that preserve countability

From the countable union theorem and finite products, we obtain several commonly used rules.

### Subset of a countable set

If \(A\) is countable and \(B\subseteq A\), then \(B\) is countable.

Reason: an injection from \(A\) into \(\mathbb{N}_0\), when restricted to \(B\), remains injective. Thus \(B\) can also be embedded into the natural numbers.

For example, the set of even integers:

\[
2\mathbb{Z}=\{2n\mid n\in\mathbb{Z}\}
\]

is a subset of \(\mathbb{Z}\), so it is countable.

### Image of a countable set under a function

If \(A\) is countable and \(f:A\rightarrow B\) is a function, then the image:

\[
f(A)=\{f(a)\mid a\in A\}
\]

is countable. If \(A\) is enumerated as \(a_0,a_1,\ldots\), we have the sequence \(f(a_0),f(a_1),\ldots\) containing every element of the image. Some values may repeat, yet the image is still countable.

For example, \(\{n^2\mid n\in\mathbb{N}_0\}\), the set of perfect squares, is the image of \(\mathbb{N}_0\) under \(f(n)=n^2\), so it is countable.

### Finite unions and countable unions

If \(A_1,\ldots,A_k\) are all countable, then:

\[
A_1\cup\cdots\cup A_k
\]

is countable. More generally, if we have a family of countable sets indexed by a countable set, the union of the entire family remains countable by the countable union theorem.

For example, the set of integers is the union of the set of non-negative integers and the set of negative integers; both component sets are countable.

### Set of finite sequences over a countable alphabet

Given a countable alphabet \(A\). The set of strings with exactly \(k\) characters is \(A^k\), which is countable for each finite \(k\). The set of all finite strings:

\[
A^*=\bigcup_{k=0}^{\infty}A^k
\]

is a countable union of countable sets, and therefore is also countable.

This is an important result in computer science: if the alphabet is countable, the set of all programs or symbol strings of finite length built from that alphabet is countable, provided syntax merely selects a subset of the finite strings.

## 7. Distinguishing finite products from infinite products

One must not automatically generalize the finite product result to infinite products. A countably infinite product of sets can be uncountable.

Example:

\[
\{0,1\}^{\mathbb{N}}
\]

is the set of all infinite sequences consisting only of \(0\) and \(1\). This set is uncountable.

### Proof via Cantor's diagonal argument

Suppose to the contrary that all infinite binary sequences can be enumerated:

\[
s_0,s_1,s_2,\ldots
\]

where \(s_i(j)\) is the bit at position \(j\) of the \(i\)-th sequence. Construct a sequence \(t\) by flipping the diagonal bits:

\[
t(i)=1-s_i(i).
\]

For each \(i\), the sequence \(t\) differs from \(s_i\) at least at position \(i\). Thus \(t\) does not match any sequence in the list, contradicting the assumption that all sequences were listed. Hence \(\{0,1\}^{\mathbb{N}}\) is uncountable.

The difference is:

- A finite product \(A_1\times\cdots\times A_k\) only produces tuples with a fixed, finite number of components.
- An infinite product \(\prod_{i=0}^{\infty}A_i\) produces sequences with infinitely many coordinates; the count can exceed countability.

## 8. Some constructions that do not preserve countability

The rules above must be applied under the right conditions. Not every operation on countable sets yields a countable result.

### Power sets

If \(A\) is a countably infinite set, then the power set \(\mathcal{P}(A)\), consisting of all subsets of \(A\), is uncountable. By Cantor's theorem, there is no bijection from \(A\) to \(\mathcal{P}(A)\); more strongly, there is no surjection from \(A\) onto its power set.

For \(A=\mathbb{N}_0\), each subset corresponds to an infinite binary sequence indicating which elements are chosen. Because the set of infinite binary sequences is uncountable, \(\mathcal{P}(\mathbb{N}_0)\) is also uncountable.

### Uncountable unions of countable sets

If the index set is uncountable, the conclusion of the countable union theorem does not apply. Example:

\[
\mathbb{R}=\bigcup_{x\in\mathbb{R}}\{x\}.
\]

Each singleton set \(\{x\}\) is finite, yet the union indexed by \(\mathbb{R}\) is uncountable.

Therefore, both conditions must be checked: the index set must be countable and each component set must be countable.

## 9. Applications in computer science

### Finite or countable state spaces

A program state can be described by a tuple consisting of variable values. If each variable takes values from a countable set and the number of variables is finite, the space of state tuples is a finite product of countable sets, hence countable.

For example, a program with three integer variables \(x,y,z\) has the value space:

\[
\mathbb{Z}\times\mathbb{Z}\times\mathbb{Z},
\]

which is countable. A set of valid states defined by a condition on the triple is a subset of this space, and thus remains countable.

If a program has a variable whose value is an arbitrary infinite binary sequence, the value domain of that variable can be uncountable. In that case, the state space may no longer be countable.

### Sets of programs and finite strings

With a countable alphabet of symbols, the set of finite strings is a countable union of sets of strings of lengths \(0,1,2,\ldots\). The set of valid programs is a subset of that string set, so it is also countable. This result lets us say that all syntactically finite programs can be enumerated, though enumeration does not mean we can decide all of their properties.

### Data pairs and finite structures

If the key set and value set are both countable, the set of key–value pairs is countable. The set of records with a fixed number of fields where each field takes values from a countable set is also countable. If records of arbitrary finite length are allowed, we take a countable union by length and the result remains countable.

## 10. Summary table of preservation conditions

| Construction | Assumptions | Result |
|---|---|---|
| Taking a subset \(B\subseteq A\) | \(A\) is countable | \(B\) is countable |
| Taking an image \(f(A)\) | \(A\) is countable | \(f(A)\) is countable |
| Finite union | Each component set is countable | Union is countable |
| Countable union | Index set and each component set are countable | Union is countable |
| Product of two sets | Both sets are countable | Product is countable |
| Finite product | Each factor is countable, finitely many factors | Product is countable |
| Set of finite strings \(A^*\) | \(A\) is countable | \(A^*\) is countable |
| Power set \(\mathcal{P}(A)\) | \(A\) is countably infinite | \(\mathcal{P}(A)\) is uncountable |
| Infinite product \(\{0,1\}^{\mathbb{N}}\) | Each coordinate has two values | Uncountable |

When using the table, read the assumptions column in full. For example, “a union of countable sets is countable” only holds in the result considered here when there are at most countably many component sets; it does not hold for a family indexed by all real numbers.

## 11. Procedure for proving a set is countable

When encountering a set defined by a construction, one can choose one of the following approaches:

1. **Find an enumeration:** describe a sequence containing every element of the set.
2. **Find an injection into \(\mathbb{N}_0\):** assign each element a distinct natural number code.
3. **Use closure properties:** express the set as a subset, image, countable union, or finite product of sets already known to be countable.
4. **Use induction:** for finite products, induct on the number of factors; for finite strings, consider by length.
5. **Verify assumptions:** confirm that the index set is countable, the number of factors is finite, and all component domains are countable.

If one wants to prove a set is uncountable, one can find a subset already known to be uncountable or use a diagonal argument to show that no countable list contains all elements.

## 12. Self-check exercises

**Exercise 1.** Explain why \(\mathbb{Z}\) is countable by writing down an enumeration.

**Exercise 2.** Let \(A\) and \(B\) be countable. State how to construct an injection from \(A\times B\) into \(\mathbb{N}_0\).

**Exercise 3.** Prove that the product \(A_1\times A_2\times A_3\) is countable if all three sets are countable.

**Exercise 4.** Suppose for each \(n\in\mathbb{N}_0\), the set \(A_n\) is finite. Is the union \(\bigcup_{n=0}^{\infty}A_n\) countable? Give the reason.

**Exercise 5.** Why is the set of all finite binary strings countable, whereas the set of all infinite binary sequences is uncountable?

**Exercise 6.** Is a subset of a countable set always countable? Explain using injectivity.

### Suggested answers

1. List \(0,1,-1,2,-2,3,-3,\ldots\). Each integer appears after finitely many positions.
2. Choose injections \(f:A\to\mathbb{N}_0\) and \(g:B\to\mathbb{N}_0\). Use \(h(a,b)=\pi(f(a),g(b))\), where \(\pi\) is the Cantor pairing function. The injectivity of the three functions implies \(h\) is injective.
3. First, \(A_1\times A_2\) is countable by the two-set product result. The product of this set with \(A_3\) continues to be countable; hence the three-set product is countable.
4. Yes, because the index set \(\mathbb{N}_0\) is countable and each \(A_n\) is finite and thus countable; apply the countable union theorem.
5. Finite strings can be grouped by length \(n\). For each length, there are only finitely many \(2^n\) strings; a countable union over \(n\) remains countable. Infinite sequences form the infinite product \(\{0,1\}^{\mathbb{N}}\), which is uncountable by Cantor's diagonal argument.
6. Yes. Restricting an injection from the larger set into \(\mathbb{N}_0\) to the subset remains injective, so the subset is also countable.

## Conclusion

A countable union of a countable family of countable sets remains countable, and a product of finitely many countable sets is also countable. These results imply important preservation rules: subsets, function images, countable unions, finite products, and sets of finite strings over countable alphabets are all countable. However, unions indexed by an uncountable set, power sets of countably infinite sets, and infinite products can be uncountable. Checking the index domain, the number of factors, and the type of construction is an essential step when reasoning about the cardinality of a set.