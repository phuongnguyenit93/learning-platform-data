# Binomial distribution and success counts

In a process with multiple trials, we are often interested in how many times an event occurs. For example, the number of requests handled successfully by a server out of 20 independent requests, the number of correct answers in a multiple-choice test, or the number of packets transmitted successfully in a batch of sends. When each trial has only two outcomes and the probability of success is kept fixed, the number of successes can be described by the **binomial distribution**.

The binomial distribution is a fundamental discrete probability model. It combines combinatorial counting rules with the probabilities of independent trials, helping compute the probability of achieving exactly, at least, or at most a given number of successes.

## 1. Bernoulli trials

A **Bernoulli trial** is a trial with only two conventionally defined outcomes:

- **Success**, occurring with probability \(p\).
- **Failure**, occurring with probability \(1-p\).

We often write:

\[
P(\text{success})=p,\qquad
P(\text{failure})=q=1-p,
\]

where \(0\leq p\leq1\).

The names success and failure are merely labels for the two outcomes under study. “Success” does not necessarily carry a positive meaning in everyday life; it can be an error event, a customer churning from a service, or a condition being satisfied, depending on how it is modeled.

For example, if an API request has a successful processing probability of \(0.98\), we can define:

\[
p=0.98,\qquad q=0.02.
\]

Each individual request is described by a Bernoulli trial if the outcome is classified solely into success or failure.

## 2. Bernoulli trial sequence and success count variable

Consider \(n\) Bernoulli trials satisfying two conditions:

1. The trials are **independent** of each other.
2. Each trial has the same probability of success \(p\).

Such a sequence of trials is called a **Bernoulli trial sequence**. Let \(X\) be the number of successes in \(n\) trials:

\[
X=\text{number of successes in }n\text{ trials}.
\]

Since each trial contributes only 0 or 1 to the number of successes:

\[
X\in\{0,1,2,\ldots,n\}.
\]

If each trial has an indicator variable \(I_i\), with \(I_i=1\) when the \(i\)-th trial succeeds and \(I_i=0\) when it fails, then:

\[
\boxed{X=I_1+I_2+\cdots+I_n}.
\]

Each \(I_i\) follows a Bernoulli distribution with success probability \(p\). Because the trials are independent, the indicator variables are also independent.

## 3. Binomial distribution formula

If \(X\) is the number of successes in \(n\) independent Bernoulli trials with the same success probability \(p\), we say:

\[
\boxed{X\sim\operatorname{Binomial}(n,p)}
\]

or written compactly as \(X\sim B(n,p)\).

The probability of having exactly \(k\) successes is:

\[
\boxed{
P(X=k)=\binom{n}{k}p^k(1-p)^{n-k}
}
\]

for \(k=0,1,\ldots,n\), where:

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!}.
\]

If \(k\) is not an integer in the interval from 0 to \(n\), the probability \(P(X=k)\) equals 0.

In the two boundary cases:

- If \(p=0\), every trial fails and \(P(X=0)=1\).
- If \(p=1\), every trial succeeds and \(P(X=n)=1\).

### Why does the formula have this form?

To have exactly \(k\) successes:

1. We need to choose \(k\) positions out of \(n\) trials to place the success outcomes. There are \(\binom{n}{k}\) ways to choose the positions.
2. For a fixed choice of positions, the probability that those positions all succeed is \(p^k\).
3. The remaining trials have \(n-k\) failures, with probability \(q^{n-k}=(1-p)^{n-k}\).
4. Because the trials are independent, the probability of a specific outcome pattern is \(p^k(1-p)^{n-k}\).

Each choice of positions produces a different outcome pattern, and these patterns are mutually exclusive. Multiplying the number of patterns by the probability of one pattern gives:

\[
P(X=k)
=\binom{n}{k}p^k(1-p)^{n-k}.
\]

The combinatorial coefficient appears because we only care about the number of successes, not which positions the successes occur at.

## 4. Example: Computing the probability of exactly two successes

A system executes 5 independent requests. Each request has a success probability of \(p=0.3\). Let \(X\) be the number of successful requests. Then:

\[
X\sim\operatorname{Binomial}(5,0.3).
\]

The probability of having exactly 2 successful requests:

\[
\begin{aligned}
P(X=2)
&=\binom{5}{2}(0.3)^2(0.7)^3\\
&=10\cdot0.09\cdot0.343\\
&=\boxed{0.3087}.
\end{aligned}
\]

Thus the probability of having exactly two successful requests is \(0.3087\), equivalent to 30.87%.

Note that the probability of one specific ordering such as success, failure, success, failure, failure is only:

\[
0.3^2\cdot0.7^3=0.03087.
\]

There are 10 ways to choose two success positions out of 5 positions, so the total probability is 10 times larger.

## 5. Binomial distribution table

Consider \(n=3\), \(p=0.5\). Then \(X\sim B(3,0.5)\). We compute:

\[
P(X=k)=\binom{3}{k}(0.5)^k(0.5)^{3-k}.
\]

| Number of successes \(k\) | \(\binom{3}{k}\) | \(P(X=k)\) |
|---:|---:|---:|
| 0 | 1 | \(1/8\) |
| 1 | 3 | \(3/8\) |
| 2 | 3 | \(3/8\) |
| 3 | 1 | \(1/8\) |

Sum of probabilities:

\[
\frac18+\frac38+\frac38+\frac18=1.
\]

This is a required condition for a probability distribution. The sum of probabilities of all possible success counts must equal 1.

This property also follows from Newton's binomial expansion:

\[
\begin{aligned}
\sum_{k=0}^{n}P(X=k)
&=\sum_{k=0}^{n}\binom{n}{k}p^k(1-p)^{n-k}\\
&=(p+(1-p))^n\\
&=1.
\end{aligned}
\]

## 6. Computing “at least”, “at most”, and “within an interval” probabilities

Not every problem asks for the probability of exactly \(k\) successes. We often encounter requests such as:

- **At least \(k\) times:** \(P(X\geq k)\).
- **At most \(k\) times:** \(P(X\leq k)\).
- **Fewer than \(k\) times:** \(P(X<k)\).
- **More than \(k\) times:** \(P(X>k)\).
- **From \(a\) to \(b\) times, inclusive:** \(P(a\leq X\leq b)\).

We compute these by summing point probabilities:

\[
P(X\leq k)=\sum_{j=0}^{k}
\binom{n}{j}p^j(1-p)^{n-j}.
\]

\[
P(X\geq k)=\sum_{j=k}^{n}
\binom{n}{j}p^j(1-p)^{n-j}.
\]

In some cases, the complement event can be used for quick calculation:

\[
\boxed{P(X\geq1)=1-P(X=0)=1-(1-p)^n}.
\]

Similarly:

\[
P(X>k)=1-P(X\leq k).
\]

### Example: At least one request succeeds

A service receives 4 independent requests, each succeeding with probability \(0.1\). The probability that at least one request succeeds is:

\[
\begin{aligned}
P(X\geq1)
&=1-P(X=0)\\
&=1-(1-0.1)^4\\
&=1-0.9^4\\
&=\boxed{0.3439}.
\end{aligned}
\]

We only need to compute the case where no request succeeds and subtract from 1, instead of summing the four probabilities \(P(X=1),\ldots,P(X=4)\).

## 7. Expected value and variance of the binomial distribution

For \(X\sim B(n,p)\), the expected value and variance have the formulas:

\[
\boxed{\mathbb{E}[X]=np}
\]

and

\[
\boxed{\operatorname{Var}(X)=np(1-p)=npq}.
\]

The standard deviation is:

\[
\boxed{\sigma_X=\sqrt{np(1-p)}}.
\]

### Explanation using indicator variables

Write \(X=I_1+\cdots+I_n\), where \(I_i\) is the indicator variable that the \(i\)-th trial succeeds. For each \(I_i\):

\[
\mathbb{E}[I_i]=p,\qquad
\operatorname{Var}(I_i)=p(1-p).
\]

By the linearity of expectation:

\[
\mathbb{E}[X]
=\sum_{i=1}^{n}\mathbb{E}[I_i]
=np.
\]

Because the trials are independent, the indicator variables are independent; the variance of the sum equals the sum of the variances:

\[
\operatorname{Var}(X)
=\sum_{i=1}^{n}\operatorname{Var}(I_i)
=np(1-p).
\]

### Interpretation

- \(np\) is the average number of successes across many repetitions of the entire experiment of \(n\) trials.
- \(np(1-p)\) measures the degree of dispersion of the number of successes around the average value.
- The standard deviation has the same unit as \(X\), namely the number of successes.

In the example \(n=5,p=0.3\):

\[
\mathbb{E}[X]=5\cdot0.3=1.5,
\]

\[
\operatorname{Var}(X)=5\cdot0.3\cdot0.7=1.05.
\]

The expected value 1.5 does not mean a single execution can yield 1.5 successful requests. X only takes integer values; 1.5 is the theoretical average over many repetitions of the experiment.

## 8. Conditions for using the binomial model

Before applying the formula, four conditions must be checked:

1. **Fixed number of trials:** there are exactly \(n\) trials in each execution of the experiment.
2. **Two outcomes:** each trial is classified as success or failure.
3. **Constant probability of success:** every trial has the same probability \(p\).
4. **Independence:** the outcome of one trial does not change the outcome probability of another trial.

If any condition is not satisfied, the binomial formula may no longer describe the problem accurately.

### Sampling without replacement

For example, selecting 5 products from a batch of only 20 products, some of which are defective, without returning the selected products to the batch. The selections depend on each other because the composition of the batch changes after each selection. The appropriate model is usually the **hypergeometric distribution**, not the binomial.

If the population is very large compared to the sample size and the success proportion remains nearly constant after each draw, the binomial distribution is sometimes used as an approximation. One must clearly state that this is an approximation and check the conditions of the problem.

### Success probability varying by trial

If the \(i\)-th trial has a different success probability \(p_i\), the total number of successes generally does not follow a binomial distribution \(B(n,p)\). In the case where the trials are still independent but have different probabilities, this sum can be described by the Poisson binomial distribution.

## 9. Computing the binomial distribution programmatically

With \(n\) and \(p\) known, we can compute the probability at a value \(k\) using combinations:

~~~python
from math import comb


def binomial_pmf(n, p, k):
    if not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")
    if not 0 <= p <= 1:
        raise ValueError("p must be between 0 and 1")
    if not isinstance(k, int) or k < 0 or k > n:
        return 0.0

    return comb(n, k) * (p ** k) * ((1 - p) ** (n - k))


def binomial_distribution(n, p):
    return {
        k: binomial_pmf(n, p, k)
        for k in range(n + 1)
    }


print(binomial_pmf(5, 0.3, 2))  # 0.3087
print(binomial_distribution(3, 0.5))
~~~

The binomial_pmf function computes the probability of having exactly \(k\) successes. The binomial_distribution function generates the full probability table from 0 to \(n\). For large data, combinations and powers can produce very large intermediate numbers or cause floating-point errors; in such cases, an appropriate numerical library or a more stable recurrence formula should be used.

One way to compute consecutive probabilities when \(0<p<1\) is to use the ratio:

\[
\frac{P(X=k+1)}{P(X=k)}
=\frac{n-k}{k+1}\cdot\frac{p}{1-p}.
\]

From a known value, one can sequentially derive the next value without recomputing factorials. The cases \(p=0\) or \(p=1\) should be handled separately because the denominator in the ratio can be 0.

## 10. Applications in computer science

- **Service reliability:** if each independent request has success probability \(p\), the number of successful requests in a batch of \(n\) requests can be modeled by the binomial distribution.
- **Software testing:** if each test case is modeled as pass or fail with a stable pass probability, the number of passing cases in a group can be analyzed using the binomial distribution.
- **Data transmission networks:** assuming independent and constant packet loss probability, the number of lost packets in a batch of sent packets follows a binomial distribution with “success” defined as packet loss.
- **Randomized algorithms:** the number of times a certain event occurs across independent steps can be modeled by a sum of Bernoulli variables.
- **Sampling and monitoring:** the number of records satisfying a criterion in an independent sample can be used to estimate the proportion of the criterion in the population.

In practice, independence and constant probability are assumptions that must be checked using domain knowledge of the system or data. If requests are jointly affected by a common outage, the outcomes may be correlated and the binomial model will misestimate the level of variation.

## 11. Common mistakes

- **Forgetting the combinatorial coefficient:** \(p^k(1-p)^{n-k}\) is only the probability of one specific ordering; one must multiply by \(\binom{n}{k}\) to count all success positions.
- **Confusing \(k\) with \(n\):** \(n\) is the total number of trials, \(k\) is the number of successes under consideration.
- **Using \(p\) for both success and failure:** failure has probability \(1-p\).
- **Ignoring independence:** having the same success probability does not mean the trials are independent.
- **Using binomial for sampling without replacement:** the probability of success usually changes after each draw.
- **Confusing “at least” with “exactly”:** \(P(X\geq k)\) is the sum from \(k\) to \(n\), whereas \(P(X=k)\) is only a single point probability.
- **Misinterpreting expected value as a guaranteed outcome:** \(np\) may not be an integer and is a theoretical average, not the number of successes in every trial run.
- **Forgetting to check the sum of probabilities:** the sum of \(P(X=k)\) from \(k=0\) to \(n\) must equal 1.

## 12. Self-check exercises

**Exercise 1.** A fair coin is tossed 4 times. \(X\) is the number of heads. Compute \(P(X=2)\).

**Answer:**

\[
P(X=2)=\binom42\left(\frac12\right)^2
\left(\frac12\right)^2
=\frac{6}{16}=\frac38.
\]

**Exercise 2.** A request has a success probability of \(0.8\). There are 3 independent requests. Compute the probability that all 3 succeed.

**Answer:**

\[
P(X=3)=\binom33(0.8)^3(0.2)^0=0.512.
\]

**Exercise 3.** For \(X\sim B(5,0.2)\), compute the probability of having no successes.

**Answer:**

\[
P(X=0)=\binom50(0.2)^0(0.8)^5=0.32768.
\]

**Exercise 4.** A system has 6 independent trials, with a success probability of \(0.1\) each. Compute the probability of having at least one success.

**Answer:**

\[
P(X\geq1)=1-(1-0.1)^6
=1-0.9^6
=0.468559.
\]

**Exercise 5.** A random variable \(X\sim B(20,0.25)\). Compute its expected value and variance.

**Answer:**

\[
\mathbb{E}[X]=20\cdot0.25=5,
\]

\[
\operatorname{Var}(X)=20\cdot0.25\cdot0.75=3.75.
\]

**Exercise 6.** A box contains 8 good products and 2 defective products. Three products are drawn consecutively without replacement. Can the binomial distribution with \(n=3,p=0.8\) be used directly?

**Answer:** The exact binomial model should not be used directly, because drawing without replacement makes the selections dependent on each other and the probability of drawing a good product changes after each draw. The hypergeometric model is more appropriate.

**Exercise 7.** An algorithm performs 10 independent tests, each with a bug detection probability of \(0.2\). What is the probability of detecting a bug exactly 3 times?

**Answer:**

\[
\begin{aligned}
P(X=3)
&=\binom{10}{3}(0.2)^3(0.8)^7\\
&=120\cdot0.008\cdot0.2097152\\
&\approx0.201326592.
\end{aligned}
\]

When using the binomial distribution, clearly determine the number of trials, the definition of success, the probability \(p\), and verify independence. Then select the right point probability or cumulative probability to compute. This modeling approach helps systematically analyze the number of successes in repetitive processes.