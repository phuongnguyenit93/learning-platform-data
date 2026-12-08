# Simulated Annealing and Cooling Schedules

**Simulated annealing** (SA) is a randomized local search method for optimization problems, especially useful when the solution space is far too large to search exhaustively. Unlike greedy search that accepts only improving steps, SA **occasionally accepts steps that worsen the solution** with a probability depending on the degradation and a parameter called **temperature** `T`. At high temperature, the algorithm explores broadly; as temperature decreases, the algorithm gradually shifts toward exploiting good regions already found.

The hard part is not merely writing `exp(-delta/T)`. A proper implementation must define the **objective function**, **valid neighborhood**, **proposal distribution**, **acceptance rule**, **cooling schedule**, **time/step budget**, tracking the **best solution seen so far**, and **evaluating quality without confusing empirical runs with optimality guarantees**.

This lesson belongs to **Approximation and Heuristics**. The running example is the **Traveling Salesperson Problem (TSP)** on 9 cities with Manhattan distance and two-position swap moves. The Java 17+ program runs both **geometric** and **linear** cooling schedules, checks against a **40,320-tour brute-force oracle**, and includes reproducible test suites. The example shows both schedules can find the optimal tour on a small instance, yet **one must never infer that SA guarantees optimality on all instances**.

## 1. Optimization Model and States

Given a finite state space `S` of feasible solutions. We want to solve:

```text
minimize E(s),  s in S.
```

`E(s)` is often called the **energy** or **cost function** (*objective*). If a problem requires **maximizing score(s)**, one can convert it to `E(s)=-score(s)` to use the minimization rule consistently.

Examples:

| Problem | State s | Energy E(s) | Neighborhood |
| --- | --- | --- | --- |
| TSP | A city permutation | Total closed tour length | Swap two positions, reverse a segment (2-opt) |
| Scheduling | Job assignment | Total tardiness / penalties | Reorder jobs, move a job |
| Graph partitioning | Group assignment of vertices | Cut edge cost / penalties | Move a vertex to another group |
| Facility layout | Mapping objects to slots | Total distance / penalties | Swap two objects |

**Important:** States must satisfy constraints, or the neighbor generator / repair step must handle constraints explicitly. If `neighbor(s)` produces an invalid state yet evaluates energy and accepts it, the algorithm can return a “good solution” that does not solve the original problem.

### 1.1. Neighborhoods and Search-Space Structure

A transition from state s to s' is a **move**; the set of s' reachable from s is the **neighborhood** `N(s)`. For TSP, swapping two positions is a simple move: it preserves each city appearing once, keeping tour validity intact.

Questions to answer before writing SA:

- Does the move **preserve feasibility**?
- Can we reach every solution from every other solution in finitely many moves (is the neighborhood space **connected**)?
- Is the move proposal distribution **symmetric**? If not, the simple Metropolis formula may need adjustment to target a desired equilibrium distribution.
- How fast can cost be updated after a move?
- Should a starting city be anchored to avoid duplicate representations from tour rotations?

In the sample program, city `0` is always placed first; every move **swaps two distinct positions among indices 1 to n−1**. Swapping preserves permutations and can generate every remaining visiting order via a sequence of swaps, so the neighborhood is connected over tours anchored at 0.

## 2. The Metropolis Acceptance Rule

At step t, from current state s, a move proposes candidate s'. Set:

```text
delta = E(s') - E(s).
```

For **minimization** and positive temperature `T>0`:

```text
If delta <= 0: accept s' with probability 1.

If delta > 0:
  accept s' with probability
  p = exp(-delta/T).
```

That is:

```text
accept(s -> s', T) = min(1, exp(-(E(s')-E(s))/T)).
```

For `delta<=0`, we can directly return `true` without calling `exp` to avoid numerical issues. For `delta>0`, draw `u` uniformly from `[0,1)` and accept when `u<p`.

### 2.1. Why Sometimes Accept a Worse Step?

Greedy search can get stuck at a **local minimum**: no neighbor is better, even though a better solution exists elsewhere. To escape that basin, the algorithm may have to **temporarily increase cost** before descending into a deeper valley. At high T, SA readily accepts uphill moves; at low T, it behaves increasingly greedily.

This is an **exploration strategy**, not an automatic guarantee: if moves do not connect the space, or cooling is too fast before crossing energy barriers, the algorithm can still get trapped.

### 2.2. Probability Calculation Examples

For `delta=4`:

| Temperature T | Acceptance probability for uphill move `exp(-4/T)` |
| ---: | ---: |
| 8 | About `0.606531` |
| 2 | About `0.135335` |
| 1 | About `0.018316` |
| 0.5 | About `0.000335` |

When **delta is larger**, acceptance probability is smaller at the same T; when **T is larger**, acceptance probability is larger for the same `delta>0`.

If `delta=0`, equal-cost moves are accepted. If `delta<0`, improving moves are accepted deterministically. **Never use `exp(+delta/T)`** for minimization; flipping the sign raises the probability of accepting bad moves and exceeds 1 if uncapped.

### 2.3. Setting T=0 Requires a Separate Branch

The formula uses **positive** T. In the program, `Tmin=0.1` so division by 0 never occurs. If an algorithm wants to switch to greedy optimization when temperature reaches 0, define it explicitly:

```text
T <= 0:
  accept if delta<=0; otherwise reject.
```

Calling `Math.exp(-delta/0)` and relying on NaN/Infinity behavior is poor design. Using a positive `Tmin>0` and stopping after a fixed step count is simpler.

## 3. Current State vs. Best-Seen Solution

SA tracks at least two distinct states:

```text
current: the state currently being moved
best: the lowest-cost solution encountered so far
```

Because the algorithm **can accept worse moves**, after some steps:

```text
E(current) > E(best).
```

Returning only the final `current` can **lose a better solution found earlier**. Therefore, whenever an accepted state has lower energy than `best`, **clone** the solution into `best` and record its cost.

**Invariants:**

```text
E(best) <= E(current)
E(best) <= E(initial)
```

assuming `best` is updated whenever a better solution is found. `bestCost` is an **upper bound** on the optimal value for minimization, since it is the cost of an actual feasible solution found. It is **not** a lower bound and does not by itself prove proximity to optimum.

### 3.1. Reverting Properly on Rejection

For an in-place swap on an array:

1. Swap two positions in `current`.
2. Compute `candidateCost`.
3. Decide accept or reject using delta/T.
4. If **accepted**: update `currentCost`, and `best` if improved.
5. If **rejected**: **swap back** to restore the array to its pre-move state.

Forgetting step 5 mutates the array while leaving `currentCost` at the old value, corrupting everything afterward. The Java program below re-checks `cost(current)` and `cost(best)` to catch this bug.

## 4. “Temperature” Is Not an Arbitrary Physical Unit

T in SA is a numerical parameter on the **same scale as objective deltas**: in `p=exp(-delta/T)`, the ratio `delta/T` must be dimensionless. Multiplying all costs by 100 while keeping T fixed drastically changes acceptance probabilities.

For instance, if energy is total **meters of path**, T scales with meters. If energy is **constraint violation count**, T must be calibrated to typical violation changes. Never copy `T0=100` from another problem assuming it fits.

### 4.1. Calibrating T0 from Typical Cost Increases

Suppose a typical uphill move increases cost by `delta0>0` and we want an initial acceptance probability around `p0`, with `0<p0<1`:

```text
p0 = exp(-delta0/T0)

ln(p0) = -delta0/T0

T0 = -delta0/ln(p0).
```

With:

```text
delta0=8, p0=0.8

T0 = -8/ln(0.8)
   ≈ 35.851.
```

At this temperature, **a specific move increasing cost by exactly 8** is accepted with probability 0.8. It does not mean **80% of all moves** are accepted: overall acceptance also depends on the delta distribution, improving/neutral moves, and the current state.

**Choosing delta0:** one can sample valid moves from several initial states, inspect positive deltas, and pick a statistic like the median or a percentile. If almost no uphill moves exist, this calibration lacks data and another rule is needed.

## 5. What Is a Cooling Schedule?

A **cooling schedule** is a function specifying temperature `T(t)` at step t. A schedule must specify:

- `T0`: starting temperature;
- `Tmin`: ending temperature, usually **positive**;
- `N`: total number of **move proposals**, or number of temperature levels times moves per level;
- Formula `T(t)` or observation-driven adjustment rule;
- Stopping criterion and whether **reheating** is used.

Two programs both saying “alpha=0.99” can behave completely differently if one cools **every move** while the other cools **every 100 moves**.

### 5.1. Geometric Cooling

Common form:

```text
T(t) = T0 * alpha^t,  0<alpha<1.
```

With exact step count `N>=2` indexed `t=0..N−1`, wanting step 0 at T0 and the final step at Tmin, pick:

```text
alpha = (Tmin/T0)^(1/(N-1)).

T(t) = T0 * exp( ln(Tmin/T0) * t/(N-1) ).
```

This is the formula used in Java. `T(t)` stays positive, shrinking by a constant **multiplicative factor** rather than subtracting a fixed amount each step.

**Example:** `T0=100`, `Tmin=1`, `N=5`:

```text
alpha=(1/100)^(1/4) ≈ 0.316228.

T(0)=100
T(1)≈31.623
T(2)=10
T(3)≈3.162
T(4)=1.
```

### 5.2. Linear Cooling

With the same endpoints:

```text
T(t) = T0 + (Tmin-T0)*t/(N-1),
t=0..N-1.
```

The absolute drop per step is `(T0−Tmin)/(N−1)`. Writing `T(t)=T0−beta*t` without bounding steps can let T go negative, requiring stopping or clamping by contract. In the Java example, the last step lands **exactly at positive Tmin**, so negative T never occurs.

**Example:** `T0=100`, `Tmin=1`, `N=5`:

```text
T(0)=100
T(1)=75.25
T(2)=50.5
T(3)=25.75
T(4)=1.
```

Even with identical `T0`, `Tmin`, `N`, geometric and linear cooling **do not share intermediate temperatures**. When `T0>>Tmin`, linear cooling stays warmer across most of the middle phase than geometric cooling matched to the same endpoints.

### 5.3. Logarithmic Cooling

A slow schedule often discussed in theory:

```text
T(t)=c/log(t+t0)
```

with `t0>1`, `c>0`. It decays very slowly as t grows. Certain **asymptotic convergence theorems** for simulated annealing on finite state spaces use cooling schedules around `c/log(t)`, subject to assumptions on state connectivity, proposal probabilities, **constant c sufficiently large relative to energy barriers**, and appropriate Markov chain properties.

**Never** write “log cooling always finds the optimum in N steps”. Those theorems concern the **limit as time approaches infinity** under specific mathematical hypotheses; they give no practical finite deadline and do not apply automatically to arbitrary c or neighborhoods.

### 5.4. Multi-Level, Adaptive, and Reheating Schedules

Practical variants may:

- Hold temperature constant for L moves before cooling.
- Try **increasing L** at low T to search promising regions thoroughly.
- Monitor uphill acceptance rate to adjust cooling speed.
- **Reheat** after L steps without improvement, then resume cooling.
- Use multiple random starts (*multi-start*) and keep the global best.
- Mix multiple neighborhoods: swap, insert, reverse, 2-opt.

These strategies can work well on specific problems, yet **no parameter set is optimal for all problems**. With an adaptive schedule, document feedback variables, adjustment bounds, and stopping rules; properties of fixed geometric schedules do not carry over directly to adaptive ones.

## 6. Choosing a Schedule Under a Budget

Suppose the budget allows only `N=2000` move proposals. One must choose:

1. **Cost evaluation complexity:** how expensive is one move proposal?
2. **T0:** high enough to cross necessary barriers, not so high as to waste budget on random walking.
3. **Tmin:** low enough to approximate greedy descent, still positive for standard Metropolis.
4. **N:** balance solution quality and execution time.
5. **Schedule:** geometric drops rapidly into low temperatures; linear stays relatively hot until late when endpoints are far apart.
6. **Restart count and seeds:** a single run depends strongly on its initial basin. Run multiple seeds when time permits.

For the sample TSP instance:

```text
delta0 = 8
p0 = 0.8
T0 ≈ 35.851
Tmin = 0.1
N = 2000

t = 0 ... 1999
```

At midpoint step 1000, illustrative temperatures:

```text
GEOMETRIC ≈ 1.891
LINEAR    ≈ 17.967.
```

Because linear cooling stays much hotter midway, uphill moves are accepted more often for the same delta. That is a **consequence of the two formulas**, not a claim that linear cooling is always better; staying too hot can wander randomly and hurt the final state, even though best-so-far is preserved.

### 6.1. Do Not Pick Alpha Without Considering N

If geometric cooling uses `alpha=0.99`:

```text
T(100)=T0*0.99^100 ≈ 0.366*T0
T(1000)=T0*0.99^1000 ≈ 0.000043*T0.
```

Such a schedule freezes almost completely long before a 10,000-step budget ends. Conversely, `alpha=0.9999` stays very hot after 1,000 steps. Therefore **design from T0, Tmin, N** and derive alpha, instead of copying alpha from an unrelated example.

## 7. TSP Example: State, Energy, and Neighbors

Given n cities with integer coordinates `(x_i,y_i)` and **Manhattan** distance:

```text
d(i,j)=|x_i-x_j|+|y_i-y_j|.
```

A state is a permutation `tour=[v0,v1,...,v(n-1)]`; the tour is **closed**, so the return edge to the first city must be included:

```text
E(tour) =
    d(v0,v1)+d(v1,v2)+...+
    d(v(n-2),v(n-1))+d(v(n-1),v0).
```

4-city square of side 2 example:

```text
(0,0),(2,0),(2,2),(0,2)

Tour [0,1,2,3]:
  2+2+2+2 = 8.

Tour [0,2,1,3]:
  4+2+4+2 = 12.
```

Forgetting the return edge optimizes a **Hamiltonian path**, not a TSP tour—changing the problem.

### 7.1. Anchoring City 0

A cycle has no unique geometric starting city. The code always anchors **city 0 at index 0** to avoid cyclic-shift duplicates. Because Manhattan distance is symmetric, reversing a tour yields the same cost; the code **does not eliminate** reversal duplicates, which causes no error and simply checks equivalent tours in the brute-force oracle.

For n=9, after anchoring city 0 there remain:

```text
(n-1)! = 8! = 40320
```

visiting orders. The code enumerates all of them to get the **true optimum** for the small instance. For large n, `(n-1)!` is prohibitive, so simulated annealing serves to find a good solution within budget.

### 7.2. Swapping Two Distinct Indices

The code picks two **distinct indices** uniformly in `1..n−1` and swaps them. This move:

- Keeps array length unchanged.
- Never drops or duplicates a city.
- Keeps city 0 anchored at index 0.
- Undoes itself with the exact same swap on rejection.
- Has a symmetric proposal distribution between swap-adjacent tours.
- Connects all permutations of the n−1 positions via sequences of swaps.

Since n≥3, there are always at least two distinct positions to swap. Java picks `i` uniformly from `1..n−1`, then `j` uniformly among the **remaining positions**, avoiding a “retry until j≠i” loop while keeping a uniform valid pair distribution.

### 7.3. Swap vs. 2-opt

**Swap** exchanges two cities in the visiting order. **2-opt** picks two edges and reverses a segment to uncross/reconnect the tour. Different neighborhoods yield different local landscapes; **do not apply 2-opt's delta formula** to swap moves.

The demo recomputes full tour cost in `O(n)` after each swap for clarity and correctness. Incremental delta over affected edges can reach `O(1)` for suitable moves and cost functions, provided adjacent positions, wrap-around edges, and double-counted edges are handled carefully. When teaching SA mechanics, crystal-clear correctness beats error-prone delta optimizations.

## 8. Simulated Annealing Pseudocode Preserving Best

```text
SIMULATED_ANNEALING(initial, N, T0, Tmin, schedule):
    current = copy(initial)
    currentCost = E(current)
    best = copy(current)
    bestCost = currentCost

    for t=0..N-1:
        T = schedule(t,T0,Tmin,N)
        candidate = randomValidNeighbor(current)
        candidateCost = E(candidate)
        delta = candidateCost - currentCost

        if delta<=0:
            accept = true
        else:
            u = Uniform[0,1)
            accept = (u < exp(-delta/T))

        if accept:
            current = candidate
            currentCost = candidateCost
            if currentCost < bestCost:
                best = copy(current)
                bestCost = currentCost

    return best, bestCost
```

Key points:

- `current` is the exploration state; `best` is the **returned result**.
- Initial state must be **feasible**; moves must preserve feasibility.
- With fixed `N`, the algorithm halts after exactly N proposals, possibly before reaching optimality.
- Never accept a move merely because it was not proposed before.
- With **in-place moves**, roll back changes on rejection instead of leaving candidate in `current`.
- When the objective combines weighted components, understand how delta and T scale.

## 9. Metropolis, Boltzmann Distribution, and Theoretical Scope

At a **fixed temperature** T>0, finite state space, and **symmetric** neighbor proposals `q(s→s')=q(s'→s)`, the Metropolis rule satisfies detailed balance with the Gibbs/Boltzmann distribution:

```text
pi_T(s) =
    exp(-E(s)/T) / Z(T),

Z(T) = sum_{x in S} exp(-E(x)/T).
```

Interpretation: low-energy states carry higher weight; as T shrinks, probability mass concentrates near optimal states. Under proper connectivity and Markov chain conditions, this is the stationary distribution when T is held fixed long enough.

Pairwise detailed-balance check:

```text
If E(s')>E(s):

accept(s->s')=exp(-(E(s')-E(s))/T)
accept(s'->s)=1.
```

Multiplying by `exp(-E/T)`, probability flow balances across both directions because:

```text
exp(-E(s)/T) * exp(-(E(s')-E(s))/T)
    = exp(-E(s')/T).
```

**Crucial limitation:** An algorithm lowering T over time is **not** a time-homogeneous Markov chain at fixed T. “Gibbs concentration near optimum” does not prove that an arbitrary 2,000-step cooling schedule finds the optimum. Logarithmic cooling has asymptotic convergence theorems under specific assumptions; geometric/linear schedules are empirical tools and **carry no finite-time optimality guarantee**.

### 9.1. Connectivity and Invariance

If the neighborhood splits solution space into disconnected components, SA cannot reach an optimum in another component regardless of how high T is. High T only helps **accept proposed moves**, never inventing moves the generator cannot propose.

If the proposal distribution is **asymmetric**, targeting the Gibbs distribution requires a Metropolis–Hastings acceptance ratio with proposal probabilities rather than `exp(-delta/T)` alone. In heuristic practice, asymmetric moves may be used without aiming for exact sampling, yet invoking Gibbs/detailed-balance theorems requires checking the hypotheses.

## 10. Logging Diagnostics to Understand Cooling

Each SA run should collect:

| Metric | Meaning | Do Not Mistake For |
| --- | --- | --- |
| `initialCost` | Starting tour cost | Optimal cost |
| `current/finalCost` | Final state's cost | Best solution encountered |
| `bestCost` | Lowest cost seen across run | Optimal value without an oracle |
| `accepted/N` | Fraction of **all moves accepted** | Optimality probability |
| `uphillAccepted/uphillProposed` | Fraction of uphill proposals accepted | A constant across all temperatures |
| `bestImprovements` | Count of times `best` improved | Number of global minima |
| `temperature(t)` | Prescribed schedule temperature | Measured data thermodynamics |

To compare schedules fairly, keep **the same cost model, city set, proposal count, and seed/trial count**, reporting distributions across multiple seeds rather than cherry-picking one winning run.

**Reading ratios accurately:** `accepted/N` includes improving and neutral moves; `uphillAccepted/uphillProposed` has **only cost-increasing proposals** in its denominator. Both ratios can differ greatly and do not directly estimate the calibrated `p0`, since temperature and the delta distribution evolve across steps.

### 10.1. Choosing Stopping Rules

Common choices:

- Fixed budget of **N proposals**, easy to compare and time-bound.
- Stop upon reaching `Tmin` or a fixed number of temperature levels.
- Stop if `best` fails to improve for L moves, though this **does not prove optimality**.
- Stop upon meeting a verified target threshold or matching a valid lower bound.
- Run multiple restarts and keep the overall best when budget permits.

In the Java code, there are exactly `N=2000` proposals per schedule, with no early exit and no reheating.

## 11. Complete Java 17+: Geometric vs. Linear Cooling on TSP

Save the program as **`SimulatedAnnealingCoolingDemo.java`**. Each state is a closed tour over 9 cities with **Manhattan distance**. The program:

- Initializes tours via Fisher–Yates with city 0 anchored.
- Computes exact total cost as `long`.
- Uses Metropolis acceptance for uphill moves.
- Stores `bestTour` independently of `current`.
- Implements geometric and linear cooling with identical start, end, and step count.
- Calibrates T0 from `delta0=8` and target probability `p0=0.8`.
- Exhaustively enumerates 8! = **40,320** visiting orders to find the small instance's optimum as an oracle.
- Cross-checks 1,000 random tours with two cost functions and 120 SA runs, verifying tours stay valid and never beat the true optimum.
- Re-runs with the same seed to verify reproducibility; **never uses one fixed seed to claim the algorithm excels on all cases**.

The `anneal` routine requires **n≥3** cities, with city 0 anchored first and remaining indices appearing once each. Coordinates are small integers; distance subtractions cast to `long` first to prevent `int` overflow. `cost` recomputes in `O(n)` per proposal; delta optimization is omitted here.

```java
import java.util.*;

public class SimulatedAnnealingCoolingDemo {
    record Point(int x, int y) {}
    enum Schedule { GEOMETRIC, LINEAR }

    static final Point[] CITIES = {
            new Point(0, 0), new Point(4, 1),
            new Point(7, 0), new Point(9, 4),
            new Point(7, 8), new Point(3, 7),
            new Point(0, 6), new Point(2, 4),
            new Point(5, 3)
    };

    static long distance(Point a, Point b) {
        return Math.abs((long) a.x() - b.x())
                + Math.abs((long) a.y() - b.y());
    }

    static long cost(Point[] points, int[] tour) {
        long total = 0;
        for (int i = 0; i < tour.length; i++) {
            int j = (i + 1) % tour.length;
            total += distance(points[tour[i]], points[tour[j]]);
        }
        return total;
    }

    static void validate(Point[] points, int[] tour) {
        if (points.length != tour.length || tour.length < 3
                || tour[0] != 0) {
            throw new IllegalArgumentException(
                    "Tour must anchor city 0 and have >=3 cities");
        }
        boolean[] seen = new boolean[tour.length];
        for (int v : tour) {
            if (v < 0 || v >= tour.length || seen[v]) {
                throw new IllegalArgumentException("Invalid permutation");
            }
            seen[v] = true;
        }
    }

    static int[] randomTour(int n, SplittableRandom rng) {
        int[] tour = new int[n];
        for (int i = 0; i < n; i++) tour[i] = i;
        for (int i = n - 1; i > 1; i--) {
            int j = 1 + rng.nextInt(i);
            swap(tour, i, j);
        }
        return tour;
    }

    static void swap(int[] a, int i, int j) {
        int t = a[i]; a[i] = a[j]; a[j] = t;
    }

    static double initialTemperature(
            double uphillIncrease, double targetAcceptance) {
        if (!(uphillIncrease > 0.0)
                || !(targetAcceptance > 0.0)
                || !(targetAcceptance < 1.0)) {
            throw new IllegalArgumentException("Bad calibration");
        }
        return -uphillIncrease / Math.log(targetAcceptance);
    }

    static double temperature(
            Schedule schedule, double start, double end,
            int step, int steps) {
        if (!(start > end) || !(end > 0)
                || steps < 2 || step < 0 || step >= steps) {
            throw new IllegalArgumentException("Invalid schedule");
        }
        double fraction = (double) step / (steps - 1);
        return switch (schedule) {
            case GEOMETRIC -> start
                    * Math.exp(Math.log(end / start) * fraction);
            case LINEAR -> start + (end - start) * fraction;
        };
    }

    record Result(
            long initialCost, long finalCost, long bestCost,
            int accepted, int uphillProposed, int uphillAccepted,
            int bestImprovements, int[] bestTour) {}

    static Result anneal(
            Point[] points, int[] initialTour,
            Schedule schedule, double start, double end,
            int steps, SplittableRandom rng) {
        Objects.requireNonNull(rng);
        validate(points, initialTour);
        int[] current = initialTour.clone();
        int[] best = current.clone();
        long currentCost = cost(points, current);
        long initialCost = currentCost, bestCost = currentCost;
        int accepted = 0, uphillProposed = 0;
        int uphillAccepted = 0, bestImprovements = 0;
        int n = current.length;

        for (int step = 0; step < steps; step++) {
            double temp = temperature(
                    schedule, start, end, step, steps);
            int i = 1 + rng.nextInt(n - 1);
            int j = 1 + rng.nextInt(n - 2);
            if (j >= i) j++; // choose a distinct index uniformly
            swap(current, i, j);
            long candidateCost = cost(points, current);
            long delta = candidateCost - currentCost;
            if (delta > 0) uphillProposed++;

            boolean take = delta <= 0
                    || rng.nextDouble()
                    < Math.exp(-((double) delta) / temp);
            if (take) {
                accepted++;
                if (delta > 0) uphillAccepted++;
                currentCost = candidateCost;
                if (currentCost < bestCost) {
                    bestCost = currentCost;
                    best = current.clone();
                    bestImprovements++;
                }
            } else {
                swap(current, i, j); // roll back rejected move
            }
        }

        validate(points, best);
        validate(points, current);
        if (cost(points, current) != currentCost
                || cost(points, best) != bestCost
                || bestCost > currentCost
                || bestCost > initialCost) {
            throw new AssertionError("Broken annealing invariant");
        }
        return new Result(
                initialCost, currentCost, bestCost,
                accepted, uphillProposed, uphillAccepted,
                bestImprovements, best);
    }

    record Exact(long optimum, long tourCount) {}
    static class ExactState {
        long minimum = Long.MAX_VALUE;
        long count;
    }

    // Independent exhaustive oracle, fixing city 0 as the start.
    static void enumerate(
            Point[] points, boolean[] used,
            int last, int depth, long prefix,
            ExactState state) {
        if (depth == points.length) {
            state.count++;
            long closed = prefix
                    + distance(points[last], points[0]);
            state.minimum = Math.min(state.minimum, closed);
            return;
        }
        for (int next = 1; next < points.length; next++) {
            if (!used[next]) {
                used[next] = true;
                enumerate(points, used, next, depth + 1,
                        prefix + distance(points[last],
                                points[next]), state);
                used[next] = false;
            }
        }
    }

    static Exact exactOptimum(Point[] points) {
        ExactState state = new ExactState();
        boolean[] used = new boolean[points.length];
        used[0] = true;
        enumerate(points, used, 0, 1, 0L, state);
        return new Exact(state.minimum, state.count);
    }

    static long independentCost(Point[] points, int[] tour) {
        long[][] distanceTable = new long[points.length][points.length];
        for (int i = 0; i < points.length; i++) {
            for (int j = 0; j < points.length; j++) {
                distanceTable[i][j] = distance(points[i], points[j]);
            }
        }
        long total = distanceTable[tour[tour.length - 1]][tour[0]];
        for (int i = 1; i < tour.length; i++) {
            total += distanceTable[tour[i - 1]][tour[i]];
        }
        return total;
    }

    static void selfTest(
            Point[] points, double start, double end, int steps,
            Exact exact) {
        Point[] square = {
                new Point(0, 0), new Point(2, 0),
                new Point(2, 2), new Point(0, 2)
        };
        if (cost(square, new int[] {0, 1, 2, 3}) != 8
                || cost(square, new int[] {0, 2, 1, 3}) != 12) {
            throw new AssertionError("Hand-calculated route cost");
        }

        for (Schedule schedule : Schedule.values()) {
            double previous = Double.POSITIVE_INFINITY;
            for (int t = 0; t < steps; t++) {
                double temp = temperature(
                        schedule, start, end, t, steps);
                if (!(temp > 0) || temp > previous + 1e-10) {
                    throw new AssertionError("Cooling not monotone");
                }
                if (t == 0 && Math.abs(temp - start) > 1e-9
                        || t == steps - 1
                        && Math.abs(temp - end) > 1e-9) {
                    throw new AssertionError("Cooling endpoint mismatch");
                }
                previous = temp;
            }
        }
        if (!(Math.exp(-8.0 / end)
                < Math.exp(-8.0 / start))
                || Math.abs(
                        Math.exp(-8.0
                                / initialTemperature(8, 0.8))
                                - 0.8) > 1e-12) {
            throw new AssertionError("Metropolis probability");
        }

        SplittableRandom rng = new SplittableRandom(51777);
        for (int t = 0; t < 1000; t++) {
            int[] tour = randomTour(points.length, rng);
            validate(points, tour);
            if (cost(points, tour) != independentCost(points, tour)) {
                throw new AssertionError("Route cost discrepancy");
            }
        }

        if (exact.tourCount() != 40320) {
            throw new AssertionError("Oracle did not enumerate 8!");
        }
        for (int t = 0; t < 60; t++) {
            int[] tour = randomTour(points.length, rng);
            for (Schedule schedule : Schedule.values()) {
                Result result = anneal(points, tour, schedule,
                        start, end, steps,
                        new SplittableRandom(10000L + t));
                if (result.bestCost() < exact.optimum()
                        || result.bestCost() > result.initialCost()
                        || result.uphillAccepted()
                        > result.uphillProposed()) {
                    throw new AssertionError(
                            "Optimization or counter inconsistency");
                }
            }
        }
        System.out.println(
                "QA: PASS (40320 exact tours, 1000 route checks, "
                + "120 annealing runs)");
    }

    static void show(String name, Result result, long optimum,
                     int steps) {
        System.out.println(name + ": initial="
                + result.initialCost() + ", final="
                + result.finalCost() + ", best="
                + result.bestCost() + ", gap="
                + (result.bestCost() - optimum)
                + ", accepted=" + result.accepted() + "/" + steps
                + ", uphill=" + result.uphillAccepted()
                + "/" + result.uphillProposed());
        System.out.println(name + " best route: "
                + Arrays.toString(result.bestTour()));
    }

    public static void main(String[] args) {
        int steps = 2000;
        double targetAcceptance = 0.8;
        double start = initialTemperature(8, targetAcceptance);
        double end = 0.1;
        Exact exact = exactOptimum(CITIES);
        int[] startTour = randomTour(
                CITIES.length, new SplittableRandom(20261110L));
        System.out.println(
                "TSP: cities=" + CITIES.length
                + ", exactOptimum=" + exact.optimum()
                + ", exactTours=" + exact.tourCount());
        System.out.println("Initial route: "
                + Arrays.toString(startTour)
                + ", cost=" + cost(CITIES, startTour));
        System.out.printf(Locale.ROOT,
                "Calibration: uphillDelta=8, target=0.8, T0=%.3f, "
                + "Tmin=%.1f, steps=%d%n", start, end, steps);
        System.out.printf(Locale.ROOT,
                "Schedule midpoint temperatures: "
                + "geometric=%.3f, linear=%.3f%n",
                temperature(Schedule.GEOMETRIC,
                        start, end, steps / 2, steps),
                temperature(Schedule.LINEAR,
                        start, end, steps / 2, steps));

        Result geometric = anneal(
                CITIES, startTour, Schedule.GEOMETRIC,
                start, end, steps,
                new SplittableRandom(77231));
        Result linear = anneal(
                CITIES, startTour, Schedule.LINEAR,
                start, end, steps,
                new SplittableRandom(77231));
        show("GEOMETRIC", geometric, exact.optimum(), steps);
        show("LINEAR", linear, exact.optimum(), steps);

        Result repeat = anneal(
                CITIES, startTour, Schedule.GEOMETRIC,
                start, end, steps,
                new SplittableRandom(77231));
        boolean reproducible =
                repeat.bestCost() == geometric.bestCost()
                && repeat.finalCost() == geometric.finalCost()
                && repeat.accepted() == geometric.accepted()
                && Arrays.equals(repeat.bestTour(),
                        geometric.bestTour());
        System.out.println("Same-seed reproducible: " + reproducible);
        if (!reproducible) {
            throw new AssertionError("Seed reproducibility");
        }
        selfTest(CITIES, start, end, steps, exact);
    }
}
```

### 11.1. Compiling and Running

Requires JDK 17 or higher:

```bash
javac SimulatedAnnealingCoolingDemo.java
java SimulatedAnnealingCoolingDemo
```

**Exact stdout with the program's seeds:**

```text
TSP: cities=9, exactOptimum=44, exactTours=40320
Initial route: [0, 5, 8, 3, 6, 2, 1, 7, 4], cost=78
Calibration: uphillDelta=8, target=0.8, T0=35.851, Tmin=0.1, steps=2000
Schedule midpoint temperatures: geometric=1.891, linear=17.967
GEOMETRIC: initial=78, final=44, best=44, gap=0, accepted=698/2000, uphill=270/1572
GEOMETRIC best route: [0, 7, 8, 1, 2, 3, 4, 5, 6]
LINEAR: initial=78, final=44, best=44, gap=0, accepted=1502/2000, uphill=589/1087
LINEAR best route: [0, 1, 8, 2, 3, 4, 5, 6, 7]
Same-seed reproducible: true
QA: PASS (40320 exact tours, 1000 route checks, 120 annealing runs)
```

### 11.2. Interpreting the Results

**`exactOptimum=44`:** The independent oracle enumerates all 40,320 remaining orders after anchoring city 0, adds the return edge to 0, and finds minimum cost **44**. Reversing a tour yields another representation of the same cost, without affecting the minimum.

**`Initial...cost=78`:** Both schedules share the same random starting tour and 2,000 moves, making the comparison fair on initial state and step count. Still, results depend on the seed and instance, so one comparison cannot declare an overall winner.

**`T0=35.851`:** Based on typical uphill increase 8 and target probability 0.8. This is a **calibration for one delta**, not the overall acceptance rate across the run.

**`midpoint`:** Geometric is around 1.891 at midpoint, while linear is around 17.967. Thus linear cooling tends to accept more uphill moves midway when other factors are equal.

**`GEOMETRIC`:** Accepted 698 of 2,000 proposals, including 270 uphill moves accepted out of 1,572 uphill proposals. Final tour is also best, cost 44; **gap=0 is known true only because of the oracle**.

**`LINEAR`:** Accepted 1,502 of 2,000 proposals, with 589 uphill accepted out of 1,087 uphill proposals. Best costs 44; an equivalent optimal tour in a different visiting order. Linear had a higher acceptance rate in **this particular run**, not proof it always beats geometric for every dataset or budget.

**`Same-seed reproducible=true`:** Given the same initial tour, schedule, step count, and PRNG seed, outputs match identically. Fixed seeds are for **debugging and testing**, not probabilistic or cryptographic claims.

**`QA PASS`:** Square route costs checked by hand (8 and 12), both schedules positive, monotone non-increasing, and matching endpoints; calibration formula matches `exp(-8/T0)=0.8`; 1,000 tours cross-checked by two cost calculators; 120 annealing runs verified best between optimum and initial, valid witness, consistent uphill counters. None of these checks claim **every run** achieves gap=0.

## 12. Complexity Analysis

Let n be the number of cities and N be the number of SA move proposals.

In the **demo program**:

| Component | Time | Space |
| --- | --- | --- |
| Generate initial tour | `O(n)` Fisher–Yates | `O(n)` |
| Propose two-position swap | `O(1)` | `O(1)` |
| Recompute full tour cost | `O(n)` | `O(1)` |
| One Metropolis step | `O(n)` due to E recomputation | `O(1)`, excluding `best` clone on improvement |
| N annealing steps | `O(N*n)` | `O(n)` for `current`/`best` |
| Brute-force oracle | Factorial in n, around `O(n!)` over permutations | `O(n)` stack/visited |
| Test harness | Scales with test count; not part of production SA cost | Harness-dependent |

`enumerate` accumulates edges incrementally in DFS and closes the tour at leaves; permutation tree size is factorial. It exists solely to **verify n=9**, not as part of SA for large n.

If computing **swap delta using affected edges**, a move can update cost in `O(1)` for TSP under suitable structures/conditions since only a few edges change. Then annealing after initialization approaches `O(N+n)`, provided adjacent swaps and wrap-around edges are handled properly; never apply that bound to code **recomputing in O(n)**.

### 12.1. Quality Optimization vs. Theoretical Bounds

SA in N steps bounds runtime by move count, yet **has no general approximation ratio** like “always ≤1.1×optimum” on all problems just from using geometric or linear cooling. To get a proven approximation guarantee, use an algorithm designed for the specific problem with a theorem. Seeing `bestCost=44` equal OPT on a small instance is an oracle observation, **not an SA theorem**.

## 13. Proving the Program's Invariants

### 13.1. Tour Validity

Initial tour is a permutation with city 0 first. Swapping two positions in `1..n−1` preserves the multiset of elements and never moves city 0. On rejection, swapping back restores the previous tour. By induction on steps, `current` is always a valid tour.

### 13.2. Current Cost Matches Tour

Initialized `currentCost=cost(current)`. When accepted, `candidateCost` is computed from the post-swap tour and assigned to `currentCost`. When rejected, the array is rolled back and `currentCost` stays unchanged. Thus the invariant:

```text
currentCost == cost(current)
```

always holds. The code re-checks this invariant at the end of each run.

### 13.3. Best Is No Worse Than Any Accepted State

Initially `best=current` and `bestCost=currentCost`. Whenever an accepted state has lower cost than `best`, the code clones `tour` into `best` and updates `bestCost`; otherwise `best` stays intact. Hence:

```text
bestCost <= initialCost
bestCost <= finalCost
```

and `best` is a feasible solution encountered. This **does not prove** `best` is optimal; it only proves the algorithm never forgets the best solution it saw.

### 13.4. Positive Schedules and Endpoints

Geometric:

```text
T(0)=T0
T(N-1)=T0*exp(log(Tmin/T0))=Tmin.
```

Since `Tmin<T0`, the log ratio is negative, so T decreases with t and remains positive.

Linear:

```text
T(0)=T0
T(N-1)=T0+(Tmin-T0)=Tmin.
```

Under the same assumption, T decreases linearly and remains positive. The test checks **every step** is positive, non-increasing, and matches endpoints up to `double` tolerance.

### 13.5. Why QA Is Not an Optimality Proof

The brute-force oracle on n=9 gives an **exact certificate** that the optimal cost of **this instance** is 44. It does not prove SA finds the optimum on **other instances** or seeds. Tests verify correctness of moves/costs/schedules and observe sample quality; probabilistic convergence guarantees require specific Markov models and cooling schedules, never deduced from passing tests.

## 14. Common Mistakes and How to Avoid Them

1. Mistaking simulated annealing for an exact optimization algorithm that always finds OPT.
2. Forgetting whether the problem is minimization or maximization before computing delta.
3. Using `exp(+delta/T)` for a minimization problem.
4. Treating energy-increasing moves as bugs and banning all of them, reducing SA to greedy.
5. Automatically accepting all uphill moves when T is high instead of using Metropolis probability.
6. Not checking T>0 before computing `delta/T`.
7. Setting Tmin=0 without clearly defining greedy behavior at zero temperature.
8. Tracking `current` without storing `best`, losing earlier good solutions.
9. Forgetting to clone `best`, so mutating `current` corrupts `best`.
10. Forgetting to roll back a swap when rejecting a move.
11. Updating `currentCost` even when the move was rejected.
12. Computing delta from stale cost out of sync with the post-swap tour.
13. Using neighbors that can duplicate or drop cities.
14. Allowing index 0 to swap while still assuming city 0 is anchored.
15. Calling `rng.nextInt(0)` when fewer than two swappable positions exist.
16. Failing to ensure the neighborhood connects all components of the solution space.
17. Invoking Gibbs distribution from asymmetric proposals without verifying conditions.
18. Equating T with acceptance probability; T is a delta scale parameter.
19. Copying T0 from another problem with different cost units/scale.
20. Calling `p0=0.8` an overall 80% acceptance rate across all steps.
21. Cooling every move while reporting alpha as if cooling every 100 moves.
22. Picking alpha without accounting for actual step count N and Tmin.
23. Letting linear cooling go negative when running past the planned step count.
24. Treating any logarithmic schedule as guaranteeing OPT in finitely many trials.
25. Assuming geometric always beats linear or vice versa on every problem.
26. Evaluating schedules using a single seed and single instance.
27. Comparing two schedules with different proposal counts and attributing the result to the schedule shape.
28. Comparing `finalCost` instead of `bestCost` in minimization when uphill moves are allowed.
29. Confusing `accepted/N` with `uphillAccepted/uphillProposed`.
30. Forgetting the closing return edge in TSP.
31. Comparing Manhattan tour length against a Euclidean oracle and thinking it is buggy.
32. Computing coordinate differences in `int` when extreme coordinates can overflow.
33. Optimizing O(1) swap delta while mishandling adjacent or overlapping edges.
34. Treating a reproducible seeded run as proof the algorithm always finds OPT.
35. Assuming 40,320 tours at n=9 means brute force scales to large n.
36. Equating one run with gap=0 to a proven approximation ratio.
37. Confusing timeout/cutoff with proving no good solution exists.
38. Measuring cost errors without verifying solutions remain feasible.
39. Skipping hand-calculated small tours.
40. Not testing schedule positivity and exact T0/Tmin endpoints.
41. Looking only at final quality without tracking uphill acceptance counts.
42. Using unseeded `Math.random` in QA, making bugs non-reproducible.
43. Skipping multiple initializations when a problem has many local minima.
44. Treating an SA solution as a lower bound on OPT in minimization; it is a **feasible upper bound**.
45. Promising theoretical convergence without stating connectivity, Markov properties, and cooling speed conditions.

## 15. Practice Exercises with Answers

**Exercise 1.** What kind of problems does SA solve?

**Answer:** It is a metaheuristic finding good solutions for optimization over state spaces with neighborhoods; it does not guarantee finding OPT in finite time across all problems.

**Exercise 2.** For minimization, define delta.

**Answer:** `delta=E(candidate)-E(current)`.

**Exercise 3.** If delta=-3, what is the acceptance probability?

**Answer:** 1, because the move improves cost.

**Exercise 4.** If delta=0, under the rule here what happens?

**Answer:** Accepted with probability 1.

**Exercise 5.** If delta=4 and T=2, what is the acceptance probability?

**Answer:** `exp(-2)≈0.135335`.

**Exercise 6.** If delta=4 and T=8?

**Answer:** `exp(-0.5)≈0.606531`.

**Exercise 7.** For the same positive delta, how does acceptance probability change as T decreases?

**Answer:** It decreases; SA shifts from exploration toward exploitation.

**Exercise 8.** Why can SA accept worse moves?

**Answer:** To cross energy barriers and escape some local minima, though without guarantee of success.

**Exercise 9.** When `finalCost=60` yet `bestCost=50` was seen earlier, what should be returned?

**Answer:** Return the `bestCost=50` solution if aiming for the best tour.

**Exercise 10.** If `current` is an array and `best=current` without cloning, what is the risk?

**Answer:** Swaps on `current` also mutate `best`, losing the best solution.

**Exercise 11.** If a swap move is rejected, what must be done?

**Answer:** Swap the two positions back to restore the array and keep the old `currentCost`.

**Exercise 12.** With `delta0=8` and `p0=0.8`, compute T0.

**Answer:** `T0=-8/ln(0.8)≈35.851`.

**Exercise 13.** Does T0 in Exercise 12 guarantee accepting 80% of **all moves**?

**Answer:** No; it only gives p=0.8 for an uphill move of exact cost increase delta0=8 at T0 under uniform sampling.

**Exercise 14.** Write the geometric schedule from T0, Tmin, N.

**Answer:** `T(t)=T0*(Tmin/T0)^(t/(N-1))`, for `t=0..N−1`, `N>=2`.

**Exercise 15.** Write the linear schedule from T0, Tmin, N.

**Answer:** `T(t)=T0+(Tmin−T0)*t/(N−1)`.

**Exercise 16.** T0=100, Tmin=1, N=5: what is geometric temperature at t=2?

**Answer:** 10.

**Exercise 17.** In the same example, what is linear temperature at t=2?

**Answer:** 50.5.

**Exercise 18.** For geometric cooling, compute alpha from the endpoints.

**Answer:** `alpha=(Tmin/T0)^(1/(N−1))`.

**Exercise 19.** If `alpha=0.99` and N is increased vastly, what happens?

**Answer:** Temperature drops near 0 too early; redesign alpha from N and Tmin.

**Exercise 20.** Does `c/log(t+t0)` guarantee reaching OPT in 2,000 steps?

**Answer:** No; convergence results concern infinite time and technical hypotheses, not finite deadlines.

**Exercise 21.** Why is a connected neighborhood needed?

**Answer:** If an optimal solution lies in a component unreachable by moves, raising temperature cannot get SA there.

**Exercise 22.** 9-city TSP with city 0 anchored: how many visiting orders remain?

**Answer:** `8!=40320` (including reverse orders with equal cost under symmetric metrics).

**Exercise 23.** On a square of side 2 under Manhattan distance, what is the perimeter tour's cost?

**Answer:** 8.

**Exercise 24.** What is the cost of tour `[0,2,1,3]` on the sample square?

**Answer:** 12.

**Exercise 25.** If initial tour costs 78, best is 44, and oracle optimum is 44, what is the gap?

**Answer:** `best-optimum=0`; true gap is known only when an oracle is available.

**Exercise 26.** When `accepted=698/2000`, is that a 34.9% error probability?

**Answer:** No; that is the move acceptance rate in one run, unrelated to algorithm error.

**Exercise 27.** What does `uphill=270/1572` measure?

**Answer:** The fraction of proposed cost-increasing moves that were accepted in that run.

**Exercise 28.** If linear keeps T higher midway, does it always achieve a better `best` than geometric?

**Answer:** No; it depends on the energy landscape, neighborhood, seed, and budget.

**Exercise 29.** What is the complexity of N SA steps when recomputing full tour cost in O(n) per move?

**Answer:** `O(N*n)` time and `O(n)` space for `current`/`best`.

**Exercise 30.** Does one SA run finding OPT prove a finite approximation ratio for all inputs?

**Answer:** No; that requires a theorem specific to the problem/algorithm and input scope.

**Exercise 31.** If proposals are asymmetric, can you invoke detailed balance of the simple Metropolis rule automatically?

**Answer:** No; a Metropolis–Hastings proposal ratio and suitable Markov chain conditions may be needed.

**Exercise 32.** Must Manhattan tour lengths be floating-point numbers?

**Answer:** No; for small integer coordinates, distances and sums can be computed exactly in `long`.

**Exercise 33.** Why keep `Tmin>0` in the code's schedules?

**Answer:** So `exp(-delta/T)` never divides by 0 and temperature stays positive.

**Exercise 34.** To use 2-opt instead of swap, what must change?

**Answer:** Change the neighborhood generator and move apply/revert logic; if optimizing delta, use the proper 2-opt delta formula.

**Exercise 35.** State two independent goals when testing SA.

**Answer:** Verify **state/cost/schedule correctness**, and evaluate **solution quality across multiple seeds/instances**; never infer general quality from a single run.

## 16. Checklist Before Applying SA

- [ ] Is the objective consistently converted to minimization or maximization?
- [ ] Are all states and neighbors valid?
- [ ] Can the neighborhood reach necessary regions of the solution space?
- [ ] Are neighbor proposals symmetric if invoking Metropolis/Gibbs theory?
- [ ] Does delta have the right sign and match the scale/units of T?
- [ ] Are T>0, T0>Tmin, N≥2, and schedule endpoints exact?
- [ ] Has T0 been calibrated to typical cost increases?
- [ ] Is it clear whether temperature cools per move or per batch?
- [ ] Do rejected moves roll back data and preserve `currentCost`?
- [ ] Is `best` cloned and updated separately from `current`?
- [ ] Does cost include the closing edge and all problem constraints?
- [ ] Are there hand-calculated tests and small-instance oracle tests?
- [ ] Are `accepted`, uphill acceptance, `best` vs. `final`, and temperature logged?
- [ ] Was the same budget N used when comparing schedules?
- [ ] Were multiple seeds and instances tested before recommending a schedule?
- [ ] Are empirical observations separated from optimality/approximation guarantees?
- [ ] Were per-move complexity and total budget calculated accurately?
- [ ] If invoking convergence theory, were connectivity, proposal, and cooling hypotheses stated?

## Conclusion

**Simulated annealing** is a stochastic optimization strategy combining **guaranteed acceptance of improving steps** with **probabilistic acceptance of worsening steps**:

```text
delta = E(candidate)-E(current)

accept = true                      if delta<=0
accept with probability exp(-delta/T) if delta>0.
```

**Geometric**, **linear**, or **logarithmic** schedules determine how T decays, directly shaping the exploration–exploitation trade-off. No single schedule dominates all problems; parameters must match the **objective scale, neighborhood, and budget**.

In the 9-city TSP example, both schedules found the optimal cost **44** verified by enumerating 40,320 visiting orders. That is an **empirical test result on one instance**, not a guarantee that SA is always optimal. To use SA reliably, track best-so-far, validate moves, calibrate T to deltas, log diagnostics, test across multiple seeds, and distinguish **heuristics finding good solutions** from **algorithms with proven approximation ratios or optimality**.
