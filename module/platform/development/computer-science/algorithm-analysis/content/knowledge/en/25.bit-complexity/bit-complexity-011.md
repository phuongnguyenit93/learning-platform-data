# Value-based dynamic programming and the pseudo-polynomial boundary

Dynamic programming is often described by the number of states and transitions. However, for problems containing large integers, merely counting operations can hide an important issue: number size is measured in bits, whereas the algorithm may iterate up to the numerical value itself.

For example, a knapsack algorithm can run in \(O(nW)\), where \(W\) is the capacity. If \(W\) is binary-encoded, its representation length is only \(O(\log W)\). Thus, \(O(nW)\) is not necessarily polynomial time in input length. This is a classic example of a **pseudo-polynomial** algorithm.

Another approach for the knapsack problem is dynamic programming by total profit value \(P=\sum_i p_i\), taking \(O(nP)\) time. This approach can be better when total value is small, yet still depends on the arithmetic magnitude of the data. This lesson develops dynamic programming by weight and by value, analyzes cost in the bit model, explains the boundary between polynomial and pseudo-polynomial via binary or unary encoding, and connects to weak NP-completeness, strong NP-completeness, and approximation algorithms.

## 1. Input Length Differs from Numerical Value

In the bit model, input size is the number of bits needed to encode the data. A positive integer \(z\) in binary representation requires:

\[
\ell(z)=\lfloor\log_2 z\rfloor+1
\]

bits.

Thus, a number with value near \(2^{100}\) needs only about 101 bits to represent. Numerical value can be huge while encoding length grows only logarithmically in the value.

Suppose the input consists of \(n\) integers \(a_1,\ldots,a_n\), binary-encoded. Input length has the approximate form:

\[
L=\Theta\left(n+\sum_{i=1}^{n}\log(a_i+1)\right),
\]

besides bits used to encode structure and delimiters.

An algorithm performing \(O(a_1+\cdots+a_n)\) iterations can require exponential time in \(L\), even though the expression looks linear in numerical values. Therefore, when analyzing an algorithm with integers, state clearly whether measuring by:

- Numerical value of the data.
- Number of bits used to represent the data.
- Or arithmetic operations in a RAM model assuming each integer operation is \(O(1)\).

## 2. Polynomial in Bit-Length and Pseudo-Polynomial

An algorithm takes **polynomial time in the input** if there exists a constant \(c\) such that:

\[
T(L)=O(L^c),
\]

where \(L\) is the input encoding length.

An algorithm is called **pseudo-polynomial** when its running time is bounded by a polynomial in the number of elements and the numerical values of the integer parameters, yet not necessarily polynomial in their binary encoding length.

For example:

\[
T(n,W)=O(nW)
\]

is polynomial in \(n\) and the numerical value \(W\). Yet if \(W\) is binary-encoded, the length of the part representing \(W\) is only \(O(\log W)\), so \(O(nW)\) can grow exponentially in the bit-length.

### 2.1. Example of the Gap Between Value and Length

Suppose \(W=2^q\). Then:

\[
\log_2 W=q
\]

and the binary representation of \(2^q\) needs \(q+1\) bits, yet a loop running from 1 to \(W\) executes \(2^q\) steps.

If \(q=40\), the bit count to store \(W\) is only about 41, while the step count \(W\) already exceeds one trillion. That is why an algorithm polynomial in \(W\) may not be polynomial in binary-encoded input.

### 2.2. Pseudo-Polynomial Does Not Mean the Algorithm Is Useless

A pseudo-polynomial algorithm can be very efficient when numerical values are small or bounded by a polynomial in input size. It also often serves as the basis for building approximation algorithms.

What must be avoided is calling it polynomial in input length without proving that numerical values are suitably bounded.

## 3. The 0/1 Knapsack Problem

Given \(n\) items. Item \(i\) has:

- Positive integer weight \(w_i\).
- Non-negative integer profit value \(p_i\).

The knapsack has capacity \(W\). Each item may be chosen at most once. We must choose a subset \(S\) such that:

\[
\sum_{i\in S}w_i\le W
\]

and maximize:

\[
\sum_{i\in S}p_i.
\]

This is the 0/1 Knapsack problem. The corresponding decision version asks whether there exists a subset of items with total weight at most \(W\) and total profit at least \(P_0\).

We assume weights and profits are binary-encoded integers. Denote:

\[
P_{\mathrm{sum}}=\sum_{i=1}^{n}p_i,\qquad
W_{\mathrm{sum}}=\sum_{i=1}^{n}w_i.
\]

These sums can be much larger than the input bit-length.

## 4. Dynamic Programming by Weight

Define:

\[
DP_i[c]
=\text{maximum profit using items }1,\ldots,i
\text{ with weight at most }c.
\]

Initial condition:

\[
DP_0[c]=0
\]

for all \(0\le c\le W\), because with no items the profit is 0.

For item \(i\), there are two choices:

1. Do not take item \(i\), profit is \(DP_{i-1}[c]\).
2. Take item \(i\), if \(w_i\le c\), profit is \(p_i+DP_{i-1}[c-w_i]\).

Therefore:

\[
DP_i[c]=
\begin{cases}
DP_{i-1}[c],&c<w_i,\\[4pt]
\max\{DP_{i-1}[c],p_i+DP_{i-1}[c-w_i]\},&c\ge w_i.
\end{cases}
\]

The answer is \(DP_n[W]\).

### 4.1. Pseudocode Using a One-Dimensional Array

~~~text
KNAPSACK-BY-WEIGHT(items, W):
    dp[0..W] = 0

    for each item i:
        for c = W down to w[i]:
            dp[c] = max(dp[c], dp[c - w[i]] + p[i])

    return dp[W]
~~~

The capacity loop must run downward. When processing item \(i\), the dp value at \(c-w_i\) must belong to the state before using item \(i\). If running upward, a newly updated state can be reused in the same pass, causing an item to be chosen multiple times; then the algorithm solves the unbounded knapsack problem, no longer the 0/1 problem.

### 4.2. Complexity

There are \(n\) passes, each inspecting at most \(W+1\) capacities:

\[
T(n,W)=O(nW)
\]

arithmetic operations. The one-dimensional array requires:

\[
S(W)=O(W)
\]

memory cells.

This is a pseudo-polynomial bound when \(W\) is binary-encoded. If \(W\) is small relative to input size, the algorithm can still be very useful.

## 5. Dynamic Programming by Total Value

If capacity \(W\) is very large while total profit \(P_{\mathrm{sum}}\) is small, we can swap the state dimension. Instead of asking for maximum profit at each capacity, we ask for the minimum weight required to achieve a given profit level.

Define:

\[
DP_i[v]
=\text{minimum weight to achieve exact total profit }v
\]

using only items \(1,\ldots,i\). If \(v\) cannot be achieved, the state value is \(+\infty\).

Initial condition:

\[
DP_0[0]=0,\qquad
DP_0[v]=+\infty\quad(v>0).
\]

For item \(i\), we have:

\[
DP_i[v]=
\min\left(
DP_{i-1}[v],
DP_{i-1}[v-p_i]+w_i
\right),
\]

where the branch choosing the item is valid only when \(v\ge p_i\) and the previous state is finite.

After processing all items, the answer is the largest value \(v\) satisfying:

\[
DP_n[v]\le W.
\]

Since one cannot achieve profit greater than the total profit of all items:

\[
0\le v\le P_{\mathrm{sum}}.
\]

### 5.1. One-Dimensional Pseudocode

~~~text
KNAPSACK-BY-VALUE(items, W):
    P = sum of all profits
    dp[0..P] = INFINITY
    dp[0] = 0

    for each item i:
        for v = P down to p[i]:
            if dp[v - p[i]] is finite:
                dp[v] = min(dp[v], dp[v - p[i]] + w[i])

    answer = 0
    for v = 0 to P:
        if dp[v] <= W:
            answer = v

    return answer
~~~

The profit loop also runs downward so each item is used only once. One can restrict the loop to the total profit of items processed so far to reduce practical operations.

### 5.2. Complexity

Each item updates at most \(P_{\mathrm{sum}}+1\) states:

\[
\boxed{T(n,P_{\mathrm{sum}})=O(nP_{\mathrm{sum}})}
\]

arithmetic operations, and:

\[
\boxed{S(P_{\mathrm{sum}})=O(P_{\mathrm{sum}})}
\]

memory cells.

This is also a pseudo-polynomial algorithm if profits are binary-encoded. Total profit can be large in numerical value even when each \(p_i\) needs few bits to store.

## 6. Example Computed by Value-Based Dynamic Programming

There are three items:

| Item | Weight \(w_i\) | Profit \(p_i\) |
|---|---:|---:|
| 1 | 2 | 3 |
| 2 | 3 | 4 |
| 3 | 4 | 5 |

Capacity \(W=5\). Total profit:

\[
P_{\mathrm{sum}}=3+4+5=12.
\]

We compute the minimum weight for each total profit:

| Total profit \(v\) | Minimum weight |
|---:|---:|
| 0 | 0 |
| 3 | 2 |
| 4 | 3 |
| 5 | 4 |
| 7 | 5 |
| 8 | 6 |
| 9 | 7 |
| 12 | 9 |

Other total profits are unachievable and so have weight \(+\infty\). With capacity 5, the feasible values are 0, 3, 4, and 7. The maximum profit is:

\[
\boxed{7}
\]

achieved by choosing item 1 and item 2, with total weight 5.

In this example, \(W=5\) and \(P_{\mathrm{sum}}=12\), so both DP dimensions are small. With other data, one dimension can be significantly smaller than the other.

## 7. Choosing the State Dimension by the Smaller Numerical Domain

The two dynamic programming approaches give bounds:

\[
O(nW)\quad\text{and}\quad O(nP_{\mathrm{sum}}).
\]

If only an exact solution is needed and both approaches apply, we can pick the dimension with the smaller state space:

\[
O\left(n\min(W,P_{\mathrm{sum}})\right)
\]

arithmetic operations, with memory:

\[
O(\min(W,P_{\mathrm{sum}})).
\]

This helps pick a state representation suited to the data. However, it does not eliminate the pseudo-polynomial nature: both \(W\) and \(P_{\mathrm{sum}}\) are numerical values, which can be exponentially large relative to input bit counts.

A good choice of state can reduce practical time significantly, yet does not turn the algorithm into polynomial time in bit-length if the state domain can still grow exponentially in encoding length.

## 8. Why Is This Pseudo-Polynomial in the Bit Model?

Let \(L\) be the total binary encoding length of the entire input. If \(W\) is stored in binary, we know only that:

\[
\log_2(W+1)=O(L),
\]

so \(W\) can be as large as:

\[
W=2^{O(L)}.
\]

Therefore:

\[
O(nW)
\]

can be exponential time in \(L\), not polynomial in \(L\).

Similarly, if each profit \(p_i\) has \(b_i\) bits then:

\[
p_i<2^{b_i}.
\]

The sum \(P_{\mathrm{sum}}\) can grow exponentially in the total number of bits used to encode profits. Thus \(O(nP_{\mathrm{sum}})\) is also not necessarily polynomial time in binary input.

### 8.1. Illustration

Suppose there is only one item with profit:

\[
p_1=2^{80}.
\]

This value needs only 81 bits. A DP with an array from 0 to \(P_{\mathrm{sum}}\) will have over \(2^{80}\) states, even though the profit encoding is very short.

The magnitude of the state domain, not the number of bits needed to write the final index, determines how many cells must be processed.

## 9. Cost of Arithmetic Operations in the Bit Model

The \(O(nP_{\mathrm{sum}})\) analysis usually counts each integer addition and comparison as a unit operation. This is a useful model for understanding DP structure, yet in the bit model, a \(b\)-bit integer is not necessarily added or compared in \(O(1)\) bit operations.

For adding and comparing non-negative integers of at most \(b\) bits, a simple bound is \(O(b)\) bit operations.

In value-based DP:

- State index \(v\) has at most \(O(\log(P_{\mathrm{sum}}+1))\) bits.
- Weight in each cell does not exceed \(W_{\mathrm{sum}}\), so it has at most \(O(\log(W_{\mathrm{sum}}+1))\) bits.
- Each state transition performs one addition and one comparison on integers of corresponding bit-lengths.

Therefore, if counting integer operation costs as well, a coarse bound for the computation is:

\[
O\left(
nP_{\mathrm{sum}}
\left(\log(P_{\mathrm{sum}}+1)+
\log(W_{\mathrm{sum}}+1)\right)
\right)
\]

where the logarithmic factor is the bit cost of indexing, addition, and comparison at each transition. Written compactly:

\[
O\left(nP_{\mathrm{sum}}\left(
\log(P_{\mathrm{sum}}+1)+
\log(W_{\mathrm{sum}}+1)\right)\right).
\]

If numbers in the input have bit-lengths not exceeding \(L\), we can simplify the upper bound to:

\[
O(nP_{\mathrm{sum}}\operatorname{poly}(L)).
\]

The polynomial factor in \(L\) covers addition, comparison, index manipulation, and representation details. It does not remove the pseudo-polynomial nature if \(P_{\mathrm{sum}}\) can still be exponential in \(L\).

Similarly, weight-based DP has \(O(nW)\) arithmetic transitions. Each cell stores profit of at most \(O(\log(P_{\mathrm{sum}}+1))\) bits; the capacity index needs \(O(\log(W+1))\) bits.

## 10. Unary and Binary Encoding Models

An integer \(z\) can be encoded in two ways:

**Binary:** representation length is \(\Theta(\log(z+1))\).

**Unary:** represented by \(z\) symbols, so length is \(\Theta(z)\).

Example for number 7:

~~~text
Nhị phân: 111
Đơn phân: 1111111
~~~

If capacity \(W\) is unary-encoded, input length is already at least proportional to \(W\). Then the \(O(nW)\) algorithm is polynomial in input length.

If \(W\) is binary-encoded, length is only proportional to \(\log W\), so \(O(nW)\) may not be polynomial in input length.

### 10.1. Consequence

A pseudo-polynomial algorithm becomes a polynomial-time algorithm in the input if the relevant numerical values are unary-encoded, or if they are guaranteed to be bounded by a polynomial in the binary input length.

This is the core boundary of the pseudo-polynomial concept.

## 11. When Is Pseudo-Polynomial DP Truly Polynomial?

Suppose the input has length \(L\) and an arithmetic parameter \(W\) satisfies:

\[
W\le L^d
\]

for a constant \(d\). Then:

\[
O(nW)=O(nL^d),
\]

which is polynomial in \(L\), provided \(n\le L\).

Therefore, an algorithm of the form \(O(nW)\) can be viewed as polynomial in a restricted input domain, such as:

- Capacity \(W\) is guaranteed small relative to input size.
- \(W\) is unary-encoded.
- The application problem imposes a polynomial bound on numerical values.

Yet without one of those conditions, polynomial time under binary encoding cannot be concluded.

## 12. Subset Sum and Pseudo-Polynomiality

The **Subset Sum** problem receives positive integers \(a_1,\ldots,a_n\) and target \(T\). The question is whether any subset sums to exactly \(T\).

Dynamic programming can use:

\[
DP_i[s]=
\begin{cases}
\text{true},&\text{if there is a subset of }1,\ldots,i
\text{ summing to }s,\\
\text{false},&\text{otherwise.}
\end{cases}
\]

State transition:

\[
DP_i[s]=
\begin{cases}
DP_{i-1}[s],&s<a_i,\\
DP_{i-1}[s]\lor DP_{i-1}[s-a_i],&s\ge a_i.
\end{cases}
\]

We only need to consider \(0\le s\le T\). The algorithm uses:

\[
O(nT)
\]

time and \(O(T)\) memory.

If \(T\) is binary-encoded, this is a pseudo-polynomial bound. If \(T\) is small or unary-encoded, the algorithm becomes polynomial in input length.

Subset Sum is a canonical example of a weakly NP-complete problem: it is NP-complete under binary encoding, yet admits a pseudo-polynomial algorithm.

## 13. Weak NP-Completeness and Strong NP-Completeness

For problems with integers, encoding can greatly affect hardness.

A numerical problem is called **weakly NP-hard** when it is NP-hard yet has a pseudo-polynomial algorithm; for decision problems in NP, it is called weakly NP-complete. In standard integer models, a pseudo-polynomial algorithm becomes polynomial if numbers are unary-encoded or bounded by a polynomial in structural size.

A problem is **strongly NP-hard** if it remains NP-hard even when numerical values are polynomially bounded in structural size, equivalent to considering unary encoding in standard definitions. If the problem is also in NP, it is called strongly NP-complete.

### 13.1. Connection to Pseudo-Polynomial Algorithms

If an NP-complete problem has a pseudo-polynomial algorithm, then when numbers are unary-encoded, that algorithm becomes polynomial in the unary input length.

Therefore, if a problem is both strongly NP-complete and has a pseudo-polynomial algorithm in the relevant numerical values, we would obtain a polynomial-time algorithm for a strongly NP-complete problem. This implies:

\[
P=NP.
\]

Hence, unless \(P=NP\), a strongly NP-complete problem cannot have a pseudo-polynomial algorithm in the standard sense.

### 13.2. Example: 3-Partition

The 3-Partition problem gives \(3m\) positive integers and a target number \(B\), where the sum of all numbers equals \(mB\). We ask whether the numbers can be partitioned into \(m\) triples, each containing three numbers summing to \(B\).

In the standard version, each number satisfies:

\[
\frac B4<a_i<\frac B2.
\]

3-Partition is strongly NP-complete: the problem remains NP-complete when numerical values are polynomially bounded in the number of elements. This explains why there is no general pseudo-polynomial algorithm for 3-Partition, unless \(P=NP\).

One should not infer that every problem with integers is strongly NP-complete. Knapsack and Subset Sum are examples of weakly NP-complete problems having pseudo-polynomial DP.

## 14. Why Are Pseudo-Polynomial Algorithms Useful for Approximation?

A pseudo-polynomial DP can solve problems exactly when numerical values are small. When values are large, we can trade off accuracy in a controlled way by rounding or scaling values.

For the knapsack problem, the idea is:

1. Choose a scaling factor \(K\) based on \(\varepsilon\), the number of items, and the largest profit of a feasible item.
2. Replace each profit \(p_i\) with a smaller integer value around \(p_i/K\).
3. Run DP by total scaled profit.
4. Return a feasible item set with the largest total scaled profit.

The state space after scaling is bounded by a polynomial in \(n\) and \(1/\varepsilon\), instead of depending directly on the original total profit.

## 15. FPTAS for 0/1 Knapsack

An **FPTAS** (fully polynomial-time approximation scheme) is a family of algorithms producing near-optimal solutions within error ratio \(\varepsilon\), running in time polynomial in both input size and \(1/\varepsilon\).

For 0/1 knapsack, first discard items with \(w_i>W\), as they cannot be selected. Let \(p_{\max}\) be the maximum profit among the remaining items. If there are no feasible items or \(p_{\max}=0\), return the empty set; optimal profit is then 0.

Choose:

\[
K=\frac{\varepsilon p_{\max}}{n}
\]

with \(0<\varepsilon<1\), and define scaled profits:

\[
p_i'=\left\lfloor\frac{p_i}{K}\right\rfloor.
\]

We run value-based DP on \(p_i'\) instead of \(p_i\).

### 15.1. Why Is the Number of States Bounded?

For each item:

\[
p_i'\le\frac{p_{\max}}K
=\frac n\varepsilon.
\]

Therefore total scaled profit:

\[
P'_{\mathrm{sum}}
=\sum_i p_i'
\le\frac{n^2}{\varepsilon}.
\]

Value-based DP takes time:

\[
O(nP'_{\mathrm{sum}})
=O\left(\frac{n^3}{\varepsilon}\right)
\]

arithmetic operations. This bound is polynomial in \(n\) and \(1/\varepsilon\), besides the bit costs of the data.

### 15.2. Proving the Approximation Ratio

Let \(S^*\) be an optimal solution and:

\[
OPT=\sum_{i\in S^*}p_i.
\]

Each item rounded down loses less than \(K\) units of profit:

\[
Kp_i'>p_i-K.
\]

An optimal solution has at most \(n\) items, so:

\[
K\sum_{i\in S^*}p_i'
>OPT-nK.
\]

Substitute \(K=\varepsilon p_{\max}/n\):

\[
OPT-nK=OPT-\varepsilon p_{\max}.
\]

Since the item with profit \(p_{\max}\) is itself feasible, \(p_{\max}\le OPT\). Therefore:

\[
OPT-\varepsilon p_{\max}
\ge(1-\varepsilon)OPT.
\]

DP finds a feasible solution whose total scaled profit is at least that of \(S^*\). The true profit of the returned solution is at least \(K\) times the total scaled profit. Thus the returned solution \(S\) satisfies:

\[
\boxed{p(S)\ge(1-\varepsilon)OPT.}
\]

This is the approximation guarantee for the maximization problem. An FPTAS does not solve every input exactly, yet provides a tunable quality ratio and running time polynomial in \(1/\varepsilon\).

## 16. Distinguishing Pseudo-Polynomial from FPT

Both concepts isolate a type of cost, yet isolate along different variables.

**Pseudo-polynomial** states that time is polynomial in the numerical values of integer parameters, not necessarily polynomial in their bit-lengths.

**FPT** states that time has the form:

\[
f(k)L^c,
\]

where \(k\) is a parameter, \(L\) is input length, and \(c\) is a constant independent of \(k\).

A pseudo-polynomial algorithm is not automatically FPT in an arbitrary parameter. Conversely, an FPT algorithm is not necessarily pseudo-polynomial either. One must clearly identify the parameter and the variable measuring input length before classifying.

## 17. Memory Cost and Solution Reconstruction

Value-based DP has \(P_{\mathrm{sum}}+1\) states. If only the optimal value is needed, a one-dimensional array uses \(O(P_{\mathrm{sum}})\) memory cells.

If reconstructing the chosen subset of items is needed, one can:

- Store decisions or state tables per item, needing \(O(nP_{\mathrm{sum}})\) cells.
- Store transition points and reconstruct via divide-and-conquer.
- Use parent-pointer structures if within memory limits.

In the bit model, each dp cell at \(v\) can store a weight up to \(W_{\mathrm{sum}}\), requiring \(O(\log(W_{\mathrm{sum}}+1))\) bits. Thus, cell count and bit count per cell are two different quantities.

An algorithm with pseudo-polynomial time and pseudo-polynomial memory can still exceed resource limits if the state space is too large. Evaluate both before implementing.

## 18. Handling Overflow and State Representation

Value-based DPs often add many integers. Choose data types wide enough for:

- Total weight \(W_{\mathrm{sum}}\).
- Total profit \(P_{\mathrm{sum}}\).
- The infinity value used to represent unreachable states.
- Array indices and allocation size calculations.

If using a constant INF, ensure adding INF and \(w_i\) does not cause overflow. One can check whether a state is finite before adding or use a sufficiently wide integer type.

Before allocating array \(0,\ldots,P_{\mathrm{sum}}\), verify that total profit is representable in the index type and fits within memory limits. A mathematically valid \(P_{\mathrm{sum}}\) can still be too large to allocate.

## 19. When Should Value-Based DP Be Used?

Value-based DP is usually suitable when:

- Total profit \(P_{\mathrm{sum}}\) is smaller than capacity \(W\).
- Profits are non-negative integers.
- An exact solution is needed and the value range can be traversed.
- Memory \(O(P_{\mathrm{sum}})\) stays within limits.

Weight-based DP is better suited when:

- \(W\) is small.
- Total profit is very large.
- Capacity-based states are easy to represent.

If both \(W\) and \(P_{\mathrm{sum}}\) are numerically large, neither DP may be feasible. Then consider approximation, special structure, different parameterization, or specialized algorithms.

## 20. Boundaries to Remember

| Situation | How to interpret complexity |
|---|---|
| \(O(nW)\), unbounded binary-encoded \(W\) | Pseudo-polynomial, can be exponential in bit-length |
| \(O(nW)\), unary-encoded \(W\) | Polynomial in input length |
| \(O(nW)\), \(W\le L^c\) | Polynomial in bit-length \(L\) |
| \(O(nP_{\mathrm{sum}})\), small total profit | Value-based DP can be practical |
| \(O(nP_{\mathrm{sum}})\), huge binary profits | Can be pseudo-polynomial and infeasible |
| FPTAS \(O(n^3/\varepsilon)\) in arithmetic model | Polynomial in \(n\) and \(1/\varepsilon\), with approximation guarantee |

## 21. Common Mistakes

- **Equating numerical value with encoding length.** A number \(W\) can be huge yet need only \(O(\log W)\) bits.
- **Calling \(O(nW)\) polynomial without stating how \(W\) is encoded.** Under binary encoding, this can be exponential time in input length.
- **Assuming value-based DP is always polynomial.** Total profit \(P_{\mathrm{sum}}\) can also be exponential in bit count.
- **Confusing pseudo-polynomial with FPT.** The two concepts use different variables and classification criteria.
- **Using an upward loop in 1D 0/1 DP.** That can reuse the same item multiple times and mistakenly solve the unbounded problem.
- **Ignoring arithmetic costs on large integers.** Adding and comparing multi-bit numbers is not necessarily \(O(1)\) in the bit model.
- **Counting only memory cells.** One must also consider the number of bits stored in each cell.
- **Allocating arrays before checking total value.** Indices or array size can overflow or exceed memory.
- **Assuming every NP-complete problem has pseudo-polynomial DP.** Strongly NP-complete problems do not have pseudo-polynomial algorithms unless \(P=NP\).
- **Confusing approximation algorithms with exact algorithms.** An FPTAS guarantees a quality ratio, not necessarily an optimal solution.
- **Ignoring preprocessing and solution reconstruction.** These steps can increase time or memory beyond table computation.

## 22. Procedure for Analyzing a DP with Numerical Parameters

When encountering a dynamic programming algorithm whose states are numerical values, follow these steps:

1. Identify the input and bit-length \(L\).
2. Specify whether integers are binary- or unary-encoded.
3. Identify the largest state domain, such as \(W\), \(T\), or \(P_{\mathrm{sum}}\).
4. Count the number of states and transitions per state.
5. Compute the number of arithmetic operations in terms of numerical values.
6. Analyze bit counts of stored values and additions/comparisons.
7. Conclude whether the bound is polynomial in \(L\), pseudo-polynomial, or efficient only under an arithmetic bound.
8. Account separately for memory, solution reconstruction, and preprocessing cost.
9. If the state space is too large, consider value scaling or approximation algorithms.
10. State clearly the conditions that make the algorithm polynomial in input length.

## 23. Self-Check Exercises

**Question 1.** How many bits does a binary-encoded integer \(W\) require?

**Answer:** \(\Theta(\log(W+1))\) bits.

**Question 2.** Why is the \(O(nW)\) knapsack DP pseudo-polynomial when \(W\) is binary-encoded?

**Answer:** Because the step count is proportional to the value \(W\), while the encoding length of \(W\) is only proportional to \(\log W\). The value \(W\) can grow exponentially in the number of bits.

**Question 3.** What information does a state of value-based knapsack DP store?

**Answer:** The minimum weight required to achieve exact total profit \(v\).

**Question 4.** Why must the update loop of 1D 0/1 DP run downward?

**Answer:** So that the source state has not yet been updated by the same item in the current pass, ensuring each item is used at most once.

**Question 5.** When does \(O(nW)\) become polynomial time in input length?

**Answer:** When \(W\) is unary-encoded or guaranteed bounded by a polynomial in input bit-length.

**Question 6.** How does strongly NP-complete differ from weakly NP-complete?

**Answer:** A strongly NP-complete problem remains NP-complete when numerical values are polynomially bounded or unary-encoded; a weakly NP-complete problem can be solved in polynomial time under unary encoding and typically has pseudo-polynomial DP.

**Question 7.** What does an FPTAS for knapsack guarantee?

**Answer:** For \(0<\varepsilon<1\), it returns a feasible solution with profit at least \((1-\varepsilon)OPT\), in time polynomial in input size and \(1/\varepsilon\).

---

Weight-based dynamic programming takes \(O(nW)\) time, while value-based dynamic programming takes \(O(nP_{\mathrm{sum}})\) time. Both can be pseudo-polynomial because \(W\) and \(P_{\mathrm{sum}}\) are numerical values, while their binary encodings need only logarithmically many bits in the value. If numbers are unary-encoded or polynomially bounded in input length, pseudo-polynomial bounds can become truly polynomial. This distinction explains the boundary between weakly NP-complete problems like Knapsack and Subset Sum and strongly NP-complete problems like 3-Partition. When the state space is too large, value scaling can yield an FPTAS with clear approximation guarantees; in every case, bit-level arithmetic costs, memory, and encoding conditions must be accounted for.
