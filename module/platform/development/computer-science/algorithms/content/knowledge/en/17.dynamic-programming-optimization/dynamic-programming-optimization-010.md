# Penalty Search and Monotonicity Conditions of Solutions

**Penalty search** is a dynamic programming (DP) optimization technique for problems requiring **exact K groups, exact K segments, or exact K choices**, where adding a dimension to count usages makes the DP too large. The idea is to replace the exact-K constraint with a **penalty λ per choice**, solve the penalized problem faster, observe the **number of choices in an optimal solution**, and search for λ using monotonicity.

In competitive programming, this technique is commonly called **WQS binary search**, **Aliens trick**, or **Lagrangian relaxation** in a discrete setting.

The most important distinction lies among three statements:

1. **The optimal choice count changes monotonically with λ**: usually provable very generally.
2. **Finding λ at the count boundary K**: use binary search once monotonicity is proven and valid bounds exist.
3. **Recovering the exact optimal value for exact K choices**: requires a **supporting condition** on the value function with respect to K; it does not follow automatically from the first two statements.

This lesson develops partitioning an array into segments with squared-length costs, proves monotonicity via inequalities, explains tie-breaking rules, presents complete Java 17+ code, and exhibits a counterexample where penalty search gives a wrong answer when lacking **discrete convexity**.

## 1. Recognizing problems optimizable via penalty search

A typical problem has the form:

- There are many different valid solutions.
- Each solution x has original cost or profit **base(x)**.
- Each solution has component count **count(x)**, such as number of partitioned segments.
- Requirement: **count(x)=K**.
- Adding K into the state increases state count from O(n) to O(nK), with transitions growing accordingly.
- Without forcing K, simply adding a fixed fee per choice allows solving the subproblem via a lower-dimensional DP.

For example: partition an array of length n into **exact K nonempty contiguous segments**. Each segment [j,i) costs cost(j,i). Exact-K DP is typically:

**exact[k][i] = min_{j<i} (exact[k−1][j] + cost(j,i))**,

using only j that keep all k segments nonempty.

Count k must be tracked in each state, so checking all j requires up to O(Kn²) transitions.

Instead of storing k, try a penalty λ: **each time a new segment is opened, add λ to the cost**. Then:

**dpλ[i] = min_{j<i} (dpλ[j] + cost(j,i) + λ)**.

This problem has only one dimension i. However, to tell whether λ creates too many or too few segments, the DP must return **two fields**: the optimal penalized cost and the number of segments of the chosen plan.

### Not every case fits

The technique does not automatically apply when:

- DP complexity even after adding the fee remains too large for the limits.
- **One usage** cannot be defined cleanly.
- The set of valid solutions depends on λ in an uncontrolled way.
- No bounds on λ enclosing the needed count transition can be found.
- The exact-K optimum is **not supported** by a linear penalty.

The last point is a major mathematical trap: even when count varies monotonically, the value-recovery expression may **only be a bound**, not the answer.

## 2. From the exact-K problem to the penalized problem

Let S be the set of feasible solutions. Each x∈S has:

- **cost(x)**: original cost.
- **cnt(x)**: number of groups/segments/choices.

Define the exact-k problem:

**f(k) = min{ cost(x) : x∈S and cnt(x)=k }**.

When k is infeasible, treat f(k) as +∞. The original goal is **f(K)**.

Given penalty λ, define the relaxed problem:

**F(λ) = min_{x∈S} [cost(x)+λ×cnt(x)]**.

Grouping plans by group count:

**F(λ) = min_k [f(k)+λ×k]**.

Meaning:

- Positive λ: using more groups pays more fee.
- Increasing λ: optimal solutions tend to use **fewer groups**.
- Negative λ: adding groups can be rewarded in a minimization model, tending to create more groups.
- For the same λ, multiple different group counts may share the **same total penalized cost**.

For instance, if k=4 has original cost 16 and k=5 has original cost 14, at λ=2:

~~~text
4 groups: 16 + 2*4 = 24
5 groups: 14 + 2*5 = 24
~~~

At a tie, which plan gets chosen depends on the **tie-breaking rule**. This rule must be designed consistently because binary search relies on the **returned group count**.

### How DP stores states

A penalized DP state is typically a pair:

**State = (penalizedCost, groups)**.

When adding a segment of original cost c:

**candidateCost = previous.penalizedCost + c + λ**,

**candidateGroups = previous.groups + 1**.

Compare candidates by **penalizedCost first**, using `groups` only to break ties. Never prioritize fewer groups before minimizing penalized cost: doing so changes the problem.

## 3. Proof that optimal group count is nonincreasing as λ increases

This is the foundation of **binary search on the penalty**, and can be proven without a specific DP transition formula.

Take two penalties **λ₁<λ₂**.

Let A be an optimal solution at λ₁; it has original cost a and group count p.

Let B be an optimal solution at λ₂; it has original cost b and group count q.

Since A is optimal at λ₁:

**a+λ₁p ≤ b+λ₁q**.  (1)

Since B is optimal at λ₂:

**b+λ₂q ≤ a+λ₂p**.  (2)

Add (1) and (2), then rearrange:

**(λ₂−λ₁)(q−p) ≤ 0**.

Because λ₂−λ₁>0, it follows that **q≤p**.

**Conclusion:** For minimization with fee +λ×cnt, increasing λ cannot increase the optimal group count. This holds even when picking arbitrary optimal solutions at two **different** λ.

This yields a monotonic check function, e.g.:

**good(λ) = [count(λ) ≥ K]**.

As λ increases, `good` behaves as:

~~~text
true, true, true, ..., true, false, false, ..., false
~~~

Given two bounds bracketing the transition point, we can find the **largest λ that is still good**.

### Things that CANNOT be inferred

- Group count does not necessarily decrease **by 1 at a time**; it can jump from 8 down to 4.
- There is no guarantee a λ exists making DP return exact **K groups**.
- There is no guarantee every feasible k achieves the minimum in the penalized problem at some λ.
- There is no guarantee an exact-K plan can be constructed immediately from a penalized solution with count ≠ K.
- There is no guarantee f(K)=F(λ)−λK without a supporting condition.

**Monotonicity helps find the transition point; correctness of the recovered value is a separate question.**

## 4. Tie-breaking rule: prefer more or fewer groups?

This lesson uses one consistent rule:

**Minimize penalized cost first; on ties, pick the plan with MORE groups**.

Called the **MORE tie-breaker**.

~~~text
better(a,b):
    if a.penalizedCost < b.penalizedCost: choose a
    if a.penalizedCost > b.penalizedCost: choose b
    if a.groups > b.groups:               choose a
    if a.groups < b.groups:               choose b
    if still tied: choose deterministically
~~~

With MORE, we search for the **largest integer penalty** such that count(λ)≥K. At a point where two group counts tie in penalized cost, MORE keeps the plan with **more groups**, so the tie point counts as staying on the `good` side of some thresholds.

One can design the opposite, **FEWER**, preferring fewer groups. Then the search boundary direction and whether value is recovered at λ or λ−1 may differ. Do not copy MORE's logic and simply flip the `groups` comparison without re-checking boundaries.

Tie-breaking **does not change the value F(λ)**, yet can change **count(λ)**. That is why both fields must be stored in DP.

## 5. Duality: F(λ)−λK is a lower bound, not automatically the answer

For any exact-K solution, in particular one achieving f(K), it is also a valid plan when dropping the exact-K constraint. Therefore:

**F(λ) ≤ f(K)+λK**.

Hence:

**F(λ)−λK ≤ f(K)**.

This is a **lower bound** for **minimizing cost with exact K groups**. One can find λ maximizing this lower bound, yet must not assume the bound always equals the answer.

### Equality condition

If an optimal solution to the penalized problem at λ uses **exact K groups**, then:

**F(λ)=f(K)+λK**,

and hence:

**f(K)=F(λ)−λK**.

Proof: If a penalized optimum uses K groups while a cheaper exact-K plan existed in original cost, that cheaper plan would also have lower penalized cost, contradicting optimality.

Notably, **DP may return a solution with count>K due to tie-breaking**, while **another tied penalized optimum has exact K groups**. In that case the formula remains exact. One must consider the **set of all tied optimal solutions**, not just the single count DP happened to return.

If no λ makes k=K achieve the minimum of f(k)+λk, the recovery formula **has a duality gap** and can be wrong.

## 6. Discrete convexity is an important sufficient condition

For minimization, let the exact-k optimal value be f(k). When all group counts k=1..n are feasible, a common sufficient condition is **discrete convexity** of f:

**f(k−1)+f(k+1) ≥ 2f(k)**,

equivalently:

**f(k−1)−f(k) ≥ f(k)−f(k+1)**.

If adding groups reduces cost, this condition says the **marginal benefit of each additional group is nonincreasing** as group count grows.

For k strictly inside the feasible range, pick penalty in the interval:

**f(k)−f(k+1) ≤ λ ≤ f(k−1)−f(k)**.

When f is discretely convex, this interval is nonempty and k minimizes **f(t)+λt** over all feasible t, even if tied with other t. Therefore:

**F(λ)=f(k)+λk**, making the recovery formula exact.

If costs are integers, f(k) are integers, and the difference bounds are integers; an **integer λ** can be chosen. If costs are real, supporting points may be non-integer reals.

**Key point:** nonincreasing count(λ) is a general consequence of penalized optimization, and **does not mean** f(k) is convex. Convexity/supportability must be proven from the specific problem's properties.

### Supporting lines

Each group count k defines a line in λ:

**Lₖ(λ)=f(k)+kλ**.

Then **F(λ)=minₖ Lₖ(λ)** is the **lower envelope** of those lines. A value k is supported when its line touches the lower envelope at some λ.

If point (K,f(K)) lies **on** the proper lower envelope, F−λK recovers the exact value. If it lies **strictly above**, no λ makes count=K penalized-optimal, yielding only a lower bound.

This connects WQS, Lagrangian relaxation, and the **geometry of the value function with respect to choice count**.

## 7. Example with proven support: partitioning n elements into K contiguous segments

There are n elements in a sequence. Partition into **K nonempty contiguous segments**, skipping no elements, each segment having integer length d>0. A segment of length d costs:

**cost(d)=d²**.

Total cost of a partition is **∑ dᵢ²**, where ∑dᵢ=n and segment count is K.

Example n=8,K=3:

~~~text
Partition by lengths: 3, 3, 2
Total cost:           9 + 9 + 4 = 22
~~~

Example n=8,K=5:

~~~text
Partition by lengths: 2, 2, 2, 1, 1
Total cost:           4 + 4 + 4 + 1 + 1 = 14
~~~

This is an illustrative model with a closed-form answer, intended to **verify the penalty-search technique**. In real problems, segment cost may depend on input values inside the segment so a simple closed formula below no longer exists.

### 7.1. Proof that segments must be balanced

If two segments have lengths a,b with a≥b+2, moving one element from the longer segment to the shorter changes total cost by:

**(a−1)²+(b+1)²−a²−b²=−2(a−b)+2<0**.

Thus a plan with two segments differing by 2 or more **cannot be optimal**. Optimal segment lengths differ by at most 1.

Set:

**q=floor(n/K)** and **r=n mod K**.

Then there are K−r segments of length q and r segments of length q+1. Optimal value:

**f(K)=(K−r)q² + r(q+1)²**.

This formula serves as an **independent reference** when testing WQS code and exact-K DP.

In the squared-length model, one can check from the balanced formula that differences **f(k)−f(k+1)** are nonincreasing in k; hence **f is discretely convex**. Therefore every K between 1 and n is supported, and WQS returns the **exact value** f(K).

### 7.2. Standard exact-K DP

Let:

**exact[g][i] = minimum cost to partition the first i elements into exact g nonempty segments**.

Base cases:

- exact[0][0]=0.
- Invalid states equal +∞.

Formula for g≥1, i≥g:

**exact[g][i]=min_{g−1≤j<i} (exact[g−1][j]+(i−j)²)**.

The last segment is [j,i), of length i−j. The prefix must split into exact g−1 segments.

Direct version:

- O(Kn) states.
- O(n) candidates j per state.
- **O(Kn²)** time, **O(Kn)** memory.

This is a correct solution independent of penalty techniques, useful for verification and when f is unsupported.

### 7.3. Penalized DP reduced to one dimension

Let `best[i]` be the minimum total penalized cost to partition **i elements** into any number of segments.

**best[0]=0**, count[0]=0.

For i≥1:

**best[i]=min_{0≤j<i} [best[j]+(i−j)²+λ]**.

Each transition picks last segment [j,i), incrementing count by 1. Under MORE, if candidates tie in cost, pick the candidate with **larger count**.

Each call `evaluate(λ)`:

- Time **O(n²)**.
- Space **O(n)**.
- Returns **(F(λ),count(λ))**.

Running O(log B) times over a penalty range of size B takes **O(n² log B)** in the demo. With linear/convex-hull-trick DP optimization, each evaluation can be reduced further.

## 8. Crucial example: count can jump past K and still recover accurately

For n=8, the values f(k) are:

| k | f(k) | Optimal segments |
| ---: | ---: | --- |
| 1 | 64 | [8] |
| 2 | 32 | [4,4] |
| 3 | 22 | [3,3,2] |
| 4 | 16 | [2,2,2,2] |
| 5 | 14 | [2,2,2,1,1] |
| 6 | 12 | [2,2,1,1,1,1] |
| 7 | 10 | [2,1,1,1,1,1,1] |
| 8 | 8 | [1,1,1,1,1,1,1,1] |

Consider **λ=2**:

~~~text
k=4: f(4)+2*4 = 16+8  = 24
k=5: f(5)+2*5 = 14+10 = 24
k=6: f(6)+2*6 = 12+12 = 24
k=7: f(7)+2*7 = 10+14 = 24
k=8: f(8)+2*8 = 8+16  = 24
~~~

Hence **F(2)=24**. Many group counts tie as optimal, and MORE returns **count(2)=8**.

We wanted K=5, so the chosen count **does not equal K**. Nevertheless, k=5 also belongs to the tied penalized-optimal solutions (by convexity), so:

**f(5)=F(2)−2×5=24−10=14**.

At **λ=3**, the plan using k=4 groups becomes strictly better:

- k=4: 16+3×4=28.
- k=5: 14+3×5=29.
- k=8: 8+3×8=32.

Thus λ=2 is the **largest integer penalty with count(λ)≥5** under MORE. Count can jump from **8 down to 4** without DP ever returning 5,6,7, yet the **exact-K=5 value is still recovered**.

Another case:

**n=8,K=3,λ=10**: k=2 and k=3 tie at penalized cost **52**. MORE returns k=3, so f(3)=52−10×3=22.

**n=7,K=3,λ=8**: F(8)=41, count=3, and f(3)=41−8×3=17.

**The returned count need not equal K**, yet a proof that **k=K is supported** is mandatory before applying the recovery formula.

## 9. Binary searching the penalty with the MORE rule

We use **minimize cost+λcount**, breaking ties by **more groups**. As λ increases, count is nonincreasing. Set:

**good(λ) = [count(λ)≥K]**.

Find the **largest integer λ still good**.

~~~text
lo = smallest_penalty_definitely_good
hi = upper_bound_large_enough_to_cover_transition

while lo < hi:
    mid = lo + (hi-lo+1)/2   // integer division, round up

    state = evaluate(mid)

    if state.groups >= K:
        lo = mid
    else:
        hi = mid-1

lambda = lo
state = evaluate(lambda)
answer = state.penalizedCost - lambda*K
~~~

### Why must mid round up?

If lo+1=hi and mid=(lo+hi)/2 rounds down, we get mid=lo. When good(mid) is true and lo=mid updates, lo never advances, causing an **infinite loop**. Rounding up guarantees hi is checked when two values remain.

### Choosing bounds in the squared-length example

For n>0 and 1≤K≤n:

- **λ=0**: n segments of length 1 are optimal, so count(0)=n≥K.
- **λ=n²**: one segment is optimal or no worse than any multi-segment partition; with the positive squared cost of this example, the single-segment plan dominates for n≥2. For K=1, every count≥1 so `good` holds everywhere — returning hi remains valid.

Thus we can search within **[0,n²]**. These bounds are **proven specifically for this example**, not universal bounds for Aliens trick.

In general problems, derive bounds from cost limits or expand the search range safely. Some problems need **negative λ** to encourage enough groups. Do not hardcode [0,10⁹] and treat it as a theorem.

### Integer vs real λ

If f(k) are integers and discretely convex, the supporting interval has integer endpoints so an integer λ exists. If costs have fractional parts, supporting λ may be non-integer; running integer binary search and claiming exactness is invalid.

With floating point, tie comparisons and subtracting λK suffer rounding error. Prefer integer or rational arithmetic whenever the problem permits.

## 10. Java 17+: standalone runnable program

The program below implements three **independent solutions for cross-checking**:

1. **WQS penalty search**: 1D penalized DP, integer binary search, MORE tie-breaking.
2. **Exact-K DP**: direct `dp[g][i]` table, serving as reference.
3. **Balanced-partition formula**: computes f(K) from lengths q and q+1.

The code handles n=0,K=0 as a separate empty case; for n>0 requires 1≤K≤n. The limit n≤2000 simply keeps the Java demo from taking excessive time/memory with O(n²log n) DP and exact-K O(Kn²), not a mathematical limitation of WQS.

~~~java
import java.util.Arrays;

public class PenaltySearchDpDemo {

    private static final int MAX_N = 2000;

    record State(long penalizedCost, int groups) {}

    record Answer(long minimumCost, long penalty,
                  long relaxedCost, int relaxedGroups) {}

    // Minimize sum(length^2 + lambda); tie: more groups.
    static State evaluate(int n, long lambda) {
        long[] dp = new long[n + 1];
        int[] groups = new int[n + 1];

        dp[0] = 0;
        groups[0] = 0;

        for (int i = 1; i <= n; i++) {
            long best = Long.MAX_VALUE;
            int chosenGroups = -1;

            for (int j = 0; j < i; j++) {
                long length = (long) i - j;
                long candidate = dp[j] + length * length + lambda;
                int candidateGroups = groups[j] + 1;

                if (candidate < best
                        || (candidate == best
                            && candidateGroups > chosenGroups)) {
                    best = candidate;
                    chosenGroups = candidateGroups;
                }
            }

            dp[i] = best;
            groups[i] = chosenGroups;
        }

        return new State(dp[n], groups[n]);
    }

    static Answer solveWqs(int n, int k) {
        validate(n, k);

        if (n == 0) {
            return new Answer(0, 0, 0, 0);
        }

        long lo = 0;
        long hi = (long) n * n;

        while (lo < hi) {
            long mid = lo + (hi - lo + 1) / 2;
            State state = evaluate(n, mid);

            if (state.groups() >= k) {
                lo = mid;
            } else {
                hi = mid - 1;
            }
        }

        State chosen = evaluate(n, lo);
        return new Answer(
                chosen.penalizedCost() - lo * k,
                lo, chosen.penalizedCost(), chosen.groups());
    }

    // Exact number of segments: independent DP oracle.
    static long solveExactDp(int n, int k) {
        validate(n, k);
        if (n == 0) {
            return 0;
        }

        long inf = Long.MAX_VALUE / 4;
        long[][] dp = new long[k + 1][n + 1];

        for (long[] row : dp) {
            Arrays.fill(row, inf);
        }
        dp[0][0] = 0;

        for (int g = 1; g <= k; g++) {
            for (int i = g; i <= n; i++) {
                for (int j = g - 1; j < i; j++) {
                    if (dp[g - 1][j] == inf) {
                        continue;
                    }
                    long length = (long) i - j;
                    long candidate = dp[g - 1][j] + length * length;
                    if (candidate < dp[g][i]) {
                        dp[g][i] = candidate;
                    }
                }
            }
        }
        return dp[k][n];
    }

    // For square-length costs, balanced lengths are optimal.
    static long balancedFormula(int n, int k) {
        validate(n, k);
        if (n == 0) {
            return 0;
        }

        long q = n / k;
        long r = n % k;
        return (k - r) * q * q + r * (q + 1) * (q + 1);
    }

    private static void validate(int n, int k) {
        if (n < 0 || n > MAX_N || k < 0 || k > n
                || (n > 0 && k == 0)) {
            throw new IllegalArgumentException(
                    "Expected n from 0 to 2000; k=0 iff n=0, "
                    + "else 1<=k<=n");
        }
    }

    public static void main(String[] args) {
        int[][] tests = {
                {8, 5},
                {8, 3},
                {7, 3},
                {8, 1},
                {1, 1},
                {0, 0}
        };

        for (int[] test : tests) {
            int n = test[0];
            int k = test[1];

            Answer wqs = solveWqs(n, k);
            long exact = solveExactDp(n, k);
            long formula = balancedFormula(n, k);

            if (wqs.minimumCost() != exact || exact != formula) {
                throw new AssertionError("Mismatch: n=" + n
                        + ", k=" + k);
            }

            System.out.println("n=" + n + ", k=" + k
                    + ": " + wqs
                    + " | exactDP=" + exact
                    + " | formula=" + formula);
        }
    }
}
~~~

Save with exact name **PenaltySearchDpDemo.java**, compile and run with **JDK 17 or higher**:

~~~bash
javac PenaltySearchDpDemo.java
java PenaltySearchDpDemo
~~~

Exact expected output:

~~~text
n=8, k=5: Answer[minimumCost=14, penalty=2, relaxedCost=24, relaxedGroups=8] | exactDP=14 | formula=14
n=8, k=3: Answer[minimumCost=22, penalty=10, relaxedCost=52, relaxedGroups=3] | exactDP=22 | formula=22
n=7, k=3: Answer[minimumCost=17, penalty=8, relaxedCost=41, relaxedGroups=3] | exactDP=17 | formula=17
n=8, k=1: Answer[minimumCost=64, penalty=64, relaxedCost=128, relaxedGroups=1] | exactDP=64 | formula=64
n=1, k=1: Answer[minimumCost=1, penalty=1, relaxedCost=2, relaxedGroups=1] | exactDP=1 | formula=1
n=0, k=0: Answer[minimumCost=0, penalty=0, relaxedCost=0, relaxedGroups=0] | exactDP=0 | formula=0
~~~

### Explanation of components

**State** holds `penalizedCost` and `groups`. Transitioning from j to i adds segment [j,i) costing **(i−j)²** plus **λ**. The candidate uses one more group. On equal penalized cost, pick **larger candidateGroups**.

**evaluate** has no K dimension; each penalty runs an O(n²) DP, returning both cost and segment count. The tie-breaking rule must be maintained on every trial of λ, not just the last one.

**solveWqs** finds the largest λ with groups≥K via rounding-up mid. Once found, it re-evaluates `evaluate(λ)`, then computes **penalizedCost−λK**, not `penalizedCost−λ×groups` returned by DP.

**solveExactDp** has an explicit K dimension. It does not depend on penalty search, making it suitable as a verification oracle for small n.

**balancedFormula** uses the theorem that optimal lengths differ by at most 1; this is a third check, independent of both DPs.

The case **n=8,K=5** intentionally shows **relaxedGroups=8**, emphasizing that value recovery remains exact in a supported example even when the chosen penalized plan does not use exact K segments.

## 11. Each penalized DP run can be optimized with CHT

With squared segment cost:

**dp[i] = min_{j<i} [dp[j]+(i−j)²+λ]**.

Expand:

**(i−j)² = i²−2ij+j²**.

Hence:

**dp[i] = i²+λ + min_{j<i} [(−2j)×i + dp[j]+j²]**.

For each finished j, view:

- **Slope mⱼ=−2j**.
- **Intercept bⱼ=dp[j]+j²**.
- Query line value **mⱼ×i+bⱼ** at x=i.

As j increases, slopes decrease; as i increases, query coordinates increase. With a suitable **Convex Hull Trick (CHT)** structure, min queries can be optimized using a hull and monotonic pointer in certain models, lowering each `evaluate` to **O(n) amortized**.

However, WQS requires both the **minimum value and the tie-broken count**. If the hull keeps one optimal-value line while dropping **tied-value** lines that produce larger counts, F(λ) may stay correct while count(λ) breaks, ruining binary search.

When implementing CHT:

1. Each line must carry the source state's `count`.
2. Intersection comparisons must prioritize smaller cost first, then larger count.
3. Line-elimination rules must not drop candidates needed at tie points.
4. Avoid integer-division intersection errors and cross-multiplication overflow.

If `evaluate` drops to O(n) over a penalty range of B integer values, total time can reach **O(n log B)**. Yet performance is only half the story: correctness of `count` and supportability of f(K) must still be proven.

## 12. Counterexample: monotonicity alone is not enough for exact-K recovery

Consider partitioning 3 elements into contiguous segments with artificial costs:

- Segment of length 1: cost **0**.
- Segment of length 2: cost **10**.
- Segment of length 3: cost **0**.

Then:

| K | A partition | f(K) |
| ---: | --- | ---: |
| 1 | [3] | 0 |
| 2 | [1,2] or [2,1] | 10 |
| 3 | [1,1,1] | 0 |

We want **exact K=2**; true answer is **10**.

Penalized function:

**F(λ)=min(λ, 10+2λ, 3λ)**.

- If λ>0: one segment costs λ and is optimal.
- If λ<0: three segments cost 3λ and are optimal.
- If λ=0: k=1 and k=3 tie at 0; MORE chooses k=3.

Optimal count is:

~~~text
negative lambda: count=3
lambda = 0:      count=3 (MORE tie)
positive lambda: count=1
~~~

Count remains **nonincreasing** in λ. Yet **no λ makes k=2 optimal**, because k=2's cost is always worse than one of k=1 and k=3.

Finding the largest integer λ with count≥2 gives λ=0; F(0)=0; recovery expression:

**F(0)−0×2=0**,

whereas **f(2)=10**. The formula yields only **lower bound 0**, not the exact value.

The reason is **f is not discretely convex**:

**f(1)+f(3)=0 < 2f(2)=20**.

Point k=2 does not lie on a lower envelope supportable by any penalty line.

**Compare the two phenomena:**

- n=8,K=5 with squared cost: count jumps past K yet **the value is still exact** because K is supported.
- Cost example [0,10,0]: count jumps past K and **the value is wrong** because K is not supported.

One cannot judge correctness by whether count jumps past K; one must examine the **structure of function f(k)**.

## 13. Maximization problems and penalty sign

If the original problem requires **maximizing profit** `reward(x)` with exact K groups, define:

**G(λ)=max_x [reward(x)−λ×cnt(x)]**.

Increasing λ still penalizes using more groups, so optimal count remains nonincreasing in λ.

For any exact-K solution:

**G(λ)≥reward(x)−λK**,

so if g(K) is exact-K maximum reward:

**g(K)≤G(λ)+λK**.

Here G(λ)+λK is an **upper bound**, whereas F(λ)−λK in minimization is a **lower bound**. Equality requires the corresponding supporting condition, typically related to **discrete concavity** of g(k).

| Objective | Penalized problem | Count as λ increases | Recovery check value |
| --- | --- | --- | --- |
| Min cost exact K | min(cost+λcount) | Nonincreasing | F(λ)−λK, lower bound |
| Max reward exact K | max(reward−λcount) | Nonincreasing | G(λ)+λK, upper bound |

Never copy plus/minus signs from minimization to maximization without redefining the **objective function and inequality direction**.

## 14. Recovering optimal value vs reconstructing an exact-K plan

WQS typically returns the **optimal value** for exact K, yet the plan picked by penalized DP may use **other than K groups**.

For instance, n=8,K=5, λ=2, MORE DP picks **8 unit segments**, whereas the exact-K value is **14**. To **print a 5-segment partition** in this special model, use balanced lengths:

~~~text
Lengths:  [2,2,2,1,1]
Segments: [0,2), [2,4), [4,6), [6,7), [7,8)
Costs:    4+4+4+1+1 = 14
~~~

One cannot simply take the 8 segments of the penalized solution and claim it is an "exact-K solution." For other problems, reconstruction may require:

- Storing an exact-K table and tracing back when bounds are small enough.
- Designing a construction rule from tied penalized-optimal solutions, proven to preserve total cost.
- Using problem-specific structure to build exact K groups.
- Storing extra predecessor/path information if tracing back to the target group count is possible.

**Having f(K) does not automatically give a plan achieving f(K)**. Problem output requirements determine whether an additional reconstruction algorithm is needed.

## 15. Complexity, search domain, and overflow

| Approach for segment cost d² | Time | Space |
| --- | --- | --- |
| Direct exact-K DP | **O(Kn²)** | O(Kn) |
| Each `evaluate(λ)` via 1D DP | **O(n²)** | O(n) |
| WQS + binary search over B values of λ | **O(n² log B)** | O(n) |
| WQS if `evaluate` is optimized to O(n) | **O(n log B)** | Structure-dependent |
| Specific balanced formula for d² | **O(1)** | O(1) |

Note: for the d² example with an O(1) formula, **WQS is not the fastest method**; the example's purpose is illustrating and verifying the technique. The real benefit appears in problems where f(K) lacks a closed form while `evaluate(λ)` runs faster than DP with an extra K dimension.

### Choosing numeric types

- Segment length d costs d², so cast to `long` **before squaring** if d can be large.
- Penalized cost adds **λ×count**, which can exceed `int`.
- If using sentinel INF, never add to INF when source state is unreachable.
- Do not subtract two `long` values in a comparator if overflow is possible; use `Long.compare`.
- The demo bounds n≤2000 so calculations stay safely in `long`. Problems with huge costs require separate bound analysis.

### Choosing bounds for other problems

No single constant `hi` fits all problems. Examine total cost bounds, maximum group count, and sign of λ. When λ can be negative, search bounds must cover both sides of zero. If using floating point, epsilon and tie-breaking must be engineered from error bounds rather than guesswork.

## 16. Common mistakes

1. **Believing monotonic count guarantees exact recovery.** Missing the support condition for K.
2. **Forgetting to add λ exact once per opened group.** Count and penalty go out of sync.
3. **Counting split points instead of segments** while still subtracting λ×K. K segments have K−1 internal cuts.
4. **Storing only penalized cost without group count.** Cannot binary search on count.
5. **No tie-breaking rule**, or using different tie-breaking across `evaluate` calls.
6. **Prioritizing count before cost**, so DP no longer optimizes the penalized objective.
7. **Searching the wrong boundary** when switching MORE to FEWER.
8. **Rounding mid down** when searching for largest true via `lo=mid`, causing an infinite loop.
9. **Unproven λ bounds**; result may hit an artificial boundary.
10. **Assuming λ must be nonnegative** even when the problem needs negative λ to reward groups.
11. **Declaring WQS wrong whenever count skips K**, overlooking multiple tied optimal counts.
12. **Declaring WQS always right whenever count skips K**, overlooking non-convex counterexamples.
13. **Subtracting penalty using actual returned count** instead of K when recovering f(K).
14. **Mixing up lower and upper bounds** between min and max.
15. **Treating a penalized plan with count≠K as an exact-K partition**, even when the recovered value is right.
16. **Forgetting infeasible K**, such as K>n with required nonempty segments.
17. **Setting infeasible cost to 0** instead of INF/valid flag.
18. **Using `int` for squared costs and λK**, causing overflow.
19. **Optimizing with CHT while dropping tied counts** when two lines share the same value.
20. **Copy-pasting one WQS template for every problem** without analyzing value-function structure in group count.

## 17. Testing and cross-checking against the slow problem

For small inputs, the surest way to check the transformation and λ search is keeping a **slow but correct exact-K DP**.

For each small n and every feasible K:

1. Compute f(K) directly by group count.
2. Compute WQS with MORE, comparing **F(λ)−λK** against f(K).
3. Compare against the **balanced formula** if the problem has an independent formula.
4. Sweep a range of λ to confirm **count(λ) is nonincreasing**.
5. At boundary λ, verify count(λ)≥K and at λ+1 count<K when a transition exists.
6. Test edge cases **n=0,K=0**, **n=1,K=1**, **K=1**, **K=n**.
7. Test long tie stretches, especially n=8,K=5.
8. Test a non-convex f like [0,10,0] to avoid claiming equality when only a duality bound holds.

Expected table for the Java program:

| n | K | Boundary λ | F(λ) | Count under MORE | f(K) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 5 | 2 | 24 | 8 | 14 |
| 8 | 3 | 10 | 52 | 3 | 22 |
| 7 | 3 | 8 | 41 | 3 | 17 |
| 8 | 1 | 64 | 128 | 1 | 64 |
| 1 | 1 | 1 | 2 | 1 | 1 |
| 0 | 0 | 0 | 0 | 0 | 0 |

A test verifying only **F(λ)** without verifying **count(λ)** can miss tie-breaking bugs. Likewise, observing monotonic count in tests does not prove **convexity of f(K)** in general problems.

## 18. Self-check questions

**Q1.** In minimizing cost+λcount, as λ increases, how does the optimal solution's count behave?  
**Answer:** **Nonincreasing**. Proven using the two optimality inequalities at λ₁<λ₂.

**Q2.** Why must penalized DP return a pair (cost,count) rather than just cost?  
**Answer:** Because binary search needs the group count used to know whether λ still lies in the count≥K region.

**Q3.** When two solutions tie in penalized cost using 4 and 8 groups, which does MORE pick?  
**Answer:** The **8-group** solution.

**Q4.** For minimization, is F(λ)−λK a lower or upper bound on f(K)?  
**Answer:** **Lower bound**, because F(λ)≤f(K)+λK.

**Q5.** With n=8,K=5, at λ=2 we have F=24 and chosen count 8. What is f(5)?  
**Answer:** **14**, equal to 24−2×5; valid because k=5 is supported.

**Q6.** Must the returned count equal K to deduce the exact-K value?  
**Answer:** Not necessarily. Yet one must prove there exists a tied penalized optimum with exact K, or an equivalent supporting condition.

**Q7.** Why does f(1)=0,f(2)=10,f(3)=0 prevent WQS from recovering f(2)?  
**Answer:** Because k=2 does not lie on the supported lower envelope; group count jumps from 3 to 1 without k=2 ever being penalized-optimal at any λ.

**Q8.** What difference inequality defines discrete convexity of f(k)?  
**Answer:** f(k−1)+f(k+1)≥2f(k).

**Q9.** Why does binary search finding the largest true λ round mid up?  
**Answer:** To avoid getting stuck when lo+1=hi.

**Q10.** For maximizing reward, setting G(λ)=max(reward−λcount), what is the exact-K bound formula?  
**Answer:** g(K)≤G(λ)+λK; this is an **upper bound**.

**Q11.** Why is obtaining f(K) not enough to print a solution?  
**Answer:** Penalized DP may pick count≠K. Outputting exact K groups requires separate reconstruction or constructing an exact-K plan.

**Q12.** If `evaluate(λ)` is optimized to O(n) and binary search runs over B penalty values, what is total time?  
**Answer:** **O(n log B)** under constant-time DP operations.

## 19. Summary

**Penalty search** turns an exact-K constraint into a parameter influencing choice count:

- Relax the problem: **F(λ)=min_x(cost(x)+λcnt(x))**.
- In penalized DP, track **(penalized cost, group count)**.
- Use a consistent tie-breaking rule, such as **prefer more groups**.
- Prove **count is nonincreasing** as λ increases.
- Find the **largest integer λ with count≥K** within proven bounds.
- Apply **f(K)=F(λ)−λK** only when **K is supported**; a common sufficient condition is **discrete convexity of f(k)**.
- Distinguish **optimal value** from **outputting a plan with exact K groups**.
- For maximization, use appropriate penalty signs and upper-bound inequalities.
- If f is unsupported, WQS may give only a **duality bound**; fall back to exact-K DP or another proven technique.

**Core mindset to remember:** monotonicity finds the penalty quickly, yet **a supporting theorem is what turns the penalized result into the exact-K answer**. Both parts must be verified separately before applying Aliens trick to a new dynamic programming problem.
