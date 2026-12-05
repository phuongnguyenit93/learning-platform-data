# Discrete random variables and probability mass functions

In the **Computer Science Mathematical Foundations** module, random variables help convert the outcome of an experiment into a numerical value to model the number of errors, the number of requests arriving at a system, the number of trials, waiting time in discrete units, and many other uncertain quantities. A **discrete random variable** only takes values belonging to a finite or countable set. The **probability mass function** (PMF) gives the probability that the random variable takes each value; from the PMF, we can compute the probability of any set of values by addition.

## 1. From random experiments to random variables

A probability model consists of a sample space `Ω`, a family of events, and a probability function `P`. An elementary outcome `ω∈Ω` may be a configuration, a string, or a state. A random variable `X` is a function that assigns a real number to each outcome:

```text
X: Ω → ℝ
```

When the experiment yields outcome `ω`, the observed value of the random variable is `X(ω)`. The name “random” comes from the fact that before the experiment takes place, we do not know the outcome `ω`, so we also do not know the value `X(ω)`.

For example, toss three coins. The sample space consists of eight strings:

```text
Ω = {HHH, HHT, HTH, THH, HTT, THT, TTH, TTT}
```

Let `X(ω)` be the number of occurrences of heads `H`. Then `X` takes the values `0,1,2,3`. For example:

```text
X(HHH) = 3
X(HHT) = 2
X(TTT) = 0
```

A random variable is not a specific outcome; it is a rule that turns each outcome into a numerical value.

## 2. Discrete random variables

A random variable `X` is called **discrete** if the set of values it can take is finite or countable. Denote the set of values with positive probability by:

```text
S_X = {x ∈ ℝ | P(X=x) > 0}
```

`S_X` is called the support (the range of values with positive probability) of `X`. This set can be finite, such as `{1,2,3,4,5,6}`, or countably infinite, such as `{0,1,2,...}`.

Examples:

- Number of heads in three coin tosses: `S_X={0,1,2,3}`.
- Number of requests arriving at a server in a time interval: often modeled by non-negative integers `{0,1,2,...}`.
- Number of attempts until a test succeeds: can take `1,2,3,...`.
- Number of errors detected in a batch of `n` records: takes values `0,1,...,n`.

The sample space can be very large or even uncountable, yet a random variable can still be discrete if it only groups outcomes into finitely many or countably many values. For example, the time at which an event occurs may be a continuous real number, but the number of events occurring before a fixed time is a non-negative integer.

## 3. The event `X=x` and the probability of a value

For each real number `x`, denote:

```text
{X = x} = {ω ∈ Ω | X(ω)=x}
```

This is the event consisting of all elementary outcomes for which the random variable takes the value `x`. The probability `P(X=x)` is the probability of that event.

With the three-coin example, the event `{X=2}` consists of three outcomes `HHT`, `HTH`, `THH`. If the coin is fair and the tosses are independent:

```text
P(X=2) = 3/8
```

Similarly:

```text
P(X=0) = 1/8
P(X=1) = 3/8
P(X=3) = 1/8
```

We see that many different elementary outcomes can be mapped to the same value of `X`. When computing `P(X=x)`, one must sum the probabilities of all outcomes belonging to the event `{X=x}`.

## 4. Probability mass function (PMF)

For a discrete random variable `X`, the **probability mass function** is defined by:

```text
p_X(x) = P(X = x)
```

The PMF assigns a probability to each possible value. If `x` does not belong to the support, then `p_X(x)=0`.

The PMF must satisfy two conditions:

1. **Non-negativity:**

```text
p_X(x) ≥ 0 với mọi x
```

2. **Total probability equals one:**

```text
Σ_{x∈S_X} p_X(x) = 1
```

If listed over all real numbers, only finitely many or countably many values in the support contribute a non-`0` probability; therefore, we can write:

```text
Σ_{x∈ℝ} p_X(x) = 1
```

A PMF is not a probability density. For a discrete random variable, the probability at a specific value can be positive. For a continuous random variable with a density function, the probability at an exact point is `0`; probability is computed on an interval by integrating the density.

## 5. How to compute probabilities from the PMF

For a set of values `A⊆ℝ`, we have:

```text
P(X ∈ A) = Σ_{x∈A∩S_X} p_X(x)
```

Because the events `{X=x}` for different values of `x` are pairwise disjoint, the probability of their union equals the sum of the probabilities of each value.

For example, if `X` is the number of heads in three tosses of a fair coin, we have the PMF table:

| `x` | `p_X(x)=P(X=x)` |
|---:|---:|
| 0 | `1/8` |
| 1 | `3/8` |
| 2 | `3/8` |
| 3 | `1/8` |

Check the sum:

```text
1/8 + 3/8 + 3/8 + 1/8 = 1
```

Probability of at least two heads:

```text
P(X ≥ 2) = p_X(2) + p_X(3)
         = 3/8 + 1/8
         = 1/2
```

Probability of at most one head:

```text
P(X ≤ 1) = p_X(0) + p_X(1)
         = 1/8 + 3/8
         = 1/2
```

## 6. Constructing a PMF by counting elementary outcomes

If the sample space is finite and all elementary outcomes are equally likely, we can compute:

```text
p_X(x) = |{ω∈Ω : X(ω)=x}| / |Ω|
```

This is the method of counting the number of outcomes that produce the value `x`, divided by the total number of outcomes.

### 6.1. Example: sum of points of two dice

Roll two fair dice, distinguishing the first die and the second die. The sample space consists of `6×6=36` ordered pairs `(i,j)`. Set:

```text
X(i,j) = i + j
```

`X` takes values from `2` to `12`. The number of pairs producing each sum is respectively:

| Sum `x` | Number of pairs | `p_X(x)` |
|---:|---:|---:|
| 2 | 1 | `1/36` |
| 3 | 2 | `2/36` |
| 4 | 3 | `3/36` |
| 5 | 4 | `4/36` |
| 6 | 5 | `5/36` |
| 7 | 6 | `6/36` |
| 8 | 5 | `5/36` |
| 9 | 4 | `4/36` |
| 10 | 3 | `3/36` |
| 11 | 2 | `2/36` |
| 12 | 1 | `1/36` |

The PMF increases from sum `2` to `7`, then decreases symmetrically. The total number of pairs is:

```text
1+2+3+4+5+6+5+4+3+2+1 = 36
```

Therefore, the total probability equals `1`. In particular, `P(X=7)=6/36=1/6`, which is greater than the probability of getting sum `2` or `12`.

### 6.2. Why must ordered pairs be distinguished?

The outcomes `(1,6)` and `(6,1)` are two different elementary outcomes because the first die and the second die are distinguished. Both produce the sum `7`, so both contribute to `P(X=7)`. If one only lists unordered pairs and forgets the corresponding weights, the PMF will be wrong.

## 7. Common discrete distributions

The PMFs of many familiar models have a standard form. Recognizing the model helps write formulas quickly and check assumptions.

### 7.1. Bernoulli distribution

A random variable `X` has a Bernoulli distribution with parameter `p` if it represents an experiment with two outcomes, usually encoded as success `1` and failure `0`:

```text
P(X=1)=p
P(X=0)=1-p
0 ≤ p ≤ 1
```

For `0 < p < 1`, the PMF can be written compactly as:

```text
p_X(x) = p^x (1-p)^(1-x), x∈{0,1}
```

At the two boundary cases `p=0` or `p=1`, use `P(X=1)=p` and `P(X=0)=1-p` directly to avoid conventions regarding the power `0⁰`.

For example, `X=1` if an API request succeeds and `X=0` if it fails. The parameter `p` is the probability of success of a request in the model.

### 7.2. Binomial distribution

Perform `n` independent Bernoulli trials, each with probability of success `p`. Let `X` be the total number of successes. Then `X` has a binomial distribution:

```text
X ~ Binomial(n,p)
P(X=k) = C(n,k) p^k (1-p)^(n-k)
k = 0,1,...,n
```

`C(n,k)` is the number of ways to choose `k` successful trials among `n` positions. Each pattern with exactly `k` successes has probability `p^k(1-p)^(n-k)`; multiplying by the number of patterns gives the PMF.

For example, inspect `5` independent packets, each with error probability `p=0.1`. The probability of having exactly two faulty packets is:

```text
P(X=2) = C(5,2)(0.1)²(0.9)³
       = 10 × 0.01 × 0.729
       = 0.0729
```

### 7.3. Geometric distribution

Perform independent Bernoulli trials with probability of success `p`, and let `X` be the index of the first successful trial. Then `X` has support `{1,2,3,...}` and:

```text
P(X=k) = (1-p)^(k-1) p, k=1,2,...
```

For the first success to occur on trial `k`, the first `k−1` trials must fail and then trial `k` must succeed.

If the random variable is defined as the **number of failures before the first success**, the support starts from `0` and the PMF becomes:

```text
P(Y=k) = (1-p)^k p, k=0,1,2,...
```

The two conventions differ only by one unit: `X=Y+1`. When using the geometric distribution, one must state clearly whether the variable counts the number of trials or the number of failures.

### 7.4. Poisson distribution

A random variable `X` has a Poisson distribution with parameter `λ>0` if:

```text
P(X=k) = e^(-λ) λ^k / k!, k=0,1,2,...
```

This distribution often models the number of events occurring in a time interval or observation region when events appear independently at a stable average rate in an appropriate model.

For example, if the number of requests arriving at a queue in one minute is modeled as Poisson with `λ=3`, the probability of having no requests in that minute is:

```text
P(X=0) = e^(-3) 3^0 / 0! = e^(-3)
```

Poisson is an assumed model; actual data needs to be checked to see whether it fits the assumptions of rate and independence.

## 8. Cumulative distribution function (CDF)

Alongside the PMF, we often use the **cumulative distribution function** (CDF):

```text
F_X(x) = P(X ≤ x)
```

For a discrete random variable:

```text
F_X(x) = Σ_{t∈S_X, t≤x} p_X(t)
```

The CDF accumulates probabilities from the smallest values up to `x`. It has the properties:

- Non-decreasing: if `x₁≤x₂`, then `F_X(x₁)≤F_X(x₂)`.
- Bounded: `0≤F_X(x)≤1`.
- Right-continuous: `lim_{t↓x}F_X(t)=F_X(x)`.
- `lim_{x→−∞}F_X(x)=0` and `lim_{x→∞}F_X(x)=1`.

For a discrete variable, the CDF is a step function; the jump at `x` equals `P(X=x)`:

```text
p_X(x) = F_X(x) - lim_{t↑x} F_X(t)
```

For example, for the number of heads in three coin tosses, `F_X(1)=P(X≤1)=1/8+3/8=1/2`.

## 9. Events expressed via random variables

The PMF helps turn questions about a random variable into sums of probabilities over the support:

```text
P(X=x) = p_X(x)
P(X≤a) = Σ_{x≤a} p_X(x)
P(X>a) = 1 - F_X(a)
P(a<X≤b) = F_X(b) - F_X(a)
```

For a real threshold `a`, remember that `X` may only take integer values or another discrete set. For example, `P(X<2.5)` for a non-negative integer `X` equals `P(X≤2)`.

For a function `g`, the event `{g(X)∈B}` can also be computed by summing the PMF over all values `x` such that `g(x)∈B`:

```text
P(g(X)∈B) = Σ_{x∈S_X, g(x)∈B} p_X(x)
```

## 10. Distribution of a function of a random variable

If `Y=g(X)`, `Y` is also a discrete random variable when `X` is discrete. The PMF of `Y` is computed by summing the probabilities of all values `x` mapped to the same value `y`:

```text
p_Y(y) = P(Y=y)
       = Σ_{x∈S_X : g(x)=y} p_X(x)
```

One must not simply replace `x` with `g(x)` in the PMF if multiple values `x` have the same image `y`.

For example, `X` is the outcome of rolling a fair die and `Y=1` if `X` is even, `Y=0` if `X` is odd. Then:

```text
P(Y=1) = P(X∈{2,4,6}) = 3/6 = 1/2
P(Y=0) = P(X∈{1,3,5}) = 3/6 = 1/2
```

`Y` is a Bernoulli variable with `p=1/2`. Three different input values are grouped into one output value, so their probabilities must be summed.

## 11. Expectation of a discrete random variable

Expectation is the probability-weighted average value. With finite support, or an appropriately absolutely convergent series:

```text
E[X] = Σ_{x∈S_X} x p_X(x)
```

For a non-negative variable, the sum can be extended in the sense of the limit of partial sums; the expectation can be infinite. The expectation formula is a quantity derived from the PMF, not a value that `X` must necessarily take.

For example, with a fair die:

```text
E[X] = 1·(1/6) + 2·(1/6) + ... + 6·(1/6)
     = 21/6 = 3.5
```

A die does not have a face `3.5`; the expectation is the long-run average of outcomes across many independent trials in the same model.

## 12. How to check a PMF table

Suppose a table proposes values `p_X(x)`. To confirm it is a valid PMF, check:

1. All probabilities are non-negative.
2. The sum of probabilities over all possible values equals `1`.
3. Values outside the support have probability `0`.
4. The model generating the probabilities matches the assumptions of the experiment.

For example, the following table is not a valid PMF:

| `x` | `p_X(x)` |
|---:|---:|
| 0 | 0.2 |
| 1 | 0.5 |
| 2 | 0.4 |

All probabilities are non-negative, but the sum is `1.1`, exceeding `1`. This table cannot describe a probability distribution.

A table whose sum equals `1` but contains negative probabilities is also invalid. Both conditions are mandatory.

## 13. Applications in computer science

**Number of errors in a processing batch:** the random variable `X` counts the number of faulty records among `n` records. If each record fails independently with probability `p`, the binomial model can describe the PMF.

**Number of requests arriving at a system:** the random variable `N` counts the number of requests in a time interval. The Poisson distribution can be an approximate model when assumptions about the arrival process hold.

**Number of attempts to succeed:** the geometric random variable describes the number of attempts until a request is processed successfully, with independent trials and a stable probability of success.

**Output of a randomized algorithm:** `X` can count the number of times the algorithm takes a branch, the number of hash collisions, or the number of loop iterations. The PMF describes the probability of each cost level or outcome.

**Monte Carlo simulation:** each run generates a value of the random variable. The theoretical PMF helps compare simulated frequencies with the expected probability model.

## 14. Common mistakes

1. **Confusing an elementary outcome with a random variable:** the outcome is `ω`; the random variable is the function `X(ω)`.
2. **Thinking a random variable must take all real numbers:** a discrete variable takes only finitely many or countably many values.
3. **Counting only one outcome when multiple outcomes give the same value:** one must sum the probabilities of the entire event `{X=x}`.
4. **Forgetting the PMF sum equals one:** a sum less than or greater than `1` is a sign of a wrong table or missing values.
5. **Allowing negative probabilities:** a PMF is always non-negative.
6. **Using `|A|/|Ω|` when outcomes are not equally likely:** one must sum the actual probabilities of the outcomes.
7. **Confusing PMF with PDF:** a PMF gives probabilities at individual discrete values; a PDF is the density of a continuous variable.
8. **Confusing number of trials with number of failures in the geometric distribution:** the two conventions have supports starting from `1` and `0`.
9. **Assuming independent trials when using the binomial distribution:** the binomial formula requires independent trials and the same probability of success.
10. **Transforming a PMF by direct substitution:** if multiple `x` give the same `g(x)`, the corresponding probabilities must be summed.
11. **Treating expectation as a value guaranteed to appear:** the expectation may not belong to the support.
12. **Using the Poisson model without checking assumptions:** a distribution is a mathematical model, not automatically suitable for every count dataset.

## 15. Procedure for constructing a PMF

1. Identify the experiment, sample space `Ω`, and probabilities of elementary outcomes.
2. Define the random variable `X:Ω→ℝ` in words and by formula.
3. Determine the set of possible values `S_X`.
4. For each `x∈S_X`, describe the event `{X=x}`.
5. Compute `p_X(x)=P(X=x)` by counting or summing the probabilities of elementary outcomes.
6. Check that `p_X(x)≥0` and the sum of the PMF equals `1`.
7. Compute the requested probabilities by summing the PMF over the appropriate set of values.
8. If the distribution of `g(X)` is needed, group all input values with the same image and sum their probabilities.
9. State clearly the assumptions such as equal likelihood, independence, and constant probability of success.

## 16. Self-check

1. What is a random variable? Answer: a function from the sample space to the set of real numbers.
2. When is a random variable discrete? When the set of values it can take is finite or countable.
3. How is the PMF defined? `p_X(x)=P(X=x)`.
4. What are the two basic conditions of a PMF? Non-negative and summing to `1` over the support.
5. If multiple elementary outcomes give the same value `x`, how is `P(X=x)` computed? Sum the probabilities of all those outcomes.
6. For the number of heads in three fair coin tosses, what is `P(X=2)`? `3/8`.
7. What is the probability that the sum of two dice equals `7`? `6/36=1/6`.
8. What values does a Bernoulli distribution take? `0` and `1`.
9. What quantity does a binomial distribution count? The number of successes in a number of independent Bernoulli trials with the same probability.
10. What is the CDF of `X`? `F_X(x)=P(X≤x)`.
11. If `Y=g(X)` and multiple values `x` give the same `y`, how is the PMF of `Y` computed? Sum the PMF over all `x` satisfying `g(x)=y`.
12. Does the expectation necessarily belong to the support? No; the expectation is a probability-weighted average.

A discrete random variable turns the outcome of an experiment into a numerical quantity that can be analyzed. The PMF completely describes the probability of each value and allows computing the probability of any set of values by addition. When constructing a PMF, clearly determine the mapping from outcomes to values, collect all outcomes with the same image, and verify non-negativity and sum equal to one before using the distribution to analyze a system or algorithm.
