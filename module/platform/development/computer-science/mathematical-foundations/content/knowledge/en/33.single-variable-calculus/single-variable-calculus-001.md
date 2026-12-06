# Real-valued functions, domains, and graphs

In computer science, we often describe one quantity depending on another: memory usage depending on input size, running cost depending on the number of elements, or the position of an object depending on time. A **function** is the mathematical model that expresses that dependence. In single-variable calculus, we focus on functions whose inputs and outputs are real numbers.

To work accurately with a function, it is necessary to distinguish three concepts: the domain, which consists of the allowed inputs; the codomain, which is the set containing the outputs according to how we define the mapping; and the range (image), which consists of the outputs actually attained. A graph visually represents the input–output pairs, helping identify the domain, roots, symmetry, and behavior of the function.

## 1. Real-valued functions of a single variable

A **real-valued function of a single variable** is a mapping:

\[
\boxed{f:D\to\mathbb R}
\]

where \(D\subseteq\mathbb R\) is the domain. For each \(x\in D\), the function assigns exactly one real number \(f(x)\).

- \(x\): the independent variable or input.
- \(f(x)\): the function value at \(x\), or the corresponding output.
- \(D\): the domain.
- \(\mathbb R\): the codomain in the definition above.

Example:

\[
f(x)=2x+3,\qquad D=\mathbb R.
\]

For the input \(x=4\):

\[
f(4)=2\cdot4+3=11.
\]

The key point in the definition of a function is that each valid input has only one output. Several different inputs may yield the same output.

### 1.1. Functions and expressions

The expression \(2x+3\) is a formula. A function also includes a domain and a value-assignment rule. Two formulas can represent the same function if they have the same domain and produce the same value at every input in that domain.

Example:

\[
f(x)=\frac{x^2-1}{x-1}
\]

with domain \(D=\mathbb R\setminus\{1\}\). For all \(x\ne1\), we simplify:

\[
f(x)=x+1.
\]

However, the function \(g(x)=x+1\) with domain \(\mathbb R\) is not completely the same function as \(f\), because \(g\) is also defined at \(x=1\), whereas \(f\) is not.

## 2. Domain, codomain, and range

These three sets need to be distinguished:

1. **Domain** \(D\): the set of inputs that the function accepts.
2. **Codomain** \(C\): the set that we specify the output values belong to.
3. **Range** \(f(D)\): the outputs actually reached by the function.

For the mapping:

\[
f:D\to C,
\]

the range is:

\[
\boxed{f(D)=\{f(x)\mid x\in D\}\subseteq C.}
\]

Example:

\[
f:\mathbb R\to\mathbb R,\qquad f(x)=x^2.
\]

The domain is \(\mathbb R\) and the codomain is \(\mathbb R\), but the range is:

\[
f(\mathbb R)=[0,\infty).
\]

The function does not produce negative numbers, even though the codomain contains negative numbers.

### 2.1. Why does the codomain matter?

A value-assignment rule can be regarded as different mappings if we choose different codomains. For example, \(f(x)=x^2\) can be defined as:

\[
f:\mathbb R\to\mathbb R
\]

or:

\[
f:\mathbb R\to[0,\infty).
\]

The rule and the domain are the same, but the codomain is different. In the second definition, the function is surjective; in the first definition, the function is not surjective.

## 3. How to determine the domain from a formula

If a problem gives only a formula without specifying the domain, we usually choose the natural domain: all real numbers that make the expression meaningful in the real number system.

### 3.1. Polynomials

Every polynomial is defined for all real numbers:

\[
f(x)=x^3-2x+5
\quad\Rightarrow\quad D=\mathbb R.
\]

### 3.2. Rational functions

The denominator must be nonzero:

\[
f(x)=\frac{x+1}{x-3}
\quad\Rightarrow\quad D=\mathbb R\setminus\{3\}.
\]

Another example:

\[
g(x)=\frac{1}{x^2-4}.
\]

Condition:

\[
x^2-4\ne0
\iff x\ne-2,\ x\ne2.
\]

Thus:

\[
D=\mathbb R\setminus\{-2,2\}.
\]

### 3.3. Even-index roots

The expression under an even-index root must be nonnegative:

\[
f(x)=\sqrt{x-2}
\quad\Rightarrow\quad x-2\ge0.
\]

Therefore:

\[
D=[2,\infty).
\]

For odd-index roots, such as \(\sqrt[3]{x}\), all real numbers are accepted.

### 3.4. Logarithms

The argument of a logarithm must be positive:

\[
f(x)=\ln(x+4)
\quad\Rightarrow\quad x+4>0.
\]

Thus:

\[
D=(-4,\infty).
\]

For:

\[
g(x)=\ln(5-x^2),
\]

we need:

\[
5-x^2>0
\iff -\sqrt5<x<\sqrt5.
\]

### 3.5. Trigonometric functions

Some common conditions:

- \(\sin x\) and \(\cos x\) are defined for all \(x\in\mathbb R\).
- \(\tan x=\sin x/\cos x\) requires \(\cos x\ne0\), so \(x=\pi/2+k\pi\), with \(k\in\mathbb Z\), is excluded.
- \(\cot x=\cos x/\sin x\) requires \(\sin x\ne0\), so \(x=k\pi\), with \(k\in\mathbb Z\), is excluded.

### 3.6. Combining multiple conditions

Consider:

\[
f(x)=\frac{\sqrt{x-1}}{x-3}.
\]

We simultaneously need:

\[
x-1\ge0,\qquad x-3\ne0.
\]

It follows that:

\[
\boxed{D=[1,3)\cup(3,\infty).}
\]

The domain is the intersection of all necessary conditions.

### 3.7. Example using a sign chart

Consider:

\[
g(x)=\sqrt{\frac{x-1}{x+2}}.
\]

Condition:

\[
\frac{x-1}{x+2}\ge0,\qquad x\ne-2.
\]

The two critical points are \(-2\) and \(1\). Examine the sign on the intervals:

| Interval | \(x-1\) | \(x+2\) | Rational expression |
|---|---:|---:|---:|
| \((-\infty,-2)\) | negative | negative | positive |
| \((-2,1)\) | negative | positive | negative |
| \((1,\infty)\) | positive | positive | positive |

At \(x=1\), the rational expression equals 0 so it is included; at \(x=-2\), the denominator equals 0 so it is excluded. Therefore:

\[
\boxed{D=(-\infty,-2)\cup[1,\infty).}
\]

## 4. Graph of a function

The graph of a function \(f:D\to\mathbb R\) is the set of all points with coordinates \((x,f(x))\):

\[
\boxed{
G_f=\{(x,y)\in\mathbb R^2\mid x\in D,\ y=f(x)\}.
}
\]

The horizontal axis represents the input \(x\); the vertical axis represents the output \(y=f(x)\).

For example, for:

\[
f(x)=x^2,
\]

the graph is an upward-opening parabola with vertex at \((0,0)\).

### 4.1. The vertical line test

A curve in the plane is the graph of a function \(y=f(x)\) when every vertical line \(x=c\) intersects the curve at most once.

If there is a vertical line that intersects the curve at two different points, then the same input \(x\) corresponds to two values of \(y\), so that curve does not represent a real-valued function of a single variable of the form \(y=f(x)\).

For example, the circle:

\[
x^2+y^2=1
\]

is not the graph of a single function \(y=f(x)\) over the entire circle because for many values \(x\in(-1,1)\), there are two values of \(y\):

\[
y=\pm\sqrt{1-x^2}.
\]

We can split the circle into two halves, each of which is the graph of a function.

## 5. Reading information from a graph

A graph makes it possible to recognize many important features.

### 5.1. Axis intercepts

- The vertical-axis intercept (if \(0\in D\)) is \((0,f(0))\).
- The horizontal-axis intercepts are the points \((x,0)\) satisfying:
  \[
  f(x)=0.
  \]

Solutions of the equation \(f(x)=0\) are also called roots or zeros of the function.

Example:

\[
f(x)=x^2-4=(x-2)(x+2).
\]

The graph intersects the horizontal axis at:

\[
(-2,0),\qquad(2,0).
\]

The vertical-axis intercept is:

\[
(0,-4).
\]

### 5.2. Evenness and oddness

The domain must be symmetric about 0 to examine evenness/oddness under the standard definition.

- A function is **even** if:
  \[
  f(-x)=f(x)
  \]
  for all \(x\) in the domain. Its graph is symmetric across the vertical axis.
- A function is **odd** if:
  \[
  f(-x)=-f(x).
  \]
  Its graph is symmetric about the origin.

Example:

\[
f(x)=x^2
\]

is an even function, whereas:

\[
g(x)=x^3
\]

is an odd function.

### 5.3. Increasing and decreasing

A function \(f\) is increasing on an interval \(I\) if for all \(x_1,x_2\in I\):

\[
x_1<x_2\Rightarrow f(x_1)\le f(x_2).
\]

The function is strictly increasing if \(\le\) is replaced by \(<\). Decreasing functions are defined similarly with the inequality direction reversed.

For example, \(f(x)=2x+1\) is strictly increasing on \(\mathbb R\), whereas \(g(x)=-3x+2\) is strictly decreasing on \(\mathbb R\).

### 5.4. Visual maxima and minima

A point on a graph may be the highest peak or lowest valley in a neighborhood. Such points suggest local maxima or local minima. To determine and prove extrema systematically, we will use derivatives in the following lessons.

## 6. Some basic graphs

Basic functions are the templates commonly used to construct and recognize more complex functions.

| Function | Domain | Range |
|---|---|---|
| \(f(x)=c\) | \(\mathbb R\) | \(\{c\}\) |
| \(f(x)=x\) | \(\mathbb R\) | \(\mathbb R\) |
| \(f(x)=x^2\) | \(\mathbb R\) | \([0,\infty)\) |
| \(f(x)=x^3\) | \(\mathbb R\) | \(\mathbb R\) |
| \(f(x)=|x|\) | \(\mathbb R\) | \([0,\infty)\) |
| \(f(x)=\sqrt{x}\) | \([0,\infty)\) | \([0,\infty)\) |
| \(f(x)=1/x\) | \(\mathbb R\setminus\{0\}\) | \(\mathbb R\setminus\{0\}\) |
| \(f(x)=e^x\) | \(\mathbb R\) | \((0,\infty)\) |
| \(f(x)=\ln x\) | \((0,\infty)\) | \(\mathbb R\) |
| \(f(x)=\sin x\) | \(\mathbb R\) | \([-1,1]\) |
| \(f(x)=\cos x\) | \(\mathbb R\) | \([-1,1]\) |

### 6.1. Absolute value function

\[
f(x)=|x|=
\begin{cases}
x,&x\ge0,\\
-x,&x<0.
\end{cases}
\]

The graph has a V shape, with its vertex at the origin, symmetric across the vertical axis. The function is nonnegative and attains a minimum value of 0.

### 6.2. Reciprocal function

\[
f(x)=\frac1x.
\]

Both the domain and the range are:

\[
\mathbb R\setminus\{0\}.
\]

The graph consists of two branches in the first and third quadrants. The coordinate axes are asymptotes of the graph.

### 6.3. Exponential and logarithmic functions

Exponential function:

\[
f(x)=a^x,\qquad a>0,\ a\ne1.
\]

The function has domain \(\mathbb R\) and range \((0,\infty)\). If \(a>1\), the function is increasing; if \(0<a<1\), the function is decreasing.

Logarithm:

\[
g(x)=\log_a x
\]

is the inverse of \(a^x\), with domain \((0,\infty)\) and range \(\mathbb R\).

## 7. Graph transformations

From the graph \(y=f(x)\), we can deduce the graphs of related functions without constructing them from scratch.

### 7.1. Vertical translation

\[
g(x)=f(x)+b.
\]

The graph shifts up by \(b\) units if \(b>0\), or down by \(|b|\) units if \(b<0\).

### 7.2. Horizontal translation

\[
g(x)=f(x-a).
\]

The graph shifts right by \(a\) units if \(a>0\); it shifts left if \(a<0\).

### 7.3. Reflection across axes

- \(g(x)=-f(x)\): reflects the graph across the horizontal axis.
- \(g(x)=f(-x)\): reflects the graph across the vertical axis.

### 7.4. Scaling

- \(g(x)=cf(x)\): multiplies the vertical coordinate by \(c\). If \(|c|>1\), it stretches vertically; if \(0<|c|<1\), it compresses vertically. If \(c<0\), there is also a reflection across the horizontal axis.
- \(g(x)=f(cx)\), with \(c\ne0\): scales horizontally by a factor of \(1/|c|\); if \(c<0\), there is simultaneously a reflection across the vertical axis.

For example, from \(f(x)=x^2\), the graph of:

\[
g(x)=(x-2)^2+3
\]

is a parabola shifted right 2 units and up 3 units, with vertex \((2,3)\).

## 8. Piecewise functions

A function can be defined by different formulas on different parts of its domain:

\[
f(x)=
\begin{cases}
x+2,&x<0,\\
x^2,&x\ge0.
\end{cases}
\]

The domain is \(\mathbb R\). When evaluating, one must choose the right formula according to the condition:

\[
f(-1)=1,\qquad f(2)=4.
\]

At \(x=0\), the second branch applies and \(f(0)=0\). On the graph, the point \((0,0)\) is included; the first branch approaches the value 2 as \(x\) approaches 0 from the left but does not include the point \(x=0\).

Piecewise functions are useful when modeling threshold-based rules, such as tiered usage fees, tax brackets, or costs with a minimum charge.

## 9. Function composition and domain

Given two functions:

\[
f:A\to\mathbb R,\qquad g:B\to\mathbb R.
\]

The composite function \(g\circ f\) is defined by:

\[
(g\circ f)(x)=g(f(x)).
\]

For the composite function to be defined, \(x\) must belong to the domain of \(f\), and at the same time \(f(x)\) must belong to the domain of \(g\):

\[
\boxed{
D_{g\circ f}
=\{x\in D_f\mid f(x)\in D_g\}.
}
\]

Example:

\[
f(x)=x^2,\qquad g(u)=\sqrt{u-1}.
\]

Then:

\[
(g\circ f)(x)=\sqrt{x^2-1}.
\]

Condition:

\[
x^2-1\ge0
\iff x\le-1\text{ or }x\ge1.
\]

Thus:

\[
D_{g\circ f}=(-\infty,-1]\cup[1,\infty).
\]

Function composition is not commutative in general:

\[
g\circ f\ne f\circ g.
\]

## 10. Injective, surjective, and inverse functions

These properties describe how a function maps its domain to its codomain.

### 10.1. Injective functions (one-to-one)

A function \(f:D\to C\) is **one-to-one** (injective) if:

\[
f(x_1)=f(x_2)\Rightarrow x_1=x_2.
\]

In other words, two different inputs cannot give the same output.

For example, \(f(x)=2x+1\) on \(\mathbb R\) is one-to-one. The function \(g(x)=x^2\) on \(\mathbb R\) is not one-to-one because:

\[
g(2)=g(-2)=4.
\]

### 10.2. Surjective functions (onto)

A function \(f:D\to C\) is **surjective** if for every element \(y\in C\) there exists at least one \(x\in D\) such that:

\[
f(x)=y.
\]

Equivalently:

\[
f(D)=C.
\]

For example, \(f(x)=x^3\) from \(\mathbb R\) to \(\mathbb R\) is surjective; \(g(x)=x^2\) from \(\mathbb R\) to \(\mathbb R\) is not surjective because it does not take negative values.

### 10.3. Bijective functions and inverse functions

A function that is both injective and surjective is called **bijective**. Then there exists an inverse function:

\[
f^{-1}:C\to D
\]

satisfying:

\[
f^{-1}(f(x))=x,\qquad
f(f^{-1}(y))=y.
\]

Example:

\[
f(x)=2x+3,\qquad f:\mathbb R\to\mathbb R.
\]

Set \(y=2x+3\) and solve for \(x\):

\[
x=\frac{y-3}{2}.
\]

Thus:

\[
f^{-1}(y)=\frac{y-3}{2}.
\]

The graph of \(f^{-1}\) is the reflection of the graph of \(f\) across the line \(y=x\).

## 11. Application examples in computer science

### 11.1. Cost as a function of input size

Suppose an algorithm processing \(n\) elements has the cost model:

\[
T(n)=3n^2+2n+10.
\]

In the context of numbers of elements, the meaningful domain is usually:

\[
n\in\mathbb Z_{\ge0},
\]

rather than all real numbers. The formula can be viewed as a function on \(\mathbb R\), but the practical input model uses only nonnegative integers.

Value:

\[
T(10)=3\cdot100+20+10=330.
\]

Distinguishing the mathematical domain from the practical input domain helps avoid applying a model outside its valid scope.

### 11.2. Memory as a function of data size

Suppose a structure requires:

\[
M(n)=64n+128
\]

bytes to store \(n\) records. The function describes a linear relationship between the number of records and storage size. The natural input domain is the nonnegative integers.

### 11.3. Value normalization

A linear transformation:

\[
f(x)=\frac{x-a}{b-a},\qquad b\ne a
\]

can map values in the interval \([a,b]\) to \([0,1]\). If \(a\le x\le b\), we have:

\[
0\le f(x)\le1.
\]

The input domain and the condition \(b\ne a\) must be stated clearly. If \(a=b\), the formula is undefined due to a zero denominator.

### 11.4. Hash functions and arithmetic models

A hash function can be modeled as a mapping from a key set into an index set:

\[
h:K\to\{0,1,\ldots,m-1\}.
\]

This is a function on a discrete set, not a real-valued function of a single variable in the sense of calculus. Even so, the language of domain, codomain, and image still helps accurately describe the key space, the possible slots, and the indices that are actually used.

## 12. Workflow for analyzing a function

When encountering a new function, one can follow this sequence:

1. **State the definition:** formula, piecewise rule, or mapping.
2. **Determine the domain:** find conditions for nonzero denominators, nonnegative even-index roots, positive logarithm arguments, and other constraints.
3. **Identify the codomain:** state clearly which set the outputs are regarded as belonging to.
4. **Find the range:** examine the values that the function actually attains.
5. **Compute a few values:** choose representative inputs to verify the rule.
6. **Find intercepts:** solve \(f(x)=0\) and compute \(f(0)\) if applicable.
7. **Examine symmetry and monotonicity:** check even/odd, increasing/decreasing, and graphical features.
8. **Sketch or read the graph:** use a table of values, special points, and transformations.
9. **Check the context:** does the mathematical domain match the practical inputs of the problem?

## 13. Common mistakes

| Mistake | Why it is wrong | How to fix it |
|---|---|---|
| Confusing domain with range | One set contains inputs, the other contains attained outputs | Write out \(D\) and \(f(D)\) clearly |
| Assuming the codomain always equals the range | A function is not necessarily surjective | Distinguish codomain and image |
| Forgetting to exclude points that make the denominator 0 | Division is undefined at those points | Solve the nonzero-denominator condition |
| Allowing even-index roots to take negative numbers | There is no corresponding real value | Require the radicand to be nonnegative |
| Allowing logarithms to have argument equal to 0 | A logarithm is only defined for positive arguments | Use the strict condition \(>0\) |
| Simplifying an expression and automatically adding back excluded points | Simplification does not restore an initially undefined point | Keep the domain of the original expression |
| Assuming every curve is the graph of a function \(y=f(x)\) | One input may have multiple outputs | Use the vertical line test |
| Confusing \(f(x-a)\) with shifting left by \(a\) | The sign in the argument is opposite to the shift direction | Check using a characteristic point |
| Treating \(f^{-1}(x)\) as \(1/f(x)\) | Inverse function and reciprocal value are two different concepts | Distinguish \(f^{-1}\) and \(1/f\) |
| Treating a cost function over real numbers while forgetting integer inputs | The model may accept values with no practical meaning | Specify the input domain of the problem |

## 14. Self-check exercises

**Question 1.** Define a real-valued function of a single variable. Why can one input not have two outputs?

**Question 2.** Distinguish the domain, codomain, and range of a function.

**Question 3.** Find the domain of:

\[
f(x)=\frac{\sqrt{x+2}}{x-1}.
\]

**Question 4.** Find the domain of:

\[
g(x)=\ln(9-x^2).
\]

**Question 5.** What is the range of the function \(f(x)=x^2\), \(f:\mathbb R\to\mathbb R\)? Is it surjective?

**Question 6.** Use the vertical line test to explain why the circle \(x^2+y^2=4\) is not the graph of a single function \(y=f(x)\) over the entire circle.

**Question 7.** Is the function \(f(x)=x^3\) even, odd, or neither?

**Question 8.** By what transformations is the graph of \(y=(x+1)^2-2\) obtained from \(y=x^2\)?

**Question 9.** Find the domain of the composite function \(h(x)=\sqrt{x^2-4}\).

**Question 10.** Find the inverse function of \(f(x)=5x-2\), where both domain and codomain are \(\mathbb R\).

### Answer hints

1. A function is a mapping that assigns exactly one output value to each input in its domain.
2. The domain is the set of inputs; the codomain is the set containing outputs according to the mapping definition; the range is the outputs actually attained.
3. Conditions \(x+2\ge0\) and \(x-1\ne0\). The domain is \([-2,1)\cup(1,\infty)\).
4. \(9-x^2>0\), so \(-3<x<3\).
5. Range \([0,\infty)\); not surjective onto \(\mathbb R\).
6. At \(x=0\), the circle has \(y=2\) and \(y=-2\), so a vertical line intersects it at two points.
7. An odd function because \(f(-x)=(-x)^3=-x^3=-f(x)\).
8. Shift the graph \(y=x^2\) left 1 unit and down 2 units.
9. \(x^2-4\ge0\), so \(D=(-\infty,-2]\cup[2,\infty)\).
10. \(y=5x-2\Rightarrow x=(y+2)/5\), so \(f^{-1}(x)=(x+2)/5\).

## Conclusion

A real-valued function of a single variable assigns exactly one real output to each input in its domain. The domain, codomain, and range are three distinct components and must be stated clearly when modeling. The graph is the set of points \((x,f(x))\), which helps read intercepts, symmetry, monotonicity, and other features. Determining the domain from conditions on rational expressions, roots, logarithms, and trigonometric functions is the first step before computing or graphing. These concepts provide the foundational language for studying limits, continuity, and derivatives, while also helping accurately describe input–output relationships in computer science.
