# Multi-Start Initialization and Selecting the Best Solution

## 1. The Problem: A Single Heuristic Run Can Get Trapped

In **approximation and heuristics**, many algorithms iteratively improve a solution from a starting point. Different starting points can lead to **different final solutions**, even with the exact same improvement rule.

The **multi-start / random restart** idea: instead of trusting one initialization, run multiple times from diverse initial solutions, improve each locally, **evaluate all under the exact same objective function**, and return the best solution seen.

~~~text
best = none

repeat r times:
    x0 = generateFeasibleInitialSolution()
    candidate = improveLocally(x0)

    if best is none OR candidate better than best:
        best = copy(candidate)

return best
~~~

A clear example: on a **6-vertex cycle**, an algorithm improving Max-Cut by flipping one vertex side at a time can stop at a **local maximum of weight 4**, even though the global maximum is **6**. Another initialization can reach 6. Picking the best across multiple runs lowers the risk of getting trapped in a poor basin.

### Questions to Settle Before Applying Multi-Start

- Is the problem **maximization** or **minimization**?
- What conditions must a **feasible** solution satisfy?
- Can solutions be scored on the **exact same objective scale**?
- Does the improvement step accept only **strictly better** moves or equal ones too?
- Does each run stop at a **local extremum**, a **step budget**, or a **time limit**?
- Are starting points sufficiently **diverse**? Do restarts genuinely use fresh randomness?
- Must the final output be **provably optimal**, a **guaranteed approximation**, or the **best observed heuristic solution**?

Never call a solution “globally optimal” simply because it won across 100 runs. Here “best” means **best observed / incumbent**, unless an independent proof exists.

## 2. Mathematical Model of Multi-Start

Let \(\mathcal F\) be the set of all feasible solutions. For **maximization**:

~~~text
maximize f(x)
subject to x in F
~~~

For **minimization**:

~~~text
minimize f(x)
subject to x in F
~~~

The procedure uses two mappings:

~~~text
Initialize(randomness, input) -> x0 in F

Improve(x0, input) -> x* in F
~~~

`Improve` may be hill climbing, local search, greedy improvement, 2-opt, coordinate descent, or a domain-specific routine; it need not find a global optimum. Each trial returns `(x*,f(x*))`.

After r initializations and improvements:

~~~text
Maximize: best = argmax_{i=1..r} f(x_i*)
Minimize: best = argmin_{i=1..r} f(x_i*)
~~~

All `x_i*` must be evaluated under the **same objective definition and feasibility rules**. Never compare scores when different runs used different normalizations or penalty weights and simply pick the largest number.

### Two Outcome Levels

1. **Best of initializations:** generate many x0, do not improve, pick best. Can help, yet misses local search refinement.
2. **Best of local optima:** for each x0, run an improvement procedure, then pick the best final solution. This is standard multi-start local search.

This lesson focuses on the second level.

### Preserving Feasibility

If a transformation inside `Improve` can produce an infeasible solution, never pick it solely by f. The safe check is:

~~~text
if feasible(candidate) AND better(candidate,best):
    best = deepCopy(candidate)
~~~

For problems with soft constraints using penalties, clearly document scores and validity checks; a high/low penalty score does not automatically mean feasibility.

## 3. Algorithmic Framework, Invariants, and Selection Rule

General pseudocode for maximization:

~~~text
multiStart(input, restarts, rng):
    require restarts >= 1

    best = none
    bestScore = -infinity

    for run = 1..restarts:
        initial = initializeFeasibly(input, rng)
        candidate = localImprove(input, initial)

        assert isFeasible(candidate)
        score = objective(input, candidate)

        if best is none OR score > bestScore:
            best = COPY(candidate)
            bestScore = score

        record bestScoreAfterRun[run] = bestScore

    return best, bestScore, bestScoreAfterRun
~~~

For **minimization**, replace `score>bestScore` with `score<bestScore` and initialize with `+infinity`.

### Best-So-Far Invariant

After t runs:

~~~text
bestScore_t = max(score_1,score_2,...,score_t)
~~~

Hence:

~~~text
bestScore_(t+1) >= bestScore_t
~~~

for maximization; for minimization the inequality reverses.

**Proof:** run t+1 updates `best` only when the candidate is strictly better, so the new best equals `max(old best, new score)`. Thus `best` never worsens.

### What About Ties?

When two solutions have the same score, the simple rule is **keep the earlier solution**. This keeps tests deterministic and leaves the objective untouched.

Alternative tie-breakers such as lower resource usage, secondary criteria, or lexicographic order may be used if stated explicitly. **Never alter the primary optimization metric** just to break ties unless the specification permits it.

### Why Must the Best Solution Be Copied?

If array `best` aliases mutable data modified in later iterations, the best solution can be silently corrupted:

~~~text
best = currentArray       // dangerous alias
mutate(currentArray)      // best mutates too
~~~

Always use `clone()` or deep copy appropriate to the data structure, especially for lists, matrices, and mutable objects. The Java code below clones arrays in constructors and getters to avoid aliasing bugs.

## 4. Two Opposing Forces: Diversification and Intensification

Multi-start typically combines:

- **Diversification:** initializing across different regions of solution space, raising the chance of visiting multiple basins of local extrema.
- **Intensification:** from a starting point, aggressively improving until no valid improving move remains in the neighborhood.

Diversifying without improving yields poor raw samples. Improving from one point without changing initialization risks remaining stuck in the same local extremum forever.

### Visualizing the Objective Landscape

~~~text
value f(x)
     ^
     |           GLOBAL BEST
     |              /\
     |      local  /  \      local
     |       /\   /    \      /\
     |      /  \_/      \____/  \
     +----------------------------> x

x0_a -> local opt A
x0_b -> global best
x0_c -> local opt C
~~~

This diagram is only a metaphor for the search space; in combinatorial problems, solutions are bitmasks, permutations, subsets, or assignments rather than a single real variable x.

### Sources of Diversity

- Random partitions or random permutations.
- Randomized greedy: selecting from a restricted candidate list of good choices.
- Perturbing the current solution by multiple steps.
- Initializing from diverse constructive heuristics.
- Partitioning the search space, varying seeds, or deliberately varying initial parameters.

**Identical runs explore no new regions.** When local search is deterministic, identical starting points produce identical results.

## 5. Designing Initializers for Feasible and Diverse Solutions

Initialization is not just picking random bytes. It must return a **valid solution** that the improvement procedure can process.

### Examples by Structure

| Problem | One Feasible Initialization Style |
| --- | --- |
| Max-Cut | Randomly assign each vertex to side A or B |
| TSP | Random permutation of the city list |
| 0/1 Knapsack | Generate a subset and repair/check to respect capacity |
| Scheduling | Generate a valid task order obeying precedence constraints |
| k-Coloring | Assign colors and repair conflicts, or build greedily |
| Clustering | Pick initial centers using a strategy suited to the algorithm |
| Timetabling | Construct a valid timetable before running improvements |

### Uniform Random Is Not Always Best

Uniformly sampling all feasible solutions can be hard or costly. A randomized constructive heuristic biased toward good solutions can be more effective per trial, provided it **does not collapse excessively into a single basin**.

One can mix strategies, e.g., 50% pure random starts and 50% randomized greedy starts. Still, such ratios are **experimental parameters**, carrying no universal optimality guarantee.

### Generate and Repair

Some problems start from slightly infeasible guesses and repair them into F. When doing so:

1. Prove/verify repair always terminates.
2. Ensure the repaired solution lies in F.
3. Include repair cost in the runtime budget.
4. Never select an unrepaired solution merely for an attractive score.

### Empty Inputs or Tiny Solution Spaces

If only one feasible solution exists, every start leads to the same outcome; random restarts add nothing. If the feasible set is tiny and n is small, **exhaustive enumeration** beats repeated duplicate starts.

## 6. Local Search: Neighborhood, Improvement Rule, and Stopping

Let N(x) be the set of **neighboring solutions** of x, e.g., differing by one swap or one bit flip.

For maximization, x is a **local maximum wrt N** if:

~~~text
for every y in N(x):
    f(y) <= f(x)
~~~

This does not imply x is best across all of F.

### Three Common Rules

**First improvement:** scan neighbors in order and take the first candidate with `f(y)>f(x)`. Cuts per-step cost, yet depends strongly on scan order.

**Best improvement:** evaluate every neighbor's gain and pick the move with the **largest positive gain**. The Java code uses this rule, breaking ties by smallest vertex index.

**Stochastic improvement:** pick randomly among improving moves, adding diversity while requiring separate verification of desired properties.

### Finite Termination

Over a finite solution space, if each step **accepts only strict improvements**, it can never revisit a solution of equal score and cycle infinitely; hence local search terminates. With nonnegative integer edge weights in Max-Cut, cut weight is integer and rises by at least 1 per flip, bounding step count by total edge weight W.

Allowing **neutral moves** (`f(y)=f(x)`) without cycle prevention risks wandering through equal-score states forever.

### Budget Cutoff vs. Local Extremum

Stopping after 100 steps while improving moves still exist means the returned solution **is not necessarily a local extremum**. Any guarantee relying on local optimality **no longer applies** on early cutoff unless a separate bound is proven.

## 7. Running Example: The Max-Cut Problem

Given an undirected graph G=(V,E) with edge weights **w(e)≥0**. Partition vertices into two sides S and V\S.

An edge is **cut (crossing)** if its two endpoints lie on opposite sides. The cut weight is:

~~~text
CutWeight(S)
    = SUM over edges (u,v) with side[u] != side[v]
      weight(u,v)
~~~

The **Maximum Cut (Max-Cut)** problem seeks a vertex partition maximizing total cut edge weight.

### Six-Vertex Cycle Example with Unit Weights

~~~text
0 -- 1 -- 2
|         |
5 -- 4 -- 3
~~~

Edge list:

~~~text
(0,1),(1,2),(2,3),(3,4),(4,5),(5,0)
~~~

Total edge weight W=6. A partition is encoded by `side[v]` taking 0 or 1.

Partition:

~~~text
side = 010101
~~~

cuts all six edges because consecutive vertices sit on opposite sides:

~~~text
CutWeight = 6
~~~

No partition can exceed 6 since the sum of all edge weights is 6. Thus **OPT=6** is immediately proved by this upper bound.

### Why Is It Great for Studying Multi-Start?

Optimal Max-Cut is NP-hard on general graphs, yet generating a feasible solution is trivial: assign 0/1 to each vertex. The objective is exact. The “flip one vertex's side” neighborhood is simple, cleanly revealing the gap between **local extrema** and **global optima**.

The Java code below accepts graphs with nonnegative integer weights; the cycle example uses weight 1. The program **does not claim** multi-start solves general Max-Cut exactly; the brute-force oracle only verifies very small graphs.

## 8. 1-Flip Neighborhood and Max-Cut Gain Formula

A **1-flip move at vertex v** moves v from side 0 to 1 or vice versa, keeping all other vertices fixed.

Partition edges incident to v into:

- **Currently cut edges:** the other endpoint is on the opposite side from v.
- **Currently uncut edges:** the other endpoint is on the same side as v.

Flipping v:

- Every incident cut edge becomes **uncut**.
- Every incident uncut edge becomes **cut**.
- Every edge not incident to v stays unchanged.

Therefore:

~~~text
gain(v)
    = SUM weight of incident uncut edges
    - SUM weight of incident cut edges

CutWeight(after flipping v)
    = CutWeight(before) + gain(v)
~~~

Flip only when `gain(v)>0`. On ties for largest gain, Java picks the smaller vertex index.

### Example of a Suboptimal Local Maximum

On the 6-vertex cycle, partition:

~~~text
side = 001001

edges:
(0,1): same  -> uncut
(1,2): diff  -> cut
(2,3): diff  -> cut
(3,4): same  -> uncut
(4,5): diff  -> cut
(5,0): diff  -> cut

CutWeight = 4
~~~

Check each vertex:

- v=0 or 1: one cut edge and one uncut edge, gain=0.
- v=2: two cut edges, gain=−2.
- v=3 or 4: one cut edge and one uncut edge, gain=0.
- v=5: two cut edges, gain=−2.

No vertex has gain>0, so **1-flip best improvement stops immediately at 4**. Yet partition `010101` achieves 6. This is a suboptimal local maximum, not an implementation bug.

### All-Zero Initialization Example

~~~text
start = 000000
~~~

Following largest positive gain with smallest-ID tie-breaking:

~~~text
000000 -> flip 0 -> 100000, score 2
100000 -> flip 2 -> 101000, score 4
101000 -> flip 4 -> 101010, score 6
~~~

Terminates after **3 flips**, returning `101010` with score 6. This is another optimum alongside `010101`, since flipping all bits of a partition preserves the cut.

### Multiple Starts

Starting from `001001` stops at 4. Starting from `010101` stops at 6. Taking the best of the two yields **6**, never worse than any previously seen solution. Yet no mechanism guarantees a small sample of starts will hit a globally optimal basin on an arbitrary graph.

## 9. 1/2-Approximation Guarantee for Max-Cut at a 1-Flip Local Maximum

A strong, provable result: with **nonnegative edge weights**, every partition having no **strictly improving 1-flip move** cuts at least **half the total edge weight**.

Notation:

~~~text
W    = SUM_{e in E} w(e)
C    = total weight of currently cut edges
U    = total weight of currently uncut edges

W = C + U
~~~

At a 1-flip local maximum, for every v:

~~~text
gain(v) = uncutIncidentWeight(v)
        - cutIncidentWeight(v)
        <= 0
~~~

Hence:

~~~text
uncutIncidentWeight(v)
    <= cutIncidentWeight(v)
~~~

Sum this inequality over all vertices v. Every undirected loop-free edge has **exactly two endpoints**, so each edge is counted twice on its respective side:

~~~text
2*U <= 2*C
U <= C
W = U+C <= 2*C
C >= W/2
~~~

Since no optimal partition can cut more than the total weight of all edges:

~~~text
OPT <= W
C >= W/2 >= OPT/2
~~~

This is a **1/2-approximation** guarantee for 1-flip locally optimal Max-Cut with nonnegative weights.

### Hypotheses of the Proof

- Edge weights must be **nonnegative**.
- The solution must truly be a **local maximum wrt all single-vertex flips**, not stopped after a few steps.
- No edge may be omitted when computing gains.
- Applies to loop-free undirected graphs (the demo rejects self-loops).
- Step selection and `best` comparison must use the same original weights.

### Does Multi-Start Improve the 1/2 Guarantee?

Each complete local search run already achieves at least `OPT/2`. Picking the **best** across runs preserves the 1/2 bound and can perform better in practice. However, there is **no general guarantee** that r restarts will find OPT or improve the worst-case ratio beyond 1/2 on all graphs.

### With a Flip Budget

If stopped early while positive gains still exist, `gain(v)≤0` for all v is not established. Hence **one cannot invoke the 1/2 proof above** for early-stopped solutions. A different bound is needed, or search must run to a local maximum.

## 10. Probability of Finding a Good Solution Across Multiple Starts

Suppose a single initialization + improvement reaches score **at least threshold T** with probability p. If trials are **independent** and identically distributed, the probability of finding at least one solution ≥T in r runs is:

~~~text
P(bestScore >= T)
    = 1 - (1-p)^r
~~~

This is the probability of exceeding a **quality threshold**, not necessarily reaching global optimality. When T=OPT, p is the per-run probability of finding the exact optimum.

### Six-Vertex Cycle Example

Enumerating all 2⁶=64 starting partitions and running deterministic-tie-break 1-flip best improvement:

~~~text
32 initial partitions -> local optimum cut weight 4
32 initial partitions -> local optimum cut weight 6
~~~

With **independent uniform** 6-bit initialization, the single-run probability of hitting optimum 6 is:

~~~text
p = 32/64 = 1/2
~~~

With r **independent uniform initializations**:

| r | Probability of Finding at Least One Score-6 Solution |
| ---: | ---: |
| 1 | 0.5 |
| 2 | 0.75 |
| 3 | 0.875 |
| 4 | 0.9375 |
| 10 | 0.9990234375 |

This analysis holds **specifically for this six-vertex graph and local search rule**. Never apply p=1/2 to an arbitrary graph.

### Dependence Between Runs

If all runs use the same initial partition and deterministic local search, every outcome is identical. Then the probability of hitting T at least once stays equal to the single-run probability, not `1−(1−p)^r`.

Sharing a single pseudorandom generator across trials supplies fresh bits in practice, yet mathematical independence is a **modeling assumption**, not something proven merely by calling `nextBoolean()` repeatedly.

### Diminishing Returns

For p∈(0,1), the marginal probability gain from adding run r+1 is:

~~~text
[1-(1-p)^(r+1)] - [1-(1-p)^r]
    = p*(1-p)^r
~~~

which decays exponentially in r. This encourages balancing restart count against per-run cost rather than increasing r indefinitely.

## 11. Distribution of the Best Outcome Across r Runs

We do not always know a threshold T with probability p. One can model each run's result by a random variable X, e.g., score after local search.

Let the cumulative distribution function be:

~~~text
F(t) = P(X <= t)
~~~

For **maximization**, the best result across r i.i.d. runs is:

~~~text
M_r = max(X_1, X_2, ..., X_r)

P(M_r <= t) = F(t)^r
~~~

because every X_i must simultaneously be ≤t for their maximum to be ≤t.

For a score threshold **at least T**:

~~~text
P(M_r >= T)
    = 1 - P(all X_i < T)
    = 1 - [P(X < T)]^r
~~~

This generalizes Section 10's formula.

### For Minimization

Let:

~~~text
m_r = min(X_1, ..., X_r)
~~~

Then:

~~~text
P(m_r > t) = [P(X > t)]^r
P(m_r <= t) = 1 - [P(X > t)]^r
~~~

**Never** take the `max` formula and simply rename the variable to `min` without flipping the event.

### When Runs Have Different Distributions

If X_i are independent with distinct distributions `F_i(t)=P(X_i≤t)`:

~~~text
P(max_i X_i <= t) = PRODUCT_i F_i(t)
~~~

If runs are correlated, marginal distributions alone **cannot** be multiplied. Specialized probability bounds may apply when dependence structure is known, never assumed blindly.

### Best-So-Far Does Not Always Jump Often

Even though `bestScore` never worsens, it may stay flat across many restarts when new runs match or trail the incumbent. A flat best-so-far curve **does not prove optimality**; it only indicates no improvement appeared in the runs executed.

## 12. Budget Allocation and Stopping Strategies

Total budget can be measured by **restart count**, **objective evaluations**, **move attempts**, or **wall-clock time**. Depending on the problem, these units behave very differently.

### Fixed Restart Budget

~~~text
for r = 1..R:
    initialize
    improve
    update best
~~~

Easy to reproduce and compare when runs have similar cost. If local search takes wildly varying time per start, equal restart counts need not mean equal computation budgets.

### Time Budget

~~~text
while timeRemaining > estimatedCost:
    run another initialization + improvement
~~~

Practical in production systems, yet measured elapsed time depends on hardware, system load, and implementation details. Never rely on wall-clock timing of a single run to assert a mathematical complexity claim.

### Quality Threshold

If an **upper bound** U is known for maximization, hitting `score=U` proves optimality and permits immediate exit. For instance, the unit-weight 6-cycle has W=6, so a cut of 6 hits W and is guaranteed optimal.

Without a tight bound, “no improvement in 10 restarts” is merely a heuristic stopping rule, **not a proof** of global optimality.

### Balancing Restarts vs. Improvement Depth

Given total budget B, one can trade off:

- **Many restarts, shallow improvement:** visits more basins, yet stops at non-optimal local states.
- **Few restarts, deep improvement:** exploits each basin thoroughly, risking missing other basins.
- **Adaptive allocation:** add restarts when deep runs stall; adjust perturbation strength.

State clearly which guarantees are lost when truncating local search. In the Max-Cut 1/2 example, only solutions **with no remaining positive 1-flip** directly satisfy the proof.

## 13. Computational Cost and a Pseudopolynomial Trap

For a graph with n vertices and m edges, scoring a cut takes O(m), and computing all 1-flip gains takes O(n+m) by accumulating edge contributions and scanning n vertices.

If each restart accepts I flips, one extra scan confirms local optimality:

~~~text
Time per run = O((I+1)*(n+m))
Memory per run = O(n+m) including graph
                 O(n) auxiliary for partition/gains
~~~

Over r restarts:

~~~text
O(r*(I_max+1)*(n+m))
~~~

where `I_max` is the maximum flips accepted in any run. Storing the length-r best-so-far history uses O(r) space.

### Bounding I by Integer Weights

The Java code uses nonnegative integer `long` weights with total W≤`Long.MAX_VALUE`, accepting only strictly **positive** integer gains, so each flip increases score by at least 1. Since score lies in `[0,W]`:

~~~text
I <= W
~~~

This yields **O(r*(W+1)*(n+m))** in W. That is only **pseudopolynomial** under binary-encoded weights: W can be exponential in input bit length. Never call this algorithm strongly polynomial based on the W bound.

### Unweighted Graphs

When every edge has weight 1, W=m and flip count cannot exceed m. Thus one local search run has bound O((m+1)(n+m)), times r for r restarts. This bound is conservative yet shows finite termination cleanly.

### Incremental Gain Updates

Instead of scanning all edges after each flip, one can maintain a `gain` array and update only neighbors of the flipped vertex. With an appropriate priority structure, finding the best move can also be sped up. Still, updates and tie-breaks must be managed carefully so stale gains are never used.

**The demo prioritizes simplicity and correctness**, recomputing all gains for easy verification and proof alignment. It does not claim to be the fastest Max-Cut solver on massive graphs.

## 14. Java 17: Multi-Start Max-Cut Preserving the Best Solution

The complete program below provides:

- `Graph`: validates n≥1, vertex bounds, nonnegative `long` weights, no self-loops; accepts parallel edges as independent weighted edges; guards total weight overflow via `Math.addExact`.
- `score`: sums weights of edges whose endpoints lie on opposite sides.
- `localSearch`: clones the input partition; repeatedly applies the 1-flip with **largest positive gain**, breaking ties by smallest vertex ID; stops when no positive gain exists.
- `bestOfRandomStarts`: generates r partitions via `Random(seed)`, runs local search on each, tracks the best solution and best-so-far history.
- `Solution` and `Summary`: clone arrays in constructors and accessors so caller mutations cannot corrupt recorded incumbents.
- `exactMaxCut`: brute force for n≤20; never used on large inputs.
- `verifyAllSmallGraphs`: tests **every simple unweighted undirected graph** for n=1..5 and **every starting partition**, verifying local search against the brute-force oracle and the 1/2 bound.
- Includes weighted triangle, invalid inputs, and weight-overflow detection.

**Required filename: `MultiStartMaxCutDemo.java`.**

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public class MultiStartMaxCutDemo {

    public record Edge(int u, int v, long weight) {}

    public static final class Graph {
        private final int n;
        private final Edge[] edges;
        private final long totalWeight;

        public Graph(int n, Edge[] originalEdges) {
            if (n < 1) {
                throw new IllegalArgumentException(
                        "vertex count must be >= 1");
            }
            Objects.requireNonNull(originalEdges, "edges");
            this.n = n;
            this.edges = originalEdges.clone();

            long sum = 0L;
            for (Edge edge : edges) {
                Objects.requireNonNull(edge, "edge");

                if (edge.u() < 0 || edge.u() >= n
                        || edge.v() < 0 || edge.v() >= n) {
                    throw new IllegalArgumentException(
                            "vertex out of range");
                }
                if (edge.u() == edge.v()) {
                    throw new IllegalArgumentException(
                            "self-loop is not allowed");
                }
                if (edge.weight() < 0L) {
                    throw new IllegalArgumentException(
                            "negative weights are not supported");
                }

                sum = Math.addExact(sum, edge.weight());
            }
            this.totalWeight = sum;
        }
    }

    public record Solution(
            long score, boolean[] side, int flips) {

        public Solution {
            Objects.requireNonNull(side, "side");
            side = side.clone();
        }

        // Do not expose mutable internal arrays.
        @Override
        public boolean[] side() {
            return side.clone();
        }
    }

    public record Summary(
            Solution first, Solution best, long[] bestSoFar) {

        public Summary {
            Objects.requireNonNull(first, "first");
            Objects.requireNonNull(best, "best");
            bestSoFar = bestSoFar.clone();
        }

        @Override
        public long[] bestSoFar() {
            return bestSoFar.clone();
        }
    }

    private record Move(int vertex, long gain) {}

    private static void validatePartition(
            Graph graph, boolean[] side) {
        Objects.requireNonNull(graph, "graph");
        Objects.requireNonNull(side, "side");
        if (side.length != graph.n) {
            throw new IllegalArgumentException(
                    "partition length mismatch");
        }
    }

    public static long score(Graph graph, boolean[] side) {
        validatePartition(graph, side);
        long total = 0L;
        for (Edge edge : graph.edges) {
            if (side[edge.u()] != side[edge.v()]) {
                total = Math.addExact(total, edge.weight());
            }
        }
        return total;
    }

    // Compute gain for flipping every vertex in one edge scan.
    private static Move bestMove(Graph graph, boolean[] side) {
        long[] gain = new long[graph.n];
        for (Edge edge : graph.edges) {
            int u = edge.u();
            int v = edge.v();

            long delta = side[u] == side[v]
                    ? edge.weight() : -edge.weight();

            gain[u] = Math.addExact(gain[u], delta);
            gain[v] = Math.addExact(gain[v], delta);
        }

        // Deterministic tie-break: lower vertex id.
        int vertex = -1;
        long largestGain = 0L;
        for (int v = 0; v < graph.n; v++) {
            if (gain[v] > largestGain) {
                largestGain = gain[v];
                vertex = v;
            }
        }
        return new Move(vertex, largestGain);
    }

    public static Solution localSearch(
            Graph graph, boolean[] initial) {
        validatePartition(graph, initial);
        boolean[] side = initial.clone();
        long currentScore = score(graph, side);
        int flips = 0;

        while (true) {
            Move move = bestMove(graph, side);
            if (move.vertex() < 0) {
                break; // strict 1-flip local optimum
            }

            side[move.vertex()] = !side[move.vertex()];
            currentScore = Math.addExact(
                    currentScore, move.gain());
            flips++;
        }

        if (currentScore != score(graph, side)) {
            throw new AssertionError(
                    "incremental score mismatch");
        }
        return new Solution(currentScore, side, flips);
    }

    public static Summary bestOfRandomStarts(
            Graph graph, int restarts, long seed) {
        Objects.requireNonNull(graph, "graph");
        if (restarts < 1) {
            throw new IllegalArgumentException(
                    "restarts must be >= 1");
        }

        Random rng = new Random(seed);
        Solution first = null;
        Solution best = null;
        long[] history = new long[restarts];

        for (int run = 0; run < restarts; run++) {
            boolean[] start = new boolean[graph.n];
            for (int v = 0; v < graph.n; v++) {
                start[v] = rng.nextBoolean();
            }

            Solution candidate = localSearch(graph, start);
            if (first == null) {
                first = candidate;
            }
            if (best == null
                    || candidate.score() > best.score()) {
                best = candidate;
            }
            history[run] = best.score();
        }
        return new Summary(first, best, history);
    }

    // Exact oracle only for small n.
    public static long exactMaxCut(Graph graph) {
        Objects.requireNonNull(graph, "graph");
        if (graph.n > 20) {
            throw new IllegalArgumentException(
                    "exact oracle only supports n <= 20");
        }

        long best = 0L;
        int partitions = 1 << graph.n;
        for (int mask = 0; mask < partitions; mask++) {
            long value = 0L;
            for (Edge edge : graph.edges) {
                int u = (mask >>> edge.u()) & 1;
                int v = (mask >>> edge.v()) & 1;

                if (u != v) {
                    value = Math.addExact(
                            value, edge.weight());
                }
            }
            best = Math.max(best, value);
        }
        return best;
    }

    private static boolean[] partitionFromMask(
            int n, int mask) {
        boolean[] side = new boolean[n];
        for (int v = 0; v < n; v++) {
            side[v] = ((mask >>> v) & 1) == 1;
        }
        return side;
    }

    private static String bits(boolean[] side) {
        StringBuilder builder = new StringBuilder();
        for (boolean value : side) {
            builder.append(value ? '1' : '0');
        }
        return builder.toString();
    }

    private static String show(Solution s) {
        return "score=" + s.score()
                + ", flips=" + s.flips()
                + ", side=" + bits(s.side());
    }

    private static int[] verifyCycleStarts(Graph cycle) {
        int score4 = 0;
        int score6 = 0;
        for (int mask = 0; mask < 64; mask++) {
            Solution s = localSearch(
                    cycle, partitionFromMask(6, mask));

            if (s.score() == 4L) {
                score4++;
            } else if (s.score() == 6L) {
                score6++;
            } else {
                throw new AssertionError(
                        "unexpected cycle local optimum");
            }
        }

        if (score4 != 32 || score6 != 32) {
            throw new AssertionError(
                    "cycle outcome counts differ");
        }
        return new int[] {score4, score6};
    }

    // All 2^(n*(n-1)/2) simple graphs, and all 2^n starts,
    // for n=1..5; oracle does NOT use local-search gains.
    private static int[] verifyAllSmallGraphs() {
        int graphsChecked = 0;
        int startsChecked = 0;

        for (int n = 1; n <= 5; n++) {
            int possibleEdges = n * (n - 1) / 2;
            int graphMasks = 1 << possibleEdges;

            for (int mask = 0; mask < graphMasks; mask++) {
                List<Edge> edges = new ArrayList<>();
                int bitIndex = 0;

                for (int u = 0; u < n; u++) {
                    for (int v = u + 1; v < n; v++) {
                        if ((mask & (1 << bitIndex)) != 0) {
                            edges.add(new Edge(u, v, 1L));
                        }
                        bitIndex++;
                    }
                }

                Graph graph = new Graph(
                        n, edges.toArray(new Edge[0]));
                long optimum = exactMaxCut(graph);

                for (int startMask = 0;
                        startMask < (1 << n); startMask++) {
                    boolean[] initial = partitionFromMask(
                            n, startMask);
                    boolean[] before = initial.clone();

                    Solution result = localSearch(graph, initial);

                    // Only small unweighted graphs here:
                    // 2*score cannot overflow long.
                    if (!Arrays.equals(initial, before)
                            || result.score() > optimum
                            || 2L * result.score()
                               < graph.totalWeight
                            || result.score()
                               != score(graph, result.side())
                            || bestMove(graph, result.side())
                               .vertex() >= 0) {
                        throw new AssertionError(
                                "local-search invariant failed");
                    }
                    startsChecked++;
                }
                graphsChecked++;
            }
        }

        if (graphsChecked != 1099
                || startsChecked != 33866) {
            throw new AssertionError(
                    "wrong exhaustive counts");
        }
        return new int[] {
                graphsChecked, startsChecked
        };
    }

    public static void main(String[] args) {
        Graph cycle = new Graph(6, new Edge[] {
                new Edge(0, 1, 1L),
                new Edge(1, 2, 1L),
                new Edge(2, 3, 1L),
                new Edge(3, 4, 1L),
                new Edge(4, 5, 1L),
                new Edge(5, 0, 1L)
        });

        Solution bad = localSearch(cycle, new boolean[] {
                false, false, true, false, false, true
        });
        Solution good = localSearch(cycle, new boolean[] {
                false, true, false, true, false, true
        });
        Solution zeros = localSearch(cycle, new boolean[] {
                false, false, false, false, false, false
        });

        System.out.println("bad local: " + show(bad));
        System.out.println("alternating local: " + show(good));
        System.out.println("all-zero local: " + show(zeros));
        System.out.println(
                "cycle exact optimum = " + exactMaxCut(cycle));

        int[] cycleCounts = verifyCycleStarts(cycle);
        System.out.println(
                "cycle 64 starts: score4=" + cycleCounts[0]
                + ", score6=" + cycleCounts[1]);

        Summary a = bestOfRandomStarts(cycle, 24, 2026L);
        Summary b = bestOfRandomStarts(cycle, 24, 2026L);
        boolean replay = Arrays.equals(
                a.bestSoFar(), b.bestSoFar())
                && a.first().score() == b.first().score()
                && a.best().score() == b.best().score()
                && Arrays.equals(
                        a.best().side(), b.best().side());
        System.out.println("same seed replay = " + replay);

        System.out.println(
                "best >= first = "
                + (a.best().score() >= a.first().score()));
        System.out.println(
                "best <= exact = "
                + (a.best().score() <= exactMaxCut(cycle)));
        System.out.println(
                "best is 1-flip local optimum = "
                + (bestMove(cycle, a.best().side())
                   .vertex() == -1));

        boolean monotone = true;
        long[] history = a.bestSoFar();
        for (int i = 1; i < history.length; i++) {
            if (history[i] < history[i - 1]) {
                monotone = false;
            }
        }
        System.out.println(
                "incumbent nondecreasing = " + monotone);

        Graph weighted = new Graph(3, new Edge[] {
                new Edge(0, 1, 2L),
                new Edge(1, 2, 3L),
                new Edge(0, 2, 4L)
        });
        System.out.println(
                "weighted triangle: total="
                + weighted.totalWeight
                + ", exact=" + exactMaxCut(weighted));

        Graph single = new Graph(1, new Edge[0]);
        System.out.println(
                "single-vertex optimum = "
                + exactMaxCut(single));

        try {
            bestOfRandomStarts(cycle, 0, 2026L);
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "invalid restarts: " + error.getMessage());
        }

        try {
            new Graph(2, new Edge[] {
                    new Edge(0, 0, 1L)
            });
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "invalid edge: " + error.getMessage());
        }

        boolean overflowDetected = false;
        try {
            new Graph(2, new Edge[] {
                    new Edge(0, 1, Long.MAX_VALUE),
                    new Edge(0, 1, 1L)
            });
        } catch (ArithmeticException error) {
            overflowDetected = true;
        }
        System.out.println(
                "weight overflow detected = "
                + overflowDetected);

        int[] checked = verifyAllSmallGraphs();
        System.out.println(
                "all simple graphs n=1..5 = "
                + checked[0]);
        System.out.println(
                "all starting partitions checked = "
                + checked[1]);
        System.out.println("all checks passed = true");
    }
}
~~~

### Compiling and Running

~~~bash
javac MultiStartMaxCutDemo.java
java MultiStartMaxCutDemo
~~~

**Deterministic stdout:**

~~~text
bad local: score=4, flips=0, side=001001
alternating local: score=6, flips=0, side=010101
all-zero local: score=6, flips=3, side=101010
cycle exact optimum = 6
cycle 64 starts: score4=32, score6=32
same seed replay = true
best >= first = true
best <= exact = true
best is 1-flip local optimum = true
incumbent nondecreasing = true
weighted triangle: total=9, exact=7
single-vertex optimum = 0
invalid restarts: restarts must be >= 1
invalid edge: self-loop is not allowed
weight overflow detected = true
all simple graphs n=1..5 = 1099
all starting partitions checked = 33866
all checks passed = true
~~~

### Explaining the Tests in `main`

- `bad local` demonstrates a score-4 solution with **no positive 1-flip left**, yet below OPT=6.
- `alternating local` hits score=6 immediately from initialization.
- `all-zero local` confirms the improver actually performs three score-increasing steps.
- `cycle 64 starts` exhaustively checks all 6-bit initial states rather than sampling a few trials.
- `same seed replay` checks the **entire best-so-far history, first/best scores, and best partition** across two runs with the same seed. It does not prove cryptographic RNG or mathematical independence.
- `best >= first` and `incumbent nondecreasing` check the best-selection invariants.
- `best is 1-flip local optimum` confirms the 1/2 bound proof applies.
- `weighted triangle` tests nonnegative integer weights: total W=9 and optimum=7.
- Invalid inputs (`restarts=0` or self-loop) are rejected per contract.
- Total weight exceeding `long` is caught via `Math.addExact` instead of silent overflow.
- `all simple graphs ...` brute-forces **33,866 starting runs** across **1,099 small graphs**, checking validity, local optimality, exact scores, and the ≥W/2 bound.

### On Reproducibility

`new Random(2026L)` produces a seed-deterministic pseudorandom sequence in Java. Same seed and RNG call sequence yield reproducible outputs within the same implementation contract. Here the program prints only **invariant properties** rather than seed-dependent random scores, avoiding mistaking a single sample for a guarantee.

To preserve bit-exact outputs across environments/implementations, document the PRNG algorithm, version, and bit-mapping logic, or persist the sequence of initial partitions.

## 15. Exhaustive Testing and Best-Solution Oracles

A trustworthy test suite does not merely call `multiStart` a few times and admire a “large” cut.

### Brute-Force Max-Cut Oracle

With n vertices and sides 0/1, there are 2ⁿ partitions. Oracle:

~~~text
exactMaxCut(G):
    best = 0

    for every bitmask in [0, 2^n):
        cut = evaluateAllEdges(G,bitmask)
        best = max(best,cut)

    return best
~~~

This takes O(2ⁿ·m), unsuitable for large graphs, yet small enough for **independent verification** when n≤5.

### Enumerating All Unweighted Simple Graphs for n≤5

A simple undirected graph on n vertices has `n(n−1)/2` potential edges. Each edge is present or absent, giving:

~~~text
2^(n*(n-1)/2)
~~~

labeled graphs. Table:

| n | Labeled Simple Graphs | Initial Partitions per Graph |
| ---: | ---: | ---: |
| 1 | 1 | 2 |
| 2 | 2 | 4 |
| 3 | 8 | 8 |
| 4 | 64 | 16 |
| 5 | 1,024 | 32 |
| **Total** | **1,099** | **33,866 runs (summed across graphs)** |

For every graph and every initial partition:

1. Run local search and verify the input partition was not mutated.
2. Recompute cut score from the edge list and match `Solution.score()`.
3. Verify `score≤OPT` via brute force.
4. Verify `score≥W/2` (only when search reached a 1-flip local maximum).
5. Verify no vertex has gain>0.
6. Verify exact graph and trial counts.

The Java code executes all six check groups, finding zero discrepancies across all 33,866 enumerated trials.

### Why Exhaustive Small Testing Is Helpful Yet Not a General Proof

It catches many implementation bugs on small cases, including edgeless graphs, cliques, sparse structures, cycles, and disconnected graphs. Yet graphs with n>5 are not enumerated. The guarantee for all n comes from the **gain proof and inequality in Section 9**, not from test count.

### Testing the Best-So-Far Array

For maximization, `bestSoFar` must be **non-decreasing**. For minimization, it must be **non-increasing**. Testing incumbent monotonicity catches aliasing bugs, updating `best` with worse solutions, or reading scores of an object mutated after recording.

## 16. Selecting the Best Solution: Criteria and Evaluation Pitfalls

### Always Compare on the Same Objective Function

Suppose a scheduling problem minimizes tardiness under capacity constraints. If run A scores by total hours late while run B scores by count of late tasks, picking the smaller number directly is **meaningless**.

Before running multi-start, fix **one unified score**. When using constraint penalties, disclose weights and remember minimizing a penalty does not automatically guarantee feasibility.

### Best Observed Solution Is Not a Proof of Optimality

In maximization, an incumbent L satisfies:

~~~text
L <= OPT
~~~

L is a **lower bound on the optimal value** (if feasible). Proving L=OPT requires an **upper bound U** with U=L.

In minimization, an incumbent U satisfies:

~~~text
OPT <= U
~~~

U is an **upper bound** on the optimum; proving optimality requires a matching lower bound equal to U.

### Approximation Ratio for Nonnegative Objectives

For nonnegative maximization, an algorithm has ratio α (0<α≤1) when it guarantees:

~~~text
algorithmScore >= alpha * OPT
~~~

1-flip local-optimum Max-Cut has α=1/2. For minimization, approximation usually means `algorithmCost <= alpha * OPT` with α≥1 under appropriate assumptions; never reuse maximization's inequality direction verbatim.

If objectives can be negative, normalization or ratio interpretation may break down; state guarantees under explicit hypotheses.

### Handling Ties

When two partitions tie in cut score, keep the first seen. If an application needs solution diversity, store **multiple tied solutions** instead of a single `best`, noting higher memory usage and API changes. With multiple criteria, define lexicographic or Pareto ordering upfront.

## 17. Applying Multi-Start to Other Problems

### TSP and 2-opt

In the **Traveling Salesperson Problem**, a valid tour visits each city once and returns to the start. Generate random tours, improve with 2-opt, and select the tour of **minimum total length** across r runs.

Each tour after 2-opt may be a segment-reversal local minimum, not necessarily the global shortest tour. Validate distances and tours, especially in directed TSP where symmetric 2-opt delta formulas fail.

### Knapsack

A solution is a bitset of selected items with total weight at most capacity. Random initialization can exceed capacity if bits are drawn independently; use a repair step or valid constructor. Then apply swap/add/drop neighborhood moves and compare **total value**.

Never accept an overweight candidate just because its value is high.

### Scheduling and Routing

Initialize randomly or greedily over task orders, and improve via swap/insert. Preserve hard constraints like precedence, resource caps, shifts, or vehicle limits. If switching objectives from makespan to total lateness, update comparisons across runs consistently.

### Clustering and Multiple Local Minima

For example, k-means is sensitive to initial center placement. Run multiple initializations and pick the solution with smallest objective (within-cluster sum of squares in standard k-means). Handle empty clusters, stopping tolerances, and distinguish training objective best from generalization on held-out data.

### SAT and Local Search

A heuristic can walk assignments trying to maximize satisfied clauses. For exact SAT/UNSAT answers, a satisfying assignment is verified quickly; however, failing across many restarts **does not prove UNSAT**. Proving unsatisfiability requires an appropriate complete solver or proof certificate.

## 18. Comparing Multi-Start with Other Metaheuristics

| Technique | Core Mechanism | When to Consider |
| --- | --- | --- |
| Multi-start local search | Many independent x0, improve, pick best | Easy to implement, easy to parallelize, local search sensitive to starts |
| Iterated Local Search (ILS) | Perturb a local extremum, then re-improve | Want to explore around current good solutions |
| Simulated Annealing | Accept worsening steps probabilistically by temperature | Want to cross barriers without full resets |
| Tabu Search | Temporarily forbid recent moves/attributes | Prevent cycling and diversify search |
| GRASP | Randomized greedy construction + local search | Have a strong, tunable constructive heuristic |
| Genetic / Evolutionary | Population, crossover, mutation, selection | Want to combine traits across multiple solutions |
| Beam Search | Keep multiple top states per expansion layer | Space expands naturally step-by-step |
| Exact branch-and-bound | Upper/lower bounds prune search tree | Need proven optimality on tractable instances |

### How Does Multi-Start Differ from ILS?

In pure multi-start, starts are drawn afresh from an input-driven distribution rather than built from earlier solutions. In ILS, a local extremum is **perturbed** and re-improved, strongly coupling successive runs around the incumbent's neighborhood.

### Choosing the Right Approach

No single method wins on every problem. A strong baseline typically consists of:

1. A valid constructive heuristic.
2. A local search with clear neighborhood and stopping rules.
3. Multi-start with fixed seeds and budget.
4. Comparison against exact optima on small instances and strong baselines on large instances.

Add complex metaheuristics only when data shows the baseline fails quality or speed requirements.

## 19. Empirical Evaluation and Common Implementation Bugs

### Fair Experiment Design

When comparing two variants, hold fixed:

- The same input suite, including hard, extreme, and edge cases.
- The same objective function and feasibility verifier.
- The same relevant budget: objective evaluations, flips, or CPU/wall-clock time as appropriate.
- Multiple pre-chosen seeds, recording seeds and configurations for reproducibility.
- Full quality distributions: **best, median, mean, spread/percentiles**, not just the luckiest run.
- When exact OPT is known, report `OPT−score` for max or `score−OPT` for min; watch OPT=0 if using percentages.
- Separate initialization, improvement, and evaluation costs.
- Verify inputs are never mutated across restarts.

### Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reusing the exact same start across restarts | Repeats the same local extremum | Generate fresh starts |
| Re-seeding RNG with the same seed each run | Repeats identical random choices | Manage RNG state properly |
| Selecting candidate before feasibility check | May pick invalid solutions | Verify feasibility first |
| Using inconsistent scores across runs | “Best” is meaningless | One unified objective |
| Maximizing using `<` | Picks worse solutions | Fix comparison direction |
| Writing `best=current` then mutating `current` | Aliasing corrupts `best` | Deep copy |
| Accepting gain=0 moves indefinitely | Risks infinite cycling | Strict improvement or cycle guard |
| Skipping local-optimum check | Loses proven approximation bound | Run to completion or update guarantee |
| Using incremental score without cross-check | Accumulating drift bugs | Recompute full objective in tests |
| Calling “best of r” global optimum | Overclaiming | Call it incumbent; compare bounds |
| Comparing methods with one seed | Selection bias | Multiple seeds/instances |
| Comparing 100 restarts vs. 1 without counting time | Unfair comparison | Match total compute budget |
| Omitting repair cost | Overly optimistic speed | Measure full pipeline |
| Negative weights with Max-Cut 1/2 proof | Proof invalid | Enforce w≥0 |
| Allowing self-loops without adapting gain logic | Self-loops distort gain | Reject or define explicitly |
| Total weight `long` overflow | Wrong scores and `best` | `Math.addExact` / `BigInteger` |
| Testing only one simple graph | Misses general bugs | Small exhaustive + large random tests |
| Calling stagnant best-so-far “optimal” | Unproven | Label as heuristic cutoff |
| Switching min/max without updating tie/gap logic | Wrong comparisons | Write explicit comparators |
| Dependent restarts with independent p formula | Inflates probabilities | Verify independence hypotheses |

### Instances with Multiple Optima

Max-Cut is symmetric: flipping all bits 0↔1 yields the exact same cut. Hence **never assert exact partition array equality to decide correctness**, compare score and feasibility instead. Two distinct best partitions can both be valid and optimal.

### Security Considerations

`Random(seed)` is for reproducible tests, not unpredictability. Pick an appropriate RNG when unpredictability is required, though even a cryptographic RNG never turns local search into a global exact solver.

## 20. Practice Exercises and Checklist

### Exercises

1. Define feasible solution and objective for a maximization problem.
2. Write multi-start pseudocode with r runs and best-so-far tracking.
3. Convert the pseudocode to a **minimization** problem.
4. Prove best-so-far is non-decreasing in maximization.
5. Explain why copying the incumbent is required instead of aliasing a mutable array.
6. Contrast diversification and intensification with an example.
7. Given neighborhood N(x), define a local maximum.
8. Distinguish first improvement from best improvement.
9. Explain why strict improvement over a finite space guarantees termination.
10. Describe a cycle that accepting equal-score moves can cause.
11. Compute the cut score of partition `001001` on the 6-vertex cycle.
12. Compute the gain of each vertex in `001001`; verify none has gain>0.
13. Prove partition `010101` achieves cut=6 and is optimal.
14. Trace flips from `000000` to `101010`, recording every score.
15. Prove `gain(v)=uncut incident weight−cut incident weight`.
16. Prove every 1-flip local maximum has cut≥W/2 when w≥0.
17. Using OPT≤W, deduce the 1/2 approximation ratio.
18. Construct a flip-budgeted algorithm and explain why the local-optimum guarantee can fail.
19. Enumerate all 64 initial partitions of the 6-vertex cycle, counting 32 score-4 and 32 score-6 outcomes.
20. If each restart has probability p=1/2 of hitting optimum, compute the probability after 2, 4, and 10 independent runs.
21. Prove `P(max(X1,...,Xr)≤t)=F(t)^r`.
22. Write the corresponding formula for `min(X1,...,Xr)`.
23. Create two restarts with identical starts and explain why the independence formula fails.
24. Implement `bestOfRandomStarts` with a seed and keep-first tie-breaking.
25. Write a test asserting `bestScore[r+1]≥bestScore[r]`.
26. Verify the input partition is never modified after `localSearch`.
27. Fix a record returning a mutable array so callers cannot mutate the incumbent.
28. Compute exact Max-Cut via bitmasks for n≤12.
29. Enumerate all simple unweighted graphs for n=4 and compare local search with brute force.
30. Prove the counts 1,099 graphs and 33,866 starts for n=1..5.
31. Test single-vertex, edgeless, and two-component graphs.
32. Add a parallel edge of weight 3 and verify weights sum properly.
33. Pass a self-loop and verify the API rejects it.
34. Create two edges summing above `Long.MAX_VALUE` and verify overflow detection.
35. Analyze the time complexity of one gain scan over m edges.
36. Prove I≤W when gains are positive integers and score≤W.
37. Explain why O(r(W+1)(n+m)) is not strongly polynomial in weight bit-length.
38. Propose an incremental gain update after each flip avoiding full edge scans.
39. Apply multi-start to TSP with 2-opt, noting tour validity conditions.
40. Apply it to capacity-constrained Knapsack, noting repair before scoring.
41. Compare multi-start against ILS or simulated annealing.
42. Design an experiment table across multiple seeds and equal budgets reporting median/best.
43. Explain why a heuristic finding a best score without an upper bound U cannot claim optimality.
44. Add early stopping when upper bound U is known and `bestScore=U`.
45. Prove or refute “many restarts always find the optimum within a fixed trial count” when basin probability is tiny.

### Pre-Implementation Checklist

- Have you fixed **max vs. min**, objective, and validity checks?
- Does `initialize()` produce feasible, diverse starts?
- Are local search's neighborhood, tie-breaker, and stopping rule clear?
- Do you distinguish reaching a local optimum from budget cutoff?
- Is the best solution copied cleanly without aliasing?
- Are score, seed, budget, and algorithm version logged for reproducibility?
- Is there a test checking monotonicity of best-so-far in the optimization direction?
- Are initialization, improvement, evaluation, and repair costs all counted?
- If invoking best-of-r probabilities, do independence/distribution assumptions hold?
- Do you distinguish best observed solution from proven optimum?
- Have you verified against brute force on small cases and randomized tests on larger ones?
- When using Max-Cut 1/2, are weights nonnegative and did search reach a true 1-flip local maximum?
- Are unsupported input classes and budget exhaustion reported explicitly?
- Are experimental results reported across multiple seeds and matched budgets?

**Summary:** Multi-start is not magic that turns a heuristic into an exact algorithm. It organizes multiple cycles of **initialize → improve → compare → keep incumbent** to raise the chance of entering a good basin. The best-so-far invariant ensures chosen solution quality **never worsens** with extra restarts. With independent trials reaching threshold T with probability p, the chance of reaching T within r runs is `1−(1−p)^r`. In nonnegative Max-Cut, complete 1-flip local search also guarantees **at least 1/2 OPT**; taking the best across runs preserves that bound. In practice, what matters most remains **feasibility, consistent objectives, diverse starts, fair budgets, independent verification, and honest interpretation of guarantees**.
