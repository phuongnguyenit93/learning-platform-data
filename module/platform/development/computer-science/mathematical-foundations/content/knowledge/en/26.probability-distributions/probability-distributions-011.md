# Beta and gamma distributions in probability modeling

The **Beta** distribution describes a random quantity lying in the interval \((0,1)\), making it especially suitable for representing an unknown probability, success rate, or percentage parameter. The **Gamma** distribution describes a positive quantity, commonly used for event arrival rates, intensities, waiting times, and quantities with a domain from 0 to infinity.

These two distributions are closely connected to many probability models. Beta is the conjugate prior distribution for the success probability in Bernoulli and binomial models; Gamma is the conjugate prior distribution for the rate in Poisson models. When combined with data, they yield posterior distributions of the same form, allowing inference updates by adding counts or observation exposure to the parameters. In addition, the ratio of two independent Gamma variables produces a Beta variable, while their sum still follows a Gamma distribution.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, these distributions provide tools for modeling uncertainty, inferring from data, and analyzing stochastic processes. This lesson presents the definitions, normalizing functions, expected value, variance, special cases, relationships between Beta and Gamma, along with applications in Bernoulli, binomial, Poisson, and waiting-time models.

## 1. Beta distribution

A random variable \(X\) has a Beta distribution with two shape parameters \(\alpha,\beta>0\), denoted:

\[
X\sim\operatorname{Beta}(\alpha,\beta)
\]

if its probability density is:

\[
\boxed{
f_X(x)=
\frac{x^{\alpha-1}(1-x)^{\beta-1}}
{B(\alpha,\beta)},\quad 0<x<1
}
\]

and equals 0 outside the interval \((0,1)\).

The two parameters \(\alpha,\beta\) control the shape of the density:

- \(\alpha\) influences the tendency of probability mass toward 1.
- \(\beta\) influences the tendency of probability mass toward 0.
- When both parameters are equal, the density is symmetric around \(1/2\).
- When both parameters are large, the distribution typically concentrates more tightly around the central value.

The Beta distribution fits quantities bounded between 0 and 1, such as the probability that a request is processed successfully, defect rate, conversion rate, or the proportion of data belonging to a group.

### 1.1. Beta function

The Beta function is defined by the integral:

\[
\boxed{
B(\alpha,\beta)=
\int_0^1x^{\alpha-1}(1-x)^{\beta-1}\,dx
}
\]

For \(\alpha,\beta>0\), the integral converges and has a positive value. The factor \(1/B(\alpha,\beta)\) ensures the total area under the density equals 1:

\[
\int_0^1 f_X(x)\,dx=1
\]

The Beta function is related to the Gamma function:

\[
\boxed{
B(\alpha,\beta)=
\frac{\Gamma(\alpha)\Gamma(\beta)}
{\Gamma(\alpha+\beta)}
}
\]

Thanks to this formula, we can compute the normalizing constant of the Beta distribution from the Gamma function.

### 1.2. Expected value and variance

If \(X\sim\operatorname{Beta}(\alpha,\beta)\), the expected value is:

\[
\boxed{
\mathbb E[X]=\frac{\alpha}{\alpha+\beta}
}
\]

The variance is:

\[
\boxed{
\operatorname{Var}(X)=
\frac{\alpha\beta}
{(\alpha+\beta)^2(\alpha+\beta+1)}
}
\]

The sum \(\alpha+\beta\) strongly affects the concentration of the distribution. Keeping the ratio \(\alpha/(\alpha+\beta)\) fixed while scaling both parameters proportionally leaves the expected value unchanged but reduces the variance.

The \(r\)-th moment, for a non-negative integer \(r\), has the form:

\[
\mathbb E[X^r]
=
\frac{B(\alpha+r,\beta)}{B(\alpha,\beta)}
=
\frac{(\alpha)_r}{(\alpha+\beta)_r}
\]

where \((a)_r=a(a+1)\cdots(a+r-1)\) is the rising factorial notation, and \((a)_0=1\).

### 1.3. Shapes and special cases

Some common cases:

| Distribution | Characteristics |
|---|---|
| \(\operatorname{Beta}(1,1)\) | Uniform distribution on \((0,1)\) |
| \(\operatorname{Beta}(2,2)\) | Symmetric, concentrated around \(1/2\) |
| \(\operatorname{Beta}(5,2)\) | Probability mass skewed toward larger values |
| \(\operatorname{Beta}(2,5)\) | Probability mass skewed toward smaller values |
| \(\operatorname{Beta}(1/2,1/2)\) | Density rises sharply near both boundaries 0 and 1 |

When \(\alpha>1,\beta>1\), the density has an interior mode:

\[
\boxed{
\operatorname{mode}(X)=
\frac{\alpha-1}{\alpha+\beta-2}
}
\]

If either parameter is less than or equal to 1, the density may attain its maximum at a boundary or be U-shaped; the interior mode formula should not be applied mechanically.

Examples:

- \(\operatorname{Beta}(1,1)\) assigns uniform density to every value in \((0,1)\).
- \(\operatorname{Beta}(8,2)\) concentrates more near 1.
- \(\operatorname{Beta}(2,8)\) concentrates more near 0.
- \(\operatorname{Beta}(1/2,1/2)\) has large density near 0 and 1, and smaller density in the middle.

## 2. Beta distribution in Bernoulli and binomial models

### 2.1. Bernoulli model

A Bernoulli trial has two outcomes:

- Success, denoted 1, with probability \(p\).
- Failure, denoted 0, with probability \(1-p\).

The random variable \(X\) has a Bernoulli distribution:

\[
\mathbb P(X=x\mid p)
=p^x(1-p)^{1-x},
\qquad x\in\{0,1\}
\]

The parameter \(p\) is unknown but must lie in \([0,1]\). In Bayesian inference, we model \(p\) as a random variable and assign it a Beta prior distribution:

\[
p\sim\operatorname{Beta}(\alpha,\beta)
\]

This expresses uncertainty about the success probability before observing data.

### 2.2. Updating Beta after Bernoulli observations

Suppose we observe \(n\) independent trials with the same success probability \(p\). Let:

- \(s\) be the number of successes.
- \(f\) be the number of failures.
- \(n=s+f\).

The likelihood function with respect to \(p\), ignoring factors not depending on \(p\), is:

\[
L(p)\propto p^s(1-p)^f
\]

Prior distribution:

\[
\pi(p)\propto p^{\alpha-1}(1-p)^{\beta-1}
\]

By Bayes' theorem, the posterior distribution is proportional to the product of the likelihood and the prior:

\[
\begin{aligned}
\pi(p\mid\text{data})
&\propto L(p)\pi(p)\\
&\propto p^s(1-p)^f
p^{\alpha-1}(1-p)^{\beta-1}\\
&\propto p^{\alpha+s-1}
(1-p)^{\beta+f-1}
\end{aligned}
\]

This is precisely the form of a Beta density. Therefore:

\[
\boxed{
p\mid\text{data}
\sim
\operatorname{Beta}(\alpha+s,\beta+f)
}
\]

Beta is a **conjugate prior** for the Bernoulli model: the posterior distribution remains in the Beta family just like the prior distribution.

The update rule is very simple:

- Add the number of successes \(s\) to parameter \(\alpha\).
- Add the number of failures \(f\) to parameter \(\beta\).

### 2.3. Example updating a conversion probability

A system logs whether a visit converts or does not convert. Let \(p\) be the unknown conversion probability.

Initially choose:

\[
p\sim\operatorname{Beta}(2,3)
\]

Prior expected value:

\[
\mathbb E[p]=\frac2{2+3}=0.4
\]

After observing 20 visits, there are 7 conversions and 13 non-conversions. Then:

\[
s=7,\qquad f=13
\]

Posterior distribution:

\[
p\mid\text{data}
\sim\operatorname{Beta}(2+7,3+13)
\]

\[
\boxed{
p\mid\text{data}\sim\operatorname{Beta}(9,16)
}
\]

Posterior expected value:

\[
\mathbb E[p\mid\text{data}]
=\frac9{9+16}
=0.36
\]

The data shifts the estimated conversion probability from 0.4 down to 0.36. The posterior still expresses uncertainty about \(p\), rather than giving only a single number.

### 2.4. Interpreting parameters as pseudo-counts

The expected value of the Beta prior is:

\[
\frac{\alpha}{\alpha+\beta}
\]

We can think of \(\alpha,\beta\) as initial information corresponding to counts of successes and failures, under the “pseudo-count” interpretation. After observing data, actual counts are added to the two parameters.

This interpretation is useful for understanding probability smoothing mechanisms, but it does not mean every Beta prior must originate from an actual dataset of \(\alpha+\beta\) observations. This is an algebraic interpretation of the prior parameters.

## 3. Beta-binomial distribution

Suppose \(p\) has a Beta distribution and, given \(p\), the number of successes \(K\) in \(m\) trials has a binomial distribution:

\[
K\mid p\sim\operatorname{Binomial}(m,p)
\]

If we integrate out the unknown parameter \(p\), the marginal distribution of \(K\) is the **Beta-binomial** distribution.

We have:

\[
\begin{aligned}
\mathbb P(K=k)
&=\int_0^1
\mathbb P(K=k\mid p)\pi(p)\,dp\\
&=\int_0^1
\binom mkp^k(1-p)^{m-k}
\frac{p^{\alpha-1}(1-p)^{\beta-1}}
{B(\alpha,\beta)}\,dp
\end{aligned}
\]

Grouping powers of \(p\) and \(1-p\):

\[
\boxed{
\mathbb P(K=k)=
\binom mk
\frac{B(\alpha+k,\beta+m-k)}
{B(\alpha,\beta)}
}
\]

for \(k=0,1,\ldots,m\).

This is the predictive distribution for the number of successes in a new group of trials when the shared success probability \(p\) is still uncertain.

### 3.1. Beta-binomial expected value and variance

For \(K\) following a Beta-binomial distribution:

\[
\boxed{
\mathbb E[K]=m\frac{\alpha}{\alpha+\beta}
}
\]

Variance:

\[
\boxed{
\operatorname{Var}(K)=
\frac{m\alpha\beta(\alpha+\beta+m)}
{(\alpha+\beta)^2(\alpha+\beta+1)}
}
\]

This variance is greater than or equal to the binomial variance with a fixed probability equal to the Beta expected value, except in degenerate or parameter-limit cases. The reason is that uncertainty in \(p\) is accounted for in the predictive variance.

### 3.2. Why is the Beta-binomial model useful?

If multiple groups of data have different success probabilities, or a shared probability is unknown and shared across trials, the binomial assumption with fixed \(p\) may underestimate variation across groups.

Beta-binomial models two layers of uncertainty:

1. Draw success probability \(p\) from a Beta distribution.
2. Given that \(p\), draw the number of successes according to a binomial distribution.

This model appears in conversion rate analysis, success/failure count data with large variation, and hierarchical Bayesian models.

## 4. Gamma distribution

A random variable \(T\) has a Gamma distribution with shape parameter \(k>0\) and rate parameter \(\lambda>0\), denoted:

\[
T\sim\operatorname{Gamma}(k,\lambda)
\]

under the **shape–rate** convention, if the density is:

\[
\boxed{
f_T(t)=
\frac{\lambda^k}{\Gamma(k)}
t^{k-1}e^{-\lambda t},
\quad t>0
}
\]

and equals 0 when \(t\le0\).

The Gamma distribution fits positive quantities without an upper bound. Examples include waiting time, accumulated rainfall in simple models, event intensity, request arrival rate, or the rate parameter in a Poisson model.

### 4.1. Gamma function

The Gamma function is defined as:

\[
\boxed{
\Gamma(k)=
\int_0^\infty t^{k-1}e^{-t}\,dt,
\qquad k>0
}
\]

The Gamma function extends the concept of factorial to positive real numbers. For a positive integer \(n\):

\[
\Gamma(n)=(n-1)!
\]

An important property:

\[
\boxed{\Gamma(k+1)=k\Gamma(k)}
\]

For \(k=1\):

\[
\Gamma(1)=1
\]

Therefore the Gamma distribution with shape equal to 1 becomes the exponential distribution.

### 4.2. Expected value, variance, and mode

If \(T\sim\operatorname{Gamma}(k,\lambda)\) under the shape–rate convention, then:

\[
\boxed{
\mathbb E[T]=\frac{k}{\lambda}
}
\]

\[
\boxed{
\operatorname{Var}(T)=\frac{k}{\lambda^2}
}
\]

If \(k>1\), the mode is:

\[
\boxed{
\operatorname{mode}(T)=\frac{k-1}{\lambda}
}
\]

If \(0<k\le1\), the density may rise sharply toward 0 and the mode lies at the boundary 0 in the limiting sense of the density.

The \(r\)-th moment, when \(r>-k\), is:

\[
\mathbb E[T^r]
=
\frac{\Gamma(k+r)}
{\Gamma(k)\lambda^r}
\]

### 4.3. Shape–scale convention

Some references use a shape parameter \(k\) and a scale parameter \(\theta>0\), instead of rate \(\lambda\). Then:

\[
\theta=\frac1\lambda
\]

and the density is written:

\[
f_T(t)=
\frac{1}{\Gamma(k)\theta^k}
t^{k-1}e^{-t/\theta}
\]

The expected value and variance formulas become:

\[
\mathbb E[T]=k\theta,\qquad
\operatorname{Var}(T)=k\theta^2
\]

Both notations describe the same family of distributions. When reading references or using programming libraries, check whether the second parameter is rate or scale to avoid inverting it.

## 5. Special cases of the Gamma distribution

### 5.1. Exponential distribution

When \(k=1\):

\[
T\sim\operatorname{Gamma}(1,\lambda)
\]

has density:

\[
\boxed{
f_T(t)=\lambda e^{-\lambda t},
\quad t>0
}
\]

This is the exponential distribution with rate \(\lambda\). It describes the waiting time until the next event in a homogeneous Poisson process.

Expected value and variance:

\[
\mathbb E[T]=\frac1\lambda,\qquad
\operatorname{Var}(T)=\frac1{\lambda^2}
\]

The exponential distribution has the memoryless property:

\[
\mathbb P(T>s+t\mid T>s)
=\mathbb P(T>t)
\]

Meaning: if waiting time follows an exponential distribution, having already waited \(s\) units of time without the event occurring does not change the distribution of the remaining waiting time.

### 5.2. Erlang distribution

When \(k\) is a positive integer, the Gamma distribution is often called Erlang in the context of waiting times. It describes the waiting time until the \(k\)-th event in a homogeneous Poisson process with rate \(\lambda\).

For example, the waiting time until the third event follows:

\[
T_3\sim\operatorname{Gamma}(3,\lambda)
\]

with density:

\[
f_{T_3}(t)=
\frac{\lambda^3t^2e^{-\lambda t}}{2},
\quad t>0
\]

### 5.3. Chi-squared distribution

The chi-squared distribution with \(\nu\) degrees of freedom is a special case of Gamma:

\[
\boxed{
\chi^2_\nu
\sim
\operatorname{Gamma}\left(\frac\nu2,\frac12\right)
}
\]

under the shape–rate convention.

Then:

\[
\mathbb E[\chi^2_\nu]=\nu,\qquad
\operatorname{Var}(\chi^2_\nu)=2\nu
\]

The chi-squared distribution appears in statistical inference, goodness-of-fit tests, and the distribution of the sum of squares of independent standard normal variables.

## 6. Sum of independent Gamma variables

A useful property is that the sum of independent Gamma variables with the same rate parameter remains a Gamma variable.

Suppose:

\[
X\sim\operatorname{Gamma}(\alpha,\lambda)
\]

\[
Y\sim\operatorname{Gamma}(\beta,\lambda)
\]

and \(X,Y\) are independent. Then:

\[
\boxed{
X+Y\sim\operatorname{Gamma}(\alpha+\beta,\lambda)
}
\]

The rate \(\lambda\) stays the same, while the shapes are added together.

In general, if \(X_1,\ldots,X_n\) are independent and:

\[
X_i\sim\operatorname{Gamma}(k_i,\lambda)
\]

with the same rate \(\lambda\), then:

\[
\boxed{
\sum_{i=1}^nX_i
\sim
\operatorname{Gamma}
\left(\sum_{i=1}^nk_i,\lambda\right)
}
\]

The condition of having the same rate is important. If the variables have different rates, their sum generally no longer follows a simple Gamma distribution.

This property can be proved using the moment generating function or convolution. The moment generating function of Gamma is:

\[
M_X(t)=\left(\frac{\lambda}{\lambda-t}\right)^k,
\qquad t<\lambda
\]

Since \(X,Y\) are independent:

\[
M_{X+Y}(t)=M_X(t)M_Y(t)
=\left(\frac{\lambda}{\lambda-t}\right)^{\alpha+\beta}
\]

This is precisely the moment generating function of \(\operatorname{Gamma}(\alpha+\beta,\lambda)\).

## 7. Gamma distribution in Poisson models

### 7.1. Poisson model

Suppose the number of events \(N\) occurring in a time interval or observation region of length \(T\) follows a Poisson distribution with rate \(\lambda>0\):

\[
N\mid\lambda\sim\operatorname{Poisson}(\lambda T)
\]

Probability mass function:

\[
\boxed{
\mathbb P(N=n\mid\lambda)
=
\frac{(\lambda T)^n e^{-\lambda T}}{n!}
}
\]

Here \(\lambda\) is the expected number of events per unit time or unit exposure. The quantity \(\lambda T\) is the expected number of events over the entire observation interval.

If \(\lambda\) is unknown, we can assign a Gamma prior:

\[
\lambda\sim\operatorname{Gamma}(\alpha,\beta)
\]

with \(\beta\) being the rate, not scale.

### 7.2. Updating Gamma after Poisson data

Prior density:

\[
\pi(\lambda)
=
\frac{\beta^\alpha}{\Gamma(\alpha)}
\lambda^{\alpha-1}e^{-\beta\lambda}
\]

Likelihood when observing \(n\) events in time \(T\), dropping constants that do not depend on \(\lambda\):

\[
L(\lambda)\propto
\lambda^n e^{-T\lambda}
\]

By Bayes' rule:

\[
\begin{aligned}
\pi(\lambda\mid n)
&\propto L(\lambda)\pi(\lambda)\\
&\propto
\lambda^n e^{-T\lambda}
\lambda^{\alpha-1}e^{-\beta\lambda}\\
&\propto
\lambda^{\alpha+n-1}
e^{-(\beta+T)\lambda}
\end{aligned}
\]

This is the form of a Gamma density. Therefore:

\[
\boxed{
\lambda\mid N=n
\sim
\operatorname{Gamma}(\alpha+n,\beta+T)
}
\]

Gamma is the conjugate prior for the rate in the Poisson model.

Update rule:

- Add the number of observed events \(n\) to the shape.
- Add the observation time or exposure amount \(T\) to the rate.

If there are multiple independent observation intervals with total events \(n_{\mathrm{tot}}\) and total time \(T_{\mathrm{tot}}\), the posterior has the form:

\[
\lambda\mid\text{data}
\sim
\operatorname{Gamma}
(\alpha+n_{\mathrm{tot}},\beta+T_{\mathrm{tot}})
\]

### 7.3. Example estimating event rate

Suppose the arrival rate of requests to a service is \(\lambda\) requests per hour. We choose the prior:

\[
\lambda\sim\operatorname{Gamma}(2,1)
\]

with shape 2 and rate 1. Prior expected value:

\[
\mathbb E[\lambda]=\frac21=2
\]

After 4 hours, the system records 8 requests. Then:

\[
n=8,\qquad T=4
\]

Posterior:

\[
\lambda\mid\text{data}
\sim\operatorname{Gamma}(2+8,1+4)
\]

\[
\boxed{
\lambda\mid\text{data}
\sim\operatorname{Gamma}(10,5)
}
\]

Posterior expected value:

\[
\mathbb E[\lambda\mid\text{data}]
=\frac{10}{5}=2
\]

The data in the example has an empirical rate of \(8/4=2\) requests per hour, matching the prior expected value so the posterior expected value does not change. However, the posterior distribution is narrower, reflecting reduced uncertainty after observations.

## 8. Forecasting event counts: Poisson–Gamma distribution

When the rate \(\lambda\) is unknown and has a Gamma posterior, the number of events in a future interval has a predictive distribution obtained by integrating over \(\lambda\).

Suppose the current posterior is:

\[
\lambda\mid\text{data}
\sim\operatorname{Gamma}(a,b)
\]

under shape–rate. For a future observation interval of length \(t\):

\[
K\mid\lambda\sim\operatorname{Poisson}(\lambda t)
\]

Predictive distribution:

\[
\begin{aligned}
\mathbb P(K=k\mid\text{data})
&=\int_0^\infty
\mathbb P(K=k\mid\lambda)
f(\lambda\mid\text{data})\,d\lambda\\
&=\int_0^\infty
\frac{(\lambda t)^k e^{-\lambda t}}{k!}
\frac{b^a}{\Gamma(a)}
\lambda^{a-1}e^{-b\lambda}\,d\lambda
\end{aligned}
\]

Grouping terms in \(\lambda\) and using the definition of the Gamma function:

\[
\boxed{
\mathbb P(K=k\mid\text{data})
=
\frac{\Gamma(a+k)}{\Gamma(a)k!}
\left(\frac{b}{b+t}\right)^a
\left(\frac{t}{b+t}\right)^k
}
\]

This is a form of the negative binomial distribution, with the parameter convention shown directly in the formula.

This predictive distribution accounts for uncertainty in the rate \(\lambda\). If replacing \(\lambda\) by a point estimate and using Poisson, one ignores variation due to not knowing the rate and can underestimate the dispersion of future event counts.

## 9. Relationship between Beta and Gamma

Beta and Gamma are not only connected through the normalizing function. We can also construct a Beta variable from two independent Gamma variables.

Suppose:

\[
U\sim\operatorname{Gamma}(\alpha,1),\qquad
V\sim\operatorname{Gamma}(\beta,1)
\]

are independent, under the shape–rate convention. Set:

\[
X=\frac{U}{U+V},\qquad S=U+V
\]

Then:

\[
\boxed{
X\sim\operatorname{Beta}(\alpha,\beta)
}
\]

and:

\[
\boxed{
S\sim\operatorname{Gamma}(\alpha+\beta,1)
}
\]

Moreover, \(X\) and \(S\) are independent.

### 9.1. Transformation idea

We have the inverse transformation:

\[
U=SX,\qquad V=S(1-X)
\]

for \(s>0\), \(0<x<1\). The Jacobian determinant has absolute value equal to \(s\).

The joint density of \(U,V\) is:

\[
f_{U,V}(u,v)
=
\frac{u^{\alpha-1}v^{\beta-1}e^{-(u+v)}}
{\Gamma(\alpha)\Gamma(\beta)}
\]

Substituting \(u=sx\), \(v=s(1-x)\) and multiplying by the Jacobian:

\[
\begin{aligned}
f_{X,S}(x,s)
={}&
\frac{(sx)^{\alpha-1}
(s(1-x))^{\beta-1}e^{-s}}
{\Gamma(\alpha)\Gamma(\beta)}s\\
={}&
\frac{x^{\alpha-1}(1-x)^{\beta-1}}
{B(\alpha,\beta)}
\cdot
\frac{s^{\alpha+\beta-1}e^{-s}}
{\Gamma(\alpha+\beta)}
\end{aligned}
\]

The density factors into the product of a Beta density in \(x\) and a Gamma density in \(s\). Therefore \(X,S\) are independent and follow the stated distributions.

### 9.2. Meaning

We can interpret this as:

- \(U,V\) are two independent positive quantities.
- \(S=U+V\) is the total quantity.
- \(X=U/(U+V)\) is the proportion of \(U\) in the total.

The proportion lies in \((0,1)\), so it follows a Beta distribution. The total still follows a Gamma distribution.

This structure appears in proportion modeling, compositional analysis, distribution simulation, and Bayesian inference.

## 10. Dirichlet distribution: multidimensional extension of Beta

Beta describes the proportion between two components. If there are \(K\) non-negative components summing to 1, we use the Dirichlet distribution.

The vector:

\[
(P_1,\ldots,P_K)
\]

has a Dirichlet distribution with parameters \(\alpha_1,\ldots,\alpha_K>0\) if the density on the simplex is:

\[
\boxed{
f(p_1,\ldots,p_K)
=
\frac{\Gamma(\alpha_0)}
{\prod_{i=1}^{K}\Gamma(\alpha_i)}
\prod_{i=1}^{K}p_i^{\alpha_i-1}
}
\]

with:

\[
p_i>0,\qquad
\sum_{i=1}^{K}p_i=1,\qquad
\alpha_0=\sum_{i=1}^{K}\alpha_i
\]

Expected value of each component:

\[
\mathbb E[P_i]=\frac{\alpha_i}{\alpha_0}
\]

Dirichlet is the conjugate prior for category probabilities in categorical and multinomial models. When observing counts belonging to each group \(n_1,\ldots,n_K\), the posterior is:

\[
(P_1,\ldots,P_K)\mid\text{data}
\sim
\operatorname{Dirichlet}
(\alpha_1+n_1,\ldots,\alpha_K+n_K)
\]

With \(K=2\), if we set \(P_2=1-P_1\), the Dirichlet distribution becomes the Beta distribution:

\[
P_1\sim\operatorname{Beta}(\alpha_1,\alpha_2)
\]

Therefore Beta is the two-component case of Dirichlet.

Furthermore, if \(G_i\) are independent and:

\[
G_i\sim\operatorname{Gamma}(\alpha_i,1)
\]

then normalizing:

\[
P_i=\frac{G_i}{\sum_{j=1}^{K}G_j}
\]

produces a vector following a Dirichlet distribution. This is how Dirichlet is simulated from independent Gamma variables.

## 11. Comparing Beta and Gamma in probability modeling

| Feature | Beta | Gamma |
|---|---|---|
| Value domain | \(0<x<1\) | \(t>0\) |
| Parameters | Two shapes \(\alpha,\beta\) | Shape \(k\), rate \(\lambda\) or scale \(\theta\) |
| Normalizing function | Beta function \(B(\alpha,\beta)\) | Gamma function \(\Gamma(k)\) |
| Expected value | \(\alpha/(\alpha+\beta)\) | \(k/\lambda\) under shape–rate |
| Variance | \(\alpha\beta/[(\alpha+\beta)^2(\alpha+\beta+1)]\) | \(k/\lambda^2\) under shape–rate |
| Typical conjugate model | Bernoulli, binomial | Poisson with unknown rate |
| Quantities commonly described | Probabilities, proportions, percentages | Rates, intensities, waiting times, positive quantities |
| Related extensions | Dirichlet | Sum of Gamma variables |

An initial way to choose a model:

- If the parameter to model is a probability or proportion restricted to \([0,1]\), Beta is usually a natural choice.
- If the parameter or quantity to model is a positive number with no upper limit, Gamma may fit.
- If there are multiple component probabilities summing to 1, Dirichlet is the multidimensional extension of Beta.
- If needing to describe the number of events in an interval, Poisson is the model for counts; Gamma can model the unknown rate of Poisson.

Selecting a distribution still must be based on the data-generating mechanism, value domain, and problem assumptions. One should not choose Beta or Gamma just because they have convenient mathematical forms.

## 12. Applications in computer science and data analysis

### 12.1. Estimating conversion rates

In a web system, each visit can be viewed as a Bernoulli trial:

- Success if the user performs the desired action.
- Failure if the action does not occur.

The Beta distribution describes uncertainty about the conversion rate \(p\). After each batch of observations, we add the number of successes and failures to the posterior parameters. This approach helps compare interface versions or content delivery strategies while expressing the uncertainty of the estimate.

### 12.2. Estimating failure rates

If a service processes requests and each request can succeed or fail, we can model the failure probability using Beta. As more requests arrive, the posterior is updated with the number of failures and successful completions.

One must distinguish the failure probability of a single request from the number of failures in a time interval. The first quantity lies in \([0,1]\) and can be modeled by Beta; the second quantity is a count and can use Poisson or other counting models.

### 12.3. Modeling request traffic

If the number of requests arriving in time intervals of length \(T\) is modeled by Poisson, the parameter \(\lambda\) represents the request rate. A Gamma prior for \(\lambda\) allows updating the rate after observing the request count and recording duration.

The Poisson–Gamma predictive distribution helps estimate future request counts while still accounting for rate uncertainty, useful when planning resources or analyzing system load.

### 12.4. Monte Carlo simulation

Both Beta and Gamma can be sampled using random variate generation algorithms. They are commonly used in Monte Carlo simulations:

- Generate random probabilities or proportions using Beta.
- Generate rates or waiting times using Gamma.
- Combine sampled parameters with Bernoulli, binomial, or Poisson models.
- Repeat simulations to estimate outcome distributions, risk probabilities, or prediction intervals.

In simulation, the right parameter convention of the library must be used: Gamma can accept shape–scale or shape–rate, and these two parameters are reciprocals of each other.

## 13. Procedure for building models with Beta and Gamma

When modeling data, one can follow this sequence:

1. **Identify the quantity:** is it a probability, proportion, rate, waiting time, or count?
2. **Identify the value domain:** does the quantity lie in \((0,1)\), is it positive, or is it a non-negative integer?
3. **Choose the data model:** Bernoulli/binomial for success–failure outcomes; Poisson for event counts in an interval.
4. **Choose an appropriate prior:** Beta for success probability; Gamma for Poisson rate.
5. **Write the likelihood:** express the probability of the data in terms of the unknown parameter.
6. **Multiply prior by likelihood:** use Bayes' theorem to find the posterior form.
7. **Normalize:** recognize the Beta or Gamma function to determine the normalizing constant.
8. **Compute quantities to report:** expected value, variance, mode, Bayesian credible interval, or predictive distribution.
9. **Check assumptions:** check whether trials have the same probability, whether data is conditionally independent, and whether the rate is stable over time.
10. **Interpret results:** distinguish point estimates from distributions expressing uncertainty.

## 14. Common mistakes

1. **Confusing the domains of Beta and Gamma:** Beta describes values in \((0,1)\); Gamma describes positive values.
2. **Confusing shape with rate or scale:** in Gamma, rate \(\lambda\) and scale \(\theta\) satisfy \(\theta=1/\lambda\).
3. **Using the wrong normalizing constant:** Beta requires \(B(\alpha,\beta)\), Gamma requires \(\Gamma(k)\).
4. **Forgetting parameter conditions:** the shape parameters of Beta and Gamma must be positive.
5. **Using a conjugate prior without checking the likelihood:** Beta is naturally conjugate to Bernoulli/binomial; Gamma is naturally conjugate to the Poisson rate under the stated exposure model.
6. **Confusing the prior with data:** prior parameters express pre-observation information, not necessarily actual counts.
7. **Assuming the posterior is a single value:** the posterior is a probability distribution, not just the posterior expected value.
8. **Ignoring parameter uncertainty when forecasting:** replacing an unknown rate with a point value can make the predictive distribution too narrow.
9. **Assuming the sum of Gammas is always Gamma:** the shape-addition property requires independent variables with the same rate.
10. **Confusing Beta-binomial with binomial:** Beta-binomial integrates out the unknown probability \(p\) over a Beta prior, thus accounting for uncertainty in \(p\).
11. **Confusing Gamma with the exponential distribution:** the exponential distribution is only the shape-equal-to-1 case of Gamma.
12. **Choosing a distribution just for mathematical convenience:** the data-generating mechanism and goodness of fit of assumptions must be examined.

## 15. Self-check exercises

**Exercise 1.** If \(X\sim\operatorname{Beta}(3,2)\), what is the expected value of \(X\)?

**Answer:**

\[
\mathbb E[X]=\frac3{3+2}=\frac35
\]

**Exercise 2.** Prior \(p\sim\operatorname{Beta}(2,4)\). Observe 6 successes and 9 failures. What is the posterior?

**Answer:**

\[
p\mid\text{data}
\sim\operatorname{Beta}(2+6,4+9)
=\operatorname{Beta}(8,13)
\]

**Exercise 3.** If \(T\sim\operatorname{Gamma}(4,2)\) under shape–rate, what are the expected value and variance?

**Answer:**

\[
\mathbb E[T]=\frac42=2,\qquad
\operatorname{Var}(T)=\frac4{2^2}=1
\]

**Exercise 4.** A Poisson process has rate prior \(\lambda\sim\operatorname{Gamma}(3,2)\). Observe 5 events in 4 hours. What is the posterior of \(\lambda\)?

**Answer:**

\[
\lambda\mid\text{data}
\sim\operatorname{Gamma}(3+5,2+4)
=\operatorname{Gamma}(8,6)
\]

under the shape–rate convention.

**Exercise 5.** If \(U,V\) are independent, \(U\sim\operatorname{Gamma}(\alpha,1)\) and \(V\sim\operatorname{Gamma}(\beta,1)\), what is the distribution of \(U/(U+V)\)?

**Answer:**

\[
\frac{U}{U+V}\sim\operatorname{Beta}(\alpha,\beta)
\]

**Exercise 6.** Is the sum of two independent Gamma variables still Gamma?

**Answer:** Yes, if they have the same rate. If \(X\sim\operatorname{Gamma}(\alpha,\lambda)\), \(Y\sim\operatorname{Gamma}(\beta,\lambda)\), and they are independent, then:

\[
X+Y\sim\operatorname{Gamma}(\alpha+\beta,\lambda)
\]

**Exercise 7.** Which distributions are conjugate priors for the Bernoulli success probability and Poisson rate?

**Answer:** Beta is the conjugate prior for the Bernoulli success probability; Gamma is the conjugate prior for the Poisson rate.

## Conclusion

The Beta distribution describes quantities bounded in \((0,1)\), especially probabilities and proportions. The Gamma distribution describes positive quantities such as event rates and waiting times. The two distributions are normalized by the Beta function and the Gamma function, with useful formulas for expected value, variance, and special cases.

In Bayesian inference, Beta is the conjugate prior for the success probability in Bernoulli/binomial models, while Gamma is the conjugate prior for the rate in Poisson models. Integrating out unknown parameters leads to predictive distributions such as Beta-binomial and Poisson–Gamma (negative binomial). Ratio and sum relationships of Gamma variables explain why Beta arises naturally in proportion models, while Dirichlet extends this idea to multiple components.

When applying them, accurately identify the value domain, likelihood, and parameter convention. In particular, distinguish rate from scale in Gamma, prior from observed data, and point estimates from posterior distributions expressing uncertainty.