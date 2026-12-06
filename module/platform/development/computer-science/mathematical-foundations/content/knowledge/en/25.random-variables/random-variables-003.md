# Continuous random variables and probability density functions

In a computer system, response time, network latency, measured data volume, or sensor error often takes values on a continuous interval. We cannot completely describe these quantities simply by listing every possible value. Instead, we use **continuous random variables** and **probability density functions** to describe probabilities over intervals of values.

A density function does not give the probability at a point as its own value. Probability is computed as the area under the density curve over an interval. This viewpoint leads to the cumulative distribution function, interval probabilities, expectation, variance, and transformations of random variables.

This lesson builds those concepts from definitions, solves worked examples with calculations, and shows how to use densities in modeling data, time, and error.

## 1. What is a random variable?

A **random variable** \(X\) is a function that assigns to each outcome of a random experiment a real value:

\[
X:\Omega\to\mathbb{R}
\]

where \(\Omega\) is the sample space. A random variable converts the outcome of an experiment into a numerical quantity so that we can compute probabilities and statistical characteristics.

Examples:

- Tossing a coin multiple times, \(X\) can be the number of times heads appears.
- Sending a packet, \(X\) can be the transmission time in milliseconds.
- Measuring temperature, \(X\) can be the value recorded by a sensor.
- Running an algorithm on a random input, \(X\) can be the running time or number of operations.

A random variable can be discrete or continuous. A discrete variable takes a finite or countable set of values; a continuous variable can take values on a real interval.

## 2. Continuous random variables

In this lesson, we focus on continuous random variables **with a density function**. A random variable \(X\) is continuous in the sense of having a density if there exists a function \(f_X(x)\) such that for any suitable set of values \(S\):

\[
P(X\in S)=\int_S f_X(x)\,dx
\]

The function \(f_X\) is called the **probability density function** (PDF).

In many introductory textbooks, the term “continuous random variable” is commonly used in this sense of having a density. In terms of measure theory, there are distributions with continuous distribution functions that do not have a density; they lie outside the scope of the basic density calculations of this lesson.

### Characteristics of continuous values

A continuous random variable can take infinitely many values in an interval. For instance, response time can be \(10.1\), \(10.12\), \(10.123\) milliseconds, or other real values.

We usually do not ask for the probability that a random variable equals an exact specific real number, but rather ask for the probability that it lies in an interval:

\[
P(a\le X\le b)
\]

This is an important difference compared to discrete random variables, where the probability at each individual value can be positive.

## 3. Probability density function (PDF)

The density function \(f_X(x)\) describes how concentrated the probability is around the values of \(X\). To be a valid density function, \(f_X\) must satisfy:

### Non-negativity

\[
f_X(x)\ge0
\]

Density cannot be negative.

### Total area equals 1

\[
\boxed{\int_{-\infty}^{+\infty}f_X(x)\,dx=1}
\]

The total probability of the random variable equals 1, so the area under the density graph over the entire number line must equal 1.

### Probability on an interval

For \(a\le b\):

\[
\boxed{P(a\le X\le b)=\int_a^b f_X(x)\,dx}
\]

If \(f_X\) is continuous, this is the area of the planar region lying under the curve \(y=f_X(x)\), above the horizontal axis, and between \(a,b\). The formula still holds for general integrable densities, even when the function has discontinuities.

### Density is not the probability at a point

For a random variable with a density:

\[
\boxed{P(X=a)=0}
\]

for every real number \(a\). Because a single point has length 0, the integral of the density over the set consisting only of that point is 0.

Therefore:

\[
P(a<X<b)=P(a\le X\le b)
\]

Probabilities differing in whether the two endpoints are included are all equal for a random variable with a density.

### Density can be greater than 1

The value \(f_X(x)\) is not a probability, so it is not required to lie in the interval \([0,1]\). For example, a uniform distribution on a very short interval has a density greater than 1. The necessary conditions are that the density is non-negative and its integral over the entire domain equals 1.

## 4. Cumulative distribution function (CDF)

The cumulative distribution function of a random variable \(X\) is defined as:

\[
\boxed{F_X(x)=P(X\le x)}
\]

The CDF gives the probability that the random variable takes a value not exceeding \(x\).

If \(X\) has density \(f_X\), then:

\[
\boxed{F_X(x)=\int_{-\infty}^{x}f_X(t)\,dt}
\]

Conversely, if \(F_X\) is differentiable at \(x\), the density at that point is determined by:

\[
f_X(x)=F_X'(x)
\]

For general densities, the derivative equality holds almost everywhere; changing the value of the density at a few isolated points does not change the distribution.

### Properties of the CDF

For every random variable:

1. \(F_X(x)\) is non-decreasing as \(x\) increases.
2. \(0\le F_X(x)\le1\).
3. \(\lim_{x\to-\infty}F_X(x)=0\).
4. \(\lim_{x\to+\infty}F_X(x)=1\).
5. \(F_X\) is right-continuous.

For a random variable with a density, the CDF is continuous on the entire number line.

### Computing interval probability using the CDF

For \(a<b\):

\[
P(a<X\le b)=F_X(b)-F_X(a)
\]

Because the random variable has a density, the probability at the two endpoints is 0, so:

\[
P(a\le X\le b)
=F_X(b)-F_X(a)
\]

This is a convenient way to compute when the CDF is already known.

## 5. Example: determining the constant of a density

Given the function:

\[
f_X(x)=
\begin{cases}
cx,&0<x<2\\
0,&\text{outside that interval}
\end{cases}
\]

Find \(c\) so that \(f_X\) is a valid density.

Condition that the integral equals 1:

\[
\int_{-\infty}^{+\infty}f_X(x)\,dx=1
\]

Because the density is non-zero only on \((0,2)\):

\[
\int_0^2cx\,dx=1
\]

Compute the integral:

\[
c\left[\frac{x^2}{2}\right]_0^2=1
\]

\[
2c=1\Rightarrow\boxed{c=\frac12}
\]

Thus the density is:

\[
f_X(x)=
\begin{cases}
\frac{x}{2},&0<x<2\\
0,&\text{outside that interval}
\end{cases}
\]

We can check that the density is non-negative and the total area equals 1.

### Computing probability on an interval

Compute \(P(0.5<X<1.5)\):

\[
\begin{aligned}
P(0.5<X<1.5)
&=\int_{0.5}^{1.5}\frac{x}{2}\,dx\\
&=\left[\frac{x^2}{4}\right]_{0.5}^{1.5}\\
&=\frac{2.25-0.25}{4}\\
&=\boxed{0.5}
\end{aligned}
\]

Thus the probability that \(X\) lies between 0.5 and 1.5 equals 50%.

### Finding the CDF

For \(x\le0\), the density has not accumulated any probability yet:

\[
F_X(x)=0
\]

For \(0<x<2\):

\[
F_X(x)=\int_0^x\frac{t}{2}\,dt
=\frac{x^2}{4}
\]

For \(x\ge2\), all probability has been accumulated:

\[
F_X(x)=1
\]

Therefore:

\[
\boxed{
F_X(x)=
\begin{cases}
0,&x\le0\\
\frac{x^2}{4},&0<x<2\\
1,&x\ge2
\end{cases}}
\]

Check at \(x=2\): the limit from the left equals \(2^2/4=1\), matching the value on the right. The CDF is continuous.

## 6. Continuous uniform distribution

A random variable \(X\) has a uniform distribution on the interval \([a,b]\), with \(a<b\), if the density is constant on that interval:

\[
\boxed{
f_X(x)=
\begin{cases}
\frac1{b-a},&a\le x\le b\\
0,&\text{outside the interval}
\end{cases}}
\]

Notation:

\[
X\sim U(a,b)
\]

The density has height \(1/(b-a)\), so the area of the rectangle equals:

\[
(b-a)\frac1{b-a}=1
\]

### CDF of the uniform distribution

\[
F_X(x)=
\begin{cases}
0,&x<a\\
\frac{x-a}{b-a},&a\le x\le b\\
1,&x>b
\end{cases}
\]

### Probability on a subinterval

For \(a\le c\le d\le b\):

\[
P(c\le X\le d)=\frac{d-c}{b-a}
\]

The probability is proportional to the length of the interval.

For example, if the completion time of an operation is modeled uniformly from 2 to 8 seconds, then:

\[
P(3\le X\le5)=\frac{5-3}{8-2}=\frac13
\]

### Expectation and variance

For \(X\sim U(a,b)\):

\[
\boxed{E[X]=\frac{a+b}{2}}
\]

and:

\[
\boxed{\operatorname{Var}(X)=\frac{(b-a)^2}{12}}
\]

The expectation is the midpoint of the interval, while the variance increases with the square of the width of the interval.

## 7. Exponential distribution

The exponential distribution is often used to model waiting times between events occurring at a stable average rate in a Poisson model.

With parameter \(\lambda>0\), the density is:

\[
\boxed{
f_X(x)=
\begin{cases}
\lambda e^{-\lambda x},&x\ge0\\
0,&x<0
\end{cases}}
\]

Notation:

\[
X\sim\operatorname{Exp}(\lambda)
\]

The parameter \(\lambda\) is the average event rate per unit of time. The expected waiting time is \(1/\lambda\).

### CDF

For \(x\ge0\):

\[
\begin{aligned}
F_X(x)
&=\int_0^x\lambda e^{-\lambda t}\,dt\\
&=1-e^{-\lambda x}
\end{aligned}
\]

Therefore:

\[
F_X(x)=
\begin{cases}
0,&x<0\\
1-e^{-\lambda x},&x\ge0
\end{cases}
\]

### Probability of exceeding a threshold

\[
P(X>t)=1-F_X(t)=e^{-\lambda t}
\quad(t\ge0)
\]

For example, if waiting time has an exponential distribution with rate \(\lambda=0.5\) events/second, the probability of having to wait more than 2 seconds is:

\[
P(X>2)=e^{-0.5\cdot2}=e^{-1}\approx0.3679
\]

### Memoryless property

The exponential distribution has the memoryless property:

\[
P(X>s+t\mid X>s)=P(X>t)
\]

for \(s,t\ge0\).

This means that in the exponential model, after waiting \(s\) units of time without the event occurring, the additional waiting time has the same distribution as at the start. This is a modeling assumption, not a property that holds for all real-world waiting times.

Expectation and variance:

\[
E[X]=\frac1\lambda,\qquad
\operatorname{Var}(X)=\frac1{\lambda^2}
\]

## 8. Normal distribution

The normal distribution is often used to model measurement error, noise, and many quantities influenced by the combined effect of small factors.

With expectation \(\mu\in\mathbb{R}\) and standard deviation \(\sigma>0\), the density is:

\[
\boxed{
f_X(x)=\frac1{\sigma\sqrt{2\pi}}
\exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right)
}
\]

Notation:

\[
X\sim N(\mu,\sigma^2)
\]

Where:

- \(\mu\) determines the center of symmetry and the expectation.
- \(\sigma\) measures the dispersion.
- \(\sigma^2\) is the variance.

The density graph is bell-shaped, symmetric around \(\mu\). The area under the curve equals 1.

### Standardization

If \(X\sim N(\mu,\sigma^2)\), the variable:

\[
Z=\frac{X-\mu}{\sigma}
\]

has a standard normal distribution:

\[
Z\sim N(0,1)
\]

The CDF of the standard normal is denoted \(\Phi(z)\). Therefore:

\[
P(a\le X\le b)
=\Phi\left(\frac{b-\mu}{\sigma}\right)
-\Phi\left(\frac{a-\mu}{\sigma}\right)
\]

The normal CDF has no simple elementary expression; in practice, we use tables, software, or statistical libraries to compute it.

### The 68–95–99.7 rule

For a normal distribution:

- The interval \([\mu-\sigma,\mu+\sigma]\) contains approximately 68% of the probability.
- The interval \([\mu-2\sigma,\mu+2\sigma]\) contains approximately 95% of the probability.
- The interval \([\mu-3\sigma,\mu+3\sigma]\) contains approximately 99.7% of the probability.

These are approximate values to remember the shape of the distribution, not exact equalities.

## 9. Expectation of a continuous random variable

The expected value is the probability-weighted average value of the random variable.

If \(X\) has density \(f_X(x)\) and the integral exists absolutely, the expectation is defined as:

\[
\boxed{E[X]=\int_{-\infty}^{+\infty}x f_X(x)\,dx}
\]

The expectation does not necessarily have to be a value that \(X\) can take. It is the theoretical average over many repetitions of the experiment.

### Expectation of a function of a random variable

For a suitable function \(g\):

\[
\boxed{E[g(X)]=\int_{-\infty}^{+\infty}g(x)f_X(x)\,dx}
\]

Example:

\[
E[X^2]=\int_{-\infty}^{+\infty}x^2f_X(x)\,dx
\]

This formula helps compute the variance and moments without needing to find the separate distribution of \(g(X)\).

### Example of computing expectation

With the density in section 5:

\[
f_X(x)=\frac{x}{2},\quad0<x<2
\]

We have:

\[
\begin{aligned}
E[X]
&=\int_0^2x\frac{x}{2}\,dx\\
&=\frac12\left[\frac{x^3}{3}\right]_0^2\\
&=\boxed{\frac43}
\end{aligned}
\]

The expectation \(4/3\) lies in the range of values \((0,2)\), consistent with the distribution.

## 10. Variance and standard deviation

Variance measures the degree of dispersion around the expectation:

\[
\boxed{\operatorname{Var}(X)=E[(X-\mu)^2]}
\]

where \(\mu=E[X]\).

Equivalently:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2}
\]

If the integral exists:

\[
\operatorname{Var}(X)=
\int_{-\infty}^{+\infty}(x-\mu)^2f_X(x)\,dx
\]

The **standard deviation** is the square root of the variance:

\[
\sigma_X=\sqrt{\operatorname{Var}(X)}
\]

Variance has units equal to the square of the units of \(X\), while standard deviation has the same units as \(X\).

### Continuing the example from section 5

We already have:

\[
E[X]=\frac43
\]

Compute the second moment:

\[
\begin{aligned}
E[X^2]
&=\int_0^2x^2\frac{x}{2}\,dx\\
&=\frac12\left[\frac{x^4}{4}\right]_0^2\\
&=2
\end{aligned}
\]

Thus:

\[
\begin{aligned}
\operatorname{Var}(X)
&=2-\left(\frac43\right)^2\\
&=2-\frac{16}{9}\\
&=\boxed{\frac29}
\end{aligned}
\]

The standard deviation is:

\[
\sigma_X=\sqrt{\frac29}=\frac{\sqrt2}{3}
\]

## 11. Quantiles and median

The CDF allows determining quantile thresholds. For \(0<p<1\), a \(p\)-quantile is usually chosen as a value \(q_p\) such that:

\[
F_X(q_p)=p
\]

If the CDF is not strictly increasing, there may be multiple values satisfying the condition, or one needs to use the general quantile definition:

\[
q_p=\inf\{x:F_X(x)\ge p\}
\]

The **median** is the \(0.5\)-quantile, dividing the distribution into two parts with probability not less than 0.5 according to the appropriate definition.

For example, with \(X\sim U(2,8)\):

\[
F_X(x)=\frac{x-2}{6},\quad2\le x\le8
\]

The median \(m\) satisfies:

\[
\frac{m-2}{6}=0.5
\Rightarrow m=5
\]

Quantiles are often used to describe response times: median latency is the threshold that about half of requests do not exceed.

## 12. Transformations of random variables

In many applications, we are interested in \(Y=g(X)\) instead of \(X\). For example:

- Converting units from seconds to milliseconds.
- Computing the squared error.
- Converting waiting time into cost.

### Linear transformation

If:

\[
Y=aX+b,\qquad a\ne0
\]

and \(X\) has density \(f_X\), then:

\[
\boxed{
f_Y(y)=\frac1{|a|}
f_X\left(\frac{y-b}{a}\right)
}
\]

The factor \(1/|a|\) adjusts the density so that the total area still equals 1.

Expectation and variance transform according to:

\[
E[Y]=aE[X]+b
\]

\[
\operatorname{Var}(Y)=a^2\operatorname{Var}(X)
\]

### Invertible and monotonic transformation

If \(Y=g(X)\), \(g\) is differentiable and monotonic on the domain of \(X\), and has inverse function \(x=g^{-1}(y)\), then:

\[
\boxed{
f_Y(y)=f_X(g^{-1}(y))
\left|\frac{d}{dy}g^{-1}(y)\right|
}
\]

on the valid range of \(Y\), and equals 0 outside that range.

The absolute value of the derivative of the inverse ensures the density is non-negative, even when \(g\) is decreasing.

### Non-monotonic transformation

If a value \(y\) has multiple solutions \(x_i\) to the equation \(g(x_i)=y\), then one must sum the contributions from all branches:

\[
f_Y(y)=\sum_{x_i:g(x_i)=y}
\frac{f_X(x_i)}{|g'(x_i)|}
\]

under differentiability conditions and \(g'(x_i)\ne0\) at the solutions under consideration. One cannot just choose one branch if multiple values of \(X\) produce the same value of \(Y\).

## 13. Sum of two independent random variables

If \(X,Y\) are independent and have densities \(f_X,f_Y\), the sum variable:

\[
Z=X+Y
\]

has a density that is the convolution:

\[
\boxed{
f_Z(z)=\int_{-\infty}^{+\infty}
f_X(x)f_Y(z-x)\,dx
}
\]

This is the continuous version of the convolution rule in generating functions and discrete distributions.

The independence condition is very important. If \(X,Y\) are dependent, one cannot automatically use the convolution formula above; one needs to know the joint distribution or conditional density.

For two independent variables with finite expectation and variance:

\[
E[X+Y]=E[X]+E[Y]
\]

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
\]

If they are not independent, the variance formula also has a covariance term:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
\]

## 14. Modeling data in computer science

### Response time

Service response time is often modeled by a continuous random variable \(T\). We may be interested in:

- \(P(T\le t)\): the proportion of requests completing in at most \(t\).
- \(P(a<T\le b)\): the proportion of requests with time in an interval.
- \(E[T]\): average response time.
- \(\operatorname{Var}(T)\): level of time variation.
- \(q_{0.95}\): the 95% quantile, a time threshold that about 95% of requests do not exceed.

The mean and high quantiles answer different questions. A system with a low average time can still have a long distribution tail and many very slow requests.

### Measurement error and noise

Sensor error or noise can be modeled by a normal distribution when assumptions are appropriate. In that case, \(\mu\) describes the mean bias, while \(\sigma\) describes the dispersion.

Before using a normal distribution, one needs to check the data and model assumptions. Not all measured data follows a normal distribution; non-negative waiting times often require another model, such as the exponential or log-normal distribution.

### Estimating probability by simulation

If an exact integral cannot be computed, we can simulate many times and estimate:

\[
P(a\le X\le b)\approx
\frac{\text{number of times }X\text{ falls in }[a,b]}
{\text{total number of simulations}}
\]

This is a relative frequency, not an exact probability. As the number of simulations increases, the estimate usually becomes more stable by the law of large numbers, provided the simulation is generated properly according to the distribution under study.

## 15. Distinguishing discrete, continuous, and mixed distributions

| Type of random variable | Way of describing probability | Probability at a point |
|---|---|---|
| Discrete | Probability mass function \(p_X(x)=P(X=x)\) | Can be positive |
| Continuous with density | Integral of density \(f_X\) over a set | Equal to 0 |
| Mixed | Has both point probability masses and a density part | Can be positive at some points |

Example of a mixed variable: a request may be rejected immediately with positive probability, while if accepted, the processing time is continuous. The distribution then has a probability mass at the “unprocessed” state and a continuous part for the processing time.

One should not try to describe a mixed variable using only a standard density, because integrating a density cannot represent positive probability mass at a point.

## 16. Common mistakes

- **Treating \(f_X(x)\) as the probability \(P(X=x)\):** density is the level of concentration; probability must be computed by an integral.
- **Assuming density is always less than or equal to 1:** density can be greater than 1 if the support is narrow enough.
- **Forgetting to normalize:** the total integral of the density must equal 1.
- **Computing point probability by reading the height of the density:** for a continuous variable with a density, \(P(X=a)=0\).
- **Confusing CDF with PDF:** the CDF is cumulative probability; the PDF is the derivative of the CDF almost everywhere when the density exists.
- **Confusing \(P(X\le b)\) with \(P(a\le X\le b)\):** interval probability requires taking the difference of CDFs or integrating over the interval.
- **Ignoring the support:** the density is usually 0 outside the domain where the random variable can take values.
- **Using the exponential distribution for all times:** the memoryless property fits only the model assumption of a constant event rate.
- **Using the normal distribution for unsuitable data:** one must consider the range of values, data shape, and generative assumptions.
- **Forgetting the independence condition when computing a sum:** density convolution requires the two variables to be independent.
- **Transforming a density without the Jacobian:** the change-of-variables formula needs the inverse derivative factor and the sum of branches if the transformation is non-monotonic.
- **Confusing expectation with the most probable value:** expectation is the average; the mode is where the density attains its maximum (when defined).

## 17. Procedure for solving density problems

When encountering a problem about a continuous random variable:

1. Identify the random variable and unit of measurement.
2. Identify the set of possible values (the support).
3. Check whether the proposed function is non-negative and its integral over the entire domain equals 1.
4. Compute the CDF by integrating the density from \(-\infty\) to \(x\).
5. Compute interval probabilities using integration or the difference of CDF values.
6. Use the expectation and second moment integrals to compute the mean and variance.
7. If a change of variable or sum is needed, check monotonicity, derivatives, and independence assumptions.
8. Check the results: probabilities lie in \([0,1]\), variance is non-negative, and units of expectation are appropriate.

## 18. Self-check

**Exercise 1.** What are the conditions for a function \(f(x)\) to be a probability density?

The function must be non-negative and have an integral over the entire number line equal to 1:

\[
f(x)\ge0,\qquad
\int_{-\infty}^{+\infty}f(x)\,dx=1
\]

**Exercise 2.** If \(X\) has a density, what is \(P(X=3)\)?

\[
P(X=3)=0
\]

**Exercise 3.** Given \(X\sim U(2,8)\). Compute \(P(3\le X\le5)\).

\[
P(3\le X\le5)=\frac{5-3}{8-2}=\frac13
\]

**Exercise 4.** For the uniform distribution \(U(2,8)\), what are the expectation and variance?

\[
E[X]=\frac{2+8}{2}=5
\]

\[
\operatorname{Var}(X)=\frac{(8-2)^2}{12}=3
\]

**Exercise 5.** Given the density:

\[
f_X(x)=
\begin{cases}
\frac{x}{2},&0<x<2\\
0,&\text{otherwise}
\end{cases}
\]

Compute \(P(0<X<1)\).

\[
P(0<X<1)=\int_0^1\frac{x}{2}\,dx
=\left[\frac{x^2}{4}\right]_0^1
=\frac14
\]

**Exercise 6.** If \(X\sim\operatorname{Exp}(0.5)\), what is the probability \(X>2\)?

\[
P(X>2)=e^{-0.5\cdot2}=e^{-1}\approx0.3679
\]

**Exercise 7.** Why can we not use the density convolution formula to compute the distribution of \(X+Y\) if it is not yet known whether \(X,Y\) are independent?

Because the convolution formula \(f_{X+Y}(z)=\int f_X(x)f_Y(z-x)\,dx\) is derived from independence. When two variables are dependent, the joint density does not necessarily equal the product of the two marginal densities.

Continuous random variables describe quantities taking values on a real domain, while the density function tells how probability is distributed over that domain. Integrating the density produces interval probabilities and the CDF; from the density, we further compute expectation, variance, quantiles, and distributions of transformations. When applying this to computer systems, it is important to choose a model suited to the range of values, independence assumptions, and how the data is generated, and then verify the results using basic probability conditions.
