# Uncountable sets and Cantor's diagonal argument

The cardinality of a set describes the number of elements in that set. For finite sets, we can count directly; for infinite sets, we must compare sizes by pairing elements. A surprising fact of mathematics is that not all infinite sets have the same cardinality: the set of natural numbers is countably infinite, whereas the set of real numbers is uncountable.

**Cantor's diagonal argument** proves that certain infinite sets cannot be completely listed, such as all infinite binary sequences or all real numbers in an interval. The idea is to assume a complete list already exists, then construct a new element that differs from the first element in the first position, differs from the second element in the second position, and so on. The created element cannot appear at any position in the list.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, distinguishing countable and uncountable sets helps understand the sizes of data spaces, program sets, function sets, and the limits of enumerations. This lesson presents the concept of cardinality, examples of countable sets, diagonal proofs, and consequences for computer science.

## 1. Comparing cardinalities via bijections

Two sets \(A\) and \(B\) are considered to have the same cardinality if there exists a **bijection** between them. A bijection is a function that is both injective (different inputs have different outputs) and surjective (every element of the target set is reached).

We write:

\[
|A|=|B|
\]

or say \(A\) and \(B\) are equivalent in cardinality.

For finite sets, this definition matches ordinary counting. For example, \(A=\{a,b,c\}\) and \(B=\{1,2,3\}\) have the same cardinality because we can pair \(a\) with 1, \(b\) with 2, and \(c\) with 3.

For infinite sets, we still use this pairing method. Two infinite sets have the same cardinality if each element of one set can be paired with exactly one element of the other set without leaving any element out.

For example, the set of positive natural numbers:

\[
\mathbb{N}^{+}=\{1,2,3,\ldots\}
\]

and the set of non-negative natural numbers:

\[
\mathbb{N}_0=\{0,1,2,3,\ldots\}
\]

have the same cardinality. The function:

\[
f:\mathbb{N}_0\to\mathbb{N}^{+},\qquad f(n)=n+1
\]

is a bijection. Adding one element 0 to an infinite set in this example does not change the cardinality.

This differs from finite-set counting intuition: if you add a new element to a finite set, the cardinality increases by exactly 1. For infinite sets, one must examine pairing ability instead of relying only on sequential counting.

## 2. Finite, countable, and uncountable sets

In discrete mathematics, the term **countable** is often used under the convention that includes both finite sets and countably infinite sets. Some texts use “countable” only for the infinite case; therefore one must read the convention of each text. In this lesson, we use the common convention: countable means finite or able to establish a bijection with \(\mathbb{N}_0\).

- **Finite set:** there exists a non-negative integer \(n\) such that the set has exactly \(n\) elements.
- **Countably infinite set:** can be listed as a sequence \(a_0,a_1,a_2,\ldots\) such that each element appears exactly once and no element is left out.
- **Uncountable set:** not finite and cannot be placed in a bijection with the set of natural numbers.

An equivalent description: an infinite set \(A\) is countable if there exists a bijection \(f:\mathbb{N}_0\to A\). The enumeration sequence is precisely the list of values \(f(0),f(1),f(2),\ldots\).

If an infinite set can only be enumerated by such an infinite list, we call it countably infinite. If no complete list exists, the set is uncountable.

### 2.1. Examples of countable sets

The set of natural numbers \(\mathbb{N}_0\) is obviously countable because the elements themselves are already arranged in order:

\[
0,1,2,3,\ldots
\]

The set of integers \(\mathbb{Z}\) is also countable. It can be listed as:

\[
0,1,-1,2,-2,3,-3,\ldots
\]

Each integer appears exactly once. A bijection from \(\mathbb{N}_0\) to \(\mathbb{Z}\) can be defined as:

\[
f(n)=
\begin{cases}
n/2,&n\text{ even}\\
-(n+1)/2,&n\text{ odd}
\end{cases}
\]

For \(n=0,1,2,3,\ldots\), the sequence of values is \(0,-1,1,-2,2,-3,\ldots\). The listing order differs from the previous example, yet it still covers every integer exactly once.

Notably, \(\mathbb{Z}\) contains negative numbers, 0, and positive numbers, yet it can still be enumerated by natural numbers. The list does not need to end; it only needs every element to have a finite position in the list.

## 3. The set of rational numbers is countable

The set of rational numbers:

\[
\mathbb{Q}=\left\{\frac{p}{q}\mid p\in\mathbb{Z},\ q\in\mathbb{Z},\ q\ne0\right\}
\]

is also countable, even though between any two rational numbers there are always infinitely many other rational numbers.

We can explain this by first considering positive fractions \(\frac{p}{q}\) with \(p,q\in\mathbb{N}^{+}\). Each fraction is represented by a pair of positive integers \((p,q)\). These pairs can be listed by the sum \(p+q\):

- Sum equals 2: \((1,1)\).
- Sum equals 3: \((1,2),(2,1)\).
- Sum equals 4: \((1,3),(2,2),(3,1)\).
- Sum equals 5: \((1,4),(2,3),(3,2),(4,1)\).
- Continue with larger sums.

Each pair of positive integers appears on a finite diagonal because \(p+q\) has a definite positive integer value. We can discard fractions with duplicate values, such as \(\frac{1}{2}\) and \(\frac{2}{4}\), so that each positive rational number appears only once.

Then add 0 and negative rational numbers by negating the sign. We still have an infinite list covering all of \(\mathbb{Q}\). Therefore \(\mathbb{Q}\) is countable.

This result shows that “lying densely on the number line” does not mean “uncountable.” The set of rational numbers has elements between any two distinct real numbers, yet it can still be enumerated by a sequence.

## 4. The product of two countable sets remains countable

A useful result is that the Cartesian product of two countable sets is also countable. We illustrate this with:

\[
\mathbb{N}_0\times\mathbb{N}_0
\]

Pairs of natural numbers can be listed along diagonals \(i+j=k\):

\[
\begin{aligned}
&(0,0),\\
&(0,1),(1,0),\\
&(0,2),(1,1),(2,0),\\
&(0,3),(1,2),(2,1),(3,0),\ldots
\end{aligned}
\]

Each diagonal contains finitely many pairs, and every pair \((i,j)\) belongs to exactly one diagonal with sum \(i+j\). Therefore, this list covers every pair of natural numbers.

If \(A\) and \(B\) are both countably infinite, we can list them respectively:

\[
A=\{a_0,a_1,\ldots\},\qquad
B=\{b_0,b_1,\ldots\}
\]

Then use the diagonal enumeration for the indices \((i,j)\) to list the pairs \((a_i,b_j)\). If one of the two sets is finite, we list the finite copies of the other set in turn; if both are finite, the product is also finite. Thus the product of two countable sets is always countable. By induction on the number of sets, a finite product of countable sets is also countable.

This result is the basis for many proofs about countable sets, including the countability of the set of finite strings over a finite alphabet.

## 5. Cantor's diagonal argument on binary sequences

Consider the set of all infinite binary sequences:

\[
S=\{(a_1,a_2,a_3,\ldots)\mid a_i\in\{0,1\}\}
\]

Each element of \(S\) is an infinite sequence consisting only of bits 0 and 1. We will prove that \(S\) is uncountable.

**Suppose to the contrary** that \(S\) is countable. Then all sequences can be listed as:

\[
s^{(1)},s^{(2)},s^{(3)},\ldots
\]

Write the sequences as a table, where the \(i\)-th row is the \(i\)-th sequence and the \(j\)-th column is the \(j\)-th bit:

| Sequence | Bit 1 | Bit 2 | Bit 3 | Bit 4 | ... |
|---|---:|---:|---:|---:|---|
| \(s^{(1)}\) | \(a_{11}\) | \(a_{12}\) | \(a_{13}\) | \(a_{14}\) | ... |
| \(s^{(2)}\) | \(a_{21}\) | \(a_{22}\) | \(a_{23}\) | \(a_{24}\) | ... |
| \(s^{(3)}\) | \(a_{31}\) | \(a_{32}\) | \(a_{33}\) | \(a_{34}\) | ... |
| \(s^{(4)}\) | \(a_{41}\) | \(a_{42}\) | \(a_{43}\) | \(a_{44}\) | ... |
| ... | ... | ... | ... | ... | ... |

The elements on the main diagonal are:

\[
a_{11},a_{22},a_{33},a_{44},\ldots
\]

We construct a new sequence \(t=(t_1,t_2,\ldots)\) by flipping the bits on the diagonal:

\[
t_i=1-a_{ii}
\]

Because \(a_{ii}\) can only be 0 or 1, \(t_i\) is also a bit. Hence \(t\in S\).

Now compare \(t\) with each sequence in the list:

- \(t\) differs from \(s^{(1)}\) at the first bit.
- \(t\) differs from \(s^{(2)}\) at the second bit.
- \(t\) differs from \(s^{(3)}\) at the third bit.
- In general, \(t\) differs from \(s^{(i)}\) at the \(i\)-th bit.

Thus \(t\) does not match any sequence in the list. This contradicts the assumption that the list contains every element of \(S\).

Therefore the set of all infinite binary sequences is **uncountable**.

### 5.1. Why does this argument not depend on the listing order?

We do not need to know by what rule the list was generated. The list could be ordered by complexity, by creation time, or by any arbitrary order. It only matters that each sequence is assigned a finite position in the list.

The diagonal element is constructed directly from the assumed list. It is designed to differ from the element in row \(i\) at column \(i\), so it cannot appear in any row. This is the core of the diagonal argument: creating an object outside any list assumed to be complete.

## 6. Proving the set of real numbers in an interval is uncountable

The set of infinite binary sequences is already uncountable. We can use this idea to deduce that there are very many real numbers, and specifically that the interval \((0,1)\) is uncountable.

A direct proof uses decimal representation.

**Suppose to the contrary** that all real numbers in \((0,1)\) can be listed:

\[
r_1,r_2,r_3,\ldots
\]

For each number \(r_i\), choose the canonical decimal representation:

\[
r_i=0.a_{i1}a_{i2}a_{i3}\ldots
\]

in which we choose the representation that does not end with an infinite sequence of 9s; terminating decimals are written with trailing 0s. This convention eliminates ambiguities like \(0.5000\ldots=0.4999\ldots\).

Construct a new number:

\[
x=0.b_1b_2b_3\ldots
\]

with:

\[
b_i=
\begin{cases}
1,&a_{ii}\ne1\\
2,&a_{ii}=1
\end{cases}
\]

The number \(x\) belongs to \((0,1)\), because it has a decimal representation starting with 0 and the digits after the decimal point are only 1 or 2. This representation does not end with a string of 9s and is not a terminating decimal, so it avoids ambiguity with any other representation form.

For each \(i\), the \(i\)-th digit of \(x\) differs from the \(i\)-th digit of \(r_i\). Therefore \(x\ne r_i\) for all \(i\). We have created a real number in \((0,1)\) that is not in the assumed list, a contradiction.

Hence:

\[
(0,1)\text{ is an uncountable set}
\]

Since \((0,1)\subset\mathbb{R}\), the set of real numbers \(\mathbb{R}\) is also uncountable.

### 6.1. Perspective via ternary representation

Binary sequences can be linked to a subset of the interval \([0,1]\). For each bit sequence \(a_1,a_2,\ldots\), form the number:

\[
x=\sum_{n=1}^{\infty}\frac{2a_n}{3^n}
\]

This is a number with a ternary representation using only the digits 0 and 2. The mapping from bit sequences to real numbers is injective: if two sequences first differ at position \(k\), the difference in the \(k\)-th digit is larger than the maximum total difference that could be compensated by all subsequent digits. Thus two sequences produce two different numbers.

The set of numbers whose ternary representation consists only of 0 and 2 is the Cantor set. Because it contains an injective copy of the set of all infinite binary sequences, the Cantor set is uncountable. This is another way to see that a real interval contains an uncountable set.

## 7. Cantor's theorem on power sets

For a set \(A\), the **power set** of \(A\), denoted \(\mathcal{P}(A)\), is the set of all subsets of \(A\):

\[
\mathcal{P}(A)=\{X\mid X\subseteq A\}
\]

If \(A\) has \(n\) elements, then the power set has \(2^n\) elements, because each element of \(A\) has two independent choices: to be included in the subset or not included.

For example, if \(A=\{a,b\}\), then:

\[
\mathcal{P}(A)=\{\varnothing,\{a\},\{b\},\{a,b\}\}
\]

has four elements.

Cantor's theorem states that for every set \(A\), there is no bijection from \(A\) to \(\mathcal{P}(A)\). In other words, the power set has a strictly larger cardinality than the original set in the standard cardinality comparison sense.

### 7.1. Proof via diagonalization

Suppose there exists a surjective function:

\[
f:A\to\mathcal{P}(A)
\]

This means every subset \(X\subseteq A\) equals \(f(a)\) for at least one \(a\in A\).

We construct the subset:

\[
D=\{a\in A\mid a\notin f(a)\}
\]

By definition, \(D\subseteq A\), so \(D\in\mathcal{P}(A)\).

Since \(f\) is assumed to be surjective, there must exist \(d\in A\) such that:

\[
f(d)=D
\]

Consider whether \(d\) belongs to \(D\):

\[
d\in D\iff d\notin f(d)
\]

But \(f(d)=D\), so:

\[
d\in D\iff d\notin D
\]

This is a contradiction. Therefore no surjective function exists from \(A\) to \(\mathcal{P}(A)\), and in particular no bijection exists between the two sets.

On the other hand, the mapping \(a\mapsto\{a\}\) is injective from \(A\) into \(\mathcal{P}(A)\). Hence the power set has a larger cardinality than the original set by Cantor's theorem.

### 7.2. Corollary for the set of natural numbers

Set \(A=\mathbb{N}_0\). We have:

\[
\mathcal{P}(\mathbb{N}_0)
\]

is the set of all subsets of natural numbers. By Cantor's theorem, this set cannot be enumerated by a sequence indexed by natural numbers.

Each subset of \(\mathbb{N}_0\) can be represented by an infinite bit sequence: the \(n\)-th bit is 1 if \(n\) belongs to the subset, and 0 if it does not. Thus, the power set of \(\mathbb{N}_0\) corresponds to the set of all infinite binary sequences.

This connects the two diagonal proofs: one works directly with bit sequences, while the other works with subsets.

## 8. Why can a countable set still be very large?

A countable set is not necessarily small in the finite sense. Both the integers and the rational numbers are infinite, yet still countable. A set can contain infinitely many elements and still be enumerable using natural number indices.

The set of rational numbers is even dense in \(\mathbb{R}\): between any two real numbers \(a<b\), there is always a rational number. There are even infinitely many rational numbers in that interval. However, all of \(\mathbb{Q}\) is still countable.

Conversely, the interval \((0,1)\) contains uncountably many real numbers. Therefore, there cannot be a list \(r_1,r_2,\ldots\) covering all real numbers in this interval.

One should not infer that a set is uncountable merely because it “has very many elements,” or that a set is countable because its elements can be written with short notation. The decisive criterion is whether a complete enumeration by natural number indices exists.

## 9. Sets of finite strings and infinite strings in computer science

Suppose \(\Sigma\) is a finite alphabet, such as:

\[
\Sigma=\{0,1\}
\]

The set \(\Sigma^*\) consists of all finite strings formed from symbols in \(\Sigma\), including the empty string. This set is countable because it can be listed by length:

- Length 0: empty string.
- Length 1: 0, 1.
- Length 2: 00, 01, 10, 11.
- Length 3: 000, 001, 010, 011, 100, 101, 110, 111.
- Continue with increasing length.

For each finite length \(n\), there are only finitely many strings of length \(n\). The union of the string sets by length, indexed by natural numbers, is countable.

Meanwhile, the set \(\Sigma^\omega\) consisting of all infinite strings over the alphabet \(\Sigma=\{0,1\}\) is uncountable, as proved by the diagonal argument.

This distinction is meaningful in computer science:

- A finite input data item is encoded as a finite string.
- An infinite stream or an infinite bit sequence is a mathematical object belonging to a larger space.
- One cannot list all infinite binary streams in a countable list.

## 10. There are more functions than programs

A finite program can be encoded as a finite string over a finite alphabet. Because the set of finite strings is countable, the set of all programs is also countable.

Each program determines at most one output function under the model of computation under consideration. Therefore, the set of functions computable by finite programs is countable.

However, the set of all Boolean functions on natural numbers:

\[
f:\mathbb{N}_0\to\{0,1\}
\]

is uncountable. Each such function corresponds to an infinite bit sequence:

\[
(f(0),f(1),f(2),\ldots)
\]

And the set of all infinite bit sequences has been proved uncountable.

It follows that there are more Boolean functions on \(\mathbb{N}_0\) than finite programs. Therefore, there exist functions that cannot be computed by any program in the considered finite-program model. In other words, **not every mathematical function is computable**.

This argument does not need to point to a specific uncomputable function. It proves existence by comparing cardinalities: the set of functions is uncountable, whereas the set of programs is countable.

This is a foundational result for understanding the limits of computation. Being able to describe a function by a mathematical definition does not guarantee that a finite algorithm exists to compute its value on every input.

## 11. Cardinality and the limits of enumeration

The diagonal argument does not merely say that one specific list is missing an element. It shows that every list that could be proposed is missing at least one element constructed from that very list.

General procedure:

1. Suppose the set under consideration can be listed as \(x_1,x_2,x_3,\ldots\).
2. Identify a feature at position \(i\) of the \(i\)-th element.
3. Create a new object by changing that feature at each position.
4. Prove that the new object belongs to the set under consideration.
5. Prove that the new object differs from the \(i\)-th element at position \(i\), for all \(i\).
6. Conclude that the assumed list is incomplete.

It is crucial that the new object still lies within the set under consideration. For binary sequences, flipping 0 to 1 and 1 to 0 always yields a valid binary sequence. For decimals, we choose digits 1 or 2 so the new number remains in the interval \((0,1)\).

If one only creates a symbol sequence outside the object domain, one has not proved that the original set is uncountable.

## 12. Distinguishing diagonalization from ordinary enumeration

Ordinary enumeration can prove a set is countable when we provide a list covering all elements and can determine the position of each element.

Diagonalization works in the opposite direction: assume such a list exists, then construct an element guaranteed to be omitted.

The two arguments play different roles:

| Goal | Approach |
|---|---|
| Prove a set is countable | Construct an enumeration or bijection with \(\mathbb{N}_0\) |
| Prove a set is uncountable | Assume an enumeration exists and construct an element outside the list, or use Cantor's theorem |
| Prove two sets have the same cardinality | Construct a bijection between them |
| Prove one set cannot be enumerated by another | Show no bijection or no appropriate surjection exists |

One cannot prove a set is uncountable merely by trying to list a few elements and noticing the list does not end. An infinite list can continue forever and still cover the entire set. A general argument ruling out every list is required.

## 13. Common mistakes

1. **Confusing infinite with uncountable:** \(\mathbb{N}_0\), \(\mathbb{Z}\), and \(\mathbb{Q}\) are all infinite yet countable.
2. **Assuming a dense set is uncountable:** \(\mathbb{Q}\) is dense in \(\mathbb{R}\) yet still countable.
3. **Confusing an infinite enumeration with an incomplete enumeration:** a list can be infinite and still cover the entire set.
4. **Forgetting the proof-by-contradiction assumption:** one must state clearly that a list containing every element is assumed before constructing the diagonal element.
5. **Creating an object outside the domain:** the new object must belong to the very set being proved uncountable.
6. **Failing to prove difference from every row:** one must show the new element differs from row \(i\) at position \(i\), for every \(i\).
7. **Ignoring decimal representation ambiguity:** representations such as \(0.5000\ldots\) and \(0.4999\ldots\) are the same number; one must choose a canonical representation or use binary sequences and an injection.
8. **Confusing the set of programs with the set of functions:** a program can describe a function, yet there are many mathematical functions not computed by any finite program.
9. **Using finite examples to draw conclusions about infinite sets:** a finite list does not indicate whether an infinite set is countable or not.

## 14. Procedure for solving exercises on uncountable sets

When facing a cardinality problem, one can follow this sequence:

1. **Identify the objects:** does the set consist of numbers, sequences, strings, functions, or subsets?
2. **Identify the goal:** do we need to prove finite, countable, same cardinality, or uncountable?
3. **To prove countable:** look for an enumeration by length, by index sum, or via a bijection.
4. **To prove uncountable:** consider Cantor's diagonal argument or Cantor's theorem on power sets.
5. **State the contradiction assumption clearly:** write down the assumed list or surjective function.
6. **Construct the diagonal element:** alter the \(i\)-th component at position \(i\).
7. **Verify the new element belongs to the set:** ensure the created object is valid.
8. **Show the contradiction:** prove the new element differs from every element in the list.
9. **Conclude within the proper scope:** state accurately which set is uncountable and what consequences follow.

## Conclusion

A countable set is a set that is finite or can be completely enumerated using natural number indices. The set of integers and the set of rational numbers are countably infinite examples, whereas the set of infinite binary sequences and the set of real numbers in an interval are uncountable.

Cantor's diagonal argument proves uncountability by creating an element that differs from the \(i\)-th element at position \(i\) in any assumed list. Cantor's theorem extends this idea to the power set of any set. In computer science, those results explain why the set of finite strings and the set of programs are countable, whereas the set of infinite sequences and the set of Boolean functions on natural numbers are uncountable; therefore there exist mathematical functions that cannot be computed by any finite program.