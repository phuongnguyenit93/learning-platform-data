# Choosing Among Exact, Approximation, and Heuristic Methods Under Constrained Resources

**Topic:** Computer Science Algorithms · Problem Hardness

## 1. A decision problem, not just a coding problem

When solving an optimization problem, asking “is there any algorithm that finds the answer?” is not enough. Under constrained **time, RAM, energy, infrastructure cost, or latency deadlines**, one must choose among three strategies:

1. **Exact:** find an optimal solution along with an argument/certificate proving no better solution exists.
2. **Guaranteed approximation:** find a valid solution accompanied by a proven quality bound relative to the optimum.
3. **Heuristic:** apply a rule likely to produce good solutions in practice, yet typically **without a worst-case quality guarantee**.

Beyond these three, an **anytime algorithm** can return a valid solution early and improve it as more resources arrive. If it does not finish running, it must explicitly report **PARTIAL** status; a good solution does not automatically become a proven optimum.

Do not conflate these terms:
- **Valid / feasible:** a solution satisfying all constraints.
- **Optimal:** a feasible solution with the best possible objective value.
- **Approximation:** a feasible solution with a bound relative to OPT proven under the problem model.
- **Heuristic:** a rule producing solutions, potentially effective, yet lacking a general guaranteed bound.
- **Randomized:** uses random choices; can appear in exact, approximation, or heuristic methods.
- **Deadline:** an operational limit of a run, not by itself a quality proof.

The running example is **0/1 Knapsack**: pick items with positive weights and nonnegative values so total weight does not exceed W, maximizing total value. This problem illustrates when to use **exact O(nW) DP**, a **greedy-by-density heuristic**, a **provable 1/2-approximation**, or **node-budgeted exact search**.

## 2. Defining the objective before choosing an algorithm

For a maximization problem, let F be the set of feasible solutions, f(x) the objective value, and:

\[
OPT=\max_{x\in F}f(x).
\]

For a minimization problem:

\[
OPT=\min_{x\in F}f(x).
\]

Distinguish clearly:

| Solution type | Maximization | Minimization |
|---|---|---|
| Exact | f(x)=OPT | f(x)=OPT |
| Multiplicative \(\alpha\)-approx | f(x)≥\(\alpha OPT\), 0<\(\alpha\)≤1 | f(x)≤\(\rho OPT\), \(\rho\)≥1 |
| Unbounded heuristic | f(x) can be far below OPT | f(x) can be far above OPT |

In maximization, a feasible plan of value L is a **lower bound** on OPT:

\[
L\le OPT.
\]

A valid proven upper bound U must satisfy:

\[
OPT\le U.
\]

Thus:

\[
\boxed{L\le OPT\le U}.
\]

If L=U (using **exact** comparison), the plan achieving L is **proven optimal**. If 0<L≤U, the ratio L/U is an **instance-specific quality ratio bound**: since OPT≤U, we have L/OPT≥L/U. If L=0 or U=0, handle the zero-optimum case separately and avoid division by zero.

**Critically:** an upper bound U requires a **proof**; one cannot simply assign the highest found value and claim “we found the optimality gap.”

### 2.1. Feasibility first, optimality second

A heuristic can return a very high objective value while **violating capacity**, schedules, or legal constraints. That is not a valid solution. In knapsack, a plan with total weight >W **must not be used as a lower bound L**, no matter how high its total value.

A safe production pipeline:
1. Validate inputs and the problem contract.
2. Generate candidate solutions.
3. Independently verify **feasibility** of candidates.
4. Record only feasible candidates as the incumbent.
5. Where needed, compute or update quality bounds.
6. Label clearly **OPTIMAL / APPROX_GUARANTEED / HEURISTIC / PARTIAL / UNKNOWN**.

Never label OPTIMAL merely because the algorithm ran out of time or the result looks reasonable.

## 3. Three strategies and what each actually promises

### 3.1. Exact: optimal answer and certificate

An exact algorithm can rely on:
- Dynamic programming and state invariants.
- Provable divide-and-conquer.
- Exhaustive search of the feasible space.
- Branch-and-bound with **valid bounds** and safe pruning.
- Integer optimization / constraint programming solvers reporting optimal status upon finishing a proof.

For instance, capacity-based 0/1 Knapsack DP finds the optimum in O(nW) time. Yet W is a **numeric value**, not the bit length encoding W; it is a **pseudo-polynomial** algorithm. When W is huge, exact DP can exceed RAM limits even for small n.

Exact does not mean “always fast”: many NP-hard problems have exponential worst-case bounds for common exact algorithms.

### 3.2. Approximation: trading accuracy for resources, with a theorem

An \(\alpha\)-approximation algorithm for maximization must:
1. Return a feasible solution on every input in the declared domain.
2. Guarantee value at least \(\alpha OPT\).
3. Provide runtime, space, and assumption analysis.

A guaranteed quality \(\alpha=1/2\) **does not mean** every instance achieves only 50% of optimal. On some instances the approximation hits exact OPT; 1/2 is only the **proven worst-case bound**.

An **FPTAS** is stronger: given error parameter \(\epsilon\in(0,1)\), it finds a solution of value at least \((1-\epsilon)OPT\) for maximization, in time polynomial in **input representation size and 1/\(\epsilon\)**. Not every NP-hard problem has an FPTAS.

### 3.3. Heuristic: empirical behavior, no general bound

Heuristics can be very useful:
- Greedy by benefit/cost ratio.
- Local search swapping a few decisions.
- Random restarts or simulated annealing.
- Beam search or trial ranking rules.

Yet without a proven bound, do not call it a “90% approximation algorithm” merely because a benchmark suite averages 90% of best known solutions. A finite test suite does not provide a worst-case bound for all inputs.

A heuristic **can still be paired with an upper bound** to report an instance-specific interval: e.g., returning a valid plan with L=160 while proving OPT≤240. Then we have a certified **L/OPT≥2/3 on that specific instance**, even though the candidate generator was merely a heuristic.

## 4. Questions to settle before choosing

1. **Is optimality mandatory, or is suboptimality acceptable?** If small deviations are unacceptable, an exact method or one outputting only after proof is required.
2. **Is a timely answer mandatory, or can UNKNOWN be returned?** A timeout returning a feasible plan differs from a timeout returning nothing.
3. **Which resource limit is hard?** RAM, CPU, response latency, API calls, energy, or monetary cost?
4. **Does the input have special structure?** Small W, small item count n, bounded integers, sparse graphs, convexity?
5. **What guarantee is required?** Optimal, \((1-\epsilon)\)-approximation, per-instance bound, or simply a valid solution?
6. **What is the cost of evaluating one solution?** A heuristic taking few steps where each step calls an expensive solver/ML model can be slower than DP.
7. **Can input distributions shift?** A heuristic tuned on old benchmarks can degrade when real data changes shape.
8. **Are inputs adversarial?** An algorithm whose worst-case is easily triggered may be unsuitable for untrusted inputs.

These answers determine the **product contract**, not just Big-O formulas.

## 5. 0/1 Knapsack example and a greedy trap

There are n items; item i has positive integer weight w[i] and nonnegative integer value v[i]. Each item can be taken **at most once**, with total weight not exceeding W.

\[
\max\sum_i v_i x_i
\quad\text{with}\quad
\sum_i w_i x_i\le W,\;
x_i\in\{0,1\}.
\]

Classic example:

~~~text
W = 50
index:   0    1    2
weight: 10   20   30
value:  60  100  120
density:6    5    4
~~~

**Greedy by density** v/w picks item 0 first, then item 1: total weight 30, value **160**. Item 2 weighs 30 so it cannot fit in the remaining 20 capacity.

**Optimum** picks items 1 and 2: weight 20+30=50, value **220**.

Thus:
- Greedy heuristic: **160**.
- Exact DP: **220**.
- Upper bound from fractional knapsack relaxation: **240**, taking items 0, 1 and 20/30 of item 2 for 60+100+80=240.
- Before knowing 220, we still have the certificate **160≤OPT≤240**.

### 5.1. Pure greedy can be arbitrarily bad

Let W=1000 and two items:
- Item 0: w=1, v=2, density 2.
- Item 1: w=1000, v=1000, density 1.

Greedy by density picks item 0 first; remaining space 999 cannot fit item 1. It returns **2**, whereas the optimum is **1000**.

The heuristic/OPT ratio is 2/1000=0.002, with zero code bugs. As W grows, that ratio can approach 0. This is a **mathematical counterexample** refuting unproven quality claims for pure greedy.

A small fix—**taking the better of a greedy prefix and the best single item**—produces a provable **1/2**-approximation algorithm under the positive-weight, nonnegative-value contract.

## 6. Exact DP: absolutely accurate yet dependent on W

Let:

\[
dp[i][c]=\text{optimal value using the first i items with total weight}\le c.
\]

Initialize dp[0][c]=0. For item i−1 with weight w and value v:

\[
dp[i][c]=\max(
dp[i-1][c],
dp[i-1][c-w]+v
)
\]

if c≥w; for c<w keep dp[i−1][c].

**Proof:** every solution over i items either omits item i or includes item i. The two cases are exhaustive and mutually exclusive. Omitting uses i−1 items and capacity c; including uses i−1 items with capacity c−w, plus v. Taking max yields the exact optimum after i items.

Complexity:
- Time **O(nW)**.
- Space **O(nW)** if storing the full table and reconstruction choices to return item lists.
- Can compress space to **O(W)** if only optimal value is needed, iterating c **descending** to avoid reusing items.

### 6.1. Why is this pseudo-polynomial?

If W is represented in binary using b bits, W can be roughly \(2^b\). Thus O(nW) can be O(n2ᵇ) in representation length b.

W=1,000,000 needs only 20 bits, yet the capacity DP table still has roughly one million columns. Seeing the product nW does not make the algorithm polynomial in **input bit count**.

### 6.2. Reconstructing the plan, not just the value

A real optimization solution must return the **selected items**, not just the optimal score. The Java code keeps a 2D table and `take[i][c]` array for reconstruction. If at state (i,c) item i−1 was taken:
- Record index i−1.
- Decrease c by w[i−1].
- Continue with i−1.

The reconstructed plan must have total weight ≤W and total value equal to dp[n][W]. Checking feasibility is an independent step.

### 6.3. Demo memory limits

To avoid accidentally allocating hundreds of millions of slots, the Java demo enforces:
- W≤100,000.
- (n+1)(W+1)≤2,000,000 cells.

These are **illustrative quotas**, not mathematical constraints. If exceeded, exact DP refuses before allocating rather than exhausting RAM. For huge W and small n, exact meet-in-the-middle or search can be chosen rather than W-indexed DP.

## 7. 1/2-approximation algorithm via prefix and best singleton

For 0/1 Knapsack with w[i]>0, v[i]≥0, and W≥0:

1. **Drop items with w[i]>W** since they cannot appear in any feasible solution.
2. Sort remaining items by **descending density v[i]/w[i]**. When comparing two densities, cross-multiply using big integers to avoid `double` rounding and overflow.
3. Take a **contiguous prefix** in this order until hitting the first item that does not fit in remaining space. **Stop there** for the prefix candidate.
4. Also find the **single item of maximum value** among valid items.
5. Return whichever plan has greater value between **prefix** and **best singleton**.

Key difference: pure density greedy may **skip items that do not fit and consider later items**, whereas the proven 1/2-approximation uses the **prefix before the first item that fails to fit**. Do not change the rule and reuse the same proof without re-analyzing.

### 7.1. Proof of the 1/2 ratio

Consider **fractional knapsack**: fractions of items may be taken. Sorting by descending density and filling greedily from left to right is optimal for the fractional problem.

If all valid items fit, the prefix takes everything and is already 0/1 optimal.

If there is a first item k that does not fit after prefix P, the optimal fractional solution consists of:
- All items in prefix P, total value P.
- A fraction of item k, with value not exceeding **v[k]**.

Let F be the fractional optimum; we have:

\[
OPT_{\rm 0/1}\le F\le P+v[k].
\]

Since k is an individually valid item (already filtered w[k]≤W), best singleton value S satisfies S≥v[k]. The algorithm returns:

\[
ALG=\max(P,S).
\]

Hence:

\[
2ALG\ge P+S\ge P+v[k]\ge OPT_{\rm 0/1}.
\]

Therefore:

\[
\boxed{ALG\ge \frac12 OPT}.
\]

This guarantee holds **for every input satisfying the assumptions**, independent of training data, random seeds, or benchmarks. Handle OPT=0 separately when phrasing the ratio ALG/OPT.

### 7.2. Counterexample rescued

With W=1000, small item (1,2) and large item (1000,1000):
- Prefix takes small item, P=2.
- Best singleton S=1000.
- The approximation picks the large item, returning **1000**, which is also optimal.

In the W=50 example:
- Prefix gives P=160.
- Best singleton gives S=120.
- The approximation returns 160, below optimum 220 yet guaranteed at least 110.

**Do not confuse the 1/2 guarantee with an instance's tighter bound:** once upper bound U=240 is known, we can prove 160/OPT≥160/240=2/3 on the W=50 instance specifically.

### 7.3. Complexity

- Filtering feasible items: O(n).
- Sorting by density: O(n log n) density comparisons.
- Prefix scan and singleton search: O(n).
- Auxiliary memory: O(n) sorted indices.

For `long` values, cross-multiplication v_i w_j uses BigInteger to **prevent overflow**. Using `double` ratios v/w can misorder nearly equal values due to rounding, invalidating the proof's assumptions during execution.

## 8. Certifying an upper bound from fractional knapsack

Relax condition x_i∈{0,1} to:

\[
0\le x_i\le1.
\]

The larger solution space ensures:

\[
OPT_{\rm integer}\le OPT_{\rm fractional}=U.
\]

For fractional knapsack with positive weights, sort items by descending v/w and fill sequentially:
- If the item fits, take it whole.
- On the first item not fitting, take fraction \(\text{remaining}/w\) and stop.

In the W=50 example:
- Take (10,60), remaining 40.
- Take (20,100), remaining 20.
- Take 20/30 of (30,120), adding value 80.
- F=U=240.

When an algorithm finds solution 160, the report can state:

\[
\boxed{160\le OPT\le240}.
\]

And since 160/240=2/3:

\[
ALG/OPT\ge2/3.
\]

If later a 220 solution is found without yet finishing the optimality proof, we still have 220≤OPT≤240; the instance quality bound improves to **11/12**. Once exact search finishes, the certificate upgrades to **220=OPT**.

### 8.1. Why must bounds be computed exactly?

If F=160+120×20/30, `double` arithmetic can introduce an off-by-one-ulp error when comparing U and L. For rigorous certification:
- Use exact rational **BigInteger numerator/denominator**.
- Normalize positive denominator and reduce by gcd.
- Add whole and fractional parts using exact arithmetic.
- Compare bounds via cross-multiplication, never rounding down and losing the “upper” property.

The Java code includes a `Fraction` record and exact representation. In the example, Fraction(7200,30) reduces to **240**, while W=1000 in the trap example yields upper bound **1001**.

### 8.2. Why filtering overweight items keeps the bound sound

Items with w[i]>W **are infeasible even alone**. Filtering them does not change the integer optimum. We can construct the fractional problem **only over integer-feasible items**, which remains a valid relaxation of the filtered integer problem. This fractional result is a valid upper bound and is often tighter than letting overweight items participate fractionally.

## 9. Anytime: early solution, improved if budget remains

A process with a deadline does not have to finish searching to deliver value. It can start with an **incumbent**: a proven feasible plan, such as the 1/2-approximation above.

Then DFS explores include/exclude item decisions:
- Each node represents a decision prefix.
- Branches with total weight >W are pruned immediately, since positive weights prevent becoming feasible by adding more items.
- At feasible leaves, if a value exceeds the incumbent, update it.
- If the entire tree is explored, all feasible subsets were checked: answer **OPTIMAL**.
- If stopped before finishing, report **PARTIAL**, with the best feasible plan found and the proven global upper bound.

For a **reproducible** demo, the program caps **DFS node count** instead of wall-clock time. In real systems, node count is only a proxy: nodes can take varying time; hard deadlines require measuring time and handling cancellation/timeouts carefully.

### 9.1. Why can PARTIAL not be labeled OPTIMAL?

A DFS that has seen 160 after five nodes **has not examined** the remaining subsets. On the W=50 example, `{item 1, item 2}` with value 220 lies in another branch.

Thus upon exhausting budget, it must return:

~~~text
Budget 5: best=160, status=PARTIAL, nodes=5, upper=240
~~~

Only once fully explored (modulo safely pruned branches) does status change:

~~~text
Budget 50: best=220, status=OPTIMAL, nodes=15, upper=220
~~~

Here budget=50 is the **maximum allowed node count**, while the actual tree for n=3 items has 15 nodes; the program finishes after 15 nodes and confirms completeness.

### 9.2. Lower bound is always a feasible plan

The incumbent initialized from 1/2-approx holds a concrete list of item indices. Whenever DFS finds a new solution, it replaces the incumbent only after verifying total weight ≤W.

As a result, even on early termination:
- A **valid** item list can be returned.
- Value L never decreases over runtime.
- Upper bound U from fractional relaxation stays valid.
- The initial 1/2 ratio is preserved or improved.

If no feasible items exist, the empty plan of value 0 is always available when values are nonnegative and picking nothing is allowed.

### 9.3. Is this branch-and-bound?

The demo is **budgeted exhaustive DFS** with overweight pruning and an incumbent, yet **lacks per-node bounds to prune all branches unable to improve the incumbent**. It should not be advertised as a performance-tuned branch-and-bound solver.

Full branch-and-bound computes a node-specific upper bound and prunes if \(UB(node)\le L\). Pruning is sound only when UB(node) is truly a **valid upper bound** over all extensions of that node. An invalid bound can silently discard the optimal solution.

The code uses one **global** fractional bound while incomplete. It may be loose, yet remains valid as a certificate; upon completion, the upper bound tightens to the proven optimum itself.

## 10. Epsilon-tunable approximation and FPTAS

The 1/2-guarantee is fast and simple yet may lack required precision. For **maximization 0/1 Knapsack** with positive weights and nonnegative values, an **FPTAS** exists letting epsilon be chosen.

Guarantee:

\[
ALG\ge(1-\epsilon)OPT
\]

in time polynomial in **input size and 1/\(\epsilon\)**.

A classic idea uses **value scaling**:
1. Remove items too heavy to pick individually.
2. If no feasible item has positive value, return empty plan of value 0.
3. Let m be remaining items and \(V_{\max}\) the largest value of a feasible item.
4. Choose \(K=\epsilon V_{\max}/m\) (for m>0).
5. Replace v_i with \(v'_i=\lfloor v_i/K\rfloor\).
6. Run DP by **scaled value**, storing minimum weight to reach each value level.
7. Pick the highest scaled value with weight ≤W and reconstruct items.

Because each item loses less than K when floored, total loss <mK=epsilon Vmax≤epsilon OPT. Hence:

\[
ALG\ge OPT-\epsilon OPT=(1-\epsilon)OPT.
\]

Moreover:

\[
\sum_i v'_i\le mV_{\max}/K=m^2/\epsilon.
\]

A simple DP by scaled value runs in roughly O(m³/\(\epsilon\)) updates, plus suitable integer encoding/comparison costs. This explains the FPTAS idea; **it is not implemented in the demo code**.

### 10.1. PTAS vs FPTAS

- **PTAS:** for fixed epsilon, runtime is polynomial in input size; the polynomial degree can depend heavily on 1/epsilon.
- **FPTAS:** runtime is polynomial **simultaneously** in input size and 1/epsilon.

Never call a heuristic “nearly 100% in benchmarks” an FPTAS without proving both approximation ratio and runtime bound.

### 10.2. Choosing epsilon according to resources

Smaller epsilon gives tighter quality guarantees closer to OPT, yet FPTAS states/runtime typically grow.

Examples:
- epsilon=0.2 guarantees ≥0.8 OPT.
- epsilon=0.1 guarantees ≥0.9 OPT.
- epsilon=0.01 guarantees ≥0.99 OPT.

If RAM cannot fit a tiny epsilon, pick a feasible epsilon, switch algorithms, or report inability to meet the contract. Never silently lower accuracy without informing the caller.

## 11. Not every problem shares the same approximation ratios

The 1/2 ratio in section 7 is a **theorem specific to 0/1 Knapsack under the stated algorithm and assumptions**. That ratio cannot be transplanted to arbitrary NP-hard optimization problems.

Examples:
- **TSP with triangle inequality:** metric structure enables guaranteed approximation algorithms; for general TSP lacking triangle inequality, the same bounds cannot be claimed.
- **Set Cover:** greedy by newly covered items per unit cost has a logarithmic ratio analysis, not automatically 1/2.
- **Maximum Coverage:** greedy picking the set with largest marginal gain for fixed k steps has a guarantee near 1−1/e under standard assumptions.
- **Constrained optimization:** bounds may depend on convexity, monotonicity, submodularity, metrics, or scheduling conditions.

When changing problems, start from **feasible solution definitions, objectives, and assumptions**, then pick an algorithm. “Heuristic works well” on another domain creates no new theoretical bound.

## 12. Proper resource planning

### 12.1. RAM before CPU

A DP taking O(nW) time and memory often fails from inability to allocate arrays rather than lack of CPU. Estimate:
- Actual number of states.
- Size per state.
- Traceback tables, auxiliary arrays, and Java object/array overhead.
- Peak memory across concurrent requests.
- JVM heap and container limits.

If only **optimal value** is needed, 1D DP reduces memory to O(W). If **item lists** must be returned, reconstruction is needed; the Java demo retains the O(nW) table for clarity and caps cell count.

### 12.2. Hard deadlines and measurement

Do not rely solely on *average runtime*. Account for p95/p99 tail latency, JIT warm-up, GC, concurrent load, and worst-case inputs.

- Under hard deadlines, use an algorithm that produces a feasible solution **first**, then improves it.
- For exact solvers, distinguish **proven OPTIMAL** from **stopped on timeout**.
- If a step cannot be interrupted immediately, node counts may not bound wall-clock time strictly.
- For auditing, log lower/upper bounds, timestamps, epsilon/budget parameters, and proof status.

### 12.3. Numeric magnitudes and overflow

When input values are `long`:
- Summing multiple values can overflow `long`.
- Cross-products v_i w_j for density comparison can overflow `long`.
- Fractional upper bounds can be non-integer rationals.
- Never compute in `double` and round down an upper bound; doing so can yield **U<OPT** and invalid certificates.

The code uses BigInteger for density comparisons and fractional upper bounds; it also verifies total value across all items **fits in `long`** for plan representation. If it does not fit, it throws an explicit ArithmeticException; larger systems can upgrade plan value fields to BigInteger.

### 12.4. Quality verification baselines

A sound testing baseline:
- **Feasibility:** plans have no duplicate indices, total weight ≤W, total value matches data.
- **Exact oracle (small cases):** DP and brute-force DFS match.
- **Approximation guarantee:** \(2ALG\ge OPT\) for the 1/2-algorithm.
- **Upper-bound soundness:** \(OPT\le U\), verified against brute force on small n.
- **Anytime safety:** best never drops as budget rises, PARTIAL is never labeled OPTIMAL, OPTIMAL only when full tree finished.
- **Stress/resources:** test RAM/node limits, extreme integers, and all-overweight cases.

## 13. Practical selection table

| Scenario | Preferred direction | What to specify |
|---|---|---|
| Small W, moderate n, optimal required | Exact DP by W | O(nW), RAM and states |
| Tiny n, huge W | Exact brute force / meet-in-the-middle | Exponential in n, n cap |
| Fast response needed with guarantee | Provable approximation algorithm | Ratio, assumptions, complexity |
| 1−epsilon OPT acceptable with sufficient RAM | FPTAS if supported by problem | epsilon, guarantee, resources |
| No good suitable approximation algorithm | Heuristic + feasibility checker | Do not claim unproven bounds |
| Hard deadline, incremental improvement possible | Anytime: early solution + bounded search | PARTIAL/OPTIMAL, L/U, deadline |
| Solution auditing required | Valid upper bound and certificate | Bound calculation, no bad rounding |
| Heuristic works well on real data | Benchmark across input classes | p95/p99, worst-case, regressions |
| Adversarial inputs | Prioritize guarantees or worst-case control | Do not rely solely on averages |
| Insufficient resources to meet quality | Return structured limit/UNKNOWN | Never claim optimal unverified |

## 14. Runnable Java 17 program

Save file **ResourceTradeoffDemo.java**. The code demonstrates:
- **densityGreedy:** ratio-greedy heuristic, can perform very poorly.
- **halfApprox:** approximation guaranteed **at least 1/2 OPT**, returns item list.
- **fractionalUpper:** exact upper bound via BigInteger fraction.
- **exactDp:** capacity DP returning optimal plan and item list, within demo RAM budget.
- **budgetedSearch:** DFS over subset space, initialized with halfApprox incumbent, capped by **node count**, returning PARTIAL or OPTIMAL with valid upper bound.
- **validPlan:** independently verifies indices, total weight, and total value.

Contract:
- All weights are **positive** integers.
- All values are **nonnegative** `long`s.
- Capacity is nonnegative.
- Sum of all item values must fit in `long` (larger systems can extend to BigInteger).
- Item array must be valid and contain no nulls.
- DP has cell caps; exhaustive demo caps n≤20.

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;

public final class ResourceTradeoffDemo {
    private ResourceTradeoffDemo() {
    }

    private static final int MAX_CAPACITY = 100_000;
    private static final long MAX_DP_CELLS = 2_000_000;
    private static final int MAX_SEARCH_ITEMS = 20;

    public record Item(int weight, long value) {
    }

    public record Plan(
            long value, long weight, List<Integer> indices) {
        public Plan {
            if (value < 0 || weight < 0) {
                throw new IllegalArgumentException(
                        "Negative plan value or weight");
            }
            indices = List.copyOf(indices);
        }
    }

    public record Fraction(
            BigInteger numerator, BigInteger denominator) {
        public Fraction {
            Objects.requireNonNull(numerator, "numerator");
            Objects.requireNonNull(denominator, "denominator");
            if (denominator.signum() == 0) {
                throw new IllegalArgumentException(
                        "Zero denominator");
            }
            if (denominator.signum() < 0) {
                numerator = numerator.negate();
                denominator = denominator.negate();
            }
            BigInteger gcd = numerator.gcd(denominator);
            numerator = numerator.divide(gcd);
            denominator = denominator.divide(gcd);
        }

        public static Fraction whole(long x) {
            return new Fraction(
                    BigInteger.valueOf(x), BigInteger.ONE);
        }

        @Override
        public String toString() {
            return denominator.equals(BigInteger.ONE)
                    ? numerator.toString()
                    : numerator + "/" + denominator;
        }
    }

    public record SearchResult(
            Plan best, boolean optimal,
            long visitedNodes, Fraction upperBound) {
    }

    private static void validate(Item[] items, int capacity) {
        Objects.requireNonNull(items, "items");
        if (capacity < 0) {
            throw new IllegalArgumentException(
                    "Capacity must be nonnegative");
        }

        long totalValue = 0;
        for (Item item : items) {
            Objects.requireNonNull(item, "item");
            if (item.weight() <= 0 || item.value() < 0) {
                throw new IllegalArgumentException(
                        "Weight must be positive; value nonnegative");
            }
            // Demo only supports total values fitting in long.
            totalValue = Math.addExact(totalValue, item.value());
        }
    }

    // Descending density order, comparing ratios via cross-multiplication.
    private static List<Integer> densityOrder(
            Item[] items, int capacity) {
        List<Integer> order = new ArrayList<>();
        for (int i = 0; i < items.length; i++) {
            // Overweight items are infeasible even alone.
            if (items[i].weight() <= capacity) {
                order.add(i);
            }
        }

        order.sort((i, j) -> {
            Item x = items[i];
            Item y = items[j];
            BigInteger left = BigInteger.valueOf(x.value())
                    .multiply(BigInteger.valueOf(y.weight()));
            BigInteger right = BigInteger.valueOf(y.value())
                    .multiply(BigInteger.valueOf(x.weight()));
            int cmp = right.compareTo(left);
            return cmp != 0 ? cmp : Integer.compare(i, j);
        });
        return order;
    }

    private static Plan emptyPlan() {
        return new Plan(0, 0, List.of());
    }

    // HEURISTIC: skip items that don't fit and check subsequent items.
    // No general ratio guarantee for this rule.
    public static Plan densityGreedy(
            Item[] items, int capacity) {
        validate(items, capacity);
        long value = 0;
        long weight = 0;
        List<Integer> selected = new ArrayList<>();

        for (int index : densityOrder(items, capacity)) {
            Item item = items[index];
            if (weight + item.weight() <= capacity) {
                weight += item.weight();
                value = Math.addExact(value, item.value());
                selected.add(index);
            }
        }
        Collections.sort(selected);
        return new Plan(value, weight, selected);
    }

    // PROVEN APPROXIMATION: max(prefix, best singleton).
    // Returns >= OPT/2 with weight>0 and value>=0.
    public static Plan halfApprox(
            Item[] items, int capacity) {
        validate(items, capacity);

        int bestSingle = -1;
        for (int i = 0; i < items.length; i++) {
            if (items[i].weight() <= capacity
                    && (bestSingle < 0
                    || items[i].value()
                    > items[bestSingle].value())) {
                bestSingle = i;
            }
        }

        long prefixValue = 0;
        long prefixWeight = 0;
        List<Integer> selected = new ArrayList<>();

        for (int index : densityOrder(items, capacity)) {
            Item item = items[index];

            // STOP at the first item that does not fit in prefix.
            if (prefixWeight + item.weight() > capacity) {
                break;
            }

            prefixWeight += item.weight();
            prefixValue = Math.addExact(
                    prefixValue, item.value());
            selected.add(index);
        }

        if (bestSingle >= 0
                && items[bestSingle].value() > prefixValue) {
            return new Plan(
                    items[bestSingle].value(),
                    items[bestSingle].weight(),
                    List.of(bestSingle));
        }

        Collections.sort(selected);
        return new Plan(prefixValue, prefixWeight, selected);
    }

    // Certified upper bound: optimum of fractional relaxation.
    // Never round down and never use double.
    public static Fraction fractionalUpper(
            Item[] items, int capacity) {
        validate(items, capacity);
        BigInteger whole = BigInteger.ZERO;
        int remaining = capacity;

        for (int index : densityOrder(items, capacity)) {
            Item item = items[index];
            if (item.weight() <= remaining) {
                whole = whole.add(
                        BigInteger.valueOf(item.value()));
                remaining -= item.weight();
            } else {
                // F = whole + value * remaining / weight.
                BigInteger numerator = whole.multiply(
                        BigInteger.valueOf(item.weight()))
                        .add(BigInteger.valueOf(item.value())
                                .multiply(BigInteger.valueOf(
                                        remaining)));
                return new Fraction(
                        numerator,
                        BigInteger.valueOf(item.weight()));
            }
        }

        return new Fraction(whole, BigInteger.ONE);
    }

    // EXACT DP: O(nW) time AND memory because we reconstruct items.
    public static Plan exactDp(
            Item[] items, int capacity) {
        validate(items, capacity);
        int n = items.length;

        long cells = ((long) n + 1) * ((long) capacity + 1);
        if (capacity > MAX_CAPACITY || cells > MAX_DP_CELLS) {
            throw new IllegalArgumentException(
                    "DP budget exceeded in demo");
        }

        long[][] dp = new long[n + 1][capacity + 1];
        boolean[][] take = new boolean[n + 1][capacity + 1];

        for (int i = 1; i <= n; i++) {
            Item item = items[i - 1];
            for (int c = 0; c <= capacity; c++) {
                long best = dp[i - 1][c];

                if (item.weight() <= c) {
                    long candidate = Math.addExact(
                            dp[i - 1][c - item.weight()],
                            item.value());
                    if (candidate > best) {
                        best = candidate;
                        take[i][c] = true;
                    }
                }
                dp[i][c] = best;
            }
        }

        List<Integer> indices = new ArrayList<>();
        int remaining = capacity;
        long weight = 0;

        for (int i = n; i >= 1; i--) {
            if (take[i][remaining]) {
                indices.add(i - 1);
                int w = items[i - 1].weight();
                weight += w;
                remaining -= w;
            }
        }
        Collections.reverse(indices);
        return new Plan(dp[n][capacity], weight, indices);
    }

    // Verify feasibility AND exact value of the recorded indices.
    public static boolean validPlan(
            Item[] items, int capacity, Plan plan) {
        validate(items, capacity);
        Objects.requireNonNull(plan, "plan");

        long weight = 0;
        long value = 0;
        HashSet<Integer> seen = new HashSet<>();

        for (Integer index : plan.indices()) {
            if (index == null
                    || index < 0 || index >= items.length
                    || !seen.add(index)) {
                return false;
            }
            Item item = items[index];
            weight += item.weight();
            value = Math.addExact(value, item.value());
        }

        return weight <= capacity
                && weight == plan.weight()
                && value == plan.value();
    }

    private static final class SearchState {
        Plan best;
        long visited;

        SearchState(Plan initial) {
            best = initial;
        }
    }

    // Node-budgeted DFS; true iff entire subtree explored.
    private static boolean explore(
            Item[] items, int index,
            long usedWeight, long value,
            int capacity, long nodeBudget,
            boolean[] chosen, SearchState state) {
        if (state.visited >= nodeBudget) {
            return false;
        }
        state.visited++;

        if (usedWeight > capacity) {
            // Positive weights mean adding items cannot save this branch.
            return true;
        }

        if (index == items.length) {
            if (value > state.best.value()) {
                List<Integer> ids = new ArrayList<>();
                for (int i = 0; i < chosen.length; i++) {
                    if (chosen[i]) {
                        ids.add(i);
                    }
                }
                state.best = new Plan(value, usedWeight, ids);
            }
            return true;
        }

        chosen[index] = false;
        boolean left = explore(
                items, index + 1, usedWeight, value,
                capacity, nodeBudget, chosen, state);

        chosen[index] = true;
        Item item = items[index];
        boolean right = explore(
                items, index + 1,
                Math.addExact(usedWeight, item.weight()),
                Math.addExact(value, item.value()),
                capacity, nodeBudget, chosen, state);

        chosen[index] = false;
        return left && right;
    }

    public static SearchResult budgetedSearch(
            Item[] items, int capacity, long nodeBudget) {
        validate(items, capacity);

        if (nodeBudget <= 0) {
            throw new IllegalArgumentException(
                    "Node budget must be positive");
        }
        if (items.length > MAX_SEARCH_ITEMS) {
            throw new IllegalArgumentException(
                    "Too many items for exhaustive demo");
        }

        SearchState state = new SearchState(
                halfApprox(items, capacity));
        boolean[] chosen = new boolean[items.length];
        boolean complete = explore(
                items, 0, 0, 0,
                capacity, nodeBudget, chosen, state);

        Fraction upper = complete
                ? Fraction.whole(state.best.value())
                : fractionalUpper(items, capacity);

        return new SearchResult(
                state.best, complete, state.visited, upper);
    }

    private static void showBudget(
            String label, SearchResult result) {
        System.out.println(label + ": best="
                + result.best().value()
                + ", status="
                + (result.optimal() ? "OPTIMAL" : "PARTIAL")
                + ", nodes=" + result.visitedNodes()
                + ", upper=" + result.upperBound());
    }

    public static void main(String[] args) {
        Item[] classic = {
            new Item(10, 60),
            new Item(20, 100),
            new Item(30, 120)
        };
        int capacity = 50;

        Plan exact = exactDp(classic, capacity);
        Plan greedy = densityGreedy(classic, capacity);
        Plan approx = halfApprox(classic, capacity);

        System.out.println("Classic exact value: "
                + exact.value());
        System.out.println("Classic exact indices: "
                + exact.indices());
        System.out.println("Classic greedy value: "
                + greedy.value());
        System.out.println("Classic greedy indices: "
                + greedy.indices());
        System.out.println("Classic half value: "
                + approx.value());
        System.out.println("Classic fractional upper: "
                + fractionalUpper(classic, capacity));
        System.out.println("Classic plans feasible: "
                + (validPlan(classic, capacity, exact)
                && validPlan(classic, capacity, greedy)
                && validPlan(classic, capacity, approx)));

        showBudget("Budget 5",
                budgetedSearch(classic, capacity, 5));
        showBudget("Budget 50",
                budgetedSearch(classic, capacity, 50));

        Item[] greedyTrap = {
            new Item(1, 2),
            new Item(1000, 1000)
        };
        System.out.println("Trap greedy value: "
                + densityGreedy(greedyTrap, 1000).value());
        System.out.println("Trap half value: "
                + halfApprox(greedyTrap, 1000).value());
        System.out.println("Trap exact value: "
                + exactDp(greedyTrap, 1000).value());
        System.out.println("Trap upper bound: "
                + fractionalUpper(greedyTrap, 1000));

        System.out.println("Zero capacity exact: "
                + exactDp(classic, 0).value());
        System.out.println("Empty items exact: "
                + exactDp(new Item[0], 0).value());
        System.out.println("Empty items approx: "
                + halfApprox(new Item[0], 0).value());

        try {
            exactDp(classic, 100_001);
            System.out.println("Reject oversized DP: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject oversized DP: true");
        }

        try {
            densityGreedy(
                new Item[]{new Item(0, 5)}, 10);
            System.out.println("Reject zero weight: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject zero weight: true");
        }

        try {
            budgetedSearch(classic, 50, 0);
            System.out.println("Reject zero node budget: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject zero node budget: true");
        }
    }
}
~~~

### 14.1. Compiling and running

Requires **JDK 17+**, no external libraries:

~~~bash
javac -encoding UTF-8 ResourceTradeoffDemo.java
java ResourceTradeoffDemo
~~~

**Expected stdout:**

~~~text
Classic exact value: 220
Classic exact indices: [1, 2]
Classic greedy value: 160
Classic greedy indices: [0, 1]
Classic half value: 160
Classic fractional upper: 240
Classic plans feasible: true
Budget 5: best=160, status=PARTIAL, nodes=5, upper=240
Budget 50: best=220, status=OPTIMAL, nodes=15, upper=220
Trap greedy value: 2
Trap half value: 1000
Trap exact value: 1000
Trap upper bound: 1001
Zero capacity exact: 0
Empty items exact: 0
Empty items approx: 0
Reject oversized DP: true
Reject zero weight: true
Reject zero node budget: true
~~~

### 14.2. Explaining example results

**Classic exact value 220:** DP picks items at indices 1 and 2, total weight 50, total value 220. Returns index list `[1,2]`, not just the score.

**Classic greedy value 160:** greedy picks items 0 and 1 due to densities 6 and 5 exceeding 4. Once weight 30 is taken, item 2 of weight 30 does not fit into the remaining 20.

**Classic half value 160:** prefix is `[0,1]` with value 160; best singleton is index 2 with value 120. The 1/2-approximation picks the prefix.

**Classic fractional upper 240:** relaxing to allow fractional item: 160+120×20/30=240. This is an **upper bound on the integer optimum**, not a feasible 0/1 plan.

**Budget 5:** DFS has visited only five nodes in the decision tree, not yet checking all branches; incumbent from halfApprox remains 160. Returns PARTIAL with upper bound 240, without falsely claiming optimality.

**Budget 50:** n=3 forms a full tree of 2^(3+1)−1=15 nodes here, finishes exploring, and finds 220. Status becomes OPTIMAL and upper bound updates to exact 220.

**Trap greedy value 2:** small item of density 2 beats large item of density 1, causing pure greedy to choose poorly. The approximation picks the best singleton of value 1000 and achieves the exact optimum. Fractional relaxation gives bound 1001, not 1000, because it can take 999/1000 of the large item after the small one.

**Demo quotas:** W>100,000 or tables exceeding 2,000,000 cells are rejected to avoid exhausting RAM. Search with nodeBudget≤0 is rejected; zero-weight items are also rejected per contract rather than corrupting density division.

### 14.3. Complexity of the Java methods

| Method | Time | Extra space | Guarantee |
|---|---|---|---|
| densityGreedy | O(n log n) comparisons | O(n) | Feasible plan, **no general bound** |
| halfApprox | O(n log n) comparisons | O(n) | Feasible plan, ≥1/2 OPT |
| fractionalUpper | O(n log n) comparisons | O(n) | Valid **upper bound**, not an integer plan |
| exactDp | O(nW) | O(nW) | OPTIMAL if completed |
| budgetedSearch | O(min(B,2ⁿ)) nodes + bound setup time | O(n) stack + index sorting | PARTIAL or OPTIMAL, feasible plan and upper bound |

For budgetedSearch, B is the node cap; building the incumbent and fractional bound adds O(n log n) comparisons. Naive DFS has O(2ⁿ) worst case, and O(min(B,2ⁿ)) hides constant factors since tree nodes can reach 2^(n+1). Copying index lists on incumbent improvements also takes O(n) per improvement; do not treat every incumbent update as O(1) in exact cost accounting.

All formulas above count **arithmetic operations**. With BigInteger, cross-multiplication and gcd reduction depend on bit count. The DP table stores `long` and the demo restricts total value from overflowing `long`.

## 15. Methodical testing

### 15.1. Small oracle for checking optimality

For small n (e.g., 0..10), enumerate all 2ⁿ subsets:
1. Compute total weight and value using exact arithmetic.
2. Keep only subsets with total weight ≤W.
3. Take the maximum value as oracle OPT.
4. Compare exactDp result against the oracle.
5. Verify exactDp plan indices are distinct, total weight ≤W, and total value matches.

If exact DP returns a value different from the oracle on any valid input, that is a bug to fix, not tolerable error.

### 15.2. Checking the 1/2 proof

For each small input:
- Compute exact OPT via brute-force oracle.
- Compute ALG from halfApprox.
- Verify \(2ALG\ge OPT\).
- Verify the halfApprox plan is **feasible**.

Production code does not need the exact solution, yet a small oracle is especially effective at catching comparator, singleton-selection, or overweight-filtering bugs.

### 15.3. Checking fractional upper bound

For each small instance:
- Compute U via fractionalUpper as a BigInteger fraction.
- Compare by cross-multiplication: \(U_{\rm numerator}\ge OPT\times U_{\rm denominator}\).
- Do not convert U to `double` and round down when comparing.
- Test W=0, empty array, overweight items, many zero values, equal weights, equal densities.

If U<OPT, the bug may lie in density comparison, fractional arithmetic, or item filtering.

### 15.4. Checking anytime and budget behavior

For a fixed instance:
- For small B, the returned plan must be feasible.
- As B increases, incumbent value must never decrease.
- If complete=false, label must be PARTIAL.
- If complete=true, best must equal oracle OPT.
- When complete=true, upperBound must equal best exactly.
- When PARTIAL, upperBound must be ≥ oracle OPT.
- For B=0, the program must reject since zero visits are allowed; never silently mark “search complete.”
- For n exceeding the demo limit, reject explicitly rather than accidentally launching a huge exponential tree.

Testing all these invariants is far stronger than inspecting stdout on one nice input.

### 15.5. Stress, stability, and true quality

Additional benchmarks:
- Growing n with small W.
- Growing W with small n.
- Items with many duplicate values/weights.
- One stellar item picked late by greedy.
- All items overweight.
- All items of value 0.
- Large values near Long.MAX_VALUE and cases where total value exceeds `long`.
- Concurrent requests under the same RAM cap.

Record **wall-clock time, peak memory, p95/p99**, and test rejection paths. Never use runtime measurements as substitutes for approximation-bound proofs.

## 16. Common mistakes

1. **Calling a heuristic an approximation without a worst-case ratio proof.**
2. **Calling the best solution seen so far OPTIMAL** when no proof rules out better solutions.
3. **Using a constraint-violating solution as a lower bound** on the optimum.
4. **Setting upper bound U to an estimated score** without proving U≥OPT.
5. **Misreading bound direction**: for maximization, a feasible incumbent is a lower bound; fractional relaxation is an upper bound.
6. **Using U/L instead of L/U** when expressing maximization quality guarantees.
7. **Dividing by 0 in gap ratios** when OPT or upper bound is 0.
8. **Assuming density-greedy solves 0/1 knapsack optimally**, confusing it with fractional knapsack.
9. **Dropping overweight items wrongly** yet keeping them as feasible singletons.
10. **Skipping the first non-fitting item and continuing the prefix** while reusing the 1/2 proof unchecked.
11. **Omitting the best singleton** in the approximation, allowing the ratio to collapse toward 0.
12. **Using `double` to compare v/w for large numbers**, introducing tie/order errors.
13. **Cross-multiplying `long`s with overflow** and trusting the comparator.
14. **Computing the fractional upper bound by rounding down**, potentially making the upper bound invalid.
15. **Treating the fractional optimum as a feasible 0/1 plan**, even though it may split an item.
16. **Using O(nW) DP without accounting for binary encoding of W**, falsely calling it polynomial in bits.
17. **Measuring only CPU while forgetting O(nW) RAM** of the traceback table.
18. **Compressing DP to O(W) without keeping traceback info**, yet still promising exact item lists.
19. **Iterating DP c ascending for 0/1 Knapsack**, reusing items multiple times.
20. **Treating timeout as optimal**, failing to separate PARTIAL and OPTIMAL.
21. **Failing to initialize a valid incumbent before timeout**, potentially returning no answer.
22. **Treating visited node count as a hard wall-clock deadline**, even though per-node cost varies.
23. **Pruning branches with an invalid upper bound**, causing an exact solver to miss the optimum.
24. **Omitting the item list when returning an objective value**, making feasibility unverifiable.
25. **Failing to handle zero-value items or W=0**, causing division by zero or wrong answers.
26. **Failing to check integer overflow when summing values**, corrupting bounds and solutions.
27. **Confusing FPTAS with PTAS**, omitting polynomial dependence on 1/epsilon.
28. **Claiming a heuristic has a “99% guarantee” from high benchmark averages**, lacking proof.
29. **Picking epsilon too small without estimating states and RAM**, causing runtime failure.
30. **Benchmarking only random data, skipping adversarial and boundary cases**.
31. **Omitting solver proof/upper-bound status**, making results hard to explain to users.
32. **Failing to log input version, parameters, and deadlines**, making runs irreproducible.

## 17. Self-check questions

**Q1.** When is an algorithm called exact?

**A:** When it finds and proves a solution whose value equals OPT under the stated input domain/contract.

**Q2.** What is the primary difference between an approximation and a heuristic?

**A:** An approximation has a proven worst-case quality bound; a heuristic generally does not.

**Q3.** For a maximization problem, a feasible solution of value L is what kind of bound?

**A:** Lower bound, L≤OPT.

**Q4.** For maximization and fractional relaxation, what can fractional optimum F be used as?

**A:** Upper bound U=F≥ integer OPT.

**Q5.** If L=160, U=240, what quality ratio can be proven?

**A:** L/OPT≥L/U=2/3 when OPT>0.

**Q6.** In the W=50 knapsack example, what are greedy and OPT?

**A:** Greedy 160 (items 0,1), OPT 220 (items 1,2).

**Q7.** Why can pure greedy be far below optimal?

**A:** A small high-density item can block a much more valuable large item; e.g., W=1000 returns 2 instead of 1000.

**Q8.** What does the algorithm taking max(prefix, best singleton) guarantee?

**A:** At least 1/2 OPT given positive weights, nonnegative values, and overweight items filtered.

**Q9.** What is the key step in the 1/2 proof?

**A:** The fractional optimum does not exceed prefix P plus the first non-fitting item's value, and best singleton is at least that item's value.

**Q10.** Why compare densities using BigInteger?

**A:** Avoids `double` precision errors and overflow when cross-multiplying `long` values.

**Q11.** What are the time and space complexities of capacity-based 0/1 Knapsack DP?

**A:** O(nW) time; O(nW) space if keeping the traceback table, or O(W) if only the value is needed.

**Q12.** Why is O(nW) called pseudo-polynomial?

**A:** Because W is a numeric value; the bit count representing W is only about log W.

**Q13.** How does anytime PARTIAL differ from OPTIMAL?

**A:** PARTIAL has not finished checking the required space; OPTIMAL has proof that no better solution exists.

**Q14.** What were the results for Budget 5 and Budget 50 in the example?

**A:** Budget 5: best 160, PARTIAL, upper 240; Budget 50: best 220, OPTIMAL, upper 220.

**Q15.** What does an FPTAS guarantee?

**A:** Quality 1−epsilon for suitable maximization problems, in time polynomial in input size and 1/epsilon.

**Q16.** Should a very fast algorithm with no proven bound be called an FPTAS?

**A:** No; empirical speed does not replace an approximation quality proof.

**Q17.** Why is visited node count not a hard wall-clock time limit?

**A:** Each node can take different amounts of time due to operations, memory, GC, and execution environment.

**Q18.** How do we ensure an incumbent remains valid upon interruption?

**A:** Initialize from a verified solution and update only with new plans verified against all constraints.

**Q19.** When U=OPT and a feasible solution has L=U, what is concluded?

**A:** That solution is OPTIMAL, since L≤OPT≤U=L.

**Q20.** With W=0 and all item weights positive, what is the right answer?

**A:** The empty plan with total weight 0 and total value 0.

**Takeaway:** Under constrained resources, the key question is not “which of exact, approximation, or heuristic is best in general?”, but rather **what are the concrete quality contract, deadline, and resource budget**. Prioritize feasibility, use **exact** when optimality can be proved within limits, use **approximation** when guaranteed bounds are required, and use **heuristics** when quality risk is acceptable while still validating solutions. With anytime methods, always clearly report **PARTIAL/OPTIMAL and lower/upper bounds**, never letting a deadline turn an unproven solution into “optimal.”
