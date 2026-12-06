# Adding and multiplying generating functions to combine counts

In combinatorics, a problem is often built from smaller choices. An object can be created in one of several mutually exclusive cases, or assembled from several independent components. **Adding generating functions** describes choosing from one of the object groups; **multiplying generating functions** describes combining components so that the total size equals the sum of the sizes of each part.

These two operations turn counting problem decompositions into algebraic manipulations on power series. They are especially useful when counting subsets, character strings, ways of distributing objects, non-negative integer solutions of equations, and structures assembled from multiple parts.

## 1. Ordinary generating functions

Given a sequence of numbers \(a_0,a_1,a_2,\ldots\). The **ordinary generating function** (abbreviated OGF) of the sequence is the formal power series:

\[
A(x)=\sum_{n=0}^{\infty}a_nx^n
=a_0+a_1x+a_2x^2+\cdots.
\]

The coefficient \(a_n\) is placed next to \(x^n\). In combinatorial problems, \(a_n\) is usually understood as the number of objects of size \(n\). The variable \(x\) marks the size:

- \(x^0\): objects of size 0.
- \(x^1\): objects of size 1.
- \(x^2\): objects of size 2.
- In general, \(a_nx^n\) represents \(a_n\) objects of size \(n\).

For example, if there is 1 way to form an object of size 0, 3 ways to form an object of size 1, and 2 ways to form an object of size 2, the generating function begins:

\[
A(x)=1+3x+2x^2+\cdots.
\]

In combinatorics, we usually work with formal power series. In that setting, there is no need to assume \(x\) is a real number or that the series converges; we compare and transform coefficients power by power.

## 2. Adding generating functions

Given two sequences \(a_n\) and \(b_n\), with generating functions:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n.
\]

When adding two generating functions:

\[
\begin{aligned}
A(x)+B(x)
&=(a_0+b_0)+(a_1+b_1)x\\
&\quad +(a_2+b_2)x^2+\cdots\\
&=\sum_{n\ge0}(a_n+b_n)x^n.
\end{aligned}
\]

Therefore, the coefficient of \(x^n\) in \(A(x)+B(x)\) is \(a_n+b_n\).

### 2.1. Combinatorial meaning: choosing one of two cases

Suppose:

- There are \(a_n\) objects of type A of size \(n\).
- There are \(b_n\) objects of type B of size \(n\).
- The two types are distinct, with no object counted in both types.

When choosing an object of type A or type B, the number of objects of size \(n\) is:

\[
a_n+b_n.
\]

Hence the generating function of the disjoint union of the two object classes is:

\[
\boxed{C(x)=A(x)+B(x)}.
\]

Addition corresponds to a **disjoint union**: each object is determined to belong to exactly one of the cases.

### 2.2. Example: non-empty binary strings

Consider binary strings of length \(n\). For \(n\ge1\), divide them into two classes:

- Strings ending in 0.
- Strings ending in 1.

The two classes do not overlap and each class has \(2^{n-1}\) strings, because the first \(n-1\) positions can be chosen freely.

The generating function of each class, counted from length 1, is:

\[
A(x)=B(x)=\sum_{n\ge1}2^{n-1}x^n
=\frac{x}{1-2x}.
\]

The generating function of all non-empty binary strings:

\[
\begin{aligned}
C(x)&=A(x)+B(x)\\
&=\frac{x}{1-2x}+\frac{x}{1-2x}\\
&=\frac{2x}{1-2x}.
\end{aligned}
\]

If the empty string is included, we add 1:

\[
1+C(x)=1+\frac{2x}{1-2x}
=\frac1{1-2x}.
\]

Expanding:

\[
\frac1{1-2x}=1+2x+4x^2+8x^3+\cdots,
\]

which agrees with having \(2^n\) binary strings of length \(n\), including one empty string when \(n=0\).

## 3. When can't we add directly?

Addition counts accurately when the cases are disjoint or when we have tagged the type to distinguish them. If an object can belong to both classes simultaneously, adding \(a_n+b_n\) will count the overlapping objects twice.

If two classes \(A_n,B_n\) overlap, the number of elements in the union is:

\[
|A_n\cup B_n|
=|A_n|+|B_n|-|A_n\cap B_n|.
\]

At the generating function level, if \(I(x)\) is the generating function of the intersection, we have:

\[
\boxed{C(x)=A(x)+B(x)-I(x)}.
\]

For example, when counting integers from 1 to 20 divisible by 2 or divisible by 3:

- There are 10 numbers divisible by 2.
- There are 6 numbers divisible by 3.
- There are 3 numbers divisible by both 2 and 3.

Therefore the number of numbers divisible by 2 or 3 is \(10+6-3=13\), not 16.

In generating function problems, before using addition, check whether the object classes are truly disjoint.

## 4. Multiplying two generating functions

Given:

\[
A(x)=\sum_{i\ge0}a_ix^i,\qquad
B(x)=\sum_{j\ge0}b_jx^j.
\]

Multiplying the two series:

\[
A(x)B(x)
=\left(\sum_{i\ge0}a_ix^i\right)
\left(\sum_{j\ge0}b_jx^j\right).
\]

To form the power \(x^n\), we must choose two exponents \(i,j\) such that:

\[
i+j=n.
\]

Therefore:

\[
\begin{aligned}
A(x)B(x)
&=\sum_{n\ge0}
\left(\sum_{i=0}^{n}a_i b_{n-i}\right)x^n.
\end{aligned}
\]

Thus the coefficient of \(x^n\) in the product is:

\[
\boxed{c_n=\sum_{i=0}^{n}a_i b_{n-i}}.
\]

This calculation is called the **convolution** of the two coefficient sequences.

## 5. Combinatorial meaning of multiplication

Suppose an object is formed from an ordered pair \((u,v)\), where:

- \(u\) belongs to class A, having size \(i\).
- \(v\) belongs to class B, having size \(j\).
- The size of the pair is \(i+j\).

There are \(a_i\) ways to choose \(u\) and \(b_j\) ways to choose \(v\), so there are:

\[
a_i b_j
\]

such pairs. For the total size to equal \(n\), sum over all ways of splitting \(n=i+j\):

\[
c_n=\sum_{i=0}^{n}a_i b_{n-i}.
\]

Therefore:

\[
\boxed{C(x)=A(x)B(x)}
\]

is the generating function of the class of pairs of independent components with additive sizes.

Important point: multiplication here counts **ordered pairs**. If swapping the two components produces the same object, separate modeling is needed to avoid overcounting.

### 5.1. Small example of convolution

Given:

\[
A(x)=1+2x+x^2,\qquad B(x)=1+x.
\]

Multiplying:

\[
\begin{aligned}
C(x)&=(1+2x+x^2)(1+x)\\
&=1+3x+3x^2+x^3.
\end{aligned}
\]

The coefficients can be understood by size:

| Size \(n\) | Splits \(i+j=n\) | Coefficient \(c_n\) |
|---:|---|---:|
| 0 | \(1\cdot1\) | 1 |
| 1 | \(2\cdot1+1\cdot1\) | 3 |
| 2 | \(1\cdot1+2\cdot1\) | 3 |
| 3 | \(1\cdot1\) | 1 |

The coefficient \(3\) at \(x^2\) consists of one way to choose component A of size 2 and B of size 0, plus two ways to choose A of size 1 and B of size 1.

## 6. Combining multiple components

If an object consists of three independent components, having generating functions \(A(x),B(x),C(x)\) respectively, the generating function of the combined object is:

\[
D(x)=A(x)B(x)C(x).
\]

Multiplication is associative:

\[
(A(x)B(x))C(x)=A(x)(B(x)C(x)).
\]

Therefore, we can combine components pairwise without changing the result.

If a structure has \(m\) independent components and each component has generating function \(A_i(x)\), the overall generating function is:

\[
\boxed{A_1(x)A_2(x)\cdots A_m(x)}.
\]

If all components have the same generating function \(A(x)\), the product becomes \(A(x)^m\).

## 7. Example: counting subsets of a finite set

Given the set \(U=\{u_1,u_2,\ldots,u_m\}\). For each element \(u_i\), when building a subset, there are two choices:

- Do not choose \(u_i\), contributing size 0, having generating function \(1\).
- Choose \(u_i\), contributing size 1, having generating function \(x\).

The generating function of the choice for one element is:

\[
1+x.
\]

The elements are considered independently, so the generating function of all subsets is:

\[
\boxed{(1+x)^m}.
\]

By Newton's binomial expansion:

\[
(1+x)^m=\sum_{k=0}^{m}\binom mkx^k.
\]

The coefficient of \(x^k\) is \(\binom mk\), equal to the number of subsets with \(k\) elements. Substituting \(x=1\), the total number of subsets is:

\[
2^m.
\]

### 7.1. Example with three elements

With \(U=\{a,b,c\}\):

\[
(1+x)^3=1+3x+3x^2+x^3.
\]

There are:

- 1 subset of size 0.
- 3 subsets of size 1.
- 3 subsets of size 2.
- 1 subset of size 3.

In total \(1+3+3+1=8\) subsets.

## 8. Example: choosing quantities of objects from multiple types

Suppose there are two types of objects:

- Type A has size 1 and can be chosen in unlimited quantity.
- Type B has size 2 and can be chosen in unlimited quantity.

The number of ways to choose \(i\) objects of type A has generating function:

\[
1+x+x^2+\cdots=\frac1{1-x}.
\]

The number of ways to choose \(j\) objects of type B, each contributing size 2, has generating function:

\[
1+x^2+x^4+\cdots=\frac1{1-x^2}.
\]

The two choices are independent, so the total generating function is:

\[
\boxed{F(x)=\frac1{(1-x)(1-x^2)}}.
\]

The coefficient of \(x^n\) counts the number of non-negative integer solutions of:

\[
a+2b=n.
\]

For example, with \(n=4\), the solutions are:

\[
(a,b)=(4,0),(2,1),(0,2).
\]

Therefore the coefficient of \(x^4\) equals 3.

## 9. Example: sum of elements of size 1 or 2

Consider ordered sequences consisting of elements, each of size 1 or 2. The size of the whole sequence is the sum of the sizes of its elements.

The generating function of one element is:

\[
P(x)=x+x^2.
\]

A sequence can consist of 0, 1, 2, ... elements. Therefore the generating function of all sequences is:

\[
\begin{aligned}
F(x)&=1+P(x)+P(x)^2+P(x)^3+\cdots\\
&=\frac1{1-P(x)}\\
&=\boxed{\frac1{1-x-x^2}}.
\end{aligned}
\]

Let \(f_n\) be the number of sequences with total size \(n\). From:

\[
(1-x-x^2)F(x)=1
\]

we deduce:

\[
f_0=1,\quad f_1=1,\quad
f_n=f_{n-1}+f_{n-2}\quad(n\ge2).
\]

This is the Fibonacci recurrence. Example:

| \(n\) | Partitions into 1 and 2 | \(f_n\) |
|---:|---|---:|
| 0 | Empty sequence | 1 |
| 1 | 1 | 1 |
| 2 | 1+1; 2 | 2 |
| 3 | 1+1+1; 1+2; 2+1 | 3 |
| 4 | 1+1+1+1; 1+1+2; 1+2+1; 2+1+1; 2+2 | 5 |

The order of elements is preserved. For instance, \(1+2\) and \(2+1\) are two different sequences.

## 10. Addition and multiplication in a combinatorial model

A composite structure is often described by two operations:

- **Choosing a branch:** the object belongs to type A or type B. If the two types are disjoint, add generating functions \(A(x)+B(x)\).
- **Combining components:** the object consists of component A and component B. If sizes are additive and choices are independent, multiply generating functions \(A(x)B(x)\).

For example, a code consists of:

1. A prefix of type A or type B.
2. Followed by a suffix from class C.

If the prefix has generating function \(A(x)+B(x)\), and the suffix has generating function \(C(x)\), the generating function of the code is:

\[
(A(x)+B(x))C(x).
\]

By the distributive property:

\[
(A(x)+B(x))C(x)=A(x)C(x)+B(x)C(x).
\]

The two sides describe two ways of classifying the same structure: choosing the prefix first then attaching the suffix, or splitting into two code types by prefix.

## 11. Product coefficients and the convolution algorithm

If:

\[
C(x)=A(x)B(x),
\]

then:

\[
c_n=\sum_{i=0}^{n}a_i b_{n-i}.
\]

This is discrete convolution. For two finite sequences with \(N+1\) coefficients, the direct way to compute all product coefficients uses sums:

~~~text
for n = 0 .. 2*N:
    c[n] = 0
    for i = 0 .. n:
        if i <= N and n-i <= N:
            c[n] += a[i] * b[n-i]
~~~

For two polynomials of degree at most \(N\), direct multiplication takes \(O(N^2)\) coefficient multiplications and additions. Fast multiplication algorithms such as FFT can reduce time when the sequences are sufficiently long and arithmetic conditions are suitable.

In combinatorial problems, convolution is also the way to compute the number of ways to split a total size \(n\) between two components. Therefore, the same formula has both a counting meaning and an algorithmic implementation.

## 12. Ordinary generating functions and exponential generating functions

The addition and multiplication rules above are stated for **ordinary generating functions**:

\[
A(x)=\sum_{n\ge0}a_nx^n.
\]

For **exponential generating functions** (EGF):

\[
\widehat A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!},
\]

the addition rule still adds counting coefficients in the same way, but the multiplication rule has a binomial coefficient form:

\[
\widehat A(x)\widehat B(x)
=\sum_{n\ge0}
\left(
\sum_{k=0}^{n}\binom nk a_kb_{n-k}
\right)\frac{x^n}{n!}.
\]

The coefficient \(\binom nk\) appears because when combining two labeled structures on a total of \(n\) labels, we need to choose \(k\) labels for the first component. Therefore, one must not mix OGF and EGF convolution formulas.

## 13. Workflow for choosing addition or multiplication

When translating a counting problem into generating functions, follow these steps:

1. Identify the size of the object and the meaning of coefficient \(a_n\).
2. Break the object down into cases or smaller components.
3. If the object belongs to exactly one of several disjoint classes, use addition.
4. If the object is formed by independently choosing one component from each class and the sizes add, use multiplication.
5. Check whether order matters; ordinary products count ordered pairs.
6. Check whether cases overlap or whether the same object can be formed in multiple ways.
7. Expand or compute the needed coefficients, and verify against a few small cases.

An algebraic operation describes the problem accurately only if the combinatorial decomposition behind it is correct.

## 14. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Adding generating functions of two overlapping classes | Overlapping objects are counted twice | Decompose disjointly or use inclusion–exclusion |
| Multiplying generating functions when sizes do not add | The product exponent represents the sum of exponents | Redefine size or use an appropriate marker variable |
| Forgetting the product counts ordered pairs | Swapping two components may be counted as a new structure | Clearly determine whether the object is ordered |
| Using \(a_nb_n\) as the product coefficient | Fails to consider all ways to split \(n=i+j\) | Use convolution \(\sum_{i=0}^{n}a_i b_{n-i}\) |
| Dropping the \(x^0\) coefficient | May lose the empty component or size-0 case | Clearly determine whether empty components are allowed |
| Confusing OGF with EGF | EGF product has a binomial coefficient | Clearly state the type of generating function before multiplying |
| Using addition for non-mutually-exclusive cases | An object may be counted multiple times | Tag cases or subtract the intersection |
| Assuming formal power series always require convergence | Counting coefficients does not necessarily require a numerical value for \(x\) | Distinguish formal series from analytic function series |

## 15. Self-check exercises

**Question 1.** If \(A(x)=1+2x+x^2\) and \(B(x)=1+x\), compute \(A(x)+B(x)\).

**Question 2.** With the same two generating functions in Question 1, compute \(A(x)B(x)\) and explain the coefficient of \(x^2\).

**Question 3.** There are \(m\) distinct elements. Use generating functions to prove that the number of subsets with exactly \(k\) elements is \(\binom mk\).

**Question 4.** One type of object has size 1 and one type of object has size 2, each chosen without limit. Write the generating function counting ways to choose with total size \(n\), then find the number of ways when \(n=6\).

**Question 5.** Why does the generating function \(\frac1{1-x-x^2}\) count ordered sequences consisting of elements of size 1 or 2?

**Question 6.** Two object classes A and B overlap. Can their generating functions be added directly? Explain.

**Question 7.** Write the coefficient formula for the product of two OGFs and of two EGFs, noting the difference.

### Answer hints

1. \(A(x)+B(x)=2+3x+x^2\).
2. \(A(x)B(x)=1+3x+3x^2+x^3\). The coefficient of \(x^2\) is \(1\cdot1+2\cdot1=3\), corresponding to two ways of splitting size \(2=2+0=1+1\).
3. Each element has two choices—not taking or taking—so the generating function is \((1+x)^m\). By Newton's binomial theorem, the coefficient of \(x^k\) is \(\binom mk\).
4. The generating function is \(1/((1-x)(1-x^2))\). With \(n=6\), solving \(a+2b=6\) gives \(b=0,1,2,3\), so there are 4 ways.
5. One element has generating function \(x+x^2\); a sequence is a chain of 0 or more elements, so the generating function is \(1+(x+x^2)+(x+x^2)^2+\cdots=1/(1-x-x^2)\). Multiplication preserves the order of elements.
6. No. One must subtract the generating function of the intersection or decompose into disjoint cases before adding.
7. OGF: \(c_n=\sum_{k=0}^na_kb_{n-k}\). EGF: \(c_n=\sum_{k=0}^n\binom nk a_kb_{n-k}\). The binomial coefficient in EGF reflects the distribution of labels.

## Conclusion

With ordinary generating functions, addition \(A(x)+B(x)\) sums the number of objects of the same size from two disjoint classes; multiplication \(A(x)B(x)\) pairs independent components with additive sizes. The coefficient of the product is the convolution \(\sum_{i=0}^na_i b_{n-i}\). These rules lead to familiar counting models such as subsets, selecting objects by size, and sequences assembled from small elements. To use them correctly, one must check disjointness when adding, independence and order when multiplying, and distinguish ordinary generating functions from exponential generating functions.
