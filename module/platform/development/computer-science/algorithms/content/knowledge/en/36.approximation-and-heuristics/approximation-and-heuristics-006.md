# Value Scaling for Knapsack Approximation Schemes

**Value scaling** (*profit scaling*) is a key technique for designing a **Fully Polynomial-Time Approximation Scheme (FPTAS)** for the **0/1 Knapsack** problem. The idea is to **keep item weights and capacity unchanged**, while replacing large profit values with smaller integers obtained by **dividing by a scaling factor K and taking the floor**. Instead of running dynamic programming over huge profit totals, we run dynamic programming over scaled profits, bounded polynomially in the number of items n and \(1/\varepsilon\).

This is not merely a RAM-saving trick: an FPTAS must simultaneously satisfy two requirements:

1. **Feasibility:** the returned solution does not exceed capacity W.
2. **Approximation guarantee:** for every \(\varepsilon\in(0,1]\), if OPT is the optimal value and ALG is the returned solution's value, then:

\[
\boxed{(1-\varepsilon)\,OPT\le ALG\le OPT.}
\]

In addition, the running time must be **polynomial in the input length and \(1/\varepsilon\)**. That distinguishes an FPTAS from unguaranteed heuristics or pseudopolynomial algorithms that depend directly on the numerical magnitude of the profits.

This lesson stays strictly within **0/1 Knapsack with nonnegative weights and values**, proves the \(1-\varepsilon\) guarantee, explains choosing K from the **largest feasible single-item value**, implements **DP over scaled profit sums**, handles items rounded down to 0, floating-point pitfalls, and integer overflow, and builds a **standalone Java 17+ program** using exact rational arithmetic with `BigInteger`. Examples are cross-checked against exact brute-force optima on small inputs, along with a verification suite using a fixed random seed.

## 1. Review of the 0/1 Knapsack Problem

Given n items, where item i has:

- **Weight** \(w_i\ge0\).
- **Value/profit** \(v_i\ge0\).
- **Knapsack capacity** \(W\ge0\).

Each item may be **chosen at most once**. We want to choose an index subset \(S\subseteq\{0,\ldots,n-1\}\) such that:

\[
\sum_{i\in S}w_i\le W
\]

and maximize:

\[
\boxed{V(S)=\sum_{i\in S}v_i.}
\]

Optimal value:

\[
\boxed{OPT=\max_{\sum_{i\in S}w_i\le W}\sum_{i\in S}v_i.}
\]

This is an **optimization** problem, not the subset-sum decision problem “does a subset sum to S”. Every valid solution has value \(\le OPT\).

### Distinguishing 0/1, Unbounded, and Fractional Knapsack

| Variant | Copies per Item Allowed? | Fractional Items Allowed? | Notes |
|---|---|---|---|
| **0/1 Knapsack** | 0 or 1 | No | Main focus of this lesson |
| **Unbounded Knapsack** | Multiple times | No | Different state transition; proof does not transfer verbatim |
| **Fractional Knapsack** | Fractions allowed | Yes | Greedy by value/weight ratio is exact under standard assumptions |

Applying the **fractional** algorithm to **0/1** by mistake could ask to take “0.4 of an item”, violating the indivisibility requirement.

## 2. Why Does This Problem Need Approximation?

0/1 Knapsack has a classic dynamic programming algorithm indexed by **capacity** W:

\[
dpWeight[c]=\text{maximum value achievable with total weight at most }c.
\]

With dense transitions, time is \(O(nW)\) and space can be \(O(W)\).

Another approach is **DP by total value**. Define:

\[
dpValue[p]=\text{minimum weight required to achieve exact total profit }p.
\]

If \(V=\sum_i v_i\), the algorithm iterates p from 0 to V:

\[
\boxed{\text{Time }O(nV),\quad\text{Space }O(V).}
\]

Both methods can be **very fast when numerical parameters are small**, yet W or V needs only \(\Theta(\log W)\) or \(\Theta(\log V)\) bits in binary encoding. When W or V is huge, allocating arrays proportional to those numbers becomes impractical.

**Example:** an item of value \(10^{12}\) needs only about 40 bits to store, yet a profit DP array over \(0,\ldots,10^{12}\) would require over a trillion states. The **O(nV)** algorithm is **pseudopolynomial**, not polynomial in the bit length of V.

FPTAS solution: replace \(v_i\) by smaller \(v_i'\) whose sum is only \(O(n^2/\varepsilon)\), while proving the true value lost is at most \(\varepsilon OPT\).

## 3. Definition of an FPTAS

For a **maximization** problem, an algorithm parameterized by \(\varepsilon\in(0,1]\) is an **FPTAS** if:

- For every valid input, it always returns a **feasible** solution.
- The returned value ALG satisfies:

\[
\boxed{ALG\ge(1-\varepsilon)OPT.}
\]

- Running time is polynomial in **the encoded input size** and **\(1/\varepsilon\)**.

### Comparing Algorithm Classes

**Heuristic:** a rule of thumb that may give good solutions, yet without proof **cannot claim a ratio guarantee**.

**Constant-factor approximation:** achieves a fixed fraction, such as ≥1/2 OPT, independent of an arbitrary parameter.

**PTAS:** for each fixed \(\varepsilon>0\), runs in time polynomial in input size, though the polynomial's degree may depend on \(1/\varepsilon\). Formally, \(n^{1/\varepsilon}\) is polynomial in n for fixed \(\varepsilon\), yet **not polynomial in \(1/\varepsilon\)**.

**FPTAS:** additionally runs in time polynomial in \(1/\varepsilon\), e.g., \(O(n^3/\varepsilon)\) arithmetic operations with polynomially bounded intermediate numbers.

Key point: smaller \(\varepsilon\) brings the guarantee closer to OPT, yet **time and memory can grow sharply**. Do not read “FPTAS” as “blazingly fast at any precision”.

## 4. Foundation: DP by True Value

Before scaling, consider states:

\[
D_i[p]=\text{minimum weight to pick from the first i items with exact value }p.
\]

Conventions:

- \(D_0[0]=0\).
- \(D_0[p>0]=+\infty\), meaning p is not yet reachable.
- For item i with \((w_i,v_i)\):

\[
\boxed{D_{i+1}[p]=
\min\left(D_i[p],\,D_i[p-v_i]+w_i\right)}
\]

if \(p\ge v_i\); when p is smaller than \(v_i\), only the skip branch applies.

The answer is the largest p with \(D_n[p]\le W\).

### Interpreting the State

At the same total profit p, a solution of weight 5 is always **at least as good as** one of weight 7, because it leaves more room for subsequent items. Hence we only need to store the **minimum weight** for each p.

This makes profit-indexed DP a natural way to maximize value: it retains exactly the information needed to check the weight constraint later.

### Optimizing Space to One Dimension

One can use a 1D array `D[p]` and update **p from high to low** so each item is used at most once:

~~~text
D[0]=0
D[p>0]=INF

for each item (weight w, value v):
    for p from totalValue down to v:
        D[p] = min(D[p], D[p-v] + w)
~~~

If p were iterated ascending, a state just updated from the current item could be reused in the same pass, inadvertently turning 0/1 into unbounded knapsack.

**Limitation:** the range of p has length \(V=\sum v_i\), which can be huge even for short binary inputs. Value scaling directly resolves this.

## 5. Preparation: Filtering Unnecessary Items

Before scaling, assume **nonnegative weights and values**.

We can discard:

1. Items with \(w_i>W\): they can never belong to any feasible solution because all other item weights are nonnegative.
2. Items with \(v_i=0\): they never increase the objective, so dropping them never lowers OPT. This holds even if their weight is 0.

Let **m** be the number of **remaining** items. Each retained item satisfies:

\[
0\le w_i\le W,\qquad v_i>0.
\]

If m=0, no positive-value item is feasible. The empty set has value 0 and is optimal, so return **0** immediately.

### Why Is Pre-Filtering Essential to the Proof?

Define:

\[
\boxed{P=\max_{1\le i\le m}v_i.}
\]

Because every retained item **fits in the knapsack on its own**, at least one feasible solution is **picking the item of value P alone**. Hence:

\[
\boxed{0<P\le OPT.}
\]

The inequality \(P\le OPT\) is the bridge that converts an error bound in terms of P into one in terms of OPT.

**Dangerous mistake:** setting P to the value of **an overweight item that cannot be picked** can yield P≫OPT; then the bound \(\varepsilon P\) is no longer guaranteed smaller than \(\varepsilon OPT\). Hence in this scaling choice, **P must be taken over individually feasible items**.

## 6. Choosing the Scaling Factor K

For m>0 and \(\varepsilon\in(0,1]\), set:

\[
\boxed{K=\frac{\varepsilon P}{m}.}
\]

Define the **scaled values**:

\[
\boxed{q_i=\left\lfloor\frac{v_i}{K}\right\rfloor.}
\]

Each \(q_i\) is a nonnegative integer. We solve a **new** 0/1 knapsack problem with:

- **Original weights** \(w_i\).
- **DP profits** \(q_i\).

After finding a weight-feasible subset maximizing total q, we **evaluate the solution using the true value sum \(\sum v_i\)** of the chosen items, not treating the sum of q as the original profit.

### Distinguishing q_i and v_i

For example, if K=2, an original value of 17 becomes:

\[
q_i=\lfloor17/2\rfloor=8.
\]

If K=3, an original value of 17 becomes:

\[
q_i=\lfloor17/3\rfloor=5.
\]

The number q is only a **normalized profit score** for DP; it no longer has the same units as v.

### Why Floor Instead of Nearest-Integer Rounding?

With floor:

\[
\boxed{Kq_i\le v_i<K(q_i+1).}
\]

Or:

\[
\boxed{v_i-K<v_i^\text{scaled}\cdot K\le v_i}
\]

where \(v_i^\text{scaled}=q_i\). Thus the downward rounding loss per item is **strictly less than K**, easily summing to a total loss under mK.

Swapping floor for round or ceil without adjusting the argument can break the inequalities in the proof. An FPTAS must pair its **rounding rule** with its **guarantee proof**.

## 7. How Scaling Shrinks Total DP Profit

For every retained item:

\[
v_i\le P.
\]

Therefore:

\[
q_i=\left\lfloor\frac{v_i}{K}\right\rfloor
\le \frac P K
=\frac{m}{\varepsilon}.
\]

Total scaled value:

\[
Q=\sum_{i=1}^{m}q_i.
\]

Thus:

\[
\boxed{Q\le\frac{m^2}{\varepsilon}.}
\]

This is the core idea of the FPTAS: **Q does not depend directly on the magnitude of the v_i**, and is bounded by m and \(1/\varepsilon\).

Running DP over total q takes:

\[
\boxed{T=O(mQ)=O(m^3/\varepsilon)}
\]

and using a 1D array takes:

\[
\boxed{M=O(Q)=O(m^2/\varepsilon).}
\]

This bound counts arithmetic operations rather than big-integer bit costs, yet with proper multi-precision integer arithmetic total bit complexity remains polynomial in input size and \(1/\varepsilon\).

### Example of State Count

If m=100 and \(\varepsilon=0.1\), the general bound is:

\[
Q\le100^2/0.1=100\,000.
\]

Even if original values are around \(10^{12}\) or \(10^{15}\), **this upper bound on Q does not grow to \(10^{15}\)**. Large true values only affect arithmetic cost, while the **number of DP states** is controlled by m and ε.

Treat this as an **upper bound**, not a prediction that every input uses 100,000 states; actual Q may be much smaller.

## 8. DP over Scaled Profits

Let:

\[
D[s]=\text{minimum weight of a subset with scaled profit sum exactly }s.
\]

Initialize:

\[
D[0]=0,\qquad D[s>0]=+\infty.
\]

For each item \((w_i,q_i)\), update:

\[
\boxed{
D_{\text{new}}[s]
=\min\!\left(D_{\text{old}}[s],D_{\text{old}}[s-q_i]+w_i\right)
}
\]

for \(s\ge q_i\).

Using a 1D array, iterate s **descending**:

~~~text
D[0] = 0
D[s>0] = unreachable

for item i:
    for s descending from currentMax + q_i to q_i:
        if D[s-q_i] is reachable:
            candidateWeight = D[s-q_i] + w_i

            if candidateWeight <= W:
                D[s] = min(D[s], candidateWeight)

answerScaled = largest s with D[s] <= W
~~~

Here we can **skip states exceeding W** immediately, because all weights are nonnegative: adding future items cannot reduce weight. This preserves correctness.

### The Case q_i=0

An item with true value v_i>0 that is very small relative to K can scale to:

\[
q_i=0.
\]

In the demo code, such items are **skipped in the DP phase**. This does not violate the approximation guarantee: each item loses less than K in value, and the total error proof already accounts for this case.

If you want better practical quality, you can add extra tie-breaking to retain q=0 items (especially zero-weight ones), provided you preserve state correctness and stay within the complexity analysis.

The demo chooses the **simple, easily proven rule**: skip q=0 items. This can prevent the approximate solution from **reaching OPT even when capacity remains**, while still satisfying the \(1-\varepsilon\) bound.

## 9. Proof of the 1−ε Approximation Guarantee

This is the most important part of the lesson. Consider m>0; m=0 is already solved optimally by the empty set.

Notation:

- \(S^\star\) is an optimal subset of the filtered items.
- \(OPT=V(S^\star)=\sum_{i\in S^\star}v_i\).
- \(q(S)=\sum_{i\in S}q_i\).
- \(S_A\) is a feasible subset with the **largest sum q** found by scaled-profit DP.
- \(ALG=V(S_A)\) is the **true value** of that solution.

From the definition of floor:

\[
q_i=\left\lfloor\frac{v_i}{K}\right\rfloor
\ge\frac{v_i}{K}-1.
\]

Multiply both sides by K:

\[
\boxed{Kq_i\ge v_i-K.}
\]

Sum over items in \(S^\star\):

\[
Kq(S^\star)\ge
\sum_{i\in S^\star}v_i-|S^\star|K.
\]

Since \(|S^\star|\le m\):

\[
\boxed{Kq(S^\star)\ge OPT-mK.}
\]

DP picks a feasible subset maximizing total q, so:

\[
q(S_A)\ge q(S^\star).
\]

On the other hand, due to flooring:

\[
v_i\ge Kq_i,
\]

which implies:

\[
ALG=V(S_A)\ge Kq(S_A).
\]

Chain the three inequalities:

\[
ALG\ge Kq(S_A)
\ge Kq(S^\star)
\ge OPT-mK.
\]

Substitute \(K=\varepsilon P/m\):

\[
ALG\ge OPT-\varepsilon P.
\]

Since **P≤OPT**:

\[
OPT-\varepsilon P\ge OPT-\varepsilon OPT.
\]

Hence:

\[
\boxed{ALG\ge(1-\varepsilon)OPT.}
\]

At the same time, since \(S_A\) satisfies the capacity constraint:

\[
\boxed{ALG\le OPT.}
\]

**Conclusion:** the algorithm returns a feasible solution with an approximation guarantee of **at least \(1-\varepsilon\) times the optimum**.

### The Proof Does Not Require Values to Be Close Together

Values \(v_i\) can vary enormously. What is essential is that **P comes from feasible items**, **K is chosen properly**, **floor is exact**, and DP solves the scaled optimization over q with original weights and capacity W.

### Worst-Case Deterministic Guarantee, Not Expected Value

This is a **deterministic guarantee**, valid for every input in the model without randomness. If ε=0.2, we get ALG≥0.8 OPT, not “on average across runs it achieves 80% OPT”.

## 10. Hand-Worked Example: Scaled Yet Still Optimal

Given:

| Item | Weight w | Value v |
|---|---:|---:|
| A | 4 | 7 |
| B | 5 | 8 |
| C | 6 | 9 |
| D | 3 | 4 |

Capacity \(W=10\). Choose \(\varepsilon=1/2\).

All four items fit individually, so m=4 and:

\[
P=9,\qquad K=\frac{(1/2)\cdot9}{4}=\frac98=1.125.
\]

Compute q:

\[
\begin{aligned}
q_A&=\lfloor7/(9/8)\rfloor=\lfloor56/9\rfloor=6,\\
q_B&=\lfloor8/(9/8)\rfloor=\lfloor64/9\rfloor=7,\\
q_C&=\lfloor9/(9/8)\rfloor=8,\\
q_D&=\lfloor4/(9/8)\rfloor=\lfloor32/9\rfloor=3.
\end{aligned}
\]

Scaled table:

| Item | Original w | Original v | Scaled q |
|---|---:|---:|---:|
| A | 4 | 7 | 6 |
| B | 5 | 8 | 7 |
| C | 6 | 9 | 8 |
| D | 3 | 4 | 3 |

Total q across all items is \(Q=6+7+8+3=24\), so DP needs only 25 states \([0,24]\).

Relevant pairs:

- A+B: weight 9, true value 15, total q=13.
- A+C: weight 10, true value 16, total q=14.
- B+D: weight 8, true value 12, total q=10.
- C+D: weight 9, true value 13, total q=11.
- B+C: weight 11, infeasible.

Best solution is **A+C**, giving:

\[
\boxed{ALG=16,\quad\text{weight}=10,\quad q=14.}
\]

In this example:

\[
OPT=16
\]

so the approximation algorithm **happens to achieve the true optimum**. The FPTAS only promises ≥8 when ε=1/2 and OPT=16; it does not promise optimality on every instance.

## 11. Example Where Rounding Loses True Value

Consider another input:

~~~text
weights = [6, 1, 2, 5]
values  = [23, 2, 16, 10]
capacity = 4
epsilon = 1/2
~~~

Items of weight 6 and 5 are **overweight** and discarded first. Remaining:

~~~text
weight: [1,2]
value:  [2,16]
~~~

Hence:

\[
m=2,\qquad P=16,\qquad K=(1/2)\cdot16/2=4.
\]

Scaled values:

\[
q=[\lfloor2/4\rfloor,\lfloor16/4\rfloor]=[0,4].
\]

Because the item of value 2 rounds to q=0, this implementation skips it in DP. The algorithm picks the item with:

\[
\boxed{ALG=16,\qquad weight=2,\qquad q=4.}
\]

Yet the true optimum picks **both feasible items**, total weight 3≤4, value:

\[
\boxed{OPT=2+16=18.}
\]

So this is a genuine **suboptimal** example:

\[
ALG=16<18=OPT.
\]

Still, for ε=1/2, the required bound is only:

\[
(1-\varepsilon)OPT=9,
\]

and 16≥9, so the guarantee holds. The example's actual ratio is:

\[
ALG/OPT=16/18\approx0.8889.
\]

Distinguish the **proven worst-case bound** from the **actual ratio** on a given input.

### Why Not Automatically Add q=0 Items Back?

Conceptually, once the best solution in q is found and capacity remains, one might sometimes add a q=0 item to boost true value. However, keeping general DP states and a clean proof requires consistent solution reconstruction, tie-breaking, and DP invariants.

The demo keeps the **skip q=0** rule to highlight rounding and the loss bound. This is not a bug, but a proven design choice.

## 12. Choosing P and K Wrongly Can Break the Guarantee

### P Must Come from Feasible Items

Suppose one item has value \(10^9\) and weight \(10^9\), while knapsack capacity is only 10; items that actually fit have values 5–20.

If P=\(10^9\) is taken over the **entire input** without filtering overweight items, K becomes huge, turning q for most feasible items to 0. The loss bound \(\varepsilon P\) becomes useless because P≤OPT no longer holds.

**Correct way:** discard items with w>W and then take P as the maximum over the remaining items with v>0.

### Never Arbitrarily Round K Up

In the formula:

\[
K=\varepsilon P/m,
\]

replacing K with \(\max(1,\lfloor K\rfloor)\) can make K **larger** than intended when \(K<1\). Then mK can exceed εP, breaking the proof step:

\[
mK\le\varepsilon P.
\]

Rounding K in any other direction requires separate analysis. The safe approach here is **never rounding K to an integer**: use **exact fractions** when computing \(q_i\).

### Avoiding `double` Error Changing Floor

If K is a fraction like \(9/8\), \(\lfloor v_i/K\rfloor\) can be computed exactly using **integers**.

If ε is given as a fraction \(p/q\) with \(0<p\le q\), then:

\[
K=\frac{pP}{qm}.
\]

Therefore:

\[
\boxed{
q_i=\left\lfloor\frac{v_i\,q\,m}{p\,P}\right\rfloor.
}
\]

Both numerator and denominator are **integers**, and integer division of positive numbers yields the exact floor.

The Java version uses `BigInteger` for the products:

~~~java
BigInteger numerator =
    BigInteger.valueOf(value)
        .multiply(BigInteger.valueOf(epsilonDenominator))
        .multiply(BigInteger.valueOf(m));

BigInteger denominator =
    BigInteger.valueOf(epsilonNumerator)
        .multiply(BigInteger.valueOf(P));

int scaled = numerator.divide(denominator).intValueExact();
~~~

**Benefit:** avoids `double` inaccuracy near integer boundaries and prevents `long` multiplication overflow. Memory budget policies must be checked **before** narrowing the `BigInteger` result to `int`.

## 13. Why Must DP Keep the Minimum Weight?

After scaling, multiple distinct subsets can share the same total q.

Example:

~~~text
Subset X: scaled sum = 15, weight = 8
Subset Y: scaled sum = 15, weight = 6
~~~

For remaining items, **Y uses less capacity**, so any feasible extension of X is also a feasible extension of Y (under nonnegative weights). Hence we only need to retain the **minimum weight** solution for each s.

The code also tracks `actualValue[s]` alongside the representative weight. When two solutions share both s **and the same weight**, the code prefers the one with larger true value. This can improve practical results, though it is **not required** for the FPTAS ratio proof.

### Why Keeping Only `actualValue` Is Insufficient

If we merely maximized true profit at each state s while ignoring weight, a heavier subset with higher true profit could displace a lighter subset needed to fit future items.

**Proper state priority:** **minWeight[s]** first, using true value only as a tie-breaker when weights are equal.

### Feasibility Is Preserved

When trying to add item i to an old state s, we accept it only when:

\[
minWeight[s]+w_i\le W.
\]

Because weights are nonnegative, a state currently exceeding W can never become feasible by adding future items. Hence overweight states can be discarded.

To prevent `long` addition overflow, use the check:

~~~java
if (minWeight[old] > capacity - item.weight()) {
    continue;
}
long candidateWeight = minWeight[old] + item.weight();
~~~

This is safe because `item.weight()` has already been verified \(\le capacity\) and both are nonnegative. Without the guard first, `minWeight+weight` could wrap around to a negative number and falsely look light.

## 14. General Implementation Sequence

Given n items, capacity W, and ε=p/q:

**Step 1.** Validate inputs: matching array lengths, \(w_i,v_i\ge0\), \(W\ge0\), \(0<p\le q\).

**Step 2.** Filter out items with \(w_i>W\) or \(v_i=0\). If none remain, return empty solution of value 0.

**Step 3.** Compute m (count of retained items) and \(P=\max v_i\) over them.

**Step 4.** Compute exactly:

\[
q_i=\left\lfloor\frac{v_iqm}{pP}\right\rfloor
\]

using overflow-free integer arithmetic, not nearest-integer rounding.

**Step 5.** Compute state total:

\[
Q=\sum_i q_i.
\]

Verify Q fits within RAM/time budget in practical software.

**Step 6.** Initialize `reachable[0]=true`, `minWeight[0]=0`, `actualValue[0]=0`; all other s unreachable.

**Step 7.** Iterate over items with q>0, updating s **descending** from current max q sum down to q_i, accepting only states with weight ≤W. On matching s, keep minimum weight; on equal weight, prefer higher true value.

**Step 8.** Pick the largest s with `reachable[s]=true`. Return the **true value and weight** stored at that state.

### Data Returned by the Program

The Java demo returns:

- `value`: **true** profit sum of a feasible solution;
- `weight`: total weight of that **same solution**;
- `scaledProfit`: sum of q of that solution;
- `stateCount`: number of DP slots allocated;
- `eligibleItems`: number of items remaining after filtering.

It **does not return the list of selected item indices**. To reconstruct the exact item set, add backtracking storage so overwritten states do not break predecessor chains—for instance, a layered DP table taking O(mQ) space or an equivalent reconstruction design. Never infer item indices from the final value alone.

## 15. Java 17+: FPTAS with Exact Rational ε

The program **KnapsackValueScalingFptasDemo.java** implements the profit-scaling FPTAS together with independent tests. Key design points:

- Inputs \(\varepsilon=p/q\) as **two positive integers**, \(0<p\le q\).
- Uses `BigInteger` to compute the exact floor of \(\frac{v_iqm}{pP}\).
- Leaves original weights untouched; uses no `double` when rounding q.
- Solves DP over q using three 1D arrays: `reachable`, `minWeight`, and `actualValue`, with **descending** iteration.
- Sets `MAX_SCALED_SUM=150_000` as a **demo resource cap**. When exceeded, throws an exception **rather than returning a fake solution**; this is not a theoretical limit of FPTAS.
- Uses `Math.addExact` when summing true values to detect `long` overflow.
- Includes a brute-force oracle for **n≤20**, checking exact OPT and verifying that the returned `(weight,value)` pair actually comes from at least one feasible subset.
- Verifies the guarantee bound using **exact `BigInteger` arithmetic**, avoiding floating-point error in comparing \((1-\varepsilon)OPT\).
- Includes optimal example, rounding-loss example, zero-weight items, empty input, RAM cap, and fixed-seed random tests.

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public class KnapsackValueScalingFptasDemo {
    static final int MAX_SCALED_SUM = 150_000;

    record Item(long weight, long value) {}

    record Approximation(
        long value,
        long weight,
        int scaledProfit,
        int stateCount,
        int eligibleItems
    ) {}

    static void checkInput(
        long[] weights, long[] values, long capacity,
        int epsilonNumerator, int epsilonDenominator
    ) {
        Objects.requireNonNull(weights, "weights");
        Objects.requireNonNull(values, "values");

        if (weights.length != values.length || capacity < 0) {
            throw new IllegalArgumentException(
                "weights/values length mismatch or negative capacity"
            );
        }
        if (epsilonNumerator <= 0
                || epsilonDenominator <= 0
                || epsilonNumerator > epsilonDenominator) {
            throw new IllegalArgumentException(
                "epsilon must satisfy 0 < numerator <= denominator"
            );
        }
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] < 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                    "weights and values must be nonnegative"
                );
            }
        }
    }

    // Guaranteed (1-epsilon)*OPT <= result.value <= OPT
    // if this method completes without a resource/arithmetic error.
    static Approximation approximate(
        long[] weights, long[] values, long capacity,
        int epsilonNumerator, int epsilonDenominator
    ) {
        checkInput(
            weights, values, capacity,
            epsilonNumerator, epsilonDenominator
        );

        List<Item> eligible = new ArrayList<>();
        long maxFeasibleValue = 0L;

        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= capacity && values[i] > 0) {
                eligible.add(new Item(weights[i], values[i]));
                maxFeasibleValue =
                    Math.max(maxFeasibleValue, values[i]);
            }
        }

        int m = eligible.size();
        if (m == 0) {
            return new Approximation(0L, 0L, 0, 1, 0);
        }

        // K = (epsilonNumerator * P) /
        //     (epsilonDenominator * m)
        // scaled_i = floor(value_i / K), exactly.
        BigInteger numerator = BigInteger
            .valueOf(epsilonNumerator)
            .multiply(BigInteger.valueOf(maxFeasibleValue));
        BigInteger denominator = BigInteger
            .valueOf(epsilonDenominator)
            .multiply(BigInteger.valueOf(m));

        int[] scaled = new int[m];
        int totalScaled = 0;
        BigInteger budget = BigInteger.valueOf(MAX_SCALED_SUM);

        for (int i = 0; i < m; i++) {
            BigInteger exactScaled = BigInteger
                .valueOf(eligible.get(i).value())
                .multiply(denominator)
                .divide(numerator);

            if (exactScaled.compareTo(budget) > 0) {
                throw new IllegalArgumentException(
                    "scaled DP exceeds demo budget (150000)"
                );
            }

            int q = exactScaled.intValueExact();
            if (q > MAX_SCALED_SUM - totalScaled) {
                throw new IllegalArgumentException(
                    "scaled DP exceeds demo budget (150000)"
                );
            }
            scaled[i] = q;
            totalScaled += q;
        }

        // Three arrays of length totalScaled+1, not capacity+1.
        boolean[] reachable = new boolean[totalScaled + 1];
        long[] minWeight = new long[totalScaled + 1];
        long[] actualValue = new long[totalScaled + 1];
        reachable[0] = true;

        int currentMax = 0;
        for (int i = 0; i < m; i++) {
            Item item = eligible.get(i);
            int q = scaled[i];

            // Discard q=0 items. The rounding-loss proof covers them.
            if (q == 0) {
                continue;
            }

            currentMax += q;

            // Descending => current item used at most once.
            for (int score = currentMax; score >= q; score--) {
                int previous = score - q;

                if (!reachable[previous]) {
                    continue;
                }

                // Avoid long overflow and reject overweight subsets.
                if (minWeight[previous]
                        > capacity - item.weight()) {
                    continue;
                }

                long candidateWeight =
                    minWeight[previous] + item.weight();
                long candidateValue = Math.addExact(
                    actualValue[previous], item.value()
                );

                if (!reachable[score]
                        || candidateWeight < minWeight[score]
                        || (candidateWeight == minWeight[score]
                            && candidateValue > actualValue[score])) {
                    reachable[score] = true;
                    minWeight[score] = candidateWeight;
                    actualValue[score] = candidateValue;
                }
            }
        }

        // Largest reachable scaled score is optimal for scaled problem.
        for (int score = totalScaled; score >= 0; score--) {
            if (reachable[score]) {
                return new Approximation(
                    actualValue[score],
                    minWeight[score],
                    score,
                    totalScaled + 1,
                    m
                );
            }
        }
        throw new AssertionError("empty subset unexpectedly absent");
    }

    // Oracle: only for n<=20, exponential in number of items.
    static long bruteOptimum(
        long[] weights, long[] values, long capacity
    ) {
        if (weights.length > 20) {
            throw new IllegalArgumentException(
                "brute oracle only supports <=20 items"
            );
        }

        long best = 0L;
        int possibilities = 1 << weights.length;
        for (int mask = 0; mask < possibilities; mask++) {
            long weight = 0L;
            long value = 0L;
            boolean fits = true;

            for (int i = 0; i < weights.length; i++) {
                if ((mask & (1 << i)) == 0) {
                    continue;
                }
                if (weights[i] > capacity - weight) {
                    fits = false;
                    break;
                }
                weight += weights[i];
                value = Math.addExact(value, values[i]);
            }

            if (fits) {
                best = Math.max(best, value);
            }
        }
        return best;
    }

    // Independent witness oracle: verify value AND weight match
    // an actual subset, not merely two unrelated possible totals.
    static boolean bruteHasWitness(
        long[] weights, long[] values, long capacity,
        long requiredWeight, long requiredValue
    ) {
        if (weights.length > 20) {
            throw new IllegalArgumentException(
                "brute oracle only supports <=20 items"
            );
        }

        int possibilities = 1 << weights.length;
        for (int mask = 0; mask < possibilities; mask++) {
            long weight = 0L;
            long value = 0L;
            boolean fits = true;

            for (int i = 0; i < weights.length; i++) {
                if ((mask & (1 << i)) == 0) {
                    continue;
                }
                if (weights[i] > capacity - weight) {
                    fits = false;
                    break;
                }
                weight += weights[i];
                value = Math.addExact(value, values[i]);
            }

            if (fits && weight == requiredWeight
                    && value == requiredValue) {
                return true;
            }
        }
        return false;
    }

    static void checkCertificate(
        long[] weights, long[] values, long capacity,
        int epsilonNumerator, int epsilonDenominator
    ) {
        Approximation answer = approximate(
            weights, values, capacity,
            epsilonNumerator, epsilonDenominator
        );
        long optimum = bruteOptimum(weights, values, capacity);

        // exact integer form:
        // answer.value * q >= optimum * (q-p).
        BigInteger lhs = BigInteger
            .valueOf(answer.value())
            .multiply(BigInteger.valueOf(epsilonDenominator));
        BigInteger rhs = BigInteger
            .valueOf(optimum)
            .multiply(BigInteger.valueOf(
                epsilonDenominator - epsilonNumerator
            ));

        if (answer.value() > optimum
                || answer.weight() > capacity
                || lhs.compareTo(rhs) < 0
                || !bruteHasWitness(
                    weights, values, capacity,
                    answer.weight(), answer.value()
                )) {
            throw new AssertionError(
                "FPTAS feasibility/ratio/witness check failed"
            );
        }
    }

    static void verifyRandomCases() {
        Random rng = new Random(475L);
        int cases = 600;
        int[] denominators = {2, 4, 5, 10};

        for (int test = 0; test < cases; test++) {
            int n = rng.nextInt(11); // 0..10
            long[] w = new long[n];
            long[] v = new long[n];
            for (int i = 0; i < n; i++) {
                w[i] = rng.nextInt(13); // 0..12, includes zero
                v[i] = rng.nextInt(26); // 0..25, includes zero
            }
            long capacity = rng.nextInt(32); // 0..31
            int denominator =
                denominators[test % denominators.length];

            checkCertificate(w, v, capacity, 1, denominator);
        }
        System.out.println(
            "Random feasibility/ratio/witness checks: PASS ("
            + cases + " cases)"
        );
    }

    static void verifyExhaustiveTinyCases() {
        int checks = 0;

        // For n=0,1,2,3, each item chooses:
        // weight in {0,1,2}, value in {0,1,2,3}
        // => 12^n combinations, all capacities 0..6.
        for (int n = 0; n <= 3; n++) {
            int patterns = 1;
            for (int i = 0; i < n; i++) {
                patterns *= 12;
            }

            for (int code = 0; code < patterns; code++) {
                int state = code;
                long[] w = new long[n];
                long[] v = new long[n];

                for (int i = 0; i < n; i++) {
                    int digit = state % 12;
                    state /= 12;
                    w[i] = digit % 3;
                    v[i] = digit / 3;
                }

                for (int capacity = 0; capacity <= 6; capacity++) {
                    checkCertificate(w, v, capacity, 1, 2);
                    checks++;
                }
            }
        }

        System.out.println(
            "Exhaustive tiny cases: PASS (" + checks + " cases)"
        );
    }

    static void show(
        String name, long[] weights, long[] values,
        long capacity, int p, int q
    ) {
        Approximation a = approximate(
            weights, values, capacity, p, q
        );
        long optimum = bruteOptimum(weights, values, capacity);

        System.out.println(
            name + ": value=" + a.value()
            + ", weight=" + a.weight()
            + ", scaled=" + a.scaledProfit()
            + ", exact=" + optimum
        );
    }

    public static void main(String[] args) {
        show(
            "Example A",
            new long[] {4, 5, 6, 3},
            new long[] {7, 8, 9, 4},
            10, 1, 2
        );
        show(
            "Example B",
            new long[] {6, 1, 2, 5},
            new long[] {23, 2, 16, 10},
            4, 1, 2
        );
        show(
            "Zero-weight items",
            new long[] {0, 0},
            new long[] {5, 7},
            0, 1, 2
        );
        show(
            "Empty input",
            new long[] {},
            new long[] {},
            0, 1, 2
        );

        verifyRandomCases();
        verifyExhaustiveTinyCases();

        try {
            approximate(
                new long[] {1}, new long[] {1},
                1, 0, 2
            );
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Invalid epsilon rejected: " + e.getMessage()
            );
        }

        try {
            approximate(
                new long[] {1}, new long[] {1},
                1, 1, 200_000
            );
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Scaled DP budget rejected: " + e.getMessage()
            );
        }

        try {
            approximate(
                new long[] {-1}, new long[] {2},
                10, 1, 2
            );
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Negative weight rejected: " + e.getMessage()
            );
        }
    }
}
~~~

Compile and run with **JDK 17 or higher** (file matching public class name):

~~~bash
javac -encoding UTF-8 KnapsackValueScalingFptasDemo.java
java KnapsackValueScalingFptasDemo
~~~

**Exact expected stdout:**

~~~text
Example A: value=16, weight=10, scaled=14, exact=16
Example B: value=16, weight=2, scaled=4, exact=18
Zero-weight items: value=12, weight=0, scaled=6, exact=12
Empty input: value=0, weight=0, scaled=0, exact=0
Random feasibility/ratio/witness checks: PASS (600 cases)
Exhaustive tiny cases: PASS (13195 cases)
Invalid epsilon rejected: epsilon must satisfy 0 < numerator <= denominator
Scaled DP budget rejected: scaled DP exceeds demo budget (150000)
Negative weight rejected: weights and values must be nonnegative
~~~

### Reading the Output Numbers Correctly

**Example A:** ε=1/2, K=9/8, q values are [6,7,8,3], Q=24. DP reaches total q=14 with weight 10 and true profit 16, matching OPT=16.

**Example B:** overweight items are filtered, leaving q=[0,4]; DP skips q=0 and picks the item of profit 16. True optimum is 18, illustrating an **approximate yet suboptimal** case.

**Zero-weight items:** two zero-weight items have positive profits 5 and 7, total value 12; DP can select both without exceeding capacity W=0. Zero weight is valid under the problem assumptions.

**Empty input:** no items retained; the empty set has value 0, weight 0, total q=0.

**Random checks:** 600 small inputs under seed 475 and ε=1/2, 1/4, 1/5, 1/10 are cross-checked against brute force. Each checks: within capacity, at most OPT, satisfies ratio inequality, and **a subset exists with the exact reported `(weight,value)` pair**.

**Exhaustive tiny cases:** tests all 12^n configurations for n from 0 to 3, each item with weight 0..2 and profit 0..3, across 7 capacities 0..6. Number of cases:

\[
7(12^0+12^1+12^2+12^3)
=7(1+12+144+1728)
=\boxed{13\,195}.
\]

This exhaustively covers the **defined tiny space**, unlike random tests that only sample inputs.

## 16. Explaining Key Implementation Decisions

### Why Use `BigInteger` Right When Computing q?

The expression \(v_iqm\) can overflow `long` even when \(v_i\), q, and m individually fit in `int`/`long`. Multiplying as `long` before converting to `BigInteger` would overflow **before the `BigInteger` is even created**.

The code converts operands to `BigInteger` **before** multiplying; `divide` on two positive integers performs exact floor:

\[
\left\lfloor\frac{v_iqm}{pP}\right\rfloor.
\]

Thus **the values q** used in the guarantee are computed exactly for the given fraction ε. The `MAX_SCALED_SUM` limit is checked against `BigInteger` before converting to `int`.

### Why Not Use `BigInteger` for Every DP Cell?

The code uses `long` for weights and true value sums. It **accepts a solution only when weight ≤ capacity**, and uses `Math.addExact` on true profits to catch overflow. This is a demo design choice, not a claim that arbitrary Knapsack profits fit in `long`.

If inputs need profit sums exceeding `Long.MAX_VALUE`, switch `actualValue` to arbitrary-precision arithmetic and revisit RAM/time budgets. The mathematical FPTAS method does not depend on true values fitting in a `long`.

### Three 1D Arrays Sharing a Single State

For each reachable s:

- `reachable[s]` indicates the state exists.
- `minWeight[s]` is the lowest weight among solutions summing to q=s.
- `actualValue[s]` accompanies the exact representative solution at `minWeight[s]`.

When updating state s from s−q, **both weight and true profit** are written from **the same candidate**. That guarantees `(weight,value)` has a feasible witness rather than mixing solution A's weight with solution B's profit.

### Ensuring Each Item Is Used at Most Once

For each q>0, `for (score=currentMax;score>=q;score--)` iterates high to low. State `score-q` has a smaller index than `score`, so it has not yet been updated by the current item in this pass. This is the standard 0/1 loop order.

When q=0, the code **skips** the update loop. That avoids self-updating the same slot and preserves the proven rounding-loss rule.

### What Happens When Exceeding the Budget?

If the computed sum of q threatens to exceed 150,000, the program throws `IllegalArgumentException` with a budget message. **It does not return a fallback value when exceeding the budget.** Never call an error condition an approximate solution or conclude the problem is infeasible.

In theoretical analysis, one may allocate O(m²/ε) states; in real software, always check against RAM/time budgets. To handle inputs beyond the budget, consider relaxing ε (increasing ε), external storage, another approximation, or a tighter DP implementation.

## 17. Full Complexity Analysis

Let m be the number of items retained after filtering, m≤n. Assume m>0.

Sum of scaled scores:

\[
Q=\sum_i q_i\le m^2/\varepsilon.
\]

**Preprocessing and computing q:**

- Item filtering: O(n).
- Finding P: O(m).
- m integer multiplications/divisions for q: O(m) **big-integer operations**, each taking time polynomial in operand bit lengths.

**DP:**

- Q+1 states.
- Each item updates at most O(Q) states.
- Total O(mQ).

Therefore, in the arithmetic operation-counting model:

\[
\boxed{T=O(n+m^3/\varepsilon).}
\]

When n=m (nothing filtered), this is often written briefly as:

\[
\boxed{T=O(n^3/\varepsilon).}
\]

**Memory for the three DP arrays:**

\[
\boxed{M=O(Q)=O(m^2/\varepsilon)}
\]

entries, plus O(m) for retained items and the q array. Counting **bits** to store weights and values, each cell may use bit-width dependent on input size, yet total bit complexity remains polynomial in input bit-size and \(1/\varepsilon\) when using proper exact arithmetic.

### Can It Be Optimized Further?

There exist Knapsack FPTAS algorithms with improved complexity depending on assumptions and techniques, such as state reduction, grouping items by profit scale, or combining with preliminary approximations. This lesson intentionally presents the **simple scaling + DP scheme** with a short proof, straightforward implementation, and easy verification.

Do not conclude that **every** Knapsack FPTAS requires O(n³/ε); that is only the bound of the basic implementation studied here.

## 18. Edge Cases

| Case | Handling |
|---|---|
| No items | Return value 0, weight 0 |
| W=0 | Zero-weight items with positive profit can still be picked |
| All items overweight | No positive-profit solution, return 0 |
| All profits 0 | Return 0; empty selection is optimal |
| Negative profit item | Rejected by code; guarantee proved for \(v_i\ge0\) |
| Negative weight | Rejected by code; dropping states >W would lose validity |
| ε=1/2 or ε=1/10 | Valid, guaranteeing ≥50% and ≥90% OPT respectively |
| ε=1 | Valid, though \(1-\varepsilon=0\) gives no quantitative strength |
| ε=0 | Gives K=0 in the formula; use exact solver for optimality |
| Low-profit item getting q=0 | Skipped in DP, accounted for in rounding-loss bound |
| Huge q_i | Guarded before narrowing `BigInteger` to `int`/allocating |
| Total q exceeds budget | Throw resource error, do not report “infeasible” |
| Two items with identical weight/value | Still two distinct 0/1 positions |
| True profit sum exceeds `long` | `Math.addExact` throws; use `BigInteger` if needed |
| Very large capacity | DP over q avoids an array of length W |
| Need list of item indices | Add backtracking storage; cannot infer from value/weight alone |
| Changing ε from 1/2 to 1/10 | Can increase states and cost substantially |
| Multi-constraint problems | Do not transfer single-constraint Knapsack formulas directly |

### Zero Weight and Positive Profit

An item with \(w_i=0\), \(v_i>0\) is completely valid in 0/1 Knapsack. It can be picked without increasing total weight.

In the example:

~~~text
weights=[0,0]
values =[5,7]
capacity=0
~~~

Optimum is 12, not 0. The code keeps both items in the eligible list and DP picks both because their q values are positive in this example.

### Overweight Items with Huge Profit

If there is an item with w>W and enormous v, it must be **filtered before choosing P**. Otherwise K can become so large that all feasible items scale to 0, breaking the approximation guarantee relative to OPT.

This is one of the most important test cases for any profit-scaling implementation.

## 19. How to Verify an FPTAS

A program can print plausible numbers while still being broken in its proof, feasibility, or state transitions. Therefore verify at least **four aspects**.

### A. Feasibility

For the returned solution, it must hold that:

\[
\boxed{weight\le W.}
\]

If an item list is returned, verify no item is chosen twice. The demo does not return indices; instead it uses an independent oracle on small inputs to verify **there exists at least one subset** producing the exact `(weight,value)` pair.

### B. Upper Bound by Optimum

For small n, brute-force all subsets to find OPT. Required:

\[
\boxed{ALG\le OPT.}
\]

If ALG>OPT, a bug is guaranteed: the algorithm exceeded capacity, reused an item, or miscalculated profit.

### C. Lower Bound by ε

Use integer arithmetic to verify:

\[
ALG\ge(1-\varepsilon)OPT.
\]

With ε=p/q, rearrange to avoid floating-point arithmetic:

\[
\boxed{ALG\cdot q\ge OPT\cdot(q-p).}
\]

In Java, `BigInteger` is used on both sides to prevent overflow. This exactly verifies the ratio bound on integer test data.

### D. Test Distribution

Beyond a few hand-worked examples, test:

- All-zero weights/values.
- Many individually overweight items.
- Zero-weight items with positive profit.
- Items with q=0 after scaling.
- Multiple subsets sharing the same total q but differing in weight.
- Multiple subsets sharing both q and weight but differing in true value.
- Very small W or W=0.
- Small ε bringing total q near the memory cap.
- Values near `Long.MAX_VALUE`, testing big-integer multiplication and true value addition.
- n=1, n=2, n=0.
- Over-budget cases to verify the program **throws a resource error** instead of returning false or a fake solution.

The code runs **600 random cases with seed 475L**, plus **13,195 exhaustive tiny cases** for n≤3, weights 0..2, values 0..3, capacity 0..6. Tiny tests also catch mistakes in rounding K or iterating DP in the wrong direction.

### Why Use Brute Force Only on Small Data?

Brute force examines up to \(2^n\) subsets, growing exponentially in n. In the code, the oracle rejects n>20. It is an **independent testing tool**, not the solver meant for inputs an FPTAS targets.

## 20. Common Mistakes When Implementing Value Scaling

1. **Confusing the 0/1 Knapsack objective**, using the unbounded transition formula.
2. **Scaling weights instead of values** while reusing the same proof, which can violate capacity.
3. **Forgetting to filter items with w>W before choosing P**, breaking P≤OPT.
4. **Setting P to the sum of all item values** without adapting the proof, making K unnecessarily large.
5. **Choosing K=εP without dividing by m**, allowing cumulative error up to mεP.
6. **Rounding K up to 1 when K<1**, making mK>εP and breaking the guarantee.
7. **Using ceil or round for q_i with the floor proof**, invalidating the inequalities.
8. **Computing \(v_iqm\) in `long` before creating `BigInteger`**, overflowing before big-integer promotion.
9. **Using `double` and `floor` without analyzing boundary errors**, shifting q.
10. **Reporting q_i as true profit**, forgetting to return the sum of original v of the selected items.
11. **Taking the largest s regardless of weight**, potentially exceeding W.
12. **Keeping the highest true profit for each s while ignoring weight**, breaking weight dominance.
13. **Iterating DP in ascending s**, reusing an item twice in 0/1 Knapsack.
14. **Not handling q_i=0 explicitly**, risking self-updating the same cell and corrupting the design.
15. **Assuming q=0 means the item has zero true value**, even though v is positive.
16. **Failing to keep `actualValue` and `minWeight` tied to the same solution**, returning an infeasible pair.
17. **Using `Long.MAX_VALUE` as a sentinel while forgetting true weight can equal `Long.MAX_VALUE`**; a separate `boolean` reachability flag is safer.
18. **Not checking `minWeight+weight` overflow**, wrapping an overweight state into a negative number.
19. **Not checking `actualValue+value` overflow**, printing negative/corrupt profits above `long`.
20. **Lowering ε arbitrarily while still allocating huge Q arrays**, running out of RAM.
21. **Catching a budget error and returning 0 as if guaranteed**, wrong when high-value solutions exist.
22. **Assuming the approximation always equals OPT on small examples**, failing to test rounding loss.
23. **Forgetting ε is accuracy tolerance, not failure probability**; this FPTAS is deterministic.
24. **Claiming an FPTAS merely from a fast heuristic**, lacking a ratio and \(1/\varepsilon\) time proof.
25. **Checking only ≤OPT without checking ≥(1−ε)OPT**, missing overly weak solutions.
26. **Checking only the ratio without checking feasibility**, as an overweight subset can have huge profit.
27. **Checking the bound with `double` near the threshold**, causing false failures from floating-point error.
28. **Skipping restricting P to positive-profit items**, dividing by 0 when all profits are 0.
29. **Allowing negative values with the V≥Kq proof**, where definitions and monotonicity break.
30. **Confusing O(m³/ε) with O(m³·ε)**, getting the wrong scaling trend as ε shrinks.
31. **Thinking every Knapsack FPTAS has the exact same complexity**, ignoring algorithmic improvements.
32. **Not clarifying whether the output returns values or item indices**, misleading users about reconstruction.
33. **Not using an independent oracle**, leaving subtle state bugs hidden on small subsets.
34. **Equating “has an FPTAS” with “easy in the exact sense”**, even though 0/1 Knapsack remains NP-hard under binary encoding.
35. **Confusing zero true profit with profit scaled down to q=0**, which play different roles in the proof.

## 21. Comparison with Other Knapsack Techniques

| Method | Result | Typical Time | Parameter Dependence | When Appropriate |
|---|---|---|---|---|
| Brute force | Exact optimum | O(n2^n) if summing directly | n | Very small n; test oracle |
| Weight-indexed DP | Exact optimum | O(nW) | Capacity W | Small W |
| Value-indexed DP | Exact optimum | O(nV) | Total profit V | Small V |
| Meet-in-the-middle | Exact optimum | O(n2^(n/2)) or near it | n | Small/medium n, large W, V |
| Greedy by v/w | No 0/1 optimum guarantee | O(n log n) | n | Heuristic or fractional problem |
| **Scaling + DP** | **≥(1−ε)OPT** | **O(n³/ε)** (basic version) | n, 1/ε | Near-optimal solution needed with guarantee |
| Faster approximation schemes | ≥(1−ε)OPT | Algorithm-dependent | n, 1/ε | Large problems needing high throughput |

### Why Having an FPTAS Does Not Make 0/1 Knapsack “Easy”

0/1 Knapsack optimization is **NP-hard** under binary encoding; its corresponding decision version is **weakly NP-complete**. A pseudopolynomial algorithm exists, enabling an FPTAS via profit scaling.

However, an FPTAS for ε>0 **is not a general exact solver**. Sending ε toward 0 blows up \(1/\varepsilon\); one cannot claim “just pick an arbitrarily tiny ε to solve exactly in polynomial time” when ε is no longer bounded nicely.

### FPTAS vs. “Sloppy Rounding”

Rounding alone is just arithmetic. To form an FPTAS, all of the following are required:

1. Bound the **per-item rounding error**.
2. Sum errors and bound them by εOPT.
3. Preserve **solution feasibility**.
4. Prove state count and running time are **polynomial in \(1/\varepsilon\)**.
5. Implement with enough numerical precision that the proof's inequalities hold on the actual numbers used.

That is the value of choosing \(K=\varepsilon P/m\) rather than guessing a scaling factor by intuition.

## 22. Self-Check Questions

**Exercise 1.** How many times can 0/1 Knapsack pick each item?

*Answer:* At most **once**.

**Exercise 2.** What is the objective of 0/1 Knapsack?

*Answer:* Maximize total profit while keeping total weight at most W.

**Exercise 3.** In a maximization FPTAS, what ratio must be guaranteed?

*Answer:* \(\boxed{ALG\ge(1-\varepsilon)OPT}\) with a feasible solution.

**Exercise 4.** An FPTAS requires running time polynomial in which quantities?

*Answer:* **Input bit length** and **\(1/\varepsilon\)**.

**Exercise 5.** What is the drawback of DP over true total profit V?

*Answer:* It needs O(V) states and O(nV) time, which is **pseudopolynomial** when V is huge.

**Exercise 6.** In profit-scaling FPTAS, which quantities stay unchanged?

*Answer:* **Weights and capacity** stay unchanged; **profits/values** are scaled.

**Exercise 7.** Why filter items with w>W first?

*Answer:* They cannot belong to any feasible solution; taking P from them can break P≤OPT.

**Exercise 8.** With m eligible items and maximum profit P, what is K?

*Answer:* \(\boxed{K=\varepsilon P/m}\).

**Exercise 9.** What is the scaled value of item i?

*Answer:* \(\boxed{q_i=\lfloor v_i/K\rfloor}\).

**Exercise 10.** Why use floor?

*Answer:* Each item loses less than K profit when comparing \(v_i\) to \(Kq_i\), yielding a total loss bound ≤mK.

**Exercise 11.** What is the asymptotic upper bound on scaled sum Q?

*Answer:* \(Q=O(m^2/\varepsilon)\).

**Exercise 12.** What are the time and space of basic DP over q?

*Answer:* \(O(m^3/\varepsilon)\) time and \(O(m^2/\varepsilon)\) space in the operation-counting model.

**Exercise 13.** At the same scaled sum q, which solution does DP keep?

*Answer:* The solution with the **minimum weight**.

**Exercise 14.** Why update s descending?

*Answer:* So no item is used more than once.

**Exercise 15.** If q_i=0 while v_i>0, can the item be skipped in the basic FPTAS?

*Answer:* Yes; its loss is already included in the **<K per item** error bound when K is chosen properly.

**Exercise 16.** If ε=1/10, what is the minimum quality guarantee?

*Answer:* **90% of OPT**.

**Exercise 17.** If ε shrinks by 10×, how does the O(m³/ε) bound change?

*Answer:* The upper bound in ε grows by at most about **10×** for fixed m, ignoring constants and other costs.

**Exercise 18.** In Example A, what is K?

*Answer:* **9/8**.

**Exercise 19.** In Example A, what are the q values?

*Answer:* **[6,7,8,3]**.

**Exercise 20.** What are ALG and OPT in Example A?

*Answer:* **ALG=OPT=16**.

**Exercise 21.** In Example B, why is ALG=16 while OPT=18?

*Answer:* The item of profit 2 scaled to q=0 and was skipped; the true optimum also includes that item.

**Exercise 22.** If ε=p/q, what formula computes exact floor?

*Answer:* \(\lfloor v_iqm/(pP)\rfloor\), using sufficiently wide integer arithmetic.

**Exercise 23.** Why must `BigInteger` be constructed **before multiplication**?

*Answer:* Multiplying `long`s first can overflow before promoting to `BigInteger`.

**Exercise 24.** In the returned solution, which pair must come from the same subset?

*Answer:* **True weight and true profit**.

**Exercise 25.** On small inputs, how do you check \((1-\varepsilon)OPT\) without `double`?

*Answer:* For ε=p/q, verify **ALG·q≥OPT·(q−p)** using integer arithmetic.

**Exercise 26.** If total q exceeds budget, can the program return 0 and treat it as an FPTAS solution?

*Answer:* **No**. It must report a resource error or switch to another guaranteed method.

**Exercise 27.** If no positive-profit item fits in the knapsack, what is OPT?

*Answer:* **0**, selecting the empty set.

**Exercise 28.** Does this FPTAS return the selected item indices?

*Answer:* The demo returns only the value and weight of a feasible solution, not the indices; backtracking storage is needed to output item indices.

**Exercise 29.** Why is \(\varepsilon P\le\varepsilon OPT\)?

*Answer:* Because P is the value of an individually feasible item, so P≤OPT.

**Exercise 30.** Why is profit scaling considered a “provable” technique rather than a pure heuristic?

*Answer:* It has a **per-item floor loss bound**, solves DP optimally on scaled profits, preserves feasibility, and runs in time polynomial in n and 1/ε.

**Summary:** Value scaling yields an FPTAS for **0/1 Knapsack** by keeping weights and capacity intact, filtering infeasible items, picking \(P\) as the **largest feasible item value**, setting \(K=\varepsilon P/m\), and solving DP over total \(q_i=\lfloor v_i/K\rfloor\). Because \(\sum q_i=O(m^2/\varepsilon)\), the basic implementation runs in \(O(m^3/\varepsilon)\) time and \(O(m^2/\varepsilon)\) space. The inequality \(Kq_i>v_i-K\), summed over at most m items together with P≤OPT, yields the guarantee **\(ALG\ge(1-\varepsilon)OPT\)**. The Java 17 program uses `BigInteger` to avoid floor errors and overflow during scaling, iterates DP descending for 0/1 correctness, checks feasibility/ratios against a brute-force oracle, and explicitly throws an error on memory-budget overflow. As ε shrinks, the quality guarantee improves while resource consumption increases; always choose ε and state storage according to practical requirements.
