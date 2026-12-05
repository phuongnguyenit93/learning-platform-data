# Knapsack problem and signs of pseudo-polynomial complexity

## Knapsack problem and signs of pseudo-polynomial complexity

The 0/1 knapsack problem is a classic example of how dynamic programming transforms a combinatorial problem with very many possibilities into a state table that can be computed sequentially. Each item can only be chosen or not chosen; the total weight must not exceed the capacity of the knapsack, and the goal is to maximize the total value.

A common dynamic programming solution runs in \(O(nW)\), where n is the number of items and W is the capacity. At first glance, this appears to be polynomial time in the input size. However, W is an integer encoded using only about \(\log W\) bits. If W is very large, \(O(nW)\) can be exponential in the number of bits used to represent W. Therefore, this algorithm is called **pseudo-polynomial**.

This lesson belongs to the **Dynamic Programming** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

After this lesson, learners can:

- Model the 0/1 knapsack problem using decision variables and a capacity constraint.
- Identify the state, base cases, and transition formula of dynamic programming.
- Explain why each item may be used at most once.
- Implement two-dimensional dynamic programming and optimize memory down to one dimension.
- Prove correctness of the transition formula by examining the two possibilities of taking or skipping the last item.
- Analyze the \(O(nW)\) time and memory of each implementation.
- Distinguish polynomial time in numerical values from polynomial time in input encoding length.
- Explain why the \(O(nW)\) knapsack algorithm is pseudo-polynomial.
- Compare dynamic programming by capacity with dynamic programming by total value.
- Recognize variants such as unbounded knapsack and bounded knapsack.

## 1. Modeling the 0/1 knapsack problem

There are n items. The i-th item has:

- Weight \(w_i\), a positive integer.
- Value \(v_i\), a non-negative integer.

The knapsack has a maximum capacity W, also a non-negative integer. Each item can be taken in full or skipped; taking a fraction of an item is not allowed.

We use decision variables:

\[
x_i\in\{0,1\}
\]

where \(x_i=1\) means selecting item i, and \(x_i=0\) means not selecting it.

The optimization problem is:

\[
\max \sum_{i=1}^{n}v_i x_i
\]

subject to:

\[
\sum_{i=1}^{n}w_i x_i\le W
\]

and:

\[
x_i\in\{0,1\},\quad 1\le i\le n
\]

The name "0/1" emphasizes that each item has only two states: take or not take. One cannot choose 0.4 of an item or take the same item multiple times.

### 1.1. Intuitive example

Suppose there are four items:

| Item | Weight | Value |
|---|---:|---:|
| A | 2 | 3 |
| B | 3 | 4 |
| C | 4 | 5 |
| D | 5 | 8 |

The knapsack capacity is W = 8.

A few choices:

- A + B + C has weight 9, invalid.
- A + D has weight 7, value 11.
- B + C has weight 7, value 9.
- B + D has weight 8, value 12.
- C + D has weight 9, invalid.

The plan B + D achieves value 12 and fits within the capacity. The algorithm needs to find an optimal plan among all subsets of the n items.

### 1.2. Why not try every subset?

Each item has two independent choices: take or skip. Therefore, there are \(2^n\) subsets.

If each subset is evaluated by summing weights and values, a brute-force approach can require \(O(n2^n)\) time. For large n, the number of plans grows very rapidly.

Dynamic programming exploits the fact that many different subsets can lead to the same sub-state, such as the same number of items considered and the same remaining capacity. We store the best result of that state and reuse it instead of solving it again.

### 1.3. 0/1 knapsack differs from fractional knapsack

In fractional knapsack, a fraction of an item can be taken. In that case, sorting by value-to-weight ratio \(v_i/w_i\) and taking items in decreasing order gives an optimal greedy algorithm.

In 0/1 knapsack, items cannot be split. A greedy choice by ratio may not be optimal.

For example, capacity W = 10 and the items are:

| Item | Weight | Value | Value/weight |
|---|---:|---:|---:|
| A | 6 | 12 | 2 |
| B | 5 | 10 | 2 |
| C | 5 | 10 | 2 |

Choosing A first leaves capacity 4, making it impossible to take B or C, for a total value of 12. Choosing B and C achieves weight 10 and value 20. Therefore, a greedy rule by ratio does not solve all 0/1 instances.

## 2. Defining the dynamic programming state

A good state must record enough information to describe the subproblem and allow computing larger results from smaller ones.

Define:

\[
DP[i][c]
\]

as the maximum value achievable when considering only the first i items and knapsack capacity not exceeding c.

Where:

- \(0\le i\le n\).
- \(0\le c\le W\).
- Each item among the first i items is still selected at most once.

The result of the original problem is:

\[
DP[n][W]
\]

The state holds two pieces of information: the number of items allowed to be considered and the remaining allowable capacity. It is unnecessary to store the entire selected subset in each cell; only the optimal value of the subproblem is needed.

### 2.1. Why is index i needed?

If only \(DP[c]\) is used without identifying which items have been considered, it is hard to distinguish the state before and after processing an item. For the 0/1 problem, this information is important because an item cannot be reused repeatedly.

A two-dimensional table clarifies the processing order:

- Row i - 1 holds only results when considering the first i - 1 items.
- Row i holds results after additionally allowing item i.

When moving to row i, we rely solely on row i - 1 to decide whether to take item i or not.

### 2.2. Meaning of "capacity not exceeding c"

\(DP[i][c]\) does not require filling the knapsack to exactly c units. It stores the maximum value among all plans with total weight less than or equal to c.

Because choosing no items is allowed, the state always has a valid plan of value 0 when item values are non-negative.

This definition keeps the base cases simple:

\[
DP[0][c]=0
\]

for all c, and:

\[
DP[i][0]=0
\]

for all i when each item's weight is a positive integer.

### 2.3. An alternative definition: exact weight

Sometimes we define \(E[i][c]\) as the maximum value when choosing items among the first i items with total weight **exactly equal to c**.

Then:

- \(E[0][0]=0\).
- \(E[0][c]=-\infty\) for c > 0, since no items can produce a positive weight.
- The final result is \(\max_{0\le c\le W}E[n][c]\).

Both definitions are valid, but the base conditions and how the result is read differ. One must not use the base conditions of the "at most" variant for the "exact" variant without adjustment.

## 3. Constructing the transition formula

Consider state \(DP[i][c]\), meaning the first i items have been considered and capacity is c.

Focus on the i-th item. In an optimal plan, there are only two possibilities:

1. Do not select item i.
2. Select item i, if its weight does not exceed c.

This is an exhaustive case split because decision variable \(x_i\) can only be 0 or 1.

### 3.1. Case of not selecting item i

If item i is not selected, the plan uses only the first i - 1 items and still has capacity c.

The best value in this case is:

\[
DP[i-1][c]
\]

### 3.2. Case of selecting item i

If \(w_i\le c\), item i can be selected. After reserving \(w_i\) units of capacity for this item, the remaining capacity is:

\[
c-w_i
\]

The remaining items can only be chosen from the first i - 1 items. The maximum value of that part is:

\[
DP[i-1][c-w_i]
\]

Adding item i's value \(v_i\), we obtain:

\[
v_i+DP[i-1][c-w_i]
\]

### 3.3. Complete formula

If item i is too heavy, it cannot be selected:

\[
DP[i][c]=DP[i-1][c],
\quad\text{when }w_i>c
\]

If item i fits the capacity, choose the better option between taking and skipping:

\[
DP[i][c]=
\max\left(
DP[i-1][c],
v_i+DP[i-1][c-w_i]
\right)
\]

Therefore:

\[
\boxed{
DP[i][c]=
\begin{cases}
DP[i-1][c],&w_i>c\\
\max(DP[i-1][c],v_i+DP[i-1][c-w_i]),&w_i\le c
\end{cases}
}
\]

with base conditions:

\[
DP[0][c]=0,\quad 0\le c\le W
\]

The answer is \(DP[n][W]\).

### 3.4. Why must row i - 1 be used in both choices?

When selecting item i, the remaining subproblem must be solved using items before i. If \(DP[i][c-w_i]\) were used, that state might already include item i. We would accidentally allow selecting item i again.

Using row i - 1 in both branches guarantees item i appears at most once.

This is the key detail distinguishing 0/1 knapsack from unbounded knapsack.

## 4. Two-dimensional dynamic programming implementation

It can be implemented directly following the state definition.

    knapsack01(weights, values, n, W):
        create table DP[0..n][0..W]

        for c = 0 to W:
            DP[0][c] = 0

        for i = 1 to n:
            for c = 0 to W:
                DP[i][c] = DP[i - 1][c]

                if weights[i] <= c:
                    take = values[i] + DP[i - 1][c - weights[i]]
                    DP[i][c] = max(DP[i][c], take)

        return DP[n][W]

Here weights[i] and values[i] are indexed from 1 to n to match the mathematical notation.

### 4.1. Order of computing table cells

Each cell in row i depends only on cells in row i - 1:

- \(DP[i-1][c]\).
- \(DP[i-1][c-w_i]\), if \(c\ge w_i\).

Therefore, row i - 1 must be completely computed before computing row i. Within the same row, increasing or decreasing order of c both work because no cell depends on another cell in the same row.

A simple order is:

1. Initialize row 0.
2. For each item i from 1 to n, compute all capacities c from 0 to W.
3. Read the result at cell \(DP[n][W]\).

### 4.2. Time complexity

The table has:

\[
(n+1)(W+1)
\]

cells.

Each cell requires only a few comparisons, additions, and table accesses, treated as O(1) in the unit-cost arithmetic model. Therefore:

\[
T(n,W)=O(nW)
\]

If every item and every capacity are processed via the loops above, execution time is of order Θ(nW) for this implementation.

### 4.3. Memory complexity

The table stores \((n+1)(W+1)\) values:

\[
S(n,W)=O(nW)
\]

The two-dimensional table is convenient for tracing back the selected items, but can consume substantial memory if W is large.

## 5. Step-by-step table computation example

Consider three items:

| Item i | Weight \(w_i\) | Value \(v_i\) |
|---|---:|---:|
| 1 | 2 | 3 |
| 2 | 3 | 4 |
| 3 | 4 | 5 |

Capacity W = 8.

We build table \(DP[i][c]\) for c from 0 to 8.

### 5.1. Base row

With no items considered, the maximum value is always 0:

| i \ c | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### 5.2. After the first item (2, 3)

If c < 2, the first item cannot be taken. If c ≥ 2, we obtain value 3.

| i \ c | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 0 | 3 | 3 | 3 | 3 | 3 | 3 | 3 |

For example at c = 4:

\[
DP[1][4]=\max(0,3+DP[0][2])=3
\]

### 5.3. After the second item (3, 4)

At c = 5, we can select both item 1 and item 2, for total weight 5 and value 7:

\[
DP[2][5]=\max(DP[1][5],4+DP[1][2])
\]

\[
=\max(3,4+3)=7
\]

Table after considering two items:

| i \ c | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0 | 0 | 3 | 4 | 4 | 7 | 7 | 7 | 7 |

### 5.4. After the third item (4, 5)

At c = 7, we can take the third item and use the remaining capacity 3 for earlier items:

\[
DP[3][7]=\max(DP[2][7],5+DP[2][3])
\]

\[
=\max(7,5+4)=9
\]

At c = 8:

\[
DP[3][8]=\max(DP[2][8],5+DP[2][4])
\]

\[
=\max(7,5+4)=9
\]

Final table:

| i \ c | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3 | 0 | 0 | 3 | 4 | 5 | 7 | 8 | 9 | 9 |

The optimal value is:

\[
DP[3][8]=9
\]

The plan achieving value 9 selects item 2 and item 3:

- Weight: 3 + 4 = 7.
- Value: 4 + 5 = 9.

It is not necessary to fill the entire capacity 8; the constraint only requires total weight not exceeding W.

## 6. Traceback to find the selected items

The DP table gives the optimal value, but in many applications we also need to know the set of items producing that value.

With the two-dimensional table, start from state \((i,c)=(n,W)\) and go backward:

- If \(DP[i][c]=DP[i-1][c]\), item i can be skipped and we move to \((i-1,c)\).
- If \(DP[i][c]\ne DP[i-1][c]\), item i was selected in an optimal plan; record i, reduce c by \(w_i\), then decrement i.

If both choices are equal, the branch skipping item i can be chosen to trace back any single optimal solution. Multiple optimal solutions may coexist.

    reconstruct(DP, weights, n, W):
        c = W
        selected = empty list

        for i = n down to 1:
            if DP[i][c] == DP[i - 1][c]:
                skip item i
            else:
                append item i to selected
                c = c - weights[i]

        reverse selected
        return selected

This traceback method uses the full table. If only one DP row is stored, information about earlier rows has been overwritten; recovering the solution requires storing extra decisions, storing checkpoints, or using a divide-and-conquer reconstruction technique.

### 6.1. Verifying the solution after traceback

After obtaining the list of selected items, one should verify:

\[
\sum_{i\in selected}w_i\le W
\]

and:

\[
\sum_{i\in selected}v_i=DP[n][W]
\]

This is an independent check that the traced list corresponds to the optimal value stored in the table.

## 7. Optimizing memory down to one dimension

The transition formula of row i depends only on row i - 1. Therefore, it is unnecessary to keep the entire table if only the optimal value is desired.

We use the array:

\[
dp[0\ldots W]
\]

where, before processing item i, \(dp[c]\) is the optimal value when considering only previously processed items with capacity not exceeding c.

Initialization:

\[
dp[c]=0,\quad 0\le c\le W
\]

For each item i, update:

\[
dp[c]=\max(dp[c],dp[c-w_i]+v_i)
\]

for c from W decreasing down to \(w_i\).

### 7.1. Pseudocode

    knapsack01_1d(weights, values, n, W):
        dp[0..W] = 0

        for i = 1 to n:
            for c = W down to weights[i]:
                dp[c] = max(
                    dp[c],
                    dp[c - weights[i]] + values[i]
                )

        return dp[W]

Time complexity remains:

\[
O(nW)
\]

Memory decreases from O(nW) down to:

\[
O(W)
\]

This is a significant optimization when both the number of items n and capacity W are large, but it does not eliminate the pseudo-polynomial issue: time is still proportional to the numerical value W.

### 7.2. Why must capacity be traversed in decreasing order?

When processing item i, we want to use \(dp[c-w_i]\) from the previous row, i.e., the result using only items before i.

If c is traversed in decreasing order, cell \(dp[c-w_i]\) has an index smaller than c and has not yet been updated during the pass for item i. Therefore, it still represents the state before using item i.

Consequently, item i is added at most once.

### 7.3. What happens if traversed in increasing order?

If c is traversed in increasing order, \(dp[c-w_i]\) may already have been updated with item i itself in the current pass. Then, a subsequent update may use item i again.

For example, with just one item of weight 2, value 3, and capacity W = 4:

- Initialize dp to 0.
- Increasing traversal: at c = 2, dp[2] = 3.
- At c = 4, dp[4] can take dp[2] + 3 = 6.

The result 6 corresponds to taking the single item twice, violating the 0/1 rule.

Therefore:

- 0/1 knapsack: traverse capacity in decreasing order.
- Unbounded knapsack: typically traverse capacity in increasing order to allow reusing items.

Loop order is not a presentation detail; it is part of the correctness argument.

## 8. Proof of correctness

We prove by induction on the number of items i that \(DP[i][c]\) stores the maximum value of all subsets of the first i items with total weight not exceeding c.

### 8.1. Induction base

When i = 0, there are no items to choose. The only subset is the empty set, with weight 0 and value 0.

Therefore, for all c ≥ 0:

\[
DP[0][c]=0
\]

The state definition holds in the base row.

### 8.2. Induction hypothesis

Assume row i - 1 is correct: for every capacity c, \(DP[i-1][c]\) is the maximum value achievable when considering only the first i - 1 items.

We need to prove that the formula computing \(DP[i][c]\) is also correct.

### 8.3. Induction step when item i does not fit

If \(w_i>c\), no valid plan can select item i because that item alone exceeds the capacity.

Every valid plan for state \((i,c)\) therefore uses only the first i - 1 items. By the induction hypothesis, the maximum value is exactly:

\[
DP[i-1][c]
\]

The transition formula returns this exact value.

### 8.4. Induction step when item i fits

If \(w_i\le c\), consider any optimal plan for state \((i,c)\).

Because item i can only be selected or not selected, the optimal plan falls into one of two groups:

**Group 1: Item i is not selected.**

The plan's value cannot exceed \(DP[i-1][c]\). By the induction hypothesis, the best value in this group is achieved by that state.

**Group 2: Item i is selected.**

After selecting i, the remaining part may use only the first i - 1 items and has capacity c - \(w_i\). By the induction hypothesis, the best value of the remaining part is \(DP[i-1][c-w_i]\). The best total value of this group is:

\[
v_i+DP[i-1][c-w_i]
\]

The two groups cover all valid plans. Therefore, the globally optimal plan is the group with the larger value:

\[
DP[i][c]=
\max(DP[i-1][c],v_i+DP[i-1][c-w_i])
\]

The transition formula is correct.

### 8.5. Induction conclusion

The base case holds and the induction step holds, so every cell \(DP[i][c]\) stores the optimal value by definition.

Therefore:

\[
DP[n][W]
\]

is the maximum value achievable with all n items and capacity W. The two-dimensional dynamic programming algorithm returns the correct answer.

The one-dimensional implementation traversing c in decreasing order preserves the exact dependency order of row i - 1, so it also computes the same result.

## 9. Why is \(O(nW)\) pseudo-polynomial?

This is the central point of the complexity analysis of the knapsack problem.

An algorithm runs in polynomial time in the input encoding size if its running time is bounded by a polynomial in the number of bits required to represent the entire input.

For an integer W represented in binary, the number of bits required is approximately:

\[
L_W=\lfloor\log_2 W\rfloor+1
\]

when W ≥ 1.

Thus, W can have a very large value even though only a few bits are needed to write it.

### 9.1. Example of the gap between value and number of bits

Suppose:

\[
W=2^{40}
\]

The value W is over one trillion, yet its binary representation requires only 41 bits.

The \(O(nW)\) algorithm may require a number of updates proportional to \(n\cdot2^{40}\). This time is not polynomial in the 41 bits used to represent W.

In general, if W has b bits then W can be near \(2^b\). Therefore:

\[
O(nW)
\]

can reach:

\[
O(n2^b)
\]

which is exponential in b, not polynomial in b.

### 9.2. Encoding length of the entire input

An approximate description of the input length is:

\[
L=
\Theta\left(
\log(W+1)+
\sum_{i=1}^{n}\log(w_i+1)+
\sum_{i=1}^{n}\log(v_i+1)+n
\right)
\]

Constants and sign encodings may alter the detailed expression, but the essential point is that the number of bits representing an integer is proportional to the logarithm of its numerical value.

The time \(O(nW)\) is polynomial in n and the numerical value W. However, if W is binary-encoded, it is not necessarily polynomial in L.

### 9.3. Definition of pseudo-polynomial complexity

An algorithm is called pseudo-polynomial when its running time is polynomial in the numerical values of the integer parameters in the input, yet can be super-polynomial in the number of bits used to represent those parameters.

For knapsack dynamic programming:

\[
T(n,W)=O(nW)
\]

is polynomial in n and W. However, because W can be exponential in \(\log W\), the algorithm is not considered polynomial in binary encoding length in the general case.

If W were encoded in unary, the representation length of W would be Θ(W). Then O(nW) would be polynomial in this part of the input length. It is precisely this distinction between binary encoding and unary encoding that clarifies the pseudo-polynomial nature.

### 9.4. Having integers does not automatically mean pseudo-polynomial

An algorithm can use very large integers and still run in polynomial time in their bit counts. For example, adding two b-bit binary numbers can be performed in O(b) time.

The sign of pseudo-polynomial complexity appears when the number of loop iterations or states is proportional to a **numerical value** such as W, rather than only proportional to the bit count \(\log W\).

Therefore, when analyzing, ask:

- Does the loop run up to W or only up to the number of bits of W?
- Does the DP table have W + 1 columns or only O(log W) states?
- Does a parameter with a large value but short representation cause time to grow proportionally to that value?

## 10. The knapsack problem and computational hardness

The 0/1 knapsack problem is a famous combinatorial optimization problem. Its decision version asks whether there exists a set of items with total weight at most W and total value at least V.

The decision version can be written as:

\[
\text{Does there exist }x_i\in\{0,1\}\text{ such that}
\]

\[
\sum_i w_i x_i\le W
\quad\text{and}\quad
\sum_i v_i x_i\ge V?
\]

The decision version of 0/1 knapsack is NP-complete, and the optimization version is NP-hard. The problem belongs to the class of **weakly NP-hard** problems: it has a pseudo-polynomial dynamic programming algorithm in integer values such as W.

This does not mean every instance is hard in practice. If W is moderate, the \(O(nW)\) algorithm can be very useful. However, if W is very large relative to the input bit length, a capacity-based DP table may be infeasible.

### 10.1. Pseudo-polynomial is not synonymous with polynomial algorithm

One should avoid phrasing such as "knapsack has a polynomial \(O(nW)\) algorithm" without specifying polynomial in which quantity.

More accurate statements:

- There is a dynamic programming algorithm with running time O(nW).
- This is pseudo-polynomial time when W is binary-encoded.
- The algorithm can run well when W has a moderate value.
- One cannot deduce P = NP from the existence of this algorithm.

### 10.2. Weak vs. strong NP-hardness

A weakly NP-hard problem can have a pseudo-polynomial algorithm thanks to integer parameters. 0/1 knapsack is a classic example.

A strongly NP-hard problem remains hard even when integers are bounded by a polynomial in the input size; under standard assumptions, a pseudo-polynomial algorithm for a strongly NP-hard problem would imply \(P=NP\).

This distinction helps explain why we can design a DP over W for knapsack, yet cannot mechanically apply the same idea to every NP-hard problem.

## 11. Choosing another DP dimension: optimizing by total value

Capacity-based dynamic programming uses W as the state dimension. If W is very large while the total value of items is smaller, we can switch the representation.

Let:

\[
V_{\mathrm{sum}}=\sum_{i=1}^{n}v_i
\]

Define:

\[
E[i][q]
\]

as the minimum weight required to achieve an exact total value q using only the first i items. If q cannot be reached, the state is \(+\infty\).

Base conditions:

\[
E[0][0]=0
\]

and:

\[
E[0][q]=+\infty,\quad q>0
\]

Transition formula:

\[
E[i][q]=
\min\left(
E[i-1][q],
w_i+E[i-1][q-v_i]
\right)
\]

where the second branch is valid only when q ≥ \(v_i\) and the sub-state is reachable.

The answer is the largest value q satisfying:

\[
E[n][q]\le W
\]

### 11.1. Complexity of value-based DP

The table has approximately \(nV_{\mathrm{sum}}\) states. Each state is computed in constant time:

\[
T(n,V_{\mathrm{sum}})=O(nV_{\mathrm{sum}})
\]

Two-dimensional memory is O(nV_sum); it can be optimized to O(V_sum) by traversing q in decreasing order when processing each item.

This is also a pseudo-polynomial algorithm, because the total value \(V_{\mathrm{sum}}\) can be very large compared to the number of bits used to represent the values.

### 11.2. When to choose which dimension?

| Input characteristics | Usually suitable DP direction |
|---|---|
| Moderate W, very large total value | By capacity W |
| Very large W, moderate total value | By total value |
| Both W and total value are large | Both approaches may be infeasible |
| Need a fast approximate solution | Consider an approximation algorithm or heuristic with appropriate guarantees |

No single DP dimension is always best. One should choose the parameter with the smaller numerical value and check practical memory and time before implementation.

## 12. 0/1 knapsack, unbounded knapsack, and bounded knapsack

The formula and update order depend on how many times an item is allowed to be used.

### 12.1. 0/1 knapsack

Each item is used at most once:

\[
dp[c]=\max(dp[c],dp[c-w_i]+v_i)
\]

Traverse c from W down to \(w_i\). The state on the right has not been updated with item i in the current loop.

### 12.2. Unbounded knapsack

Each item type can be used multiple times. When processing item i, we are allowed to take item i and continue using that same item for the remaining capacity.

In a one-dimensional implementation, traverse c in increasing order:

    for each item i:
        for c = weights[i] to W:
            dp[c] = max(dp[c], dp[c - weights[i]] + values[i])

Because of increasing traversal, state dp[c-w_i] may already contain item i. This is correct for the unbounded variant.

### 12.3. Bounded knapsack

If item i can be taken at most \(b_i\) copies, the quantity limit must be incorporated into the model.

A simple method is to split each group of \(b_i\) copies into groups of sizes 1, 2, 4, ... and a remainder. Each group is treated as a 0/1 item whose weight and value are multiplied by the number of copies in the group.

This binary splitting technique reduces the number of groups from \(b_i\) to O(log \(b_i\)), turning the bounded problem into a larger but still manageable 0/1 problem.

### 12.4. Do not confuse variants when writing loops

| Variant | Uses of one item type | 1D capacity update order |
|---|---|---|
| 0/1 | At most once | Decreasing |
| Unbounded | Unlimited | Increasing |
| Bounded | At most \(b_i\) | Depends on conversion technique or specialized DP |

A loop in the wrong direction can produce plausible results on a few small datasets while actually solving a different problem.

## 13. Some model limitations and assumptions

### 13.1. Weights must be discrete

Capacity-based DP creates one state for every value c from 0 to W. This requires weights to be represented on an appropriate integer scale.

If weights are arbitrary real numbers, an exact table cannot be created for every capacity level by incrementing c by one unit. One may need to:

- Convert to the smallest integer unit if the data has fixed precision.
- Round or quantize if error is acceptable.
- Use a different algorithm suitable for continuous data.

If real numbers are converted to integers by multiplying by a large factor, the new W can grow sharply and make pseudo-polynomial DP expensive.

### 13.2. Integers can be very large

Capacity-based DP has W + 1 cells. If W has hundreds of bits, it is practically impossible to allocate an array of W + 1 elements, even though W itself takes few bits in the input.

Similarly, values \(v_i\) and total value can require many bits. In the simple RAM model, integer addition and comparison are usually assumed to cost O(1). In exact bit-level analysis, the cost of operations on large integers must be added.

### 13.3. Items heavier than capacity

If \(w_i>W\), item i cannot be chosen in any valid plan. That item can be discarded before running DP.

This removal does not change the answer and can reduce the number of items to process. However, it does not solve the issue if W is still very large.

### 13.4. Zero value

If \(v_i=0\), selecting item i does not increase value. With the objective of maximizing value and only an upper capacity constraint, zero-value items can be skipped without reducing the optimal value.

If the problem also requires selecting an exact number of items, selecting at least one item, or has other constraints, this conclusion is no longer automatically true.

### 13.5. Zero weight

The basic model assumes \(w_i>0\). If zero weights are allowed, the 0/1 formula can still handle them in a two-dimensional table, but care is needed with the one-dimensional loop and traceback rules. Each item of weight 0 can still be selected only once; updating each state once for that item can add its value once.

To keep the model and proof simple, this lesson uses the positive integer weight assumption.

## 14. Evaluating practical applicability

The \(O(nW)\) algorithm can be very fast when W is moderate and very slow when W is large. Pseudo-polynomial complexity does not mean an algorithm is always inefficient; it means we must evaluate the numerical values of parameters, not just input bit counts.

Before implementing, estimate:

1. Number of items n.
2. Capacity W after unit conversion.
3. Number of states \((n+1)(W+1)\) if using a 2D table.
4. Number of cell updates, approximately nW.
5. Bytes needed per DP value and total memory.
6. Whether solution reconstruction is needed or only the optimal value.
7. Whether switching to DP by total value is possible.
8. Whether unselectable items can be removed or data preprocessed.

For example, n = 200 and W = 20,000 create about 4 million states. This can be a feasible scale in a well-implemented program, depending on time and memory limits.

If W = \(10^{12}\), a capacity-based table is impractical, even though n might be only a few hundred. Then another approach is needed, such as DP by total value if total value is small, an approximation algorithm, or exploiting special data structure.

### 14.1. Optimizing memory does not reduce the number of time states

Switching from a 2D table to 1D reduces memory from O(nW) to O(W), but still performs nearly nW updates.

This shows that time and memory must be analyzed separately:

- Storage optimization can resolve RAM limits.
- It does not automatically resolve the number of computations growing with W.
- If W is the cause of excessive time, the state, algorithm, or exactness requirement must be changed.

### 14.2. Empirical measurement must accompany the model

Timing on a few datasets reveals practical constants, allocation overhead, and cache effects. However, measurement does not replace complexity analysis.

When benchmarking, vary n and W independently to observe:

- Increasing n with W fixed.
- Increasing W with n fixed.
- Changing weight and value distributions.
- Comparing a 2D table with a 1D array.
- Measuring runtime and peak memory.

If W doubles while n is fixed, the number of updates in capacity-based DP typically roughly doubles. This is an empirical sign consistent with the O(nW) model.

## 15. Approximation algorithms and FPTAS

When W or total value is too large, exact dynamic programming may be impractical. For the 0/1 knapsack problem, an **FPTAS** (Fully Polynomial-Time Approximation Scheme) can be used—a family of algorithms producing near-optimal solutions with an error guarantee controlled by a parameter \(\varepsilon\).

For \(0<\varepsilon<1\), an FPTAS for knapsack can return a plan with value at least:

\[
(1-\varepsilon)\,OPT
\]

where OPT is the optimal value. Running time is polynomial in n and \(1/\varepsilon\), without depending linearly on W in the way basic DP does.

The usual idea is to scale or round item values so that the scaled total value is smaller, then run a DP by scaled value. Rounding reduces precision but allows controlling relative error.

### 15.1. When to use approximation?

- When a good enough solution is needed within limited time.
- When both W and total value are too large for exact DP.
- When the application accepts a guaranteed relative error.
- When balancing solution quality against running time is needed.

Approximation algorithms should not be used if the application requires proving absolute optimality or if a small error still causes unacceptable consequences.

### 15.2. Distinguishing approximation from heuristics

An FPTAS has mathematical guarantees on solution quality and running time in n and \(1/\varepsilon\). A heuristic may run fast and often yield good solutions on practical data, but does not necessarily provide such an error guarantee.

When choosing a solution, explicitly state whether you are using:

- An exact algorithm.
- An approximation algorithm with guarantees.
- An empirical heuristic without optimality guarantees.

## 16. Common pitfalls

1. **Confusing 0/1 knapsack with fractional knapsack.** 0/1 items cannot be split.
2. **Using greedy by value/weight ratio for all cases.** This rule is not generally optimal for 0/1.
3. **Defining DP without the number of items considered.** This can lead to reusing items.
4. **Incorrect initialization.** For maximum-capacity states, row 0 is 0; for exact-weight states, unreachable cells must be \(+\infty\) or \(-\infty\) depending on the stored quantity.
5. **Adding item value while forgetting to subtract weight from capacity.** The sub-state must be c - \(w_i\).
6. **Using row i instead of row i - 1 in the 0/1 formula.** This can allow using an item multiple times.
7. **Traversing capacity in increasing order in 1D 0/1 DP.** Updated states can be reused within the same item pass.
8. **Traversing in decreasing order in the unbounded variant.** Then the algorithm may disallow using an item multiple times as required.
9. **Assuming O(nW) is always polynomial in the input.** Binary-encoded W needs only O(log W) bits.
10. **Evaluating memory only by cell count while ignoring integer size.** DP values can require many bits when total value is large.
11. **Assuming O(W) memory optimization also reduces time.** The number of updates is still O(nW).
12. **Using DP by total value while forgetting that total value can also be very large.** Switching state dimensions does not automatically eliminate pseudo-polynomial behavior.
13. **Tracing back from a 1D array without storing decision information.** The set of selected items may not be recoverable.
14. **Rounding real weights without evaluating error.** Scaling can alter feasibility or cause W to grow sharply.
15. **Concluding a tight bound from an upper bound.** O(nW) is an upper bound for the implementation; stating Θ requires specifying the model and the number of states actually processed.

## 17. Self-check exercises

### Exercise 1: Modeling the knapsack

There are n items, each with weight \(w_i\) and value \(v_i\). Write the optimization model for 0/1 knapsack.

**Answer:**

Use variables \(x_i\in\{0,1\}\). Maximize:

\[
\sum_{i=1}^{n}v_i x_i
\]

subject to:

\[
\sum_{i=1}^{n}w_i x_i\le W
\]

Each item can only be taken or skipped.

### Exercise 2: Transition formula

Define \(DP[i][c]\) as the maximum value when using the first i items with maximum capacity c. Write the transition formula.

**Answer:**

\[
DP[i][c]=
\begin{cases}
DP[i-1][c],&w_i>c\\
\max(DP[i-1][c],v_i+DP[i-1][c-w_i]),&w_i\le c
\end{cases}
\]

Because the optimal plan either does not select item i, or selects item i and solves the remaining part using earlier items.

### Exercise 3: Base condition

Under the maximum-capacity definition, what is the value of \(DP[0][c]\)?

**Answer:**

\[
DP[0][c]=0
\]

for all c ≥ 0, because there are no items to choose and the empty set has value 0.

### Exercise 4: One-dimensional traversal direction

Why must 0/1 knapsack DP traverse c from W decreasing down to \(w_i\)?

**Answer:**

Traversing in decreasing order ensures \(dp[c-w_i]\) has not been updated by item i in the current pass. Therefore, the sub-state contains only items before i and item i cannot be used a second time.

### Exercise 5: Detecting the increasing-order bug

There is only one item of weight 2, value 3, and capacity 4. If c is traversed in increasing order in 1D DP, why can value 6 be obtained?

**Answer:**

After updating dp[2] = 3, the loop at c = 4 can use dp[2] + 3 to produce dp[4] = 6. State dp[2] already contains the item currently being considered, so the item is used twice. This is the solution for the unbounded variant, not 0/1.

### Exercise 6: Complexity analysis

The DP table has n + 1 rows and W + 1 columns. Each cell is computed in O(1). What are the time and memory complexities?

**Answer:**

There are \((n+1)(W+1)=O(nW)\) cells, so time is O(nW). The 2D table uses O(nW) memory. If only one row is kept and updated in decreasing order, memory drops to O(W).

### Exercise 7: Recognizing pseudo-polynomial complexity

W is binary-encoded with b bits. Why might O(nW) not be polynomial time in the input size?

**Answer:**

Because W can be close to \(2^b\). Then O(nW) can be close to O(n\(2^b\)), which is exponential in b, even though representing W takes only b bits. The algorithm is polynomial in the numerical value W, but not necessarily polynomial in encoding length.

### Exercise 8: Switching the state dimension

When W is very large but the total value \(V_{\mathrm{sum}}\) is small, how can DP be defined?

**Answer:**

Let \(E[i][q]\) be the minimum weight to achieve exact value q with the first i items. Initialize E[0][0] = 0, and values for q > 0 to infinity. The result is the largest q such that E[n][q] ≤ W. Time is O(n\(V_{\mathrm{sum}}\)).

### Exercise 9: Distinguishing the variants

State the capacity traversal direction in 1D DP for 0/1 knapsack and unbounded knapsack.

**Answer:**

- 0/1: traverse in decreasing order so each item is used only once.
- Unbounded: traverse in increasing order so a newly updated state can continue to be used with the same item type.

### Exercise 10: When is capacity-based DP unsuitable?

A problem has n = 100 and W = \(10^{12}\). Why is O(nW) DP not a practical choice, and what directions should be considered?

**Answer:**

The table or number of updates is proportional to \(10^{14}\), which is too large in many environments. One should check whether total value is small to use value-based DP, or consider an FPTAS, another approximation algorithm, or special structure of the data.

## 18. Procedure for choosing and checking a knapsack solution

When encountering a knapsack problem, proceed in order:

1. Determine whether each item is 0/1, unbounded, or bounded in quantity.
2. Check whether weights and capacity are integers.
3. Determine whether the objective is maximizing value, reaching a target value, or finding minimum weight.
4. Choose the state by capacity, by total value, or another suitable parameter.
5. Clearly write the meaning of each state and the base conditions.
6. Separate the choices of taking and not taking the current item.
7. Verify that the sub-state uses only allowed items.
8. Choose the correct traversal direction when compressing the table to one dimension.
9. Estimate nW or n\(V_{\mathrm{sum}}\) before allocating the table.
10. Analyze the encoding length of W and related integers to recognize pseudo-polynomiality.
11. Determine whether reconstructing the selected item set is needed or only the optimal value.
12. If exact DP is too costly, evaluate approximation algorithms and acceptable error levels.

### 18.1. Checking implementation correctness

For a small dataset, all \(2^n\) subsets can be enumerated to cross-check the DP result. This is a useful verification method for the program, though only suitable for small n.

Some edge cases that should be tested:

- W = 0.
- No items.
- Every item is heavier than W.
- Only one item fits the capacity.
- Multiple plans achieve the same optimal value.
- An item has value 0.
- Total weight of all items is less than W.
- One item can fill the knapsack exactly.

This testing helps detect errors in initialization, indexing, capacity conditions, and traversal order.

## 19. Conclusion on knapsack and pseudo-polynomial complexity

Dynamic programming solves the 0/1 knapsack problem by storing the optimal value according to the number of items considered and the remaining capacity. The transition formula considers two cases: skipping the current item or taking it if it fits the capacity. The two-dimensional table runs in O(nW), while compressing down to one dimension uses O(W) memory and must traverse capacity in decreasing order to ensure each item is used once.

The crucial complexity point is that W is a numerical value, whereas the binary encoding size of W is only proportional to log W. Therefore, O(nW) is pseudo-polynomial time: polynomial in the numerical value W, yet potentially exponential relative to the number of input bits.

When W is large, one can switch to dynamic programming by total value if that parameter is smaller, or consider an FPTAS and approximation methods. Choosing an algorithm should be based on the problem variant, data encoding, time and memory limits, and requirements for an exact or near-optimal solution.
