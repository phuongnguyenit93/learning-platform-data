# Negative binomial distribution and counting conventions

In the **Computer Science Mathematical Foundations** module, the negative binomial distribution models the number of failures occurring before reaching a fixed number of successes in independent Bernoulli trials. This distribution fits questions such as how many failed requests are needed before getting `r` successful requests, or how many trials must be performed to reach the `r`-th success. There are two common counting conventions: counting the number of failures and counting the total number of trials. The two random variables differ only by `r`, but the PMF and value domain are written differently.

## 1. Repeated Bernoulli trial model

Consider a sequence of independent trials, each having only two outcomes:

- Success, with probability `p`.
- Failure, with probability `q = 1-p`.

Suppose the success probability `p` is constant across trials and `0 < p ≤ 1`. We stop when `r` successes are observed, where `r` is a fixed positive integer.

Examples:

- Retrying a request until the server responds successfully `r` times.
- Testing independent builds until `r` builds pass.
- Retrying a data transfer operation until `r` acknowledged packets are received.
- Counting rejected records before collecting `r` valid records.

The conditions of independence and constant success probability are central to the model. If trials depend on each other or the success probability changes over time, the standard negative binomial formula may no longer be appropriate.

## 2. Two common counting conventions

Let `r` be the number of successes to achieve. There are two ways to define the random variable.

### 2.1. Counting the number of failures before the r-th success

Let `X` be the **total number of failures occurring before reaching the `r`-th success**. Then:

- `X` can equal `0` if the first `r` trials all succeed.
- `X` can equal `1, 2, 3, ...` depending on how many failures appear before the `r`-th success.
- The domain of values is `{0,1,2,...}`.

This is a common convention in many probability references:

```text
X ~ NegativeBinomial(r, p)
X = số thất bại trước thành công thứ r
```

### 2.2. Counting the total number of trials until the r-th success

Let `Y` be the **total number of trials needed to achieve the `r`-th success**, including both successes and failures.

Because there must be at least `r` successes:

```text
Y ∈ {r, r+1, r+2, ...}
```

Whenever the process ends at the `r`-th success, the total number of trials consists of exactly `r` successes and `X` failures. Therefore:

```text
Y = X + r
X = Y - r
```

These are two ways of counting the same process. When reading formulas or using programming libraries, always check whether the variable counts failures or total trials.

## 3. Probability mass function when counting failures

With `X` as the number of failures before the `r`-th success, for `X=k` to occur:

1. In total there must be `k+r` trials.
2. The final trial must be the `r`-th success.
3. In the first `k+r-1` trials, there must be exactly `r-1` successes and `k` failures.

We choose the positions of the `r-1` successes among the first `k+r-1` positions. The number of ways is:

```text
C(k+r-1, r-1)
```

Each such sequence has probability `p^r q^k`, because it contains `r` successes and `k` failures. Therefore the PMF is:

```text
P(X=k) = C(k+r-1, r-1) p^r (1-p)^k
k = 0, 1, 2, ...
```

Where `C(n,j)` is the binomial coefficient, `p` is the probability of success, and `q=1-p` is the probability of failure.

### 3.1. Checking the initial values

For `k=0`, there are no failures before the `r`-th success; the first `r` trials must all succeed:

```text
P(X=0) = C(r-1, r-1) p^r = p^r
```

For `k=1`, there is exactly one failure before reaching `r` successes:

```text
P(X=1) = C(r, r-1) p^r q = r p^r q
```

This makes sense because the single failure can be in one of `r` positions before the final success.

## 4. Probability mass function when counting total trials

With `Y=X+r`, let `n` be the total number of trials. For the `r`-th success to appear on exactly trial `n`:

- Trial `n` is a success.
- Among the preceding `n-1` trials, there are exactly `r-1` successes.
- The number of prior failures is `n-r`.

There are `C(n-1,r-1)` ways to choose the positions of the `r-1` successes in the first `n-1` positions. Each sequence has probability `p^r q^(n-r)`. Thus:

```text
P(Y=n) = C(n-1, r-1) p^r (1-p)^(n-r)
n = r, r+1, r+2, ...
```

This formula is equivalent to the formula for `X`: substituting `k=n-r` gives:

```text
P(Y=n) = P(X=n-r)
```

### 4.1. Why do the combinatorial coefficients look different?

In the `X=k` convention, we choose the positions of `r-1` successes in the first `k+r-1` trials, because the last trial is already fixed as the `r`-th success.

In the `Y=n` convention, we choose the positions of `r-1` successes in the first `n-1` trials, and then trial `n` is the final success.

Since `n=k+r`, the two coefficients are actually identical:

```text
C(k+r-1, r-1) = C(n-1, r-1)
```

## 5. Complete example with r = 3

A system processes requests independently. Each request has success probability `p=0.6` and failure probability `q=0.4`. We stop when `3` successful requests are received.

Let `X` be the number of failed requests before the third success. The probability of having exactly two failures is:

```text
P(X=2) = C(2+3-1, 3-1) (0.6)^3 (0.4)^2
       = C(4,2) × 0.216 × 0.16
       = 6 × 0.03456
       = 0.20736
```

In the total-trials counting convention, the corresponding event is achieving the third success on trial `5`:

```text
P(Y=5) = C(5-1, 3-1) (0.6)^3 (0.4)^(5-3)
       = C(4,2) × 0.216 × 0.16
       = 0.20736
```

The two results are equal because `Y=X+3`; `X=2` corresponds to `Y=5`.

## 6. Another example: second success

Suppose each test has pass probability `p=0.8`. We want to know the probability of needing exactly `4` failures before getting the second success.

With `r=2`, `k=4`, `q=0.2`:

```text
P(X=4) = C(4+2-1, 2-1) (0.8)^2 (0.2)^4
       = C(5,1) × 0.64 × 0.0016
       = 5 × 0.001024
       = 0.00512
```

In the total-trials counting convention, this is the probability that the second success occurs on trial `6`.

## 7. Geometric distribution as a special case

The geometric distribution describes the number of failures before the first success, or the total number of trials until the first success, depending on the convention.

When `r=1`, the negative binomial formula for the number of failures becomes:

```text
P(X=k) = C(k,0) p(1-p)^k
       = p(1-p)^k, k=0,1,2,...
```

This is the geometric distribution under the failure-counting convention.

If `Y=X+1` is the index of the first successful trial, then:

```text
P(Y=n) = p(1-p)^(n-1), n=1,2,3,...
```

Therefore, the geometric distribution is the `r=1` case of the negative binomial distribution.

## 8. Relationship with the binomial distribution

Both distributions are based on independent Bernoulli trials with success probability `p`, but their stopping conditions differ:

| Distribution | What is fixed | Random variable counted |
|---|---|---|
| Binomial `Binomial(n,p)` | Number of trials `n` | Number of successes in `n` trials |
| Negative binomial `NegativeBinomial(r,p)` | Target number of successes `r` | Number of failures before the `r`-th success |

For the binomial distribution, the number of trials is fixed while the number of successes varies. For the negative binomial distribution, the number of successes is fixed while the number of failures and the total number of trials vary.

Examples:

- “Out of `10` requests, how many requests succeed?” is a binomial problem.
- “How many failed requests are needed before getting `10` successful requests?” is a negative binomial problem.

## 9. Expected value and variance

Suppose `0<p≤1`, `r` is a positive integer, and the trials are independent. We can decompose `X` into the sum of failure counts between consecutive successes:

```text
X = G₁ + G₂ + ... + Gᵣ
```

Where each `Gᵢ` is the number of failures before a subsequent success. The `Gᵢ` are independent and identically distributed with a geometric distribution under the failure-counting convention:

```text
P(Gᵢ=k) = p(1-p)^k, k=0,1,2,...
E[Gᵢ] = (1-p)/p
Var(Gᵢ) = (1-p)/p²
```

Because expected values add and variances add for independent variables:

```text
E[X] = r(1-p)/p
Var(X) = r(1-p)/p²
```

For `Y=X+r` as the total number of trials:

```text
E[Y] = E[X] + r = r/p
Var(Y) = Var(X) = r(1-p)/p²
```

Adding a constant shifts the expected value but does not change the variance.

### 9.1. Intuition check

- When `p` increases, each trial is more likely to succeed, so the expected number of failures decreases.
- When `r` increases, more successes are required, so both the expected number of failures and expected total number of trials increase.
- When `p=1`, every trial succeeds: `X=0`, `Y=r`, variance equals `0`.

## 10. Probability generating function

Under the convention where `X` counts failures, the probability generating function (PGF) is:

```text
G_X(z) = E[z^X]
       = (p / (1-(1-p)z))^r
```

The expression is valid when `|(1-p)z|<1` and can be used to derive moments by differentiating at `z=1` when the required derivatives exist.

Because `Y=X+r`, the PGF of the total number of trials is:

```text
G_Y(z) = z^r G_X(z)
```

The PGF shows that the negative binomial distribution is the sum of `r` independent geometric variables with the same parameter, and also helps compute the distribution of sums of independent count variables with the same `p`.

## 11. Recurrence relation between probabilities

Set:

```text
p_k = P(X=k)
```

For `0<p≤1`, from the PMF and the ratio of two consecutive binomial coefficients:

```text
p₀ = p^r
pₖ₊₁ = pₖ × (1-p) × (k+r)/(k+1)
```

This relation allows computing the PMF sequentially without recomputing factorials and binomial coefficients at each value.

Pseudocode example:

```text
negative_binomial_pmf(r, p, K):
    q = 1 - p
    prob = p^r
    output[0] = prob

    for k = 0 .. K-1:
        prob = prob * q * (k+r)/(k+1)
        output[k+1] = prob

    return output
```

The algorithm above computes probabilities for `k=0,...,K`. The sum of probabilities computed up to `K` is usually less than `1` because there is still probability in the tail `X>K`; it should not be renormalized if the goal is to preserve the exact theoretical PMF.

## 12. Modeling counts with variance greater than expected value

Under the failure-counting convention:

```text
μ = E[X] = r(1-p)/p
Var(X) = r(1-p)/p²
```

Therefore:

```text
Var(X) = μ/p = μ + μ²/r
```

For `0<p<1`, the variance is greater than the expected value. This characteristic is called **overdispersion**. It makes the negative binomial distribution useful when count data fluctuates more than a simple Poisson model typically describes.

If the expected value `μ` is known and shape parameter `r` is chosen, we can write:

```text
p = r/(r+μ)
1-p = μ/(r+μ)
Var(X) = μ + μ²/r
```

The larger `r` is, the smaller the `μ²/r` term becomes; as `r` increases while keeping `μ` fixed, the negative binomial distribution approaches a Poisson distribution with expected value `μ`.

## 13. Conditions and limitations of the model

The standard negative binomial distribution is based on the assumptions:

1. Each trial has two outcomes: success or failure.
2. The trials are independent of each other.
3. The success probability `p` is the same across every trial.
4. The process stops immediately upon achieving `r` successes.
5. `r` is a fixed positive integer in the basic counting model.

If the success probability changes across trials, or previous outcomes affect subsequent ones, the standard PMF formula may not describe the data accurately.

If `p=0`, success never occurs, so the time to achieve the `r`-th success is infinite; there is no proper probability distribution on the finite integers for `X` or `Y`. If `p=1`, the distribution is degenerate at `X=0` and `Y=r`.

## 14. Lack of general memorylessness when r > 1

The geometric distribution (`r=1`) has the memoryless property: if one has failed several times without succeeding yet, the remaining number of failures has the same distribution as initially.

For a negative binomial distribution with `r>1`, the remaining number of failures depends on the number of successes already achieved. If `j` successes have already been achieved, we only need `r-j` more successes; the remaining number of failures has a negative binomial distribution with shape parameter `r-j`.

Therefore, the memoryless property of the geometric distribution should not be applied to the entire negative binomial distribution when `r>1`.

## 15. Applications in computer science

**Retrying network requests:** each send has success probability `p`; the random variable counts failed sends before receiving `r` successful acknowledgments. The model requires assuming independent attempts and stable success probability.

**Software testing:** an automated test has pass probability `p`. One can model the number of failures before obtaining `r` passes, for example to estimate testing effort when the success rate is low.

**Collecting valid data:** if each record is accepted independently with probability `p`, the number of rejected records before obtaining `r` valid records can be described by the negative binomial distribution.

**Counting rare events:** when count data has variance larger than expected value, the negative binomial distribution can model variation better than Poisson, after checking the assumptions and data-generating process.

One should not conclude that every trial count in a system follows a negative binomial distribution. Independence, stability of success probability, and the actual stopping mechanism must be verified.

## 16. Procedure for choosing the right convention and computing probabilities

1. Identify the Bernoulli trial and the meaning of “success”.
2. Determine the success probability `p` and failure probability `q=1-p`.
3. Determine the target number of successes `r`.
4. Carefully read the variable to count: number of failures `X` or total number of trials `Y`.
5. If counting failures, use `k=0,1,2,...` and PMF `C(k+r-1,r-1)p^r q^k`.
6. If counting total trials, use `n=r,r+1,...` and PMF `C(n-1,r-1)p^r q^(n-r)`.
7. Check whether the event in the problem truly has the `r`-th success appearing on the last trial.
8. For expected value and variance, use the formulas matching the chosen convention.
9. Check the assumptions of independence, constant probability, and the stopping condition.
10. Cross-check the result using a small case, such as `k=0` or `n=r`.

## 17. Common mistakes

1. **Confusing the number of failures with the total number of trials:** the two variables differ by exactly `r` units.
2. **Using the wrong value domain:** the number of failures starts from `0`, while the total number of trials starts from `r`.
3. **Using the wrong combinatorial coefficient:** counting failures uses `C(k+r-1,r-1)`; counting total trials uses `C(n-1,r-1)`.
4. **Forgetting the final success probability:** the event stops at the `r`-th success, so the last trial must be a success.
5. **Swapping the roles of `p` and `1-p`:** the exponent of `p` is the number of successes `r`; the exponent of `q` is the number of failures.
6. **Confusing with the binomial distribution:** binomial fixes the number of trials; negative binomial fixes the number of successes.
7. **Forgetting the `r=1` case:** this is the geometric distribution under the corresponding convention.
8. **Assuming independence without checking:** dependent trials change the distribution.
9. **Treating `p=0` as a valid distribution on finite integers:** when there is no possibility of success, the process never reaches the target.
10. **Assuming every negative binomial distribution is memoryless:** memorylessness belongs only to the geometric case `r=1`.
11. **Normalizing a truncated PMF sum to one:** if only computing up to `K`, the remaining tail still has positive probability.
12. **Using negative binomial for data just because variance is large:** the generating mechanism and assumptions must be checked, not just comparing two statistics.

## 18. Self-check

1. What does the negative binomial distribution model? Answer: the number of failures before achieving a fixed number of successes, or the total number of trials until the target success under the corresponding convention.
2. For `X` counting the number of failures before the `r`-th success, what is the support? `{0,1,2,...}`.
3. What is the PMF of `X`? `P(X=k)=C(k+r-1,r-1)p^r(1-p)^k`.
4. If `Y` counts total trials, what is the relationship between `X` and `Y`? `Y=X+r`.
5. What is the support of `Y`? `{r,r+1,r+2,...}`.
6. Why is there the coefficient `C(k+r-1,r-1)`? Because we choose the positions of `r−1` successes among the `k+r−1` trials before the final success.
7. When `r=1`, what distribution does the negative binomial distribution become? The geometric distribution.
8. In what condition do the binomial and negative binomial distributions differ? Binomial fixes the number of trials; negative binomial fixes the target number of successes.
9. What is the expected number of failures? `r(1-p)/p`.
10. What is the variance of the number of failures? `r(1-p)/p²`.
11. If `p=1`, what are `X` and `Y`? `X=0`, `Y=r` with probability `1`.
12. When `r>1`, does the negative binomial distribution have the memoryless property like the geometric distribution? No.

The negative binomial distribution describes an independent trial process until reaching `r` successes. The formula can count the number of failures or the total number of trials; the two conventions are related via `Y=X+r`. Clearly determine which variable is being counted, use the right support and combinatorial coefficient, and verify the assumptions of independence and constant success probability before applying the model.