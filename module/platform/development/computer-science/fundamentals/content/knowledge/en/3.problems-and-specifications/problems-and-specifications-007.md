# Exact Solutions, Approximate Solutions, and Probabilistic Results

> **Chapter:** Problems and Specifications  
> **Scope:** COMPUTER_SCIENCE_FUNDAMENTALS — computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting to how programs operate on operating systems, networks, databases, and real-world problems.

A solution "producing a result" is not enough to conclude it is **correct**. When finding a path, the result may be a valid path yet not the shortest. When computing a continuous quantity, a computer may return an approximate value due to representation limits. When sampling data, a conclusion may hold with high probability yet not with certainty on every run. Those three situations carry different **types of quality guarantees**.

This lesson distinguishes **exact solutions**, **approximate solutions**, and **probabilistic results**; presents how to express guarantees with logic and mathematics; and applies them to algorithms, data structures, statistics, and real systems. A key insight: **"exact/approximate"** describes result quality, whereas **"probabilistic"** usually describes how results are produced or the confidence level of the guarantee. Those properties can appear together in the same algorithm.

## 1. Learning Objectives

After this lesson, learners can:

1. Specify a problem via inputs, outputs, preconditions, feasibility constraints, and quality criteria; distinguish **feasible** from **optimal**.
2. State absolute correctness guarantees, additive/relative error guarantees, approximation ratios, and failure probabilities.
3. Explain why an exact algorithm may still be impractical at large data scale, and when to consider approximation.
4. Distinguish **Las Vegas** and **Monte Carlo** randomized algorithms, one-sided error, and two-sided error.
5. Read and apply statements such as "probability at least 95% that error does not exceed 0.1", along with required assumptions.
6. Design experiments and checks to evaluate solutions without mistaking empirical results for proofs.

## 2. Specifying the Problem Before Choosing a Solution Type

### 2.1. Inputs, Outputs, and Correctness Conditions

Consider an optimization problem: input is object x in valid domain D; each x defines feasible solution set S(x) and cost function c(x, s). For a **minimization** problem, the optimal value is:

\[
\operatorname{OPT}(x)=\min_{s\in S(x)} c(x,s).
\]

A solution can be evaluated on at least two levels:

- **Feasible:** s belongs to S(x), meaning it satisfies all mandatory constraints.
- **Optimal:** s is feasible and c(x, s) = OPT(x).

For instance, in shortest-path search, a sequence of edges from A to B may be a **valid** path yet not the **shortest** path. Guaranteeing an algorithm always returns a valid path is a different commitment from guaranteeing it always returns an optimal path.

Not every problem is optimization: decision problems may require only **yes/no**, enumeration problems ask for matching objects, and estimation problems predict an unknown value. When there is no objective function, define correctness criteria per the corresponding problem type.

### 2.2. Minimal Specification

Before writing an algorithm, answer:

| Component | Question | Example: choosing sensor placement points |
| --- | --- | --- |
| Input domain | Which data is accepted? | Set of candidate sites and set of areas to monitor |
| Output | What must the algorithm return? | Selected set of sites |
| Hard constraints | What must never be violated? | Every area must be covered |
| Objective | What does "better" mean? | Fewer devices is better |
| Resources | How much time and memory exist? | Respond within one second |
| Quality | Is optimality required or is deviation acceptable? | Cost at most twice optimal |
| Risk | What if the result falls short? | Failure may miss an important area |
| Probability | Is randomized risk acceptable? | Probability of exceeding error below 1% |

Without separating **hard conditions** from **trade-off objectives**, an approximate algorithm is easily misunderstood as being allowed to return invalid answers. In many combinatorial approximation problems, outputs **must still be strictly feasible**; only quality relative to optimal is allowed to deviate.

### 2.3. Stating with Quantifiers

Let A be a deterministic algorithm and F be the set of correct outputs for an input:

- **Strictly exact:** for all valid inputs x, A(x) belongs to F(x).
- **Strictly optimal:** for all x, A(x) is feasible and c(x, A(x)) = OPT(x).
- **Bounded approximation:** for all x, A(x) is feasible and satisfies a defined quality inequality.
- **Probabilistic guarantee:** for all valid x, the probability over the algorithm's randomness that the output meets the criterion is at least 1 − δ.

The word "**all**" is crucial: an algorithm performing well on a few examples has no guarantee for all valid cases. Conversely, a probabilistic statement must always identify **which source of randomness** the probability is over, which inputs it applies to, and what error is being measured.

## 3. Three Types of Guarantees: Relationships and Differences

| Result type | Typical guarantee | Uses randomness? | Example |
| --- | --- | --- | --- |
| Exact, deterministic | Every valid input always receives correct/optimal result | Not required | Exhaustive search; Dijkstra with non-negative weights |
| Approximate, deterministic | Always feasible and deviation stays within a proven bound | Not required | Factor-2 vertex cover algorithm |
| Exact, randomized | Answer is always right, though runtime/step count may vary randomly | Yes | Randomized-pivot Quicksort, always sorts correctly |
| Probabilistic result | Can err, with error probability bounded under clear assumptions | Usually yes | Monte Carlo primality test |
| Sample estimation | Approximate value with specified confidence level | Yes or relies on random data | Estimating π by sampling |

Two axes to distinguish:

1. **Accuracy level:** returns exact answer, feasible non-optimal solution, or estimated value with error.
2. **Mechanism and reliability:** deterministic or randomized algorithm; guaranteed right on every run or only with a quantified probability.

An algorithm can be **both approximate and randomized**. For instance, each sampling run returns a different estimate and we prove that with probability at least 99%, absolute error stays below a threshold. Likewise, a randomized algorithm can yield **exact answers on every run**, varying only in runtime.

**Do not mix up sources of uncertainty:** noisy measurement data, network failures, and internal algorithm randomness are three distinct phenomena. They can affect the same result yet must be specified and verified separately.

## 4. Exact Solutions: Guarantees and Costs

### 4.1. What Does Completely Exact Mean?

For decision problems, an exact algorithm returns the right answer for every input in the defined domain. For optimization problems, an exact algorithm must find an optimal solution when solutions exist, or accurately report when none exist. Exactness is always tied to the **specification**: you cannot call something "exact" without stating inputs, validity rules, optimality criteria, and the no-solution case.

Exact algorithms can be very fast. For example, **BFS** finds shortest-hop paths in unweighted graphs; **Dijkstra** finds shortest paths when edge weights are non-negative, when implemented properly. However, for certain combinatorial optimization problems, all known general exact methods can require runtime that grows very rapidly.

### 4.2. Running Example: Minimum Vertex Cover

Given a **simple undirected graph** with n vertices numbered 0 to n−1 and edge list E. A vertex subset C is a **vertex cover** if for every edge (u, v), at least one of u or v belongs to C. The goal is to select C with the fewest vertices.

Model application: if each edge represents a relationship needing monitoring at least at one endpoint, pick the fewest monitoring hubs to cover all relationships.

This is an optimization problem clearly separating two requirements:

- **Feasibility:** every edge is covered by at least one selected vertex.
- **Optimality:** total selected vertices is minimum among all feasible subsets.

A straightforward exact solution enumerates all vertex subsets and keeps the smallest feasible one. Illustrative Python 3.10+ code:

~~~python
def minimum_vertex_cover(
    n: int, edges: list[tuple[int, int]]
) -> set[int]:
    # Assumes: n >= 0; simple undirected graph;
    # endpoints are integers in [0, n).
    best = set(range(n))  # Selecting all vertices is always a vertex cover.

    for mask in range(1 << n):
        if mask.bit_count() >= len(best):
            continue

        feasible = all(
            ((mask >> u) & 1) or ((mask >> v) & 1)
            for u, v in edges
        )
        if feasible:
            best = {v for v in range(n) if (mask >> v) & 1}

    return best


edges = [(0, 1), (1, 2), (2, 3)]
assert len(minimum_vertex_cover(4, edges)) == 2
~~~

**Brief proof:** every vertex subset corresponds to a bitmask from 0 to 2^n−1, so the loop inspects all candidates. We skip only candidates whose size is no smaller than the best known solution, so no *better* solution is missed. Whenever a smaller cover is found, `best` is updated. Upon termination, `best` is a cover of minimum size.

**Complexity:** there are 2^n candidates; in the illustrative code, each candidate may count bits, check m edges, and build a set of up to n vertices. A simple time bound is **O(2^n(n + m))**, with **O(n)** auxiliary space beyond the edge list, excluding integer `mask` representation cost. For large n, 2^n grows too quickly; correctness and practicality are two separate questions.

This is a deliberate example of **exact solving via brute force**, not a claim that every problem requires brute force or lacks better exact methods. It can be improved via branch-and-bound, pruning, dynamic programming on special structures, or exploiting input domain constraints.

### 4.3. Exact in Math vs. Exact on a Machine

An algorithm proven right in a mathematical model can still be implemented wrongly due to **overflow, floating-point rounding, indexing bugs, invalid inputs, or concurrency bugs**. For example, comparing two very close floating-point sums with `float` can differ from exact arithmetic.

Therefore, guarantees must also record **assumptions on data types and operations**. If a problem requires exact integer results, use wide-enough types or exact-integer mechanisms; if controlled floating-point computation is needed, describe and bound arithmetic error.

## 5. Approximate Solutions: Good-Enough Answers with Quantitative Bounds

### 5.1. Distinguishing Approximation Algorithms from Heuristics

A **bounded approximation algorithm** typically returns a feasible solution accompanied by a proof of quality relative to optimal. For a minimization problem with non-negative costs and factor α ≥ 1:

\[
c(x,A(x)) \le \alpha\,\operatorname{OPT}(x)
\quad\text{for all valid inputs }x.
\]

For a maximization problem with non-negative optimal value, a corresponding expression is:

\[
c(x,A(x)) \ge \frac{\operatorname{OPT}(x)}{\alpha}.
\]

When OPT = 0, dividing directly by OPT can be undefined; stating via **inequalities** avoids confusion. These formulas suit non-negative objectives and must be adapted for problems with negative values or other criteria.

A **heuristic** also seeks solutions expected to be good and is often very useful in practice, yet **lacks a proven ratio guarantee** until proven. "Producing nice results on 100 test datasets" is empirical evidence, not a proof for all inputs.

### 5.2. Example: Factor-2 Vertex Cover Approximation Algorithm

For a simple undirected graph without self-loops, iterate over each edge. If neither endpoint is yet in the cover, add **both vertices** to the cover:

~~~python
def vertex_cover_two_approx(
    n: int, edges: list[tuple[int, int]]
) -> set[int]:
    # Assumes valid endpoints, simple graph, no self-loops.
    cover: set[int] = set()

    for u, v in edges:
        if u not in cover and v not in cover:
            cover.add(u)
            cover.add(v)
    return cover


edges = [(0, 1), (1, 2), (2, 3)]
approx = vertex_cover_two_approx(4, edges)
assert approx == {0, 1, 2, 3}
assert len(approx) <= 2 * len(minimum_vertex_cover(4, edges))
~~~

**Why feasible?** When examining an edge, either it already has at least one endpoint in `cover`, or both endpoints are added. After scanning all edges, every edge is covered.

**Why at most twice optimal?** Let k be the number of edges for which the algorithm adds two vertices. Those edges are pairwise vertex-disjoint: once an edge is picked, any edge touching an already-picked vertex will not trigger adding more vertices. They form a **matching** of k edges. Any vertex cover must contain at least one endpoint of **every edge in the matching**; since those edges share no vertices, an optimal cover has at least k vertices. The algorithm picks exactly 2k vertices, hence:

\[
|\text{cover}|=2k\le 2|\text{optimal cover}|.
\]

For an edgeless graph, both sides equal 0 and the inequality still holds. Edge traversal order can alter the returned set, yet the **factor-2 guarantee does not depend on order**. On the path 0–1–2–3 in the example, the algorithm selects all four vertices while optimal needs only two, showing the factor-of-2 gap can genuinely occur.

Assuming O(1) average lookup and insertion in Python `set`, scanning m edges takes **O(m) average time** and **O(n) auxiliary space**. This example applies to **unweighted vertex cover**; the same guarantee cannot be applied directly to the weighted-vertex variant.

### 5.3. Deviation Metrics

Not every approximation problem uses an approximation ratio. Common metrics include:

| Metric | Illustrative formula | Appropriate when |
| --- | --- | --- |
| Absolute error | \(|\widehat v-v|\le\varepsilon\) | Quantity has clear units and acceptance threshold |
| Relative error | \(|\widehat v-v|\le\varepsilon |v|\) | Error should scale with magnitude, v nonzero |
| Approximation ratio | \(c(A(x))\le\alpha\operatorname{OPT}(x)\) | Non-negative combinatorial minimization problem |
| Norm-based deviation | \(\|\widehat{\mathbf v}-\mathbf v\|\le\varepsilon\) | Vector, matrix, or signal outputs |
| Soft-constraint satisfaction | Violation penalty within threshold | Problem allows constraint trade-offs |

Relative error is unsuitable when the true value is 0 or very close to 0; in such cases state an absolute error or a well-defined normalized denominator. Deviation in **objective value** also differs from distance between two **solutions**: two very different solutions can share equal cost.

### 5.4. When Is Approximation Useful?

Approximation is often worth considering when:

- Exact general algorithms are prohibitively expensive at real-world scale.
- Strict response deadlines exist, such as scheduling, recommendations, or online processing.
- Underlying data already has measurement noise, so paying for exact optimality brings little extra benefit.
- Quality metrics and error tolerances align with business requirements.

However, approximate outputs are **not automatically valid**: hard constraints must still be verified first. In control systems or high-impact decisions, "approximate" is acceptable only when error bounds have been analyzed for each specific risk.

## 6. Probabilistic Results: What Is Random?

### 6.1. Randomized Algorithms and Internal Random Choices

A **randomized algorithm** makes random choices during execution. On the same input x, two runs may take different steps, take different times, or return different answers.

Let R denote the sequence of internal random choices. Rather than writing only A(x), view the output as **A(x, R)**. A typical guarantee is:

\[
\forall x\in D:\quad
\Pr_R\!\left[A(x,R)\text{ satisfies required criterion}\right]
\ge 1-\delta.
\]

This states that **for each fixed valid input**, drawing randomness per model R satisfies the criterion with probability at least 1−δ. It is not merely an assertion "on average over input data"; if a guarantee applies only to inputs drawn from a certain distribution, that distribution must be stated explicitly.

In practice, software commonly uses a **pseudorandom number generator (PRNG)**: a fixed seed yields a reproducible sequence of values. This is very helpful for testing. However, probabilistic proofs usually assume choices are sufficiently independent and uniform; never automatically assume every PRNG or seed choice satisfies the exact mathematical assumptions. For cryptographic security, use a cryptographically suitable randomness source, not an ordinary simulation PRNG.

### 6.2. Las Vegas: Always Right Output, Variable Runtime

A **Las Vegas** algorithm never intentionally returns a wrong answer: on every valid completion, the output satisfies the specification. Randomness affects only the execution path or resource cost.

Example: **randomized-pivot Quicksort**, properly implemented, always sorts accurately per the given comparison relation. What varies is the array partitioning: comparisons have **O(n log n) expectation** under uniform random pivots, yet adversarial random sequences give **O(n²)** worst-case runtime. Output guarantees and cost guarantees are two separate statements.

Some Las Vegas algorithms retry until succeeding; in those cases distinguish **termination probability**, **expected runtime**, and **maximum runtime bound**. Finite expectation does not guarantee every single run finishes within a fixed deadline.

### 6.3. Monte Carlo: Bounding Result-Error Risk

A **Monte Carlo** algorithm typically runs within a controllable time/step budget yet **can return a wrong answer**, with error probability bounded under the model.

For instance, in **Miller–Rabin** primality testing on large odd positive integers:

- If a test iteration finds a valid **compositeness witness**, the number is definitely composite.
- If multiple iterations find no witness, the proper conclusion is **"probably prime"**, not an absolute proof of primality when relying solely on random bases.
- For odd composite numbers and independent, uniform random bases under standard assumptions, the probability of passing k test rounds has upper bound **4^(−k)**. This bound depends on how bases are chosen and algorithm conditions; it cannot be claimed if picking arbitrary fixed bases or repeating the same base.

This is an example of **one-sided error**: "composite" is a certain claim when the check is right; "probably prime" can be a false positive. Other algorithms have **two-sided error**, meaning either answer type can err.

### 6.4. Comparing the Right Mechanisms

| Mechanism | Output | What can vary | Guarantee to record |
| --- | --- | --- | --- |
| Deterministic exact | Always correct per spec | Runtime depending on input | Preconditions, complexity |
| Las Vegas | Always correct on completion | Runtime/steps, processing order | Termination probability, expectation or time bound |
| Monte Carlo | Can err | Output, internal trials | Error probability and assumptions on R |
| Deterministic approximation | Feasible, not necessarily optimal | Quality by input | Deviation bound for all inputs |
| Randomized approximation | Can deviate and vary | Quality by both input and R | Probability of meeting error threshold |

The term "Monte Carlo" is sometimes used broadly for **simulation/sampling methods for estimation**, not strictly yes/no decision problems. When reading documentation, inspect the concrete guarantee statement rather than relying solely on the label.

## 7. Probabilistic Computation Example: Estimating π by Sampling

### 7.1. Building an Estimator from an Experiment

Pick independent random points (X, Y) **uniformly** on the unit square [0, 1] × [0, 1]. The probability a point falls inside the quarter unit disk is:

\[
p=\Pr(X^2+Y^2\le1)=\frac{\pi}{4}.
\]

For N points, let I_i = 1 if the i-th point lies in the quarter disk, otherwise I_i = 0. Then:

\[
\widehat{\pi}=\frac4N\sum_{i=1}^{N} I_i.
\]

This is an **estimator**, not an exact representation of π. Assuming points are truly independent and uniform, its **expectation** equals π, meaning it is unbiased:

\[
\mathbb{E}[\widehat{\pi}]
=\frac4N\sum_{i=1}^{N}\mathbb{E}[I_i]
=4p=\pi.
\]

Yet **unbiased does not mean every run is accurate**: a run with few points can land far from π. To know when accuracy suffices, quantify the probability that error exceeds a threshold.

### 7.2. Simple Python Implementation

~~~python
from random import Random


def estimate_pi(samples: int, seed: int = 0) -> float:
    if samples <= 0:
        raise ValueError("samples must be positive")

    rng = Random(seed)  # PRNG for reproducible experiment.
    hits = 0
    for _ in range(samples):
        x, y = rng.random(), rng.random()
        if x * x + y * y <= 1.0:
            hits += 1
    return 4.0 * hits / samples


estimate = estimate_pi(10_000, seed=42)
print(estimate)  # A value near pi; not necessarily exact 3.14159...
~~~

The seed makes outputs reproducible when using the same generator and matching environment, helping reproduce bugs and compare versions. Fixing a seed does not turn an estimate into an exact answer; the proof below uses a model of **ideal independent, uniform samples**, without claiming a machine PRNG satisfies every statistical assumption perfectly.

### 7.3. Probabilistic Error Bounds

Since the I_i are independent and in [0, 1], Hoeffding's inequality gives:

\[
\Pr\!\left(
\left|\frac1N\sum_{i=1}^{N}I_i-p\right|
\ge t\right)
\le 2\exp(-2Nt^2).
\]

Substituting \(t=\varepsilon/4\) yields:

\[
\Pr\left(\left|\widehat{\pi}-\pi\right|\ge\varepsilon\right)
\le 2\exp\!\left(-\frac{N\varepsilon^2}{8}\right).
\]

To ensure the probability of absolute error ε or greater **does not exceed δ**, it suffices to choose:

\[
N\ge\frac{8}{\varepsilon^2}
\ln\!\left(\frac2\delta\right).
\]

For instance, wanting **absolute error below 0.1 with probability at least 95%**, set ε = 0.1 and δ = 0.05. The formula gives N ≥ 800 ln(40) ≈ 2951.1, so pick **at least 2,952 points** under this bound. This is a **conservative sufficient bound**, not the true minimum sample size, and does not guarantee every individual trial hits the threshold.

Conditions that cannot be omitted:

- Each point is modeled as independent and uniform on the square.
- Variables I_i are computed accurately per the defined event.
- N is chosen by an appropriate rule before evaluating probabilities; if observing results and arbitrarily stopping/picking trials, adaptive sampling analysis is required.
- Error is measured with respect to the **fixed value π** and the **distribution of the random estimator**. Saying "95% confidence" in a frequentist sense does not mean π itself fluctuates randomly between trials.

### 7.4. Error Shrinks as Sample Size Grows

Since \(\widehat\pi=4\overline I\), for independent samples:

\[
\operatorname{Var}(\widehat\pi)
=\frac{16p(1-p)}{N}.
\]

Sampling standard deviation thus shrinks proportionally to **1/√N**. Improving typical random error roughly **10-fold** can require increasing sample count roughly **100-fold** if keeping the same method. This motivates variance-reduction techniques, better sampling, or alternative numerical algorithms; brute-force increasing sample count can be very costly.

## 8. Arithmetic and Approximation Errors Need Not Be Probabilistic

### 8.1. Deterministic Approximation in Numerical Computing

Producing an approximate number does not imply randomness. For instance, to compute \(\sqrt2\) by **bisection**, we know \(\sqrt2\in[1,2]\). Each step takes the midpoint and keeps the half-interval containing the root. In ideal real arithmetic, after k steps the interval width is \(1/2^k\), so the midpoint has absolute error **at most \(1/2^{k+1}\)**.

With k = 10, error under that bound is at most 1/2048 ≈ 0.0004883. This is a **deterministic guarantee**, not "99% probability." However, when executed using `float`, multiplication, midpoint computation, and comparisons also suffer rounding; examine the arithmetic model and control machine error if strict guarantees are required.

### 8.2. Three Sources of Error to Record Separately

| Source of error | Why it occurs | Typical control method |
| --- | --- | --- |
| Algorithmic approximation | Intentionally picking non-optimal solutions to save resources | Prove ratio / error bounds |
| Arithmetic error | Representation limits, rounding, loss of significance | Error analysis, number type choice, interval arithmetic |
| Statistical error | Finite samples or noisy data | Sampling models, confidence intervals, variance analysis |

Consider a noisy temperature sensor reading that is then rounded and fed into an approximate forecasting algorithm. Measurement error, arithmetic error, and model error coexist; one algorithmic bound cannot guarantee for all of them. When combining multiple error sources, check whether they are **dependent or independent** and how they propagate across calculations.

### 8.3. Stopping Thresholds and Stability

A numerical algorithm may stop when two consecutive iterations differ by less than a threshold, yet **two close iterates do not prove the answer is near the true value**: it can stall, converge wrongly, or lose precision from rounding. Prove or verify stopping conditions tied to the target error. When subtracting two nearly equal numbers, **catastrophic cancellation** can also make results unreliable even when every operator follows machine standards.

## 9. Writing Probabilistic Contracts Precisely

### 9.1. Error ε and Failure Level δ

A standard statement for an estimation algorithm:

\[
\forall x\in D,\quad
\Pr_R\!\left(
|\widehat f(x,R)-f(x)|\le\varepsilon
\right)\ge1-\delta.
\]

Here:

- **ε (epsilon)**: allowed tolerance; requires explicit units or formula (absolute, relative, norm-based...).
- **δ (delta)**: limit on probability of **failing the criterion**, under the exact probability model.
- **D**: input domain where the guarantee applies.
- **R**: assumed randomness source, including independence and distribution conditions if any.
- **f(x)**: target quantity to estimate; define it clearly before measuring error.

If δ = 0.01, the statement means **probability of failing the criterion is at most 1% per modeled execution**. It does not mean "exactly 99 out of 100 runs will pass", nor does it guarantee the combined risk across 100 runs stays at 1%.

### 9.2. One-Sided Error, Two-Sided Error, and Error-Free Cases

Suppose a filter answers "in set" or "not in set":

- **False positive:** reports "present" when the element is not in the set.
- **False negative:** reports "absent" when the element actually is in the set.

A standard insert-and-query **Bloom filter**, with consistent hashing and implementation, has the property of **zero false negatives for inserted elements**; yet it can have false positives when an uninserted element happens to match bits already turned on. The false-positive rate depends on filter size, item count, and hash functions, typically analyzed under hash-distribution assumptions. Directly clearing bits in a standard Bloom filter can break the zero-false-negative property.

Hence Bloom filters are typically used to **quickly rule out items definitely absent**, then query authoritative storage when it reports "possibly present." Turning "possibly present" directly into an access-grant decision would be a severe design flaw.

### 9.3. Combining Risks and Repeating Tests

Suppose each run of a check has error probability at most δ. Across k checks, the **union bound** guarantees the probability of at least one error is **at most kδ**, even if errors are dependent. This is an upper bound, not a claim that the actual error rate equals kδ.

When designing ways to combine independent runs, risk can be reduced via proven rules. For example, in one-sided checks that identify definite witnesses, multiple independent random trials reduce the miss probability. Yet **simply repeating the same seed/data or combining arbitrarily** does not improve guarantees.

When running multiple statistical tests or making multiple decisions from the same dataset, also consider **test dependence, multiple comparisons, and threshold selection**. A probability bound valid for one fixed question does not automatically apply to questions altered after inspecting results.

## 10. Choosing a Solution Type by Specification and Resources

From an engineering standpoint, method selection must begin with **business rules that must never be violated**, then consider optimality level, time, memory, and acceptable risk. Randomized algorithms can serve both exact and approximate approaches, so choosing randomness is an orthogonal decision rather than an opposing branch.

~~~mermaid
flowchart TD
    A["Identify inputs, constraints, and goals"] --> B["Hard constraints must hold in every output"]
    B --> C{"Does an exact method fit the budget?"}
    C -->|"Yes"| D["Prefer exact solving, verify outputs"]
    C -->|"No"| E{"Is deviation from optimal acceptable?"}
    E -->|"Yes"| F["Choose bounded approximation or evaluated heuristic"]
    E -->|"No"| G["Narrow scope, add resources, or revise requirements"]
    D --> H["Determine randomness needs and risk bounds"]
    F --> H
    H --> I["Specify ε, δ, time, memory, and verification tests"]
~~~

Do not read this diagram as demanding one fixed preference in every case. For instance, an exact algorithm may require years of compute on large data, whereas a feasible approximate solution finishes in milliseconds; in another setting, an exact approach already runs very fast, leaving no reason to trade away quality.

### 10.1. Selection Table by Scenario

| Context | Suitable solution type | What to verify before applying |
| --- | --- | --- |
| Shortest path on medium non-negative weighted graph | Exact, e.g., Dijkstra | Weights, graph size, data updates, implementation |
| Fewest monitoring sites on a huge graph | Bounded vertex-cover approximation, or time-boxed exact optimizer | Edge-coverage constraint, quality, and deadline |
| Computing transaction totals | Arithmetic with specified exact rules | Smallest unit, rounding, overflow, tax rules |
| Estimating fraction of users with a behavior | Sample statistics | Sampling frame, bias, sample size, confidence interval |
| Fast filtering of keys definitely absent from store | Bloom filter before real lookup | Zero false negatives under operating conditions; handle false positives |
| Scheduling tasks under time limits | Heuristic, approximation, or exact depending on scale | Must respect deadlines, priorities, job dependencies |
| Primality testing of huge integers | Probabilistic test with error bound or primality-proving method | Acceptable risk, random bases, witness verification |

### 10.2. Assessing Trade-Offs with Concrete Questions

1. **What is the consequence of one mistake?** A bad product recommendation differs from a wrong account balance or access decision.
2. **Wrong in what sense?** Infeasible, far from optimal, off in predicted value, or wrong yes/no answer?
3. **What is the compute budget?** Response time, CPU, RAM, power, I/O operations, network cost.
4. **Which data does the guarantee cover?** All valid inputs, a graph family, independent samples, or a specific distribution?
5. **Is verifying output cheaper than finding output?** E.g., checking a vertex cover's feasibility scans all edges—far easier than proving it is minimum.
6. **If a threshold is missed, what does the system do?** Recompute, request more data, return result with warning, or refrain from acting automatically?

A cheap checker for **feasibility** does not necessarily verify **optimality**. Similarly, checking a forecast's accuracy may be impossible when the forecast is produced, because future events have not yet happened. System design must reflect that difference.

## 11. Verification: Proofs, Testing, and Measurement

### 11.1. Proving Correctness for Each Guarantee Type

| Guarantee type | Appropriate reasoning method |
| --- | --- |
| Exact | Loop invariants, induction, search completeness, termination conditions |
| Bounded approximation | Prove solution feasibility, compare against a lower/upper bound on OPT |
| Las Vegas | Prove output is always right; analyze runtime distribution or expectation |
| Monte Carlo | Define failure event, randomness model, derive probability bound |
| Statistical estimation | Sampling assumptions, bias, variance, confidence intervals or concentration bounds |
| Numerical approximation | Rounding error, error propagation, numerical stability, stopping rules |

For the factor-2 vertex cover algorithm, "looks like a good solution" is not enough; the proof needs **two independent parts**: (i) every edge is covered and (ii) vertex count never exceeds twice optimal. For Monte Carlo π, arguing about expectation is insufficient; claiming "error below ε with probability 1−δ" requires a distribution bound such as Hoeffding under independence assumptions.

### 11.2. Proper Testing for the Sample Algorithms

For vertex cover solvers, create small test cases to compare:

| Graph | Optimal answer | What to check on factor-2 algorithm |
| --- | --- | --- |
| No edges | Empty set, 0 vertices | Returns empty set and is feasible |
| One edge (0,1) | Needs only one endpoint | Returns both endpoints, still at most 2 × OPT |
| Triangle (0,1),(1,2),(2,0) | Needs two vertices | Returns a two-vertex set, covers all edges |
| Path 0–1–2–3 | Needs two vertices | With edge order as in example, returns four vertices |
| Star graph, one hub to many leaves | Pick hub, 1 vertex | Returns at most two vertices under standard traversal |

On small graphs, brute force can serve as a **test oracle**: comparing approximate quality against exact OPT. This catches implementation bugs, yet even if thousands of test graphs stay within factor 2, **proof** is what guarantees all graphs in the stated domain.

For probabilistic algorithms, run multiple seeds or sampling rounds, then record value distributions and empirical failure rates. Distinguish:

- **Measured failure rate** is a statistic from finitely many trials.
- **Proven error bound** applies under the analysis's model and assumptions.
- **Systematic errors** from biased data, implementation bugs, or flawed PRNGs may not appear in theoretical bounds.

Running 100 times with zero failures does not prove failure probability equals 0. You may have tested too few times or used easy inputs. Test varied sizes, boundary cases, and suitable adversarial inputs.

### 11.3. Reproducible Evaluation Workflow

1. **Lock specification:** define inputs, constraints, quality metrics, and acceptance criteria.
2. **Select reference baseline:** exact solution on small data, trusted data source, or mathematical formula.
3. **Publish configuration:** code version, seed, sample size, time limits, machine, and libraries.
4. **Test feasibility:** do outputs always satisfy hard conditions?
5. **Measure quality and cost:** error/approximation ratio, runtime, memory, variance.
6. **Check domain of validity:** test boundary inputs, distribution shifts, anomalous data, and growing scale.
7. **Document limitations:** what is proven, what is only observed, and what remains unknown.

In real systems, runtime is also affected by scheduling, caches, memory, disk, and network. Fair timing comparisons require matching measurement conditions, multiple runs, distribution reporting, and avoiding conclusions from a single run.

## 12. Examples Connecting Operating Systems, Networks, and Databases

### 12.1. Databases: Estimating to Choose Execution Plans While Keeping Results Exact

Database management systems often use **approximate row-count statistics** to decide query execution plans, such as index usage or join order. Inaccurate row estimates can make a query slow, yet a **properly executed query** must still return rows matching SQL semantics and appropriate transaction state.

Here there are two layers of guarantees:

- **Query optimizer:** picks plans using potentially imperfect statistics; may not pick the fastest plan.
- **Query executor:** must return results per query specification, including NULL rules, transactions, and isolation level.

This is a key lesson: a system can use **internal estimation** for speed while still upholding **output exactness**. Never infer from "the optimizer uses statistics" that "SQL returns probabilistic results."

### 12.2. Networks: Percentage of Requests Finishing on Time

Suppose a service sets a goal of **99% of requests responding within 200 ms** over a defined window and request set. This is a **statistical latency target**, not a guarantee that every single request finishes in 200 ms. Response time depends on CPU, queues, I/O, network, caches, and concurrent load; define measurement method, percentile, and observation window.

When requests fail, retries can increase load or re-execute work. If business rules forbid duplicate transactions, appropriate **idempotency keys, conditional updates, or transaction constraints** are required. A statistical latency bound does not guarantee correctness of a book loan or money transfer.

### 12.3. Large Data: Approximate Filters to Avoid Costly Queries

A key-lookup system can place a Bloom filter in memory:

~~~mermaid
flowchart LR
    A["Key to look up"] --> B{"Bloom filter"}
    B -->|"Definitely absent"| C["Skip storage query"]
    B -->|"Possibly present"| D["Query authoritative data store"]
    D --> E["Authoritative result"]
~~~

If configured properly with no assumption-breaking operations, "definitely absent" misses no inserted key; "possibly present" is **verified against authoritative storage**. The filter uses less memory than storing all full keys and often reduces disk/network reads, while having false positives. This combines a **probabilistic data structure** with an exact verification step.

### 12.4. Finance and Forecasting: Two Result Types Side by Side

An invoice total must obey published calculation and rounding rules; therefore use **appropriate arithmetic and exactness tests**. Conversely, forecasting next month's purchase demand is an **estimate of the future**, which cannot be made strictly exact merely by changing data types. It requires uncertainty modeling, evaluation on held-out data, and probability calibration if outputs are interpreted as probabilities.

A model stating "80% chance customer buys" does not automatically mean it is **right 80% of the time**: interpreting it as empirical probability requires **calibration** studies and monitoring data-distribution drift. Model statistics and algorithmic guarantees must clearly record evaluation methods, datasets, and timestamps.

## 13. Practice Exercises by Guarantee Type

### Exercise 1. Comparing Exact and Approximate on Graphs

Use graphs with n from 4 to 12 and valid edge lists. Run `minimum_vertex_cover` and `vertex_cover_two_approx` from earlier sections.

1. Verify every edge has at least one endpoint in each result.
2. Count vertices in the optimal and approximate solutions; check \(|C_{\mathrm{approx}}|\le2|C_{\mathrm{opt}}|\).
3. Change edge order and observe whether the approximate solution changes.
4. Increase n and record brute-force cost, while explaining why that result is not the sole yardstick for all exact algorithms.

**Key takeaway:** an approximate solution need not be smallest; yet a proof for all valid inputs is stronger than getting a good ratio on test trials.

### Exercise 2. Estimating π and Checking Sample Error

Run `estimate_pi` with N = 100, 1,000, 10,000, and 100,000; use multiple seeds to observe variance.

1. Compute absolute error against an adequately accurate reference value of π.
2. Record spread of estimates as N increases.
3. Choose ε and δ, and use the Hoeffding bound to compute a sufficient sample size from Section 7's formula.
4. Explain why even huge N **does not guarantee correctness on every run** and why test runs do not replace probabilistic proofs.

**Key takeaway:** increasing N usually reduces variance, yet risks and errors must be stated using specific quantities, assumptions, and measurements.

### Exercise 3. Writing a Specification for a Pathfinding Algorithm

Given a road graph with non-negative weights and two vertices s, t. Write:

- Input domain and rule when no path exists.
- Conditions making an output a **feasible** path.
- Conditions making that path **shortest**.
- An appropriate exact algorithm and how to test it.
- An application context accepting travel-time estimates, explaining how **forecast error** differs from **pathfinding algorithm correctness**.

**Hint:** one can find the exact optimal route for the **input weights**, yet if weights are forecasted travel times and reality shifts, actual travel time still differs from the forecast. Do not blame the pathfinding algorithm when the input model failed to mirror the real world.

### Exercise 4. Choosing a Probabilistic Data Structure

A system stores 10 million IDs and frequently checks whether an ID exists; querying real storage is I/O-expensive. Propose using a Bloom filter.

1. Identify which answer is certain and which needs verification.
2. Explain why bit count and hash-function count affect false-positive rate.
3. Describe a scenario where "possibly present" must not be used as the final decision.
4. State which assumption breaks if bits are cleared arbitrarily.

**Key takeaway:** probabilistic filters can speed up systems, provided the boundary between **hint** and **verified result** stays clear.

### Exercise 5. Distinguishing Three Similar-Sounding Statements

Explain the meaning and differences among:

1. "The algorithm always finds a solution with cost at most 1.5 times optimal."
2. "The algorithm returns a value with error at most 0.1 with probability at least 95%."
3. "On 100 test datasets, the algorithm's average error is 0.1."

**Guided answer:** (1) is a universal approximation bound if assumptions and proof hold; (2) is a probabilistic guarantee under a specified model; (3) is an empirical statistic on a test suite, offering no automatic guarantee for new inputs or individual runs.

## 14. Misconceptions to Avoid

| Misconception | What to remember |
| --- | --- |
| "Approximate means allowed to violate any constraint." | Many approximation algorithms must return feasible solutions; only the objective may deviate. |
| "Randomized means the output is always inaccurate." | Las Vegas algorithms can always return exact answers; randomness affects cost. |
| "An unbiased estimator stays near the true value on every run." | Right expectation gives no per-run error bound; analyze variance/probability. |
| "95% confidence means exactly 95 of 100 runs will pass." | It is a probabilistic guarantee of the random process under assumptions, not a fixed pass count in 100 runs. |
| "Trying many seeds with zero errors proves error probability is 0." | Finite trials cannot replace proof and do not cover every case. |
| "Just rerunning with the same seed reduces risk." | Same seed typically generates the same random sequence; runs are not independent. |
| "A faster algorithm always yields worse quality." | Efficient exact algorithms exist; examine each problem's structure and specification. |
| "Approximate numbers are synonymous with probabilistic results." | Bisection for square roots is deterministic approximation with error bounds, needing no randomness. |
| "If data is probabilistic, model outputs are calibrated probabilities." | Evaluate models, data quality, and calibration before interpreting. |
| "Using float arithmetic for exact problems always stays exact." | Overflow, rounding, and precision loss can break mathematical proof assumptions. |

## 15. Summary via Three Decision Questions

**First, what counts as correct?** Define input domain, feasible set, hard conditions, and optimality criteria. Exact solutions meet requirements for **all valid inputs** under published assumptions.

**Second, how much deviation is permitted?** Approximate solutions need a metric such as absolute error, relative error, or approximation ratio. Whenever possible, prove quality bounds; heuristics without bounds must be evaluated empirically with clear limits stated.

**Third, what is the risk of random error?** Probabilistic results require a randomness model, threshold ε, failure probability δ, independence conditions, and domain of applicability. Always separate proven probability bounds from rates observed on a test set.

When these three questions are answered clearly, software builders can choose algorithms, data structures, and system architectures to fit real needs: seek exact results when required, use approximation when trade-offs make sense, and use probabilistic estimation when uncertainty is an irreducible part of the problem.
