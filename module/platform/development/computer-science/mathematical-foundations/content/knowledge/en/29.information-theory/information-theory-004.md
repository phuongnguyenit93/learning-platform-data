# Mutual information and statistical dependence

When observing a random variable `Y`, what more can we learn about variable `X`? **Mutual information** (MI) measures the average amount of information shared by two variables: it indicates how much the uncertainty about `X` decreases when `Y` is known, or vice versa. If two variables are independent, knowing one does not help predict the other and mutual information is 0. If they are dependent, mutual information is positive in the usual case with finite entropy.

Mutual information is a general measure of dependence, capable of detecting nonlinear relationships that Pearson correlation cannot detect. It is used in feature selection, data compression, communications, network analysis, and evaluating the informativeness of a measurement. This lesson belongs to the **Information Theory** chapter of the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, where entropy and probabilistic quantities help quantify information structure. We will build MI from entropy, relate it to KL divergence, examine important properties, and compute it through examples.

## 1. From uncertainty to mutual information

The entropy of a discrete random variable `X` measures the average uncertainty of that variable:

\[
\boxed{H(X)=-\sum_xp_X(x)\log_2p_X(x).}
\]

Convention `0 log₂ 0 = 0`. If `X` has two equally likely outcomes, the entropy is 1 bit; if `X` always takes one value, the entropy is 0.

When `Y` is also known, the remaining uncertainty about `X` is measured by **conditional entropy**:

\[
\boxed{H(X\mid Y)=\sum_y p_Y(y)H(X\mid Y=y).}
\]

Mutual information is the amount of entropy reduced thanks to observing `Y`:

\[
\boxed{I(X;Y)=H(X)-H(X\mid Y).}
\]

Interpretation:

- `H(X)`: uncertainty about `X` before observing `Y`.
- `H(X|Y)`: average remaining uncertainty about `X` after knowing `Y`.
- `I(X;Y)`: average amount of information that `Y` provides about `X`.

Since the roles of `X` and `Y` can be swapped, we also have:

\[
\boxed{I(X;Y)=H(Y)-H(Y\mid X).}
\]

Mutual information measures symmetric statistical dependence between two variables; it does not determine which variable causes the other.

## 2. Formula from the joint distribution

For two discrete variables `X` and `Y`, let `p(x,y)=P(X=x,Y=y)` be the joint distribution, and `p_X(x)` and `p_Y(y)` be the marginal distributions. We have:

\[
H(X)=-\sum_xp_X(x)\log_2p_X(x),
\]

and:

\[
H(X\mid Y)=-\sum_{x,y}p(x,y)
\log_2\frac{p(x,y)}{p_Y(y)}.
\]

Taking the difference of the two quantities:

\[
\begin{aligned}
I(X;Y)
&=H(X)-H(X\mid Y)\\
&=\sum_{x,y}p(x,y)
\log_2\frac{p(x,y)}{p_X(x)p_Y(y)}.
\end{aligned}
\]

Therefore:

\[
\boxed{
I(X;Y)=\sum_{x,y}p(x,y)
\log_2\frac{p(x,y)}{p_X(x)p_Y(y)}.
}
\]

Only pairs `(x,y)` with `p(x,y)>0` need to be considered; terms with probability 0 are taken by convention to contribute 0. If the denominator is 0, the corresponding numerator is also 0 for a valid distribution, so that pair does not contribute to the sum.

The expression compares the joint distribution `p(x,y)` with the product of the marginal distributions `p_X(x)p_Y(y)`. If the two variables are independent, these two distributions are equal at every possible outcome pair and MI equals 0.

## 3. Relationship with Kullback–Leibler divergence

The Kullback–Leibler (KL) divergence between two discrete distributions `P` and `Q` is:

\[
D_{KL}(P\Vert Q)
=\sum_zP(z)\log_2\frac{P(z)}{Q(z)},
\]

provided `Q(z)>0` wherever `P(z)>0`. KL divergence is asymmetric and is not a distance in the metric sense.

If we take `P` as the joint distribution of `(X,Y)` and `Q` as the product of the marginal distributions, we obtain:

\[
\boxed{I(X;Y)=D_{KL}\big(P_{XY}\Vert P_XP_Y\big).}
\]

Therefore, mutual information measures the difference between:

- the actual joint distribution of the two variables;
- the hypothetical distribution if the two variables were independent while keeping the same marginal distributions.

If the joint distribution equals the product of the two marginal distributions, MI is 0. The more they differ in KL divergence, the greater the statistical dependence under this information measure.

## 4. Independence example: mutual information equals 0

Suppose `X` and `Y` are the outcomes of two independent trials, each taking 0 or 1 with equal probability:

\[
P(X=0)=P(X=1)=\frac12,
\]

\[
P(Y=0)=P(Y=1)=\frac12.
\]

Because of independence, each outcome pair has probability `1/4`:

| `X` | `Y` | `p(x,y)` | `p_X(x)p_Y(y)` |
|---:|---:|---:|---:|
| 0 | 0 | 0.25 | 0.25 |
| 0 | 1 | 0.25 | 0.25 |
| 1 | 0 | 0.25 | 0.25 |
| 1 | 1 | 0.25 | 0.25 |

Each ratio inside the log equals 1, so:

\[
I(X;Y)=\sum_{x,y}\frac14\log_2 1=0\text{ bits}.
\]

Knowing `Y` does not reduce uncertainty about `X`:

\[
H(X\mid Y)=H(X)=1\text{ bit}.
\]

## 5. Complete dependence example

Suppose `X` is a fair bit and `Y=X`. Then:

\[
P(X=0,Y=0)=\frac12,\qquad
P(X=1,Y=1)=\frac12,
\]

while the two pairs `(0,1)` and `(1,0)` have probability 0.

Knowing `Y` determines `X` exactly, therefore:

\[
H(X)=1,\qquad H(X\mid Y)=0.
\]

It follows that:

\[
\boxed{I(X;Y)=1\text{ bit}.}
\]

The two variables share the entire 1 bit of information of `X`. This is the case of complete dependence in the fair-bit model.

## 6. Hand-calculation example: two bits with noisy correlation

Consider the joint distribution:

| `X` | `Y` | Probability |
|---:|---:|---:|
| 0 | 0 | 0.4 |
| 0 | 1 | 0.1 |
| 1 | 0 | 0.1 |
| 1 | 1 | 0.4 |

The marginal distribution of each variable is:

\[
P(X=0)=P(X=1)=P(Y=0)=P(Y=1)=0.5.
\]

If independent, the probability of each pair would be `0.5×0.5=0.25`. Substituting into the MI formula:

\[
\begin{aligned}
I(X;Y)
={}&0.4\log_2\frac{0.4}{0.25}
+0.1\log_2\frac{0.1}{0.25}\\
&+0.1\log_2\frac{0.1}{0.25}
+0.4\log_2\frac{0.4}{0.25}\\
={}&0.8\log_2(1.6)+0.2\log_2(0.4)\\
\approx{}&\boxed{0.2781\text{ bits}.}
\end{aligned}
\]

We can also compute it via conditional entropy. When `Y` is known, the probability that `X` matches `Y` is 0.8 and differs from `Y` is 0.2. Therefore:

\[
H(X\mid Y)
=-0.8\log_2(0.8)-0.2\log_2(0.2)
\approx0.7219.
\]

Since `H(X)=1` bit:

\[
I(X;Y)=1-0.7219\approx0.2781\text{ bits}.
\]

The results of the two methods coincide.

## 7. Non-negativity and independence condition

KL divergence is always non-negative:

\[
D_{KL}(P\Vert Q)\ge0,
\]

and equals 0 when the two distributions are equal (on an appropriate support). Since MI is the KL divergence between the joint distribution and the product of the marginals:

\[
\boxed{I(X;Y)\ge0.}
\]

Furthermore:

\[
\boxed{I(X;Y)=0\iff X\text{ and }Y\text{ are independent}.}
\]

This holds for general random variables when MI is defined via the KL divergence between the joint distribution and the product of marginals; it does not require the variables to be discrete. For continuous variables, one must use the general distributional definition rather than only the density formula if no density exists.

If MI is finite and positive, the two variables are dependent. For discrete variables with finite entropy, MI is always finite and the condition above applies directly.

## 8. Upper bound on mutual information

From:

\[
I(X;Y)=H(X)-H(X\mid Y),
\]

and the non-negativity of conditional entropy in the discrete case, we have:

\[
I(X;Y)\le H(X).
\]

Because MI is symmetric, simultaneously:

\[
I(X;Y)\le H(Y).
\]

Therefore:

\[
\boxed{0\le I(X;Y)\le\min(H(X),H(Y)).}
\]

The upper bound tells us that one variable cannot provide more information than the total uncertainty of the other variable. For finite discrete variables, all entropies are finite. For continuous variables, do not apply this bound by replacing `H` with differential entropy because differential entropy can be negative; relationships must be expressed using MI and appropriate existence conditions.

## 9. Conditional mutual information

When a third variable `Z` is already known, the amount of information that `X` and `Y` still share is called **conditional mutual information**:

\[
\boxed{I(X;Y\mid Z)=H(X\mid Z)-H(X\mid Y,Z).}
\]

For discrete variables:

\[
I(X;Y\mid Z)
=\sum_zp(z)I(X;Y\mid Z=z).
\]

This quantity is non-negative. It measures the remaining dependence between `X` and `Y` after fixing information about `Z`.

For example, `X` and `Y` may vary together because both are influenced by `Z`. Once `Z` is known, the dependence between `X` and `Y` may decrease or vanish. Therefore, unconditional MI and conditional MI answer two different questions.

## 10. Chain rule

Mutual information satisfies the **chain rule**:

\[
\boxed{I(X;Y,Z)=I(X;Y)+I(X;Z\mid Y).}
\]

Where `I(X;Y,Z)` is the information between `X` and the pair `(Y,Z)`. We can understand this as:

- `I(X;Y)`: information gained from `Y`.
- `I(X;Z|Y)`: additional information gained from `Z` after knowing `Y`.

This rule shows that additional information depends on what is already known. If `Z` completely repeats the information contained in `Y`, the conditional additional part may be 0.

Another form is:

\[
I(X;Y,Z)=I(X;Z)+I(X;Y\mid Z).
\]

The two decompositions are equal, but the order of acquiring information differs.

## 11. Data processing inequality

If `X→Y→Z` forms a Markov chain, meaning that given `Y`, `Z` is independent of `X`, then the **Data Processing Inequality** (DPI) states that:

\[
\boxed{I(X;Z)\le I(X;Y).}
\]

Meaning: processing `Y` to produce `Z` cannot increase the amount of information about `X` under the condition that the processing step only receives `Y` and has no external source of information.

For example, `X` is the original message, `Y` is the message after passing through a noisy channel, and `Z` is the result of compression or transformation based solely on `Y`. The post-processing step cannot recover information about `X` that was lost in the earlier channel.

DPI is an important result when evaluating features, data transformations, and signal processing chains.

## 12. Mutual information in the continuous case

If `X` and `Y` have a joint distribution with density `f_{XY}(x,y)` and marginal densities `f_X(x)`, `f_Y(y)`, mutual information is written:

\[
\boxed{
I(X;Y)=\int_{\mathbb R^2}f_{XY}(x,y)
\log_2\frac{f_{XY}(x,y)}{f_X(x)f_Y(y)}\,dx\,dy.
}
\]

The integral is taken only over the region where the joint density is positive; support and integrability conditions must be understood according to the definition of KL divergence. MI may be finite or infinite.

If the differential entropies are all finite and the subtractions are well-defined, one can write:

\[
I(X;Y)=h(X)+h(Y)-h(X,Y),
\]

or:

\[
I(X;Y)=h(X)-h(X\mid Y).
\]

Here `h` is **differential entropy**. Unlike discrete entropy, differential entropy can be negative and depends on the unit of measurement. Therefore, defining MI via KL is the more foundational and safer approach; one should not mechanically apply every intuition about discrete entropy to differential entropy.

## 13. Gaussian example and correlation coefficient

If `(X,Y)` follows a bivariate normal distribution with Pearson correlation coefficient `ρ` and `|ρ|<1`, the mutual information is:

\[
\boxed{I(X;Y)=-\frac12\log_2(1-\rho^2)\text{ bits}.}
\]

In the bivariate Gaussian case, the correlation coefficient determines MI. The formula shows:

- If `ρ=0`, then `I(X;Y)=0`; for a bivariate normal distribution, two uncorrelated variables are also independent.
- As `|ρ|` increases, MI increases.
- The positive or negative sign of `ρ` does not change MI because the formula depends on `ρ²`.

For example, if `ρ=0.6`:

\[
I(X;Y)=-\frac12\log_2(1-0.36)
=-\frac12\log_2(0.64)
\approx0.322\text{ bits}.
\]

As `|ρ|` approaches 1, the formula grows without bound. At a completely deterministic linear relationship between two non-degenerate continuous variables, the joint distribution concentrates on a line in the plane and MI can be infinite; do not substitute `ρ=±1` directly into the ordinary density formula.

## 14. What do MI and the correlation coefficient measure?

The Pearson correlation coefficient measures the strength and direction of a **linear relationship** between two variables with finite variance:

\[
\rho_{X,Y}=\frac{\operatorname{Cov}(X,Y)}{\sigma_X\sigma_Y}.
\]

Mutual information measures more general dependence, including nonlinear relationships.

| Feature | Pearson `ρ` | Mutual information `I(X;Y)` |
|---|---|---|
| Target | Linear relationship | General statistical dependence |
| Value | From -1 to 1 | Non-negative |
| Has positive/negative sign | Yes | No |
| Does 0 mean independence? | No, except for certain distribution classes like bivariate Gaussian | Yes, by definition of MI |
| Invariant to invertible affine unit changes? | Invariant in magnitude; flips sign if one coefficient is negative | Invariant to separate one-to-one invertible transformations on each variable |

For example, let `X` have a distribution symmetric around 0 and `Y=X²`. When the relevant moments exist, the covariance can be 0 due to symmetry, yet `Y` is determined from `X`, so the two variables are dependent. MI detects this dependence; in the case of a deterministic relationship between continuous variables, MI can be infinite.

MI should not be interpreted as causality. MI is symmetric and reflects only the joint distribution; it does not indicate whether `X` causes `Y`, `Y` causes `X`, or both are influenced by another variable.

## 15. MI and predictable information

If `I(X;Y)` is large relative to `H(X)`, observing `Y` significantly reduces uncertainty about `X`. If MI is small, `Y` provides little average information about `X`.

However, MI is an average over the entire distribution. A small MI value does not rule out the existence of some rare regions where `Y` provides very large information about `X`. When rare cases matter, one must inspect the conditional distribution or specific probabilities, not just a single summary number.

For finite discrete variables, MI can be normalized in several ways, such as dividing by `H(X)`, `H(Y)`, or a function of the two entropies. There is no single standard convention for all purposes; when reporting normalized mutual information, the formula used must be stated explicitly.

## 16. Invariance to relabeling and one-to-one transformations

Mutual information does not depend on the names of the values. If we relabel the states of `X` or `Y` using a one-to-one mapping, the probabilities are merely rearranged, so MI does not change.

For continuous variables, separate invertible transformations on each variable also leave MI unchanged. For example, changing units from meters to centimeters is an invertible affine map; the amount of information shared between length and another variable does not change just because we change units.

This makes MI suitable for comparing dependence across different encodings. However, if a transformation loses information or merges multiple values into one, MI can decrease according to the data processing inequality.

## 17. Estimating mutual information from data

In practice, we usually do not know the true joint distribution and only have an observed sample:

\[
(x_1,y_1),(x_2,y_2),\ldots,(x_n,y_n).
\]

For discrete variables, a simple approach is to estimate probabilities by empirical frequencies:

\[
\hat p(x,y)=\frac{\#\{i:(x_i,y_i)=(x,y)\}}n.
\]

From these, compute the empirical marginal distributions and plug them into the MI formula. This is the **plug-in estimator**.

The plug-in estimator can be biased in finite samples, often tending to overestimate MI as positive even when the two variables are truly independent, especially when the number of states is large relative to the number of observations. Correction techniques, permutation tests, or other estimation models may be needed.

For continuous variables, one cannot simply count exact value pairs because observations are usually distinct. Some approaches include:

- discretizing by partitioning the domain into bins;
- estimating densities and integrating;
- using nearest-neighbor estimators such as k-NN methods;
- using parametric models if distributional assumptions are appropriate.

Each method has trade-offs in bias, variance, sample size, and sensitivity to parameters. Binning too coarsely can miss relationships; binning too finely leaves many cells with low counts and makes the estimate unstable.

## 18. Testing dependence with permutation

One way to assess whether an observed MI is larger than what could occur by chance is a **permutation test**:

1. Compute MI from the original observed pairs.
2. Keep the sequence `X` fixed, and shuffle the order of the `Y` values to break the pairwise link between the two variables.
3. Recompute MI for the permuted sample.
4. Repeat many times to create a reference distribution under the independence hypothesis.
5. Compare the observed MI against the reference distribution to assess how unusual it is.

Permutation must preserve the appropriate design structure. If the data has time series, groups, matched pairs, or cluster structure, arbitrary shuffling can destroy valid structure and lead to wrong conclusions. The permutation scheme must be chosen according to the hypothesis and sampling mechanism.

## 19. Implementing MI for two discrete variables in Python

The following code takes observed pairs and computes the plug-in MI in bits:

```python
from collections import Counter
from math import log2

def mutual_information(x_values, y_values):
    if len(x_values) != len(y_values):
        raise ValueError("The two samples must have equal length")
    n = len(x_values)
    if n == 0:
        raise ValueError("Samples must be non-empty")

    joint_counts = Counter(zip(x_values, y_values))
    x_counts = Counter(x_values)
    y_counts = Counter(y_values)

    mi = 0.0
    for (x, y), count in joint_counts.items():
        p_xy = count / n
        p_x = x_counts[x] / n
        p_y = y_counts[y] / n
        mi += p_xy * log2(p_xy / (p_x * p_y))

    return mi

x = [0, 0, 0, 0, 1, 1, 1, 1, 0, 1]
y = [0, 0, 0, 1, 0, 1, 1, 1, 1, 0]
print(mutual_information(x, y))
```

This is a plug-in estimate for discrete data, not the MI value of a known population distribution. With small samples, the result can be biased and fluctuate considerably.

### Computing directly from a joint distribution table

```python
from math import log2

def mutual_information_from_joint(joint):
    """joint maps (x, y) to probabilities; probabilities must sum to 1."""
    total = sum(joint.values())
    if abs(total - 1.0) > 1e-12:
        raise ValueError("Joint probabilities must sum to 1")

    px = {}
    py = {}
    for (x, y), p in joint.items():
        if p < 0:
            raise ValueError("Probabilities must be non-negative")
        px[x] = px.get(x, 0.0) + p
        py[y] = py.get(y, 0.0) + p

    mi = 0.0
    for (x, y), p in joint.items():
        if p > 0:
            mi += p * log2(p / (px[x] * py[y]))
    return mi

joint = {
    (0, 0): 0.4,
    (0, 1): 0.1,
    (1, 0): 0.1,
    (1, 1): 0.4,
}
print(mutual_information_from_joint(joint))  # about 0.2781 bits
```

In the example, each marginal distribution equals `(0.5,0.5)` and MI is approximately `0.2781` bits.

## 20. Common mistakes

**Confusing MI with Pearson correlation.** Pearson mainly measures linear relationships and is signed; MI measures general statistical dependence and is unsigned.

**Thinking MI equal to 0 only means no linear relationship.** MI equal to 0 corresponds to independence by definition; a nonlinear relationship can still produce positive MI.

**Thinking large MI proves causality.** MI is symmetric and does not determine the direction of influence. A third variable can explain the observed dependence.

**Forgetting to obtain marginals from the joint distribution.** The formula requires `p(x,y)`, `p_X(x)`, and `p_Y(y)`; one must not replace the product of marginals with an arbitrary probability.

**Confusing bits and nats.** Use base-2 log for bits; use natural log for nats. The numerical value changes with the log base.

**Thinking MI is always bounded by differential entropy.** The bound `I≤min(H(X),H(Y))` applies directly to finite discrete entropy; differential entropy can be negative so it cannot be substituted mechanically.

**Treating the plug-in estimate as the true value.** Empirical frequencies have sampling error; with many states and few samples, estimated MI can be substantially biased.

**Using discretization without checking sensitivity.** MI results can change with the number of bins and bin boundaries. Multiple settings should be checked or an appropriate estimator used.

**Treating conditional MI and unconditional MI as the same.** Knowing an additional variable `Z` can change the dependence between `X` and `Y`.

## 21. Procedure for analyzing dependence with MI

1. **Identify the two variables and unit of observation:** ensure each pair `(xᵢ,yᵢ)` belongs to the same unit or same time point by design.
2. **Check data types:** discrete, continuous, or mixed; handle missing values according to explicit rules.
3. **Define the goal:** measure general dependence, test additional information given another variable, or perform feature selection.
4. **Choose the estimator:** frequencies for discrete variables; density methods, k-NN, or suitable models for continuous variables.
5. **Compute MI and state the unit:** bits if using base-2 log, nats if using natural log.
6. **Assess uncertainty:** use bootstrap, permutation, or inference methods appropriate to the data structure.
7. **Compare against benchmarks or other variables:** do not interpret standalone MI as a percentage unless a normalization has been defined.
8. **Check for confounding variables:** consider conditional MI if a third variable could explain the dependence.
9. **Do not infer causality from MI alone:** additional study design or causal modeling is needed.

## 22. Self-check

1. Write the formula for `I(X;Y)` in terms of conditional entropy.
2. Write the formula for MI in terms of the joint distribution and the two marginal distributions.
3. Can MI be negative? Explain using its relationship to KL divergence.
4. What condition is equivalent to `I(X;Y)=0`?
5. If `X=Y` is a fair bit, compute `I(X;Y)`.
6. If `X` and `Y` are independent, how does `H(X|Y)` relate to `H(X)`?
7. Write the upper bound on MI for two discrete variables with finite entropy.
8. What does conditional mutual information `I(X;Y|Z)` measure?
9. State the chain rule for MI.
10. State the data processing inequality for a Markov chain `X→Y→Z`.
11. For two standardized Gaussian variables with `ρ=0.6`, compute MI in bits.
12. Why can MI detect a nonlinear relationship that a zero Pearson correlation fails to detect?
13. Is the plug-in estimate from sample data the true population MI value?

**Suggested answers:**

1. `I(X;Y)=H(X)-H(X|Y)=H(Y)-H(Y|X)`.
2. `Σₓ,ᵧ p(x,y)log₂[p(x,y)/(p_X(x)p_Y(y))]`.
3. No. MI is a KL divergence and is therefore non-negative.
4. `X` and `Y` are independent, i.e., the joint distribution equals the product of the marginal distributions.
5. `H(X)=1`, `H(X|Y)=0`, so MI equals 1 bit.
6. `H(X|Y)=H(X)`.
7. `0≤I(X;Y)≤min(H(X),H(Y))`.
8. The remaining information shared between X and Y after Z is known.
9. `I(X;Y,Z)=I(X;Y)+I(X;Z|Y)`.
10. `I(X;Z)≤I(X;Y)`.
11. `-0.5 log₂(1-0.6²)≈0.322` bits.
12. MI measures general dependence; Pearson only measures linear relationships. For example, `Y=X²` with symmetric X can have zero covariance yet still be dependent.
13. No. It is an estimate from sample frequencies and can be biased, especially when the sample is small or the number of states is large.

## Conclusion

Mutual information `I(X;Y)` measures the average amount of information shared by two variables and equals the reduction in entropy when observing the other variable. For discrete variables, it has a sum formula over the joint distribution and is also the KL divergence between the joint distribution and the product of the marginals. MI is always non-negative and equals 0 if and only if the two variables are independent; it is symmetric, obeys the chain rule, and satisfies the data processing inequality. For continuous variables, the KL definition remains foundational, while differential entropy formulas require appropriate existence conditions. MI measures dependence more generally than linear correlation, yet does not indicate causality. When estimating from data, one must consider sample bias, discretization schemes, confounding variables, and result uncertainty.
