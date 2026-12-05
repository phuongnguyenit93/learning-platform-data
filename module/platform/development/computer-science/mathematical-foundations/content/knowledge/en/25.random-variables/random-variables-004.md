# Cumulative distribution functions and properties

## 1. What is a cumulative distribution function?

A random variable \(X\) assigns a real value to each outcome of a random experiment. To describe the entire probability distribution of \(X\), we can use the **cumulative distribution function** (abbreviated as CDF).

The cumulative distribution function of \(X\) is defined by

\[
\boxed{F_X(x)=P(X\le x),\qquad x\in\mathbb R.}
\]

When there is no ambiguity, we write simply \(F(x)\).

The value \(F(x)\) gives the probability that the random variable takes a value not exceeding \(x\). Therefore, \(F(x)\) accumulates probability from the left up to the point \(x\).

The CDF can describe discrete, continuous, or mixed random variables. A single distribution function contains enough information to determine the probability distribution of the random variable on the real number line.

## 2. Basic properties of the CDF

For every real random variable \(X\), the function \(F_X\) has four important properties.

### 2.1. Bounded between 0 and 1

Because \(F_X(x)\) is the probability of an event,

\[
\boxed{0\le F_X(x)\le1.}
\]

In addition, \(F_X\) cannot decrease as \(x\) increases.

### 2.2. Non-decreasing

If \(x_1\le x_2\), we have

\[
\{X\le x_1\}\subseteq\{X\le x_2\}.
\]

By the monotonicity of probability,

\[
\boxed{F_X(x_1)\le F_X(x_2).}
\]

In other words, when extending the threshold \(x\), the set of outcomes counted toward the probability can only stay the same or increase.

### 2.3. Right-continuous

The CDF is always right-continuous:

\[
\boxed{\lim_{h\downarrow0}F_X(x+h)=F_X(x).}
\]

This property can be understood using events. As \(h\) decreases toward 0, the sets \(\{X\le x+h\}\) shrink down to \(\{X\le x\}\). Continuity from above of probability gives the limit equal to \(P(X\le x)\).

The CDF is not necessarily left-continuous. At a point with positive probability, the graph can have a jump.

### 2.4. Limits at the two ends of the number line

As the threshold goes to negative infinity, the probability that \(X\) does not exceed the threshold goes to 0. As the threshold goes to positive infinity, that probability goes to 1:

\[
\boxed{
\lim_{x\to-\infty}F_X(x)=0,\qquad
\lim_{x\to+\infty}F_X(x)=1.
}
\]

These two limits reflect the fact that \(X\) takes a finite real value with probability 1.

### 2.5. Characteristic properties

A function \(F:\mathbb R\to[0,1]\) is the CDF of a probability distribution on \(\mathbb R\) if and only if that function is:

1. Non-decreasing.
2. Right-continuous.
3. Has limit 0 as \(x\to-\infty\).
4. Has limit 1 as \(x\to+\infty\).

Thus, these four conditions are not only necessary properties; they are also sufficient for a function to be a cumulative distribution function.

## 3. Computing probabilities of intervals using the CDF

From the definition \(F(x)=P(X\le x)\), we can compute probabilities on intervals by taking the difference of two CDF values. Care must be taken with the brackets at both ends of the interval, because the probability at a point can be non-zero.

For \(a<b\), the general formulas are:

| Event | Formula |
|---|---|
| \(P(a<X\le b)\) | \(F(b)-F(a)\) |
| \(P(a\le X\le b)\) | \(F(b)-F(a-)\) |
| \(P(a<X<b)\) | \(F(b-)-F(a)\) |
| \(P(a\le X<b)\) | \(F(b-)-F(a-)\) |

Where

\[
F(a-)=\lim_{x\uparrow a}F(x)
=\lim_{h\downarrow0}F(a-h)
=P(X<a).
\]

The value \(F(a-)\) is the left-hand limit of the CDF at \(a\), which differs from \(F(a)=P(X\le a)\) when \(P(X=a)>0\).

For example, to compute \(P(X= a)\), we take the difference between the value at the point and the left-hand limit:

\[
\boxed{P(X=a)=F(a)-F(a-).}
\]

This is precisely the size of the jump of the CDF at \(a\).

### 3.1. When a random variable has no probability at individual points

If \(P(X=a)=0\) for all \(a\), the CDF has no jumps. Then \(F(a-)=F(a)\), so including an endpoint or excluding it from the interval does not change the probability.

For a continuous random variable with a density, this property always holds. However, a distribution that is continuous in the sense of having no point probability mass can still have a CDF that is non-differentiable at some points; not every continuous CDF has a probability density.

## 4. Jumps and probability at a point

Consider the left-hand limit of the CDF:

\[
F(x-)=P(X<x).
\]

Therefore,

\[
\boxed{F(x)-F(x-)=P(X=x).}
\]

Consequences:

- If \(P(X=x)>0\), the CDF has a jump at \(x\).
- If \(P(X=x)=0\), the CDF has no jump at \(x\).
- The sum of the sizes of all jumps of the CDF equals the total probability of the points with probability mass.

**Example.** Suppose a random variable \(X\) has the distribution:

\[
P(X=0)=0.7,\qquad P(X=1)=0.3.
\]

Then

\[
F_X(x)=
\begin{cases}
0, & x<0,\\
0.7, & 0\le x<1,\\
1, & x\ge1.
\end{cases}
\]

At \(x=0\), the function jumps from 0 to 0.7; the jump size is 0.7. At \(x=1\), the function jumps from 0.7 to 1; the jump size is 0.3.

We can immediately read the probabilities from the CDF:

\[
P(X=0)=F(0)-F(0-)=0.7,
\]

\[
P(X=1)=F(1)-F(1-)=1-0.7=0.3.
\]

The CDF of a discrete variable is a step function, but not every step function is a valid CDF; the function must still be non-decreasing, right-continuous, and have the two correct limits at infinity.

## 5. CDF of a discrete random variable

If \(X\) is a discrete random variable with probability mass function (PMF)

\[
p_X(x)=P(X=x),
\]

then the CDF is computed by summing the probability masses at values not exceeding \(x\):

\[
\boxed{F_X(x)=\sum_{t\le x}p_X(t).}
\]

Conversely, the PMF can be recovered from the CDF by

\[
\boxed{p_X(x)=F_X(x)-F_X(x-).}
\]

**Example.** Let \(X\) be the number of heads when tossing two fair coins. Then:

\[
P(X=0)=\frac14,\quad
P(X=1)=\frac12,\quad
P(X=2)=\frac14.
\]

The CDF is

\[
F_X(x)=
\begin{cases}
0, & x<0,\\
\frac14, & 0\le x<1,\\
\frac34, & 1\le x<2,\\
1, & x\ge2.
\end{cases}
\]

For instance,

\[
P(0<X\le2)=F_X(2)-F_X(0)
=1-\frac14=\frac34.
\]

## 6. CDF of a continuous random variable

A random variable \(X\) has a **probability density** \(f_X\) if the probability on an interval can be computed by integrating the density function. Then,

\[
\boxed{
F_X(x)=\int_{-\infty}^{x}f_X(t)\,dt.
}
\]

The density function satisfies:

\[
f_X(x)\ge0,\qquad
\int_{-\infty}^{+\infty}f_X(t)\,dt=1.
\]

If the CDF is differentiable at \(x\), then

\[
f_X(x)=F_X'(x).
\]

For a distribution with a density, the probability at a point equals 0:

\[
P(X=x)=\int_x^x f_X(t)\,dt=0.
\]

Therefore, for \(a<b\),

\[
P(a<X\le b)=F_X(b)-F_X(a)
=\int_a^b f_X(t)\,dt.
\]

### 6.1. Example: uniform distribution on an interval

Suppose \(X\) is uniformly distributed on the interval \([2,5]\), denoted \(X\sim U(2,5)\). The density is

\[
f_X(x)=
\begin{cases}
\frac13, & 2\le x\le5,\\
0, & \text{outside }[2,5].
\end{cases}
\]

The corresponding CDF:

\[
F_X(x)=
\begin{cases}
0, & x<2,\\
\frac{x-2}{3}, & 2\le x\le5,\\
1, & x>5.
\end{cases}
\]

The probability that \(X\) lies in the interval \((3,4]\) is

\[
P(3<X\le4)
=F_X(4)-F_X(3)
=\frac23-\frac13
=\frac13.
\]

Because this is a distribution with a density, we can also compute it as the area under the density graph on the interval from 3 to 4:

\[
P(3<X\le4)=\int_3^4\frac13\,dt=\frac13.
\]

## 7. Mixed random variables

Not every random variable is purely discrete or purely has a density. A mixed distribution can have both probability concentrated at certain points and a continuously distributed probability part.

**Example.** Suppose \(X\) has probability 0.2 at the point 0; with the remaining probability 0.8, \(X\) is uniformly distributed on the interval \([1,3]\). Then:

\[
P(X=0)=0.2
\]

and the density on the interval \([1,3]\) of the continuous part is

\[
f_X(x)=0.4,\qquad 1<x<3.
\]

The CDF is

\[
F_X(x)=
\begin{cases}
0, & x<0,\\
0.2, & 0\le x<1,\\
0.2+0.4(x-1), & 1\le x<3,\\
1, & x\ge3.
\end{cases}
\]

At 0, the CDF has a jump of 0.2. On the interval from 1 to 3, the CDF increases continuously. This example shows that the CDF is a common tool for discrete, continuous, and mixed distributions alike.

## 8. The CDF uniquely determines the distribution

If the entire cumulative distribution function \(F_X\) is known, we can determine the probability of every interval of the form \((a,b]\):

\[
P(a<X\le b)=F_X(b)-F_X(a).
\]

These intervals are sufficient to determine the probability distribution on the real number line. Therefore, two random variables with the same CDF have the same distribution, even though they may be defined on different sample spaces.

We must distinguish **having the same distribution** from **being equal as random variables**. Two random variables can take different values on individual outcomes of the experiment yet still have the same probability distribution.

## 9. Quantiles and median from the CDF

The CDF also helps determine quantile thresholds. For \(0<u<1\), the \(u\)-quantile is defined by the generalized inverse:

\[
\boxed{
Q(u)=\inf\{x\in\mathbb R:F_X(x)\ge u\}.
}
\]

This definition works even when the CDF has jumps or flat segments. One should not blindly use the ordinary function inverse \(F^{-1}\), because a CDF is not necessarily continuous and strictly increasing.

A **median** \(m\) of a distribution is a value satisfying

\[
P(X\le m)\ge\frac12,\qquad
P(X\ge m)\ge\frac12.
\]

There can be multiple medians. Under the generalized quantile choice, \(Q(1/2)\) is a median.

Quantiles are used in statistics to describe thresholds of data. For example, the 0.95 quantile is a threshold such that the probability that the random variable does not exceed that threshold reaches at least 95%.

## 10. Empirical distribution function

In practice, we often do not know the theoretical distribution of \(X\), but have an observed sample \(X_1,\ldots,X_n\). From the sample, we construct the **empirical distribution function**:

\[
\boxed{
F_n(x)=\frac1n\sum_{i=1}^{n}\mathbf 1_{\{X_i\le x\}}
}
\]

where \(\mathbf 1_{\{X_i\le x\}}\) equals 1 if \(X_i\le x\), and equals 0 otherwise.

The value \(F_n(x)\) is the proportion of observations in the sample not exceeding \(x\). This function is a step function, increasing at the observed values. It provides a direct estimate for the population CDF.

For example, with the sample \(2,3,3,5\), we have:

- \(F_n(x)=0\) when \(x<2\).
- \(F_n(x)=1/4\) when \(2\le x<3\).
- \(F_n(x)=3/4\) when \(3\le x<5\).
- \(F_n(x)=1\) when \(x\ge5\).

As the sample size increases, the empirical distribution function usually describes the population CDF more accurately. This is the basis of many nonparametric statistical methods.

## 11. Common misconceptions

- **Confusing \(P(X\le x)\) with \(P(X<x)\):** the CDF uses the sign \(\le\). The probability \(P(X<x)\) is the left-hand limit \(F(x-)\).
- **Thinking the CDF is always continuous:** the CDF is only required to be right-continuous. Discrete distributions create jumps.
- **Thinking every continuous CDF has a density:** there exist distributions that are continuous yet have no density in the usual integral sense.
- **Confusing the CDF with the density:** the CDF is cumulative probability, whereas the density is the function integrated to obtain probability over an interval.
- **Ignoring interval endpoints:** the formula \(F(b)-F(a)\) computes \(P(a<X\le b)\). If there is probability mass at \(a\) or \(b\), changing the bracket type can change the result.
- **Using the ordinary inverse for every CDF:** a distribution function can have flat segments or jumps; the generalized quantile handles both cases.

## 12. Self-check exercises

**Exercise 1.** State the four characteristic properties of a cumulative distribution function. Why must the CDF be right-continuous?

**Exercise 2.** Given a random variable \(X\) with distribution:

\[
P(X=1)=0.2,\quad
P(X=2)=0.5,\quad
P(X=4)=0.3.
\]

Write the CDF of \(X\) and compute \(P(1<X\le4)\).

**Exercise 3.** Given the CDF of \(X\) with \(F(2)=0.7\) and \(F(2-)=0.4\). Compute \(P(X=2)\).

**Exercise 4.** A random variable is uniformly distributed on the interval \([0,10]\). Compute the CDF and the probability \(P(2<X\le6)\).

**Exercise 5.** Why are two random variables with the same CDF considered to have the same distribution, even if they are not necessarily equal on every outcome of the experiment?

**Check answers:**

- Exercise 1: The CDF is non-decreasing, right-continuous, has limit 0 at negative infinity and 1 at positive infinity. Right-continuity arises from continuity from above of probability for the events \(\{X\le x+h\}\) as \(h\downarrow0\).
- Exercise 2:

\[
F_X(x)=
\begin{cases}
0, & x<1,\\
0.2, & 1\le x<2,\\
0.7, & 2\le x<4,\\
1, & x\ge4.
\end{cases}
\]

\[
P(1<X\le4)=F(4)-F(1)=1-0.2=0.8.
\]

- Exercise 3:

\[
P(X=2)=F(2)-F(2-)=0.7-0.4=0.3.
\]

- Exercise 4:

\[
F_X(x)=
\begin{cases}
0, & x<0,\\
x/10, & 0\le x\le10,\\
1, & x>10.
\end{cases}
\]

\[
P(2<X\le6)=F(6)-F(2)=0.6-0.2=0.4.
\]

- Exercise 5: The CDF determines the probability of every interval \((a,b]\), thereby uniquely determining the distribution on the real number line. Having the same distribution only requires the corresponding probabilities to be the same; it does not require the two random variables to have the same value at each outcome.

The cumulative distribution function is a unified representation for the distribution of a random variable. Mastering monotonicity, right-continuity, limits at infinity, and jump sizes helps us read probabilities from the CDF, distinguish types of distributions, and use quantiles in data analysis.
