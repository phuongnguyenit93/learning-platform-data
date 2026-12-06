# Exponents, exponential functions, and logarithms

In computer science, increasing the input size can cause the number of operations to grow in very different ways. An algorithm might require a number of steps proportional to \(\log n\), \(n^2\), or \(2^n\). To describe and compare these growth rates, we need to understand **exponents**, **exponential functions**, and **logarithms**.

The three concepts are related, though not identical. Exponentiation is the operation that produces \(a^b\); an exponential function places the variable in the exponent, such as \(f(x)=a^x\); and a logarithm is the inverse operation, answering the question of what exponent a base must be raised to in order to obtain a given value. These relationships are fundamental tools when analyzing iteration counts, search tree depths, state space sizes, and algorithm complexity.

## 1. Exponentiation and its components

For a real number \(a\) and a positive integer \(n\), the power:

\[
a^n=\underbrace{a\cdot a\cdots a}_{n\text{ factors}}
\]

is called \(a\) to the power of \(n\). In this expression:

- \(a\) is the **base**.
- \(n\) is the **exponent**.
- \(a^n\) is the **power value**.

Example:

\[
2^4=2\cdot2\cdot2\cdot2=16.
\]

By standard convention, \(a^0=1\) when \(a\ne0\), and \(a^{-n}=1/a^n\) when \(a\ne0\). For instance:

\[
5^0=1,\qquad 2^{-3}=\frac1{2^3}=\frac18.
\]

For rational exponents, if the expression is defined over the real numbers:

\[
a^{1/n}=\sqrt[n]{a}.
\]

For example, \(27^{1/3}=3\). For general real exponents, the standard definition of \(a^x\) in calculus usually requires \(a>0\).

## 2. Exponent laws

For well-defined expressions and appropriate bases, we have:

**Multiplying two powers with the same base**

\[
a^m\cdot a^n=a^{m+n}.
\]

**Dividing two powers with the same base**

\[
\frac{a^m}{a^n}=a^{m-n},\qquad a\ne0.
\]

**Power of a power**

\[
(a^m)^n=a^{mn}.
\]

**Power of a product**

\[
(ab)^n=a^n b^n.
\]

**Power of a quotient**

\[
\left(\frac ab\right)^n=\frac{a^n}{b^n},\qquad b\ne0.
\]

Examples:

\[
2^3\cdot2^5=2^8=256,
\]

\[
\frac{3^7}{3^2}=3^5=243,
\]

\[
(5^2)^3=5^6.
\]

These laws help simplify expressions, compare large numbers, and analyze operation counts. One must pay attention to the nonzero base condition when dividing or using negative exponents.

## 3. Power functions and exponential functions

Two common function forms differ in where the variable appears.

### 3.1. Power functions

A power function has the form:

\[
f(x)=x^k,
\]

where \(k\) is a constant. Examples:

\[
f(x)=x^2,\qquad g(x)=x^3,\qquad h(x)=\sqrt{x}=x^{1/2}.
\]

For a positive integer exponent \(k\), the function \(x^k\) is a monomial polynomial function and is commonly referred to as polynomial growth of degree \(k\) when considering large positive \(x\).

### 3.2. Exponential functions

An exponential function has the form:

\[
f(x)=a^x,
\]

where the base \(a\) is a constant satisfying:

\[
a>0,\qquad a\ne1.
\]

Here the variable \(x\) is in the exponent. Some examples:

\[
2^x,\qquad 10^x,\qquad \left(\frac12\right)^x.
\]

If \(a>1\), the function \(a^x\) is strictly increasing in \(x\). If \(0<a<1\), the function is strictly decreasing. The case \(a=1\) produces the constant function \(1^x=1\), which does not exhibit exponential growth.

### 3.3. Distinguishing through examples

| Expression | Form | Variable position |
|---|---|---|
| \(x^5\) | Power function | Base |
| \(5^x\) | Exponential function | Exponent |
| \(x^{1/2}\) | Power function | Base |
| \(2^x\) | Exponential function | Exponent |

The two functions \(x^5\) and \(5^x\) may have close values at some points, but their growth rates for large \(x\) are very different: the exponential function \(5^x\) eventually far exceeds any fixed polynomial \(x^k\).

## 4. Logarithm as the inverse of an exponential function

For a base \(a>0\), \(a\ne1\), and \(y>0\), the base-\(a\) logarithm of \(y\) is the number \(x\) satisfying:

\[
a^x=y.
\]

We write:

\[
x=\log_a y.
\]

Therefore:

\[
\boxed{\log_a y=x\iff a^x=y}.
\]

Example:

\[
\log_2 8=3
\]

because \(2^3=8\), and:

\[
\log_{10}1000=3
\]

because \(10^3=1000\).

The condition \(y>0\) is essential for real logarithms. The logarithm of 0 or a negative number is undefined in the set of real numbers.

## 5. Commonly used logarithm bases

### 5.1. Base-2 logarithm

\[
\log_2 n
\]

frequently appears when counting the number of times a size is halved or the depth of a binary tree.

Examples:

\[
\log_2 8=3,\qquad \log_2 1024=10.
\]

### 5.2. Common (base-10) logarithm

\[
\log_{10}n
\]

is commonly used in decimal number representation and scales based on powers of 10.

For example, \(\log_{10}100000=5\).

### 5.3. Natural logarithm

The base-\(e\) logarithm is denoted:

\[
\ln x=\log_e x,
\]

where \(e\approx2.71828\). The natural logarithm frequently appears in calculus, continuous growth models, and algorithm analysis.

## 6. Logarithm rules

For \(x,y>0\) and base \(a>0,\ a\ne1\):

**Logarithm of a product**

\[
\log_a(xy)=\log_a x+\log_a y.
\]

**Logarithm of a quotient**

\[
\log_a\left(\frac xy\right)=\log_a x-\log_a y.
\]

**Logarithm of a power**

\[
\log_a(x^r)=r\log_a x.
\]

**Logarithm of the base itself**

\[
\log_a a=1.
\]

**Logarithm of 1**

\[
\log_a1=0.
\]

**Change of base**

\[
\boxed{\log_a x=\frac{\log_b x}{\log_b a}}
\]

with \(b>0,\ b\ne1\).

Examples:

\[
\log_2 32=\log_2(2^5)=5,
\]

\[
\log_2 40=\log_2(8\cdot5)=3+\log_2 5.
\]

The product rule turns multiplication into addition; the power rule brings the exponent down to the front. This is why logarithms are useful when handling large products or equations with variables in the exponent.

## 7. Inverse relationship between exponential and logarithmic functions

The exponential function \(f(x)=a^x\) and the logarithmic function \(g(x)=\log_a x\) are inverses of each other when \(a>0,\ a\ne1\):

\[
\log_a(a^x)=x,
\]

\[
a^{\log_a x}=x\qquad(x>0).
\]

Therefore:

- An exponential function takes an exponent and produces a positive value.
- A logarithm takes a positive value and returns the required exponent.

For example, if a structure has \(2^k\) states and there are \(n\) states in total, the required number of bits \(k\) satisfies:

\[
2^k=n\Rightarrow k=\log_2 n.
\]

## 8. Comparing growth rates

When analyzing algorithms, we typically treat \(n\) as the input size and focus on behavior when \(n\) is large. Three basic groups of functions have the growth order:

\[
\log n\quad\prec\quad n^k\quad\prec\quad a^n
\]

for fixed \(k>0\), \(a>1\). The notation \(\prec\) here indicates that the function on the left grows more slowly than the function on the right as \(n\rightarrow\infty\).

### 8.1. Logarithms grow slowly

The function \(\log n\) grows slowly. When \(n\) doubles, the base-2 logarithm only increases by 1:

\[
\log_2(2n)=\log_2 n+1.
\]

That is why algorithms that repeatedly halve the search space usually have a step count that grows logarithmically.

### 8.2. Polynomials

The function \(n^k\) grows faster than a logarithm for \(k>0\), but slower than an exponential function \(a^n\) for fixed \(a>1\).

For example, an algorithm with two nested loops, each running \(n\) times, typically performs a number of operations proportional to \(n^2\).

### 8.3. Exponential functions

The function \(a^n\) grows very fast when \(a>1\). If \(n\) increases by 1:

\[
a^{n+1}=a\cdot a^n.
\]

The value is multiplied by the same factor \(a\) at each step. For example, the number of bit strings of length \(n\) is \(2^n\), because each position has two independent choices.

### 8.4. Illustrative table

| \(n\) | \(\log_2 n\) | \(n^2\) | \(2^n\) |
|---:|---:|---:|---:|
| 4 | 2 | 16 | 16 |
| 8 | 3 | 64 | 256 |
| 16 | 4 | 256 | 65.536 |
| 32 | 5 | 1.024 | 4.294.967.296 |
| 64 | 6 | 4.096 | \(1,84\times10^{19}\) |

At \(n=4\), \(n^2\) and \(2^n\) are equal. As \(n\) grows larger, \(2^n\) quickly far surpasses \(n^2\).

## 9. Some important growth limits

The following relations are foundational for asymptotic comparison:

\[
\lim_{n\to\infty}\frac{\log n}{n^k}=0
\qquad(k>0),
\]

\[
\lim_{n\to\infty}\frac{n^k}{a^n}=0
\qquad(k>0,\ a>1).
\]

This means:

- Every positive power of \(n\) eventually far surpasses \(\log n\).
- Every exponential function with a fixed base greater than 1 eventually far surpasses every fixed polynomial.

Changing the base of a logarithm only multiplies by a constant:

\[
\log_a n=\frac{\ln n}{\ln a}.
\]

Therefore, in Big-O analysis, logarithms with fixed bases greater than 1 are equivalent:

\[
\log_2 n=\Theta(\log_{10}n)=\Theta(\ln n).
\]

One should not conclude that two functions have the same growth rate just because they have the same shape at a few small values; one must examine the relationship as \(n\) approaches infinity.

## 10. Applications in algorithm analysis

### 10.1. Binary search

In a sorted sequence, binary search eliminates about half of the search range after each step. If there are initially \(n\) elements, after \(k\) steps the remaining region size is approximately:

\[
\frac{n}{2^k}.
\]

For the remaining region to have size at most 1, we need:

\[
\frac{n}{2^k}\le1
\Rightarrow 2^k\ge n
\Rightarrow k\ge\log_2 n.
\]

Hence the number of binary search steps is \(O(\log n)\).

### 10.2. Iterating over all bit strings

A bit string of length \(n\) has two choices at each position. The number of distinct strings is:

\[
2\cdot2\cdots2=2^n.
\]

If an algorithm needs to iterate over every string, the number of cases grows exponentially. With \(n=20\), there are already \(2^{20}=1.048.576\) strings.

### 10.3. Number of digits of an integer

For a positive integer \(N\), its number of decimal digits is:

\[
d=\lfloor\log_{10}N\rfloor+1.
\]

For example, \(N=999\) has:

\[
\lfloor\log_{10}999\rfloor+1=2+1=3
\]

digits.

In computers, this formula is a mathematical model; when implementing it, one must consider the numeric type, 0, and negative numbers. The number 0 has one digit, while negative numbers usually include an extra sign character if counting the length of the string representation.

### 10.4. Number of bits needed for representation

For a non-negative integer \(N\ge1\), the minimum number of bits for binary representation is:

\[
b=\lfloor\log_2 N\rfloor+1.
\]

For \(N=0\), at least one bit is needed under standard representation. If representing signed numbers or using a specific machine format, one must account for the rules for the sign and type range.

## 11. Solving exponential and logarithmic equations

When the variable appears in the exponent, logarithms help bring the variable down to a position that is easier to solve.

**Example 1.**

\[
2^x=32=2^5\Rightarrow x=5.
\]

**Example 2.**

\[
3^x=10\Rightarrow x=\log_3 10
=\frac{\ln10}{\ln3}.
\]

**Example 3.**

\[
\log_2(x-1)=3.
\]

The condition is \(x-1>0\). From the definition of logarithm:

\[
x-1=2^3=8\Rightarrow x=9.
\]

Always check the domain condition of the logarithm before solving and verify the solution in the original equation.

## 12. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Confusing \(x^a\) with \(a^x\) | One expression has the variable in the base, the other in the exponent | Clearly identify where the variable is located |
| Assuming \(a^x\) increases for all \(a>0\) | If \(0<a<1\), the function decreases | Distinguish between \(a>1\) and \(0<a<1\) |
| Evaluating \(\log_a x\) when \(x\le0\) in real numbers | Real logarithms are only defined for positive arguments | Check the domain |
| Writing \(\log(x+y)=\log x+\log y\) | Logarithms turn products into sums, not sums into sums | Use the product rule of logarithms properly |
| Forgetting the logarithm base condition | The base must be positive and not equal to 1 | State \(a>0,\ a\ne1\) |
| Thinking changing base alters growth order | Fixed bases only differ by a multiplicative constant | Use the change-of-base formula |
| Treating \(2^n\) and \(n^2\) as equivalent because they are equal at one point | Asymptotic growth rates differ | Compare as \(n\to\infty\) |
| Using logarithms directly for every integer value while ignoring rounding | Floating-point results can deviate near boundaries | Use safe integer arithmetic when exact results are needed |

## 13. Self-check exercises

**Question 1.** Simplify \(3^4\cdot3^2\) and \((2^3)^4\).

**Question 2.** Compute \(\log_2 64\), \(\log_{10}0.01\), and \(\log_3 1\).

**Question 3.** Solve the equation \(5^{x-1}=125\).

**Question 4.** Solve the equation \(\log_2(x+3)=4\) and state the domain condition.

**Question 5.** Why does changing the base of a logarithm not change the Big-Theta class of the function \(\log n\)?

**Question 6.** An algorithm halves the data at each step. For \(n=1024\), roughly how many halving steps are needed to leave one element?

**Question 7.** How many bit strings of length 12 are there?

### Answer hints

1. \(3^4\cdot3^2=3^6=729\); \((2^3)^4=2^{12}=4096\).
2. \(\log_2 64=6\); \(\log_{10}0.01=-2\); \(\log_3 1=0\).
3. \(125=5^3\), so \(x-1=3\), \(x=4\).
4. Condition \(x+3>0\), i.e., \(x>-3\). We have \(x+3=2^4=16\), so \(x=13\), which satisfies the condition.
5. Because \(\log_a n=\ln n/\ln a\), where \(1/\ln a\) is a positive constant when \(a>0,\ a\ne1\) and \(a\) is fixed.
6. \(\log_2 1024=10\) halving steps.
7. \(2^{12}=4096\) strings.

## Conclusion

The power \(a^n\) is the operation of raising a base to an exponent; the exponential function \(a^x\) has the variable in the exponent; and the logarithm \(\log_a x\) is the inverse operation of the exponential function. Exponent laws and logarithm rules help transform expressions, solve equations, and compare growth rates. In algorithm analysis, logarithms typically describe halving processes, polynomials describe multiple nested loops, and exponential functions describe examining all combinations of multiple binary choices.
