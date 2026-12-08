# Evaluating Randomized or Approximate Solutions with Appropriate Criteria

An algorithm may run fast and frequently find good answers yet still lack sufficient evidence to be called reliable. For a **randomized algorithm** or **approximation algorithm**, output quality can vary with the random seed, input instance, time budget, and execution policy.

To evaluate properly, first specify **what the algorithm promises**, then choose matching metrics. Some tasks measure probability of an exact answer; some measure frequency of meeting a quality threshold; some are always exact with random runtime; others always return a feasible plan whose quality fluctuates across runs.

This lesson belongs to **Integrated Practice**, focusing on designing reproducible experiments, using oracles when the optimum is known, comparing quality and statistical uncertainty, handling unknown optima, and avoiding misleading conclusions from a single run.

The running example is **Max-Cut**: partitioning graph vertices into two sides to maximize the number of edges crossing between them. We implement a greedy algorithm with randomized traversal order, compute exact optima on small graphs, run 500 seeds, and report **threshold attainment rate, confidence intervals, mean quality, median, and worst observed result**. The Java 17+ program at the end prints reproducible sample results.

## 1. First Identify What Is Being Evaluated

There are at least four distinct questions:

1. **Feasibility:** does the result satisfy all problem constraints?
2. **Correctness:** if exact answers are required, does the algorithm return the exact answer?
3. **Quality:** if approximation is allowed, how close is the solution to the optimum or a reference baseline?
4. **Resources:** how much time, memory, trial count, or energy is needed to reach that quality?

Never collapse all four questions into a single number.

For example, an algorithm that answers right 99% of the time yet commits severe constraint violations the remaining 1% may be unacceptable for a payment system. A heuristic that always returns feasible plans yet sometimes trails the baseline by 30% must be evaluated on **objective quality**, not merely completion rate.

### Metric Selection Table

| Type of guarantee | Primary metric | Supporting metrics |
| --- | --- | --- |
| Exact answer with high probability | Success probability | Confidence interval, failure count |
| Always exact, random runtime | Runtime distribution | Median, p95, timeout rate |
| Approximate solution | Approximation ratio/gap | Feasibility, mean, median, quantiles |
| Heuristic without guarantee | Quality distribution | Worst observed, baseline, robustness |
| Multiple constraints | Feasibility rate | Violation magnitude per constraint |
| Anytime algorithm | Quality over time | Best-so-far curve, time-to-target |

## 2. Distinguishing Randomized, Monte Carlo, Las Vegas, and Approximation

These terms are related yet not synonymous.

**Randomized algorithm** uses randomness during execution. Randomness may affect output, runtime, or both.

**Monte Carlo algorithm** has bounded runtime by design yet may return an incorrect answer with small probability. Measure **probability of correctness** or probability of meeting the stated criterion.

**Las Vegas algorithm** always returns a valid exact answer per contract, while runtime is a random variable. Measure runtime distribution, step counts, and deadline-miss probability.

**Approximation algorithm** may return suboptimal results, yet targets an objective and usually carries a guarantee relative to the optimum. Measure **solution quality** and verify the guarantee.

**Randomized heuristic** can produce feasible solutions of varying quality. Using a random seed does not automatically grant an approximation guarantee.

An algorithm can be both randomized and approximate. For instance, a routing algorithm may always return a valid route whose length varies across seeds.

### Do Not Equate "Success" with "Optimal"

If an algorithm returns a valid path of length 120 when the optimal path has length 100, it **succeeded in feasibility** yet did not **achieve optimality**. If the allowed threshold is at most 1.25× optimum, it still meets the approximation criterion because 120≤125.

Always state explicitly what condition defines success.

## 3. Specifying the Objective and Optimization Direction

Before choosing metrics, write the objective clearly.

**Maximization:** larger is better, e.g., cut edges in Max-Cut, profit, or completed jobs.

**Minimization:** smaller is better, e.g., cost, time, or path length.

**Feasibility:** finding any plan satisfying all constraints; objective may be irrelevant.

**Multi-objective:** competing criteria such as runtime, cost, and memory usage.

Never flip objective direction arbitrarily when summarizing results. A value of 0.95 may be good as a quality ratio yet bad as an error rate.

### Log Both Objective and Constraints

For each run, record at least:

- Input instance or instance ID.
- Random seed and configuration.
- Objective result.
- Feasible/infeasible status.
- Violated constraints and violation magnitudes.
- Runtime and key resource usage.
- Algorithm version and execution environment.

If a result is infeasible, do not include it in approximation ratio averages as if it were valid. Report feasibility rate separately alongside the contract's handling of violations.

## 4. Approximation Ratio for Maximization

Suppose:

- **OPT** is the optimal value.
- **ALG** is the value returned by the algorithm.
- The maximization problem has non-negative values and ALG is feasible.

Then:

**quality = ALG / OPT**.

Typically:

**0≤quality≤1**.

Example:

~~~text
OPT = 100
ALG = 90
quality = 90/100 = 0.90
~~~

The solution achieves 90% of the optimum.

An algorithm has **approximation factor α≥1** for maximization if:

**ALG ≥ OPT/α**.

For example, α=2 means the solution is guaranteed to be at least half the optimum.

### Do Not Confuse Ratio with Relative Shortfall

With quality=0.90:

- Quality achieved: 90%.
- Relative shortfall vs. OPT: 10%.

The two figures are related yet carry different labels. Reports should label them accurately.

## 5. Approximation Ratio for Minimization

For minimization, ALG is typically no smaller than OPT. To normalize quality into `(0,1]`, use:

**quality = OPT / ALG**,

assuming ALG>0 and feasible.

Example:

~~~text
OPT = 100
ALG = 125
quality = 100/125 = 0.80
~~~

The solution costs 25% more than optimum, corresponding to quality ratio 0.80.

An algorithm has factor α for minimization if:

**ALG ≤ α·OPT**.

With α=1.25, the solution is no more than 1.25 times the optimum.

### When the Objective Can Be Zero or Negative

Ratios can be undefined or misleading when OPT=0, ALG=0, or values can be negative.

In those cases, use:

- Additive gap.
- Relative error normalized by a valid positive scale.
- Domain-specific metrics such as violation count, time, or absolute cost.

Do not add an arbitrary constant just to make the denominator positive if doing so distorts comparisons.

## 6. Additive Error and Multiplicative Error

Not every problem suits a ratio.

**Maximization, additive gap:**

**gap = OPT−ALG**.

**Minimization, additive gap:**

**gap = ALG−OPT**.

Smaller gap is better, reaching 0 at optimality.

**Relative error** typically divides the additive gap by a meaningful positive scale, often `|OPT|` when OPT≠0 and that normalization makes sense.

### When to Use Which

- Stable-scale objective with OPT far from 0: ratio is easy to interpret.
- Objective near 0 or possibly negative: additive gap is often clearer.
- System has fixed business thresholds: also report threshold attainment.
- Multiple quantities with different units: normalize each before combining, and explain the normalization.

Never average runtime (ms), cost (USD), and quality (ratio) directly into an undefined composite number.

## 7. Feasibility Is the First Gate

An approximate solution must still satisfy required constraints.

For example, in scheduling:

- A job cannot be assigned to two machines simultaneously.
- A machine cannot overlap two jobs if prohibited.
- Total load cannot exceed capacity.
- All mandatory jobs must be scheduled.

A result with a great objective value that violates a hard constraint **is not a feasible solution**.

### Report Feasibility Separately

If N runs produce V valid plans:

**feasibility rate = V/N**.

Only then evaluate objective/quality over feasible results, while explicitly reporting rejected runs. If production uses a fallback when the heuristic fails, evaluate the **combined policy including fallback**, not the heuristic in isolation.

### Soft Constraints and Penalties

If a constraint is soft, penalties can enter the objective, provided you state:

- Penalty magnitude.
- Why that magnitude reflects true cost.
- Trade-offs between objective and violation.
- Raw objective before penalties.

Do not arbitrarily inflate penalties just to make a plan look worse without justification.

## 8. Oracles and Ground Truth: How Do We Know OPT?

Computing exact ratios requires **OPT**. Several sources exist:

**Exact oracle:** solve exactly via brute force, dynamic programming, integer programming, or a trusted solver on small instances.

**Best-known solution:** use the best known solution, labeled explicitly as best-known rather than calling it optimal without proof.

**Lower/upper bound:** use mathematical bounds for one-sided certificates.

**Baseline:** use another algorithm for relative comparison. A baseline does not replace ground truth.

### Appropriate Instance Sizes

Exact oracles may be too slow for large instances. A sound workflow:

1. Generate diverse small instances.
2. Compute exact OPT.
3. Verify heuristic feasibility and ratios on the small set.
4. On large instances, use best-known solutions or bounds, stating certainty levels clearly.

Never extrapolate that results at n=10 automatically hold at n=10⁶.

## 9. When OPT Is Unknown: Using Bounds in the Right Direction

This is easy to misapply.

### Maximization

We know ALG≤OPT. Given an **upper bound UB≥OPT**:

**ALG/UB ≤ ALG/OPT**.

Thus `ALG/UB` is a **valid lower bound** on the true quality ratio. If UB is loose, this bound can be conservative.

### Minimization

We know OPT≤ALG. Given a **lower bound LB≤OPT**:

**LB/ALG ≤ OPT/ALG**.

Thus `LB/ALG` is a valid lower bound on the true quality ratio.

### Examples

Maximization:

~~~text
ALG = 80
OPT unknown
UB = 100

ALG/UB = 0.80
~~~

You can conclude true quality is **at least 0.80**, not equal to 0.80.

Minimization:

~~~text
ALG = 125
OPT unknown
LB = 100

LB/ALG = 0.80
~~~

True quality is **at least 0.80**.

### Bound Direction Is Critical

- Maximization needs UB to certify a lower bound on `ALG/OPT`.
- Minimization needs LB to certify a lower bound on `OPT/ALG`.

Using the wrong direction produces an unwarranted optimistic "quality score".

## 10. Randomness Produces a Distribution of Outcomes

On the exact same input, a randomized algorithm can produce different outputs due to:

- Random traversal order.
- Random initialization.
- Random sampling.
- Tie-breaking.
- Random restarts.
- Randomized data structures.
- Trial budgets or stopping rules.

Hence **a single run does not characterize the algorithm**.

An experiment typically fixes an input and runs multiple seeds:

~~~text
instance I
seed 1 -> quality q1
seed 2 -> quality q2
...
seed N -> quality qN
~~~

This yields a sample from the outcome distribution induced by the algorithm's randomness on instance I.

### Two Distinct Sources of Variance

**Across-seed variance:** same instance, different results.

**Across-instance variance:** easy and hard inputs can yield different results under the same algorithm.

To evaluate quality over an input class, sample **multiple instances**, not just multiple seeds on one instance.

## 11. Choosing Appropriate Descriptive Statistics

Given quality ratios q₁,...,qₙ, consider reporting:

**Mean:** average, reflecting expected quality yet sensitive to outliers.

**Median:** middle value, reflecting a typical run and less sensitive to outliers.

**Observed min/max:** best/worst in the sample; not a worst-case guarantee.

**Quantiles:** p10, p25, p75, p90 reveal distribution shape.

**Standard deviation:** dispersion around the mean.

**Success rate:** fraction meeting a predefined threshold.

**Runtime p50/p95:** typical runtime and tail behavior.

### Why Not Report Only the Best Run?

If you run 1,000 seeds and report only the best result, readers cannot tell:

- Whether a typical run is any good.
- How much time it took to reach that best.
- Whether the best result is reproducible.
- Whether production can actually afford 1,000 restarts.

If production truly performs 1,000 restarts and picks the best, evaluate the **1,000-restart policy** as a single experimental unit with that exact budget.

## 12. Defining the Success Threshold Before Running

An experiment might define:

**success = quality ≥ 0.90**.

Out of N runs, with S successes:

**p̂ = S/N**.

Example:

~~~text
N = 500
S = 362
p̂ = 362/500 = 0.724
~~~

That is, 72.4% of runs reach at least 90% of optimum.

The threshold must be fixed from requirements before inspecting results. Testing many thresholds and reporting only the flattering one introduces reporting bias.

### Meaningful Practical Thresholds

- SLA: finish within 2 seconds.
- Optimization: quality ≥ 0.95.
- Search: return valid solution in 99.9% of runs.
- Scheduling: zero hard violations and cost at most 1.1× baseline.

A threshold of 0.90 is neither good nor bad by default; its meaning depends on the problem.

## 13. Confidence Intervals for Success Probability

The proportion S/N is only a **point estimate**. With finite N, the true rate remains uncertain.

For Bernoulli trials assuming independence and constant success probability p, use the **Wilson score interval** instead of a simple Wald interval.

Let:

- p̂=S/N.
- z be the standard normal quantile, roughly 1.96 for 95%.
- N be trial count.

Denominator:

**den = 1 + z²/N**.

Center:

**center = (p̂ + z²/(2N))/den**.

Half-width:

**half = z·sqrt(p̂(1−p̂)/N + z²/(4N²))/den**.

Interval:

**[center−half, center+half]**.

Wilson behaves better than Wald when p̂ is near 0 or 1 and when trial counts are moderate.

### Interpretation

A 95% confidence interval is a property of the **interval-construction procedure over repeated experiments** under the statistical assumptions. It should not be interpreted as "the posterior probability that p lies in this fixed interval is 95%".

### Assumption Limits

Wilson cannot fix flawed sampling designs. If runs are strongly dependent, seeds are cherry-picked, or instances are biased, confidence intervals can mislead.

## 14. Confidence Intervals for Mean Quality

Given quality ratios qᵢ in `[0,1]`, compute:

**mean = Σqᵢ/N**.

Sample standard deviation:

**s = sqrt(Σ(qᵢ−mean)²/(N−1))**.

Standard error:

**SE = s/sqrt(N)**.

An approximate 95% confidence interval for sufficiently large samples:

**mean ± 1.96·SE**.

For small samples under appropriate assumptions, use the Student t critical value instead of 1.96. For heavily skewed or hierarchical designs, consider bootstrapping at the appropriate sampling unit.

### Mean Is Not Median

If 95% of outcomes are great yet 5% fail badly, the mean can drop noticeably. Conversely, the median can hide serious tail failures. Report quantiles and failure rates alongside means whenever tail risk matters.

## 15. Estimating Required Sample Size

For independent random variables X in `[0,1]`, **Hoeffding's inequality** gives:

**Pr(|mean−E[X]|≥ε) ≤ 2·exp(−2Nε²)**.

To bound error at ε with failure probability at most δ, choose:

**N ≥ ln(2/δ)/(2ε²)**.

Example:

- ε=0.05.
- δ=0.05.
- ln(2/0.05)=ln(40).

Hence:

**N ≥ ln(40)/(2×0.05²) ≈ 737.78**,

requiring at least **738 runs** under this conservative bound.

### Do Not Apply Formulas Mechanically

- The bound assumes independent samples.
- X must be bounded in `[0,1]`.
- This bounds error on the mean, not median or p95.
- N grows as ε shrinks or confidence increases.
- With multiple instances and multiple seeds, clarify the sampling unit and which variance component is being estimated.

Wilson intervals are usually tighter for Bernoulli probabilities; Hoeffding is a general bound for bounded variables.

## 16. Single-Instance vs. Multi-Instance Evaluation

An algorithm may excel on one graph yet perform poorly on sparse graphs, community-structured graphs, or skewed inputs.

A solid benchmark groups inputs meaningfully:

- Small, medium, and large sizes.
- Sparse and dense structures.
- Random and structured graphs.
- Edge cases, duplicates, outliers.
- Real-world and synthetic instances.
- Easy, medium, and hard tiers by predefined criteria.

### Two Reporting Levels

**Per-instance:** mean/median quality, success rate, runtime, and cross-seed variability.

**Across-instances:** distribution across instances; report median of per-instance means, worst group, or macro-average.

Never let one instance with millions of runs outweigh 100 instances run once each if instances are meant to carry equal weight.

### Separate Tuning and Test Sets

If a benchmark was used to tune parameters, it becomes tuning data. Keep a held-out test set for final evaluation, analogous to train/validation/test splits in machine learning.

## 17. Fair Comparison Between Two Algorithms

When comparing A and B:

1. Use the same instance set.
2. Match time budgets or objective evaluation counts.
3. Fix hardware, runtime, compiler/JDK, and background load.
4. Record seeds and configurations.
5. Measure identical metrics.
6. Report both quality and runtime.

### Paired Comparison Design

On each instance i, compute:

**dᵢ = quality(A,i)−quality(B,i)**.

When matching seeds makes sense, share seeds or random streams to reduce comparison noise. When algorithms consume random numbers differently, sharing a seed does not guarantee aligned execution paths; document how pairing is performed.

Report mean/median of dᵢ and a confidence interval for the difference.

### Statistical Tests

- Paired t-test can fit near-normal differences under required assumptions.
- Wilcoxon signed-rank or permutation tests may suit other distributions better.
- With multiple algorithms/metrics, account for multiple comparisons.
- Report **effect size and confidence intervals**, not p-values alone.

A tiny difference can achieve a small p-value at huge N without practical significance.

## 18. Baselines and Ablations

Compare new algorithms against meaningful baselines:

- Simple random solution.
- Deterministic greedy.
- Established standard heuristic.
- Best-known or exact solver on small instances.
- Previous version prior to adding a new component.

**Ablation** disables components one by one to isolate what actually helps. For example, compare randomized greedy against fixed-order greedy to see how much random vertex ordering contributes.

### Avoid Weak Strawman Baselines

If a baseline is untuned or given a smaller budget, "beating the baseline" means little. Use well-tuned baselines with equal budgets.

## 19. Best-of-k Restarts Is a Different Algorithm to Evaluate

Suppose each run yields quality q and we run k times, keeping the best result.

**Qₖ=max(q₁,...,qₖ)** for maximization.

As k grows, best-of-k never worsens, yet runtime and resources grow too.

Distinguish:

- Mean quality of **a single run**.
- Best quality across **k runs**.
- Time required for **k runs**.
- Probability of reaching a threshold within k runs.

If an independent run reaches the threshold with probability p, at least one of k runs reaches it with probability:

**1−(1−p)ᵏ**.

This formula assumes independent runs with identical p. Shared seeds or state can break independence.

### Compare Under Equal Budgets

If A gets 100 restarts while B gets 1, you cannot conclude A's underlying algorithm is superior without accounting for cost. Compare both under the same deadline or evaluation budget.

## 20. Running Example: Max-Cut

Given an undirected graph G=(V,E). Each vertex is assigned to one of two sides S and V\\S.

An edge (u,v) belongs to the cut if its endpoints lie on opposite sides.

Goal:

**Maximize cut(S) = number of edges with endpoints on opposite sides.**

On a small graph, all partitions can be enumerated to find **OPT**. With n vertices there are 2ⁿ assignments; since flipping both sides leaves the cut unchanged, we can fix vertex 0 to `false` and enumerate only:

**2⁽ⁿ⁻¹⁾** partitions.

Program example:

- 10 vertices.
- 22 edges.
- Only 2⁹=512 partitions to check.
- Exact optimum computed as **16**.

This is the ground truth for the sample instance, not a claim about all 10-vertex graphs.

## 21. Randomized Greedy Max-Cut

Algorithm:

1. Generate a random permutation of vertices.
2. Process vertices in that order.
3. For the current vertex, count edges to already-assigned `false` vertices and to already-assigned `true` vertices.
4. Pick the side that cuts more edges to previously assigned neighbors.
5. On a tie, flip a fair coin.
6. After assigning all vertices, compute the cut.

Randomness comes from **traversal order** and **tie-breaking**. The same graph can yield different cuts across seeds.

### A Crucial Detail

When placing vertex v, the algorithm considers only edges to already-assigned vertices. Edges to unassigned vertices will be decided later when the other endpoint is processed.

Each edge is decided exactly once: when its second endpoint is assigned a side.

## 22. Greedy's 1/2 Guarantee and the Role of Randomness

Let A be edges from the current vertex to `false` neighbors, and B be edges to `true` neighbors.

- Placing v on `true` cuts A edges.
- Placing v on `false` cuts B edges.

Greedy picks the side cutting more edges, so newly cut edges are **at least max(A,B)≥(A+B)/2**.

Each graph edge is counted once when its second endpoint is placed. Summing over all vertices:

**greedy cut ≥ |E|/2**.

Since optimal cut cannot exceed |E|:

**ALG/OPT ≥ 1/2**.

This is a guarantee of this specific algorithm regardless of random order. Randomness can improve empirical results yet is not needed for the 1/2 guarantee.

### Guarantee Does Not Equal Observed Sample Result

One run achieving 15/16≈0.938 does not prove the algorithm always reaches 0.938. The theoretical guarantee here is **at least 0.5** for every valid input graph; 0.938 is merely an empirical average on one specific graph.

## 23. Exact Oracle and Single-Run Evaluation

To evaluate on the sample graph:

**Step 1:** compute OPT via exact enumeration.

**Step 2:** run randomized greedy with a deterministic seed.

**Step 3:** compute ALG by counting cross-partition edges.

**Step 4:** validate the partition and compute quality=ALG/OPT.

**Step 5:** repeat across many seeds.

Because every Max-Cut assignment is a two-way partition, all assignments are feasible when there are no extra constraints. If a real problem adds side-size limits, vertex costs, or extra constraints, validate them explicitly; do not apply unconstrained Max-Cut metrics directly.

### Exact Oracles Fit Only Small Inputs

Exact enumeration takes **O(2⁽ⁿ⁻¹⁾·m)** where m=|E|. This is solely a test oracle for small graphs, not a production algorithm for large graphs.

## 24. Reporting 500 Runs on the Sample Graph

The program uses:

- 10 vertices, 22 edges.
- OPT=16.
- 500 consecutive seeds starting at 20261110.
- Success threshold: quality≥0.90.
- One randomized greedy run per seed.

Sample results:

| Metric | Result |
| --- | ---: |
| Mean cut | 15.050 |
| Mean quality ratio | 0.941 |
| Median quality ratio | 0.938 |
| Successes ≥0.90 | 362/500 = 0.724 |
| 95% Wilson CI for success rate | [0.683, 0.761] |
| Approx 95% CI for mean quality | [0.936, 0.946] |
| Observed best cut | 16 |
| Observed worst cut | 12 |
| Every run ≥ ceil(22/2) | Yes |

### Interpretation

On **this instance**, average quality across 500 runs is roughly 94.1% of optimum. 72.4% of runs reach the 90% threshold; the Wilson interval captures sampling uncertainty of the success rate across sampled seeds.

All 500 runs cut at least 11 edges, matching the 1/2 guarantee. The worst observed run is 12; this **does not prove the global worst case is 12**.

The mean CI uses normal approximation on 500 runs. Other distributions or experimental designs may call for a different CI method.

## 25. Standalone Java 17+: Measuring Randomized Max-Cut Quality

The program contains:

- **buildAdjacency:** builds adjacency lists and validates the graph.
- **randomizedGreedyCut:** creates a partition in random vertex order.
- **cutValue:** counts cut edges.
- **exactMaxCut:** brute-force oracle for n≤25.
- **wilsonInterval:** 95% confidence interval for success rate.
- **main:** runs 500 seeds, computes quality statistics, and prints results.

Edges are undirected without self-loops. If the edge list repeats a vertex pair, each record counts as a parallel edge; the sample instance has no duplicate edges.

**Filename: RandomizedApproximationEvaluationDemo.java**

~~~java
import java.util.Arrays;
import java.util.Locale;
import java.util.Objects;
import java.util.Random;

public class RandomizedApproximationEvaluationDemo {

    static int[][] buildAdjacency(int n, int[][] edges) {
        if (n < 1) {
            throw new IllegalArgumentException(
                    "The graph must have at least one vertex");
        }

        Objects.requireNonNull(edges, "edges");
        int[] degree = new int[n];

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException(
                        "Each edge must contain two endpoints");
            }

            int u = edge[0];
            int v = edge[1];

            if (u < 0 || u >= n || v < 0 || v >= n) {
                throw new IllegalArgumentException(
                        "Edge endpoint is outside the graph");
            }

            if (u == v) {
                throw new IllegalArgumentException(
                        "Self-loops are not supported");
            }

            degree[u]++;
            degree[v]++;
        }

        int[][] adjacency = new int[n][];
        for (int v = 0; v < n; v++) {
            adjacency[v] = new int[degree[v]];
        }

        int[] next = new int[n];

        for (int[] edge : edges) {
            int u = edge[0];
            int v = edge[1];

            adjacency[u][next[u]++] = v;
            adjacency[v][next[v]++] = u;
        }

        return adjacency;
    }

    static long cutValue(int[][] edges, boolean[] side) {
        Objects.requireNonNull(edges, "edges");
        Objects.requireNonNull(side, "side");

        long cut = 0L;

        for (int[] edge : edges) {
            if (side[edge[0]] != side[edge[1]]) {
                cut++;
            }
        }

        return cut;
    }

    // Randomized order and random tie-breaking.
    static boolean[] randomizedGreedyCut(
            int[][] adjacency, Random random) {
        Objects.requireNonNull(adjacency, "adjacency");
        Objects.requireNonNull(random, "random");

        int n = adjacency.length;
        int[] order = new int[n];

        for (int i = 0; i < n; i++) {
            order[i] = i;
        }

        // Fisher-Yates shuffle.
        for (int i = n - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            int temp = order[i];
            order[i] = order[j];
            order[j] = temp;
        }

        boolean[] side = new boolean[n];
        boolean[] assigned = new boolean[n];

        for (int vertex : order) {
            int toFalse = 0;
            int toTrue = 0;

            for (int neighbor : adjacency[vertex]) {
                if (!assigned[neighbor]) {
                    continue;
                }

                if (side[neighbor]) {
                    toTrue++;
                } else {
                    toFalse++;
                }
            }

            // Putting this vertex on true cuts edges to
            // previously assigned false vertices.
            // Putting it on false cuts edges to true vertices.
            if (toFalse > toTrue) {
                side[vertex] = true;
            } else if (toTrue > toFalse) {
                side[vertex] = false;
            } else {
                side[vertex] = random.nextBoolean();
            }

            assigned[vertex] = true;
        }

        return side;
    }

    // Exact oracle for small graphs only.
    // Complementing every side leaves the cut unchanged,
    // so vertex 0 can be fixed to false.
    static long exactMaxCut(int n, int[][] edges) {
        if (n < 1 || n > 25) {
            throw new IllegalArgumentException(
                    "Exact enumeration supports 1 <= n <= 25");
        }

        boolean[] side = new boolean[n];
        long best = 0L;
        long limit = 1L << (n - 1);

        for (long mask = 0L; mask < limit; mask++) {
            side[0] = false;

            for (int vertex = 1; vertex < n; vertex++) {
                side[vertex] =
                        (mask & (1L << (vertex - 1))) != 0L;
            }

            best = Math.max(best, cutValue(edges, side));
        }

        return best;
    }

    // Returns [lower, upper] Wilson score interval.
    static double[] wilsonInterval(
            int successes, int trials) {
        if (trials <= 0 || successes < 0
                || successes > trials) {
            throw new IllegalArgumentException(
                    "Invalid binomial sample");
        }

        double z = 1.96;
        double p = (double) successes / trials;
        double z2 = z * z;
        double denominator = 1.0 + z2 / trials;

        double center =
                (p + z2 / (2.0 * trials)) / denominator;

        double half =
                z * Math.sqrt(
                        p * (1.0 - p) / trials
                        + z2 / (4.0 * trials * trials))
                / denominator;

        return new double[] {
                center - half,
                center + half
        };
    }

    public static void main(String[] args) {
        int n = 10;

        int[][] edges = {
                {0,1}, {0,2}, {0,3},
                {1,2}, {1,4}, {1,5},
                {2,3}, {2,5}, {2,6},
                {3,6}, {3,7},
                {4,5}, {4,8},
                {5,6}, {5,8}, {5,9},
                {6,7}, {6,9},
                {7,9}, {8,9},
                {4,7}, {1,9}
        };

        int[][] adjacency = buildAdjacency(n, edges);
        long optimum = exactMaxCut(n, edges);

        if (optimum <= 0L) {
            throw new IllegalArgumentException(
                    "Quality ratio requires a positive optimum");
        }

        int trials = 500;
        double threshold = 0.90;

        long totalCut = 0L;
        long bestCut = Long.MIN_VALUE;
        long worstCut = Long.MAX_VALUE;
        int successes = 0;
        boolean guaranteeHolds = true;

        double meanQuality = 0.0;
        double m2 = 0.0;
        double[] qualities = new double[trials];

        for (int trial = 0; trial < trials; trial++) {
            long seed = 20261110L + trial;
            Random random = new Random(seed);

            boolean[] side =
                    randomizedGreedyCut(adjacency, random);

            long value = cutValue(edges, side);
            double quality = value / (double) optimum;

            qualities[trial] = quality;
            totalCut += value;
            bestCut = Math.max(bestCut, value);
            worstCut = Math.min(worstCut, value);

            if (quality >= threshold) {
                successes++;
            }

            // This greedy construction guarantees cut >= |E|/2.
            if (2L * value < edges.length) {
                guaranteeHolds = false;
            }

            // Welford's online mean and sum of squares.
            double delta = quality - meanQuality;
            meanQuality += delta / (trial + 1);
            double deltaAfter = quality - meanQuality;
            m2 += delta * deltaAfter;
        }

        Arrays.sort(qualities);

        double medianQuality =
                (qualities[trials / 2 - 1]
                + qualities[trials / 2]) / 2.0;

        double successRate =
                (double) successes / trials;

        double[] wilson =
                wilsonInterval(successes, trials);

        double sampleVariance = m2 / (trials - 1);
        double standardError =
                Math.sqrt(sampleVariance / trials);

        // Large-sample normal approximation.
        double meanMargin = 1.96 * standardError;

        System.out.println("Vertices: " + n);
        System.out.println("Edges: " + edges.length);
        System.out.println("Exact optimum: " + optimum);
        System.out.println("Randomized trials: " + trials);

        System.out.printf(
                Locale.ROOT, "Mean cut: %.3f%n",
                (double) totalCut / trials);

        System.out.printf(
                Locale.ROOT, "Mean quality ratio: %.3f%n",
                meanQuality);

        System.out.printf(
                Locale.ROOT, "Median quality ratio: %.3f%n",
                medianQuality);

        System.out.printf(
                Locale.ROOT,
                "Success threshold (>=0.900): %d/%d = %.3f%n",
                successes, trials, successRate);

        System.out.printf(
                Locale.ROOT, "95%% Wilson CI: [%.3f, %.3f]%n",
                wilson[0], wilson[1]);

        System.out.printf(
                Locale.ROOT,
                "95%% mean CI (normal approx): [%.3f, %.3f]%n",
                meanQuality - meanMargin,
                meanQuality + meanMargin);

        System.out.println(
                "Best/worst cut: " + bestCut + " / " + worstCut);

        System.out.println(
                "Guarantee every run >= ceil(m/2): "
                + guaranteeHolds);
    }
}
~~~

Compile and run with **JDK 17 or higher**:

~~~bash
javac -encoding UTF-8 RandomizedApproximationEvaluationDemo.java
java RandomizedApproximationEvaluationDemo
~~~

**Sample output:**

~~~text
Vertices: 10
Edges: 22
Exact optimum: 16
Randomized trials: 500
Mean cut: 15.050
Mean quality ratio: 0.941
Median quality ratio: 0.938
Success threshold (>=0.900): 362/500 = 0.724
95% Wilson CI: [0.683, 0.761]
95% mean CI (normal approx): [0.936, 0.946]
Best/worst cut: 16 / 12
Guarantee every run >= ceil(m/2): true
~~~

### What the Program Demonstrates

- The exact oracle establishes optimum=16 for the sample graph.
- Each run uses an explicit seed and is reproducible.
- Every produced cut is a valid partition.
- Greedy achieves at least half the edges on every valid graph.
- Descriptive statistics and confidence intervals are computed over 500 runs.
- The program does not present the best run as representative of a typical run.

**Limitations:** the exact oracle applies only to small graphs; statistical results represent only the chosen graph and the program's seeding scheme. The code is provided as a standalone Java 17+ program; compile it in a JDK environment to verify actual runtime execution.

## 26. Reading Results Without Overclaiming

Mean quality 0.941 means **averaged over 500 runs on this instance**, the ratio is roughly 94.1%.

Median 0.938 means at least half the sample has quality no lower than roughly 0.938 and at least half no higher (depending on even-sample median convention).

Success rate 0.724 is the fraction of runs meeting threshold 0.90. Wilson CI `[0.683,0.761]` reflects sampling uncertainty for the success probability under a Bernoulli model.

The mean interval `[0.936,0.946]` uses normal approximation over the 500-run sample. It is not a guarantee that every new input will have its mean inside that interval.

### Three Distinct Statements

- **Guarantee:** the algorithm always cuts at least half of the edges.
- **Observation:** across 500 runs, the worst observed achieved 12/16=0.75.
- **Estimate:** mean quality on this instance is roughly 0.941.

Never substitute the second or third statement for the first.

## 27. Runtime, Memory, and Quality Over Time

A higher-quality heuristic may consume more time. Therefore report:

- Median and p95 runtime.
- Peak memory.
- Number of objective evaluations.
- Number of restarts.
- Quality at time milestones.
- Time-to-target: time required to hit a quality threshold.

### Java Benchmarking

When measuring Java runtime:

1. Separate compilation/JVM startup time from algorithm time when targeting steady-state runtime.
2. Run warm-up so the JVM JIT can optimize hot paths.
3. Use **`System.nanoTime()`** for elapsed intervals.
4. Do not mix logging/console I/O into timed sections unless it is production cost.
5. Repeat many times and report median, p95, and environment details.
6. Keep heap limits, CPU, and system load uniform across comparisons.

Serious microbenchmarks should use JMH; do not draw conclusions from a single `System.currentTimeMillis` call.

### Anytime Algorithms

If an algorithm improves its solution over time, plot:

**best quality so far vs. elapsed time**.

One algorithm may start slow yet reach high quality in 10 seconds; another may reach good quality in 100 ms. The application deadline dictates the choice.

## 28. Common Evaluation Mistakes

1. **Running only one seed:** fails to measure variability.
2. **Reporting only the best run:** hides typical quality and restart cost.
3. **Leaving "success" undefined:** readers do not know what condition was met.
4. **Calling best-known OPT:** overclaims without an optimality proof.
5. **Flipping ratio direction:** maximization and minimization use reciprocal formulas.
6. **Using ratios when OPT=0:** division by zero / undefined.
7. **Evaluating objective while ignoring feasibility:** constraint-violating solutions get scored.
8. **Reporting only the mean:** outliers and tail failures are masked.
9. **Reporting only the median:** severe tail failures vanish.
10. **Omitting confidence intervals:** sample rates appear exact.
11. **Using Wald intervals blindly near p=0 or 1:** poor coverage.
12. **Picking sample size arbitrarily:** ignores target precision.
13. **Treating 500 seeds on one instance as 500 independent instances:** conflates two variance sources.
14. **Tuning on the test set:** biases evaluation optimistically.
15. **Comparing unequal budgets:** algorithms granted more restarts gain an unfair edge.
16. **Comparing A/B on different inputs:** differences may reflect data rather than algorithm.
17. **Reporting p-values alone:** omits effect size and practical meaning.
18. **Testing many metrics and cherry-picking the prettiest:** multiple comparisons and selective reporting.
19. **Not saving seeds:** makes bugs and results irreproducible.
20. **Using the same seed without documenting pairing:** assumes paired correlation when random streams diverge.
21. **Not tracking code/config versions:** results become untraceable.
22. **Timing console output:** distorts benchmarks.
23. **Skipping JVM warm-up:** Java timings fluctuate wildly.
24. **Single-run timings:** misses p95 and tail latency.
25. **Unweighted averaging across disparate instances:** can skew interpretation.
26. **Letting large instances dominate tiny ones:** misweights per-instance importance.
27. **Using bounds in the wrong direction:** produces over-optimistic quality lower bounds.
28. **Treating empirical worst as theoretical worst-case:** finite samples cannot prove worst-case bounds.
29. **Confusing expectation guarantees with per-run guarantees:** different probabilistic statements.
30. **Confusing `E[ALG]/OPT` with `E[OPT/ALG]` in minimization:** expectation does not commute with division.
31. **Not separating timeouts from quality failures:** conflates two distinct failure modes.
32. **Excluding fallback from production policy evaluation:** evaluation diverges from real systems.
33. **Arbitrary penalties:** distorts the real objective.
34. **Deduplicating inputs before measuring:** can alter the problem itself.
35. **Testing only random instances:** misses structural worst cases.
36. **Skipping skewed inputs:** evaluation fails to reflect production.
37. **Treating confidence intervals as deterministic guarantees:** misunderstands statistics.
38. **Using consecutive seeds while assuming strict independence:** inspect PRNG and sampling design.
39. **Ignoring PRNG/JDK version:** reproducibility can shift if RNG algorithms change.
40. **Not reporting trial counts and stopping rules:** hides the actual budget.

## 29. Self-Test Exercises with Answers

**Q1.** An algorithm that is always exact while runtime varies by seed belongs to which class?  
**Answer:** Las Vegas is the classic model.

**Q2.** An algorithm running in fixed bounded time with some probability of wrong output is what?  
**Answer:** Monte Carlo.

**Q3.** Maximization with OPT=100, ALG=90, quality ratio?  
**Answer:** 0.90.

**Q4.** Minimization with OPT=100, ALG=125, quality ratio?  
**Answer:** 0.80.

**Q5.** What does approximation factor α=2 for maximization guarantee?  
**Answer:** `ALG >= OPT/2`.

**Q6.** What does approximation factor α=1.5 for minimization guarantee?  
**Answer:** `ALG <= 1.5 * OPT`.

**Q7.** Is a solution with great objective yet violating a hard constraint feasible?  
**Answer:** No.

**Q8.** 362 successes out of 500 runs gives what p̂?  
**Answer:** 0.724.

**Q9.** What does the Wilson interval estimate?  
**Answer:** A confidence interval for the success probability of Bernoulli trials.

**Q10.** Why not rely solely on the mean?  
**Answer:** Mean can mask outliers and tail failures; also report median/quantiles.

**Q11.** For quality in `[0,1]`, how many samples does Hoeffding's basic bound require for ε=0.05, δ=0.05?  
**Answer:** At least 738.

**Q12.** What variance do 500 seeds on one graph measure?  
**Answer:** Primarily variance due to algorithmic randomness on that specific instance.

**Q13.** What more is needed to generalize across an input population?  
**Answer:** Multiple properly sampled instances.

**Q14.** When maximization OPT is unknown, which bound certifies a quality lower bound?  
**Answer:** An upper bound `UB >= OPT`, using `ALG/UB`.

**Q15.** When minimization OPT is unknown, which bound certifies a quality lower bound?  
**Answer:** A lower bound `LB <= OPT`, using `LB/ALG`.

**Q16.** Why pair A and B on the same instances?  
**Answer:** Reduces noise from varying difficulty across inputs.

**Q17.** Is it fair to compare best-of-100 of A against a single run of B?  
**Answer:** No, budgets differ; compare equal policies/budgets.

**Q18.** In Max-Cut, when is an edge counted in the cut?  
**Answer:** When its two endpoints lie on opposite sides.

**Q19.** How many partitions must exact Max-Cut check for 10 vertices with vertex 0 fixed?  
**Answer:** 2⁹=512.

**Q20.** In the example, how many edges does greedy Max-Cut guarantee at minimum?  
**Answer:** At least `|E|/2`, rounded up because cut size is an integer.

**Q21.** OPT=16, ALG=12, quality?  
**Answer:** 0.75.

**Q22.** Does 72.4% success on one instance prove 72.4% on all graphs?  
**Answer:** No.

**Q23.** Is a 95% confidence interval a guarantee for every new input?  
**Answer:** No.

**Q24.** Why use `System.nanoTime()` instead of `currentTimeMillis()` when benchmarking elapsed time?  
**Answer:** `nanoTime` is designed for monotonic elapsed-time measurement.

**Q25.** If a quality threshold is chosen after inspecting 100 candidate thresholds, what is the risk?  
**Answer:** Selective reporting / multiple comparisons bias.

**Q26.** If a policy runs 10 restarts and picks the best, what should the unit of evaluation be?  
**Answer:** The entire 10-restart policy with its corresponding time budget.

## 30. Checklist for Designing an Evaluation Report

1. Stated clearly whether the problem is maximization, minimization, or feasibility?
2. Defined the objective and units?
3. Separated hard constraints from soft constraints?
4. Separated feasibility from solution quality?
5. Identified whether the algorithm is Monte Carlo, Las Vegas, or heuristic approximation?
6. Distinguished theoretical guarantees from empirical observations?
7. Specified whether OPT comes from an exact oracle or best-known/bounds?
8. If using bounds, verified the bound direction for maximization vs. minimization?
9. Checked whether ratios stay valid when OPT can be 0 or negative?
10. Fixed the success threshold before running the experiment?
11. Executed multiple seeds on the same instance?
12. Sampled multiple instances when generalizing?
13. Recorded seeds, instance IDs, configs, code version, and runtime environment?
14. Reported mean, median, and relevant quantiles?
15. Reported feasibility rate and success rate?
16. Computed appropriate confidence intervals?
17. Verified sample size matches desired precision?
18. Separated cross-seed variance from cross-instance variance?
19. Used strong baselines under equal budgets?
20. Considered paired comparisons, effect size, and multiple comparisons?
21. Measured median/p95 runtime and memory?
22. Separated compile, warm-up, I/O, and algorithm runtime?
23. When using restarts, accounted for the full restart policy budget?
24. Tested structural worst cases and skewed distributions?
25. Verified outputs with an exact/brute-force oracle on small instances?
26. Avoided treating best observed as a worst-case guarantee?
27. Distinguished expected guarantees from per-run guarantees?
28. Documented statistical limits and assumptions?
29. Can another engineer reproduce the experiment from the report?
30. Do conclusions stay strictly within the measured data scope?

**Conclusion:** Evaluating a randomized or approximate solution requires combining **feasibility, quality ratios or additive gaps, outcome distributions, threshold attainment probabilities, statistical uncertainty, and resource costs**. Exact oracles are invaluable on small inputs; on large inputs, use properly labeled bounds and best-known references. Multiple seeds reveal randomness variance, while multiple instances reveal generalization. A strong report always separates **theoretical guarantees, empirical observations, and statistical estimates**, letting readers see exactly how well the algorithm performs and under what conditions.
