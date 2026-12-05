# Joint distributions of multiple random variables

In **Computer Science Mathematical Foundations**, a system often has multiple random quantities occurring together: processing time and number of errors of a task, number of arriving requests and waiting time in a queue, outcomes of two trials, or CPU and memory usage. Knowing the distribution of each quantity separately is not enough to describe the whole system, because the quantities can depend on each other.

A **joint distribution** describes the probability that random variables simultaneously take certain values or value regions. From the joint distribution, we can derive marginal distributions, conditional distributions, check independence, compute covariance, and analyze functions of multiple variables such as sums or differences.

This lesson builds joint distributions for discrete and continuous variables, explains the relationship between joint distributions and marginal and conditional distributions, distinguishes pairwise independence from mutual independence, and then applies this to analyzing multiple quantities simultaneously in computer science.

## 1. Random vectors and joint distributions

Given a probability space \((\Omega,\mathcal{F},P)\). A random variable \(X\) assigns a value to each outcome \(\omega\in\Omega\). When considering \(n\) variables simultaneously:

\[
X_1,X_2,\ldots,X_n,
\]

we group them into a **random vector**:

\[
\mathbf{X}=(X_1,X_2,\ldots,X_n).
\]

Each outcome \(\omega\) produces a vector of values:

\[
\mathbf{X}(\omega)=
(X_1(\omega),X_2(\omega),\ldots,X_n(\omega)).
\]

The **joint distribution** of the random vector gives the probability that this vector falls into each set of value regions. For two variables \(X,Y\), we are interested in:

\[
P(X\in A,\;Y\in B)
\]

for value sets \(A,B\). A special case:

\[
P(X=x,\;Y=y)
\]

is the probability that the two variables simultaneously take the exact pair of values \((x,y)\).

The important point is that the joint distribution retains information about the relationship between the variables. Two variables can have the same individual distributions yet different joint distributions, because the way they vary together differs.

## 2. Joint probability mass function for discrete variables

For two discrete random variables \(X,Y\), the **joint probability mass function** (joint PMF) is defined as:

\[
\boxed{p_{X,Y}(x,y)=P(X=x,Y=y)}.
\]

The joint PMF must satisfy:

1. Non-negativity:
   \[
   p_{X,Y}(x,y)\geq0.
   \]
2. The sum over all pairs of values equals 1:
   \[
   \sum_x\sum_y p_{X,Y}(x,y)=1.
   \]

For \(n\) discrete variables:

\[
p_{X_1,\ldots,X_n}(x_1,\ldots,x_n)
=
P(X_1=x_1,\ldots,X_n=x_n),
\]

and the sum over all possible tuples of values equals 1.

The probability of a region of pairs of values is computed by summing the PMF over that region:

\[
P((X,Y)\in A)
=
\sum_{(x,y)\in A}p_{X,Y}(x,y).
\]

### Example: drawing two distinct numbers without replacement

A box has three cards numbered 1, 2, 3. Draw one card at random, record the number \(X\), then draw another card and record the number \(Y\). Without replacement, \(X\ne Y\).

The six ordered outcomes are:

\[
(1,2),(1,3),(2,1),(2,3),(3,1),(3,2).
\]

Each outcome has probability \(1/6\). Joint PMF table:

| \(X\backslash Y\) | 1 | 2 | 3 |
|---|---:|---:|---:|
| 1 | 0 | \(1/6\) | \(1/6\) |
| 2 | \(1/6\) | 0 | \(1/6\) |
| 3 | \(1/6\) | \(1/6\) | 0 |

The sum of all nine cells equals 1. The diagonal cells equal 0 because the same card cannot be drawn twice.

From the table, we can compute the probabilities of combined events. For example:

\[
P(X<Y)=P((1,2))+P((1,3))+P((2,3))
=\frac36=\frac12.
\]

## 3. Marginal distributions

From the joint distribution, we can extract the individual distribution of each variable by summing over the values of the other variable. The result is called the **marginal distribution**.

For two discrete variables:

\[
\boxed{p_X(x)=\sum_y p_{X,Y}(x,y)}
\]

and:

\[
\boxed{p_Y(y)=\sum_x p_{X,Y}(x,y)}.
\]

We are summing the probabilities of all cases having the same value \(X=x\), regardless of what value \(Y\) takes. Similarly for \(Y\).

### Example continued

In the card-drawing problem:

\[
p_X(1)=p_{X,Y}(1,2)+p_{X,Y}(1,3)=\frac13.
\]

Similarly:

\[
P(X=1)=P(X=2)=P(X=3)=\frac13.
\]

By symmetry of the draw, \(Y\) is also uniformly distributed on \(\{1,2,3\}\):

\[
p_Y(1)=p_Y(2)=p_Y(3)=\frac13.
\]

Marginal distributions only tell about each variable individually. They do not retain full information about the dependence between \(X\) and \(Y\).

With multiple variables, the marginal distribution of \(X_1\) is found by summing the joint PMF over all remaining variables:

\[
p_{X_1}(x_1)
=
\sum_{x_2}\cdots\sum_{x_n}
p_{X_1,\ldots,X_n}(x_1,\ldots,x_n).
\]

## 4. Conditional distributions

A **conditional distribution** describes one variable when information about another variable is known.

For two discrete variables, if \(p_X(x)>0\), we define:

\[
\boxed{
p_{Y\mid X}(y\mid x)
=
P(Y=y\mid X=x)
=
\frac{p_{X,Y}(x,y)}{p_X(x)}
}.
\]

Similarly, if \(p_Y(y)>0\):

\[
p_{X\mid Y}(x\mid y)
=
\frac{p_{X,Y}(x,y)}{p_Y(y)}.
\]

For each \(x\) with positive probability, the sum of the conditional distribution over \(y\) equals 1:

\[
\sum_y p_{Y\mid X}(y\mid x)=1.
\]

### Example continued

If it is known that the first draw gave \(X=1\), the second card can only be 2 or 3. We have:

\[
P(Y=2\mid X=1)
=\frac{1/6}{1/3}=\frac12,
\]

\[
P(Y=3\mid X=1)=\frac12,
\qquad
P(Y=1\mid X=1)=0.
\]

The information \(X=1\) changes the distribution of \(Y\): the value 1 is eliminated from the possibilities for the second draw.

## 5. Product rule and law of total probability

From the definition of conditional probability, we have the **product rule**:

\[
\boxed{
p_{X,Y}(x,y)
=
p_X(x)\,p_{Y\mid X}(y\mid x)
}
\]

when \(p_X(x)>0\). This is a way to decompose the joint probability into a marginal probability and a conditional probability.

For an event \(Y=y\), summing over all values \(x\) gives the **law of total probability**:

\[
\boxed{
p_Y(y)=\sum_x p_X(x)p_{Y\mid X}(y\mid x)
}.
\]

This rule is useful when we know the distribution of \(X\) and the distribution of \(Y\) in each case \(X=x\), and want to recover the marginal distribution of \(Y\).

For three variables, the chain rule takes the form:

\[
\begin{aligned}
&p_{X,Y,Z}(x,y,z)\\
&=p_X(x)\,
p_{Y\mid X}(y\mid x)\,
p_{Z\mid X,Y}(z\mid x,y),
\end{aligned}
\]

when the relevant conditional probabilities are defined. For \(n\) variables, we continue decomposing according to the chosen order. This way of writing is the probabilistic foundation of graphical models and generative data models.

## 6. Joint cumulative distribution function

For any two random variables, the **joint cumulative distribution function** (joint CDF) is defined as:

\[
\boxed{
F_{X,Y}(x,y)=P(X\leq x,\;Y\leq y)
}.
\]

The joint CDF has the properties:

- Non-decreasing in each variable.
- Lies in the range from 0 to 1.
- Approaches 0 when one of the thresholds approaches negative infinity.
- Approaches 1 when both thresholds together approach positive infinity.

The probability on the rectangle \((a,b]\times(c,d]\) can be computed by:

\[
\begin{aligned}
P(a<X\leq b,\ c<Y\leq d)
={}&F(b,d)-F(a,d)\\
&-F(b,c)+F(a,c).
\end{aligned}
\]

This formula uses addition and subtraction to remove parts of the region that were counted twice. For discrete variables, attention must be paid to the inequality signs and probabilities on the boundary; the expression above corresponds exactly to the stated half-closed region.

For \(n\) variables:

\[
F(x_1,\ldots,x_n)
=
P(X_1\leq x_1,\ldots,X_n\leq x_n).
\]

The joint CDF is the general way to describe a joint distribution, even when variables are discrete, continuous, or mixed.

## 7. Independence of two random variables

Two random variables \(X,Y\) are **independent** if knowing the value of one variable does not change the probabilities of the other. For all measurable sets \(A,B\):

\[
P(X\in A,Y\in B)
=
P(X\in A)P(Y\in B).
\]

For discrete variables, the equivalent condition is:

\[
\boxed{
p_{X,Y}(x,y)=p_X(x)p_Y(y)
}
\]

for all pairs of values \(x,y\).

If two variables are independent, the joint distribution is recovered as the product of the two marginal distributions. If not independent, additional information about the dependence is needed.

### Checking with the card-drawing example

In the drawing-without-replacement example:

\[
P(X=1)=P(Y=1)=\frac13.
\]

If \(X,Y\) were independent, then:

\[
P(X=1,Y=1)
=
P(X=1)P(Y=1)
=
\frac19.
\]

But in reality:

\[
P(X=1,Y=1)=0.
\]

Since \(0\ne1/9\), the two variables are dependent. Drawing the first card changes the possibilities for the subsequent draw.

## 8. Mutual independence of multiple variables

For \(n\) random variables, **mutual independence** requires that the joint distribution factors into the product of the marginal distributions:

\[
\boxed{
p_{X_1,\ldots,X_n}(x_1,\ldots,x_n)
=
\prod_{i=1}^{n}p_{X_i}(x_i)
}.
\]

For general variables, the complete statement is that for all measurable sets \(A_1,\ldots,A_n\):

\[
P(X_1\in A_1,\ldots,X_n\in A_n)
=
\prod_{i=1}^{n}P(X_i\in A_i).
\]

Mutual independence must not be confused with **pairwise independence**. Pairwise independence only requires every pair of variables to be independent of each other; this is not enough to guarantee that the entire group is independent.

### Example: pairwise independent but not mutually independent

Let \(X,Y\) be two independent bits, each taking 0 or 1 with probability \(1/2\). Set:

\[
Z=X\oplus Y,
\]

where \(\oplus\) is the XOR operation: the result equals 1 when the two bits are different.

Each variable \(X,Y,Z\) is a fair bit. One can verify that each pair \(X,Y\), \(X,Z\), \(Y,Z\) is independent. However, the three variables are not mutually independent because we always have:

\[
Z=X\oplus Y.
\]

For instance:

\[
P(X=0,Y=0,Z=0)=\frac14,
\]

whereas if the three variables were mutually independent, this probability would have to be:

\[
\frac12\cdot\frac12\cdot\frac12=\frac18.
\]

Thus pairwise independence does not imply mutual independence.

## 9. Joint distributions for continuous variables

If \(X,Y\) are continuous random variables with **joint probability density function** (joint PDF) \(f_{X,Y}(x,y)\), then:

\[
f_{X,Y}(x,y)\geq0
\]

and:

\[
\boxed{
\int_{-\infty}^{\infty}
\int_{-\infty}^{\infty}
f_{X,Y}(x,y)\,dx\,dy=1
}.
\]

The probability that the two variables fall into a region \(A\subseteq\mathbb{R}^2\) is computed by a double integral:

\[
P((X,Y)\in A)
=
\iint_A f_{X,Y}(x,y)\,dx\,dy.
\]

For continuous variables, the probability at a single isolated point equals 0 in the case where a density exists:

\[
P(X=x,Y=y)=0.
\]

Therefore, the PDF is not the probability at a point; it is a density used to integrate over a region.

### Example: uniform distribution on the unit square

Suppose the joint density is:

\[
f_{X,Y}(x,y)=
\begin{cases}
1,&0<x<1,\ 0<y<1\\
0,&\text{outside that region}.
\end{cases}
\]

The integral over the square of area 1 equals 1, so this is a valid density. The probability:

\[
P\left(0<X<\frac12,\ 0<Y<\frac14\right)
=
\frac12\cdot\frac14=\frac18.
\]

In this example, the two variables are independent and each is uniformly distributed on \((0,1)\).

## 10. Marginal distributions for continuous variables

From the joint density, we integrate with respect to the variable we are not interested in to obtain the marginal density:

\[
\boxed{
f_X(x)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dy
}
\]

and:

\[
\boxed{
f_Y(y)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx
}.
\]

For \(n\) variables, the marginal density of a subset of variables is found by integrating over all remaining variables.

In the uniform distribution on the square example:

\[
f_X(x)=\int_0^1 1\,dy=1,\qquad 0<x<1.
\]

Similarly \(f_Y(y)=1\) on \((0,1)\). Both marginal distributions are uniform distributions.

## 11. Conditional density

For \(f_X(x)>0\), the conditional density of \(Y\) given \(X=x\) is defined in the density sense as:

\[
\boxed{
f_{Y\mid X}(y\mid x)
=
\frac{f_{X,Y}(x,y)}{f_X(x)}
}.
\]

Similarly:

\[
f_{X\mid Y}(x\mid y)
=
\frac{f_{X,Y}(x,y)}{f_Y(y)}
\]

when the denominator is positive.

The conditional density tells the distribution of one variable when the value of the other variable has been fixed. For continuous variables, the event \(X=x\) usually has probability 0; the formula above is understood through conditional density, not as a division of two point probabilities.

### Example: density on a triangle

Consider the density:

\[
f_{X,Y}(x,y)=
\begin{cases}
2,&0<y<x<1,\\
0,&\text{outside that region}.
\end{cases}
\]

The integral over the triangle \(0<y<x<1\) equals 1:

\[
\int_0^1\int_0^x 2\,dy\,dx
=
\int_0^1 2x\,dx=1.
\]

Marginal density of \(X\):

\[
f_X(x)=\int_0^x2\,dy=2x,\qquad 0<x<1.
\]

Therefore:

\[
f_{Y\mid X}(y\mid x)=
\begin{cases}
1/x,&0<y<x,\\
0,&\text{outside that interval}.
\end{cases}
\]

When \(X=x\) is known, the variable \(Y\) is uniformly distributed on the interval \((0,x)\). The condition \(Y<X\) reflects clear dependence between the two variables.

## 12. Independence for continuous variables

If \(X,Y\) have a joint density and are independent, the joint density factors into:

\[
\boxed{
f_{X,Y}(x,y)=f_X(x)f_Y(y)
}
\]

almost everywhere. Conversely, if the joint density equals the product of the two marginal densities almost everywhere, the two variables are independent.

In the uniform distribution on the square example:

\[
f_X(x)f_Y(y)=1\cdot1=1
\]

on the region \(0<x<1,0<y<1\), which equals the joint density. Therefore \(X,Y\) are independent.

In the triangle example, the support is only \(0<y<x<1\), so the joint density cannot factor into the product of two marginal densities. The two variables are dependent.

Another way to check is to use the CDF: two variables are independent when:

\[
F_{X,Y}(x,y)=F_X(x)F_Y(y)
\]

for all \(x,y\). Checking with the CDF applies more broadly because it does not require a PDF to exist.

## 13. Expectation of a function of multiple variables

The joint distribution allows computing the expectation of a function \(g(X,Y)\).

For discrete variables:

\[
\boxed{
E[g(X,Y)]
=
\sum_x\sum_y g(x,y)p_{X,Y}(x,y)
}.
\]

For continuous variables with a joint density:

\[
\boxed{
E[g(X,Y)]
=
\int_{-\infty}^{\infty}
\int_{-\infty}^{\infty}
g(x,y)f_{X,Y}(x,y)\,dx\,dy
}
\]

when the expectation exists.

In particular:

\[
E[XY]=
\sum_x\sum_y xy\,p_{X,Y}(x,y)
\]

in the discrete case, or replacing sums with a double integral in the continuous case.

An important property is the linearity of expectation:

\[
E[aX+bY+c]
=
aE[X]+bE[Y]+c.
\]

This property holds when the relevant expectations exist and does not require \(X,Y\) to be independent.

## 14. Covariance and correlation

**Covariance** measures the tendency of two variables to increase together or vary in opposite directions around their mean values:

\[
\boxed{
\operatorname{Cov}(X,Y)
=
E[(X-E[X])(Y-E[Y])]
}.
\]

When the relevant expectations and product exist finitely:

\[
\operatorname{Cov}(X,Y)
=
E[XY]-E[X]E[Y].
\]

Common interpretations:

- Positive covariance: large values of one variable tend to go with large values of the other.
- Negative covariance: large values of this variable tend to go with small values of the other.
- Zero covariance: no linear relationship as measured by covariance; this does not mean independence.

The **correlation coefficient** standardizes the covariance:

\[
\boxed{
\rho_{X,Y}
=
\frac{\operatorname{Cov}(X,Y)}
{\sigma_X\sigma_Y}
}
\]

when both standard deviations are positive and finite. We have \(-1\leq\rho_{X,Y}\leq1\). A value close to 1 indicates a strong positive linear relationship; close to -1 indicates a strong negative linear relationship; close to 0 indicates a weak linear relationship.

### Independence and covariance

If \(X,Y\) are independent and have finite variance, then:

\[
E[XY]=E[X]E[Y]
\]

and therefore:

\[
\operatorname{Cov}(X,Y)=0.
\]

The converse is not true in general.

For example, let \(X\) take values \(-1,0,1\) with equal probability and set \(Y=X^2\). Then:

\[
E[X]=0,\qquad E[XY]=E[X^3]=0,
\]

so \(\operatorname{Cov}(X,Y)=0\). However, \(Y\) is completely determined by \(X\), so the two variables are dependent.

## 15. Distribution of the sum of two variables

If we need the distribution of:

\[
S=X+Y,
\]

we must use the joint distribution, because the values of \(X,Y\) may be dependent.

For discrete variables:

\[
\boxed{
p_S(s)=\sum_x p_{X,Y}(x,s-x)
}.
\]

Each pair \((x,y)\) satisfying \(x+y=s\) contributes its joint probability.

If \(X,Y\) are independent, \(p_{X,Y}(x,y)=p_X(x)p_Y(y)\), so:

\[
p_S(s)=\sum_x p_X(x)p_Y(s-x),
\]

which is called the **convolution** of two PMFs.

For continuous variables with a joint density:

\[
f_S(s)=\int_{-\infty}^{\infty}f_{X,Y}(x,s-x)\,dx.
\]

If the two continuous variables are independent, the formula becomes the convolution integral:

\[
f_S(s)=\int_{-\infty}^{\infty}f_X(x)f_Y(s-x)\,dx.
\]

Remember: only use the product of two marginal distributions when the independence condition holds.

## 16. Variance of a sum and the role of dependence

For two variables with finite variance:

\[
\boxed{
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
}.
\]

If \(X,Y\) are independent, the covariance equals 0, so:

\[
\boxed{
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y).
}
\]

If the covariance is positive, the variables tend to deviate from their means together and the variance of the sum increases further. If the covariance is negative, variation in one variable can partially offset the other.

For multiple variables:

\[
\operatorname{Var}\left(\sum_{i=1}^n X_i\right)
=
\sum_{i=1}^n\operatorname{Var}(X_i)
+
2\sum_{1\leq i<j\leq n}\operatorname{Cov}(X_i,X_j).
\]

This formula explains why one cannot mechanically add individual variances if the variables are dependent.

## 17. Application examples in computer science

### Processing time and number of errors

Let \(X\) be the processing time of a request and \(Y\) be the number of errors that occur. Marginal distributions tell separately what processing times are common and what error counts are common. The joint distribution tells the probability that a request both takes a long time to process and has many errors.

If \(X,Y\) are dependent, knowing only the two marginal distributions is not enough to compute the probability:

\[
P(X>t,\;Y\geq k).
\]

### CPU load and memory

Let \(X\) be CPU usage and \(Y\) be memory usage. The joint distribution helps estimate the probability that both resources simultaneously exceed a threshold, serving resource allocation decisions or overload alerts.

### Two services in a system

If the response times of two services are independent, the distribution of total time can be computed by convolution. If the two services are both affected by a shared database or a shared network, the times may be dependent; in that case, the joint distribution must be used.

### Analysis of randomized algorithms

An algorithm can have a random variable \(X\) for the number of comparisons and \(Y\) for the number of memory accesses. The joint distribution allows evaluating the probability that both costs are high at the same time, or the expectation of a combined cost function \(g(X,Y)\).

## 18. Estimating a joint distribution from data

When given paired observational data:

\[
(x_1,y_1),(x_2,y_2),\ldots,(x_N,y_N),
\]

we can estimate the joint PMF by relative frequency:

\[
\widehat p_{X,Y}(x,y)
=
\frac{\#\{i:(x_i,y_i)=(x,y)\}}{N}.
\]

Each observed pair is counted once. The sum of relative frequencies over all distinct observed pairs equals 1.

Python example using `Counter`:

```python
from collections import Counter

observations = [
    (1, 2), (1, 3), (2, 1),
    (2, 3), (3, 1), (3, 2),
]

counts = Counter(observations)
n = len(observations)

joint_pmf = {
    pair: count / n
    for pair, count in counts.items()
}

print(joint_pmf[(1, 2)])  # 1/6
```

For continuous data, one usually cannot estimate the density by frequency at each pair of points because each point has theoretical probability 0. We can partition the plane into bins to estimate region probabilities, or use density estimation methods such as kernel density estimation. Choosing the bin size and amount of data affects smoothness and estimation error.

Observed data must also be collected in pairs at the right time. If the value \(X\) from one run is mistakenly paired with \(Y\) from another run, the joint dependence distribution can be destroyed.

## 19. Procedure for solving joint distribution problems

1. **Identify the variables:** state clearly what quantity each variable represents and its range of values.
2. **Describe joint outcomes:** list the possible pairs or tuples of values.
3. **Construct the joint distribution:** use the PMF for discrete variables, the PDF for continuous variables, or the CDF in the general case.
4. **Check normalization:** the sum of the PMF or integral of the PDF must equal 1.
5. **Compute marginal distributions:** sum or integrate over the variables not of interest.
6. **Compute conditional distributions:** divide the joint distribution by the appropriate marginal distribution when the denominator is positive.
7. **Check independence:** compare the joint distribution with the product of the marginal distributions; for multiple variables, check mutual independence rather than just pairwise.
8. **Compute combined quantities:** use the joint distribution to compute expectation, covariance, correlation, or the distribution of a sum.
9. **Interpret dependence:** explain the results in the system context, not just stopping at the formula.

## 20. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Knowing only two marginal distributions and multiplying them automatically | Can only multiply when the variables are independent. |
| Confusing the joint PMF with the product of two marginal PMFs | The joint PMF also contains dependence information. |
| Summing the PMF over the wrong variable when taking a marginal | To get the marginal of \(X\), sum over all values of \(Y\). |
| Forgetting the positive denominator condition in conditional distributions | Only use the division formula when the conditioning probability is known to be positive. |
| Treating the PDF at a point as a point probability | For continuous variables with a density, point probability is 0; must integrate over a region. |
| Assuming pairwise independence implies mutual independence | For three or more variables, the two concepts are different. |
| Assuming zero covariance means independence | Covariance only measures linear association; nonlinear dependence can still exist. |
| Ignoring covariance when computing the variance of a sum | Must add covariance terms if variables are dependent. |
| Using the convolution of two marginal distributions when variables are dependent | Use the joint distribution; convolution from two marginals requires independence. |
| Computing continuous region probabilities by summing point densities | Integrating the density over the region gives the probability. |
| Estimating joint data by pairing two columns not from the same observation | Each pair must belong to the same trial or the same observational unit. |

## 21. Self-check

**Question 1.** What does the joint distribution of \(X,Y\) tell us?

**Hint:** The probability that the two variables simultaneously take the given values or fall into the given regions.

**Question 2.** With a joint PMF, how do you find \(p_X(x)\)?

**Hint:** Sum \(p_{X,Y}(x,y)\) over all values \(y\).

**Question 3.** When is the formula \(p_{Y\mid X}(y\mid x)=p_{X,Y}(x,y)/p_X(x)\) defined?

**Hint:** When \(p_X(x)>0\).

**Question 4.** When are two discrete variables independent?

**Hint:** The joint PMF equals the product of the two marginal PMFs for all pairs of values.

**Question 5.** How does pairwise independence differ from mutual independence?

**Hint:** Pairwise independence checks each pair; mutual independence requires the joint distribution of the entire group to factor into the product of all marginal distributions.

**Question 6.** If \(X,Y\) are independent and have finite variance, what is \(\operatorname{Cov}(X,Y)\)?

**Hint:** Equal to 0.

**Question 7.** Is zero covariance enough to conclude independence?

**Hint:** No. For example, \(Y=X^2\) with \(X\) symmetric around 0 can give zero covariance yet still be dependent.

**Question 8.** When can the convolution of two marginal PMFs be used to compute the distribution of a sum?

**Hint:** When the two variables are independent; if dependent, the joint PMF must be used.

## 22. Connection to subsequent topics

Joint distributions describe the complete probabilistic behavior of multiple variables at once. Marginal distributions eliminate variables not of interest; conditional distributions describe information updating; independence allows factoring into the product of individual distributions; covariance and the distribution of a sum tell how combined variables affect a new quantity.

In computer science, joint distributions help analyze co-occurring costs, probabilities of simultaneous overload, response times of dependent components, and performance of randomized algorithms. When modeling, preserve the paired observations properly, check normalization conditions, and determine independence before splitting a joint distribution into marginal distributions.
