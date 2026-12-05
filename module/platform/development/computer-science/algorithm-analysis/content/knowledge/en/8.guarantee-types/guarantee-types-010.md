# Smoothed analysis under small input perturbations

*Chapter: Types of Guarantees*

An algorithm can have a very bad worst case, yet in real-world data it rarely encounters the configuration causing that cost. Average-case analysis tries to describe this phenomenon by assuming an input distribution. However, the average-case result can change drastically if the chosen distribution does not resemble the data the system actually receives.

**Smoothed analysis** offers a different perspective: start from an arbitrary input, even one chosen adversarially, and then add a small amount of noise under a specified model. We measure the expected cost of the algorithm after perturbation and take the worst case over the initial input. In this way, the analysis preserves the cautious perspective of worst-case analysis while modeling the small variations commonly present in data.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortization, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. Smoothed analysis is a complementary type of guarantee that helps evaluate an algorithm on data near an arbitrary configuration under a clearly disclosed noise model.

## 1. Three Perspectives: Worst-Case, Average-Case, and Smoothed

Let \(T(x)\) be the cost of the algorithm on input \(x\), and \(n\) be the input size.

### 1.1. Worst-Case Analysis

Worst-case analysis examines the valid input with the largest cost:

\[
T_{\mathrm{worst}}(n)=\max_{x\in\mathcal X_n}T(x),
\]

where \(\mathcal X_n\) is the set of valid inputs of size \(n\).

The advantage is that the guarantee does not depend on data distribution. The disadvantage is that extreme inputs may be rare or unrepresentative of normal operating data.

### 1.2. Average-Case Analysis

Average-case analysis picks a probability distribution \(D_n\) over inputs and computes:

\[
T_{\mathrm{avg}}(n)=
\mathbb E_{x\sim D_n}[T(x)].
\]

The result depends on the distribution \(D_n\). If the distribution assumption is inappropriate, the average-case conclusion may not reflect the deployment environment.

### 1.3. Smoothed Analysis

Smoothed analysis starts from an input center \(\bar x\) that can be chosen arbitrarily. We add random noise \(Z\) according to a specified distribution and compute:

\[
\mathbb E_Z[T(\bar x+Z)].
\]

Then we consider the most unfavorable center:

\[
\boxed{
T_{\mathrm{smooth}}(n,\sigma)
=\sup_{\bar x\in\mathcal X_n}
\mathbb E_Z[T(\bar x+Z)]
}
\]

Here \(\sigma\) represents the noise level under the specific model. Exact notation may vary across texts, yet the essential structure is **taking expectation after adding noise, and then taking the worst case over the input center**.

| Analysis approach | Inputs considered | Guarantee depends on |
|---|---|---|
| Worst-case | All valid inputs | Input set and maximum cost |
| Average-case | Random input under \(D_n\) | Distribution \(D_n\) |
| Smoothed | Arbitrary center plus small noise | Worst center, noise distribution, and noise level |

Smoothed analysis is not simply “averaging over typical data”. The center \(\bar x\) can still be the most adverse configuration; randomness lies only in the noise added to that center.

## 2. Mathematical Model of Noise

For a smoothed result to be meaningful, the process of generating perturbed inputs must be fully described.

Suppose an input is a vector \(x\in\mathbb R^d\). We choose a center \(\bar x\) and form:

\[
x'=\bar x+Z,
\]

where \(Z=(Z_1,\ldots,Z_d)\) is a random noise vector.

A common model is independent coordinate-wise Gaussian noise:

\[
Z_i\sim\mathcal N(0,\sigma^2).
\]

Then, each coordinate has zero expected noise and standard deviation \(\sigma\). Another option is uniform noise:

\[
Z_i\sim\operatorname{Uniform}[-\sigma,\sigma].
\]

These two models are not identical. Gaussian has unbounded support with probability decaying away from the center; the uniform distribution is bounded within an interval. Analysis results must be tied to the exact chosen model.

### 2.1. What Does a Small Noise Level Mean?

“Small” must be defined in terms of the units and scale of the data. If one coordinate is in meters while another is in milliseconds, using the same \(\sigma\) for both may be unreasonable.

Some ways to specify noise magnitude:

- Absolute additive noise: each coordinate receives a perturbation of magnitude in a fixed unit.
- Relative noise: perturbations are computed proportionally to data magnitude.
- Vector-norm noise: bounding \(\|Z\|\) under a norm such as Euclidean norm.
- Coordinate-wise noise: each component has its own distribution and scale.

If data is normalized before analysis, state the normalization method and explain that \(\sigma\) is measured on the normalized data.

### 2.2. Vector Dimension and Total Noise

If there are \(d\) independent coordinates, each with variance \(\sigma^2\), then:

\[
\mathbb E[\|Z\|_2^2]=d\sigma^2.
\]

Hence, the typical Euclidean magnitude of the noise vector is of order \(\sigma\sqrt d\), even though the standard deviation on each coordinate remains \(\sigma\). As dimension grows, one should not describe noise solely by per-coordinate level while ignoring dimension.

### 2.3. Noise Can Push Data Outside the Valid Domain

If inputs must satisfy constraints such as non-negativity, probabilities summing to 1, or coordinates lying in a geometric region, adding noise can produce invalid inputs.

There are several options:

- Use a truncated or conditioned noise distribution so perturbed inputs remain valid.
- Project perturbed data back onto the valid domain.
- Extend the algorithm's definition to handle the generated inputs.
- Choose a noise model suited to the input space from the start.

Each choice creates a different mathematical model. One should not silently discard or fix invalid samples without incorporating that step into the model definition.

## 3. Smoothed Complexity Formula

A general definition is:

\[
S(n,\sigma)=
\sup_{\bar x\in\mathcal X_n}
\mathbb E_{Z_\sigma}[T(\bar x+Z_\sigma)].
\]

Where:

- \(n\) is the input size or size-describing parameter.
- \(\bar x\) is the input center, which can be chosen adversarially.
- \(Z_\sigma\) is noise drawn from a distribution with level \(\sigma\).
- \(T(\bar x+Z_\sigma)\) is the cost on the perturbed input.
- \(\sup\) selects the center with the largest expected cost.

If the set of centers is finite and the maximum is attained, \(\max\) can replace \(\sup\). For continuous domains, supremum is more convenient because the maximum value might not be attained at a single point.

### 3.1. Order of Operations Is Core

The expression:

\[
\sup_{\bar x}\mathbb E_Z[T(\bar x+Z)]
\]

differs from:

\[
\mathbb E_Z\left[\sup_{\bar x}T(\bar x+Z)\right].
\]

The first expression selects an adverse center first and then computes the expectation over noise around that center. The second expression allows picking the worst center after the noise outcome is already known; this is a stronger adversary and is generally not the standard smoothed definition.

In smoothed analysis, the input center is chosen before the random variable is sampled. Allowing the adversary to observe the noise before picking the input changes the model.

### 3.2. How to Read a Result

Suppose a theorem proves:

\[
S(n,\sigma)\le p(n,1/\sigma),
\]

where \(p\) is a polynomial on the specified parameter domain. We can say the expected cost after perturbation is polynomially bounded in the size and inverse noise level, under that model.

This conclusion does not mean:

- The algorithm has a polynomial worst-case bound on unperturbed inputs.
- Every noise sample yields polynomial cost.
- Any noise distribution gives the same result.
- Noise can be increased arbitrarily without changing the meaning of the problem.

One must preserve the assumptions on the algorithm, center domain, noise distribution, noise level, and size measurement.

## 4. Density Parameter and How Noise Level Is Described

Besides standard deviation \(\sigma\), some texts describe noise via an upper bound \(\phi\) on the probability density. The idea is that the more concentrated the density, the more noise can pack into a small region; a density bound controls that concentration.

In a one-dimensional model, a uniform distribution on an interval of length \(2\sigma\) has density:

\[
f(z)=\frac{1}{2\sigma}
\]

over its support. Density increases as \(\sigma\) decreases. For a one-dimensional Gaussian with standard deviation \(\sigma\), the maximum density is:

\[
\frac{1}{\sqrt{2\pi}\sigma}.
\]

In \(d\) dimensions with independent Gaussian coordinates, the joint density at the center is:

\[
(2\pi\sigma^2)^{-d/2}.
\]

This shows one cannot convert between \(\phi\) and \(1/\sigma\) while ignoring dimension and model conventions. When reading a smoothed theorem, check whether \(\phi\) is a density bound per coordinate or for the entire vector, whether support is bounded, and whether coordinates are independent.

## 5. Why Can Small Noise Alter Problem Structure?

Many algorithms exhibit special behavior when data contains exact relations such as:

- Many equal values.
- Many points lying on the same line or plane.
- Certain linear constraints being exactly dependent.
- Many choices having the exact same objective value.
- Zero distances or zero determinants.

These are degenerate or near-degenerate configurations. A small perturbation can break exact equalities, altering event orderings, ties, or combinatorial structures the algorithm must process.

For example, in computational geometry, if many points are collinear, an algorithm may have to handle many special cases. Continuous coordinate noise can make the probability that points remain exactly collinear equal to 0, under appropriate models and point counts. However, points can still be nearly collinear; handling near-degeneracies can still be expensive or cause numerical errors.

Thus, noise can eliminate certain exact configurations that have zero probability after perturbation, yet does not automatically ensure every difficult configuration vanishes.

## 6. Illustrative Example: Input Region Causing High Cost

Consider a simple one-dimensional model to see the role of the ratio between noise level and the width of an unfavorable region. Suppose the cost of a procedure is:

\[
T_n(x)=
\begin{cases}
n^2,&x\in[-\delta,\delta],\\
n\log n,&x\notin[-\delta,\delta],
\end{cases}
\]

where \(\delta>0\) is the half-width of the unfavorable region.

We add uniform noise \(Z\sim\operatorname{Uniform}[-\sigma,\sigma]\) to a center \(\bar x\). The support length of the noise is \(2\sigma\), while the high-cost region has length \(2\delta\). Therefore, for every center:

\[
\Pr(\bar x+Z\in[-\delta,\delta])
\le \min\left(1,\frac{\delta}{\sigma}\right).
\]

The expected cost satisfies:

\[
\begin{aligned}
\mathbb E[T_n(\bar x+Z)]
&=n^2p+n\log n(1-p)\\
&=n\log n+(n^2-n\log n)p,
\end{aligned}
\]

where \(p\) is the probability of landing in the unfavorable region.

Hence:

\[
\mathbb E[T_n(\bar x+Z)]
\le n\log n+(n^2-n\log n)
\min\left(1,\frac{\delta}{\sigma}\right).
\]

This model is not a concrete algorithm; it illustrates how the probability of entering a bad region impacts expected cost:

- If \(\sigma\ll\delta\), noise is usually not large enough to escape the unfavorable region; the upper bound can be close to \(n^2\).
- If \(\sigma\) is much larger than \(\delta\), the probability of landing in the unfavorable region is reduced.
- If \(\delta\) also changes with \(n\), the ratio \(\delta(n)/\sigma(n)\) must be retained in the analysis.

A useful smoothed conclusion must control the probability of the bad region uniformly over all input centers, rather than examining only a favorable center.

## 7. Classic Example: The Simplex Algorithm in Linear Programming

The simplex algorithm solves linear programming problems by moving between vertices of the feasible region. Certain pivot rules of simplex can require an exponential number of steps in the worst case on specially constructed input families.

In practice, simplex usually performs well on many datasets. Smoothed analysis provides a way to study the gap between these two observations: start from an arbitrary linear program in the permitted domain, add small noise to coefficient data under a specified model, and examine the expected number of pivot steps in the worst-case center.

Famous smoothed results for simplex prove polynomial bounds under specific assumptions on the noise form, coefficient domain, and algorithm rules. One cannot generalize that result into a claim that every simplex variant, every pivot rule, or every noise model takes polynomial time.

This example shows the value of the method:

- Traditional worst-case bounds show inputs exist that make the algorithm take many steps.
- Experiments suggest many practical inputs can be easier.
- Smoothed analysis applies quantified noise to every input center and proves expected cost over the worst center.

Noise must be treated as part of the problem model. If coefficients have different units or ranges, appropriate noise levels must be chosen and how feasibility is preserved must be specified.

## 8. How Does Smoothed Analysis Differ from Randomized Algorithms?

Both concepts use probability, yet randomness sits in different places.

| Property | Randomized algorithm | Smoothed analysis |
|---|---|---|
| Source of randomness | Choices inside the algorithm | Noise added to input data |
| Input | Can be kept unchanged and fixed | Arbitrary center, subsequently perturbed |
| Quantity commonly examined | Expectation or probability of cost over algorithm randomness | Expectation of cost over noise, then worst case over center |
| Question | How does the randomized algorithm run on a given input? | How does the algorithm run on an arbitrary input after a small perturbation? |

An algorithm can be both randomized and smoothed-analyzed. Then there are two sources of randomness: data noise \(Z\) and internal randomness \(R\). Cost has the form:

\[
\mathbb E_{Z,R}[T(\bar x+Z,R)].
\]

One must clearly state that expectation is taken over both sources and specify quantifier order if worst-case is also present.

## 9. How Does Smoothed Analysis Differ from Average-Case Analysis?

Average-case analysis needs a distribution \(D_n\) over all inputs. Smoothed analysis does not require choosing such a natural input distribution. Instead, it examines every center \(\bar x\), and assumes only a noise distribution around the center.

This difference produces a stronger form of guarantee than merely proving the algorithm is good on a favorable distribution: the entity choosing the center can deliberately pick a hard configuration, as long as subsequent noise follows the disclosed model.

However, smoothed analysis still depends on the noise model. If real data has structured errors, correlated noise, biased errors, or certain coordinates that cannot vary, an independent Gaussian noise model may not be representative.

## 10. How to Prove a Smoothed Bound

A smoothed proof usually must control expected cost uniformly across all input centers. Many techniques exist depending on the algorithm; a general workflow is as follows:

1. **Define the input space.** State size, valid domain, and data encoding.
2. **Select an adverse center.** Consider an arbitrary \(\bar x\) in the permitted center domain.
3. **Define the noise.** Clearly specify distribution, magnitude, independence or correlation, and boundary handling.
4. **Identify high-cost events.** For example, a degenerate configuration, very small distance, bad pivot, or poor numerical conditioning.
5. **Bound the bad event probability.** Prove that probability is uniformly small over all centers.
6. **Bound costs when the event occurs and when it does not.** The domain can be split into multiple severity levels.
7. **Compute expectation.** Combine probabilities with corresponding costs.
8. **Take supremum over centers.** The final guarantee must use a common constant across all valid centers.

A useful way to compute expectation for a non-negative random variable \(T\) is the tail formula:

\[
\mathbb E[T]=\sum_{t\ge1}\Pr(T\ge t)
\]

in the case where \(T\) takes non-negative integer values. For non-negative continuous variables, the corresponding form is the integral:

\[
\mathbb E[T]=\int_0^\infty\Pr(T>t)\,dt.
\]

If one can prove that the probability of cost exceeding a threshold decreases rapidly enough, an expected bound can be deduced.

## 11. From Probability of Degenerate Configuration to Expected Cost

Suppose an algorithm has two regimes:

- With probability \(1-p\), cost does not exceed \(A(n)\).
- With probability \(p\), cost does not exceed \(B(n)\), where \(B(n)\ge A(n)\).

Then:

\[
\mathbb E[T]\le (1-p)A(n)+pB(n)
=A(n)+p(B(n)-A(n)).
\]

If \(B(n)\) is very large, merely having \(p\) decrease fast enough can keep expectation small. Yet if \(p\) is only a positive constant, the \(pB(n)\) term can still dominate.

In smoothed proofs, the hard task is usually bounding \(p\) uniformly across all input centers. A small probability only at an average center is insufficient to draw conclusions about smoothed complexity.

## 12. Small Noise and Algorithm Correctness

Smoothed analysis primarily measures cost on perturbed inputs. It does not automatically prove that the result on the perturbed input is the answer for the original input.

Three questions must be distinguished:

1. **Cost:** how long does the algorithm take to run on perturbed data?
2. **Correctness:** does the algorithm accurately solve the problem defined on the perturbed data?
3. **Sensitivity:** is the result on perturbed data still close or meaningful with respect to the original data?

If an application views noise as measurement error, an additional analysis of result stability or robustness is needed. For instance, an optimal solution can change when coefficients shift slightly; low computational cost does not guarantee the new solution is close to the old one.

For discrete data like graphs, adding real-valued noise directly to an adjacency matrix can destroy the meaning of the input. A more suitable noise model is needed, such as probability of adding or removing edges, or noise on edge weights while keeping vertex-edge structure intact.

## 13. Choosing a Noise Model Responsibly

A good noise model must reflect what can change in real data and to what extent.

Answer these questions:

- **Which quantities are perturbed?** Coordinates, coefficients, weights, timestamps, measured values, or the entire vector?
- **What are the units and scales?** Does a 0.01 perturbation mean the same thing across all variables?
- **Is noise independent?** Measurements may share a common error source.
- **Is noise biased?** Is zero expectation an appropriate assumption?
- **How is the valid domain preserved?** Is truncation, projection, or conditioning of the distribution needed?
- **How is the noise level chosen?** Is it justified by measurement error, storage precision, or natural variation?
- **Is the result stable?** Does a small change alter output meaning or only the execution path?

If noise is chosen too large, we may analyze a problem far removed from the original data. If noise is chosen too small, adverse configurations may remain nearly intact. Hence noise level needs justification via units and context.

## 14. Limitations of Smoothed Analysis

Smoothed analysis is not a universal guarantee that an algorithm performs well on all real-world data.

Important limitations include:

- **Dependence on noise distribution:** replacing Gaussian with another distribution can change the result.
- **Dependence on center choice:** the allowed center set must match the problem's input domain.
- **Dependence on scale:** a small noise level in one unit system may not be small after unit conversion.
- **Does not eliminate all bad cases:** a bad input region can have substantial volume or still be reached by noise with high probability.
- **Does not replace worst-case bounds:** if a system must guarantee deadlines for every input, worst-case bounds or separate control mechanisms are still needed.
- **Does not prove stability by itself:** low cost after perturbation does not mean output is close to output on original data.
- **Can be hard to apply to discrete data:** noise must be defined on discrete structures rather than arbitrarily adding real numbers.

A smoothed result is valuable when the noise model is transparent, assumptions are appropriate, and the bound is proven across the entire domain of input centers.

## 15. Combining Smoothed Analysis with Empirical Measurement

Empirical measurement can help check whether the noise model reflects data variability, yet it does not replace mathematical proof.

An empirical workflow can include:

1. Select base datasets with diverse structures, including known hard configurations.
2. Specify the noise model and noise level prior to trial runs.
3. Generate multiple independent noise samples around each center, recording seeds and parameters for reproducibility.
4. Measure time, memory, step counts, or iterations matching the exact quantity the theoretical theorem concerns.
5. Report the result distribution: median, high percentiles, mean, and observed maximum.
6. Compare across multiple input sizes and multiple noise levels.
7. Keep empirical results, theoretical bounds, and model assumptions separate.

One should not report only the average time of a few noise samples and call it a smoothed bound. A smoothed bound is a mathematical statement over all valid input centers, whereas experiments inspect only finitely many centers and noise samples.

## 16. Example of Interpreting a Smoothed Result

Suppose a theorem states that for a specific algorithm, under a Gaussian noise model with standard deviation \(\sigma\), we have:

\[
\sup_{\bar x\in\mathcal X_n}
\mathbb E_Z[T(\bar x+Z)]
\le C n^3\sigma^{-2},
\]

on the domain \(0<\sigma\le\sigma_0\), with \(C,\sigma_0\) independent of \(n\) and center \(\bar x\).

Interpretation:

- The input center is allowed to be chosen in the worst case.
- Gaussian noise is then added under the defined model.
- Expectation of cost is taken over the noise.
- That expectation is bounded by a polynomial in \(n\) and \(1/\sigma\).
- The bound is uniform over centers in the domain stated by the theorem.

If \(\sigma\) is a positive constant independent of \(n\), the upper bound becomes \(O(n^3)\) in \(n\). If \(\sigma\) decreases with \(n\), for example \(\sigma=n^{-1}\), the bound becomes \(O(n^5)\). Thus one cannot simply say “polynomial” while ignoring how the noise level scales.

This is only an illustrative example of how to read a formula, not a theorem about a specific algorithm. When using research results, cite the exact theorem and accompanying assumptions.

## 17. Self-Check Exercises

### Exercise 1

How does smoothed analysis differ from average-case analysis?

**Answer:** Average-case analysis takes expectation over a chosen input distribution. Smoothed analysis considers every input center, adds noise under a specified model, takes expectation over noise, and then takes the worst case over centers.

### Exercise 2

In the formula \(S(n,\sigma)=\sup_{\bar x}\mathbb E_Z[T(\bar x+Z)]\), why does the supremum sit outside the expectation?

**Answer:** The center \(\bar x\) is chosen before the noise is sampled. We seek the center with the largest expected cost. Moving the supremum inside the expectation would allow picking the center after knowing the noise, changing the model.

### Exercise 3

For independent Gaussian noise across \(d\) coordinates, each with variance \(\sigma^2\), compute \(\mathbb E[\|Z\|_2^2]\).

**Answer:** \(\|Z\|_2^2=\sum_{i=1}^{d}Z_i^2\). Each coordinate has \(\mathbb E[Z_i^2]=\sigma^2\), so the total expectation is \(d\sigma^2\).

### Exercise 4

An algorithm costs \(n^2\) in a bad input region with probability \(p\), and \(n\log n\) outside that region. Write the expected bound in terms of \(p\).

**Answer:** \(\mathbb E[T]=p n^2+(1-p)n\log n=n\log n+p(n^2-n\log n)\).

### Exercise 5

If continuous noise makes the probability of hitting an exact degenerate configuration equal to 0, can we conclude the algorithm always runs fast after perturbation?

**Answer:** No. Near-degenerate configurations can still have substantial probability and cause high cost. One must bound the probability of the entire high-cost region, not just one exact degenerate point.

### Exercise 6

A result proves \(S(n,\sigma)=O(n^3/\sigma^2)\). If \(\sigma=n^{-1}\), what is the bound in terms of \(n\)?

**Answer:** Substituting \(\sigma^{-2}=n^2\) gives \(O(n^5)\). Decreasing noise level with size causes the bound to grow.

## 18. Conclusion

Smoothed analysis combines two ideas: keeping the worst case at the input center and modeling small variations via random perturbation. The quantity to analyze is the expected cost after perturbation, taking the supremum over all valid centers. This approach helps explain why an algorithm with a large worst-case bound can still perform well under small fluctuations, while allowing the guarantee to be quantified by size and noise intensity.

A smoothed result is reliable only when the noise model, units, valid domain, dimension, and quantifier order are stated explicitly. It does not replace worst-case bounds, is not synonymous with average-case analysis, and does not by itself guarantee output stability. Combining probabilistic reasoning with controlled empirical measurement enables evaluating algorithms more closely to data with errors or natural variation.
