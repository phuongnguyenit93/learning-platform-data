# Why fitting a finite curve cannot prove an asymptotic bound

## Why fitting a finite curve cannot prove an asymptotic bound

When measuring an algorithm's running time, we typically obtain a finite table of input sizes \(n\) and observed times \(t\). One can try fitting these points with models such as \(an+b\), \(an\log n+bn+c\), \(an^2+bn+c\), or \(an^b\). A curve with small error helps describe the measured data and can support predictions within a nearby range. Yet it does not prove the algorithm has the corresponding asymptotic bound as \(n\) grows without bound.

The reason is mathematical: every experiment observes only finitely many inputs, whereas asymptotic statements speak about all sufficiently large sizes. Infinitely many different functions take the exact same values at all measured points yet grow very differently beyond the last point. A function can coincide with \(n^2\) across the entire tested range and then grow like \(n^3\), \(2^n\), or faster at unmeasured sizes. Finite data cannot rule out any of those possibilities.

This does not render empirical analysis useless. Measurement helps test hypotheses, locate bottlenecks, compare implementations, and evaluate performance in practical operating ranges. What must be avoided is turning a finite descriptive result into a proven conclusion about all sufficiently large inputs.

This lesson belongs to the **Empirical Analysis** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also examining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This topic places benchmark data in its proper role alongside mathematical proofs: experiments provide observable evidence, whereas asymptotic bounds require arguments valid over the entire domain of sufficiently large sizes.

After this lesson, learners can:

- Distinguish curve fitting from proving asymptotic bounds.
- State the quantifier definitions of \(O\), \(\Omega\), and \(\Theta\).
- Explain why a finite set of points does not uniquely determine a growth law.
- Construct two functions agreeing on the measured range yet differing in growth order afterward.
- Recognize risks of extrapolating outside the data range.
- Distinguish empirical timing models from operation-counting functions.
- Assess the role and limits of regression, log-log plots, \(R^2\), and residuals.
- Identify confounding factors such as JIT, cache, GC, I/O, and background load.
- Design benchmarks to compare hypotheses within a defined input range.
- Combine measurement with proofs via loops, recurrence relations, lower bounds, and invariants.
- Write empirical conclusions with clear scope, assumptions, and limits.

## 1. From measurement table to questions about growth

A benchmark might produce data like:

| Input size \(n\) | Measured time |
|---:|---:|
| 1,000 | 0.8 ms |
| 2,000 | 1.8 ms |
| 4,000 | 4.0 ms |
| 8,000 | 8.7 ms |
| 16,000 | 18.9 ms |

The numbers in the table only illustrate reasoning. We can plot them, compute time ratios between consecutive sizes, and test several models.

If doubling n roughly doubles time, we can hypothesize that the algorithm behaves near-linearly within the measured range. If time nearly quadruples, a quadratic hypothesis may be worth investigating. If the growth factor varies with n, an \(n\log n\) model or another model may fit better.

Yet each observation above merely describes the observed points. It does not tell us what is guaranteed to happen for all n larger than the final measured point.

### 1.1. Three questions that must not be equated

When examining an empirical curve, separate three questions:

1. **Description:** Which model fits the measured points well?
2. **Prediction:** Which model predicts reasonably within an upcoming range of usage sizes?
3. **Proof:** Which bound can be proven to hold for the algorithm for all sufficiently large inputs?

The first question is a model-fitting problem. The second is a forecasting problem carrying assumptions and extrapolation risk. The third is a mathematical complexity-analysis problem.

A model can answer the first question well while lacking sufficient basis for the third.

### 1.2. A curve describes observed data

Suppose we pick the model:

\[
\widehat T(n)=an^2+bn+c
\]

Parameters \(a,b,c\) are estimated from a handful of points. The hat on \(\widehat T\) reminds us this is the model's predicted value, not necessarily the actual running-time function T of the algorithm.

The error between observation and prediction at point \(n_i\) can be written:

\[
e_i=t_i-\widehat T(n_i)
\]

We can evaluate overall error by sum of squared errors, mean absolute error, or another criterion. These metrics tell how well the fit matches the evaluated data; they do not by themselves prove asymptotic relationships.

### 1.3. Input size must be defined

Before fitting a curve, define what n is:

- Number of array elements?
- Number of vertices or edges in a graph?
- String length?
- Bit length of an integer?
- Record count or total byte count?
- Element count and representation length of each element?

If an algorithm takes a graph, using only vertex count n while edge count m varies widely can lose information. Time may depend on \(n+m\), \(nm\), graph density, or another structural parameter.

An empirical model is meaningful only when input variables and data generation methods are clearly described.

## 2. Asymptotic bounds are quantified statements

Asymptotic notation is not defined by one curve "looking like" another on a chart. It is defined by inequalities holding from some threshold onward.

### 2.1. Big-O: asymptotic upper bound

For two non-negative functions f and g, we say:

\[
f(n)\in O(g(n))
\]

if there exist constants \(c>0\) and \(n_0\) such that:

\[
\forall n\ge n_0,\quad
0\le f(n)\le c\,g(n)
\]

Meaning: beyond some finite threshold, f grows no faster than g up to a constant factor.

Three key points exist:

- A constant c must exist.
- A threshold \(n_0\) must exist.
- The inequality must hold for all n from that threshold onward.

A measurement table checks only finitely many values of n. It cannot directly verify the condition "for all \(n\ge n_0\)" over infinitely many values.

### 2.2. Big-Omega: asymptotic lower bound

We say:

\[
f(n)\in \Omega(g(n))
\]

if there exist \(c>0\) and \(n_0\) such that:

\[
\forall n\ge n_0,\quad
f(n)\ge c\,g(n)\ge 0
\]

A lower bound asserts f is no smaller than g up to a constant factor past a threshold. A few large measurements do not prove a lower bound for all sufficiently large inputs.

### 2.3. Big-Theta: tight asymptotic bound

We say:

\[
f(n)\in \Theta(g(n))
\]

if there exist \(c_1,c_2>0\) and \(n_0\) such that:

\[
\forall n\ge n_0,\quad
c_1g(n)\le f(n)\le c_2g(n)
\]

This combines lower and upper bounds:

\[
f(n)\in\Theta(g(n))
\iff
f(n)\in O(g(n))
\text{ and }
f(n)\in\Omega(g(n))
\]

A curve matching \(n^2\) in the measured region does not suffice to prove both inequalities.

### 2.4. Distinguishing asymptotic bounds from concrete time predictions

The statement \(T(n)\in O(n^2)\) does not say time equals \(0.8n^2\) milliseconds. It only says a constant factor and threshold exist so the inequality holds.

Empirical time also depends on machine, compiler, OS, data, cache state, and measurement method. Coefficients in a regression model can be useful for a concrete environment yet are not universal constants of the algorithm.

## 3. Why finite data cannot determine infinite behavior

Suppose we measure at sizes:

\[
n_1,n_2,\ldots,n_k
\]

The measured set contains only k finite values. Infinitely many functions take identical values at all those points.

We can construct a new function by keeping exact values at measured points while altering behavior at unmeasured sizes. No fitting over the finite set alone can rule out all such functions without extra assumptions on function form or algorithm structure.

### 3.1. Counterexample via a piecewise function

Suppose we measured every size from 1 to N and data equals exactly:

\[
f(n)=n^2
\]

Consider a second function:

\[
g(n)=
\begin{cases}
n^2,&n\le N\\
n^3,&n>N
\end{cases}
\]

Across the entire measured range, both functions are identical:

\[
\forall n\le N,\quad f(n)=g(n)
\]

Hence every plot, regression error, and fitted coefficient computed from those points is identical.

Yet for n larger than N:

- \(f(n)\in\Theta(n^2)\).
- \(g(n)\in\Theta(n^3)\).

In particular, g is not in \(O(n^2)\). For any constant c, choosing n larger than both N and c gives:

\[
g(n)=n^3>cn^2
\]

Thus no c and \(n_0\) can satisfy the Big-O definition for g against \(n^2\).

### 3.2. Counterexample via interpolation

Suppose data at points \(n_1,\ldots,n_k\) is fitted exactly by a polynomial p. Set:

\[
q(n)=p(n)+
\left(\prod_{i=1}^{k}(n-n_i)^2\right)2^n
\]

At every measured point \(n_j\), the product has factor \((n_j-n_j)^2=0\), so:

\[
q(n_j)=p(n_j)
\]

Both functions match every measured point identically. However, the \(2^n\) component multiplied by the polynomial dominates q's growth later, whereas p is merely polynomial.

This example shows even exact fitting, with zero error at every measured point, fails to determine asymptotic growth.

### 3.3. Meaning of counterexamples

The counterexamples do not assert a real algorithm will suddenly jump from \(n^2\) to \(n^3\). They prove something narrow yet vital: finite data by itself cannot deduce laws outside the observed range.

To draw stronger conclusions, extra information is needed such as:

- Source code and loop structure.
- Input specification.
- Defined cost model.
- Proofs on operation counts.
- Mathematical upper or lower bounds.
- Stated assumptions about function classes or workloads.

### 3.4. More points are still finite

Increasing measured points from 5 to 500 or 5,000 can improve model reliability within the observed range. Yet with only finitely many points, the argument that functions exist agreeing at all measured points still stands.

Large sample sizes reduce some statistical uncertainty; they do not turn measurements into proofs over infinitely many inputs.

## 4. A good fit does not mean asymptotically true

A model can fit well because it describes existing data accurately, because competing models stay close on that region, or because the dataset is too narrow to distinguish them.

### 4.1. Different functions can lie close on a small range

Over a finite interval, functions \(n\), \(n\log n\), \(n^{1.2}\), and \(n^{1.5}\) can produce relatively close curves once coefficients are adjusted.

For example, if measuring n only from 100 to 200, multiplicative and additive constants can leave multiple models with small errors. As n grows across many orders of magnitude, gaps between models can widen.

### 4.2. Constant factors can hide growth order

Suppose:

\[
T_A(n)=1000n
\]

and:

\[
T_B(n)=n^2
\]

For n smaller than 1000, algorithm B can be faster than A under the ideal model. Once n is large enough, the quadratic term overtakes the linear term.

If the benchmark range covers only small n, one can falsely conclude B "scales better" merely because A's constant factor is large.

This does not change asymptotic relations:

\[
1000n\in\Theta(n),\qquad n^2\in\Theta(n^2)
\]

### 4.3. Constants and lower-order terms

A realistic model may take the form:

\[
T(n)=an^2+bn+c
\]

When n is small, bn or c can dominate total time. At large n, \(an^2\) dominates if a is positive.

If the measured range is not large enough for higher-order terms to dominate, identifying growth order from data can be very hard.

### 4.4. Logarithms and nearby powers

The functions:

\[
n,\quad n\log n,\quad n^{1.1},\quad n^{1.2}
\]

have distinct asymptotic growth rates, yet over a narrow range of n, differences can be small relative to measurement noise.

Hence, do not pick a complexity class merely because its curve looks slightly closer to the points.

## 5. What do regression and curve fitting actually answer?

Curve fitting is the process of choosing a model family and estimating parameters to describe data. Results always depend on the chosen model family, optimization criterion, and sampling method.

### 5.1. Models linear in parameters

Some growth models can be written linearly in parameters:

\[
T(n)=a n^2+bn+c
\]

We estimate a, b, c via least squares or another method. If model assumptions match, estimated parameters can describe the data well.

Yet whether the algorithm has an \(n^2\) structure is a different question. Regression only evaluates how well the chosen form fits the observations.

### 5.2. Fitting power-law models via log-log

Under the hypothesis:

\[
T(n)=a n^b
\]

take logarithms on both sides:

\[
\log T(n)=\log a+b\log n
\]

We can regress \(\log T\) on \(\log n\). An estimated slope near b can suggest growth order in the measured range.

However, that slope does not prove:

\[
T(n)\in\Theta(n^b)
\]

for all sufficiently large n. The conclusion is only that data within the measured range is compatible with a power-law model whose exponent lies near the estimate, under regression assumptions.

### 5.3. The \(n\log n\) model

One can try:

\[
T(n)=a n\log n+bn+c
\]

This model can fit data of a sorting algorithm. Yet proving an \(O(n\log n)\) bound requires algorithm analysis or appropriate theorems, such as counting comparisons or solving recurrence relations.

### 5.4. Choosing a model after viewing data

If trying dozens of models and reporting only the one with highest \(R^2\), results risk overfitting and selection bias. The chosen model may merely exploit random sample quirks.

A better workflow is:

- State candidate models and rationale before analyzing.
- Split fitting data from prediction-evaluation data.
- Inspect residuals.
- Compare simpler models against complex ones.
- Report parameter uncertainty.
- Restrict conclusions to the data range and assumptions.

Even a good workflow does not turn regression into an asymptotic proof.

## 6. Why is high \(R^2\) not a proof?

The coefficient of determination \(R^2\) is commonly used to describe how much variance in the data is explained by the regression model.

An \(R^2\) near 1 can show the model describes the fitted data well. Yet it does not answer:

- Does the model hold outside the observed range?
- Is the functional form the true growth form?
- Do other models fit comparably well?
- Are samples independent?
- Is data noisy or biased?
- Does the algorithm behave differently on adversarial inputs?
- Is the growth order proven for all sufficiently large n?

### 6.1. High \(R^2\) on a narrow range

A gently curved function can sit close to a line over a small interval. Measuring only inside that interval can give a linear model high \(R^2\) even though long-term behavior is nonlinear.

### 6.2. \(R^2\) does not check quantifiers

The Big-O definition contains existential claims for c and \(n_0\), then demands the inequality hold for all n past the threshold. \(R^2\) cannot verify that condition. It is a data-descriptive statistic, not a theorem prover for logical statements.

### 6.3. Residuals and out-of-sample testing

Residual analysis helps uncover missed trends within the observed range. Evaluating on out-of-sample data checks predictions on sizes withheld during fitting.

These are valuable steps. Still, out-of-sample data remains finite. Passing out-of-sample tests does not prove behavior across all input sizes.

## 7. Extrapolating beyond the measured range

Interpolation estimates values inside the range containing data. Extrapolation predicts outside that range. Extrapolation is usually riskier because it depends heavily on model assumptions.

### 7.1. Size-scaling example

If a benchmark measures only up to \(n=10^5\), predicting at \(n=2\cdot 10^5\) is already extrapolation, even if the gap seems small. Predicting at \(n=10^{12}\) depends even more heavily on assumptions that:

- The same algorithm is still used.
- The same data structures still fit.
- No new memory or I/O limits trigger.
- Runtime and hardware remain substantially unchanged.
- Cache and paging behavior do not change regimes.
- Larger data does not trigger different code paths.

In practice, these assumptions rarely hold unchanged when scale jumps by orders of magnitude.

### 7.2. Performance regime shifts

An algorithm can shift from CPU-bound to memory-bound or I/O-bound as n increases. A data structure fitting in RAM at small sizes may have to page at large sizes. An index may fit in cache and then spill out of cache.

Time curves can therefore change shape without any changes in source code.

### 7.3. Memory limits

If an algorithm needs \(O(n)\) memory, at some size the system may start swapping or fail with out-of-memory errors. Then the benchmark no longer measures the same execution regime as before.

### 7.4. Integer limits and representations

Large data sizes can alter numeric types, representation lengths, or processing costs. For instance, arithmetic on integers whose bit lengths grow with n need not carry constant cost. Models counting only element count can overlook bit cost.

### 7.5. Extrapolation must state validity range

When using a model to predict, state clearly the measured range of n and predicted range of n. Do not write "the algorithm has complexity \(O(n\log n)\)" merely because a regression curve predicts times well. One can write "within \(10^3\) to \(10^6\), observed data fits the model \(an\log n+bn+c\); results do not prove an asymptotic bound".

## 8. How can empirical data be noisy?

Wall-clock execution time does not reflect solely algorithm operation counts. It also incorporates environment costs.

### 8.1. Startup and JIT

First runs can include class loading, runtime initialization, and dynamic compilation. Failing to separate warm-up from the timed region can mix samples from different execution modes.

### 8.2. Cache and locality

A small working set can fit in CPU cache. A subsequent run may be faster thanks to cache hits. When n grows beyond cache capacity, time can rise faster than operation counts predict.

### 8.3. Garbage collection

GC can induce pauses or compete for CPU. If one sample hits GC and another does not, times can differ substantially even when the algorithm executes identical logical operations.

### 8.4. I/O and page cache

Reading data from RAM differs from reading from storage devices. Page cache can speed up later reads. For external-memory algorithms, block transfer counts may matter more than CPU operations.

### 8.5. Scheduler and background load

Other processes can contend for CPU, memory, bandwidth, or I/O devices. Increased wall-clock time does not necessarily reflect more algorithmic operations.

### 8.6. CPU frequency and temperature

CPU frequency can vary with load and temperature. Long benchmarks can suffer thermal throttling. Without recording system conditions, comparing two run sessions can be unfair.

### 8.7. Data and input distributions

Identical size n with different inputs can produce different operation counts. Quicksort, for example, can behave differently depending on pivot selection and data distribution. A random sample does not represent the worst case.

### 8.8. Measurement error

For very short operations, clock resolution, instrumentation overhead, and function-call costs can take an appreciable share. Measure enough operations or use proper tools, without letting batching alter the target workload.

## 9. From running time to operation counts

To reason about complexity, one usually needs to model an algorithm's operation counts rather than relying solely on clock time.

### 9.1. Counting operations in loops

    for i = 1 to n:
        for j = 1 to n:
            process(i, j)

If process has constant cost under the model considered, call count is:

\[
C(n)=n\cdot n=n^2
\]

From the loop structure, we can prove:

\[
C(n)\in\Theta(n^2)
\]

This is an argument about operation counts for all n, not a regression outcome from a few runs.

### 9.2. Triangular loops

    for i = 1 to n:
        for j = 1 to i:
            process(i, j)

Call count:

\[
C(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
\]

Therefore:

\[
C(n)\in\Theta(n^2)
\]

Evaluating the sum proves the relation for all positive n.

### 9.3. Recurrence relations

For divide-and-conquer algorithms, one can establish a recurrence:

\[
T(n)=aT(n/b)+f(n)
\]

Then use recursion trees, the Master theorem, or substitution to find bounds. Proofs must verify applicability conditions and base cases.

Benchmark data can help check whether an implementation behaves close to the predicted model. It does not replace setting up and solving recurrences.

### 9.4. Cost of an operation

If inputs contain very large integers, addition or multiplication need not cost constant time. Clarify whether using the fixed-word RAM model or bit-complexity model.

Similarly, if an algorithm operates on external-storage data, an I/O model can fit better than CPU-operation counting alone.

### 9.5. Distinguishing theoretical functions from real time

One can express:

\[
T_{\mathrm{wall}}(n)
\approx
\alpha C(n)+
T_{\mathrm{memory}}(n)+
T_{\mathrm{I/O}}(n)+
T_{\mathrm{runtime}}(n)
\]

This is a conceptual decomposition, not an exact formula for every system. It reminds us measured time comprises multiple components. C(n) can be proven via algorithm analysis; environment components must be measured or modeled separately.

## 10. Example: two sorting algorithms and a small benchmark range

Suppose we compare insertion sort and merge sort. Theoretical analysis tells us:

- Insertion sort has worst-case time \(\Theta(n^2)\).
- Merge sort takes \(\Theta(n\log n)\) time in the standard comparison model.

Yet on very small data, insertion sort can be faster due to low constant overhead, sequential memory accesses, and needing no large auxiliary buffer allocation.

### 10.1. Small results do not refute theoretical bounds

If insertion sort wins for n from 10 to 100, that does not prove it scales better than merge sort. It only shows that in that range, constants and overhead play a major role.

### 10.2. Empirical crossover point

One can observe a size \(n^*\) past which merge sort runs faster in the measured environment. This crossover depends on hardware, compiler, data, implementation, and configuration.

Do not treat \(n^*\) as a universal mathematical constant.

### 10.3. Proofs still come from the algorithm

To prove insertion sort has a quadratic worst-case bound, count shifts or comparisons on reversed inputs. To prove merge sort has an \(O(n\log n)\) bound, set up the recurrence:

\[
T(n)=2T(n/2)+\Theta(n)
\]

and solve it.

Benchmarks then answer the practical question: at which sizes and on which data does a specific version hold an advantage?

## 11. Using log-log plots without overclaiming

Log-log plots are helpful for observing approximate growth orders. Horizontal axis is \(\log n\), vertical axis is \(\log T(n)\).

### 11.1. Slope of a power-law model

If:

\[
T(n)=a n^b
\]

then:

\[
\log T(n)=\log a+b\log n
\]

Slope b can be estimated via linear regression on log-log coordinates.

### 11.2. Local slope

One can compute a two-point estimate:

\[
b_{\mathrm{local}}=
\frac{\log T(n_2)-\log T(n_1)}
{\log n_2-\log n_1}
\]

This value gives the observed slope on interval \([n_1,n_2]\). It can vary across intervals and suffer measurement noise.

### 11.3. Do not deduce exact order from a short slope

If \(b_{\mathrm{local}}\) is near 2 over a few intervals, that indicates consistency with a quadratic model in the observed range. It does not prove \(T(n)\in\Theta(n^2)\).

### 11.4. Models with logarithms are not perfect straight lines

For \(T(n)=n\log n\), a log-log plot is not a line with constant slope across all n. Over a narrow range, local slope may sit close to some value.

Hence, eyeballing a slope and immediately assigning a complexity class is insufficient.

## 12. Testing hypotheses with data

Experiments can test a hypothesis within the measured scope and uncover practical contradictions. Express test strength accurately.

### 12.1. Model hypothesis

Example:

> Over \(10^3\le n\le 10^6\), median running time of version A matches the model \(an\log n+bn+c\).

This is a finitely scoped hypothesis. We can evaluate it using independent data, residuals, and uncertainty.

### 12.2. Theoretical hypothesis

Example:

> Comparison count of algorithm A never exceeds \(cn\log n\) for all \(n\ge n_0\).

This is a mathematical statement. Proving it requires reasoning over all inputs in the stated domain.

### 12.3. Experiments can falsify a specific model in the measured range

If a model predicts 10 ms yet stable observations show 200 ms under identical conditions, the model or implementation assumptions must be revisited. Still, discrepancies can come from the model, environment, measurement method, or workload.

### 12.4. Finding no counterexample is not a proof

If all tested inputs satisfy an inequality, we only know the inequality holds on those inputs. Proving it holds for all inputs requires an argument covering the domain.

### 12.5. Distinguishing program testing from algorithm proof

Testing a concrete program checks several runs of one realization. Proving an algorithm's complexity usually requires describing the input class, cost model, and algorithm behavior across that entire class.

An implementation may have optimizations, caches, special branches, or code paths absent from theoretical pseudocode. Therefore state clearly whether conclusions apply to the abstract algorithm or a concrete program.

## 13. Designing benchmarks to compare models

A good benchmark cannot prove general asymptotic bounds, yet can evaluate models and performance in ranges of interest.

### 13.1. Define questions and size range

Record beforehand:

- Measurement goal.
- Minimum and maximum sizes.
- Size step increments.
- Input shapes.
- Average case or worst case.
- Measured metric: time, operation count, memory, or I/O.

### 13.2. Choose multiple sizes on an appropriate scale

If using only closely spaced values of n, detecting growth trends is hard. One can choose geometrically increasing sizes to span multiple orders of magnitude while staying within resource limits.

Geometric scaling does not remove the finite limit of data; it merely explores a broader range.

### 13.3. Use multiple input types

For data-structure-sensitive algorithms, test:

- Random inputs.
- Sorted inputs.
- Reversed inputs.
- Inputs with many duplicate elements.
- Inputs structured poorly for heuristics.
- Inputs representative of production data.

Record data generation methods and seeds if applicable.

### 13.4. Repeat and control state

Use multiple runs, control warm-up, cache, GC, and background load. When comparing multiple versions, alternate or randomize order to reduce time-trend effects.

### 13.5. Report distributions

Report medians, quantiles, dispersion, and sample counts. For data grouped by process or session, distinguish within-process samples from independent samples.

### 13.6. Out-of-sample evaluation

Hold out some sizes unused when fitting the model. Then compare predictions against those points.

Out-of-sample evaluation helps catch overfitting within the studied range. It still does not prove the model holds for all larger n.

## 14. Combining experiments with proofs

A solid approach uses two types of evidence for two different goals.

### 14.1. Theoretical analysis

Use algorithm structure to prove:

- Iteration counts.
- Comparison counts.
- Data access counts.
- Recurrence relations.
- Upper and lower bounds.
- Auxiliary memory.
- Costs under bit or I/O models.

State clearly which case is considered: best, average, expected, or worst.

### 14.2. Empirical measurement

Use benchmarks to evaluate:

- Constant factors on specific hardware.
- Runtime overhead.
- Cache and locality effects.
- JIT and GC behavior.
- Regime transition points.
- Actual throughput and latency.
- Workload responsiveness.

### 14.3. Comparing the two evidence sources

| Question | Theoretical analysis | Empirical |
|---|---|---|
| Bound \(O(g(n))\) for all large enough n? | Can prove | Cannot prove from finite samples alone |
| Time coefficients on specific hardware? | Usually cannot predict accurately | Can estimate |
| Cache behavior? | Can model | Can measure and observe |
| Worst case? | Can prove via structure | Must find right input; finite tests insufficient |
| Crossover point between two implementations? | Can estimate via model | Can measure in concrete range |
| Effects of JIT and GC? | Limited modeling | Can measure directly |

### 14.4. When the two evidence sources disagree

If theory predicts quadratic yet measured time looks linear, it may be that:

- The range of n is not large enough yet.
- Lower-order terms or constant factors currently dominate.
- Inputs failed to trigger the worst case.
- Measurement instrumentation or data is flawed.
- The implementation has special optimizations.
- The cost model omitted I/O, cache, or big-number operations.

If measured time grows faster than theory, there may be allocations, paging, GC, contention, or another code path. Investigate before altering mathematical conclusions.

## 15. Writing responsible empirical conclusions

A conclusion should separate what was observed, what the model predicts, and what was proven.

### 15.1. Recommended statement pattern

> In environment E, with workload W and input sizes from \(n_{\min}\) to \(n_{\max}\), median time of version A matches the model \(an\log n+bn+c\) within reported error. Results describe the measured range and do not prove an asymptotic bound for all n.

If an independent proof exists, state it separately:

> Loop analysis shows the algorithm's comparison count never exceeds \(cn\log n\) for all sufficiently large inputs; hence comparisons lie in \(O(n\log n)\). Benchmarks evaluate coefficients and implementation performance in environment E.

### 15.2. Avoid overly strong claims

Do not write:

- "The curve fits \(n^2\), so the algorithm is definitely \(O(n^2)\)."
- "\(R^2=0.999\), therefore complexity is proven."
- "Tested up to one million elements with no issues, so all inputs satisfy that bound."
- "Log-log slope is near 1, hence the algorithm is linear."
- "Worst-case sample ran fast, so the worst case is solved."

Instead, state measured range, model, errors, workload, and conclusion limits.

### 15.3. Specify the bound type

If a proof exists, state whether it is:

- Worst-case time bound.
- Expected time over a defined input distribution.
- Amortized bound over an operation sequence.
- Operation-count bound.
- Space bound.
- I/O bound.

Do not infer worst-case bounds from random runs or average times of an undefined dataset.

## 16. Comprehensive example: pretty curve, wrong conclusion

Suppose a team measures an algorithm across 8 input sizes. The model \(T(n)=an^2+bn+c\) gives \(R^2=0.998\). The team concludes the algorithm has \(\Theta(n^2)\) complexity.

This conclusion is unproven because:

1. \(R^2\) only describes fit on that dataset.
2. A finite size set does not check all sufficiently large n.
3. No upper bound per Big-O definition was given.
4. No lower bound per Big-Omega definition was given.
5. Wall-clock time may be influenced by cache, JIT, and I/O.
6. It is unverified whether data triggered the worst case.

### 16.1. Rewriting it

A more valid conclusion:

> Across the 8 tested sizes, a quadratic model describes observed times with \(R^2=0.998\). This indicates the model fits the current benchmark range. It has not been proven that the algorithm's time belongs to \(\Theta(n^2)\) for all sufficiently large sizes.

### 16.2. Next steps to prove

Read the pseudocode and check:

- Are there nested loops running full n iterations?
- Are there branches making inner loops run fewer times?
- Which inputs maximize operation counts?
- Can maximum and minimum operation counts be counted?
- Do any operations have bit-length-dependent costs?
- Is there recursion requiring recurrence solving?

Only when proving operation counts lie between two constants times \(n^2\) beyond a threshold can we conclude \(\Theta(n^2)\) for the chosen cost model.

## 17. Self-check exercises

### Exercise 1: Finite fit

A linear model fits 10 measured points perfectly. Does that prove running time is \(O(n)\)?

**Answer:**

No. The model only fits finitely many points. A function can agree at those 10 points yet grow faster than linear past the final measured point.

### Exercise 2: Big-O definition

Which statement is the core part of the definition \(f(n)\in O(g(n))\)?

**Answer:**

There must exist \(c>0\) and \(n_0\) such that for all \(n\ge n_0\), \(f(n)\le cg(n)\).

### Exercise 3: Big-Theta

To prove \(f(n)\in\Theta(n^2)\), which kinds of bounds are needed?

**Answer:**

Both an upper bound \(O(n^2)\) and a lower bound \(\Omega(n^2)\), holding from some threshold onward.

### Exercise 4: Two coinciding functions

Let \(f(n)=n^2\) and \(g(n)=n^2\) for \(n\le N\), while \(g(n)=n^3\) for \(n>N\). Can the two functions be distinguished by data measured only up to N?

**Answer:**

No. They match identically across the entire measured range. Yet afterward f belongs to \(\Theta(n^2)\) while g belongs to \(\Theta(n^3)\).

### Exercise 5: More samples

Does raising measured points from 100 to 10,000 turn an empirical conclusion into an asymptotic proof?

**Answer:**

No. It can improve estimates within the observed range, yet the point count remains finite.

### Exercise 6: Coefficient of determination

What does \(R^2\) close to 1 tell us?

**Answer:**

The model explains variance of the used data well under regression criteria. It does not prove the model holds outside the measured range or prove asymptotic bounds.

### Exercise 7: Log-log slope

Does a log-log slope near 2 in the measured range prove \(T(n)\in\Theta(n^2)\)?

**Answer:**

No. It suggests near-quadratic behavior in that range. Upper and lower bounds must be proven for all sufficiently large n.

### Exercise 8: Extrapolation

A model fits well up to \(n=10^5\). Can it be used to assert time at \(n=10^{12}\)?

**Answer:**

It cannot be asserted without checking assumptions. The predicted range lies far beyond the measured range and memory, I/O, or algorithmic regime shifts can arise.

### Exercise 9: Theoretical bounds and actual time

An algorithm has an \(O(n^2)\) bound yet runs faster than an \(O(n\log n)\) algorithm at small n. Is there a contradiction?

**Answer:**

No. Constant factors, overhead, and size range can make the quadratic algorithm faster at small n. Asymptotic bounds describe sufficiently large behavior.

### Exercise 10: Worst case

A benchmark uses only random inputs and runs fast. Can a worst-case bound be concluded?

**Answer:**

No. Worst-case inputs must be identified and analyzed, or a bound proven across the entire input class.

### Exercise 11: Power-law regression

For model \(T(n)=an^b\), what quantity does log-log help estimate?

**Answer:**

The slope of \(\log T\) versus \(\log n\), corresponding to exponent b in the assumed model.

### Exercise 12: Residuals

Residuals show an increasing trend with n. What does that suggest?

**Answer:**

The model may be missing a term or mismatching data at large sizes. Re-examine functional form, measurement environment, and workload.

### Exercise 13: Operation counting

A loop runs n times, calling a constant-cost operation inside. What bound can be deduced for call counts?

**Answer:**

Call count is n, hence in \(\Theta(n)\). This conclusion comes from loop structure and cost model, not from regression.

### Exercise 14: Recurrence relations

Why can solving a recurrence provide stronger evidence than curve fitting?

**Answer:**

If the recurrence accurately describes the algorithm and is solved under valid conditions, it yields a mathematical bound applying to all sizes in the domain, rather than describing only measured points.

### Exercise 15: JIT and cache

Measured time decreases across run counts. Can we conclude the algorithm's complexity drops with run count?

**Answer:**

No. The runtime may be JIT-compiling, caches warming up, or data structures initializing. That is a change in execution state.

### Exercise 16: Writing conclusions

Write an appropriate concluding sentence when an \(n\log n\) model fits a benchmark well in the measured range without a proof.

**Answer:**

"Within the tested size range and environment, the data aligns with the model \(an\log n+bn+c\); results describe empirical behavior and do not prove an asymptotic bound for all sufficiently large inputs."

## 18. Conclusion on limitations of curve fitting

Fitting a finite curve is a descriptive and conditional predictive tool. It helps spot trends, estimate coefficients, compare implementations, and detect regime shifts within the measured range. Yet the definitions of \(O\), \(\Omega\), and \(\Theta\) demand inequalities hold for all sizes from some threshold onward. A finite set of points cannot itself verify that infinite condition.

Infinitely many functions can be built matching observed data while diverging sharply in growth past the final point. Therefore, high \(R^2\), small regression errors, stable log-log slopes, or huge sample counts never replace proofs. Extrapolating farther from the measured range depends increasingly on assumptions about models, workloads, memory, I/O, and execution environments.

Use experiments to answer questions about specific implementations and operating ranges: time, throughput, latency, constant factors, cache effects, JIT, GC, and crossovers between versions. Use mathematical analysis to prove bounds: loop counting, solving recurrences, worst-case arguments, lower bounds, and suitable cost models.

A good report separates three things clearly: observed data, models fitting data, and proven conclusions. When lacking a proof, confine statements to the benchmark range and list assumptions explicitly. When a proof exists, present the argument covering all sufficiently large inputs, then use benchmarks to explain real-world implementation performance.
