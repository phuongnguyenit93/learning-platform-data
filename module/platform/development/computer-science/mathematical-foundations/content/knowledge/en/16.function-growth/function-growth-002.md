# Logarithm laws and change of base

Logarithms appear when we need to find the exponent that produces a value, solve exponential growth equations, or analyze the step count of an algorithm that splits a problem into smaller parts. Logarithm laws turn multiplication into addition, division into subtraction, and exponentiation into multiplication. As a result, complex growth expressions can be simplified and compared more easily.

This lesson builds logarithms from their relationship with exponential functions, clearly states the domain conditions in the real numbers, presents the fundamental rules and the change-of-base formula. The examples connect logarithmic transformations with equations, inequalities, and algorithm growth analysis.

## 1. Logarithm as an exponent

Given a base \(b\) satisfying:

\[
b>0,\qquad b\ne1
\]

For \(x>0\), the base-\(b\) logarithm of \(x\) is the real number \(y\) such that:

\[
b^y=x
\]

We denote:

\[
\log_b x=y\quad\Longleftrightarrow\quad b^y=x
\]

In other words, \(\log_b x\) answers the question: "To what power must \(b\) be raised to obtain \(x\)?"

Example:

\[
\log_2 8=3
\]

because \(2^3=8\).

Similarly:

\[
\log_{10}1000=3,\qquad \log_3 81=4
\]

### Domain condition

In the set of real numbers, the expression \(\log_b x\) is only defined when:

\[
b>0,\qquad b\ne1,\qquad x>0
\]

In which:

- The base \(b\) must be positive.
- The base \(b\) cannot equal 1 because \(1^y=1\) for all \(y\), so a unique exponent cannot be determined for an arbitrary value.
- The argument \(x\) must be positive because any real power of a positive base is always positive.

For example, \(\log_2 0\), \(\log_2(-4)\), and \(\log_1 8\) are undefined in the set of real numbers.

### Some basic values

For \(b>0\), \(b\ne1\):

\[
\log_b1=0,\qquad \log_bb=1
\]

Because:

\[
b^0=1,\qquad b^1=b
\]

In addition, for \(x>0\):

\[
\log_b(b^x)=x
\]

and:

\[
b^{\log_bx}=x
\]

A logarithm and an exponential function with the same base are inverse operations of each other.

## 2. Two commonly encountered bases

### Common (base-10) logarithm

The base-10 logarithm is often written:

\[
\log x=\log_{10}x
\]

in contexts that follow the common logarithm convention. For example:

\[
\log 100=2,\qquad \log 0.01=-2
\]

### Natural logarithm

The base-\(e\) logarithm is denoted:

\[
\ln x=\log_e x
\]

where \(e\approx2.71828\) is Euler's constant. The natural logarithm appears frequently in calculus, probability, continuous growth models, and mathematical formulas.

In computer science, \(\log_2 n\) is commonly used when analyzing the number of times data is halved or the number of bits needed to represent a positive integer.

## 3. Product rule of logarithms

For \(x>0\), \(y>0\), and \(b>0,b\ne1\):

\[
\boxed{\log_b(xy)=\log_bx+\log_by}
\]

The logarithm of a product equals the sum of the logarithms.

### Explanation from the definition

Let:

\[
u=\log_bx,\qquad v=\log_by
\]

By definition:

\[
x=b^u,\qquad y=b^v
\]

Therefore:

\[
xy=b^u b^v=b^{u+v}
\]

It follows that:

\[
\log_b(xy)=u+v=\log_bx+\log_by
\]

### Example

\[
\log_2(8\cdot4)
=\log_2 8+\log_2 4
=3+2=5
\]

Direct check: \(8\cdot4=32\) and \(\log_2 32=5\).

This rule only applies when both arguments are positive in the real numbers. One cannot split \(\log_b(xy)\) into two real logarithms if either \(x\) or \(y\) is non-positive.

## 4. Quotient rule of logarithms

For \(x>0\), \(y>0\):

\[
\boxed{\log_b\left(\frac{x}{y}\right)
=\log_bx-\log_by}
\]

The logarithm of a quotient equals the logarithm of the numerator minus the logarithm of the denominator.

### Explanation

Let \(u=\log_bx\), \(v=\log_by\). Then:

\[
\frac{x}{y}=\frac{b^u}{b^v}=b^{u-v}
\]

Therefore:

\[
\log_b\left(\frac{x}{y}\right)=u-v
\]

### Example

\[
\log_3\left(\frac{81}{9}\right)
=\log_3 81-\log_3 9
=4-2=2
\]

The result matches because \(81/9=9\) and \(\log_3 9=2\).

## 5. Power rule of logarithms

For \(x>0\) and real number \(r\):

\[
\boxed{\log_b(x^r)=r\log_bx}
\]

The exponent of the argument is brought down in front of the logarithm as a coefficient.

### Example

\[
\log_2(8^3)=3\log_2 8=3\cdot3=9
\]

Because \(8^3=2^9\), the result equals 9.

A commonly used consequence:

\[
\log_b\sqrt{x}=\log_b(x^{1/2})
=\frac12\log_bx
\]

for \(x>0\).

If the exponent is a real number, the condition \(x>0\) ensures \(x^r\) is defined in the usual sense of real exponentiation. When transforming expressions involving roots or powers, one must preserve the original domain condition.

## 6. Summary of rules

For \(x,y,z>0\), \(b>0,b\ne1\), we have:

| Rule | Formula |
|---|---|
| Product | \(\log_b(xy)=\log_bx+\log_by\) |
| Quotient | \(\log_b(x/y)=\log_bx-\log_by\) |
| Power | \(\log_b(x^r)=r\log_bx\) |
| One | \(\log_b1=0\) |
| Base | \(\log_bb=1\) |
| Exponential and logarithm | \(\log_b(b^x)=x\) |
| Logarithm then exponential | \(b^{\log_bx}=x\) |

Simplification example:

\[
\log_b\left(\frac{x^3\sqrt{y}}{z^2}\right)
=3\log_bx+\frac12\log_by-2\log_bz
\]

The conditions are \(x>0,y>0,z>0\), along with the valid base condition.

## 7. Change of base

Sometimes we know how to compute a logarithm in one base, but need the result in another base. The change-of-base formula allows converting to a convenient base.

For \(b>0,b\ne1\), \(x>0\), choosing a new base \(c>0,c\ne1\):

\[
\boxed{\log_bx=\frac{\log_cx}{\log_cb}}
\]

In particular, one can choose \(c=e\):

\[
\boxed{\log_bx=\frac{\ln x}{\ln b}}
\]

Or choose \(c=10\):

\[
\log_bx=\frac{\log x}{\log b}
\]

The denominator is nonzero because \(b\ne1\), so \(\log_cb\ne0\).

### Proof of the change-of-base formula

Let:

\[
y=\log_bx
\]

By definition:

\[
b^y=x
\]

Take the base-\(c\) logarithm of both sides:

\[
\log_c(b^y)=\log_cx
\]

Apply the power rule:

\[
y\log_cb=\log_cx
\]

It follows that:

\[
y=\frac{\log_cx}{\log_cb}
\]

Since \(y=\log_bx\), we obtain the change-of-base formula.

### Example: computing a base-2 logarithm using natural logarithms

We have:

\[
\log_2 12=\frac{\ln12}{\ln2}
\approx\frac{2.4849}{0.6931}
\approx3.585
\]

Reasonableness check: \(2^3=8<12<16=2^4\), so \(3<\log_2 12<4\). The approximate result 3.585 lies within this interval.

### Example: converting between bases

\[
\log_4 64=\frac{\log_2 64}{\log_2 4}
=\frac{6}{2}=3
\]

Because \(4^3=64\).

## 8. Some consequences of change of base

### Reciprocal base change

For \(a,b>0\), \(a,b\ne1\):

\[
\log_ab=\frac{1}{\log_ba}
\]

This is a consequence of the change-of-base formula:

\[
\log_ab=\frac{\ln b}{\ln a},\qquad
\log_ba=\frac{\ln a}{\ln b}
\]

### Logarithm with a power in the base

For \(b>0,b\ne1\), \(x>0\):

\[
\log_{b^m}x=\frac{1}{m}\log_bx
\]

with \(m\ne0\) and \(b^m\ne1\). This formula follows from:

\[
\log_{b^m}x=\frac{\ln x}{\ln(b^m)}
=\frac{\ln x}{m\ln b}
\]

### Iterated logarithms

For \(a,b>0\), \(a,b\ne1\), \(x>0\):

\[
\log_a(\log_bx)
\]

is defined in the set of real numbers only when:

\[
\log_bx>0
\]

One cannot ignore this condition merely because \(x>0\). The argument of the outer logarithm must also be positive.

## 9. Solving logarithmic equations

When solving a logarithmic equation, first determine the conditions so that every logarithm is well-defined. Only then transform the equation.

### Example 1: converting to exponential form

Solve:

\[
\log_2(x-1)=3
\]

Condition:

\[
x-1>0\Rightarrow x>1
\]

By the definition of logarithm:

\[
x-1=2^3=8
\]

It follows that \(x=9\). This value satisfies the condition, so the solution is:

\[
\boxed{x=9}
\]

### Example 2: using the product rule

Solve:

\[
\log_2x+\log_2(x-2)=3
\]

Condition:

\[
x>0,\quad x-2>0\Rightarrow x>2
\]

Combine the logarithms:

\[
\log_2(x(x-2))=3
\]

Convert to exponential form:

\[
x(x-2)=8
\]

\[
x^2-2x-8=0
\]

\[
(x-4)(x+2)=0
\]

The two algebraic roots are \(x=4\) and \(x=-2\), but the condition \(x>2\) only accepts \(x=4\).

## 10. Logarithmic inequalities and monotonicity direction

The direction of variation of a logarithm depends on its base:

- If \(b>1\), the function \(y=\log_bx\) is increasing on \((0,+\infty)\).
- If \(0<b<1\), the function \(y=\log_bx\) is decreasing on \((0,+\infty)\).

Therefore, when removing logarithms from both sides of an inequality, one must keep the inequality direction if \(b>1\), and reverse the direction if \(0<b<1\).

### Example with base greater than 1

Solve:

\[
\log_2(x+1)\le3
\]

Condition \(x+1>0\), i.e., \(x>-1\). Because base 2 is greater than 1:

\[
x+1\le2^3=8
\]

It follows that \(x\le7\). Combining with the condition:

\[
\boxed{-1<x\le7}
\]

### Example with base between 0 and 1

Solve:

\[
\log_{1/2}x> -2
\]

Condition: \(x>0\). Because \(0<1/2<1\), the logarithmic function is decreasing so the direction reverses:

\[
x<(1/2)^{-2}=4
\]

Combining with the condition:

\[
\boxed{0<x<4}
\]

A common mistake is always keeping the inequality direction without checking the base.

## 11. Logarithms in growth analysis

Logarithms help describe how many times a quantity must be multiplied or divided by the same ratio to reach a threshold.

### Number of halvings

Suppose the initial problem size is \(n\), and after each step the size is reduced by half. After \(k\) steps, the remaining size is:

\[
\frac{n}{2^k}
\]

To reduce down to 1:

\[
\frac{n}{2^k}=1
\]

It follows that:

\[
2^k=n\Rightarrow k=\log_2n
\]

Therefore, algorithms that repeatedly halve the data typically have a number of levels or steps proportional to \(\log_2n\).

### Change of base in complexity

For two fixed bases \(a,b>1\):

\[
\log_an=\frac{\log_bn}{\log_ba}
\]

Because \(\log_ba\) is a positive constant independent of \(n\):

\[
\log_an=\Theta(\log_bn)
\]

Hence, in asymptotic notation, the base of a logarithm does not change the growth class when the base is a constant greater than 1. Nevertheless, in concrete step count calculations, the base still matters.

For example, \(\log_2n\) and \(\log_{10}n\) differ by a constant factor:

\[
\log_2n=\frac{\log_{10}n}{\log_{10}2}
\]

### Logarithms grow slowly

As \(n\) grows, \(\log n\) grows more slowly than linear and positive polynomial functions. For instance:

\[
\log_2(1024)=10
\]

while \(n=1024\). This is why \(O(\log n)\) algorithms can usually handle very large inputs, provided the cost per step and other assumptions are appropriate.

## 12. Common mistakes

- **Ignoring the base condition:** the base must be positive and not equal to 1.
- **Ignoring the argument condition:** real logarithms only accept positive arguments.
- **Confusing the logarithm of a sum:** in general, \(\log_b(x+y)\ne\log_bx+\log_by\).
- **Confusing the product and quotient rules:** products produce addition of logarithms; quotients produce subtraction.
- **Bringing down the exponent incorrectly:** \(\log_b(x^r)=r\log_bx\), not \((\log_bx)^r\).
- **Changing base without the denominator:** \(\log_bx=\log_cx/\log_cb\), not merely \(\log_cx\).
- **Choosing a new base equal to 1:** the change-of-base formula requires \(c>0,c\ne1\).
- **Not checking solutions after transformation:** algebraic roots may violate the original domain conditions.
- **Forgetting monotonicity:** for \(0<b<1\), the logarithm is decreasing and inequalities reverse direction.
- **Assuming logarithms of all bases are identical:** different bases produce different values, even though logarithms with two fixed bases greater than 1 share the same asymptotic growth class.

## 13. Self-check

**Exercise 1.** Compute \(\log_2 64\).

Because \(2^6=64\):

\[
\log_2 64=6
\]

**Exercise 2.** Simplify \(\log_3(9x^2/y)\), for \(x,y>0\).

\[
\log_3 9+\log_3x^2-\log_3y
=2+2\log_3x-\log_3y
\]

**Exercise 3.** Write \(\log_5 12\) in terms of natural logarithms.

\[
\log_5 12=\frac{\ln12}{\ln5}
\]

**Exercise 4.** Solve \(\log_3(x+2)=2\).

Condition \(x>-2\). We have \(x+2=3^2=9\), so \(x=7\), which satisfies the condition.

**Exercise 5.** Solve \(\log_{1/3}x\ge2\).

Condition \(x>0\). Because \(0<1/3<1\), the logarithm is decreasing so:

\[
x\le(1/3)^2=\frac19
\]

Combining with the condition:

\[
0<x\le\frac19
\]

**Exercise 6.** Why do \(O(\log_2n)\) and \(O(\log_{10}n)\) represent the same growth class?

Because:

\[
\log_2n=\frac{\log_{10}n}{\log_{10}2}
\]

The two expressions differ only by a positive constant factor, so both belong to the class \(\Theta(\log n)\).

A logarithm is the inverse operation of an exponential function and has transformation rules based on the laws of exponents. When you master domain conditions, product, quotient, power, change-of-base rules, and monotonicity, you can simplify expressions, solve equations and inequalities, as well as understand why logarithms arise naturally in algorithm growth analysis.
