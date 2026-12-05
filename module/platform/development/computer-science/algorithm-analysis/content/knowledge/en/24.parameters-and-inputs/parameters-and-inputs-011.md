# Smoothed analysis by data noise level

Worst-case analysis assumes inputs can take the most adversarial structure; average-case analysis assumes inputs are drawn from a chosen distribution. Smoothed analysis asks an intermediate question: if an adversary chooses an unfavorable nominal input, yet the data subsequently undergoes small random noise under a specified model, what is the maximum expected running time?

The noise level is a parameter of the problem. As noise decreases toward 0, the model approaches the nominal input; as noise increases, actual data can change more. Analysis results depend on the noise distribution, how input size is measured, data dimensionality, and whether perturbation preserves input validity. One cannot merely say “add a little randomness” and conclude an algorithm becomes faster.

This lesson belongs to the **Parameters and Data Properties** chapter of the course analyzing correctness, time, and memory of algorithms. The course combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, the learner can:

- Define smoothed analysis and smoothed complexity.
- Distinguish worst-case, average-case, and smoothed analysis.
- Model noise using intensity, distribution, and dimensionality parameters.
- Analyze the insertion sort example when keys undergo independent noise.
- Separate results for a specific nominal input from worst-case smoothed bounds over all inputs.
- Evaluate the impact of noise on validity, numerical precision, and encoding size.
- Design experiments varying noise levels to observe algorithm sensitivity.

## 1. Three perspectives on inputs

Let \(x\) be an instance of the problem and \(T(x)\) be the running time of the algorithm on that instance.

### 1.1. Worst-case analysis

For inputs of size \(n\), the worst-case bound is:

\[
T_{\mathrm{worst}}(n)
=\max_{x\in\mathcal X_n}T(x)
\]

where \(\mathcal X_n\) is the set of valid instances of size \(n\). This analysis guarantees the algorithm does not exceed the upper bound on any input in the considered set, yet can be dominated by rare structures.

### 1.2. Average-case analysis

If inputs are drawn from distribution \(D\), average-case time is:

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{X\sim D}[T(X)]
\]

Results depend on \(D\). If the actual workload differs from the assumed distribution, an average-case bound may not reflect the deployment environment.

### 1.3. Smoothed analysis

In smoothed analysis, an adversary first chooses a nominal input \(x\). Random noise \(\eta\) is then added according to a specified distribution. Expected running time on that nominal input is:

\[
\mathbb E_{\eta}[T(x+\eta)]
\]

Smoothed complexity typically considers the worst nominal input:

\[
\boxed{
\widetilde T(n,\sigma)
=\sup_{x\in\mathcal X_n}
\mathbb E_{\eta\sim D_\sigma}[T(x+\eta)]
}
\]

Here:

- \(n\) describes the input size.
- \(x\) is the nominal input chosen by the adversary.
- \(\eta\) is random noise.
- \(D_\sigma\) is the noise distribution with intensity \(\sigma\).
- \(\sigma\) measures noise scale under the chosen model.

The nominal input can still be the worst input. The difference lies in evaluating expectation after adding noise, and only then taking the supremum over nominal inputs.

## 2. Order of choosing the input and adding noise

The two-step order is a crucial part of the model:

1. The adversary chooses a nominal instance \(x\).
2. The noise generator draws \(\eta\) from distribution \(D_\sigma\).
3. The algorithm runs on the perturbed instance \(x+\eta\).
4. Expectation is computed over the noise.
5. The nominal input maximizing this expectation is considered.

This can be expressed as:

\[
\sup_x\mathbb E_\eta[T(x+\eta)]
\]

It must not be reversed to:

\[
\mathbb E_\eta[\sup_x T(x+\eta)]
\]

the two expressions are not equal in general. The first expression fixes the nominal input before noise appears. The latter allows choosing the input after knowing the noise, corresponding to a stronger adversarial model.

If the adversary is allowed to observe the noise before choosing the data, the initial smoothed assumption no longer holds. Every conclusion must state clearly whether the adversary knows or controls the random source.

## 3. Noise distribution and intensity parameter

No single noise distribution fits all problems. Some common models:

| Model | How noise is generated | Parameter |
|---|---|---|
| Bounded uniform noise | Each coordinate adds a uniform value in \([-\sigma,\sigma]\) | Amplitude \(\sigma\) |
| Gaussian noise | Each coordinate adds a normal variable with standard deviation \(\sigma\) | Standard deviation \(\sigma\) |
| Vector-norm noise | Constraint \(\|\eta\|\leq\sigma\) | Radius \(\sigma\) |
| Correlated noise | Coordinates share a noise source or covariance matrix | Correlation matrix or parameter |

For a vector \(x\in\mathbb R^d\), a coordinate-wise independent uniform noise model can be written:

\[
\eta_i\sim U[-\sigma,\sigma],
\qquad i=1,\ldots,d
\]

and:

\[
\widetilde x=x+\eta
\]

If coordinates are independent, the noise distribution is the product of one-dimensional distributions. If they are correlated, probabilities of geometric or ordering events can differ substantially.

### 3.1. Absolute noise and relative noise

Absolute noise limits change in fixed units:

\[
|\eta_i|\leq\sigma
\]

Relative noise can be proportional to data magnitude:

\[
|\eta_i|\leq\sigma\max(1,|x_i|)
\]

The two models behave differently when data has large or small scales. Changing measurement units from meters to millimeters while keeping absolute \(\sigma\) fixed can alter results. Therefore, data should be normalized or the units of the noise parameter explained.

## 4. Noise must preserve the valid input domain

Addition \(x+\eta\) does not always produce a valid instance.

For example:

- Perturbing point coordinates in the plane usually still yields valid points.
- Perturbing edge weights can make weights negative if the problem requires nonnegativity.
- Perturbing a matrix can break symmetry or positive definiteness.
- Perturbing a schedule can violate ordering or resource constraints.

There are several ways to define the model:

1. Choose a noise distribution that generates points only inside the valid domain.
2. Project \(x+\eta\) back onto the valid domain using a defined projection.
3. Perturb unconstrained parameters and reconstruct the instance from those parameters.
4. Reject invalid noise samples and resample.

Each approach yields a different resulting distribution. In particular, resampling can make the post-conditioning distribution differ from the initial uniform distribution. The cost of projection or resampling may also need to be counted if the practical algorithm must perform them.

## 5. Example: insertion sort on a nearly ascending sequence

Consider an already ascending nominal sequence:

\[
a_1<a_2<\cdots<a_n
\]

The gap between two nominal elements is:

\[
d_{ij}=a_j-a_i\geq0,\qquad i<j
\]

Each element undergoes independent noise:

\[
\widetilde a_i=a_i+\varepsilon_i,
\qquad
\varepsilon_i\sim U[-\sigma,\sigma]
\]

After noise, a pair \((i,j)\) becomes an inversion when:

\[
\widetilde a_i>\widetilde a_j
\]

Substituting expressions:

\[
\varepsilon_i-\varepsilon_j>d_{ij}
\]

We need the probability that the difference of two uniform noises exceeds the nominal gap.

## 6. Probability that a pair reverses order

For two independent variables:

\[
\varepsilon_i,\varepsilon_j\sim U[-\sigma,\sigma]
\]

the difference \(Z=\varepsilon_i-\varepsilon_j\) has a triangular density on \([-2\sigma,2\sigma]\). For \(0\leq d\leq2\sigma\):

\[
\Pr(Z>d)
=\int_d^{2\sigma}
\frac{2\sigma-z}{4\sigma^2}\,dz
\]

Evaluating the integral:

\[
\Pr(Z>d)
=\frac{(2\sigma-d)^2}{8\sigma^2}
\]

Therefore, the probability that pair \(i,j\) becomes an inversion is:

\[
\boxed{
p(d_{ij})=
\begin{cases}
\dfrac{(2\sigma-d_{ij})^2}{8\sigma^2},
&0\leq d_{ij}<2\sigma\\[6pt]
0,&d_{ij}\geq2\sigma
\end{cases}
}
\]

When \(d_{ij}=0\), the two nominal values are equal and the probability of each order is \(1/2\). When \(d_{ij}\geq2\sigma\), noise is not large enough to reverse that pair's order.

## 7. Expected number of inversions after noise

Let \(X_{ij}\) be the indicator variable equal to 1 if pair \(i<j\) reverses after noise and 0 otherwise. Number of inversions after noise:

\[
I(\widetilde A)=\sum_{i<j}X_{ij}
\]

By linearity of expectation:

\[
\mathbb E[I(\widetilde A)]
=\sum_{i<j}\mathbb E[X_{ij}]
=\sum_{i<j}\Pr(X_{ij}=1)
\]

Therefore:

\[
\boxed{
\mathbb E[I(\widetilde A)]
=\sum_{i<j}p(d_{ij})
}
\]

We do not need to assume indicator variables \(X_{ij}\) are independent to sum expectations. They are usually dependent because multiple pairs share an element and share noise \(\varepsilon_i\).

Insertion sort performs shifts equal to the number of inversions of the sequence when keys are compared strictly. Thus, for an ascending nominal sequence:

\[
\mathbb E[T_{\mathrm{ins}}]
=O\left(n+\mathbb E[I(\widetilde A)]\right)
\]

This is a bound for the specific nominal input and noise model.

## 8. Evenly spaced sequence example

Suppose:

\[
a_i=i\Delta
\]

with consecutive spacing \(\Delta>0\). Two elements \(k\) positions apart have nominal gap:

\[
d_{i,i+k}=k\Delta
\]

There are \(n-k\) pairs \(k\) positions apart. Hence:

\[
\boxed{
\mathbb E[I(\widetilde A)]
=\sum_{k=1}^{n-1}(n-k)p(k\Delta)
}
\]

where:

\[
p(k\Delta)=
\begin{cases}
\dfrac{(2\sigma-k\Delta)^2}{8\sigma^2},
&k\Delta<2\sigma\\[6pt]
0,&k\Delta\geq2\sigma
\end{cases}
\]

### 8.1. Noise smaller than half the spacing

If:

\[
\Delta\geq2\sigma
\]

then every pair has gap at least \(2\sigma\). No pair can reverse order:

\[
\mathbb E[I(\widetilde A)]=0
\]

The sequence after noise remains ascending with probability 1, except for boundary cases of probability 0. Insertion sort runs in \(\Theta(n)\) time because it still must scan the entire sequence.

### 8.2. Noise-to-spacing ratio is constant

If \(\sigma/\Delta\) is a constant independent of \(n\), only a constant number of values \(k\) satisfy \(k\Delta<2\sigma\). Each value \(k\) contributes at most \(O(n)\) to the expected sum. Since the number of contributing \(k\) values is constant:

\[
\mathbb E[I(\widetilde A)]=O(n)
\]

Therefore:

\[
\mathbb E[T_{\mathrm{ins}}]=O(n)
\]

This is a concrete example showing that when nominal elements are spaced evenly enough relative to noise level, the adaptive cost of insertion sort can be nearly linear.

### 8.3. When noise is large relative to spacing

If \(\sigma/\Delta\) grows with \(n\), more distant pairs can reverse. More terms contribute to the expected sum; one cannot maintain the \(O(n)\) conclusion without re-analyzing the sum:

\[
\sum_{k\Delta<2\sigma}(n-k)
\frac{(2\sigma-k\Delta)^2}{8\sigma^2}
\]

The parameter \(\sigma/\Delta\) determines how many spacings noise can bridge. This is why smoothed bounds must keep the noise level explicit rather than lumping all cases into one \(O(n)\) notation.

## 9. A bad nominal input can remain bad after smoothing

The evenly spaced sequence example does not prove insertion sort has linear smoothed complexity over all nominal inputs.

Consider the nominal input:

\[
a_1=a_2=\cdots=a_n=0
\]

After adding independent noise, the values:

\[
\varepsilon_1,\ldots,\varepsilon_n
\]

have a symmetric random order. For each pair \(i<j\), the probability \(\varepsilon_i>\varepsilon_j\) equals \(1/2\). Therefore:

\[
\mathbb E[I(\widetilde A)]
=\binom n2\frac12
=\frac{n(n-1)}4
=\Theta(n^2)
\]

Insertion sort still has \(\Theta(n^2)\) expected time on this nominal input.

Because smoothed complexity takes the supremum over all nominal inputs, this example shows that under the independent uniform noise model considered, insertion sort does not have a uniformly linear smoothed bound across the entire input domain.

Key point to remember: noise can reduce the impact of a special bad structure, yet does not automatically eliminate all bad cases. Results depend on the algorithm, input domain, and noise distribution.

## 10. Reading the smoothed complexity formula correctly

A smoothed statement should explicitly write:

\[
\widetilde T(n,\sigma)
=\sup_{x\in\mathcal X_n}
\mathbb E_{\eta\sim D_\sigma}[T(x+\eta)]
\]

and explain:

- \(\mathcal X_n\): set of valid nominal inputs.
- \(D_\sigma\): noise distribution, including sampling method and noise level.
- \(T\): measured quantity, such as comparison count or running time.
- \(\sigma\): noise intensity parameter.
- \(\sup\): picks the nominal input maximizing expectation.

If the result is:

\[
\widetilde T(n,\sigma)=\operatorname{poly}(n,1/\sigma)
\]

then expected running time is bounded by a polynomial in size and inverse noise level. When \(\sigma\) is constant, this bound is polynomial in \(n\). When \(\sigma\) is very small, \(1/\sigma\) can be large and the bound may no longer be useful.

One should not ignore dependence on \(1/\sigma\). A bound polynomial in \(n\) and \(1/\sigma\) does not mean there is a polynomial bound in \(n\) uniform as \(\sigma\) goes to 0.

## 11. Smoothed analysis differs from average-case analysis

| Criterion | Worst-case | Average-case | Smoothed |
|---|---|---|---|
| Who chooses the input? | Adversary | Drawn from distribution \(D\) | Adversary chooses nominal input |
| Where does randomness come from? | No randomness needed | Input distribution | Noise after choosing input |
| Primary quantity | \(\max_x T(x)\) | \(\mathbb E_X[T(X)]\) | \(\sup_x\mathbb E_\eta[T(x+\eta)]\) |
| Which model does it depend on? | Valid input set | Input distribution | Noise distribution and noise level |
| Question answered | How much does the worst input cost? | How much does an average workload cost? | How much does the worst nominal input still cost after noise? |

Smoothed analysis does not replace worst-case bounds. It adds a perspective on sensitivity to small data variations.

## 12. Application example: the simplex algorithm

The simplex algorithm solves linear programming problems by moving between feasible basic solutions. There exist families of inputs crafted to force a specific pivot rule through an exponential number of steps in input size.

Smoothed analysis studies what happens when coefficients of a linear program undergo a small perturbation. Under specific noise models and boundedness conditions, classic research results show that the expected number of steps can be far better controlled than the absolute worst-case bound.

One must not interpret this as “every simplex algorithm runs in polynomial time on every problem after any noise.” Results depend on:

- The specific pivot rule.
- Domain and magnitude of initial coefficients.
- Noise distribution and amplitude.
- Number of variables, constraints, and non-degeneracy assumptions.
- The quantity bounded, such as expected pivot count.

This example illustrates the value of smoothed analysis: an algorithm can have an exponential worst case yet exhibit good expected performance under a well-defined small noise model.

## 13. Noise level and sensitivity

When varying \(\sigma\), we vary the uncertainty permitted by the model. A study should examine multiple levels:

\[
\sigma_1<\sigma_2<\cdots<\sigma_k
\]

For each level, measure or prove:

- Expected running time.
- Key operation counts, such as comparisons or loop iterations.
- High percentiles if latency matters.
- Probability of violating constraints or generating invalid inputs.
- Memory and number of allocations.

One should not assume smoothed complexity is always monotonic in \(\sigma\) for every algorithm and every noise definition. Larger noise can make an input easier in one case, yet can also create harder structures or alter the valid domain.

## 14. Noise and numerical precision

In real-valued data, adding noise can create values needing more bits to represent. If analysis uses the real-RAM model, each real arithmetic operation is typically treated as constant cost. If using the bit model, count:

- Bit length of coefficients after noise.
- Cost of generating and storing noise values.
- Cost of comparing or computing at required precision.
- Rounding errors and risk of sign flips in near-zero expressions.

Gaussian noise has unbounded support. Even though the probability of very large noise is small, it can still produce values far from the nominal input. If the algorithm requires bounded coefficients or matrices preserving certain properties, use truncated distributions, projections, or another noise model.

For integers, continuous noise must be quantized or replaced by a discrete distribution. Rounding can create ties or alter reversal probabilities, so continuous uniform noise formulas cannot be used verbatim.

## 15. Noise can alter instance size

In some problems, noise changes only numerical values without changing object counts. In other problems, noise can:

- Add or remove edges in a graph.
- Change the number of points or observations.
- Create additional constraints or remove constraints.
- Change the encoding length of the data.

When size changes, identify which size variable is held fixed. A common model holds object count \(n\) fixed, then perturbs coordinates or weights. If object count is also random, expectations must account for that variation.

## 16. Designing smoothed experiments

A useful experiment must faithfully reproduce the order of choosing a nominal input and then adding noise:

1. Define the nominal input set and size \(n\).
2. Choose representative nominal instances, including cases with unfavorable structure.
3. Choose the noise distribution and explicitly record parameter \(\sigma\).
4. Generate multiple independent noise samples for each nominal input.
5. Run the algorithm on each perturbed instance.
6. Record operation counts, time, memory, and error status.
7. Estimate expectations and quantiles per nominal input.
8. Take the maximum observed value across tested nominal inputs.
9. Repeat for multiple levels of \(\sigma\).
10. Report sample size, seeds, confidence intervals, and generalization limits.

The maximum observed over a finite set of nominal inputs is only an empirical maximum. It does not prove the supremum in the smoothed complexity definition has been attained.

### 16.1. Measuring structural parameters

For the insertion sort example, record:

- Number of inversions \(I\) after noise.
- Number of shifts.
- Number of comparisons.
- Running time.
- Fraction of pairs with nominal gap smaller than \(2\sigma\).

Counting exact inversions by checking all pairs takes \(O(n^2)\). If using a data structure to count faster, separate measurement cost from the time of the algorithm under study.

### 16.2. Reliability of empirical results

For each nominal input and noise level, run multiple independent seeds. Report mean along with standard deviation or confidence interval; if runtime has a heavy tail, add p95, p99, and timeout counts.

Do not report only one favorable seed. Nor should all nominal inputs be pooled into one sample if the goal is estimating the supremum of noise-averaged expectation.

## 17. Expected bounds and probability of slow runs

Smoothed complexity is usually an expectation over noise:

\[
\mathbb E_\eta[T(x+\eta)]
\]

A small expectation does not automatically guarantee every noise realization gives a small runtime. If probabilistic guarantees are needed, prove additionally:

\[
\Pr_\eta(T(x+\eta)>g(n,\sigma))\leq\delta
\]

and if a uniform bound across nominal inputs is desired:

\[
\sup_{x\in\mathcal X_n}
\Pr_\eta(T(x+\eta)>g(n,\sigma))
\leq\delta
\]

Markov's inequality can be used if only expectation and nonnegativity are known, or concentration inequalities when extra assumptions on noise and algorithm structure hold. An expected bound must not be converted into a strong tail bound without proof.

## 18. Limitations of the smoothed model

Smoothed analysis is valuable when the noise model approximates actual data variations. Some limitations to recognize:

- Noise may not reflect how data is generated in the application.
- Data has discrete or logical constraints that continuous noise does not preserve.
- An adversary may exploit the generator or know the seed in a weak implementation model.
- The noise level needed for a good bound may exceed actual data error.
- Operation-count bounds may not reflect wall-clock time, caches, or I/O.
- The supremum bound may be dominated by a nominal input unlike typical workloads.

Therefore, smoothed analysis should be viewed alongside worst-case bounds, average-case analysis, and benchmark data. Each method answers a distinct question.

## 19. Workflow for analyzing an algorithm by noise level

When constructing a smoothed analysis, follow this order:

1. Define the algorithm and cost measure \(T(x)\).
2. Identify the set of nominal inputs \(\mathcal X_n\).
3. Choose the noise model \(D_\sigma\), including distribution, independence, correlation, and support.
4. Prove the perturbed input remains valid or define handling for invalid samples.
5. Write smoothed complexity with the exact order of supremum and expectation.
6. Analyze how \(\sigma\) affects input structures that govern time.
7. Compute the appropriate expectation or probability bound.
8. Keep dependencies on \(n\), \(\sigma\), dimensionality, and encoding length explicit.
9. Check cases where noise approaches 0 and where noise is large.
10. Cross-check against worst-case bounds and empirical results.

A meaningful smoothed result must state clearly under what conditions it is “good”: what input type, how noise is distributed, what noise level, and which cost is being measured.

## 20. Common pitfalls

- **Equating smoothed with average-case.** Smoothed takes the worst nominal input before taking expectation over noise.
- **Failing to state the noise distribution.** Uniform, Gaussian, and correlated noise can produce different results.
- **Omitting parameter \(\sigma\).** A bound polynomial in \(1/\sigma\) can be unhelpful when noise is tiny.
- **Reversing the order of choosing input and adding noise.** An adversary knowing noise beforehand is a different model.
- **Assuming noise always preserves input validity.** Must define support, projection, or resampling rules.
- **Using one favorable example to conclude a uniform bound.** An evenly spaced sequence does not represent all nominal inputs.
- **Assuming noise always improves the algorithm.** The all-equal nominal keys example shows insertion sort still has quadratic expectation.
- **Analyzing only expectation yet concluding about every run.** A separate probability bound is needed for tail guarantees.
- **Ignoring encoding length.** Real-valued noise can change representation costs in the bit model.
- **Treating an empirical maximum as the theoretical supremum.** A finite sample does not cover all nominal inputs and noise realizations.
- **Measuring only wall-clock time.** Comparison counts, shift counts, memory, and I/O help explain why behavior changes.

## 21. Practice exercises

**Exercise 1.** Given two nominal values separated by \(d\geq0\), each has independent noise \(U[-\sigma,\sigma]\) added. When can the pair not reverse order?

**Answer hint:** If \(d\geq2\sigma\), the difference of two noises cannot exceed \(d\), so reversal probability equals 0.

**Exercise 2.** An evenly increasing nominal sequence has spacing \(\Delta\). If \(\Delta\geq2\sigma\), what is the expected number of inversions after noise?

**Answer hint:** Every pair has gap at least \(\Delta\geq2\sigma\), so each pair's reversal probability is 0. Hence \(\mathbb E[I]=0\).

**Exercise 3.** For a nominal sequence of \(n\) equal values and independent continuous symmetric noise, what is the expected number of inversions after noise?

**Answer hint:** Each pair has probability \(1/2\) of reversing order. There are \(\binom n2\) pairs, so:

\[
\mathbb E[I]=\frac12\binom n2=\frac{n(n-1)}4
\]

**Exercise 4.** Why does the result \(\mathbb E[T(x+\eta)]=O(n)\) for an evenly spaced nominal sequence not prove insertion sort has smoothed complexity \(O(n)\)?

**Answer hint:** Smoothed complexity takes the supremum over all nominal inputs. A nominal sequence with all equal values still yields \(\Theta(n^2)\) expected inversions under continuous independent noise. One must prove a uniform bound for all nominal inputs before concluding about smoothed complexity.

## Conclusion

Smoothed analysis evaluates expected running time after an adversarially chosen nominal input undergoes noise from a specified distribution. The smoothed complexity formula takes expectation over noise and then considers the worst nominal input; thus it differs from average-case analysis over a random workload. The insertion sort example shows that noise level relative to key spacing determines pair-reversal probabilities and expected inversion count. Evenly spaced sequences can retain near-linear cost when the ratio \(\sigma/\Delta\) is constant, yet a nominal sequence with equal keys still yields quadratic expectation. Every conclusion must state the noise distribution, noise level, valid domain, cost model, and scope of inputs covered by the bound.
