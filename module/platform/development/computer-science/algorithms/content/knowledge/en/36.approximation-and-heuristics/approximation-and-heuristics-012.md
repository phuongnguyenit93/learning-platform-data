# Distinguishing Mathematical Guarantees from Empirical Results

When evaluating **approximation** and **heuristic** algorithms, we frequently encounter two very different claims:

> **Mathematical guarantee:** “For every valid input in the stated model, the algorithm's output is at most 2 times the optimum.”

> **Empirical result:** “Across 3,820 tested cases, no result exceeded 2 times the optimum.”

The first statement is a theorem **if backed by a valid proof and satisfied assumptions**. The second speaks solely about a **specific dataset, environment, and measurement setup**; 3,820 passing checks **do not automatically prove** what happens on other inputs. Conversely, a factor-2 guarantee does not mean the algorithm performs that poorly on every practical input: often it finds the exact optimum.

This lesson belongs to **Approximation and Heuristics** in Computer Science Algorithms. The focus is distinguishing **correctness theorems, complexity bounds, approximation ratios, distributional expected bounds, and probabilistic bounds** from **benchmarks, experiments, simulations, and finite observations**. We use **1D k-center** as a full illustration: the farthest-first traversal algorithm carries a **2-approximation** guarantee via the triangle inequality, whereas a “first-k points” heuristic can be arbitrarily bad. The lesson includes proofs, a non-metric counterexample, an exact brute-force oracle, a **standalone Java 17 program**, exhaustive statistics across 3,820 cases, and exercises with answers.

## 1. What Does a Mathematical Guarantee State?

A mathematical conclusion about an algorithm must specify at least four elements:

1. **Valid inputs:** nonnegative edge weights, triangle-inequality distances, simple polygons, what ranges n and k lie in.
2. **Quantity measured:** does the algorithm return a valid solution, how close is its objective to optimal, what time/space bounds apply?
3. **Quantifier:** holds for **all** inputs, with probability at least 1−δ over internal randomness, or only **in expectation** over a given distribution?
4. **Proof:** which invariant, induction, combinatorial counting, inequality, probabilistic analysis, or valid transformation establishes the claim?

Example:

~~~text
For every finite set of points on the real line
and 1 <= k <= n,
farthest-first k-center satisfies:
R_greedy <= 2 * R_opt
~~~

This statement quantifies over **all valid inputs**, not “every run on my machine”. If non-metric distances are used, centers are picked by another rule, or the optimization objective changes, the conclusion cannot be inherited automatically.

A **solution-quality guarantee** also differs from a **runtime guarantee**. An algorithm can yield a strong approximation yet run slowly; conversely, a fast heuristic may lack any error bound.

## 2. What Does an Empirical Result State?

An empirical report must describe:

- **Inputs:** how data was collected/generated, case count, range of n, distribution, and difficulty.
- **Baselines:** compared against a certified optimum, lower bound, other heuristics, or unverified approximate baselines?
- **Metrics:** solution quality, comparison counts, runtime, memory, energy, or success rate?
- **Environment:** hardware, JDK, JIT warm-up, GC, timing method, code version, and seed if randomized.
- **Uncertainty:** trial count, sample independence, percentiles/outliers, confidence intervals if an appropriate statistical model applies?
- **Inference limits:** does the test sample match production distributions; are adversarial or degenerate cases missing?

Example:

~~~text
Exhaustively checked all 3,820 pairs (point set, k)
with distinct integer coordinates chosen from 0..9,
point count n=1..6 and every k=1..n.

Greedy equals optimum: 2,369
Greedy worse than optimum: 1,451
Hits exact factor 2: 477
Optimum equals 0: 847
Violates factor 2: 0
~~~

This table is **true for the enumerated domain**, yet does not prove negative coordinates, n=1000, or other metrics. Only the 2-approx theorem gives a guarantee across **all** valid metric point sets.

## 3. Guarantees That Are Frequently Confused

| Type | Form of Statement | How It Should Be Interpreted |
| --- | --- | --- |
| **Correctness** | For all valid inputs, returns output matching spec | Correctness theorem |
| **Worst-case runtime** | T(n)≤C·f(n) for sufficiently large n | Upper bound over all inputs of size n |
| **Approximation ratio** | ALG(I)≤α·OPT(I) for minimization | Quality guarantee for all instances in scope |
| **Expected runtime** | E[T(I;R)]≤f(n) | Expectation over stated randomness, not every run |
| **High probability** | P(bad event)≤δ | Requires explicit probability model and δ |
| **Empirical mean** | Average of observed runs | Sample statistic, not a universal theorem |
| **Observed maximum** | Max ratio in benchmark was 1.8 | Not automatically the worst case over all inputs |
| **Heuristic** | Often gives good solutions quickly | May lack any general quality bound |
| **Experimentally verified finite domain** | Every input in a finite set passed | Certifies **that finite domain**, cannot extrapolate alone |

`O(n log n)` is an **asymptotic** statement, not “I plotted 5 points and the curve looked like n log n”. `E[T]` is an expectation under a defined probability space, not simply averaging three runs.

In approximation algorithms, **evidence** can be a mathematical proof; in empirical work, evidence is **logs, measurements, methodology, and reproducibility**. They complement each other and **never replace each other**.

## 4. Define Objective and Optimum Before Comparing

To say how close a solution is to optimal, specify precisely:

- Feasible set `\mathcal F(I)`.
- Objective function `f_I(S)`.
- **Minimization** vs. **maximization**.
- Optimal value `OPT(I)` under the **exact same specification**.

For minimization, an algorithm is α-approx when:

\[
\boxed{OPT(I)\le ALG(I)\le \alpha OPT(I)}
\]

for **all** valid inputs and a constant `α≥1`. For maximization, a standard form is:

\[
\boxed{\frac{OPT(I)}{\alpha}\le ALG(I)\le OPT(I).}
\]

Never take a minimization formula and apply it unchanged to maximization.

**When OPT=0**, dividing `ALG/OPT` makes no sense; the inequality `ALG≤α OPT` still makes sense. Any finite-factor multiplicative algorithm for nonnegative minimization must produce `ALG=0` when `OPT=0`. Hence empirical reports should **count OPT=0 instances separately** instead of silently dropping them, setting ratio to 1, or adding an arbitrary epsilon.

If comparing against **another heuristic** rather than the optimum, never label that ratio “approximation ratio to OPT”.

## 5. Running Example: The k-Center Problem

Given n points `x_0,\ldots,x_{n-1}` on the real line. We may select **k centers solely from those n input points**, with `1≤k≤n`. Distance is:

\[
d(x_i,x_j)=|x_i-x_j|.
\]

Given center index set `C`, the maximum distance from any point to its nearest center is the **covering radius**:

\[
R(C)=\max_{0\le i<n}\min_{j\in C}|x_i-x_j|.
\]

We want k centers minimizing `R(C)`:

\[
\boxed{R^*=\min_{C\subseteq\{0,\ldots,n-1\},\,|C|=k}R(C).}
\]

This is **discrete metric k-center**, not k-means. The metric satisfies:

1. `d(a,b)≥0`;
2. `d(a,b)=d(b,a)`;
3. `d(a,a)=0`;
4. **Triangle inequality:** `d(a,c)≤d(a,b)+d(b,c)`.

On the number line, the triangle inequality for absolute value always holds.

**Code input contract:** points are `int` coordinates, possibly negative and unsorted; each center is the **index** of an input point; `n≥1` and `1≤k≤n`. Distances are computed in `long` after casting each operand first, since two extreme `int` coordinates differ by more than `Integer.MAX_VALUE`.

## 6. Approximation Algorithm: Farthest-First Traversal

Greedy (*farthest-first*, also known as Gonzalez's algorithm):

1. Pick the first point as the initial center.
2. While fewer than k centers exist, pick a non-center point whose distance to its **current nearest center** is largest.
3. Return the k centers and covering radius.

~~~text
C = {first point}
repeat until |C| = k:
    p = argmax_{point not in C} distance(point, C)
    C = C union {p}
return C
~~~

Here `distance(point,C)=min_{c∈C}d(point,c)`.

**Fast implementation invariant:** maintain `nearest[i]` as point i's distance to the closest center chosen so far. Upon adding center c:

\[
nearest[i]\leftarrow\min(nearest[i],d(x_i,x_c)).
\]

Thus picking each new center and updating the array takes O(n), totaling O(nk) time and O(n+k) space. Recomputing distances to all centers every round is unnecessary.

**Tie-breaking:** if multiple points are tied for farthest, the code selects the **smallest index**. The proof does not depend on tie-breaking: picking any farthest point preserves the guarantee.

### Example 1: Factor 2 Is Attained

~~~text
points = [0,1,2,3,4], k=2
farthest-first starts at index 0 (coord 0)
-> adds index 4 (coord 4)
centers = [0,4]
R_greedy = 2

exact optimum can pick indices [0,3]
R_opt = 1
ratio = 2/1 = 2
~~~

Greedy is **not optimal**, yet **meets the 2-approx guarantee**. This example shows the bound 2 cannot be improved in general **for this starting/tie-breaking rule** without extra assumptions or changing the algorithm.

### Example 2: “Pick First k Points” Heuristic Performs Terribly

~~~text
points = [0,1,2,100], k=2

first-k centers = [0,1]
R_first = 99

farthest-first centers = [0,100]
R_greedy = 2

exact centers = [1,100]
R_opt = 1
~~~

Farthest-first achieves ratio 2, whereas picking the first k points gives ratio **99**. In general, set `points=[0,1,2,L]` with `L≥4` and k=2:

- First-k picks 0,1 → `R_first=L−1`.
- Optimum picks 1,L → `R^*=1`.
- First-k ratio is `L−1`, **growing unboundedly** with L.

So first-k is fast yet **has no constant-factor guarantee** on this family. A heuristic that is “fast and good on my data” differs fundamentally from an algorithm with a universal proof.

## 7. Proof That Farthest-First Is a 2-Approximation

Let `R_g=R(C_g)` be the radius after farthest-first selects k centers. If `R_g=0`, `R_g≤2R^*` is trivial. Assume `R_g>0` and pick a point p still at distance `R_g` from the k selected centers.

The centers were chosen in order `c_1,\ldots,c_k`. Because covering radius **never increases** as centers are added, when each `c_t` was picked it was at distance at least `R_g` from **all previously chosen centers**. Point p is also at distance at least `R_g` from every center in `C_g` by definition of the final farthest point.

Thus we have **k+1 points**:

\[
c_1,c_2,\ldots,c_k,p
\]

whose **every distinct pair** is separated by at least `R_g`.

Consider an optimal solution using **k centers** with radius `R^*`. Each of the k+1 points lies within radius `R^*` of some optimal center. By the **pigeonhole principle**, at least two points u, v must share the same optimal center z.

The triangle inequality gives:

\[
d(u,v)\le d(u,z)+d(z,v)\le 2R^*.
\]

Meanwhile, by greedy's construction:

\[
d(u,v)\ge R_g.
\]

Therefore:

\[
\boxed{R_g\le2R^*.}
\]

**Assumptions actually used:**
- There exist k optimal centers and an optimal radius.
- Points lie in a space obeying the **triangle inequality**.
- The algorithm picks the point **farthest from the current center set**.
- Objective is to **minimize the maximum nearest-center distance**.

This proof covers **every valid metric k-center input**. It does not depend on runtime measurements, seeds, test datasets, or trial counts.

## 8. Dropping the Metric Assumption: The Theorem Can Fail

Consider four points with a symmetric, nonnegative “distance” matrix having zero diagonal:

| d | 0 | 1 | 2 | 3 |
| --- | ---: | ---: | ---: | ---: |
| **0** | 0 | 3 | 3 | 1 |
| **1** | 3 | 0 | 3 | 1 |
| **2** | 3 | 3 | 0 | 1 |
| **3** | 1 | 1 | 1 | 0 |

**Not a metric**, because `d(0,1)=3 > d(0,3)+d(3,1)=1+1=2`.

With k=2, farthest-first starts at 0; points 1 and 2 tie at distance 3, so it picks smaller index 1. The two centers are `{0,1}`, leaving point 2 at distance 3 from both, so `R_g=3`.

Choosing `{0,3}` puts every point within distance 1 of a center, so `R^*=1` (cannot be 0 since k=2<4 and all distinct pairs have positive distance).

Hence:

\[
R_g/R^*=3>2.
\]

**This is not a flaw in the 2-approx proof**; it is a **counterexample when the metric hypothesis fails**. Whenever evaluating a “distance” built from similarity scores, ML costs, or user-supplied matrices, check whether it satisfies the assumptions used in the proof.

## 9. Exact Optimal Oracle: An Empirical Tool, Not a Proof Substitute

To measure how far greedy falls from optimal on a small instance, we need the **exact** `R^*`. We can brute-force all k-center subsets:

~~~text
best = +infinity
for each subset C of k indices:
    best = min(best, radius(C))
return best
~~~

The number of subsets is:

\[
\binom nk.
\]

This is an **exact oracle** because it examines every feasible solution. The price is combinatorial/exponential time. The code below restricts the oracle to `n≤20` and runs it for `n≤6`, **never** claiming brute force works at production scale.

Both tools serve complementary roles:
- **Greedy O(nk) algorithm:** scales to larger n with a factor-2 bound.
- **Exact oracle:** verifies quality on small instances, builds counterexamples, and illustrates gaps to OPT.

**Do not treat another heuristic as an exact oracle:** if the reference is not certified optimal, `ALG/reference` compares only against a baseline, **not** an approximation ratio to `OPT`.

### When No Exact Oracle Is Available

For **minimization**, given a valid **lower bound** `L≤OPT` and a feasible solution `A≥OPT`, with L>0:

\[
\frac A{OPT}\le\frac A L.
\]

`A/L` is a **conservative upper bound** on the true ratio of **this instance**. Using another feasible solution `U≥OPT` as denominator, `A/U` **does not** certify proximity to optimal; U could be far larger than OPT.

For example, A=12 and lower bound L=10 ⇒ true ratio `A/OPT≤1.2` on this instance. Yet if you only have a reference heuristic=15, ratio 12/15=0.8 **says nothing** about how close A is to OPT.

For maximization, the inequality direction flips. Always specify which optimum a lower/upper bound bounds.

## 10. Exhaustive Statistics: 3,820 Cases

We enumerate **all sets of n distinct integer coordinates** drawn from `{0,1,2,3,4,5,6,7,8,9}` for `n=1..6`. For each set, test all `k=1..n`. Number of `(point set, k)` pairs:

\[
\sum_{n=1}^{6}n\binom{10}{n}
=10+90+360+840+1260+1260
=\boxed{3820}.
\]

For each pair:
1. Run farthest-first starting at the first point.
2. Run the exact oracle via bitmask enumeration of k-center subsets.
3. Compare `R_g`, `R^*`, and verify `R_g≤2R^*`.
4. When `R^*=0`, assert `R_g=0` and **do not compute 0/0**.
5. Count cases matching optimal and hitting factor 2.

Results:

| Metric | Result |
| --- | ---: |
| Total `(point set, k)` pairs | **3,820** |
| Greedy equals optimum | **2,369** |
| Greedy larger than optimum | **1,451** |
| Cases with `R^*=0` | **847** |
| Cases `R_g=2R^*` with `R^*>0` | **477** |
| Cases violating `R_g≤2R^*` | **0** |
| Max observed ratio when `R^*>0` | **2.0** |

Total `2,369+1,451=3,820`; `R^*=0` cases are counted in the optimal group and **excluded** from ratio division. The 477 “tight factor-2” cases are counted only among `R^*>0` cases.

**Strict distinction:**
- “Violations of factor 2: 0 out of 3,820” is a **finite testing result**.
- “For all valid metric k-center inputs, `R_g≤2R^*`” is a **proven theorem** in Section 7.
- “On some real data distribution, mean ratio is ...” requires a **sampling distribution definition and statistical estimator**. Never extrapolate grid-0..9 statistics directly to real-world data.

## 11. Why Running Code Cannot Prove All Cases

A finite benchmark covers only tested inputs. Even millions of random tests can miss:
- **Adversarial structures** vanishingly rare under the generator's distribution.
- Huge inputs triggering overflow, stack overflow, or allocation failures.
- Boundary cases: k=1, k=n, coincident points, negative/extreme coordinates.
- Violated assumptions: non-metric distances, missing/NaN values, altered objectives.
- Low-probability random execution paths with huge runtime.

On a finite domain **exhaustively enumerated**, we obtain certainty **for that finite domain** assuming code, oracle, and arithmetic are bug-free. Yet checking `n≤6` never proves **all n**.

Proofs have their own limit too: if the Java code implements the proven algorithm incorrectly (picking a non-farthest point, wrong units, `int` subtraction overflow, bad k handling), **a valid theorem will not save buggy software**. Therefore all three are needed:
- **Abstract algorithm proof**;
- **Implementation verification / cross-checking**;
- **Runtime assumption checks**.

## 12. Evaluating Heuristics Fairly

A heuristic can be valuable even without a worst-case bound. Just state accurately what is known:

**Valid:** “Heuristic A runs faster than B on tested inputs; quality loss vs. small exact oracles is modest in this suite.”

**Invalid:** “A has approximation ratio 1.1 on all inputs” just because small tests stayed within 1.1.

**First-k example:** on `[0,1,2,100]` with k=2, first-k gets radius 99 vs. optimum 1; on `[0,1,2,L]`, the ratio reaches L−1. If tests only include tightly clustered points, first-k looks fine until a single outlier ruins it.

**Recommended baselines:**
- A simple feasible solution as baseline.
- A **provably bounded algorithm** if one exists.
- An **exact oracle on small n** or certified lower bounds.
- **Adversarially designed worst-case inputs**.
- **Realistic deployment data** with documented provenance and distribution.

Do not tune heuristic parameters across test runs and then report performance on **the same tuned test set** as an unbiased evaluation. That is *selection bias* or *data leakage*; separate train/tune/validation/test splits when tuning.

## 13. Expectation and Probability vs. Observation

Suppose a randomized algorithm has guarantee:

\[
E[T(n)]\le Cn\log n.
\]

This describes the **expectation over internal randomness** (and stated hypotheses), **not** that every run has T≤Cn log n. Very slow runs can occur. A few fast runs also do not prove the expectation bound.

If a Monte Carlo algorithm has:

\[
P(\text{error})\le\delta,
\]

that bounds probability under the stated **randomness model** and input class. Seeing 0 errors in 1,000 runs does not imply `\delta=0`. Distinguish **theoretical failure probability in the model** from **observed failure frequency in a finite test suite**.

### Example of a Statistical Error Interval

Suppose samples `X_i∈[0,1]` are i.i.d. with mean `\mu`. Sample mean `\hat\mu` satisfies Hoeffding's inequality:

\[
P(|\hat\mu-\mu|\ge\varepsilon)
\le2e^{-2N\varepsilon^2}.
\]

With `N=100` and risk level `\delta=0.05`, pick:

\[
\varepsilon=\sqrt{\frac{\ln(2/\delta)}{2N}}
=\sqrt{\frac{\ln40}{200}}\approx0.136.
\]

**Meaning:** under i.i.d. and boundedness assumptions, the procedure has probability at least 95% of producing an interval `[\hat\mu-\varepsilon,\hat\mu+\varepsilon]` covering `\mu` across repeated sampling experiments. It **does not** prove the true mean equals the sample mean, nor should a computed interval be phrased as “95% posterior probability that the fixed parameter lies in this interval” under frequentist inference.

If seeds are reused, data are correlated, *post-selection* occurs, or samples mismatch the target distribution, this bound **cannot be cited verbatim**. Statistical confidence intervals and approximation ratio bounds are **two different concepts**.

## 14. Runtime Benchmarks: A Plot Is Not Big-O

Java timing measurements are also affected by:
- JIT compilation and warm-up.
- Garbage collection and allocation.
- OS scheduler, CPU frequency scaling, thermals, and system load.
- Cache effects, locality, I/O, console logging, memory pressure, and input sizes.
- Implementation differences or stopping tolerances.

**Never wrap `System.nanoTime()` around a tiny operation and treat one nanosecond reading as a reliable benchmark.** For real Java performance studies, use a proper benchmarking framework like JMH and report full environment details.

Measuring O(nk) requires sweeping n and k and checking scaling ratios; yet even when a plot fits n·k on tested sizes, **proving O(nk)** for farthest-first comes from counting loop iterations and `nearest` updates, not curve fitting.

Conversely, an O(nk) proof does not guarantee it beats an O(n²) variant on every small n due to **constant factors, caches, allocation, and hardware**.

**Good reporting practice:** for each input, record n, k, algorithm, code version, dataset/seed, radius, oracle radius if available, post-warmup runtime, trial count, percentiles, and machine specs, along with the input generation method.

## 15. Java 17: 2-Approx Algorithm, Exact Oracle, and Verification

The standalone program **TheoryVsExperimentKCenterDemo.java** includes:
- `distance` using `long` to avoid overflow when subtracting extreme `int` coordinates.
- `farthestFirst` with a `nearest` array, **O(nk)**.
- `firstK` intentionally included as a baseline heuristic with no constant-factor guarantee.
- `exactOracle` enumerating all k-center bitmasks, restricted to `n≤20`.
- `radius` computing the exact objective for a center set.
- Exhaustive verification over all subsets of coordinates 0..9 for n=1..6 and all valid k.
- Statistics counting optimal matches, suboptimal cases, tight factor-2 hits, zero-OPT cases, and max observed ratio on defined-ratio cases.
- An **extreme `int` coordinate** test proving subtraction must cast operands to `long` **before** subtracting.

The sample program **does not measure wall-clock runtime**, since the goal is separating quality proofs from finite empirical checks; benchmarking requires its own experimental setup.

~~~java
import java.util.Arrays;
import java.util.Objects;

public class TheoryVsExperimentKCenterDemo {
    record Solution(int[] centers, long radius) {}

    static long distance(int a, int b) {
        // Cast each coordinate BEFORE subtracting to avoid int overflow.
        return Math.abs((long) a - (long) b);
    }

    static void checkInput(int[] p, int k) {
        Objects.requireNonNull(p, "points");
        if (p.length == 0 || k < 1 || k > p.length)
            throw new IllegalArgumentException(
                    "Require n >= 1 and 1 <= k <= n");
    }

    // Maximum distance from any point to its NEAREST center.
    static long radius(int[] p, int[] centerIndices) {
        long answer = 0L;
        for (int x : p) {
            long nearest = Long.MAX_VALUE;
            for (int c : centerIndices) {
                nearest = Math.min(
                        nearest, distance(x, p[c]));
            }
            answer = Math.max(answer, nearest);
        }
        return answer;
    }

    // Gonzalez farthest-first: O(n*k), memory O(n+k).
    // Tie-break rule: smallest index.
    static Solution farthestFirst(int[] p, int k) {
        checkInput(p, k);
        int n = p.length;
        int[] centers = new int[k];
        boolean[] picked = new boolean[n];
        long[] nearest = new long[n];

        centers[0] = 0;
        picked[0] = true;
        for (int i = 0; i < n; i++)
            nearest[i] = distance(p[i], p[0]);

        for (int t = 1; t < k; t++) {
            int best = -1;
            long maxDist = -1L;
            for (int i = 0; i < n; i++) {
                if (!picked[i] && nearest[i] > maxDist) {
                    maxDist = nearest[i];
                    best = i;
                }
            }
            if (best < 0)
                throw new AssertionError(
                        "No unselected candidate");

            centers[t] = best;
            picked[best] = true;
            for (int i = 0; i < n; i++) {
                nearest[i] = Math.min(nearest[i],
                        distance(p[i], p[best]));
            }
        }

        long farthest = 0L;
        for (long d : nearest)
            farthest = Math.max(farthest, d);
        return new Solution(centers, farthest);
    }

    // Reference heuristic: pick FIRST k points, no
    // general constant-factor guarantee.
    static Solution firstK(int[] p, int k) {
        checkInput(p, k);
        int[] c = new int[k];
        for (int i = 0; i < k; i++) c[i] = i;
        return new Solution(c, radius(p, c));
    }

    // EXACT ORACLE, ONLY for small inputs.
    // 2^n masks; each k-bit mask is one valid center set.
    static Solution exactOracle(int[] p, int k) {
        checkInput(p, k);
        if (p.length > 20)
            throw new IllegalArgumentException(
                    "Oracle restricted to n <= 20");

        long best = Long.MAX_VALUE;
        int[] bestCenters = null;
        int limit = 1 << p.length;

        for (int mask = 1; mask < limit; mask++) {
            if (Integer.bitCount(mask) != k) continue;
            int[] c = new int[k];
            int at = 0;
            for (int i = 0; i < p.length; i++) {
                if ((mask & (1 << i)) != 0)
                    c[at++] = i;
            }
            long cost = radius(p, c);
            if (cost < best) {
                best = cost;
                bestCenters = c;
            }
        }
        return new Solution(bestCenters, best);
    }

    static class Counts {
        int cases, optimal, suboptimal, tight2, zeroOpt;
        int violations;
        double maxRatio;
    }

    // Every set of n DISTINCT coordinates from {0,...,9}.
    // Enumerated ascending, no permutation duplicates.
    static void enumerateGrid(
            int[] p, int at, int from, Counts s) {
        if (at == p.length) {
            for (int k = 1; k <= p.length; k++) {
                Solution greedy = farthestFirst(p, k);
                Solution opt = exactOracle(p, k);
                long g = greedy.radius();
                long r = opt.radius();

                if (g > 2L * r)
                    s.violations++;
                if (g == r) s.optimal++;
                else s.suboptimal++;

                if (r == 0L) {
                    s.zeroOpt++;
                    if (g != 0L)
                        throw new AssertionError(
                                "Zero optimum violated");
                } else {
                    s.maxRatio = Math.max(
                            s.maxRatio, (double) g / r);
                    if (g == 2L * r) s.tight2++;
                }
                s.cases++;
            }
            return;
        }

        int stillNeeded = p.length - at;
        for (int x = from; x <= 10 - stillNeeded; x++) {
            p[at] = x;
            enumerateGrid(p, at + 1, x + 1, s);
        }
    }

    static Counts verify() {
        Counts s = new Counts();
        for (int n = 1; n <= 6; n++)
            enumerateGrid(new int[n], 0, 0, s);

        if (s.cases != 3820 || s.optimal != 2369
                || s.suboptimal != 1451
                || s.tight2 != 477 || s.zeroOpt != 847
                || s.violations != 0 || s.maxRatio != 2.0)
            throw new AssertionError(
                    "Unexpected exhaustive statistics");
        return s;
    }

    public static void main(String[] args) {
        int[] sample = {0,1,2,3,4};
        Solution greedy = farthestFirst(sample, 2);
        Solution optimum = exactOracle(sample, 2);
        System.out.println("sample.points="
                + Arrays.toString(sample));
        System.out.println("sample.k=2");
        System.out.println("sample.greedy.indices="
                + Arrays.toString(greedy.centers()));
        System.out.println("sample.greedy.radius="
                + greedy.radius());
        System.out.println("sample.exact.indices="
                + Arrays.toString(optimum.centers()));
        System.out.println("sample.exact.radius="
                + optimum.radius());
        System.out.println("sample.ratio="
                + (double) greedy.radius()
                    / optimum.radius());

        int[] trap = {0,1,2,100};
        Solution trapGreedy = farthestFirst(trap, 2);
        Solution trapExact = exactOracle(trap, 2);
        Solution trapFirst = firstK(trap, 2);
        System.out.println("trap.points="
                + Arrays.toString(trap));
        System.out.println("trap.greedy.indices="
                + Arrays.toString(trapGreedy.centers()));
        System.out.println("trap.greedy.radius="
                + trapGreedy.radius());
        System.out.println("trap.exact.indices="
                + Arrays.toString(trapExact.centers()));
        System.out.println("trap.exact.radius="
                + trapExact.radius());
        System.out.println("trap.firstK.radius="
                + trapFirst.radius());
        System.out.println("trap.proofBoundHolds="
                + (trapGreedy.radius()
                   <= 2L * trapExact.radius()));

        long extreme = distance(
                Integer.MIN_VALUE, Integer.MAX_VALUE);
        System.out.println("extremeDistance=" + extreme);

        Counts s = verify();
        System.out.println("verified.cases=" + s.cases);
        System.out.println("verified.optimal=" + s.optimal);
        System.out.println("verified.suboptimal="
                + s.suboptimal);
        System.out.println("verified.tight2=" + s.tight2);
        System.out.println("verified.zeroOpt=" + s.zeroOpt);
        System.out.println("verified.violations="
                + s.violations);
        System.out.println("verified.maxRatio="
                + s.maxRatio);
        System.out.println("verification=PASS");
    }
}
~~~

Save the file as **TheoryVsExperimentKCenterDemo.java** and run:

~~~bash
javac TheoryVsExperimentKCenterDemo.java
java TheoryVsExperimentKCenterDemo
~~~

**Expected output:**

~~~text
sample.points=[0, 1, 2, 3, 4]
sample.k=2
sample.greedy.indices=[0, 4]
sample.greedy.radius=2
sample.exact.indices=[0, 3]
sample.exact.radius=1
sample.ratio=2.0
trap.points=[0, 1, 2, 100]
trap.greedy.indices=[0, 3]
trap.greedy.radius=2
trap.exact.indices=[1, 3]
trap.exact.radius=1
trap.firstK.radius=99
trap.proofBoundHolds=true
extremeDistance=4294967295
verified.cases=3820
verified.optimal=2369
verified.suboptimal=1451
verified.tight2=477
verified.zeroOpt=847
verified.violations=0
verified.maxRatio=2.0
verification=PASS
~~~

### Interpreting the Output Correctly

- `sample.ratio=2.0` is an **instance hitting the exact factor-2 bound**, not saying every instance hits 2.
- `trap.firstK.radius=99` is a **counterexample against the first-k heuristic**, not against farthest-first.
- `trap.proofBoundHolds=true` verifies one instance; a single boolean is not a general proof.
- `extremeDistance=4294967295` underscores **casting each coordinate to `long` before subtracting**, instead of subtracting `int`s and casting afterward.
- `verified.cases=3820` is the number of `(point set, k)` pairs in a specific finite domain.
- `verified.optimal=2369` and `verified.suboptimal=1451` classify those cases; they are **not** probabilities of optimality on real-world data.
- `verified.tight2=477` counts OPT>0 cases hitting ratio 2; `verified.zeroOpt=847` avoids dividing `0/0`.
- `verified.violations=0` is a test observation; the general theorem comes from the metric proof.
- `verified.maxRatio=2.0` is the **observed** maximum, not a proof of the worst case via 3,820 brute-force checks.

## 16. Independent Cross-Checks to Prevent “Self-Confirming Oracles”

To verify the example cleanly, one can implement two **structurally distinct** versions:
- Farthest-first maintaining an updated `nearest` array (**O(nk)**).
- Reference farthest-first recomputing min-distance to all centers every round (**O(nk²)**) with the same tie-breaker.
- First exact oracle enumerating **bitmasks of k-center subsets**.
- Second exact oracle generating **combinations recursively** in ascending index order.

Across **all 3,820 cases**, both greedy versions select the exact same centers and radius; both oracles return the exact same optimal radius. Every instance satisfies `R_g≤2R^*`, and all counts `2369,1451,477,847` agree.

Structurally independent implementations reduce the risk of **sharing the same bug in both algorithm and oracle**. Still, finite checking never matches the scope of a **universal input proof**.

### Checking Assumptions Matters as Much as Checking Outputs

The 0..9 test suite **always** uses `|x-y|`, so the triangle inequality is guaranteed. With arbitrary distance matrices, Section 8's instance produces ratio 3. Concluding from 3,820 metric cases that “all distance matrices have ratio ≤2” is a **wrong scope extrapolation**.

On real data, verify whether the distance definition is a metric. For example, “1 − similarity” or an arbitrary ML cost function may **fail** the triangle inequality; verify it or use a different theorem.

## 17. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| “1,000 cases passed so it's proved” | Finite tests never cover all inputs | Separate tests from theorems |
| Forgetting metric assumption of 2-approx | Non-metric matrices can exceed ratio 2 | State and check triangle inequality |
| Comparing against a heuristic and calling it OPT | Baseline may not be optimal | Exact oracle or certified lower bound |
| Putting `ALG/OPT` in a table when OPT=0 | 0/0 division is meaningless | Assert `ALG=0`, count separately |
| Calling 2-approx “error at most 2%” | 2 is a **multiplicative factor**, not 2% | Explain α·OPT |
| Saying O(nk) means faster than O(n²) on all runs | Big-O is asymptotic; ignores constants/hardware | Analyze + benchmark |
| One fast run ⇒ small expected runtime | One sample does not give general expectation | Repeat properly, analyze probability |
| Zero Monte Carlo failures observed ⇒ δ=0 | Rare errors may not appear in sample | Mathematical bound / statistical check |
| Testing only easy inputs | Misses outliers and adversarial cases | Design stress / counterexamples |
| Picking seeds for pretty results | Selection bias | Pre-register protocol and report all |
| No warm-up in Java benchmarks | JIT/GC skew early runs | Use a proper benchmark harness |
| Treating identical-seed runs as i.i.d. | May be exact duplicates | Manage RNG streams and independence |
| Ignoring arithmetic overflow | `int` overflow in distance | Cast to `long` before subtracting |
| Confusing k-means with k-center | Average squared distance ≠ max distance | Match the exact objective |
| Replacing farthest center with arbitrary center | Breaks proof premise | Preserve `nearest` invariant |
| Checking only one implementation | Algorithm and assertion can share a bug | Independent oracle/cross-check |
| Using lower/upper bounds in the wrong direction | Flips ratio interpretation | Match inequalities to min/max |
| Claiming empirical results are universal | Ignores distribution shift | Report scope and uncertainty |

## 18. Exercises with Answers

**Exercise 1.** A benchmark of 3,820 cases has max ratio 2. Does that prove 2-approx for all inputs?

*Answer:* No. It verifies a finite domain; a universal statement requires a proof and explicit assumptions.

**Exercise 2.** What does `ALG≤2OPT` mean for minimization?

*Answer:* Solution value never exceeds twice the optimum on **all stated valid inputs**; not “2% error”.

**Exercise 3.** When `OPT=0`, can `ALG/OPT` be printed?

*Answer:** No, check the inequality directly; with finite α and nonnegative objectives, ALG=0 must hold.

**Exercise 4.** What quantity does k-center minimize?

*Answer:* Maximum distance from any point to its **nearest center**.

**Exercise 5.** Is k-center the same as k-means?

*Answer:* No. k-center minimizes max nearest-center distance; k-means minimizes sum/mean of squared distances to centers in its model.

**Exercise 6.** In farthest-first, how is the next center picked?

*Answer:* The non-center point whose distance to its **current nearest center** is largest.

**Exercise 7.** On `[0,1,2,3,4], k=2`, what does greedy pick starting from 0?

*Answer:* Picks 4, radius 2.

**Exercise 8.** What is an optimal center set in Exercise 7?

*Answer:* Indices `[0,3]`, radius 1.

**Exercise 9.** On `[0,1,2,100], k=2`, what radius does first-k yield?

*Answer:* Picks 0,1, radius 99.

**Exercise 10.** What is optimal in Exercise 9?

*Answer:* Picks 1,100, radius 1.

**Exercise 11.** What ratio does first-k yield on `[0,1,2,L], k=2` as L grows?

*Answer:* L−1, having no constant bound.

**Exercise 12.** Which distance property gives farthest-first its factor-2 guarantee?

*Answer:* The triangle inequality, combined with the pigeonhole principle placing k+1 points into k covering balls.

**Exercise 13.** Without the triangle inequality, does that proof still work?

*Answer:* No. Section 8's matrix has greedy radius 3 vs. OPT 1.

**Exercise 14.** In the proof, why are there k+1 points pairwise at least `R_g` apart?

*Answer:* The k centers are picked farthest in sequence, followed by the final farthest point; covering radius never increases as centers are added.

**Exercise 15.** Why must two of the k+1 points share an optimal center among k optimal centers?

*Answer:* Pigeonhole principle (Dirichlet).

**Exercise 16.** Two points covered within radius R* of center z are at most how far apart?

*Answer:* `2R^*` by the triangle inequality.

**Exercise 17.** For n=6, k=3, how many k-center subsets does the oracle check?

*Answer:* \(\binom63=20\).

**Exercise 18.** Why shouldn't the exact oracle be run for n=10,000?

*Answer:* Subset counts grow combinatorially in n; bitmask/brute force is solely for small n.

**Exercise 19.** How many cases are in the 0..9 grid for n=1..6 across all k?

*Answer:* 3,820.

**Exercise 20.** Out of 3,820 cases, how often does greedy equal optimum?

*Answer:* 2,369; and 1,451 are suboptimal.

**Exercise 21.** How many cases with OPT>0 hit factor 2 tightly?

*Answer:* 477.

**Exercise 22.** How many cases have OPT=0 and how are they handled?

*Answer:* 847; verify greedy also gets 0 and **do not compute 0/0**.

**Exercise 23.** Knowing only `L≤OPT` and a solution of value A, what can be concluded when L>0?

*Answer:* `A/OPT≤A/L`, so A/L is an **upper bound on this instance's ratio**, not a theorem for other instances.

**Exercise 24.** When comparing A against an uncertified heuristic B, is `A/B` a ratio to OPT?

*Answer:* No; it is only a ratio relative to baseline B.

**Exercise 25.** How do “observed max=2” and “worst-case guarantee=2” differ?

*Answer:* The first comes from a test set; the second from a proof over all inputs satisfying the assumptions.

**Exercise 26.** Can a histogram or 1,000 runs prove a Monte Carlo algorithm never errs?

*Answer:* No. Low-probability errors may simply not occur in those runs.

**Exercise 27.** Does an expected runtime of O(n log n) mean every run takes ≤Cn log n?

*Answer:* No; it bounds the **expectation**, not individual runs.

**Exercise 28.** Why warm up Java benchmarks?

*Answer:* JIT compilation, GC, caches, and scheduling make early iterations behave differently from steady state.

**Exercise 29.** Is comparing two methods on the exact same random scenarios always invalid?

*Answer:* No; paired comparisons / common random numbers are valid when dependence is analyzed properly.

**Exercise 30.** In 1D k-center, how should `intMin−intMax` distance be computed?

*Answer:* Cast each operand to `long` before subtracting; absolute difference is 4,294,967,295.

**Exercise 31.** A study evaluates on easy data, tunes parameters on it, and reports “great test results”. What is wrong?

*Answer:* Selection bias / data leakage; separate tuning and independent test sets, and disclose scope.

**Exercise 32.** If a proof relies on a false assumption while benchmarks pass many cases, can the guarantee be claimed?

*Answer:* No. Fix the proof or narrow the input domain to match the valid assumptions.

## 19. Checklist for Reading and Writing Algorithm Reports

1. Identify whether the problem is **minimization** or **maximization** and specify valid solutions.
2. Clearly state **OPT**, whether an exact oracle exists or only lower/upper bounds.
3. Classify every claim: **proof**, **verified finite domain**, **benchmark**, **simulation**, **statistical estimate**.
4. When stating an approximation ratio, specify **α, universal quantification over inputs, and assumptions**.
5. If randomized, state what randomness the probability is over, and whether inputs are fixed or drawn from a distribution.
6. Never use `ALG/OPT` when OPT=0; handle degenerate cases separately.
7. Verify the triangle inequality when using metric k-center or other metric theorems.
8. Cross-check against a **structurally independent** oracle on small n.
9. Design counterexamples breaking heuristics/assumptions, not just favorable tests.
10. Record dataset, n/k ranges, seeds, JDK, machine specs, and measurement setup.
11. Distinguish **asymptotic complexity** from **measured runtime**.
12. If using statistics, report sample size, independence, confidence intervals, and sampling method.
13. Avoid cherry-picking, selection bias, data leakage, and extrapolating to unseen distributions.
14. Use proper numeric types; cast before subtracting, guard against overflow.
15. Explicitly separate what is **mathematically proved** from what is only **empirically tested**.

## Summary

A **mathematical guarantee** is a statement about **all inputs in a proven domain**, backed by explicit hypotheses and sound reasoning. An **empirical result** is an observation over a finite dataset and setup; it is invaluable for implementation choices, bug finding, and real-world performance evaluation, yet never turns into a theorem on its own.

In **metric k-center**, farthest-first selects k centers with `R_g≤2R^*` thanks to the triangle inequality and pigeonhole principle. The first-k heuristic can perform arbitrarily poorly, and on non-metric matrices even farthest-first can hit ratio 3, so **the triangle inequality cannot be dropped**. Exhaustive testing of 3,820 cases confirms zero 2-approx violations on the small grid; the 2-approx theorem is what guarantees it for every valid metric instance.

Trustworthy evaluation **combines mathematical proofs, exact oracles on small cases, adversarial tests, controlled benchmarks, and honest statistical reporting**—always stating the exact scope of each conclusion.
