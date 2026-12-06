# Multivariable limits, continuity, and approach paths

In single-variable calculus, when \(x\) approaches \(a\), we can approach \(a\) from the left or from the right. For multivariable functions, a point can be approached along infinitely many different directions, curves, and ways of moving. Therefore, to determine the limit at a point, we must examine the behavior of the function as the input variables approach that point from every possible direction.

The concept of a **multivariable limit** describes the value that a function approaches as the input approaches a point, independent of the approach path. **Continuity** requires that this limit exist and equal the value of the function at the point under consideration. This is the foundation for studying partial derivatives, gradients, optimization, and models with multiple inputs.

The lesson presents neighborhoods and limits in multidimensional spaces; the epsilon-delta definition and sequential criterion; how to use approach paths to disprove a limit; polar coordinate and squeeze theorem techniques to prove limits; limit laws; and then defines continuity, classifies discontinuities, and applies these ideas to computational models.

## 1. Multivariable functions and the point under consideration

A real-valued function of two variables typically has the form:

\[
f:D\subseteq\mathbb{R}^2\to\mathbb{R},\qquad
(x,y)\mapsto f(x,y)
\]

The function takes an input pair \((x,y)\) and returns a real value. More generally:

\[
f:D\subseteq\mathbb{R}^n\to\mathbb{R}^m
\]

In this lesson, most examples use two-variable scalar functions \(f:\mathbb{R}^2\to\mathbb{R}\), but the definitions extend to multidimensional spaces.

A point \(a=(a_1,a_2)\) can be approached in many ways. For example, as \((x,y)\to(0,0)\), one can:

- move along the \(x\)-axis, i.e., \(y=0\);
- move along the \(y\)-axis, i.e., \(x=0\);
- move along a straight line \(y=mx\);
- move along the parabola \(y=x^2\);
- move along a more complex curve.

The limit exists only when the function approaches the same value along every valid approach.

## 2. Distance and neighborhoods in \(\mathbb{R}^2\)

The Euclidean distance between two points \((x,y)\) and \((a,b)\) is:

\[
\boxed{
d((x,y),(a,b))
=\sqrt{(x-a)^2+(y-b)^2}
}
\]

Euclidean norm notation of the difference vector:

\[
\|(x,y)-(a,b)\|
=\sqrt{(x-a)^2+(y-b)^2}
\]

An **open neighborhood of radius \(\delta\)** around the point \((a,b)\) is the set of points satisfying:

\[
\sqrt{(x-a)^2+(y-b)^2}<\delta
\]

with \(\delta>0\). Geometrically, this set is an open disk centered at \((a,b)\) with radius \(\delta\).

In \(\mathbb{R}^n\), we use the Euclidean norm:

\[
\|x-a\|_2=
\sqrt{\sum_{i=1}^{n}(x_i-a_i)^2}
\]

The neighborhood of radius \(\delta\) is the open ball:

\[
B_\delta(a)=\{x\in\mathbb{R}^n:\|x-a\|_2<\delta\}
\]

To consider the limit at \(a\), we remove the point \(a\) itself from the neighborhood. The remaining set is called a **punctured neighborhood**:

\[
B_\delta(a)\setminus\{a\}
\]

This is important because a limit describes behavior when approaching a point, not necessarily depending on the function's value right at that point.

## 3. Definition of multivariable limits

Let \(f:D\subseteq\mathbb{R}^n\to\mathbb{R}\), and let \(a\) be a limit point (accumulation point) of the domain \(D\). We say:

\[
\lim_{x\to a}f(x)=L
\]

if for every \(\varepsilon>0\), there exists \(\delta>0\) such that every \(x\in D\) satisfying:

\[
0<\|x-a\|<\delta
\]

satisfies:

\[
|f(x)-L|<\varepsilon
\]

Written in full:

\[
\boxed{
\forall\varepsilon>0,\ \exists\delta>0:
0<\|x-a\|<\delta
\Rightarrow |f(x)-L|<\varepsilon
}
\]

For a two-variable function at \((a,b)\):

\[
\lim_{(x,y)\to(a,b)}f(x,y)=L
\]

means:

\[
\forall\varepsilon>0,\ \exists\delta>0:
\]

\[
0<\sqrt{(x-a)^2+(y-b)^2}<\delta
\]

implies:

\[
|f(x,y)-L|<\varepsilon
\]

### Meaning of the two quantities \(\varepsilon\) and \(\delta\)

- \(\varepsilon\) specifies the maximum allowable deviation for the output.
- \(\delta\) specifies the radius of the input region sufficiently close to the point under consideration.
- For each output precision \(\varepsilon\), we must find a suitable radius \(\delta\).
- \(\delta\) may depend on \(\varepsilon\), but must not depend on the specific approach path.

The last point is an important difference between single-variable and multivariable limits: a single radius \(\delta\) must control all directions simultaneously.

## 4. A limit does not depend on the value at the point

Consider the function:

\[
f(x,y)=
\begin{cases}
x+y,&(x,y)\ne(0,0)\\
7,&(x,y)=(0,0)
\end{cases}
\]

As \((x,y)\to(0,0)\) with \((x,y)\ne(0,0)\), we have:

\[
x+y\to0
\]

so the limit equals 0. The value \(f(0,0)=7\) does not change the limit.

This example illustrates that the limit at a point and the value of the function at that point are two different pieces of information. For the function to be continuous, they must be equal.

## 5. Uniqueness of limits

If the limit of a function at a point exists, then that limit is unique.

Suppose:

\[
\lim_{x\to a}f(x)=L_1,\qquad
\lim_{x\to a}f(x)=L_2
\]

If \(L_1\ne L_2\), choose:

\[
\varepsilon=\frac{|L_1-L_2|}{3}>0
\]

By the definition of a limit, when \(x\) is sufficiently close to \(a\) but different from \(a\), we simultaneously have:

\[
|f(x)-L_1|<\varepsilon
\]

and:

\[
|f(x)-L_2|<\varepsilon
\]

By the triangle inequality:

\[
|L_1-L_2|
\le|L_1-f(x)|+|f(x)-L_2|
<2\varepsilon
\]

But \(2\varepsilon=2|L_1-L_2|/3<|L_1-L_2|\), a contradiction. Therefore \(L_1=L_2\).

## 6. Sequential criterion (Heine)

One way to test a multivariable limit is to use sequences of points approaching the point under consideration.

**Sequential criterion.** We have:

\[
\lim_{x\to a}f(x)=L
\]

if and only if for every sequence \(x_k\in D\setminus\{a\}\) satisfying \(x_k\to a\), we have:

\[
\boxed{f(x_k)\to L}
\]

That means regardless of which sequence is chosen to approach \(a\), the function values on that sequence must approach the same \(L\).

### Using the sequential criterion to disprove a limit

If we find two sequences both approaching \(a\) whose function values approach two different limits, the multivariable limit does not exist.

This method is often easier than directly negating the epsilon-delta definition.

For example, consider:

\[
f(x,y)=\frac{xy}{x^2+y^2}
\]

with \((x,y)\ne(0,0)\).

Choose the first sequence:

\[
(x_k,y_k)=\left(\frac1k,0\right)
\]

We have:

\[
f(x_k,y_k)=0
\]

so the limit along this sequence is 0.

Choose the second sequence:

\[
(u_k,v_k)=\left(\frac1k,\frac1k\right)
\]

We have:

\[
f(u_k,v_k)
=\frac{1/k^2}{1/k^2+1/k^2}
=\frac12
\]

Both sequences approach \((0,0)\), but the function values approach two different numbers. Therefore:

\[
\boxed{
\lim_{(x,y)\to(0,0)}
\frac{xy}{x^2+y^2}
\text{ does not exist}
}
\]

## 7. Testing along approach paths

In practice, we often substitute a relation between \(x\) and \(y\) to obtain a single-variable expression.

### Straight lines through the origin

Set:

\[
y=mx
\]

where \(m\) is a constant. For the function in the previous example:

\[
f(x,mx)
=\frac{mx^2}{x^2+m^2x^2}
=\frac{m}{1+m^2}
\]

The value depends on \(m\). For instance:

- \(m=0\) gives the value 0.
- \(m=1\) gives the value \(1/2\).
- \(m=-1\) gives the value \(-1/2\).

Because different lines give different results, the limit does not exist.

### Curves may also be necessary

Straight lines do not always detect path dependence. Consider:

\[
g(x,y)=\frac{x^2y}{x^4+y^2}
\]

with \((x,y)\ne(0,0)\).

Along the path \(y=0\):

\[
g(x,0)=0
\]

Along the parabola \(y=x^2\):

\[
g(x,x^2)
=\frac{x^2\cdot x^2}{x^4+x^4}
=\frac12
\]

Thus the limit does not exist.

### Important facts about path testing

- Two paths giving two different limits are sufficient to conclude that the limit does not exist.
- Multiple paths giving the same value are still not sufficient to prove that the limit exists.
- There are infinitely many curves and sequences approaching a point; one cannot prove existence simply by testing finitely many paths.
- To prove existence, one needs an argument that controls all directions, such as inequalities, the squeeze theorem, or the epsilon-delta definition.

## 8. Polar coordinates in two-variable limits

When examining a limit at the origin \((0,0)\), polar coordinates often help represent every point other than the origin in the form:

\[
x=r\cos\theta,\qquad
y=r\sin\theta
\]

with:

\[
r=\sqrt{x^2+y^2}>0
\]

As \((x,y)\to(0,0)\), we have \(r\to0^+\). The angle \(\theta\) represents the direction of approach.

If after changing coordinates, the expression has the form:

\[
f(r,\theta)=r^\alpha h(r,\theta)
\]

and we can show that \(|h(r,\theta)|\le C\) with a constant \(C\) independent of \(\theta\) when \(r\) is sufficiently small, while \(\alpha>0\), then:

\[
|f(r,\theta)|\le Cr^\alpha\to0
\]

Therefore the limit equals 0.

What must be checked is that the bound must be uniform in the angle. Merely seeing \(f(r,\theta)\to0\) for each fixed angle is not enough, because the angle can vary with \(r\) along an approach path.

### Proof example using polar coordinates

Consider:

\[
f(x,y)=\frac{x^2y}{x^2+y^2}
\]

with \((x,y)\ne(0,0)\).

Substitute polar coordinates:

\[
x=r\cos\theta,\qquad y=r\sin\theta
\]

We obtain:

\[
\begin{aligned}
f(r,\theta)
&=\frac{r^2\cos^2\theta\cdot r\sin\theta}{r^2}\\
&=r\cos^2\theta\sin\theta
\end{aligned}
\]

Since:

\[
|\cos^2\theta\sin\theta|\le1
\]

we have:

\[
|f(r,\theta)|\le r
\]

As \(r\to0\), the right-hand side approaches 0. By the squeeze theorem:

\[
\boxed{
\lim_{(x,y)\to(0,0)}
\frac{x^2y}{x^2+y^2}=0
}
\]

The function value at the origin can be defined as 0 to form a continuous extension.

## 9. The squeeze theorem

If there exist functions \(g,h\) such that in a punctured neighborhood of \(a\):

\[
g(x)\le f(x)\le h(x)
\]

and:

\[
\lim_{x\to a}g(x)
=\lim_{x\to a}h(x)=L
\]

then:

\[
\boxed{\lim_{x\to a}f(x)=L}
\]

With absolute values, if:

\[
|f(x)|\le g(x)
\]

and \(g(x)\to0\), then \(f(x)\to0\).

### Example

Consider:

\[
f(x,y)=\frac{x^2y^2}{x^2+y^2}
\]

with \((x,y)\ne(0,0)\).

We have:

\[
0\le \frac{x^2y^2}{x^2+y^2}
\]

On the other hand:

\[
y^2\le x^2+y^2
\]

so:

\[
0\le \frac{x^2y^2}{x^2+y^2}\le x^2
\]

As \((x,y)\to(0,0)\), \(x^2\to0\). By the squeeze theorem:

\[
\boxed{
\lim_{(x,y)\to(0,0)}
\frac{x^2y^2}{x^2+y^2}=0
}
\]

This proof controls all approach paths simultaneously.

## 10. Limit laws

If:

\[
\lim_{x\to a}f(x)=L,\qquad
\lim_{x\to a}g(x)=M
\]

then, for expressions defined in a suitable punctured neighborhood:

### Sum and difference

\[
\lim_{x\to a}(f(x)\pm g(x))=L\pm M
\]

### Constant multiple

\[
\lim_{x\to a}cf(x)=cL
\]

### Product

\[
\lim_{x\to a}f(x)g(x)=LM
\]

### Quotient

If \(M\ne0\), then:

\[
\lim_{x\to a}\frac{f(x)}{g(x)}=\frac{L}{M}
\]

### Powers and continuous functions

If \(h\) is continuous at \(L\), then:

\[
\lim_{x\to a}h(f(x))=h(L)
\]

These laws apply to multivariable limits similarly to single-variable calculus. However, before applying the laws, one must ensure that the component limits actually exist in the multivariable sense.

### Example of simplifying an expression

Consider:

\[
f(x,y)=\frac{x^2-y^2}{x-y}
\]

on the domain \(x\ne y\). We factor:

\[
x^2-y^2=(x-y)(x+y)
\]

so for \(x\ne y\):

\[
f(x,y)=x+y
\]

Therefore:

\[
\lim_{(x,y)\to(0,0)}f(x,y)=0
\]

The simplification is valid on the punctured domain where the original expression is defined. The original function does not need to be defined at the exact point under consideration.

## 11. Iterated limits do not replace multivariable limits

For a two-variable function, one can compute iterated limits in two orders:

\[
\lim_{x\to a}\left(\lim_{y\to b}f(x,y)\right)
\]

and:

\[
\lim_{y\to b}\left(\lim_{x\to a}f(x,y)\right)
\]

The two iterated limits can differ. Even when they are equal, that is not sufficient to conclude that the two-variable limit exists.

### Example

Consider:

\[
f(x,y)=\frac{xy}{x^2+y^2}
\]

on the domain excluding the origin.

For fixed \(x\ne0\):

\[
\lim_{y\to0}f(x,y)=0
\]

so the iterated limit in the order \(y\) first then \(x\) is 0. Similarly, the iterated limit in the order \(x\) first then \(y\) also equals 0.

However, along the line \(y=x\):

\[
f(x,x)=\frac12
\]

so the two-variable limit at the origin does not exist.

Iterated limits examine a special sequential order of approach; multivariable limits must control every way of approaching the point.

## 12. Continuity at a point

A function \(f:D\subseteq\mathbb{R}^n\to\mathbb{R}\) is called **continuous at \(a\in D\)** if:

1. \(f(a)\) is defined.
2. \(\lim_{x\to a}f(x)\) exists.
3. The limit equals the function value:

\[
\boxed{\lim_{x\to a}f(x)=f(a)}
\]

Equivalently, for every \(\varepsilon>0\), there exists \(\delta>0\) such that:

\[
x\in D,\quad \|x-a\|<\delta
\]

implies:

\[
|f(x)-f(a)|<\varepsilon
\]

In the definition of continuity, we do not need the condition \(x\ne a\), because at \(x=a\) the inequality holds trivially.

A function is continuous on a set if it is continuous at every point of that set, in the relative topology of the domain.

## 13. Examples of continuity

### Polynomial functions

Every multivariable polynomial function is continuous on the entire Euclidean domain. For example:

\[
f(x,y)=x^2+3xy-y^2+4
\]

is continuous at every \((a,b)\in\mathbb{R}^2\).

Because coordinate functions are continuous, and sums and products of continuous functions remain continuous.

### Rational functions

A rational function:

\[
f(x,y)=\frac{p(x,y)}{q(x,y)}
\]

is continuous at every point where \(p,q\) are continuous and \(q(x,y)\ne0\).

Example:

\[
f(x,y)=\frac{x+y}{x^2+y^2+1}
\]

is continuous on all of \(\mathbb{R}^2\), because the denominator is always positive.

### Composite functions

If \(g:\mathbb{R}^n\to\mathbb{R}^m\) is continuous at \(a\), and \(h:\mathbb{R}^m\to\mathbb{R}^k\) is continuous at \(g(a)\), then the composite function \(h\circ g\) is continuous at \(a\).

Example:

\[
F(x,y)=\exp(x^2+y^2)
\]

is continuous because \(x^2+y^2\) is continuous and the exponential function is continuous.

## 14. Sequential criterion for continuity

A function \(f\) is continuous at \(a\) if and only if for every sequence \(x_k\in D\) satisfying \(x_k\to a\), we have:

\[
\boxed{f(x_k)\to f(a)}
\]

This criterion is often convenient when analyzing sequences of points or working with numerical algorithms.

For example, if an algorithm generates an input sequence \(x_k\to a\), continuity guarantees the output \(f(x_k)\to f(a)\). Conversely, if there is a sequence approaching \(a\) whose output does not approach \(f(a)\), the function is not continuous at \(a\).

## 15. Continuity in each variable separately does not guarantee multivariable continuity

A function can be continuous in \(x\) when \(y\) is held fixed and continuous in \(y\) when \(x\) is held fixed, yet still fail to be jointly continuous at the point.

Consider:

\[
f(x,y)=
\begin{cases}
\dfrac{xy}{x^2+y^2},&(x,y)\ne(0,0)\\
0,&(x,y)=(0,0)
\end{cases}
\]

When holding \(y=0\), the function in \(x\) at the origin equals 0. When holding \(x=0\), the function in \(y\) at the origin also equals 0. Both resulting single-variable functions are continuous at 0.

But along the line \(y=x\):

\[
f(x,x)=\frac12
\]

so the function is not continuous at the origin.

Therefore, separate continuity in each variable is weaker than joint continuity in the input vector.

## 16. Common types of discontinuities

In multiple variables, the structure of discontinuities can be more complex than in the single-variable case. Some basic situations:

### Removable discontinuity

If the limit at \(a\) exists and is finite, but \(f(a)\) is undefined or differs from the limit, one can reassign the value at \(a\) to equal the limit to form a continuous extension.

Example:

\[
f(x,y)=\frac{x^2y^2}{x^2+y^2}
\]

is undefined at the origin according to the original expression, but its limit equals 0. Additionally defining \(f(0,0)=0\) creates a function continuous at the origin.

### Discontinuity due to nonexistence of the limit

If two approach paths yield two different limit values, the limit does not exist and cannot be fixed by merely assigning a value at the point.

Example:

\[
\frac{xy}{x^2+y^2}
\]

gives 0 along the \(x\)-axis and \(1/2\) along the line \(y=x\).

### Oscillation when approaching a point

A function can oscillate faster and faster as the input approaches the point. In that case the limit may fail to exist even though no two simple paths are immediately obvious.

For example, a function depending on \(1/(x^2+y^2)\) through a trigonometric function can oscillate infinitely as \((x,y)\to(0,0)\). One must analyze using sequences or the definition of limits to conclude.

## 17. Continuity on a set and important properties

If \(f,g\) are continuous at \(a\), then:

- \(f+g\) is continuous at \(a\).
- \(cf\) is continuous at \(a\) for a constant \(c\).
- \(fg\) is continuous at \(a\).
- \(f/g\) is continuous at \(a\) if \(g(a)\ne0\).
- Compositions of continuous functions remain continuous at corresponding points.

An important consequence: if \(f\) is continuous on a compact set \(K\subset\mathbb{R}^n\), then \(f\) attains its maximum and minimum values on \(K\) (the extreme value theorem).

In \(\mathbb{R}^n\), a closed and bounded set is compact. This result is the foundation for proving the existence of an optimal solution on a closed, bounded domain.

If the domain is not compact, a continuous function need not attain a maximum or minimum. For example, \(f(x)=x\) is continuous on the open interval \((0,1)\) but does not attain a maximum or minimum value on that interval.

## 18. Connection to partial derivatives and differentiability

Continuity is a weaker concept than differentiability. In multiple variables, differentiability at a point requires the function to have a good linear approximation around that point.

If \(f:\mathbb{R}^n\to\mathbb{R}\) is differentiable at \(a\), then \(f\) is continuous at \(a\). The converse is false: a continuous function can have a sharp corner or lack a linear approximation at a point.

The existence of all partial derivatives at a point also does not automatically guarantee that the function is continuous or differentiable at that point.

Example:

\[
f(x,y)=
\begin{cases}
\dfrac{xy}{x^2+y^2},&(x,y)\ne(0,0)\\
0,&(x,y)=(0,0)
\end{cases}
\]

The partial derivatives at the origin along each axis can be computed using single-variable limits and both equal 0, yet the function is not continuous at the origin because along \(y=x\), the value is \(1/2\). Therefore one cannot deduce multivariable continuity solely from partial derivatives at a point.

## 19. Applications in computer science

### Loss functions in machine learning

A loss function often depends on many parameters:

\[
L(\theta_1,\ldots,\theta_n)
\]

Continuity helps understand how the loss value changes when parameters undergo small changes. If a function is discontinuous, optimization algorithms based on gradients or small update steps may encounter difficulties.

### Performance modeling

Latency or throughput may depend on thread count, memory capacity, data size, and system load:

\[
T=T(n_1,n_2,\ldots,n_k)
\]

Limits describe the trend of the output as one or more parameters approach a certain configuration. Continuity may be an assumption of an approximate model, whereas real systems can have thresholds, state transitions, or queues causing discontinuities.

### Input error analysis

If a function is continuous at \(a\), sufficiently small input deviations around \(a\) will produce small output deviations by the epsilon-delta definition. This is the qualitative basis for numerical stability.

However, continuity does not guarantee that output error is small in a linear proportion. To obtain better quantitative bounds, differentiability or a Lipschitz condition is usually needed.

### Multivariable optimization

In the optimization problem:

\[
\min_{x\in K}f(x)
\]

continuity of \(f\) on a compact set \(K\) guarantees the existence of a point attaining the minimum value. This resolves the existence question before designing an algorithm to find the solution.

## 20. Procedure for solving limit and continuity problems

When examining:

\[
\lim_{(x,y)\to(a,b)}f(x,y)
\]

one can follow these steps:

1. **Determine the domain:** is the function defined in a punctured neighborhood of the point?
2. **Check the expression directly:** if the function is built from continuous functions and the denominator is nonzero, use the continuity of operations.
3. **Test simple paths:** coordinate axes, lines \(y=mx\), parabolas, or suitable curves.
4. **If paths yield different results:** conclude the limit does not exist.
5. **If paths yield the same result:** do not conclude yet; look for a uniform bound or use polar coordinates.
6. **Use the squeeze theorem:** find a bound approaching 0 or the same value.
7. **Use epsilon-delta when needed:** prove a single radius \(\delta\) controls all directions.
8. **Check continuity:** compare the limit with the value \(f(a,b)\).
9. **Distinguish conclusions:** limit existence, continuity, separate continuity, and differentiability are distinct properties.

## 21. Common mistakes

- **Testing only one approach path:** one path giving a value does not prove the limit exists.
- **Using multiple paths as a complete proof:** testing finitely many paths can only disprove a limit when two different results are found.
- **Ignoring approach directions that change with distance:** in polar coordinates there must be a bound uniform in \(\theta\).
- **Confusing the limit with the function value:** a limit does not depend on the value at the exact point.
- **Forgetting the punctured neighborhood:** limits examine points other than the point under consideration.
- **Confusing iterated limits with two-variable limits:** two equal iterated limits are not enough to guarantee the joint limit.
- **Assuming separate continuity implies joint continuity:** this is false in general.
- **Assuming existence of partial derivatives implies continuity:** partial derivatives at a point are not enough.
- **Simplifying expressions without checking the domain:** simplification is valid only where the original expression is defined.
- **Using the quotient law when the denominator's limit is 0:** other techniques such as factoring, polar coordinates, or the squeeze theorem are needed.
- **Ignoring limit points of the domain:** a limit at a point requires domain points distinct from that point approaching the point under consideration.
- **Concluding continuity when the limit exists without comparing to \(f(a)\):** continuity also requires the function value to equal the limit.

## 22. Self-check

**Exercise 1.** Define the limit:

\[
\lim_{(x,y)\to(a,b)}f(x,y)=L
\]

using epsilon-delta.

For every \(\varepsilon>0\), there exists \(\delta>0\) such that if:

\[
0<\sqrt{(x-a)^2+(y-b)^2}<\delta
\]

then:

\[
|f(x,y)-L|<\varepsilon
\]

**Exercise 2.** If two approach paths yield two different limits, what do we conclude?

The two-variable limit does not exist.

**Exercise 3.** Examine:

\[
f(x,y)=\frac{xy}{x^2+y^2}
\]

along the paths \(y=0\) and \(y=x\). What are the two results?

Along \(y=0\), the value is 0. Along \(y=x\), the value is \(1/2\). Since they differ, the limit at the origin does not exist.

**Exercise 4.** Compute:

\[
\lim_{(x,y)\to(0,0)}
\frac{x^2y}{x^2+y^2}
\]

Change to polar coordinates:

\[
x=r\cos\theta,\quad y=r\sin\theta
\]

which gives:

\[
f=r\cos^2\theta\sin\theta
\]

Since \(|f|\le r\to0\), the limit equals 0.

**Exercise 5.** What are the conditions for \(f\) to be continuous at \(a\)?

The function must be defined at \(a\), the limit as \(x\to a\) must exist, and it must equal \(f(a)\).

**Exercise 6.** Do two iterated limits in both orders both equal to 0 guarantee that the two-variable limit equals 0?

No. For example, \(xy/(x^2+y^2)\) has both iterated limits equal to 0, but the joint limit does not exist.

**Exercise 7.** Is a two-variable polynomial function continuous on \(\mathbb{R}^2\)?

Yes. Every multivariable polynomial function is continuous on the entire corresponding Euclidean space.

**Exercise 8.** If a function is continuous in each variable separately at the origin, is that enough to conclude joint continuity at the origin?

No. One must check the limit along all ways of approaching in two-dimensional space.

Multivariable limits require the output to approach the same value as the input approaches the point from all directions. The epsilon-delta definition and sequential criterion express this requirement precisely; approach paths help disprove limits, while polar coordinates and the squeeze theorem often support proving that limits exist. Continuity adds the condition that the limit equals the function's value at the point, forming the foundation for partial derivatives, differentiability, and multivariable optimization.
