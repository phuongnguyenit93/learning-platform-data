# Chernoff bounds and concentration of measure

When a random quantity is the sum of many small independent variables, the sum typically concentrates around its expectation. **Chernoff bounds** quantify this phenomenon: the probability that the sum deviates significantly from its expectation decreases exponentially with the number of observations or with the expectation of the sum.

The core idea is to turn a hard-to-compute tail probability into the expectation of an exponential function, and then use Markov's inequality and independence to factor the expectation into a product. For a sum of independent Bernoulli variables, we obtain upper and lower tail bounds in terms of relative deviation. These bounds are especially useful when analyzing randomized algorithms, hash table loads, edge counts in random graphs, and the reliability of repeated trials.

In the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, this topic connects expectation, conditional probability, independence, and algorithm analysis. The lesson builds the Chernoff method from Markov's inequality, proves commonly used bound forms, compares them with Hoeffding and Chebyshev bounds, and applies them to computational models.

## 1. Concentration of measure

A random variable \(X\) has expectation:

\[
\mu=\mathbb E[X]
\]

Expectation gives the average value in probability, but by itself does not tell how close \(X\) usually stays to \(\mu\). Two variables with the same expectation can have very different degrees of dispersion.

We say \(X\) **concentrates around its expectation** if the probability of a large deviation, such as:

\[
\mathbb P(|X-\mu|\ge t)
\]

is small when \(t\) is sufficiently large relative to the typical spread.

A concentration inequality gives us an upper bound on this probability without having to compute the entire distribution exactly.

### 1.1. Why does a sum of many independent variables usually concentrate?

Consider independent random variables:

\[
X_1,X_2,\ldots,X_n
\]

and the sum:

\[
S=\sum_{i=1}^{n}X_i
\]

If each \(X_i\) contributes only a small amount, the sum \(S\) usually fluctuates less in relative terms than each individual component. In particular, when the \(X_i\) are independent Bernoulli indicator variables, \(S\) counts the number of times an event occurs.

Set:

\[
\mu=\mathbb E[S]=\sum_{i=1}^{n}\mathbb E[X_i]
\]

If \(X_i\in\{0,1\}\), we can write:

\[
\mathbb E[X_i]=p_i,\qquad
\mu=\sum_{i=1}^{n}p_i
\]

Chernoff bounds show that the probability of \(S\) exceeding or falling below \(\mu\) by a given proportion usually decreases exponentially in \(\mu\).

### 1.2. Indicator variables

For an event \(A_i\), its indicator variable is:

\[
X_i=\mathbf 1_{A_i}=
\begin{cases}
1,&A_i\text{ occurs}\\
0,&A_i\text{ does not occur}
\end{cases}
\]

Then:

\[
\mathbb E[X_i]=\mathbb P(A_i)
\]

and:

\[
S=\sum_{i=1}^{n}\mathbf 1_{A_i}
\]

counts the number of events that occur. If the events \(A_i\) are independent, then the indicator variables are also independent. This is the most common model form when applying Chernoff bounds.

## 2. Markov's inequality and the exponential method

Chernoff bounds are built from a general idea: instead of examining \(S\) directly, we examine the variable \(e^{\theta S}\), because the exponential function amplifies large values.

### 2.1. Markov's inequality

If \(Y\) is a nonnegative random variable and \(a>0\), then:

\[
\boxed{
\mathbb P(Y\ge a)\le\frac{\mathbb E[Y]}{a}
}
\]

This inequality does not require \(Y\) to follow a specific distribution. It only requires \(Y\ge0\) and finite expectation.

### 2.2. Applying Markov to the exponential function

For \(\theta>0\), the function \(e^{\theta S}\) is increasing in \(S\). Therefore:

\[
S\ge a
\iff
e^{\theta S}\ge e^{\theta a}
\]

Applying Markov:

\[
\boxed{
\mathbb P(S\ge a)
\le
e^{-\theta a}\mathbb E[e^{\theta S}]
}
\]

The bound holds for every \(\theta>0\). We can choose \(\theta\) to minimize the right-hand side:

\[
\boxed{
\mathbb P(S\ge a)
\le
\inf_{\theta>0}
e^{-\theta a}\mathbb E[e^{\theta S}]
}
\]

This is the general form of the Chernoff method.

### 2.3. Moment-generating function

The moment-generating function (MGF) of a variable \(X\) is:

\[
M_X(\theta)=\mathbb E[e^{\theta X}]
\]

provided the expectation exists at the value of \(\theta\) under consideration.

The Chernoff method uses the MGF because the MGF of a sum of independent variables factors into a product:

\[
\begin{aligned}
M_S(\theta)
&=\mathbb E\left[e^{\theta\sum_iX_i}\right]\\
&=\mathbb E\left[\prod_i e^{\theta X_i}\right]\\
&=\prod_i\mathbb E[e^{\theta X_i}]
\end{aligned}
\]

It follows that:

\[
\boxed{
M_S(\theta)=\prod_{i=1}^{n}M_{X_i}(\theta)
}
\]

This property is the reason independence plays a crucial role in Chernoff bounds.

## 3. Chernoff bounds for sums of independent Bernoulli variables

Suppose:

\[
X_1,\ldots,X_n
\]

are independent Bernoulli variables, with:

\[
\mathbb P(X_i=1)=p_i,\qquad
\mathbb P(X_i=0)=1-p_i
\]

Set:

\[
S=\sum_{i=1}^{n}X_i,\qquad
\mu=\mathbb E[S]=\sum_{i=1}^{n}p_i
\]

The \(p_i\) do not need to be equal. Therefore the result applies both to binomial sums and to independent Bernoulli sums with differing success probabilities.

### 3.1. MGF of a Bernoulli variable

For each \(X_i\):

\[
\begin{aligned}
\mathbb E[e^{\theta X_i}]
&=(1-p_i)e^0+p_ie^\theta\\
&=1-p_i+p_ie^\theta\\
&=1+p_i(e^\theta-1)
\end{aligned}
\]

Using the inequality \(1+u\le e^u\), we have:

\[
\mathbb E[e^{\theta X_i}]
\le
e^{p_i(e^\theta-1)}
\]

Since the variables are independent:

\[
\begin{aligned}
\mathbb E[e^{\theta S}]
&=\prod_{i=1}^{n}
\mathbb E[e^{\theta X_i}]\\
&\le
\prod_{i=1}^{n}e^{p_i(e^\theta-1)}\\
&=
e^{(e^\theta-1)\sum_i p_i}
\end{aligned}
\]

Thus:

\[
\boxed{
\mathbb E[e^{\theta S}]
\le e^{\mu(e^\theta-1)}
}
\]

### 3.2. Upper tail bound

Consider the threshold:

\[
S\ge(1+\delta)\mu,\qquad \delta\ge0
\]

For every \(\theta>0\), by Markov:

\[
\begin{aligned}
\mathbb P(S\ge(1+\delta)\mu)
&\le
e^{-\theta(1+\delta)\mu}
\mathbb E[e^{\theta S}]\\
&\le
e^{-\theta(1+\delta)\mu+\mu(e^\theta-1)}
\end{aligned}
\]

We choose \(\theta\) to optimize the expression. Setting the derivative of the exponent to 0:

\[
-(1+\delta)\mu+\mu e^\theta=0
\]

This yields:

\[
e^\theta=1+\delta
\]

and:

\[
\theta=\ln(1+\delta)
\]

Substituting into the upper bound:

\[
\begin{aligned}
&-\theta(1+\delta)\mu+\mu(e^\theta-1)\\
&=-(1+\delta)\mu\ln(1+\delta)+\delta\mu
\end{aligned}
\]

Therefore:

\[
\boxed{
\mathbb P(S\ge(1+\delta)\mu)
\le
\left(
\frac{e^\delta}{(1+\delta)^{1+\delta}}
\right)^\mu
}
\]

This is the sharper upper-tail Chernoff bound commonly used. Written using the function:

\[
h(\delta)=(1+\delta)\ln(1+\delta)-\delta
\]

we have:

\[
\boxed{
\mathbb P(S\ge(1+\delta)\mu)
\le e^{-\mu h(\delta)}
}
\]

### 3.3. Simplified form of the upper tail bound

For \(\delta\ge0\), the following inequality holds:

\[
h(\delta)\ge\frac{\delta^2}{2+\delta}
\]

This yields the easy-to-remember form:

\[
\boxed{
\mathbb P(S\ge(1+\delta)\mu)
\le
\exp\left(
-\frac{\mu\delta^2}{2+\delta}
\right)
}
\]

This form is less sharp than the expression using \(h(\delta)\), but convenient when a quick upper-tail estimate is needed.

A few cases:

- If \(0\le\delta\le1\), we have \(2+\delta\le3\), so:

\[
\mathbb P(S\ge(1+\delta)\mu)
\le e^{-\mu\delta^2/3}
\]

- If \(\delta\) is large, the exponent \(-\mu\delta^2/(2+\delta)\) still decreases rapidly with \(\delta\), approximately \(-\mu\delta\) when \(\delta\) is very large.

## 4. Chernoff bound for the lower tail

We examine the probability that the sum is smaller than the expectation by a proportion \(\delta\):

\[
S\le(1-\delta)\mu
\]

with \(0\le\delta\le1\).

For \(\theta<0\), the function \(e^{\theta S}\) is decreasing in \(S\). When \(S\le a\), we have \(e^{\theta S}\ge e^{\theta a}\). Applying Markov to this nonnegative variable:

\[
\mathbb P(S\le a)
\le e^{-\theta a}\mathbb E[e^{\theta S}]
\]

with \(\theta<0\). Choosing \(a=(1-\delta)\mu\) and using the MGF bound above:

\[
\mathbb P(S\le(1-\delta)\mu)
\le
e^{-\theta(1-\delta)\mu+\mu(e^\theta-1)}
\]

Optimizing over \(\theta<0\) gives:

\[
e^\theta=1-\delta
\]

so:

\[
\theta=\ln(1-\delta)
\]

For \(0\le\delta<1\), substituting gives:

\[
\boxed{
\mathbb P(S\le(1-\delta)\mu)
\le
\exp\left(
-\mu[\delta+(1-\delta)\ln(1-\delta)]
\right)
}
\]

At \(\delta=1\), the expression is understood in the limit and yields the bound \(e^{-\mu}\).

We use the inequality:

\[
\delta+(1-\delta)\ln(1-\delta)
\ge\frac{\delta^2}{2}
\]

to obtain the familiar form:

\[
\boxed{
\mathbb P(S\le(1-\delta)\mu)
\le e^{-\mu\delta^2/2}
}
\]

The lower tail has a stronger simplified bound than the upper tail in the relative-deviation range \(0\le\delta\le1\).

## 5. Two-sided bound

Combining the upper-tail and lower-tail bounds, for \(0<\delta\le1\):

\[
\begin{aligned}
&\mathbb P(|S-\mu|\ge\delta\mu)\\
&\le
\mathbb P(S\ge(1+\delta)\mu)
+
\mathbb P(S\le(1-\delta)\mu)
\end{aligned}
\]

Using the simplified bounds:

\[
\mathbb P(S\ge(1+\delta)\mu)
\le e^{-\mu\delta^2/3}
\]

and:

\[
\mathbb P(S\le(1-\delta)\mu)
\le e^{-\mu\delta^2/2}
\le e^{-\mu\delta^2/3}
\]

It follows that:

\[
\boxed{
\mathbb P(|S-\mu|\ge\delta\mu)
\le2e^{-\mu\delta^2/3},
\quad 0<\delta\le1
}
\]

This is one of the most commonly encountered forms of Chernoff bounds. It shows that if the expectation \(\mu\) is large, the probability of a relative deviation of at least \(\delta\) decreases exponentially in \(\mu\delta^2\).

## 6. Chernoff bound for an absolute threshold

Sometimes we know a threshold \(a\) rather than writing the threshold in the form \((1+\delta)\mu\). If \(a>\mu\), setting:

\[
\delta=\frac a\mu-1
\]

turns the upper-tail bound into:

\[
\boxed{
\mathbb P(S\ge a)
\le
\exp\left(
-a\ln\frac a\mu+a-\mu
\right)
}
\]

with \(\mu>0\) and \(a>\mu\).

This form is useful when a problem asks for the probability that the number of events exceeds a fixed threshold.

If \(\mu=0\) and \(S\) is a sum of nonnegative Bernoulli variables, every \(p_i=0\), so \(S=0\) almost surely. In that case all positive tail probabilities are 0 and there is no need to use the formula dividing by \(\mu\).

## 7. KL bound for identically distributed Bernoulli sums

A sharper form can be written when:

\[
X_i\overset{\mathrm{i.i.d.}}{\sim}\operatorname{Bernoulli}(p)
\]

Then:

\[
S=\sum_{i=1}^{n}X_i\sim\operatorname{Binomial}(n,p)
\]

For \(q>p\), the Chernoff bound in terms of KL divergence is:

\[
\boxed{
\mathbb P(S\ge nq)
\le e^{-nD(q\|p)}
}
\]

where:

\[
D(q\|p)=
q\ln\frac qp+
(1-q)\ln\frac{1-q}{1-p}
\]

is the **Kullback–Leibler divergence** between two Bernoulli distributions with parameters \(q\) and \(p\).

For \(q<p\), we have the lower-tail bound:

\[
\boxed{
\mathbb P(S\le nq)
\le e^{-nD(q\|p)}
}
\]

In these formulas, \(q\in(0,1)\); boundary cases can be understood via limits. If \(nq\) is not an integer, the event still makes sense as a real-number inequality, equivalent to the appropriate integer threshold.

The KL divergence is nonnegative and equals 0 when \(q=p\). As \(q\) moves farther from \(p\), \(D(q\|p)\) becomes larger, causing the probability bound to decrease faster.

### 7.1. Why does KL divergence appear?

For Bernoulli variables with the same parameter \(p\), the MGF of the sum is:

\[
\mathbb E[e^{\theta S}]
=(1-p+pe^\theta)^n
\]

Applying Markov:

\[
\mathbb P(S\ge nq)
\le
e^{-\theta nq}(1-p+pe^\theta)^n
\]

Optimizing over \(\theta>0\) gives:

\[
e^\theta=\frac{q(1-p)}{p(1-q)}
\]

when \(q>p\). Substituting this value into the expression yields:

\[
e^{-nD(q\|p)}
\]

Hence KL is the function measuring the discrepancy between the observed proportion \(q\) and the expected proportion \(p\) in the binomial tail bound.

## 8. Example of computing Chernoff bounds

Suppose \(n=1000\) independent Bernoulli trials are performed, each succeeding with probability:

\[
p=0.1
\]

Let \(S\) be the total number of successes. Then:

\[
S\sim\operatorname{Binomial}(1000,0.1)
\]

and:

\[
\mu=np=100
\]

We want to bound the probability that the number of successes deviates from the expectation by at least 50%.

### 8.1. Upper tail

We consider:

\[
S\ge150=(1+0.5)\mu
\]

Here \(\delta=0.5\). The simplified Chernoff bound is:

\[
\begin{aligned}
\mathbb P(S\ge150)
&\le
\exp\left(-\frac{100(0.5)^2}{2+0.5}\right)\\
&=e^{-10}
\end{aligned}
\]

Thus:

\[
\mathbb P(S\ge150)\le e^{-10}
\]

### 8.2. Lower tail

We consider:

\[
S\le50=(1-0.5)\mu
\]

The lower-tail bound is:

\[
\begin{aligned}
\mathbb P(S\le50)
&\le e^{-100(0.5)^2/2}\\
&=e^{-12.5}
\end{aligned}
\]

### 8.3. Two-sided bound

By the union bound:

\[
\begin{aligned}
\mathbb P(|S-100|\ge50)
&\le e^{-10}+e^{-12.5}\\
&\le2e^{-10}
\end{aligned}
\]

This bound shows that the probability of a large deviation is very small. It is an upper bound, not the exact probability; the actual probability can be significantly lower.

## 9. From Chernoff bounds to concentration

The two-sided bound:

\[
\mathbb P(|S-\mu|\ge\delta\mu)
\le2e^{-\mu\delta^2/3}
\]

allows us to derive a quantitative conclusion. If we want the relative deviation not to exceed \(\delta\) with probability at least \(1-\eta\), we only need to choose \(\mu\) such that:

\[
2e^{-\mu\delta^2/3}\le\eta
\]

Taking logarithms:

\[
-\frac{\mu\delta^2}{3}
\le\ln\frac{\eta}{2}
\]

This yields the sufficient condition:

\[
\boxed{
\mu\ge
\frac{3}{\delta^2}\ln\frac2\eta
}
\]

As the expectation grows with the number of trials, a fixed relative deviation becomes increasingly unlikely.

### 9.1. Absolute and relative deviation

- Absolute deviation is \(|S-\mu|\).
- Relative deviation is \(|S-\mu|/\mu\), when \(\mu>0\).

Multiplicative Chernoff bounds typically control relative deviation. If \(\mu\) is small, even a deviation of a few units can be a large relative deviation. If \(\mu\) is large, a large absolute deviation may still be only a small fraction of the expectation.

## 10. Hoeffding and Chebyshev bounds: when to use which?

Chernoff is not the only concentration inequality. Two commonly compared tools are Hoeffding and Chebyshev.

### 10.1. Hoeffding's inequality

If \(X_1,\ldots,X_n\) are independent and:

\[
a_i\le X_i\le b_i
\]

then with \(S=\sum_iX_i\), we have:

\[
\boxed{
\mathbb P(S-\mathbb E[S]\ge t)
\le
\exp\left(
-\frac{2t^2}{\sum_i(b_i-a_i)^2}
\right)
}
\]

Similarly for the lower tail:

\[
\boxed{
\mathbb P(\mathbb E[S]-S\ge t)
\le
\exp\left(
-\frac{2t^2}{\sum_i(b_i-a_i)^2}
\right)
}
\]

If all \(X_i\in[0,1]\), then:

\[
\mathbb P(|S-\mathbb E[S]|\ge t)
\le2e^{-2t^2/n}
\]

Hoeffding applies to bounded independent variables without requiring them to be Bernoulli. Multiplicative Chernoff often takes advantage of the indicator-variable structure and the sum's expectation to give a bound well suited to rare-event counts.

### 10.2. Chebyshev's inequality

If \(X\) has finite variance, then:

\[
\boxed{
\mathbb P(|X-\mathbb E[X]|\ge t)
\le\frac{\operatorname{Var}(X)}{t^2}
}
\]

Chebyshev does not require independence among components if the variance of the sum is already known. However, the bound decays as \(1/t^2\), whereas Chernoff and Hoeffding bounds decay exponentially when the appropriate assumptions are satisfied.

### 10.3. Comparison table

| Tool | Typical assumptions | Decay rate of the bound |
|---|---|---|
| Chernoff | Sum of independent Bernoulli variables | Exponential in expectation and relative deviation |
| Hoeffding | Sum of independent bounded variables | Exponential in squared absolute deviation |
| Chebyshev | Finite variance | Inversely proportional to squared deviation |

No single inequality is always best for every problem. Choose the tool based on the available information: Bernoulli structure, bounded domain, variance, and the type of deviation to control.

## 11. Combining with the union bound

An important application of Chernoff bounds is proving that multiple conditions hold simultaneously with high probability.

For events \(A_1,\ldots,A_m\), the union bound gives:

\[
\boxed{
\mathbb P\left(\bigcup_{j=1}^{m}A_j\right)
\le\sum_{j=1}^{m}\mathbb P(A_j)
}
\]

The events \(A_j\) do not need to be independent.

Suppose each counting variable \(S_j\) has expectation \(\mu_j\), and we want all of them not to exceed \((1+\delta)\mu_j\). If each variable satisfies the Chernoff bound:

\[
\mathbb P(S_j\ge(1+\delta)\mu_j)
\le e^{-\mu_j\delta^2/(2+\delta)}
\]

then:

\[
\boxed{
\mathbb P\left(
\exists j:S_j\ge(1+\delta)\mu_j
\right)
\le
\sum_{j=1}^{m}
e^{-\mu_j\delta^2/(2+\delta)}
}
\]

If all \(\mu_j\ge\mu_{\min}\), we have:

\[
\mathbb P(\text{there is at least one violation})
\le
m e^{-\mu_{\min}\delta^2/(2+\delta)}
\]

This is how a guarantee for a single counting variable is turned into a simultaneous guarantee for multiple counting variables.

## 12. Applications in computer science

### 12.1. Hash table load and element distribution

Suppose \(n\) keys are hashed independently, each placed into one of \(m\) slots with equal probability. Consider a fixed slot \(j\).

Set:

\[
X_i=
\begin{cases}
1,&\text{key }i\text{ is placed into slot }j\\
0,&\text{otherwise}
\end{cases}
\]

Each \(X_i\) is Bernoulli with:

\[
p_i=\frac1m
\]

The number of keys in slot \(j\):

\[
L_j=\sum_{i=1}^{n}X_i
\]

has expectation:

\[
\mu=\frac nm
\]

By the Chernoff bound:

\[
\mathbb P(L_j\ge(1+\delta)\mu)
\le
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

If we want every slot to have load not exceeding the threshold, apply the union bound over the \(m\) slots:

\[
\mathbb P\left(
\max_jL_j\ge(1+\delta)\mu
\right)
\le
m\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

This bound helps analyze the probability of an overloaded slot occurring. It relies on the assumption that hash placements are independent and uniformly distributed; if the hash function has correlations or a skewed distribution, a more suitable model is needed.

### 12.2. Vertex degree in random graphs

In the random graph \(G(n,p)\), each pair of distinct vertices is connected by an edge independently with probability \(p\).

The degree of a vertex \(v\):

\[
\deg(v)=\sum_{u\ne v}\mathbf 1_{\{\{u,v\}\in E\}}
\]

is the sum of \(n-1\) independent Bernoulli variables. Its expectation is:

\[
\mu=(n-1)p
\]

Therefore:

\[
\mathbb P(\deg(v)\ge(1+\delta)\mu)
\le
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

Using the union bound across all \(n\) vertices:

\[
\mathbb P\left(
\exists v:\deg(v)\ge(1+\delta)\mu
\right)
\le
n\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

We obtain a probabilistic guarantee on the maximum degree of the random graph.

### 12.3. Amplifying the reliability of randomized algorithms

Suppose a randomized algorithm runs independently \(n\) times, each time answering correctly with probability \(q>1/2\). Let \(X_i=1\) if the \(i\)-th run is correct and 0 if wrong.

Then:

\[
S=\sum_{i=1}^{n}X_i,\qquad
\mu=nq
\]

If majority voting is used, the algorithm fails when the number of correct runs is at most half:

\[
S\le\frac n2
\]

Writing the threshold in terms of the expectation:

\[
\frac n2=(1-\delta)\mu
\]

with:

\[
\delta=1-\frac1{2q}>0
\]

By the lower-tail bound:

\[
\mathbb P\left(S\le\frac n2\right)
\le
\exp\left(-\frac{nq\delta^2}{2}\right)
\]

Thus the error probability decreases exponentially as the number of independent runs increases. This is the success-probability amplification principle commonly used in randomized algorithms.

### 12.4. Sampling and estimation analysis

In a sampling algorithm, each element may either be selected or not selected. The number of selected elements is often a sum of Bernoulli indicator variables. Chernoff bounds help determine a sample size large enough so that the number of obtained elements stays close to the expectation with high probability.

For example, if elements are sampled independently with probability \(p\) from \(n\) elements, the number of sampled elements has expectation \(np\). The Chernoff bound states that the probability that the sample count deviates relatively from \(np\) by at least \(\delta\) does not exceed:

\[
2e^{-np\delta^2/3}
\]

for \(0<\delta\le1\).

## 13. Limitations and conditions to remember

Chernoff bounds are powerful, but cannot be applied arbitrarily.

- **Independence:** the basic form requires the Bernoulli variables to be independent. Merely knowing the variables are uncorrelated is not enough.
- **Nonnegative and indicator variables:** the familiar multiplicative formulas in this lesson are proved for sums of independent Bernoulli variables. There are extensions for bounded variables or structured dependent variables, but they require separate theorems.
- **Expectation:** one must determine \(\mu=\sum_i p_i\) accurately, not replace it with an unfounded value.
- **Upper and lower tails:** the lower-tail bound uses \(0\le\delta\le1\); if \(\delta>1\), the threshold \((1-\delta)\mu\) is negative and the event cannot occur for a nonnegative sum.
- **Bounds are not exact probabilities:** a very small bound proves an event is rare, but a large bound does not mean the event actually occurs frequently.
- **Non-identical distributions:** the Bernoulli variables do not need the same probability, but they must be independent.
- **Union bound:** can be used even when the violation events are dependent; one must not multiply event probabilities without proving independence.

## 14. Procedure for applying Chernoff bounds

When encountering a random counting problem, follow these steps:

1. **Identify the quantity to count:** clearly describe which events contribute 1 to the sum.
2. **Define indicator variables:** write \(X_i=1\) if the \(i\)-th event occurs, and 0 otherwise.
3. **Check independence:** verify that the indicator variables are independent under the model.
4. **Compute the expectation:** use linearity \(\mu=\sum_i\mathbb E[X_i]\); this linearity does not require independence.
5. **Choose the deviation type:** upper tail, lower tail, two-sided, or absolute threshold.
6. **Convert the threshold to relative form:** write \(a=(1+\delta)\mu\) or \(a=(1-\delta)\mu\).
7. **Select the bound:** use the exact Chernoff expression, the simplified form, or the KL bound if appropriate.
8. **Combine multiple events:** use the union bound to control all conditions simultaneously.
9. **Interpret the result:** clearly state that the bound is a maximum probability and list the assumptions used.

### 14.1. Formula selection table

| Objective | Commonly used bound |
|---|---|
| Sum exceeds expectation by proportion \(\delta\) | \(e^{-\mu\delta^2/(2+\delta)}\) |
| Sum is below expectation by proportion \(\delta\) | \(e^{-\mu\delta^2/2}\) |
| Two-sided deviation, \(0<\delta\le1\) | \(2e^{-\mu\delta^2/3}\) |
| Absolute threshold \(a>\mu\) | \(\exp(-a\ln(a/\mu)+a-\mu)\) |
| Identical Bernoulli variables, proportion threshold \(q\) | \(e^{-nD(q\|p)}\) |
| Independent variables bounded in \([0,1]\) | Hoeffding: \(e^{-2t^2/n}\) for one tail |

## 15. Common mistakes

1. **Using Chernoff bounds without independence:** independence of the indicator variables must be proved or assumed.
2. **Confusing the expectation of the sum with the number of variables:** \(\mu=\sum_i p_i\), not necessarily equal to \(n\).
3. **Confusing absolute and relative deviation:** if the threshold is \(\mu+t\), one must set \(\delta=t/\mu\) before using the multiplicative form.
4. **Using the lower-tail bound with \(\delta>1\):** then the threshold is negative and the event cannot occur for a nonnegative sum.
5. **Ignoring the direction of the inequality when choosing \(\theta<0\):** for the lower tail, \(e^{\theta S}\) is decreasing in \(S\), so the event conversion direction must be reversed.
6. **Confusing the simplified bound with the optimal bound:** \(e^{-\mu\delta^2/(2+\delta)}\) is an easy-to-remember form; the expression containing \(h(\delta)\) is usually sharper.
7. **Treating an upper bound as an exact probability:** a bound only guarantees that the probability does not exceed a certain value.
8. **Multiplying error probabilities without independence:** to control the probability of at least one error, use the union bound.
9. **Forgetting to check parameters in the KL bound:** \(q\) must be chosen on the side of the tail under consideration relative to \(p\).
10. **Treating Hoeffding and Chernoff as the same theorem:** they have different assumptions and parameterizations even though both give exponential decay.

## 16. Self-check exercises

**Exercise 1.** Let \(S\) be the sum of \(n\) independent Bernoulli variables with total expectation \(\mu\). Write the Chernoff bound for the event \(S\ge(1+\delta)\mu\).

**Answer:**

\[
\mathbb P(S\ge(1+\delta)\mu)
\le
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

with \(\delta\ge0\).

**Exercise 2.** Write the bound for the event \(S\le(1-\delta)\mu\).

**Answer:**

\[
\mathbb P(S\le(1-\delta)\mu)
\le e^{-\mu\delta^2/2}
\]

with \(0\le\delta\le1\).

**Exercise 3.** A sum has expectation \(\mu=200\). Use the simplified Chernoff bound to bound the probability that the sum exceeds \(1.2\mu\).

**Answer:** \(\delta=0.2\), so:

\[
\mathbb P(S\ge240)
\le
\exp\left(
-\frac{200(0.2)^2}{2.2}
\right)
=
e^{-40/11}
\]

**Exercise 4.** Why does the MGF of a sum of independent variables equal the product of their MGFs?

**Answer:** Because:

\[
e^{\theta\sum_iX_i}=\prod_i e^{\theta X_i}
\]

and independence allows the expectation of a product to factor into the product of expectations.

**Exercise 5.** Can the basic Chernoff bound be used for variables that are merely uncorrelated?

**Answer:** No. Uncorrelatedness does not guarantee that the MGF of the sum factors into a product; independence or another dependence condition with a supporting theorem is required.

**Exercise 6.** An algorithm runs independently 9 times, each time succeeding with probability \(q=2/3\). If deciding by majority vote, determine \(\delta\) in the lower-tail bound for the number of correct runs.

**Answer:** \(\mu=9(2/3)=6\), and the majority threshold is \(9/2\). From \(9/2=(1-\delta)6\), it follows that:

\[
\delta=1-\frac{9}{12}=\frac14
\]

The Chernoff bound for the probability that the number of correct runs does not exceed \(4.5\) is:

\[
\mathbb P(S\le4.5)
\le
\exp\left(-\frac{6(1/4)^2}{2}\right)
=e^{-3/16}
\]

Since \(S\) is an integer, the event \(S\le4.5\) is precisely \(S\le4\), meaning the majority-vote algorithm fails.

**Exercise 7.** When needing to control \(m\) hash slots simultaneously, which tool allows combining individual probability bounds without requiring the overload events to be independent?

**Answer:** The union bound:

\[
\mathbb P\left(\bigcup_{j=1}^{m}A_j\right)
\le\sum_{j=1}^{m}\mathbb P(A_j)
\]

## Conclusion

Chernoff bounds are a powerful tool for proving that sums of independent random variables concentrate around their expectation. For a Bernoulli sum \(S\) with expectation \(\mu\), the commonly used forms are:

\[
\mathbb P(S\ge(1+\delta)\mu)
\le
e^{-\mu\delta^2/(2+\delta)}
\]

\[
\mathbb P(S\le(1-\delta)\mu)
\le
e^{-\mu\delta^2/2}
\]

and for \(0<\delta\le1\):

\[
\mathbb P(|S-\mu|\ge\delta\mu)
\le2e^{-\mu\delta^2/3}
\]

The method is built by applying Markov's inequality to the exponential function, then exploiting the MGF and independence to obtain exponentially decaying bounds. Hoeffding's bound extends the idea to bounded independent variables; Chebyshev's bound uses variance but is typically weaker in decay rate.

In computer science, Chernoff helps analyze hash table loads, vertex degrees of random graphs, sample sizes, and reliability amplification of randomized algorithms. When applying it, properly define indicator variables, check independence, compute the expectation, choose the right tail, and distinguish probability bounds from exact probabilities.
