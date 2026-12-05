# Ordinary generating functions of sequences

A sequence can contain very many terms, yet sometimes we want to study the entire sequence at once instead of handling each term individually. An **ordinary generating function** (abbreviated as OGF) does this by encoding each term as the coefficient of a power.

With the sequence \(a_0,a_1,a_2,\ldots\), we form a power series whose coefficient of \(x^n\) is precisely \(a_n\). Operations on the power series then reflect operations on the sequence. Multiplying generating functions produces a convolution sum, shifting multiplies by powers of \(x\), and a recurrence can be turned into an algebraic equation to find a formula for the terms.

This lesson presents the definition of an OGF, how to read and extract coefficients, basic generating functions, transformation rules, how to solve recurrences with generating functions, and how to interpret generating functions in counting problems.

## 1. Definition of an ordinary generating function

Given a sequence:

\[
a_0,a_1,a_2,\ldots
\]

The ordinary generating function of the sequence is the power series:

\[
\boxed{A(x)=\sum_{n=0}^{\infty}a_nx^n}
\]

Expanded out:

\[
A(x)=a_0+a_1x+a_2x^2+a_3x^3+\cdots
\]

Where:

- \(a_n\) is the term at index \(n\).
- \(x\) is the formal variable.
- The coefficient of \(x^n\) stores the information \(a_n\).

For example, the sequence \(1,2,3,4,\ldots\) has \(a_n=n+1\) if starting from \(n=0\). Its generating function is:

\[
A(x)=1+2x+3x^2+4x^3+\cdots
\]

The generating function does not lose terms of the sequence: we can recover the sequence by extracting the corresponding coefficients.

### Coefficient extraction notation

The notation:

\[
[x^n]A(x)
\]

means the coefficient standing in front of \(x^n\) in \(A(x)\). Therefore:

\[
[x^n]A(x)=a_n
\]

For example, if:

\[
A(x)=5+3x+7x^2+2x^3+\cdots
\]

then:

\[
[x^0]A(x)=5,\quad
[x^1]A(x)=3,\quad
[x^2]A(x)=7
\]

The coefficient extraction notation is especially useful when we have manipulated a generating function and want to find a specific term again.

## 2. Generating functions as formal power series

In combinatorics, an OGF is usually viewed first as a **formal power series**. We manipulate coefficients according to algebraic rules without yet needing to ask whether the series converges when substituting a specific value for \(x\).

Two series:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n
\]

are considered equal if and only if:

\[
a_n=b_n\quad\text{for all }n\ge0
\]

Therefore, proving that two generating functions are equal is equivalent to proving that all corresponding coefficients are equal.

### When is convergence needed?

If \(a_n\) are real or complex numbers and we want to view \(A(x)\) as an ordinary function, we need to examine the domain of convergence of the series. The series may converge for some values of \(x\) and diverge for others.

However, many combinatorial transformations only require formal manipulation on coefficients. For instance:

\[
1+x+x^2+\cdots=\frac{1}{1-x}
\]

is understood as a formal series identity because:

\[
(1-x)(1+x+x^2+\cdots)=1
\]

by multiplication and coefficient cancellation. If viewed as a real or complex number series, this geometric expression converges when \(|x|<1\).

Distinguishing these two perspectives helps avoid unnecessary convergence requirements when solving counting problems.

## 3. Basic generating functions

Several familiar series can be used as templates to recognize sequences.

### Constant sequence of 1s

With \(a_n=1\) for all \(n\ge0\):

\[
A(x)=1+x+x^2+\cdots
=\boxed{\frac{1}{1-x}}
\]

This is a geometric series with common ratio \(x\).

### Constant sequence of \(c\)

With \(a_n=c\):

\[
A(x)=c+cx+cx^2+\cdots
=\boxed{\frac{c}{1-x}}
\]

### Geometric sequence

With \(a_n=r^n\):

\[
A(x)=1+rx+r^2x^2+\cdots
=\boxed{\frac{1}{1-rx}}
\]

This formal identity can be verified by multiplying by \(1-rx\).

### Natural numbers starting from 0

With \(a_n=n\):

\[
A(x)=0+x+2x^2+3x^3+\cdots
=\boxed{\frac{x}{(1-x)^2}}
\]

We can derive the result by taking the formal derivative of:

\[
\frac{1}{1-x}=1+x+x^2+\cdots
\]

Differentiating:

\[
\frac{1}{(1-x)^2}=1+2x+3x^2+\cdots
\]

Multiplying both sides by \(x\):

\[
\frac{x}{(1-x)^2}=x+2x^2+3x^3+\cdots
\]

### The sequence \(n+1\)

With \(a_n=n+1\):

\[
A(x)=1+2x+3x^2+\cdots
=\boxed{\frac{1}{(1-x)^2}}
\]

### Binomial coefficient sequence

With \(k\) a non-negative integer:

\[
\sum_{n=0}^{\infty}\binom{n+k}{k}x^n
=\boxed{\frac{1}{(1-x)^{k+1}}}
\]

For example, when \(k=2\):

\[
\frac{1}{(1-x)^3}
=1+3x+6x^2+10x^3+\cdots
\]

The coefficient of \(x^n\) is \(\binom{n+2}{2}\).

### Summary table

| Sequence \(a_n\), \(n\ge0\) | Generating function \(A(x)\) |
|---|---|
| \(1\) | \(\dfrac{1}{1-x}\) |
| \(c\) | \(\dfrac{c}{1-x}\) |
| \(r^n\) | \(\dfrac{1}{1-rx}\) |
| \(n\) | \(\dfrac{x}{(1-x)^2}\) |
| \(n+1\) | \(\dfrac{1}{(1-x)^2}\) |
| \(\binom{n+k}{k}\) | \(\dfrac{1}{(1-x)^{k+1}}\) |

## 4. Operations on generating functions

Operations on OGFs correspond to familiar operations on sequences.

### Adding two sequences

If:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n
\]

then:

\[
A(x)+B(x)=\sum_{n\ge0}(a_n+b_n)x^n
\]

Thus, the generating function of the sum sequence \(a_n+b_n\) is \(A(x)+B(x)\).

Similarly, multiplying a sequence by a constant \(c\) corresponds to multiplying the generating function by \(c\):

\[
\sum_{n\ge0}(ca_n)x^n=cA(x)
\]

### Shifting a sequence to larger indices

Multiply the generating function by \(x^k\):

\[
x^kA(x)=a_0x^k+a_1x^{k+1}+a_2x^{k+2}+\cdots
\]

The coefficients are shifted to the right by \(k\) positions. If the new sequence is viewed starting from index 0, the initial terms are 0 followed by \(a_0,a_1,\ldots\).

Example:

\[
A(x)=1+2x+3x^2+\cdots
\]

then:

\[
x^2A(x)=x^2+2x^3+3x^4+\cdots
\]

### Shifting a sequence to smaller indices

If:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots
\]

then the generating function of the sequence \(a_1,a_2,a_3,\ldots\) is:

\[
\boxed{\frac{A(x)-a_0}{x}}
\]

We subtract the first term so that the numerator is divisible by \(x\), then divide by \(x\) to shift the coefficients left by one position.

In general, the generating function of the sequence \(a_{n+k}\) is:

\[
\frac{A(x)-a_0-a_1x-\cdots-a_{k-1}x^{k-1}}{x^k}
\]

### Formal derivative

The derivative of:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

is:

\[
A'(x)=\sum_{n\ge1}na_nx^{n-1}
\]

Multiplying by \(x\):

\[
\boxed{xA'(x)=\sum_{n\ge0}na_nx^n}
\]

Therefore, multiplying the \(n\)-th term by \(n\) corresponds to the operation \(xA'(x)\) on the generating function.

For example, if \(A(x)=1/(1-x)\), then:

\[
xA'(x)=\frac{x}{(1-x)^2}
\]

which is the generating function of the sequence \(0,1,2,3,\ldots\).

## 5. Multiplying generating functions and convolution

Given:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n
\]

The product of the two series is:

\[
A(x)B(x)=
\sum_{n\ge0}
\left(\sum_{k=0}^{n}a_kb_{n-k}\right)x^n
\]

So the coefficient of \(x^n\) is:

\[
\boxed{[x^n]A(x)B(x)=\sum_{k=0}^{n}a_kb_{n-k}}
\]

This sum is called the **convolution** of the two sequences.

### Example

Given:

\[
A(x)=1+x+x^2+\cdots=\frac1{1-x}
\]

and:

\[
B(x)=1+x+x^2+\cdots=\frac1{1-x}
\]

When multiplying:

\[
A(x)B(x)=\frac1{(1-x)^2}
=1+2x+3x^2+4x^3+\cdots
\]

The coefficient of \(x^n\) is \(n+1\). By convolution:

\[
[x^n]A(x)B(x)
=\sum_{k=0}^{n}1\cdot1=n+1
\]

### Combinatorial meaning of the product

Suppose there are \(a_k\) ways to choose a component of size \(k\), and \(b_{n-k}\) ways to choose a second component of size \(n-k\). When the total size equals \(n\), the number of ways to pair the two components is:

\[
\sum_{k=0}^{n}a_kb_{n-k}
\]

This is precisely the coefficient of \(x^n\) in \(A(x)B(x)\).

Multiplying OGFs therefore often encodes combining two independent structures whose sizes add up.

## 6. Using generating functions to solve the Fibonacci recurrence

Consider the Fibonacci sequence:

\[
F_0=0,\qquad F_1=1
\]

\[
F_n=F_{n-1}+F_{n-2},\qquad n\ge2
\]

Set the generating function:

\[
F(x)=\sum_{n\ge0}F_nx^n
\]

We have:

\[
F(x)=F_0+F_1x+\sum_{n\ge2}F_nx^n
=x+\sum_{n\ge2}F_nx^n
\]

Substitute the recurrence into the sum:

\[
\sum_{n\ge2}F_nx^n
=\sum_{n\ge2}F_{n-1}x^n
+\sum_{n\ge2}F_{n-2}x^n
\]

Change indices in each sum:

\[
\sum_{n\ge2}F_{n-1}x^n
=x\sum_{m\ge1}F_mx^m=xF(x)
\]

since \(F_0=0\), and:

\[
\sum_{n\ge2}F_{n-2}x^n=x^2F(x)
\]

Therefore:

\[
F(x)=x+xF(x)+x^2F(x)
\]

Move terms containing \(F(x)\) to one side:

\[
F(x)(1-x-x^2)=x
\]

Hence:

\[
\boxed{F(x)=\frac{x}{1-x-x^2}}
\]

We have turned a recurrence into a rational expression. Expanding this expression as a power series gives back the Fibonacci numbers.

### Checking the first few coefficients

We write:

\[
\frac{x}{1-x-x^2}
=x+x^2+2x^3+3x^4+5x^5+8x^6+\cdots
\]

The coefficients in order are:

\[
F_0=0,\ F_1=1,\ F_2=1,\ F_3=2,\ F_4=3,\ldots
\]

consistent with the initial definition.

## 7. Counting example: ways to form a sum using steps of 1 and 2

Suppose we need to form a sum \(n\) using steps of size 1 or 2, where the order of steps is distinguished. Let \(c_n\) be the number of ways to form the sum \(n\).

We have:

\[
c_0=1,\qquad c_1=1
\]

For \(n\ge2\), the last step can:

- Be step 1, in which case the preceding part forms sum \(n-1\), giving \(c_{n-1}\) ways.
- Be step 2, in which case the preceding part forms sum \(n-2\), giving \(c_{n-2}\) ways.

The two cases are disjoint and cover all ways, so:

\[
c_n=c_{n-1}+c_{n-2}
\]

Set:

\[
C(x)=\sum_{n\ge0}c_nx^n
\]

With initial conditions \(c_0=c_1=1\), we have:

\[
C(x)=1+x+\sum_{n\ge2}c_nx^n
\]

Substitute the recurrence:

\[
\sum_{n\ge2}c_nx^n
=x\sum_{n\ge1}c_nx^n+x^2C(x)
=x(C(x)-1)+x^2C(x)
\]

Hence:

\[
C(x)=1+x+x(C(x)-1)+x^2C(x)
\]

Simplify:

\[
C(x)(1-x-x^2)=1
\]

Thus:

\[
\boxed{C(x)=\frac1{1-x-x^2}}
\]

Expand:

\[
C(x)=1+x+2x^2+3x^3+5x^4+\cdots
\]

For example, there are 5 ways to form the sum 4:

\[
1+1+1+1,\quad
1+1+2,\quad
1+2+1,\quad
2+1+1,\quad
2+2
\]

The generating function has encoded the entire number of ways for each sum \(n\).

## 8. Generating functions and linear recurrences with constant coefficients

For a linear recurrence, multiplying by \(x^n\) and summing over \(n\) usually turns index-shifted terms into expressions involving \(A(x)\) and the initial terms.

For example, consider:

\[
a_0=1,\qquad a_n=2a_{n-1}\quad(n\ge1)
\]

Set:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

We have:

\[
A(x)-a_0=\sum_{n\ge1}a_nx^n
=2\sum_{n\ge1}a_{n-1}x^n
=2xA(x)
\]

Since \(a_0=1\):

\[
A(x)-1=2xA(x)
\]

Hence:

\[
A(x)=\frac1{1-2x}
\]

Geometric expansion:

\[
A(x)=1+2x+4x^2+8x^3+\cdots
\]

Therefore \(a_n=2^n\).

### General pattern for second-order recurrences

Suppose:

\[
a_n=\alpha a_{n-1}+\beta a_{n-2}+g_n
\quad(n\ge2)
\]

with \(a_0,a_1\) known. Set:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
G(x)=\sum_{n\ge0}g_nx^n
\]

We have:

\[
\sum_{n\ge2}a_nx^n=A(x)-a_0-a_1x
\]

and:

\[
\sum_{n\ge2}a_{n-1}x^n=x(A(x)-a_0)
\]

\[
\sum_{n\ge2}a_{n-2}x^n=x^2A(x)
\]

Therefore:

\[
A(x)-a_0-a_1x
=\alpha x(A(x)-a_0)+\beta x^2A(x)
+G(x)-g_0-g_1x
\]

We obtain an algebraic equation in \(A(x)\). After solving the equation, one can decompose it into partial fractions or use series expansions to extract the coefficient \(a_n\).

## 9. Decomposing rational functions to extract coefficients

Many generating functions of linear recurrences have the rational form:

\[
A(x)=\frac{P(x)}{Q(x)}
\]

We can use factorization, partial fraction decomposition, or known expansions to find the coefficients.

Example:

\[
A(x)=\frac1{(1-x)(1-2x)}
\]

Decompose into partial fractions:

\[
\frac1{(1-x)(1-2x)}
=\frac{-1}{1-x}+\frac{2}{1-2x}
\]

Since:

\[
\frac1{1-x}=\sum_{n\ge0}x^n
\]

and:

\[
\frac1{1-2x}=\sum_{n\ge0}2^nx^n
\]

we get:

\[
A(x)=\sum_{n\ge0}(2^{n+1}-1)x^n
\]

Hence:

\[
\boxed{a_n=2^{n+1}-1}
\]

Partial fraction decomposition turns a rational expression into templates whose coefficients are already known.

## 10. Combinatorial interpretation and independent choices

An OGF is not merely a technique for solving recurrences. It also directly represents how choices are combined in counting problems.

### Choosing one structure from two types

If one structure has generating function \(A(x)\), another structure has generating function \(B(x)\), and we form an object by pairing one structure of the first type with one structure of the second type, where the sizes add, the generating function is:

\[
A(x)B(x)
\]

This follows from the convolution formula for coefficients.

### Choosing an arbitrary number of identical components

If a component has size 1 and we can choose 0 or more components, each component contributes an \(x\). The generating function is:

\[
1+x+x^2+\cdots=\frac1{1-x}
\]

If each component has \(m\) distinct choices of the same size 1, the generating function is:

\[
1+mx+m^2x^2+\cdots=\frac1{1-mx}
\]

because for \(n\) independent positions, there are \(m^n\) ways to choose.

### Choosing at most one component of each size

If at each size \(k\) we can choose or not choose a single object of weight \(k\), the generating function for that choice is:

\[
1+x^k
\]

When there are independent sizes \(1,2,\ldots,m\):

\[
\prod_{k=1}^{m}(1+x^k)
\]

The coefficient of \(x^n\) is the number of ways to select a subset of weights that sum to \(n\). This is an example of how generating functions turn a selection problem into a product of factors.

## 11. Ordinary generating functions and exponential generating functions

Two common types of generating functions look similar in form but encode differently.

**Ordinary generating function:**

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

**Exponential generating function (EGF):**

\[
E(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}
\]

OGFs are usually convenient for sequences counting unlabeled structures or recurrences with ordinary convolution. EGFs are usually suitable for labeled structures, where the distribution of labels among components plays an important role.

Do not switch from OGF to EGF by arbitrarily dropping or adding \(n!\). One must identify the type of object and the combination rule before choosing the type of generating function.

## 12. Workflow for solving problems with OGFs

When using an ordinary generating function, you can follow these steps:

1. **Define the sequence:** clearly state what \(a_n\) counts or describes and where the index starts.
2. **Define the OGF:** write \(A(x)=\sum_{n\ge0}a_nx^n\).
3. **Record initial conditions:** separate the initial terms before shifting indices in the recurrence.
4. **Transform the recurrence:** multiply by \(x^n\), sum over the index range, and express the sums in terms of \(A(x)\).
5. **Solve the equation:** isolate \(A(x)\), usually obtaining a rational expression.
6. **Extract coefficients:** use geometric expansion, known formulas, partial fraction decomposition, or an appropriate transformation.
7. **Verify:** compare the initial coefficients with the initial conditions and substitute back into the recurrence.
8. **Interpret:** confirm the obtained coefficients match the objects to be counted or the quantity to be described.

If only a single term is needed, sometimes computing directly via the recurrence is simpler. OGFs are especially useful when a closed-form formula, total number of ways, or the algebraic structure of the whole sequence is needed.

## 13. Common mistakes

- **Wrong starting index:** the sequence \(a_0,a_1,\ldots\) has a different OGF notation if you start from \(a_1\) without shifting indices.
- **Forgetting initial terms:** when converting a recurrence sum, you must separate the terms outside the domain where the recurrence applies.
- **Wrong index shift:** \(\sum_{n\ge1}a_{n-1}x^n=xA(x)\), not \(A(x)/x\).
- **Confusing generating function multiplication with term-wise multiplication:** the product coefficient is the convolution sum, not \(a_nb_n\).
- **Forgetting the coefficient in differentiation:** \(A'(x)\) has coefficient \(na_n\) at \(x^{n-1}\); to get the coefficient at \(x^n\), use \(xA'(x)\).
- **Assuming series always converge:** many combinatorial transformations are formal; when substituting a specific value for \(x\), you must examine the domain of convergence.
- **Confusing OGF with EGF:** OGF uses \(a_nx^n\), EGF uses \(a_nx^n/n!\).
- **Extracting coefficients from an improperly expanded fraction:** you must decompose or use basic series with appropriate conditions.
- **Not checking initial conditions:** the algebraic equation of the generating function must preserve the initial terms of the recurrence.

## 14. Self-check

**Exercise 1.** Write the OGF of the sequence \(1,1,1,1,\ldots\).

\[
A(x)=1+x+x^2+\cdots=\frac1{1-x}
\]

**Exercise 2.** Find the coefficient of \(x^5\) in:

\[
A(x)=\frac1{(1-x)^2}
\]

Since the coefficient of \(x^n\) is \(n+1\):

\[
[x^5]A(x)=6
\]

**Exercise 3.** If \(A(x)=\sum a_nx^n\), what is the generating function of the sequence \(a_1,a_2,\ldots\)?

\[
\frac{A(x)-a_0}{x}
\]

**Exercise 4.** Given \(A(x)=1/(1-x)\), find \(xA'(x)\).

\[
xA'(x)=\frac{x}{(1-x)^2}
\]

This is the OGF of the sequence \(0,1,2,3,\ldots\).

**Exercise 5.** Given \(a_0=1\), \(a_n=2a_{n-1}\) for \(n\ge1\). Find the OGF.

From the recurrence:

\[
A(x)-1=2xA(x)
\]

Therefore:

\[
A(x)=\frac1{1-2x}
\]

**Exercise 6.** Why does the product of two OGFs produce a convolution sum?

Because to form the coefficient of \(x^n\), we must choose a term \(a_kx^k\) from the first function and a term \(b_{n-k}x^{n-k}\) from the second function. Summing over all possibilities \(k=0,\ldots,n\) gives:

\[
[x^n]A(x)B(x)=\sum_{k=0}^{n}a_kb_{n-k}
\]

**Exercise 7.** What OGF does the sequence of ways to form sum \(n\) using steps of 1 and 2 have if \(c_0=c_1=1\)?

The recurrence \(c_n=c_{n-1}+c_{n-2}\) gives:

\[
C(x)=\frac1{1-x-x^2}
\]

Ordinary generating functions encode a sequence into a power series, where each coefficient preserves the corresponding term. Addition, shifting, differentiation, and multiplication of generating functions translate into operations with clear meaning on the sequence. When applied to recurrences or counting problems, OGFs help turn relationships between terms into algebraic equations, thereby finding formulas, extracting coefficients, and interpreting counts systematically.
