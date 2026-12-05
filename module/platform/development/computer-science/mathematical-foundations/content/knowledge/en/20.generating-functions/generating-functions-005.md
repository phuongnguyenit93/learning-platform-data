# Convolution and coefficients of products

Generating functions turn a sequence of numbers into an algebraic expression. When multiplying two generating functions, the coefficient of a power is not simply the product of the two coefficients at the same index. Instead, the coefficient at degree n is formed by summing all products of two coefficients whose indices sum to n. This rule is called **convolution**.

Convolution arises naturally because when combining two objects, the total size equals the sum of the sizes of each component. If the first component has size k and the second component has size n−k, that pair produces an object of total size n. Summing over all values of k counts all ways of splitting the size.

In the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, convolution connects sequences, power series multiplication, counting principles, and algorithm modeling. It helps turn generating function multiplication into a concrete coefficient formula, solve counting problems for composite structures, and analyze recurrences.

## Learning objectives

After this lesson, learners will be able to:

- Represent a sequence using an ordinary generating function.
- Multiply two power series and determine the coefficient of each degree.
- State the convolution formula \(c_n=\sum_{k=0}^{n}a_kb_{n-k}\).
- Explain the formula by grouping pairs of exponents whose sum equals n.
- Interpret convolution in counting problems of two components with a fixed total size.
- Compute the product of two polynomials or two simple generating functions.
- Use geometric generating functions to derive product coefficient formulas.
- Recognize the commutative, associative, and identity properties of convolution.
- Apply convolution to counting structures, analyzing recurrences, and computing sequences.

## 1. Ordinary generating functions

Given a sequence:

\[
a_0,a_1,a_2,\ldots
\]

The **ordinary generating function** (OGF) of the sequence is the power series:

\[
A(x)=\sum_{n=0}^{\infty}a_nx^n
=a_0+a_1x+a_2x^2+\cdots
\]

The coefficient \(a_n\) is attached to the power \(x^n\). The variable x marks the index or size being counted.

For example, the all-ones sequence:

\[
1,1,1,1,\ldots
\]

has the generating function:

\[
A(x)=1+x+x^2+x^3+\cdots
=\frac{1}{1-x}
\]

This equality is understood as a formal power series identity; if analytic convergence is considered, it holds when \(|x|<1\).

### 1.1. Generating functions of some familiar sequences

| Coefficient sequence | Generating function |
|---|---|
| \(1,0,0,\ldots\) | \(1\) |
| \(0,1,0,0,\ldots\) | \(x\) |
| \(1,1,1,\ldots\) | \(\dfrac{1}{1-x}\) |
| \(1,2,3,4,\ldots\) | \(\dfrac{1}{(1-x)^2}\) |
| \(1,0,1,0,1,\ldots\) | \(\dfrac{1}{1-x^2}\) |

In the table, the sequence \(1,2,3,\ldots\) starts from \(a_0=1\), i.e., \(a_n=n+1\). We have:

\[
\sum_{n=0}^{\infty}(n+1)x^n=\frac{1}{(1-x)^2}
\]

### 1.2. Formal power series

When working with generating functions, we usually view \(A(x)\) as a **formal power series**. We manipulate coefficients without needing to assign a specific numerical value to x or prove the series converges.

This fits counting problems: the coefficient \(a_n\) is the finite number of objects of size n, while operations on generating functions are ways of encoding operations on sequences.

For the product of two series, the coefficient at each degree depends on only finitely many pairs of coefficients. Therefore, the convolution formula remains well-defined even when the series have infinitely many terms.

### 1.3. Coefficient extraction notation

The notation:

\[
[x^n]A(x)
\]

is read as “the coefficient of \(x^n\) in A(x)”. If:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots
\]

then:

\[
[x^n]A(x)=a_n
\]

This notation is useful when one wants to state a coefficient formula directly without rewriting the entire series.

## 2. Multiplying two generating functions

Given two sequences:

\[
a_0,a_1,a_2,\ldots
\qquad\text{and}\qquad
b_0,b_1,b_2,\ldots
\]

with two generating functions:

\[
A(x)=\sum_{i=0}^{\infty}a_ix^i,\qquad
B(x)=\sum_{j=0}^{\infty}b_jx^j
\]

Their product is:

\[
A(x)B(x)
=\left(\sum_{i=0}^{\infty}a_ix^i\right)
\left(\sum_{j=0}^{\infty}b_jx^j\right)
\]

When expanded, each product of a term from A and a term from B has the form:

\[
(a_ix^i)(b_jx^j)=a_ib_jx^{i+j}
\]

To extract the coefficient of \(x^n\), we only keep index pairs satisfying:

\[
i+j=n
\]

With i, j non-negative integers, those pairs are:

\[
(0,n),(1,n-1),\ldots,(n,0)
\]

Therefore the coefficient of \(x^n\) in the product equals:

\[
a_0b_n+a_1b_{n-1}+\cdots+a_nb_0
\]

## 3. The convolution formula

Set:

\[
C(x)=A(x)B(x)=\sum_{n=0}^{\infty}c_nx^n
\]

Then:

\[
\boxed{c_n=\sum_{k=0}^{n}a_kb_{n-k}}
\]

This is the **convolution formula** of the two sequences a and b. We also write:

\[
c_n=(a*b)_n
\]

where the symbol * denotes the convolution operation.

Each term \(a_kb_{n-k}\) corresponds to one way of splitting the total index n into two parts:

\[
n=k+(n-k)
\]

The coefficient \(a_k\) contributes to the first part of size k; the coefficient \(b_{n-k}\) contributes to the second part of size n−k. Summing over all k examines all ways of splitting.

### 3.1. Proof of the formula by expansion

We expand the product:

\[
A(x)B(x)=
\sum_{i=0}^{\infty}\sum_{j=0}^{\infty}
a_ib_jx^{i+j}
\]

Group terms by the same exponent n. For a fixed n, the pairs (i,j) contributing to the \(x^n\) coefficient must satisfy \(i+j=n\). Substituting \(j=n-i\), we obtain:

\[
[x^n]A(x)B(x)
=\sum_{i=0}^{n}a_ib_{n-i}
\]

Since \(C(x)=\sum_{n\geq0}c_nx^n\), the coefficient of \(x^n\) is precisely \(c_n\). Hence:

\[
c_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

The proof uses only coefficient multiplications and additions. For each degree n, the sum has n+1 terms and is therefore always finite.

### 3.2. Example of the first few coefficients

With:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots
\]

\[
B(x)=b_0+b_1x+b_2x^2+\cdots
\]

we have:

\[
\begin{aligned}
c_0&=a_0b_0\\
c_1&=a_0b_1+a_1b_0\\
c_2&=a_0b_2+a_1b_1+a_2b_0\\
c_3&=a_0b_3+a_1b_2+a_2b_1+a_3b_0
\end{aligned}
\]

Each line shows that the indices of the two coefficients in each product always add up to the index of the resulting coefficient.

### 3.3. The product coefficient is a sum, not a same-index product

One must not confuse:

\[
c_n\ne a_nb_n
\]

in the general case. The correct formula is the sum of all products \(a_kb_{n-k}\). For instance:

\[
c_2=a_0b_2+a_1b_1+a_2b_0
\]

The same-index product \(a_2b_2\) has degree \(x^4\), not \(x^2\), because exponents are added when multiplying two powers.

## 4. Example of multiplying two polynomials

Consider:

\[
A(x)=1+2x+3x^2
\]

and:

\[
B(x)=2+x+4x^2
\]

We compute the coefficients of the product \(C(x)=A(x)B(x)\) using the convolution formula.

Degree-0 coefficient:

\[
c_0=a_0b_0=1\cdot2=2
\]

Degree-1 coefficient:

\[
c_1=a_0b_1+a_1b_0
=1\cdot1+2\cdot2=5
\]

Degree-2 coefficient:

\[
c_2=a_0b_2+a_1b_1+a_2b_0
=1\cdot4+2\cdot1+3\cdot2=12
\]

Degree-3 coefficient:

\[
c_3=a_1b_2+a_2b_1
=2\cdot4+3\cdot1=11
\]

Degree-4 coefficient:

\[
c_4=a_2b_2=3\cdot4=12
\]

Thus:

\[
\boxed{C(x)=2+5x+12x^2+11x^3+12x^4}
\]

We can verify by direct expansion:

\[
\begin{aligned}
C(x)
&=(1+2x+3x^2)(2+x+4x^2)\\
&=2+x+4x^2+4x+2x^2+8x^3\\
&\quad+6x^2+3x^3+12x^4\\
&=2+5x+12x^2+11x^3+12x^4
\end{aligned}
\]

Both methods give the same result.

### 4.1. Computing one coefficient without needing the whole product

If only the degree-3 coefficient is needed, we do not need to expand every degree. We only need to find index pairs:

\[
(i,j)\in\{(1,2),(2,1)\}
\]

because the two polynomials have no nonzero coefficients at degrees greater than 2. Then:

\[
c_3=a_1b_2+a_2b_1=11
\]

This is an advantage of the convolution formula: we can compute a single target coefficient directly.

## 5. Convolution example of two infinite sequences

Consider two sequences both equal to 1:

\[
a_n=1,\qquad b_n=1\quad(n\geq0)
\]

The generating function of each sequence is:

\[
A(x)=B(x)=1+x+x^2+\cdots=\frac{1}{1-x}
\]

Their product:

\[
C(x)=A(x)B(x)=\frac{1}{(1-x)^2}
\]

By the convolution formula:

\[
c_n=\sum_{k=0}^{n}1\cdot1
=n+1
\]

Therefore:

\[
\frac{1}{(1-x)^2}
=1+2x+3x^2+4x^3+\cdots
\]

The degree-n coefficient is n+1.

### 5.1. Example with the natural numbers starting from 0

Consider:

\[
a_n=n,\qquad b_n=1
\]

The generating function of sequence a is:

\[
A(x)=x+2x^2+3x^3+\cdots
=\frac{x}{(1-x)^2}
\]

The generating function of sequence b is:

\[
B(x)=\frac{1}{1-x}
\]

Product:

\[
C(x)=\frac{x}{(1-x)^3}
\]

Degree-n coefficient by convolution:

\[
c_n=\sum_{k=0}^{n}k\cdot1
=\frac{n(n+1)}2
\]

Therefore:

\[
\frac{x}{(1-x)^3}
=\sum_{n=0}^{\infty}\frac{n(n+1)}2x^n
\]

Note \(c_0=0\), matching the empty sum formula \(0+0+\cdots+0\) at n = 0.

### 5.2. Product of geometric generating functions

For a positive integer r, we have:

\[
\left(\frac{1}{1-x}\right)^r
=\sum_{n=0}^{\infty}
\binom{n+r-1}{r-1}x^n
\]

Meaning: the product of r copies of the all-ones sequence has degree-n coefficient equal to the number of r-tuples of non-negative integers summing to n. By the method of “distributing n identical objects into r groups”, the number of tuples is:

\[
\binom{n+r-1}{r-1}
\]

Example with r = 3:

\[
\frac{1}{(1-x)^3}
=\sum_{n=0}^{\infty}\binom{n+2}{2}x^n
\]

The first coefficients are:

\[
1,3,6,10,15,\ldots
\]

We can also obtain this sequence by convolving \((1,1,1,\ldots)\) with the sequence \((1,2,3,\ldots)\).

## 6. Combinatorial interpretation of convolution

Suppose \(a_k\) is the number of structures of type A of size k, and \(b_j\) is the number of structures of type B of size j. We form a new object by pairing a structure A with a structure B, and the size of the combined object equals the sum of the sizes of the two components.

To count combined objects of size n:

1. Choose size k for component A.
2. Component B must have size n−k.
3. There are \(a_k\) ways to choose A and \(b_{n-k}\) ways to choose B.
4. For that size pair there are \(a_kb_{n-k}\) ways to pair if the two choices are independent.
5. Sum over all k from 0 to n.

Result:

\[
c_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

### 6.1. Example: concatenating two string segments

Suppose there are \(a_k\) ways to form a first segment of length k and \(b_j\) ways to form a second segment of length j. A complete string of length n is formed by concatenating the two segments in exact order.

If each complete string has a unique split point between the first and second segments, the number of strings of length n is:

\[
\sum_{k=0}^{n}a_kb_{n-k}
\]

The uniqueness condition of the split point is very important. If the same string can be represented by multiple splits yet the problem counts it as only one result, the sum above may overcount. In string concatenation models with fixed position boundaries or labeled components, the split point is usually uniquely determined.

### 6.2. Example: allocating total size to two components

Suppose component A has exactly one pattern at every size k, and component B also has exactly one pattern at every size j. Then \(a_k=b_j=1\).

For total size n, we have n+1 ways to split:

\[
(0,n),(1,n-1),\ldots,(n,0)
\]

Therefore:

\[
c_n=\sum_{k=0}^{n}1=n+1
\]

Each term in the sum corresponds to one size of component A.

### 6.3. When combining more than two components

If combining three components with counting sequences a, b, and e, we can multiply two generating functions first:

\[
D(x)=A(x)B(x)E(x)
\]

The degree-n coefficient is:

\[
d_n=\sum_{i=0}^{n}\sum_{j=0}^{n-i}
a_i b_j e_{n-i-j}
\]

We choose size i for the first component, j for the second component, and the remaining \(n-i-j\) for the third component.

Thanks to the associativity of multiplication, one can compute \((A B)E\) or \(A(B E)\); both ways yield the same coefficient sequence.

## 7. Properties of convolution

For sequences indexed from 0 and the convolution:

\[
(a*b)_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

we have algebraic properties corresponding to generating function multiplication.

### 7.1. Commutativity

We have:

\[
(a*b)_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

Change variable \(j=n-k\):

\[
(a*b)_n=\sum_{j=0}^{n}a_{n-j}b_j
=\sum_{j=0}^{n}b_ja_{n-j}
=(b*a)_n
\]

Therefore:

\[
\boxed{a*b=b*a}
\]

This also follows from \(A(x)B(x)=B(x)A(x)\).

### 7.2. Associativity

For three sequences a, b, d:

\[
((a*b)*d)_n
=\sum_{r=0}^{n}\left(
\sum_{k=0}^{r}a_kb_{r-k}
\right)d_{n-r}
\]

Setting \(j=r-k\), we can rewrite this as a sum over all non-negative index tuples satisfying \(k+j+\ell=n\):

\[
((a*b)*d)_n
=\sum_{\substack{k,j,\ell\geq0\\k+j+\ell=n}}
a_kb_jd_\ell
\]

If we group b and d first, we also obtain the exact same sum:

\[
(a*(b*d))_n
=\sum_{\substack{k,j,\ell\geq0\\k+j+\ell=n}}
a_kb_jd_\ell
\]

Thus:

\[
\boxed{(a*b)*d=a*(b*d)}
\]

Associativity allows combining multiple components in any convenient order of calculation.

### 7.3. Identity element

Consider the sequence:

\[
\delta=(1,0,0,0,\ldots)
\]

Its generating function is 1. Convolution with a:

\[
(\delta*a)_n
=\sum_{k=0}^{n}\delta_k a_{n-k}
=a_n
\]

because only index k = 0 gives a nonzero term. Therefore:

\[
\boxed{\delta*a=a*\delta=a}
\]

The sequence \(\delta\) is the identity element of convolution.

### 7.4. Zero element

The all-zeros sequence:

\[
0=(0,0,0,\ldots)
\]

convolved with any sequence equals the zero sequence:

\[
0*a=a*0=0
\]

### 7.5. Distributivity

Convolution distributes over sequence addition:

\[
a*(b+d)=a*b+a*d
\]

This corresponds to the distributivity of generating function multiplication:

\[
A(x)(B(x)+D(x))=A(x)B(x)+A(x)D(x)
\]

These properties allow manipulating coefficient sequences using familiar algebraic rules.

## 8. Multiplying by some special generating functions

Some generating functions with simple forms produce easily recognizable transformations on the coefficient sequence.

### 8.1. Multiplying by \(1+x\)

Given:

\[
B(x)=1+x
\]

The coefficients of B are \(b_0=b_1=1\), while all other coefficients are 0. If:

\[
C(x)=A(x)(1+x)
\]

then:

\[
c_n=a_n+a_{n-1}
\]

with the convention \(a_{-1}=0\). Multiplying by \(1+x\) creates the sum of two consecutive coefficients.

For example, if a is the all-ones sequence:

\[
A(x)=1+x+x^2+\cdots
\]

then:

\[
C(x)=1+2x+2x^2+2x^3+\cdots
\]

The degree-0 coefficient is 1; from degree 1 onward each coefficient equals 2.

### 8.2. Multiplying by \(x^m\): index shifting

If:

\[
C(x)=x^mA(x)
\]

then:

\[
C(x)=a_0x^m+a_1x^{m+1}+a_2x^{m+2}+\cdots
\]

The resulting sequence has m leading zero coefficients, followed by sequence a:

\[
c_n=
\begin{cases}
0,&n<m,\\
a_{n-m},&n\geq m.
\end{cases}
\]

Multiplying by \(x^m\) represents adding a part of fixed size m.

### 8.3. Multiplying by \(\frac{1}{1-x}\): prefix sums

Given:

\[
B(x)=1+x+x^2+\cdots=\frac{1}{1-x}
\]

When \(C(x)=A(x)B(x)\), we have:

\[
c_n=\sum_{k=0}^{n}a_k
\]

Each new coefficient is the sum of all coefficients a from index 0 to n. This is the prefix-sum sequence.

For example, if \(a_n=n\), then:

\[
c_n=0+1+2+\cdots+n=\frac{n(n+1)}2
\]

Therefore:

\[
\frac{x}{(1-x)^2}\cdot\frac{1}{1-x}
=\frac{x}{(1-x)^3}
\]

### 8.4. Multiplying by a finite polynomial

If:

\[
P(x)=p_0+p_1x+\cdots+p_mx^m
\]

then:

\[
[x^n]A(x)P(x)
=\sum_{k=0}^{\min(n,m)}p_k a_{n-k}
\]

At most m+1 coefficients of P participate in each resulting coefficient. Therefore, multiplying an infinite series by a finite polynomial corresponds to a finite linear combination of neighboring coefficients.

## 9. Convolution and recurrences

Generating functions are commonly used to turn a recurrence into an algebraic equation. Multiplication by a polynomial produces sums with index-shifted coefficients.

### 9.1. Multiplying by \(1-x-x^2\)

Given:

\[
F(x)=\sum_{n=0}^{\infty}f_nx^n
\]

Consider:

\[
G(x)=(1-x-x^2)F(x)
\]

The degree-n coefficient is:

\[
g_n=f_n-f_{n-1}-f_{n-2}
\]

with the convention \(f_{-1}=f_{-2}=0\).

If sequence f satisfies:

\[
f_n=f_{n-1}+f_{n-2}\quad(n\geq2)
\]

then coefficients \(g_n\) equal 0 for \(n\geq2\). The first coefficients are determined from \(f_0,f_1\). Thus multiplying by \(1-x-x^2\) turns most of the coefficient sequence into 0 and creates a finite expression.

This is the algebraic mechanism behind deriving rational generating functions for many sequences satisfying linear recurrences.

### 9.2. Fibonacci sequence example

Convention:

\[
F_0=0,\quad F_1=1,\quad
F_n=F_{n-1}+F_{n-2}\quad(n\geq2)
\]

Set:

\[
F(x)=\sum_{n=0}^{\infty}F_nx^n
\]

Multiply by \(1-x-x^2\). By the recurrence, coefficients from degree 2 onward cancel. The first two coefficients give:

\[
(1-x-x^2)F(x)=x
\]

Therefore:

\[
\boxed{F(x)=\frac{x}{1-x-x^2}}
\]

Here, multiplying by the polynomial \(1-x-x^2\) is equivalent to taking the linear combination \(F_n-F_{n-1}-F_{n-2}\) of the coefficients. This is a direct application of the coefficient rule in products.

## 10. Computing convolution algorithmically

If only coefficients from degree 0 to N are needed, we can compute them directly by the formula:

\[
c_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

### 10.1. Pseudocode

~~~text
convolution(a, b, N):
    c = array of zeros with N + 1 elements

    for n = 0 to N:
        for k = 0 to n:
            c[n] = c[n] + a[k] * b[n - k]

    return c
~~~

The pseudocode assumes both sequences have enough coefficients to access; if the sequences are finite, out-of-range indices are treated as 0 coefficients. The inner loop can be bounded by the actual lengths of the two sequences to avoid out-of-bounds array access.

### 10.2. Complexity

To compute coefficients \(c_0,\ldots,c_N\), the number of multiplications in the loops is:

\[
1+2+\cdots+(N+1)
=\frac{(N+1)(N+2)}2
\]

Therefore, direct convolution requires \(O(N^2)\) arithmetic operations.

If two finite sequences have lengths L and M respectively and the entire product is needed, the number of coefficient pairs that can be formed is \(LM\), so the time is \(O(LM)\). The maximum result length is \(L+M-1\).

### 10.3. Computing an individual coefficient

If only \(c_n\) is needed, we only perform n+1 multiplications:

\[
c_n=a_0b_n+a_1b_{n-1}+\cdots+a_nb_0
\]

Thus the direct cost is \(O(n)\), without needing to compute coefficients from 0 to n−1.

### 10.4. When sequences are very long

For long and dense sequences, one can use the fast Fourier transform (FFT) or an appropriate number-theoretic transform to compute convolution faster than direct multiplication. The idea is to turn series multiplication into pointwise multiplication in the transform domain, then transform back.

In exact integer implementations, one must choose a method and arithmetic domain that guarantee not corrupting coefficients due to rounding errors or integer overflow. For small and medium problems, the direct convolution formula is usually easy to implement, verify, and fast enough.

## 11. Ordinary generating functions and exponential generating functions

In this lesson, convolution is defined for **ordinary generating functions**:

\[
A(x)=\sum_{n\geq0}a_nx^n,\qquad
B(x)=\sum_{n\geq0}b_nx^n
\]

When multiplying two OGFs, the coefficient is:

\[
c_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

For **exponential generating functions** (EGF), the coefficient convention includes a factorial:

\[
\widehat A(x)=\sum_{n\geq0}a_n\frac{x^n}{n!},
\qquad
\widehat B(x)=\sum_{n\geq0}b_n\frac{x^n}{n!}
\]

If:

\[
\widehat C(x)=\widehat A(x)\widehat B(x)
=\sum_{n\geq0}c_n\frac{x^n}{n!}
\]

then the coefficient formula is:

\[
\boxed{c_n=\sum_{k=0}^{n}
\binom{n}{k}a_kb_{n-k}}
\]

The binomial coefficient appears because:

\[
\frac{x^k}{k!}\frac{x^{n-k}}{(n-k)!}
=\binom nk\frac{x^n}{n!}
\]

Therefore one must not mix OGF and EGF formulas. OGFs are suitable for composite structures with size splits across unlabeled classes; EGFs are usually suitable for labeled structures, where labels need to be chosen for each component.

## 12. Common mistakes

**Multiplying coefficients of the same index.** The degree-n coefficient of a product is the sum \(a_kb_{n-k}\), not \(a_nb_n\). When multiplying powers, exponents are added.

**Missing an index split.** The sum must run from k = 0 to k = n, including both endpoints.

**Using wrong indices.** For coefficient \(c_n\), the second coefficient in each product is \(b_{n-k}\), not \(b_{n+k}\).

**Forgetting the convention for negative-index coefficients.** When using index-shifting or recurrence formulas, one must define negative-index coefficients as 0 if a unified formula is desired.

**Confusing OGF with EGF.** OGF uses \(a_nx^n\); EGF uses \(a_nx^n/n!\). The EGF product has a binomial coefficient in the combinatorial formula.

**Treating infinite series as finite polynomials.** Each product coefficient is still a finite sum, but the whole series can have infinitely many coefficients.

**Ignoring pairing conditions in combinatorial interpretation.** The product \(a_kb_{n-k}\) assumes every pair of structures on both sides can be combined and forms a valid result; if compatibility constraints exist, valid pairs must be counted.

**Overcounting due to non-unique split points.** If an object has multiple ways to split into two components yet is counted only once, the model must be adjusted or a unique split point specified.

**Using direct convolution for long sequences without considering cost.** Computing N coefficients directly takes \(O(N^2)\) operations; for large data, faster algorithms may be needed.

**Forgetting to check the first coefficient.** The degree-0 coefficient is always \(c_0=a_0b_0\). This is a quick check to detect index errors.

## 13. Workflow for finding product coefficients

When needing to compute a coefficient or interpret a generating function product, follow these steps:

1. **Write both generating functions clearly.** Identify coefficient sequences a and b, along with the convention of starting from index 0 or 1.
2. **Identify the type of generating function.** Check whether it is OGF or EGF to choose the right formula.
3. **Identify the target degree.** Let n be the exponent of x in the coefficient to be found.
4. **List the index pairs.** For OGF, consider all pairs \(k,n-k\) from k = 0 to n.
5. **Multiply the number of ways for each split.** Compute \(a_kb_{n-k}\) if choices can be combined freely.
6. **Sum the cases.** The sum of products is the coefficient \(c_n\).
7. **Check combinatorial conditions.** Ensure every result is counted exactly once and no forbidden pairs are included.
8. **Verify independently.** For short polynomials, expand directly; for the initial coefficient, check \(c_0=a_0b_0\).

## 14. Self-check exercises

### Exercise 1: Write the coefficient formula

Given \(A(x)=\sum_{n\geq0}a_nx^n\) and \(B(x)=\sum_{n\geq0}b_nx^n\). Write the degree-4 coefficient of \(A(x)B(x)\).

**Answer:**

\[
c_4=a_0b_4+a_1b_3+a_2b_2+a_3b_1+a_4b_0
\]

### Exercise 2: Product of two polynomials

Compute:

\[
(1+2x)(3+4x+5x^2)
\]

**Answer:**

\[
3+(4+6)x+(5+8)x^2+10x^3
=3+10x+13x^2+10x^3
\]

### Exercise 3: Two all-ones sequences

If \(a_n=b_n=1\) for all \(n\geq0\), find \(c_n\) in the convolution.

**Answer:**

\[
c_n=\sum_{k=0}^{n}1=n+1
\]

### Exercise 4: One linear sequence and one constant sequence

Given \(a_n=n\), \(b_n=1\). Compute the convolution coefficient \(c_n\).

**Answer:**

\[
c_n=\sum_{k=0}^{n}k=\frac{n(n+1)}2
\]

### Exercise 5: Multiplying by \(1+x\)

If \(C(x)=A(x)(1+x)\), express \(c_n\) in terms of a.

**Answer:** With the convention \(a_{-1}=0\):

\[
c_n=a_n+a_{n-1}
\]

### Exercise 6: Multiplying by the geometric generating function

If \(C(x)=A(x)/(1-x)\), express \(c_n\) in terms of the coefficients a.

**Answer:**

\[
c_n=a_0+a_1+\cdots+a_n
=\sum_{k=0}^{n}a_k
\]

### Exercise 7: Combinatorial interpretation

There are \(a_k\) ways to form a first component of size k and \(b_{n-k}\) ways to form a second component of size n−k. If combined freely and the split point is unique, how many objects of size n are there?

**Answer:**

\[
c_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

### Exercise 8: Exponential generating functions

If multiplying two EGFs with coefficients a and b respectively, what is the resulting coefficient formula?

**Answer:**

\[
c_n=\sum_{k=0}^{n}\binom nk a_kb_{n-k}
\]

### Exercise 9: Compute a specific coefficient

Given \(A(x)=1+2x+3x^2\), \(B(x)=2+x+4x^2\). Find the degree-3 coefficient of the product.

**Answer:**

\[
c_3=a_1b_2+a_2b_1
=2\cdot4+3\cdot1=11
\]

### Exercise 10: Counting triples

How many triples of non-negative integers \((i,j,k)\) satisfy \(i+j+k=5\)?

**Answer:** The degree-5 coefficient in \((1-x)^{-3}\):

\[
\binom{5+3-1}{3-1}
=\binom72=21
\]

## Conclusion

When multiplying two ordinary generating functions, the degree-n coefficient of the product is the convolution \(c_n=\sum_{k=0}^{n}a_kb_{n-k}\). The formula arises by multiplying pairs of terms and grouping products whose exponents sum to n. Combinatorially, each product counts ways to choose two components of sizes k and n−k; summing over all k counts all ways to split the size. Convolution has commutative, associative, distributive, and identity properties; it also helps describe index shifting, prefix sums, and recurrence transformations. When working with it, one must distinguish OGF from EGF, keep indices accurate, and check pairing conditions so coefficients are counted accurately.
