# Well-ordering principle for natural numbers

When a problem says "among all objects satisfying the condition, choose the smallest object", we need a mathematical reason guaranteeing that this smallest object actually exists. For natural numbers, this reason is provided by the **well-ordering principle**: every nonempty subset of the natural numbers has a least element.

The well-ordering principle is an important foundation of discrete mathematics. It is closely connected to mathematical induction, proof by contradiction using a least counterexample, and descent arguments. In computer science, this principle helps prove that algorithms terminate when each step decreases a non-negative integer quantity, and supports proving the existence of a smallest solution or structure.

## 1. Order on the set of natural numbers

### 1.1. Domain of natural numbers

In this lesson, use the convention:

\[
\mathbb{N}=\{0,1,2,3,\ldots\}.
\]

Some texts use \(\mathbb{N}=\{1,2,3,\ldots\}\). The well-ordering principle still holds under both conventions; one only needs to adjust the first element when presenting an inductive proof.

The usual order relation on \(\mathbb{N}\) allows comparing any two numbers. For \(a,b\in\mathbb{N}\), exactly one of three cases always occurs:

\[
a<b,\qquad a=b,\qquad a>b.
\]

We write \(a\leq b\) if \(a<b\) or \(a=b\).

### 1.2. Least element

Let \(S\subseteq\mathbb{N}\) be a subset. An element \(m\in S\) is called the **least element** (minimum) of \(S\) if:

\[
\forall x\in S,\quad m\leq x.
\]

This condition has two parts:

- \(m\) must belong to \(S\) itself.
- Every element of \(S\) is greater than or equal to \(m\).

If a least element exists, it is unique. Indeed, if \(m_1,m_2\in S\) are both least elements, we have \(m_1\leq m_2\) and \(m_2\leq m_1\), which implies \(m_1=m_2\).

Examples:

- \(S=\{4,7,10,15\}\) has least element 4.
- \(S=\{2,4,6,8,\ldots\}\) has least element 2.
- \(S=\{n\in\mathbb{N}\mid n\geq 12\}\) has least element 12.
- \(S=\{0,3,6,9,\ldots\}\) has least element 0.

A set does not need to be finite to have a least element. All the infinite examples above have a least element.

### 1.3. Distinguishing least element and minimal element

In a totally ordered set like \(\mathbb{N}\), the least element is also a minimal element. However, the two concepts are not the same in every order relation.

- **Least:** no element in the set is smaller than it; it must be less than or equal to all remaining elements.
- **Minimal:** no other element in the set precedes it under the order relation under consideration. Other elements may be incomparable with it.

For example, consider the set of number pairs \(\{(0,1),(1,0)\}\) with componentwise order:

\[
(a,b)\preceq(c,d)
\quad\Longleftrightarrow\quad
a\leq c\land b\leq d.
\]

Both elements \((0,1)\) and \((1,0)\) are minimal, yet neither is less than or equal to the other. This set has no least element. Therefore, one must not equate "least" and "minimal" when working with partial orders.

## 2. Statement of the well-ordering principle

### 2.1. Content of the principle

**Well-Ordering Principle for natural numbers:**

\[
\boxed{
\text{Every nonempty subset of }\mathbb{N}
\text{ has a least element.}
}
\]

Written symbolically:

\[
\forall S\subseteq\mathbb{N},\quad
S\ne\varnothing
\rightarrow
\exists m\in S,\;\forall x\in S,\;m\leq x.
\]

The principle asserts the existence of a least element in every nonempty subset, including infinite subsets. This is a special property of the set of natural numbers under the usual order.

### 2.2. Why is the nonempty condition necessary?

The empty set \(\varnothing\) has no elements, so it cannot have a least element. Therefore, the condition \(S\ne\varnothing\) is essential.

When proving a set has a least element, the first step is usually confirming the set is nonempty. This can be done by exhibiting a concrete element belonging to the set.

For example, with:

\[
S=\{n\in\mathbb{N}\mid n^2\geq 20\},
\]

we see \(5\in S\), so \(S\ne\varnothing\). By the well-ordering principle, \(S\) has a least element. In this example, the least element is 5: every \(n\in\mathbb{N}\) smaller than 5 has \(n^2\leq16<20\).

### 2.3. The property does not hold for every ordered set

Not every set with an order satisfies the well-ordering principle.

- The set of integers \(\mathbb{Z}\) does not have this property: the set \(\{\ldots,-3,-2,-1\}\) has no least element.
- The set of positive rational numbers \(\mathbb{Q}_{>0}\) also does not have this property: the set \(\{q\in\mathbb{Q}\mid 0<q<1\}\) has no least element, because for every \(q\) in the set, \(q/2\) also belongs to the set and is smaller than \(q\).
- The set of real numbers \(\mathbb{R}\) with the usual order also does not have this property, because the set of real numbers between 0 and 1 has no least element.

The decisive point is that in \(\mathbb{N}\), one cannot keep descending infinitely by always choosing a natural number smaller than the current one.

## 3. How to use the well-ordering principle

### 3.1. Proving the existence of a least element

Once we have a subset \(S\subseteq\mathbb{N}\) and know \(S\ne\varnothing\), we can immediately conclude that \(S\) has a least element.

Procedure:

1. Clearly specify the set \(S\) and the domain of its elements.
2. Prove \(S\subseteq\mathbb{N}\).
3. Provide a witness to prove \(S\ne\varnothing\).
4. Apply the well-ordering principle to conclude there exists \(m\in S\) such that every \(x\in S\) satisfies \(m\leq x\).

For example, consider the set of natural numbers greater than 10 and divisible by 7:

\[
S=\{n\in\mathbb{N}\mid n>10\land 7\mid n\}.
\]

We have \(14\in S\), so \(S\ne\varnothing\). Every element of \(S\) is a natural number. Therefore \(S\) has a least element. Here the least element is 14, because the natural numbers greater than 10 and less than 14 are not divisible by 7; however, to conclude existence by the principle, one does not yet need to determine that exact value.

### 3.2. Choosing a least counterexample

A very powerful application is proving a statement by assuming it is false, and then choosing a **least counterexample**.

Argument pattern:

1. Assume the statement to be proved is false.
2. Form the set \(C\) consisting of all natural numbers that are counterexamples.
3. Prove \(C\ne\varnothing\).
4. By the well-ordering principle, choose the least counterexample \(m\in C\).
5. Use the minimality of \(m\) to show that all smaller cases are not counterexamples.
6. From the smaller cases and the problem's hypotheses, deduce that \(m\) cannot be a counterexample either. Contradiction.
7. Conclude there are no counterexamples, so the statement is true.

This technique is often called **proof by least counterexample**. It is especially useful when the property at \(n\) can be deduced from values smaller than \(n\).

### 3.3. Example: representing a natural number as a sum of powers of 2

We prove that every positive integer \(n\) can be written as a sum of finitely many **distinct** powers of 2. For instance:

\[
13=2^3+2^2+2^0=8+4+1.
\]

Assume the statement is false for at least one positive integer. Consider the set:

\[
C=\{n\in\mathbb{N}\mid n\geq1
\text{ and }n\text{ has no such representation}\}.
\]

By assumption, \(C\ne\varnothing\). Choose the least element \(m\in C\). Since \(1=2^0\), we have \(m>1\).

Consider two cases:

- **If \(m\) is even:** write \(m=2k\). Then \(1\leq k<m\). Since \(m\) is the least counterexample, \(k\) has a representation as a sum of distinct powers of 2:

  \[
  k=\sum_{j\in J}2^j.
  \]

  Multiply both sides by 2:

  \[
  m=\sum_{j\in J}2^{j+1}.
  \]

  The exponents \(j+1\) are still distinct, so this is a valid representation of \(m\).

- **If \(m\) is odd:** since \(m>1\), write \(m=2k+1\) with \(1\leq k<m\). By minimality, \(k\) has a representation:

  \[
  k=\sum_{j\in J}2^j.
  \]

  Therefore:

  \[
  m=1+2k=2^0+\sum_{j\in J}2^{j+1}.
  \]

  The exponents in the second sum are all at least 1 and distinct; they are also distinct from the exponent 0 of the first term. Thus this is also a valid representation of \(m\).

In both cases, \(m\) has a representation as a sum of distinct powers of 2, contradicting \(m\in C\). Hence \(C\) is empty and the statement is true.

This argument also suggests how to construct the binary representation: if the number is even, drop the trailing 0 bit and divide by 2; if the number is odd, separate the trailing 1 bit and divide the remainder by 2.

## 4. Relationship with mathematical induction

The well-ordering principle and mathematical induction are two equivalent formulations of the foundation for natural numbers. One speaks of the least element of a nonempty set; the other says that a property holding at the first step and preserved through the next step holds at every step.

### 4.1. Deriving induction from the well-ordering principle

Consider a statement \(P(n)\) for all \(n\geq n_0\), where \(n_0\in\mathbb{N}\). Assume:

1. **Base case:** \(P(n_0)\) is true.
2. **Inductive step:** for all \(k\geq n_0\), if \(P(k)\) is true then \(P(k+1)\) is true.

We prove \(P(n)\) holds for all \(n\geq n_0\) using the well-ordering principle.

**Proof.** Suppose to the contrary that there is at least one number \(n\geq n_0\) making \(P(n)\) false. Consider the set of counterexamples:

\[
C=\{n\in\mathbb{N}\mid n\geq n_0\land\neg P(n)\}.
\]

By assumption, \(C\ne\varnothing\). The well-ordering principle allows choosing the least element \(m\in C\).

Since \(P(n_0)\) is true, \(m\ne n_0\), so \(m>n_0\) and \(m-1\geq n_0\). Because \(m\) is the least counterexample, \(m-1\notin C\), meaning \(P(m-1)\) is true. Applying the inductive step, we deduce \(P(m)\) is true. This contradicts \(m\in C\).

Thus \(C\) is empty and \(P(n)\) holds for all \(n\geq n_0\). \(\square\)

### 4.2. Deriving the well-ordering principle from induction

We can also prove the well-ordering principle using induction.

Suppose there is a subset \(S\subseteq\mathbb{N}\) that is nonempty yet has no least element. Consider the statement:

\[
P(n): S\cap\{0,1,\ldots,n\}=\varnothing.
\]

In other words, \(P(n)\) asserts that no element of \(S\) is less than or equal to \(n\).

**Base case \(n=0\):** If \(0\in S\), then 0 is the least element of \(S\), contradicting the assumption. Therefore \(0\notin S\), and \(P(0)\) is true.

**Inductive step:** Assume \(P(n)\) is true. If \(n+1\in S\), then no element of \(S\) is less than or equal to \(n\), while \(n+1\in S\). Thus \(n+1\) would be the least element of \(S\), contradicting the assumption. Hence \(n+1\notin S\), and \(P(n+1)\) is true.

By induction, \(P(n)\) holds for all \(n\in\mathbb{N}\). But \(S\ne\varnothing\), so pick an element \(a\in S\). The statement \(P(a)\) says no element of \(S\) is less than or equal to \(a\), whereas \(a\in S\). Contradiction.

Therefore every nonempty subset of \(\mathbb{N}\) has a least element. \(\square\)

Both directions of proof show that the well-ordering principle and mathematical induction have the same strength in describing the structure of the natural numbers.

### 4.3. Connection to strong induction

Strong induction has a broader inductive hypothesis: to prove \(P(n)\), we are allowed to assume \(P(k)\) holds for all \(k<n\) in the domain under consideration.

The well-ordering principle directly explains this line of reasoning. If there is a counterexample, choose the least counterexample \(m\). Every case smaller than \(m\) is true; therefore, if the problem's conditions allow deducing \(P(m)\) from all smaller cases, we obtain a contradiction.

Consequently, when a problem of size \(n\) depends on multiple smaller sizes, strong induction or least counterexample is often a natural way to organize the proof.

## 5. The well-ordering principle and descent arguments

### 5.1. No infinite descent in the natural numbers

There does not exist an infinite strictly decreasing sequence of natural numbers:

\[
n_0>n_1>n_2>\cdots.
\]

Suppose such a sequence exists and consider the set:

\[
S=\{n_0,n_1,n_2,\ldots\}.
\]

The set \(S\) is nonempty, so by the well-ordering principle it has a least element \(m\). Since \(m\) appears at some position, say \(m=n_k\), the next element \(n_{k+1}<n_k=m\) also belongs to \(S\). This contradicts the minimality of \(m\).

Therefore, a process cannot continue strictly decreasing forever if every value belongs to \(\mathbb{N}\).

### 5.2. Proving algorithm termination using a decreasing quantity

In computer science, we often assign to each state of an algorithm a quantity called a **variant function** or **variant**:

\[
V:\text{state}\rightarrow\mathbb{N}.
\]

To prove a loop terminates, one can prove:

1. The initial value of \(V\) belongs to \(\mathbb{N}\).
2. On each iteration step, if the loop has not terminated then \(V\) strictly decreases.
3. No negative values or values outside \(\mathbb{N}\) occur during that process.

If the algorithm did not terminate, we would have an infinite sequence of values \(V_0>V_1>V_2>\cdots\), contradicting the well-ordering principle. Therefore, the algorithm must terminate.

For example, consider a loop subtracting 1 from a counter variable:

    remaining = n
    while remaining > 0:
        remaining -= 1

With precondition \(n\in\mathbb{N}\), choose:

\[
V=\text{remaining}.
\]

In each iteration, remaining is a positive natural number and decreases by exactly 1. When it equals 0, the loop condition is false. There cannot be infinitely many decreases in \(\mathbb{N}\), so the loop terminates after finitely many steps.

In actual programs, one must additionally prove that the update truly decreases the variant in every non-terminating state. Observing a decrease over a few test runs is not enough to prove it for all inputs.

### 5.3. Example: Euclidean algorithm

The Euclidean algorithm finds the greatest common divisor of two non-negative integers by division with remainder. For \(a\geq b>0\), we write:

\[
a=qb+r,\qquad 0\leq r<b.
\]

Then replace the pair \((a,b)\) with \((b,r)\). If \(r=0\), the algorithm stops; otherwise, continue with the new pair.

To prove the algorithm terminates, choose the variant to be the second number of the current pair. At each non-terminating step, the remainder \(r\) satisfies:

\[
0<r<b.
\]

Because \(r\) is a natural number and smaller than \(b\), the variant strictly decreases. By the well-ordering principle, there cannot be infinitely many such steps. Therefore the Euclidean algorithm terminates.

This argument proves termination. The correctness of the result \(\gcd(a,b)\) requires an additional separate proof about the invariance of common divisors when replacing \((a,b)\) with \((b,r)\).

## 6. Applications to existence proofs in arithmetic

### 6.1. Every integer greater than 1 has a prime divisor

We prove that for every integer \(n>1\), there exists a prime number \(p\) such that \(p\mid n\).

**Proof.** Fix \(n>1\) and consider the set:

\[
S=\{d\in\mathbb{N}\mid d>1\land d\mid n\}.
\]

The set \(S\) is nonempty because \(n\mid n\), so \(n\in S\). By the well-ordering principle, choose the least element \(d\in S\).

We prove \(d\) is prime. If \(d\) is not prime, since \(d>1\), there exist two integers \(a,b\) such that:

\[
d=ab,\qquad 1<a<d,\qquad 1<b<d.
\]

Since \(d\mid n\), there exists \(k\in\mathbb{Z}\) such that \(n=dk\). Substituting \(d=ab\):

\[
n=abk=a(bk).
\]

Therefore \(a\mid n\), and \(1<a<d\), so \(a\in S\) is smaller than \(d\). This contradicts \(d\) being the least element of \(S\).

Thus \(d\) must be prime and \(d\mid n\). \(\square\)

This proof is a classic example of forming a candidate set, proving the set is nonempty, and then picking the smallest candidate to rule out the possibility that it still has a simpler structure.

### 6.2. General form of minimal arguments

Many arithmetic proofs have a similar structure:

- Form the set of objects satisfying the condition to be studied.
- Use the well-ordering principle to choose an object of smallest size or value.
- Assume that object does not yet have the desired property.
- Decompose or transform it to create a smaller object that still belongs to the set.
- Contradict minimality.

What must be checked carefully is that the new object truly belongs to the original set. If the transformation step loses one of the set's defining conditions, the contradiction is invalid.

## 7. How to present a proof by least element

A proof using the well-ordering principle can usually be presented according to the template:

    Assume the statement to be proved is false.
    Let C be the set of all natural numbers that are counterexamples.
    Since there is a counterexample, C is nonempty.
    By the well-ordering principle, C has a least element m.
    By minimality, every natural number smaller than m is not a counterexample.
    Use the hypotheses and the smaller cases to deduce m is not a counterexample either.
    Contradiction with m belonging to C.
    Therefore the original statement is true.

Before concluding, check:

- Do the assumed counterexamples belong to \(\mathbb{N}\)?
- Is the set of counterexamples genuinely nonempty under the assumption?
- Was the least element chosen from that exact set?
- Do all smaller cases lie within the domain that the hypotheses allow using?
- Does the newly constructed object satisfy all conditions to belong to the counterexample set?

## 8. Common misconceptions

- **Forgetting the nonempty set condition:** the principle does not claim the empty set has a least element.
- **Confusing subsets of \(\mathbb{N}\) with subsets of \(\mathbb{Z}\):** the well-ordering principle does not apply directly to arbitrary sets of integers.
- **Confusing least element with minimal element:** in a partial order, a set may have multiple minimal elements without having a least element.
- **Choosing the wrong domain:** the candidate set must be a subset of natural numbers under the usual order.
- **Not proving the counterexample set is nonempty:** if there are no counterexamples then one cannot pick a least element in that line of argument; in that case the statement is already true.
- **Failing to produce a contradiction:** merely picking a least counterexample is not enough; one must use the hypotheses or problem structure to prove it cannot be a counterexample.
- **Using a decreasing quantity outside the natural numbers:** a positive real quantity can decrease infinitely without reaching 0, such as the sequence \(1,\frac12,\frac14,\ldots\). To use the well-ordering principle, the variant must belong to \(\mathbb{N}\).
- **Proving termination alone and concluding the algorithm is correct:** termination and result correctness are two properties that require separate arguments.

## 9. Self-check

1. State the well-ordering principle for natural numbers in words and in symbols.
2. Why does the empty set not have a least element?
3. Does the set \(\{5,8,11,14,\ldots\}\) have a least element? Why?
4. Why does the set \(\{q\in\mathbb{Q}\mid 0<q<1\}\) not have a least element?
5. In a proof by least counterexample, why is it necessary to prove the counterexample set is nonempty?
6. State the two hypotheses of mathematical induction and explain how to derive them from the well-ordering principle.
7. Why is a strictly decreasing positive real variant insufficient to prove a loop terminates?
8. In the proof that every integer greater than 1 has a prime divisor, why must the smallest chosen divisor \(d\) be prime?

**Suggested answers:**

1. Every nonempty subset of \(\mathbb{N}\) has an element less than or equal to every other element in the set.
2. Because the empty set contains no elements from which to choose a least element.
3. Yes, the least element is 5.
4. For every \(q\) in the set, \(q/2\) still belongs to the set and is smaller than \(q\), so there is no least element.
5. In order to apply the well-ordering principle and choose a least counterexample.
6. Base case and inductive step; if there is a counterexample then pick the least counterexample, and use the inductive step to create a contradiction.
7. Because an infinite decreasing sequence of positive reals can exist without reaching 0; the well-ordering principle applies to natural numbers.
8. If \(d\) were composite it would have a divisor \(a\) with \(1<a<d\), and \(a\) would also divide \(n\), contradicting the minimality of \(d\).

## 10. Connections to subsequent topics

The well-ordering principle provides a unified perspective on induction, least counterexamples, and descent arguments. Induction proves a property is maintained from the initial case; the well-ordering principle allows choosing the smallest false case to create a contradiction; and descent arguments prove a process cannot continue infinitely when the measure belongs to the natural numbers.

In computer science, these ideas appear when proving algorithm termination, analyzing recursive algorithms, establishing the existence of a smallest structure, and constructing invariants. When applying it, clearly identify the candidate set or variant, prove it belongs to \(\mathbb{N}\), and then use the well-ordering property explicitly.
