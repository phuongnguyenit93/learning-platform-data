# KL divergence and finiteness conditions

In the **Information Theory** chapter, this lesson studies the Kullback–Leibler (KL) divergence, a quantity that measures the difference between two probability distributions in the direction that takes the first distribution as the reference and the second distribution as the comparison model. The KL formula has the form of the expectation of the log ratio of probabilities or densities. However, being able to write the formula does not guarantee a finite value: if the model assigns probability 0 to an event that the true distribution can generate, KL equals infinity; even when there are no such zero-probability points, the sum or integral over an infinite domain can still diverge.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it trains the ability to reason about correctness, analyze algorithm growth, and model problems with mathematical notation and structures. KL divergence appears in data compression, Bayesian inference, probabilistic model evaluation, machine learning, and analyzing the amount of information lost when replacing a distribution with an approximate one.

After this lesson, learners can:

- Define KL divergence for discrete and continuous distributions.
- Explain the role of the direction `D(P‖Q)` and the units nats or bits.
- Distinguish the absolute continuity condition from the finite-integral condition.
- Identify cases where KL is infinite due to distribution `Q` omitting an event with positive probability under `P`.
- Explain why on a countably infinite domain, the support condition alone is still insufficient for KL to be finite.
- State the necessary and sufficient integral condition for KL to be finite when `P` is absolutely continuous with respect to `Q`.
- Prove non-negativity and the condition for achieving the value 0.
- Compute KL in common Bernoulli, categorical, and continuous distribution examples.
- Distinguish KL from a metric distance and from cross-entropy.
- Recognize numerical errors when probabilities are very small or equal to 0 in practical computation.

## 1. What does KL divergence measure?

Given two probability distributions `P` and `Q` on the same outcome space. We want to assess the average level of surprise when data is actually generated according to `P` but we describe or encode it using model `Q`.

The Kullback–Leibler divergence is denoted:

\[
D_{KL}(P\|Q).
\]

We can understand `P` as the source distribution or reference distribution, and `Q` as the approximate distribution. KL measures the extra average cost when using `Q` instead of `P` in a log-probability-based information representation.

The order of the two distributions is very important:

\[
D_{KL}(P\|Q)\ne D_{KL}(Q\|P)
\]

in general. When swapping positions, we are asking a different question: which distribution generates the data and which model is used to evaluate it.

KL is not a geometric distance in the usual sense. It is not symmetric and does not satisfy the triangle inequality. The term "divergence" helps avoid mistakenly treating it as a metric.

## 2. Definition for discrete distributions

Suppose `P` and `Q` are two distributions on a countable set of values `\mathcal X`, with:

\[
p(x)=P(X=x),\qquad q(x)=Q(X=x).
\]

The KL divergence under the natural logarithm is:

\[
\boxed{
D_{KL}(P\|Q)=\sum_{x\in\mathcal X}
p(x)\log\frac{p(x)}{q(x)}.
}
\]

Important conventions:

- If `p(x)=0`, the term at `x` is taken by convention to be 0, even when `q(x)=0`.
- If `p(x)>0` but `q(x)=0`, the divergence is `+∞`.
- If `p(x)>0` and `q(x)>0`, the term is `p(x)log(p(x)/q(x))`.

The natural logarithm gives the unit **nat**. If base-2 logarithm is used, the result is measured in **bits**:

\[
D_{KL}^{(2)}(P\|Q)
=\sum_xp(x)\log_2\frac{p(x)}{q(x)}.
\]

The two measures differ only by a change-of-base factor:

\[
D_{KL}^{(2)}(P\|Q)
=\frac{D_{KL}^{(e)}(P\|Q)}{\ln2}.
\]

## 3. General measure-theoretic definition

Definitions using sums or densities are special cases of a more general definition. For two probability distributions `P` and `Q`, if `P` is absolutely continuous with respect to `Q`, denoted `P≪Q`, there exists a Radon–Nikodym derivative:

\[
r=\frac{dP}{dQ}.
\]

Then:

\[
\boxed{
D_{KL}(P\|Q)=\int \log\left(\frac{dP}{dQ}\right)dP
=\int r\log r\,dQ.
}
\]

If `P` is not absolutely continuous with respect to `Q`, we define:

\[
\boxed{D_{KL}(P\|Q)=+\infty.}
\]

The condition `P≪Q` means that every event set with probability 0 under `Q` must also have probability 0 under `P`:

\[
Q(A)=0\Longrightarrow P(A)=0.
\]

In other words, `Q` must not omit a region of outcomes to which `P` still assigns positive probability. This is the first support condition for KL to be finite.

## 4. Definition for continuous variables

Suppose `P` and `Q` have densities `p(x)` and `q(x)` with respect to the same base measure, such as Lebesgue measure on `\mathbb R`. Then:

\[
\boxed{
D_{KL}(P\|Q)=\int_{\mathbb R}
p(x)\log\frac{p(x)}{q(x)}\,dx.
}
\]

We use similar conventions:

- `p(x)=0` contributes 0.
- `p(x)>0` and `q(x)=0` on a set with positive probability under `P` makes KL infinite.
- Only integrating over the region where `p(x)>0` contributes directly.

If `P` and `Q` do not have densities with respect to the same base measure, one should not try to apply the density formula mechanically. In that case, one must use the measure-theoretic definition or an appropriate common dominating measure.

For two continuous distributions, the probability at a single isolated point is usually 0. Therefore, having `q(x)=0` at a single point does not automatically make KL infinite; what matters is whether `Q` omits a set to which `P` assigns positive probability.

## 5. First condition: the support of `P` must lie within the probability support of `Q`

For discrete distributions, a necessary condition for KL to be finite is:

\[
\boxed{p(x)>0\Longrightarrow q(x)>0.}
\]

If there exists `x₀` such that `p(x₀)>0` while `q(x₀)=0`, then:

\[
p(x_0)\log\frac{p(x_0)}{q(x_0)}=+\infty,
\]

so:

\[
D_{KL}(P\|Q)=+\infty.
\]

In set notation, the probability support of `P` must lie within the probability support of `Q`:

\[
\operatorname{supp}_{P}\subseteq\operatorname{supp}_{Q}.
\]

For general distributions, the corresponding condition is `P≪Q`.

### Example: model assigning probability 0

Suppose:

\[
P(A)=0.2,\qquad P(B)=0.8,
\]

but model `Q` gives:

\[
Q(A)=0,\qquad Q(B)=1.
\]

Event `A` can occur under `P`, yet model `Q` treats it as impossible. Therefore:

\[
D_{KL}(P\|Q)=+\infty.
\]

This is not just a large approximation error; model `Q` cannot encode event `A` with a finite length under an ideal code based on `Q`.

## 6. Second condition: the sum or integral must converge

The condition `P≪Q` is necessary but not sufficient for KL to be finite on an infinite space.

For a finite set of values, if `q(x)>0` at every value where `p(x)>0`, then the KL sum consists of finitely many finite terms and is therefore finite.

However, on a countably infinite space, it is possible to have:

\[
p(x)>0\Longrightarrow q(x)>0
\]

for every `x`, while the sum:

\[
\sum_xp(x)\log\frac{p(x)}{q(x)}
\]

still diverges to `+∞`.

Similarly, for continuous variables, having `q(x)>0` almost surely under `P` does not guarantee that the integral of the log ratio has a finite value. The ratio `p(x)/q(x)` can grow too rapidly in the tails or on regions with very small probability.

Therefore, for KL to be finite, two levels must be checked:

1. `P` does not place probability mass on a region where `Q` assigns probability 0.
2. The log density ratio has finite expectation under `P`.

## 7. Necessary and sufficient integral condition for KL to be finite

Suppose `P≪Q` and let `r=dP/dQ`. The function `r log r` can be negative when `0<r<1`, but its negative part is always bounded in integral.

Indeed, for `0≤r≤1`, the function `-r\log r` attains its maximum value `1/e` at `r=1/e`. Since `Q` is a probability distribution:

\[
\int_{r<1}-r\log r\,dQ\le\frac1e.
\]

Therefore, the negative part cannot cause the KL integral to diverge to `−∞`. KL can only fail to be finite because the positive part of the integral grows without bound.

Define:

\[
\log^+(t)=\max(\log t,0).
\]

When `P≪Q`, the necessary and sufficient condition for KL to be finite is:

\[
\boxed{
\int \log^+\left(\frac{dP}{dQ}\right)dP<\infty.
}
\]

Written in terms of the Radon–Nikodym derivative:

\[
\boxed{
D_{KL}(P\|Q)<\infty
\iff
P\ll Q\ \text{and}\ 
\int r\log^+r\,dQ<\infty.
}
\]

For two densities `p,q` with respect to Lebesgue measure, this condition becomes:

\[
\boxed{
\int_{\{x:p(x)>q(x)\}}
p(x)\log\frac{p(x)}{q(x)}\,dx<\infty,
}
\]

together with the condition `q(x)>0` almost everywhere under `P`.

This is the exact characterization for the general case. In familiar finite-dimensional models, we usually check this condition via the support region, tail decay rates, and relevant moments.

## 8. Example: full support yet KL is still infinite

Consider the countable space `\{1,2,3,\ldots\}`. Set:

\[
p_n=c\frac1{n^2},
\]

where `c` is the normalizing constant so that the probabilities sum to 1. Choose distribution `Q`:

\[
q_n=Z^{-1}\frac{e^{-n}}{n^2},
\]

with `Z=\sum_{n\ge1}e^{-n}/n²` being a finite and positive normalizing constant.

We have `p_n>0` and `q_n>0` for all `n`, so `P≪Q`. However:

\[
\log\frac{p_n}{q_n}
=n+\log(cZ).
\]

Therefore:

\[
\begin{aligned}
D_{KL}(P\|Q)
&=\sum_{n\ge1}c\frac1{n^2}
\left(n+\log(cZ)\right).
\end{aligned}
\]

The dominant component contains:

\[
c\sum_{n\ge1}\frac1n,
\]

which is the divergent harmonic series. Hence:

\[
\boxed{D_{KL}(P\|Q)=+\infty.}
\]

This example demonstrates that two distributions with the same countable support can still have infinite KL divergence. `Q` assigns positive probability to every outcome, yet assigns too small a probability to large values compared with `P`.

## 9. Non-negativity: Gibbs' inequality

A fundamental property of KL is:

\[
\boxed{D_{KL}(P\|Q)\ge0.}
\]

Equality holds if and only if `P=Q` (in the sense that the two distributions are equal).

For discrete distributions, assume first that the necessary probabilities are positive. Use the inequality:

\[
\log t\le t-1,\qquad t>0.
\]

Substitute `t=q(x)/p(x)`:

\[
-\log\frac{q(x)}{p(x)}
\ge1-\frac{q(x)}{p(x)}.
\]

Multiply by `p(x)` and sum over `x`:

\[
\begin{aligned}
D_{KL}(P\|Q)
&=\sum_xp(x)\log\frac{p(x)}{q(x)}\\
&\ge\sum_xp(x)\left(1-\frac{q(x)}{p(x)}\right)\\
&=\sum_xp(x)-\sum_xq(x)\\
&=1-1=0.
\end{aligned}
\]

The case with a term `q(x)=0<p(x)` gives infinite KL, so the inequality still holds. The equality condition in `log t≤t−1` requires `t=1` at every point with `p(x)>0`; combined with probabilities summing to 1, this gives `P=Q`.

The general result for measurable spaces also follows from Jensen's inequality or Gibbs' inequality.

## 10. Example: KL between two Bernoulli distributions

Given:

\[
P=Bernoulli(p),\qquad Q=Bernoulli(q),
\]

with `0≤p,q≤1`. When `0<p,q<1`:

\[
\boxed{
D_{KL}(P\|Q)
=p\log\frac pq
+(1-p)\log\frac{1-p}{1-q}.
}
\]

### Numerical example

Take `p=0.5`, `q=0.25`. Using the natural logarithm:

\[
\begin{aligned}
D_{KL}(P\|Q)
&=0.5\log\frac{0.5}{0.25}
+0.5\log\frac{0.5}{0.75}\\
&=0.5\log2+0.5\log\frac23\\
&=0.5\log\frac43\\
&\approx0.14384\text{ nats}.
\end{aligned}
\]

If using base-2 logarithm, the result is approximately `0.20752 bits`.

### Boundary cases

- If `p>0` and `q=0`, then `D_{KL}=+∞`.
- If `p<1` and `q=1`, then `D_{KL}=+∞` because `P` assigns positive probability to outcome 0 while `Q` assigns probability 0 to that outcome.
- If `p=0` and `0≤q<1`, KL equals `−log(1−q)`; when `q=1`, KL is infinite.
- If `p=1` and `q>0`, KL equals `−log q`; if `q=0`, KL is infinite.
- If `p=q`, KL equals 0.

Because Bernoulli has a finite space, whenever no support omission occurs, KL is always finite.

## 11. Categorical distributions on a finite set

Given two categorical distributions on `K` classes:

\[
P=(p_1,\ldots,p_K),\qquad
Q=(q_1,\ldots,q_K).
\]

When `q_i>0` for all `i` with `p_i>0`:

\[
\boxed{
D_{KL}(P\|Q)=\sum_{i:p_i>0}
p_i\log\frac{p_i}{q_i}.
}
\]

Because the number of classes is finite, the support condition is sufficient for the value to be finite. If a classification model assigns probability 0 to a class that can appear in the true data, KL is infinite.

In machine learning, this explains why softmax with mathematically positive probabilities (prior to numerical rounding) or label smoothing of target distributions is often used. However, smoothing should be treated as an intentional modeling choice, not a way to hide label errors or data bugs.

## 12. Continuous KL and the difference between zero points and zero-probability regions

For continuous densities, `p(x)` and `q(x)` are density values, not point probabilities. Therefore, having `q(x₀)=0` at a single isolated point `x₀` usually does not affect the KL integral if that point has probability 0 under `P`.

What matters is a set `A` with:

\[
P(A)>0,\qquad Q(A)=0.
\]

Then `P` is not absolutely continuous with respect to `Q` and:

\[
D_{KL}(P\|Q)=+\infty.
\]

For example, if `P` has positive density on the interval `(0,1)` while `Q` is supported only on `(0,1/2)`, then the region `(1/2,1)` has positive probability under `P` but 0 under `Q`; KL is infinite.

Conversely, if `q(x)>0` on the entire region where `p(x)>0`, KL can still be infinite because the log ratio is not integrable, as in the case of two distributions with different tails.

## 13. Example: KL between two normal distributions

If `P` and `Q` are two univariate normal distributions with positive variance:

\[
P=N(\mu_P,\sigma_P^2),\qquad
Q=N(\mu_Q,\sigma_Q^2),
\]

then both densities are positive on the entire real line. Therefore the support condition is satisfied. The KL divergence is:

\[
\boxed{
D_{KL}(P\|Q)=\log\frac{\sigma_Q}{\sigma_P}
+\frac{\sigma_P^2+(\mu_P-\mu_Q)^2}
{2\sigma_Q^2}-\frac12.
}
\]

The value is finite for all `σ_P>0` and `σ_Q>0`.

In `d`-dimensional space, if both covariance matrices `Σ_P` and `Σ_Q` are positive definite, the formula is:

\[
\boxed{
\begin{aligned}
D_{KL}(P\|Q)=\frac12\bigl(&\operatorname{tr}(\Sigma_Q^{-1}\Sigma_P)
+(\mu_Q-\mu_P)^T\Sigma_Q^{-1}(\mu_Q-\mu_P)\\
&-d+\log\frac{\det\Sigma_Q}{\det\Sigma_P}\bigr).
\end{aligned}
}
\]

The positive-definiteness condition ensures that both distributions have positive densities over the entire `\mathbb R^d` space. If one distribution degenerates onto a plane or subspace while the other has full density on `\mathbb R^d`, one must check absolute continuity with respect to the measure; the matrix-inverse formula above cannot be applied.

## 14. KL, entropy, and cross-entropy

For discrete distributions on a finite set, the entropy of `P` is:

\[
H(P)=-\sum_xp(x)\log p(x).
\]

The cross-entropy of `P` relative to `Q` is:

\[
H(P,Q)=-\sum_xp(x)\log q(x).
\]

When the quantities are finitely well-defined and the support matches appropriately:

\[
\boxed{D_{KL}(P\|Q)=H(P,Q)-H(P).}
\]

Entropy `H(P)` is the inherent average uncertainty of source `P`. Cross-entropy `H(P,Q)` is the average code length when data from `P` is encoded using an optimal code for `Q`. Their difference is the extra cost incurred by using `Q` instead of `P`.

If `Q` assigns probability 0 to an event with positive probability under `P`, cross-entropy and KL are infinite. On infinite spaces, care must be taken with non-convergent sums; one should not separate two infinite expressions and subtract them by ordinary algebra.

## 15. KL is directed and is not a metric

KL is asymmetric. For example, with the two Bernoulli distributions earlier:

\[
D_{KL}(Bern(0.5)\|Bern(0.25))
\]

differs from:

\[
D_{KL}(Bern(0.25)\|Bern(0.5)).
\]

The direction `P‖Q` treats events under distribution `P` as the events to be described; model `Q` is heavily penalized if it assigns too small a probability to events that are common under `P`.

Because KL is asymmetric and does not satisfy the triangle inequality, it cannot be used directly as a metric distance in arbitrary geometric algorithms. Several symmetric quantities are constructed from KL, such as the Jensen–Shannon divergence:

\[
JS(P,Q)=\frac12D_{KL}(P\|M)
+\frac12D_{KL}(Q\|M),\qquad M=\frac12(P+Q).
\]

Jensen–Shannon is symmetric and always finite when using this mixture `M`; its square root is a metric on the space of distributions in standard settings.

## 16. Chain rule and decomposition of KL

For two joint distributions over a pair of variables `(X,Y)`, if the appropriate decomposition conditions are satisfied:

\[
\boxed{
D_{KL}(P_{XY}\|Q_{XY})
=D_{KL}(P_X\|Q_X)
+\mathbb E_{X\sim P_X}
\left[D_{KL}(P_{Y|X}\|Q_{Y|X})\right].
}
\]

This identity is called the **chain rule** of KL. It splits the difference between two joint distributions into:

- The difference between the marginal distributions of `X`.
- The average difference between the conditional distributions of `Y` given `X`, taking expectation under `P_X`.

If one of the parts is infinite, the identity is understood in the extended reals provided no indeterminate expression arises. In finite models with matching support, the formula is applied directly.

## 17. Data processing inequality

If `T` is a measurable transformation applied to the data, then:

\[
\boxed{
D_{KL}(P_X\|Q_X)
\ge D_{KL}(P_{T(X)}\|Q_{T(X)}).
}
\]

This is the **data processing inequality**. A transformation cannot increase the ability to distinguish two distributions if we only observe the transformed output.

For example, if we merge several fine-grained labels into a coarse label, part of the difference between `P` and `Q` may be lost. The KL after merging is no greater than the KL before merging.

This has implications in data compression, feature extraction, and machine learning pipelines: transformation steps can discard information that distinguishes the source distribution from the model.

## 18. KL in machine learning and optimization

### Evaluating probabilistic models

If true data is described by `P` and the predictive model is `Q_θ`, minimizing `D_KL(P‖Q_θ)` is equivalent to minimizing cross-entropy when the entropy of `P` is fixed and finite.

In classification, the true label can be described by a target distribution `P`, while the model's softmax output is `Q_θ`. Cross-entropy loss typically corresponds to the cross-entropy between these two distributions.

### Approximating distributions

In variational inference, we often find an approximate distribution `Q_θ` to be close to a target distribution `P` under a chosen KL direction. The direction of KL affects the optimal solution and how the model treats low-probability regions.

### Why are finiteness conditions needed?

If `Q_θ` assigns probability 0 to a region where `P` can generate data, the KL objective becomes infinite. If the density of `Q_θ` is too small in a region with significant probability under `P`, the objective can be very large or infinite due to the tails.

In practice, one must use parameterizations and numerical techniques that ensure stable log probabilities, while checking that the model covers possible outcomes.

## 19. Computing KL stably in practice

Computing KL directly can run into numerical issues when probabilities are very small or rounded to 0.

### Do not compute `log(0)` naively

If `p>0` and `q=0`, the mathematical result is infinite. In code, this case should be handled explicitly rather than letting the calculation produce `NaN` or a spurious value.

If `p=0`, the term is skipped according to the convention `0 log(0/q)=0`.

### Use log-probabilities

If the model already provides `log p` and `log q`, the term can be computed as:

\[
p(x)(\log p(x)-\log q(x)),
\]

avoiding dividing two very small probabilities before taking the logarithm.

### Log-sum-exp

When needing to compute the log of a sum of exponentials, use the log-sum-exp trick to reduce overflow and underflow:

\[
\log\sum_i e^{a_i}
=m+\log\sum_i e^{a_i-m},
\qquad m=\max_i a_i.
\]

### Probability smoothing

In discrete distributions, smoothing can avoid zero probabilities caused by finite samples. For example, adding a small pseudocount to counts before normalizing. However, this changes model `Q`; the smoothing rule and parameter must be documented clearly.

One should not silently replace every zero probability with an arbitrary epsilon and report the result as exact KL. One must distinguish the KL of the original model from the KL of the smoothed model.

## 20. Procedure for checking whether KL is finite

When asked to compute or prove that `D_KL(P‖Q)` is finite, proceed in order:

1. **Identify the outcome space:** finite, countably infinite, or continuous.
2. **Write the right definition:** sum, density integral, or definition via Radon–Nikodym derivative.
3. **Check direction:** identify `P` as the source distribution and `Q` as the comparison distribution; do not swap them.
4. **Check absolute continuity:** look for any set `A` where `P(A)>0` but `Q(A)=0`. If one exists, KL is infinite.
5. **If the space is finite:** when `q(x)>0` at every point with `p(x)>0`, KL is finite.
6. **If the space is infinite:** check the convergence of the sum or integral of the positive part of the log ratio.
7. **Inspect the tails:** compare the decay rates of `P` and `Q`; `Q` may be too small at rare values that still matter under `P`.
8. **Compute the value:** use sums/integrals or closed-form formulas when available.
9. **Check properties:** KL must be non-negative; equal to 0 if and only if the two distributions are equal.
10. **Check units and numerics:** state the log base, handle zero probabilities, and avoid numerical instability.

Before concluding, ask yourself:

- Is there any event with positive probability under `P` but zero under `Q`?
- Is the outcome space finite or infinite?
- If the supports match, does the sum or integral of the log ratio converge?
- Has the negative part of the integral been mistaken for the cause of divergence?
- Has the correct direction `P‖Q` been used?
- Is the result non-negative and in consistent units?

## 21. Common mistakes

| Mistake | Why is it wrong or insufficient? | How to fix |
|---|---|---|
| Assuming KL is always finite because both distributions are valid | `Q` may assign 0 to an event with positive probability under `P` | Check `P≪Q` first |
| Assuming having the same support is enough on an infinite space | The sum or integral of the log ratio can still diverge | Check integrability of the positive part |
| Confusing `D(P‖Q)` with `D(Q‖P)` | KL is asymmetric | Keep the order of source and model right |
| Treating KL as a metric distance | Not symmetric and does not satisfy the triangle inequality | Use the proper term divergence |
| Computing `0 log(0/q)` as a numerical error | The term is defined by convention as 0 | Skip terms where `p=0` |
| Ignoring the case `p>0,q=0` | The true value is infinite | Check support before computing |
| Seeing `q(x₀)=0` at a single point and concluding KL is infinite for a continuous variable | A single point usually has probability 0 | Check sets of positive probability, not just a point density value |
| Splitting into cross-entropy minus entropy when both are infinite | The subtraction `∞−∞` is indeterminate | Use the KL definition directly or convergence conditions |
| Smoothing zero probabilities without noting it | This changes distribution `Q` | Explicitly state the smoothed model and parameter |
| Using a negative result caused by numerical error | Theoretical KL is non-negative | Use stable computation and check rounding error |

## 22. Key takeaways

- `D_KL(P‖Q)` measures the directed discrepancy between source distribution `P` and comparison distribution `Q`.
- For discrete distributions, `D_KL(P‖Q)=Σ_x p(x)log(p(x)/q(x))`; for continuous densities, replace the sum with an integral.
- If there exists a set `A` such that `P(A)>0` but `Q(A)=0`, then KL equals `+∞`.
- The condition `P≪Q` is necessary but not sufficient for KL to be finite on an infinite space.
- When `P≪Q`, KL is finite if and only if the positive part `∫log⁺(dP/dQ)dP` is finite.
- On a finite set, the support condition `p(x)>0⇒q(x)>0` guarantees KL is finite.
- On a countably infinite or continuous space, one must additionally check convergence of the sum or integral.
- `D_KL(P‖Q)≥0`, and equals 0 when `P=Q`.
- KL is asymmetric and is not a metric; the unit is nats with natural log or bits with base-2 log.
- When computing, handle zero probabilities properly, use log-probabilities, and distinguish the original model from a smoothed model.
