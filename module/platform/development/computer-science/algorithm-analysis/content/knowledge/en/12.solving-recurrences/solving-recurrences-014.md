# Limits of guessing a closed form from a few data points

When solving a recurrence relation, we often compute a few initial values to look for a pattern. For instance, the sequence \(1,2,4,8\) suggests each number doubles the previous one, so we guess \(T(n)=2^n\). This is a reasonable hypothesis, yet four initial values do not prove that the rule holds for all \(n\). There are infinitely many other sequences that coincide with the four observed values and then grow in a completely different way from subsequent positions onward.

Guessing a solution is a useful step to find a solving direction, check a formula, or spot mistakes. However, a finite number of values is not enough to uniquely determine a recurrence if we do not already know the model class, recurrence order, coefficients, and base conditions. In algorithm analysis, confusing "fits the seen data" with "solution has been proved" can lead to wrong predictions about time, memory, and scalability.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, a recurrence relation must be built from the recursive call structure and execution costs. This lesson explains why a few data points do not determine a unique solution, how to use differences and ratios as heuristic tools, how to fit a recurrence class under explicit assumptions, and how to turn a conjecture into a proof using induction, expansion, or a recursion tree. We also distinguish empirical timing measurements from the mathematical value of a recurrence.

## 1. What is guessing a solution?

Suppose we need to solve a recurrence \(T(n)\), yet have not spotted the general formula. A common approach is:

1. Compute several initial values \(T(0),T(1),\ldots,T(k)\).
2. Observe whether the values form a familiar pattern.
3. Propose a function \(g(n)\) that can describe those values.
4. Try substituting \(g(n)\) into the recurrence or using induction to prove it.

The first three steps produce a **conjecture**. Only the final step confirms whether the conjecture holds for all indices in the considered domain.

For example, with:

\[
T(0)=1,\qquad T(n)=2T(n-1)\quad(n\ge1),
\]

we compute:

\[
T(0)=1,\quad T(1)=2,\quad T(2)=4,\quad T(3)=8.
\]

We guess \(T(n)=2^n\). However, the reason the conclusion holds is not just because the first four values match. We need to use the recurrence:

\[
T(n)=2T(n-1)=2\cdot2^{n-1}=2^n,
\]

combined with the base condition \(T(0)=1=2^0\). Then we can prove by induction that the formula holds for all \(n\ge0\).

## 2. A finite number of points does not uniquely determine a function

Suppose we know \(k+1\) values at distinct indices:

\[
T(n_0)=y_0,\ T(n_1)=y_1,\ \ldots,\ T(n_k)=y_k.
\]

There always exists an interpolating polynomial \(P(n)\) of degree at most \(k\) passing through all those points. However, for any polynomial \(Q(n)\), the function:

\[
G(n)=P(n)+Q(n)\prod_{i=0}^{k}(n-n_i)
\]

also has the same values at every \(n_i\), because the product in the second term equals 0 at the observed indices.

If \(Q(n)\) is chosen to be a polynomial of high degree, the new function can grow faster than \(P(n)\). If we expand the choice of \(Q\) to fast-growing functions, we can construct an extension with a completely different growth rate that still matches all the finite data.

Therefore, even when the measured points match exactly, we still do not know the behavior at unobserved indices. To pick a unique solution, we must add structure or assumptions about the function, such as:

- The solution belongs to the class of polynomials of degree not exceeding a known value.
- The sequence satisfies a linear recurrence whose order and coefficients belong to a specified class.
- The cost function is derived from a known algorithm.
- Upper bounds, lower bounds, or monotonicity have been proved.

## 3. Example: same four initial values yet different growth

Consider two sequences:

\[
A_n=2^n
\]

and:

\[
B_n=2^n+4^n n(n-1)(n-2)(n-3).
\]

For \(n=0,1,2,3\), the product \(n(n-1)(n-2)(n-3)\) equals 0. Therefore:

\[
A_n=B_n=1,2,4,8
\]

at the first four indices.

However, when \(n\ge4\), the second term of \(B_n\) is positive and grows faster than \(2^n\). Hence:

\[
A_n=\Theta(2^n),
\]

whereas:

\[
B_n=\Theta(n^4 4^n).
\]

The two sequences have the same first four observations yet vastly different growth rates. This is a direct counterexample to the idea that "if the pattern matches at a few points, the formula is definitely right".

This example can also be placed in the class of linear constant-coefficient recurrences. The sequence \(4^n n(n-1)(n-2)(n-3)\) is an exponential multiplied by a degree-4 polynomial, so it is annihilated by the operator \((E-4)^5\), where \(E\) is the index shift operator. The sequence \(2^n\) is annihilated by \((E-2)\). Hence the sum \(B_n\) satisfies an order-6 linear constant-coefficient recurrence, while \(A_n\) satisfies an order-1 recurrence. Without knowing the recurrence order beforehand, the same four initial values are still not enough to distinguish the two models.

If we restrict the model to linear constant-coefficient recurrences, we still need to know the recurrence order beforehand or have enough data to estimate the coefficients. If the recurrence order is allowed to grow arbitrarily, many models can be built that fit the same prefix of data.

## 4. Fitting data does not mean proving the recurrence

Three objects must be distinguished:

1. **Sequence of values:** the numbers \(T(0),T(1),\ldots\) computed or observed.
2. **Sequence-generating rule:** the formula or recurrence relation that produces the values.
3. **Cost of the algorithm:** the number of operations, time, memory, or I/O that a program actually uses.

A table of values can suggest a rule, yet does not necessarily tell what algorithm produced it. Two different algorithms can have the same time at several sizes and then diverge when data gets larger. Conversely, two different recurrences can have the same asymptotic order even though their exact values differ.

When analyzing an algorithm, the recurrence should be set up from the pseudocode or algorithm structure:

- How many recursive calls are there?
- What is the size of each subproblem?
- What is the cost of splitting data and combining results?
- Where is the base condition and how much does it cost?

Only then solve the recurrence. Using a few initial values to guess the solution can help check the result, yet does not replace deriving the recurrence from the algorithm.

## 5. Using differences to identify polynomials

For a sequence taken at evenly spaced indices, finite differences can help detect a polynomial pattern.

Given the sequence \(T(0),T(1),\ldots\). First-order difference:

\[
\Delta T(n)=T(n+1)-T(n).
\]

Second-order difference:

\[
\Delta^2T(n)=\Delta T(n+1)-\Delta T(n).
\]

We continue defining higher orders by taking differences of the previous order.

If \(T(n)\) is a polynomial of degree \(d\), then the \(d\)-th order difference is constant and the \((d+1)\)-th order difference equals 0 on the appropriate index domain.

Example:

| \(n\) | \(T(n)=n^2\) | First-order difference |
|---:|---:|---:|
| 0 | 0 | 1 |
| 1 | 1 | 3 |
| 2 | 4 | 5 |
| 3 | 9 | 7 |
| 4 | 16 | — |

The first-order differences are \(1,3,5,7\); the second-order differences are \(2,2,2\). This is consistent with a quadratic polynomial.

However, if there are only four or five values, constant differences at a few positions do not prove those differences will remain constant at all subsequent positions. It is only evidence supporting a polynomial hypothesis within the chosen model class.

### 5.1. When are differences useful?

Differences are useful when:

- The data are exact values, without noise.
- Indices are evenly spaced.
- There is an independent reason to suspect the solution is a polynomial.
- We want to guess the polynomial degree or find coefficients.

With measured timing data, noise causes differences to amplify errors. High-order differences can fluctuate strongly even when the true trend is quite smooth. Therefore, raw difference tables should not be used as proof of a program's complexity.

## 6. Using ratios to identify exponential growth

Another check is computing the ratio of two consecutive terms:

\[
R(n)=\frac{T(n+1)}{T(n)}
\]

when \(T(n)\ne0\).

If:

\[
T(n)=ca^n,\qquad c>0,\ a>0,
\]

then:

\[
R(n)=a.
\]

A constant ratio can suggest exponential growth. However, finite data can yield nearly equal ratios without continuing to hold later.

For a polynomial \(T(n)=cn^p\), we have:

\[
\frac{T(n+1)}{T(n)}
=\left(1+\frac1n\right)^p
\longrightarrow1.
\]

For \(T(n)=cn\log n\), the consecutive ratio also tends to 1. Therefore, a ratio close to 1 does not distinguish polynomials, \(n\log n\), or some other growth forms.

### 6.1. Ratio when doubling the size

Instead of using two consecutive indices, one can observe:

\[
R_2(n)=\frac{T(2n)}{T(n)}.
\]

If \(T(n)=\Theta(n^p)\) and has a regular form such as \(cn^p\), the ratio approaches \(2^p\). With \(T(n)=cn\log n\):

\[
\frac{T(2n)}{T(n)}
=2\frac{\log(2n)}{\log n}
\longrightarrow2.
\]

If \(T(n)=ca^n\), the ratio is \(a^n\), growing with \(n\). This is a way to observe the trend difference between polynomials and exponentials, yet still requires good enough data and an assumed model.

One must not deduce \(T(n)=\Theta(n^p)\) just because a few ratios are close to \(2^p\). Coefficients, lower-order terms, cache, memory limits, and measurement noise can make ratios at finite sizes differ from the asymptotic trend.

## 7. Log-log and log-linear plots

When there are many measurement points, we can transform axes to observe the trend.

### 7.1. Log-log plot

If:

\[
T(n)\approx cn^p,
\]

then taking logs of both sides:

\[
\log T(n)\approx\log c+p\log n.
\]

On a plot of \(\log T(n)\) versus \(\log n\), a slope near \(p\) suggests polynomial degree.

However, the slope estimated over a finite interval can change depending on the chosen interval. A function such as \(n\log n\) has effective slope:

\[
\frac{d\ln(n\ln n)}{d\ln n}
=1+\frac1{\ln n},
\]

approaching 1 yet greater than 1 at finite sizes. Thus, a straight line on a log-log plot does not by itself prove the solution is an exact power.

### 7.2. Log-linear plot

If:

\[
T(n)\approx ca^n,
\]

then:

\[
\log T(n)\approx\log c+n\log a.
\]

A plot of \(\log T(n)\) versus \(n\) may be nearly linear. The slope suggests \(\log a\).

A nearly straight segment on a plot is not enough to prove exponential growth. Another function may appear nearly linear over the observed interval, and then change behavior at larger scales.

## 8. Number of points needed to fit a model

The amount of data needed depends on the number of unknown parameters and the model structure.

For example, if it is already known the solution has the form:

\[
T(n)=an+b,
\]

then two points at two different indices can determine \(a,b\), if the system of equations has a unique solution. Yet those two points do not prove that the linear model is correct; they only determine the line passing through two points.

If known beforehand:

\[
T(n)=an^2+bn+c,
\]

then three distinct points can determine the three coefficients. Yet if the polynomial degree is not known beforehand, three points do not prove a quadratic solution. Higher-degree polynomials can pass through the same three points.

With the model \(T(n)=ca^n\), two positive points can be used to compute \(a\) and \(c\) under suitable conditions. Yet another model can still fit those points. More test data and theoretical justification are needed to trust the model class.

Important rule: **having enough points to solve for coefficients in a model does not mean having enough points to prove that model is correct.**

## 9. Inferring a linear recurrence from data

A common class is the order-\(r\) linear constant-coefficient recurrence:

\[
T(n)=c_1T(n-1)+c_2T(n-2)+\cdots+c_rT(n-r).
\]

If the coefficients \(c_1,\ldots,c_r\) are already known, \(r\) consecutive initial values are needed to determine the sequence going forward.

If the coefficients are unknown, each index \(n\ge r\) creates a linear equation in the coefficients:

\[
\begin{bmatrix}
T(n-1)&T(n-2)&\cdots&T(n-r)
\end{bmatrix}
\begin{bmatrix}
c_1\\c_2\\\vdots\\c_r
\end{bmatrix}
=T(n).
\]

To be able to solve for \(r\) coefficients, at least \(r\) independent equations are needed and the data matrix must have full rank. That usually requires at least \(2r\) consecutive terms to provide \(r\) initial values and \(r\) equations, yet even when the coefficients are uniquely solved on the sample, held-out values are still needed to check predictive ability.

If the data contain noise, the system of equations may have no exact solution. Then we can estimate coefficients by least squares, yet the result is a data-fitted model rather than a proof of an exact recurrence.

## 10. Interpolation and extrapolation

These two concepts must be distinguished:

- **Interpolation:** estimating values lying between observed data points.
- **Extrapolation:** predicting values outside the range of observed data.

Extrapolation is usually riskier because a model may fit well in a small region yet fail when extended. In algorithm analysis, predicting time at \(n=10^9\) from a few measurements at \(n=10^3\) to \(10^5\) is far extrapolation.

A system can change regimes when crossing thresholds:

- Data fitting in RAM shifts to requiring disk reads.
- CPU cache can no longer hold the working set.
- The garbage collector starts running more frequently.
- The allocator switches to a different code path.
- Thread count exceeds physical cores and causes contention.
- The algorithm chooses a different branch based on data size or density.

Therefore, extrapolation requires a resource model and knowledge of the implementation, not just a curve fitted on a few small points.

## 11. Timing measurements are not exact recurrence values

In mathematics, \(T(n)\) can be the number of operations under a well-defined model. In a benchmark, we measure wall-clock time \(t(n)\). The two quantities are related yet not identical.

Empirical time may include:

- Process and library startup overhead.
- Reading data from file or network.
- Memory allocation and deallocation.
- CPU cache, OS cache, and memory state.
- JIT, warm-up, compilation, and runtime optimizations.
- Garbage collection, thread synchronization, and resource contention.
- Noise from other processes and CPU clock frequency changes.

A simple model could be:

\[
t(n)=\alpha T(n)+\beta+\varepsilon(n),
\]

where \(\alpha\) converts step count to time, \(\beta\) is fixed overhead, and \(\varepsilon(n)\) is noise or unmodeled cost.

If \(T(n)\) grows linearly yet \(\beta\) is large, measurements at small sizes may appear nearly constant. If data exceeds RAM, \(\varepsilon(n)\) can grow sharply and cause actual time to deviate from the CPU model.

## 12. Example: fitting a few measurements can lead to wrong predictions

Suppose we measure:

| Size \(n\) | Time |
|---:|---:|
| 1,000 | 2 ms |
| 2,000 | 4 ms |
| 4,000 | 8 ms |
| 8,000 | 16 ms |

These points suggest time proportional linearly to \(n\). We might propose:

\[
t(n)\approx0.002n\text{ ms}
\]

with unit \(n\) being elements.

Yet there are many reasons this prediction can fail at \(n=1,000,000\):

- Small runs fit completely in cache, whereas large data must be read from RAM.
- The algorithm has an auxiliary step that triggers only past a threshold.
- The number of elements actually processed depends on data distribution, not just \(n\).
- The benchmark has not counted data loading time or array allocation.
- Measured points are rounded or contain error.

We should measure larger sizes as well, repeat measurements, record both memory and I/O, and check whether the doubling time ratio stabilizes. The result is still empirical evidence for the tested workload, not a complexity proof.

## 13. Why are a few values not enough to determine asymptotic order?

Asymptotic notation describes behavior when \(n\) is sufficiently large. A finite number of points only reveals behavior at specific indices.

Two functions can be nearly identical on \(1\le n\le100\), yet differ when \(n\) is larger. Example:

\[
f(n)=n^2,\qquad g(n)=n^2+10^{-9}n^4.
\]

At some small sizes, the \(10^{-9}n^4\) term may be negligible. Yet as \(n\to\infty\):

\[
f(n)=\Theta(n^2),\qquad g(n)=\Theta(n^4).
\]

A small coefficient does not change the asymptotic order if the higher-order term has a fixed positive coefficient. It can only push the point where that term dominates far out.

Another example:

\[
f(n)=n\log n,\qquad g(n)=n^{1.1}.
\]

Over a finite interval, the two functions can have quite close values, yet in the long run \(n^{1.1}\) grows faster than \(n\log n\). One cannot reliably identify the order solely from a few measured ratios in a small region.

## 14. How to turn a conjecture into a proof

After guessing \(T(n)=g(n)\), we need to check it against the recurrence and base conditions.

### 14.1. Direct substitution into the recurrence

Suppose:

\[
T(n)=2T(n-1)+1,\qquad T(0)=0.
\]

We guess the solution has the form:

\[
T(n)=2^n-1.
\]

Substitute into the right-hand side:

\[
2(2^{n-1}-1)+1=2^n-1,
\]

matching the expression to prove if assuming the formula holds at \(n-1\). Specifically, assuming \(T(n-1)=2^{n-1}-1\), the recurrence gives \(T(n)=2^n-1\). Check the base case:

\[
2^0-1=0=T(0).
\]

Thus the formula satisfies both the recurrence and the base condition. For a recurrence that uniquely defines a sequence inductively, we now have a proof.

### 14.2. Proof by induction

An inductive proof needs:

1. Base case: check the formula at all necessary base values.
2. Inductive hypothesis: assume the formula holds for the smaller indices needed.
3. Inductive step: use the recurrence to deduce the formula at the current index.

For an order-\(r\) recurrence, the inductive step may need to assume the formula holds for \(r\) preceding values, not just one value.

### 14.3. Proving asymptotic bounds

If the goal is only to prove \(T(n)=\Theta(g(n))\), finding an exact closed-form formula is not strictly necessary. We can prove:

\[
c_1g(n)\le T(n)\le c_2g(n)
\]

with positive constants and all sufficiently large \(n\). Substitution, induction, recursion trees, or the Master theorem can help establish these two bounds.

The important point is proving the bound for all sufficiently large \(n\) in the considered domain, not just checking a finite table.

## 15. Using data to refute a hypothesis

A few data points are not enough to prove a model, yet can refute a model if they contradict a mandatory consequence of that model.

For example, if a hypothesis states:

\[
T(n)=2T(n-1)
\]

for all \(n\ge1\), then the ratio \(T(n)/T(n-1)\) must equal 2 at every step with nonzero denominator. If an exact value violates that relation, the hypothesis is refuted.

With noisy measured timing data, a ratio different from 2 does not automatically refute a \(2^n\) model, because measured time is not an exact operation count and may include fixed overhead. Then an error model or confidence interval is needed.

We should use data in two directions:

- **Generating hypotheses:** finding a suitable model to continue analysis.
- **Testing consequences:** looking for data or boundary cases where the model might fail.

One should not look only for points that confirm what was already guessed.

## 16. Designing measurements capable of distinguishing models

Suppose two models both fit small data:

\[
f(n)=n^2,\qquad g(n)=n^2+10^{-9}n^4.
\]

Measuring additionally at a size near the region where the two components of \(g(n)\) have comparable magnitude:

\[
n^2\approx10^{-9}n^4
\quad\Longrightarrow\quad
n\approx\sqrt{10^9}.
\]

A measurement near this threshold can distinguish the two models better than adding many very small points. This is the idea of choosing experiments to test hypotheses, rather than just collecting data along an arbitrary sequence.

In practice, one can:

1. Choose sizes spanning multiple orders of magnitude.
2. Measure multiple times at each size.
3. Use the same data structure and input distribution.
4. Record median, quantiles, and variability.
5. Track RAM, allocations, I/O, and thread count.
6. Add sizes in regions where the models make clearly different predictions.
7. Hold out some sizes unused during fitting to test predictions.

A good model must predict data not used to build it. However, good prediction on a test sample is still empirical evidence, not a mathematical proof for all sizes.

## 17. Conditions that make guessing more reliable

Guessing from data is more useful when part of the structure is known beforehand:

- The algorithm has a definite number of recursive calls.
- Each subproblem's size has a specific relation to \(n\).
- The cost at each node has known bounds.
- The cost function is non-negative and can be proved monotonic.
- The recurrence belongs to a specified class, such as linear constant-coefficient.
- There are enough base conditions for the recurrence order.
- The measured data represent the workload to predict.
- The model has been tested on sizes not used for fitting.

These conditions narrow down the models that can fit. Yet the level of conclusion must still match the evidence: parameter fitting, empirical testing, and proving a solution are three different levels.

## 18. Practical workflow from a few data points to a grounded solution

When given a table of values or running times, one can follow this procedure:

1. **Identify the quantity.** Is this an operation count, wall-clock time, memory, or a value of a mathematical recurrence?
2. **Record the index domain.** At which \(n\) were values measured, are they evenly spaced, and are there enough base conditions?
3. **Observe patterns.** Try differences, ratios, doubling ratios, or log-log plots when appropriate.
4. **Propose several models.** For example \(n\), \(n\log n\), \(n^2\), \(a^n\), or a linear recurrence.
5. **State assumptions.** Record clearly why the model class was chosen and which parameters are known.
6. **Fit on part of the data.** Solve for coefficients or estimate parameters using a suitable method.
7. **Test on held-out data.** Compare predictions against points not used during fitting.
8. **Look for counterexamples.** Check whether the model contradicts the source code, base conditions, or boundary cases.
9. **Set up the recurrence from the algorithm.** Count recursive calls, subproblem sizes, and combine costs.
10. **Prove the solution or bound.** Use substitution, induction, a recursion tree, or a suitable theorem.
11. **Report certainty level.** Distinguish proved results from empirical predictions and undetermined parts.

## 19. Common mistakes

- **Extrapolating from too few points.** A few values can fit multiple models with different long-term behaviors.
- **Treating interpolation as discovering the true rule.** An interpolating polynomial can always pass through a finite set of distinct points, yet may not describe the subsequent sequence.
- **Confusing constant differences on a sample with constant differences over the whole sequence.** Concluding a polynomial requires an assumption or proof for all indices.
- **Using a nearly constant ratio to assert exponential growth.** Many functions have close ratios over a finite interval.
- **Ignoring fixed overhead and measurement noise.** Empirical time is not necessarily directly proportional to operation count.
- **Failing to specify the recurrence class before fitting coefficients.** Having enough points for a chosen model does not prove that model is correct.
- **Using the same data to fit and self-evaluate.** Held-out data or new sizes are needed to test predictive ability.
- **Looking only for confirming evidence.** A good hypothesis needs to be tested on cases capable of refuting it.
- **Confusing a closed form with complexity.** The value formula of a sequence and the number of execution steps are two functions that can differ.
- **Failing to return to the algorithm structure.** A fitted curve does not replace counting actual calls and costs.

## 20. Self-check

**Question 1.** Do the first four values \(1,2,4,8\) prove \(T(n)=2^n\) for all \(n\)?

**Answer:** No. They are merely consistent with that hypothesis; there are infinitely many ways to extend a sequence matching four values and then growing differently.

**Question 2.** If it is already known the solution is a polynomial of degree at most 2, how many distinct points are needed to determine the polynomial?

**Answer:** Three distinct points uniquely determine a polynomial of degree at most 2. However, the condition "the solution is a polynomial of degree at most 2" must be known or proved independently.

**Question 3.** What do constant second-order differences at the first few values tell us?

**Answer:** They suggest a quadratic polynomial within an appropriate model class, yet do not prove the second-order differences will remain constant at all subsequent indices.

**Question 4.** If an order-\(r\) linear recurrence already has known coefficients, how many consecutive initial values are needed?

**Answer:** \(r\) initial values are needed to determine the sequence going forward, according to the order-\(r\) recurrence.

**Question 5.** Why is benchmark time not the exact value of the operation-count recurrence?

**Answer:** Time is also affected by fixed overhead, cache, allocation, I/O, runtime, synchronization, and system noise.

**Question 6.** What turns a solution conjecture into a mathematical conclusion?

**Answer:** Substituting the formula into the recurrence and checking the base conditions, then proving by induction or establishing the required bounds.

---

A few data points can help us spot a pattern and propose a solution, yet they do not uniquely determine behavior at all sizes. Treat differences, ratios, and plots as hypothesis-generating tools; state the model class clearly before fitting parameters; use new data to test predictive ability; and return to the algorithm structure to formulate the recurrence. Only when the formula satisfies the base conditions and is proved over the entire considered domain does a conjecture become a grounded solution.
