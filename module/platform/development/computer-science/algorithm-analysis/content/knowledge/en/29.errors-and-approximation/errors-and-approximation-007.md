# FPTAS and polynomial time in both input size and 1/ε

An approximation algorithm can produce near-optimal solutions yet still take too much time when inputs are large or when high accuracy is required. A Fully Polynomial-Time Approximation Scheme (FPTAS) imposes two requirements simultaneously: solution quality is controlled by parameter \(\varepsilon\), and runtime is polynomial in both the input size and \(1/\varepsilon\).

For minimization problems, an FPTAS typically produces a solution with cost at most \((1+\varepsilon)OPT\). For maximization problems, it typically produces a benefit of at least \((1-\varepsilon)OPT\), in the domain where the optimal value is positive and the conditions for the approximation ratio are satisfied. When \(\varepsilon\) decreases, the solution is more accurate, while runtime grows as a polynomial in \(1/\varepsilon\).

The key distinction lies in how input size is measured. Some algorithms run in polynomial time in numerical values such as capacity or total profit, yet these values can be huge even when needing only a few bits to represent. That is pseudo-polynomial time, insufficient to be called an FPTAS. An FPTAS must bound the size of the dynamic programming table or the number of scaled states by a polynomial in the input bit length and \(1/\varepsilon\).

This lesson defines FPTAS, compares it with PTAS and pseudo-polynomial algorithms, explains the role of binary encoding, and then constructs an FPTAS for the 0/1 knapsack problem by rounding profits. We will prove both the approximation guarantee and the runtime bound, then examine applicability conditions, practical trade-offs, and theoretical limitations.

## 1. Learning objectives

After this lesson, you can:

- State the definition of FPTAS for minimization and maximization problems.
- Explain the requirement of polynomial time in both input size and \(1/\varepsilon\).
- Distinguish FPTAS, PTAS, and pseudo-polynomial algorithms.
- Explain why binary representation length differs from the numerical value represented.
- Recognize an algorithm whose runtime is polynomial in item count yet not necessarily polynomial in encoding length.
- Describe the scaling or rounding procedure to shrink the value range of dynamic programming.
- Construct an FPTAS for the 0/1 knapsack problem by rounding profits.
- Prove that profit error does not exceed \(\varepsilon OPT\).
- Analyze time and memory in terms of \(n\) and \(1/\varepsilon\).
- Choose parameter \(\varepsilon\) based on time budget and quality requirements.
- Recognize when a problem has no FPTAS unless \(P=NP\), under standard conditions.

## 2. What is an FPTAS?

### 2.1. Approximation scheme

An approximation scheme is a family of algorithms taking an additional accuracy parameter \(\varepsilon>0\). This parameter controls the allowed deviation from the optimal solution.

For minimization problems, a scheme typically guarantees:

\[
A_\varepsilon(I)\le(1+\varepsilon)OPT(I).
\]

For maximization problems, a common guarantee form is:

\[
A_\varepsilon(I)\ge(1-\varepsilon)OPT(I),
\]

with \(0<\varepsilon<1\) and \(OPT(I)>0\).

When \(\varepsilon\) is small, the factor is closer to 1 so the solution is better. When \(\varepsilon\) is large, the algorithm can run faster but is allowed to return a less accurate solution.

### 2.2. Definition of FPTAS

An FPTAS is an approximation scheme whose runtime is bounded by a polynomial in:

1. Input encoding size.
2. Value \(1/\varepsilon\).

This can be written generally as:

\[
\boxed{
T(I,\varepsilon)
\le
p\left(|I|,\frac{1}{\varepsilon}\right)
}
\]

where p is a fixed polynomial, with no exponent depending on \(\varepsilon\).

Here \(|I|\) is the input representation length, typically measured in bits. If the input consists of n elements with large weights or profits, \(|I|\) includes the number of bits needed to encode those numbers.

For example, a time bound:

\[
O\left(\frac{n^3}{\varepsilon}\right)
\]

is polynomial in n and \(1/\varepsilon\).

Conversely, the bound:

\[
O\left(n^{1/\varepsilon}\right)
\]

is not an FPTAS bound in general. For each fixed \(\varepsilon\), it is polynomial in n, yet the exponent of n depends on \(\varepsilon\).

### 2.3. Runtime and accuracy

Suppose an FPTAS has runtime:

\[
T(n,\varepsilon)=O(n^2/\varepsilon).
\]

If \(\varepsilon\) is reduced from 0.1 to 0.01, the \(1/\varepsilon\) term increases from 10 to 100. Runtime under this bound increases by about 10x, while the allowed relative error decreases by 10x.

This is a controlled trade-off. An FPTAS does not promise constant time when demanding higher accuracy; it promises that the growth is described by a polynomial in \(1/\varepsilon\).

## 3. Distinguishing FPTAS and PTAS

### 3.1. PTAS

A PTAS (Polynomial-Time Approximation Scheme) has runtime polynomial in input size when \(\varepsilon\) is treated as a fixed constant.

The time bound may have the form:

\[
T(n,\varepsilon)=n^{g(1/\varepsilon)}
\]

or:

\[
T(n,\varepsilon)=2^{1/\varepsilon}n^3.
\]

For a fixed value of \(\varepsilon\), both are polynomial in n. However, when \(\varepsilon\) becomes an input and very small values are requested, runtime can grow faster than any fixed polynomial in \(1/\varepsilon\).

### 3.2. FPTAS is stronger

FPTAS requires the existence of a joint polynomial in both quantities:

\[
T(n,\varepsilon)=poly(n,1/\varepsilon).
\]

Examples:

| Time bound | PTAS? | FPTAS? |
|---|---|---|
| \(n^3/\varepsilon^2\) | Yes | Yes |
| \(n^{1/\varepsilon}\) | Yes, for fixed \(\varepsilon\) | Not under this bound |
| \(2^{1/\varepsilon}n^2\) | Yes, for fixed \(\varepsilon\) | Not under this bound |
| \(n^4+\frac{n^2}{\varepsilon^3}\) | Yes | Yes |

The table examines the properties of the stated time bounds. An algorithm might have another, better analysis; looking at a single implementation or a loose bound is insufficient to conclude that the problem has no FPTAS.

### 3.3. Reading exponents properly

If runtime is \(n^{2+1/\varepsilon}\), then when \(\varepsilon\) is fixed, the exponent is a constant. Yet the exponent changes with the accuracy requirement, so this is not a fixed polynomial in the pair \((n,1/\varepsilon)\).

If runtime is \(n^2(1/\varepsilon)^3\), the exponents of n and \(1/\varepsilon\) are both fixed. This is a form suitable for an FPTAS.

## 4. Input size and number encoding

### 4.1. Numerical value is not representation length

A positive integer W encoded in binary requires approximately:

\[
\lfloor\log_2 W\rfloor+1
\]

bits.

Examples:

- The number 1,000 requires about 10 bits.
- The number 1,000,000 requires about 20 bits.
- The number \(2^{100}\) requires only 101 bits.

The value \(2^{100}\) is huge, yet its representation remains short.

Therefore, an algorithm running in \(O(nW)\) can be very slow even when input length increases by only a few bits.

### 4.2. Pseudo-polynomial algorithms

An algorithm is called pseudo-polynomial if its runtime is polynomial in the numerical values of the data, though not necessarily polynomial in their encoding length.

For example:

\[
O(nW)
\]

is polynomial in n and W. However, if W is encoded in \(\log W\) bits, then W can grow exponentially in the encoding length.

Hence:

\[
O(nW)
\]

is not automatically polynomial time in the input size.

### 4.3. Why must FPTAS handle this issue?

An FPTAS needs to avoid letting state space size depend directly on a numerical value that could be huge.

A common technique is:

1. Identify the numerical quantity causing an overly large state table.
2. Choose a rounding step depending on \(\varepsilon\).
3. Replace original values with scaled integer values.
4. Prove total rounding error is controlled.
5. Prove the number of states after scaling is only polynomial in n and \(1/\varepsilon\).

FPTAS trades a controlled amount of error to shrink the computational space.

## 5. Framework for designing an FPTAS via scaling

A common design pattern consists of the following steps.

### 5.1. Choose the quantity to scale

In the knapsack problem, dynamic programming by weight has a state count depending on capacity W. Instead, we can perform dynamic programming by profit.

However, total profit can still be huge. Therefore, we need to round profits before building the table.

### 5.2. Choose the rounding step

Let K be the size of one rounding unit. For each profit \(p_i\), define:

\[
\widehat p_i=\left\lfloor\frac{p_i}{K}\right\rfloor.
\]

The new value is an integer less than or equal to the profit divided by K.

The deviation of each element is less than K:

\[
0\le p_i-K\widehat p_i<K.
\]

### 5.3. Bound the number of states

If each rounded value does not exceed a bound polynomial in n and \(1/\varepsilon\), their sum is also bounded by a polynomial.

Then dynamic programming over total scaled profit can run in FPTAS time.

### 5.4. Control total error

If a solution contains at most n elements and each element loses less than K due to rounding, total deviation is less than nK.

We choose K such that:

\[
nK\le\varepsilon OPT
\]

or is bounded by a quantity not exceeding \(\varepsilon OPT\).

This is the most important step: shrinking the state space is not enough; one must prove total error remains within the allowed budget.

## 6. Complete example: FPTAS for the 0/1 knapsack problem

### 6.1. Problem model

There are n items. Item i has:

- Weight \(w_i>0\).
- Profit \(p_i\ge0\).

The knapsack has capacity W. Each item can only be chosen or not chosen.

Objective:

\[
\max \sum_{i=1}^{n}p_ix_i
\]

subject to constraints:

\[
\sum_{i=1}^{n}w_ix_i\le W,
\qquad
x_i\in\{0,1\}.
\]

Let:

\[
OPT=\max\left\{
\sum_i p_ix_i:
\sum_i w_ix_i\le W,\ x_i\in\{0,1\}
\right\}.
\]

We assume weights, profits, and capacity are non-negative integers encoded in binary.

### 6.2. Preprocessing

Discard every item with:

\[
w_i>W
\]

because it cannot appear in any feasible solution.

Items with profit 0 can be dropped if the goal is solely to maximize profit and there is no side requirement forcing them to be chosen.

After preprocessing, let n be the number of remaining items. Set:

\[
p_{\max}=\max_i p_i.
\]

If no item with positive profit remains, the empty solution with profit 0 is optimal; the algorithm returns this solution immediately.

In the remainder, assume \(p_{\max}>0\).

### 6.3. Choosing the rounding factor

Given \(0<\varepsilon<1\). Set:

\[
\boxed{
K=\frac{\varepsilon p_{\max}}{n}.
}
\]

For each item, define the scaled profit:

\[
\boxed{
\widehat p_i=
\left\lfloor\frac{p_i}{K}\right\rfloor
=
\left\lfloor
\frac{n p_i}{\varepsilon p_{\max}}
\right\rfloor.
}
\]

The \(\widehat p_i\) are non-negative integers.

Since \(p_i\le p_{\max}\):

\[
\widehat p_i
\le
\frac{p_i}{K}
\le
\frac{p_{\max}}{\varepsilon p_{\max}/n}
=
\frac{n}{\varepsilon}.
\]

Therefore:

\[
\sum_i\widehat p_i
\le
\frac{n^2}{\varepsilon}.
\]

Total scaled profit is bounded by a polynomial in n and \(1/\varepsilon\), regardless of how large the original profits are.

### 6.4. Dynamic programming over scaled profits

Define:

\[
DP[j]
=
\text{minimum weight to achieve total scaled profit equal to }j.
\]

Initialization:

\[
DP[0]=0,
\qquad
DP[j]=+\infty\quad(j>0).
\]

For each item i, update in descending order of j:

\[
DP[j+\widehat p_i]
=
\min\left(
DP[j+\widehat p_i],
DP[j]+w_i
\right).
\]

Descending updates ensure each item is used at most once.

After processing all items, pick the largest value j satisfying:

\[
DP[j]\le W.
\]

Backtrack the choices that produced j to obtain the item set S.

This is the feasible solution with the largest total scaled profit.

### 6.5. Pseudocode

~~~text
FPTAS-Knapsack(items, W, epsilon):
    bỏ các vật phẩm có weight > W
    bỏ các vật phẩm có profit = 0

    nếu không còn vật phẩm:
        trả về tập rỗng

    n = số vật phẩm còn lại
    p_max = lợi nhuận lớn nhất
    K = epsilon * p_max / n

    với mỗi vật phẩm i:
        scaled_profit[i] = floor(profit[i] / K)

    S = tổng scaled_profit[i]
    DP[0..S] = infinity
    DP[0] = 0

    với mỗi vật phẩm i:
        với j từ S xuống scaled_profit[i]:
            DP[j] = min(
                DP[j],
                DP[j - scaled_profit[i]] + weight[i]
            )

    j_star = j lớn nhất sao cho DP[j] <= W
    truy vết tập vật phẩm đạt j_star
    trả về tập đó
~~~

In implementation, sufficient backtracking information must be stored to recover the item set. A 2D table or predecessor structure can be used; both remain polynomial in size in n and \(1/\varepsilon\).

## 7. Proof of the approximation guarantee

We prove that the solution S produced by the algorithm has profit at least \((1-\varepsilon)OPT\).

### 7.1. Deviation of a single item

From the definition of floor rounding:

\[
\widehat p_i
=
\left\lfloor\frac{p_i}{K}\right\rfloor.
\]

It follows that:

\[
K\widehat p_i\le p_i
<
K\widehat p_i+K.
\]

Or:

\[
0\le p_i-K\widehat p_i<K.
\]

Each item loses less than K profit units when moving to the scaled scale.

### 7.2. Deviation of the optimal solution

Let \(S^*\) be an optimal set of items. This set contains at most n items.

Summing the inequality over items in \(S^*\):

\[
\sum_{i\in S^*}p_i
<
K\sum_{i\in S^*}\widehat p_i+nK.
\]

Since total profit of \(S^*\) equals OPT:

\[
OPT
<
K\widehat P(S^*)+nK,
\]

where:

\[
\widehat P(S^*)=\sum_{i\in S^*}\widehat p_i.
\]

Therefore:

\[
K\widehat P(S^*)>OPT-nK.
\]

### 7.3. The algorithm is optimal on the rounded scale

The algorithm chooses the feasible set S with the largest total scaled profit. Since \(S^*\) is also feasible:

\[
\widehat P(S)\ge\widehat P(S^*).
\]

On the other hand, for every item:

\[
p_i\ge K\widehat p_i.
\]

Therefore:

\[
P(S)
=
\sum_{i\in S}p_i
\ge
K\widehat P(S).
\]

Combining the inequalities:

\[
P(S)
\ge
K\widehat P(S)
\ge
K\widehat P(S^*)
>
OPT-nK.
\]

### 7.4. Substituting the chosen value of K

By choice:

\[
K=\frac{\varepsilon p_{\max}}{n}.
\]

It follows that:

\[
nK=\varepsilon p_{\max}.
\]

An item with profit \(p_{\max}\) after preprocessing is feasible on its own, so an optimal solution has profit at least equal to that item's profit:

\[
p_{\max}\le OPT.
\]

Hence:

\[
nK=\varepsilon p_{\max}
\le\varepsilon OPT.
\]

Substituting into the deviation upper bound:

\[
P(S)>OPT-\varepsilon OPT.
\]

Therefore:

\[
\boxed{
P(S)\ge(1-\varepsilon)OPT.
}
\]

The algorithm returns a feasible solution and achieves at least \(1-\varepsilon\) of the optimal value. This is the required approximation guarantee for the maximization problem.

## 8. Runtime analysis

### 8.1. Number of states

We have proved:

\[
\sum_i\widehat p_i\le\frac{n^2}{\varepsilon}.
\]

Let:

\[
P'=\sum_i\widehat p_i.
\]

The dynamic programming table has at most \(P'+1\) states.

### 8.2. Update cost

For each item, the algorithm iterates through at most \(P'+1\) states.

There are n items, so the number of updates is:

\[
O(nP').
\]

Substituting the bound on \(P'\):

\[
O\left(n\cdot\frac{n^2}{\varepsilon}\right)
=
\boxed{O(n^3/\varepsilon)}.
\]

This is the count of basic arithmetic operations in the standard analysis model.

### 8.3. Memory

If storing only a 1D DP array:

\[
O(P')=O(n^2/\varepsilon)
\]

values.

If solution reconstruction is needed, a decision table or predecessor info can be stored. Simple storage using a per-item table can use:

\[
O(nP')=O(n^3/\varepsilon)
\]

memory cells. Still polynomial in n and \(1/\varepsilon\).

Backtracking memory can be optimized via divide-and-conquer or checkpoints, though that does not change the nature of the FPTAS guarantee.

## 9. Analysis by input bit length

The bound \(O(n^3/\varepsilon)\) shows the number of states does not depend directly on capacity W or maximum profit \(p_{\max}\). Yet to conclude FPTAS, we must also consider arithmetic costs.

### 9.1. Encoding length

Suppose the input contains weights, profits, and capacity in binary form. Let L be the total number of bits of the numbers and input structure.

A number such as \(p_{\max}=2^{1000}\) needs only about 1001 bits to represent. One must not allocate a table of size proportional to \(2^{1000}\).

In the scaled algorithm, new profits are bounded by \(n/\varepsilon\). The DP table therefore has size polynomial in n and \(1/\varepsilon\).

### 9.2. Computing factor K

We do not necessarily need to represent K as a floating-point number. If \(\varepsilon=a/b\) is a positive rational number, one can compute:

\[
\widehat p_i
=
\left\lfloor
\frac{n b p_i}{a p_{\max}}
\right\rfloor
\]

using integer arithmetic and integer division.

Intermediate numbers have bit length polynomial in L and the representation length of \(\varepsilon\). Using exact integer arithmetic avoids deviations caused by floating-point rounding at floor boundaries.

### 9.3. Conclusion on bit complexity

The number of DP operations is \(O(n^3/\varepsilon)\). Each operation on weights or intermediate numbers uses a number of bits polynomial in the input.

Therefore, runtime in the bit model is polynomial in:

\[
L,\quad n,\quad 1/\varepsilon.
\]

This is what makes the algorithm an FPTAS. If one only proves polynomiality in state count while omitting bit length of arithmetic operations, the analysis may be incomplete.

## 10. Why is a pseudo-polynomial exact algorithm not yet an FPTAS?

An exact dynamic programming algorithm for knapsack can use a capacity-indexed table:

\[
O(nW).
\]

If W is very large, the table may be impossible to store or update in practice. Although the formula is linear in W, W can be exponential in the number of bits needed to represent W.

For example, if:

\[
W=2^{100},
\]

encoding W takes only about 101 bits, yet the table has \(2^{100}\) capacity levels.

FPTAS rounds profits and switches to a table of size \(O(n^2/\varepsilon)\). This table depends on item count and approximation requirement, not directly on the magnitudes of the initial profits.

The difference is:

| Algorithm | State size | Property |
|---|---|---|
| DP by capacity | Depends on W | Pseudo-polynomial |
| DP by original profit | Depends on total profit | Pseudo-polynomial |
| DP by rounded profit | \(O(n^2/\varepsilon)\) | Polynomial in n and \(1/\varepsilon\) |

## 11. Numerical example of choosing ε

Suppose there are n = 100 items, and maximum profit is 10,000.

### 11.1. Choosing \(\varepsilon=0.1\)

\[
K=\frac{0.1\cdot10\,000}{100}=10.
\]

Each profit is divided by 10 and floored.

Each item loses less than 10 profit units due to rounding. With at most 100 items, total loss is less than:

\[
100\cdot10=1000.
\]

Since \(p_{\max}\le OPT\), we have:

\[
1000=0.1p_{\max}\le0.1OPT.
\]

The algorithm achieves at least 90% of OPT.

Total scaled profit does not exceed:

\[
100\cdot\frac{100}{0.1}=100\,000.
\]

### 11.2. Choosing \(\varepsilon=0.01\)

\[
K=\frac{0.01\cdot10\,000}{100}=1.
\]

Smaller rounding steps reduce total error below:

\[
100\cdot1=100
\le0.01OPT.
\]

The algorithm achieves at least 99% of OPT.

However, the state count bound increases from \(n^2/0.1\) to \(n^2/0.01\), a 10x increase. This is the direct trade-off between accuracy and computational cost.

## 12. Choosing parameter ε in practice

### 12.1. From quality requirements

If profit is required to achieve at least 95% of the optimum, choose:

\[
\varepsilon=0.05.
\]

If cost must not exceed 1.02 times the optimum in a minimization problem, choose the corresponding parameter under the guarantee:

\[
A_\varepsilon\le(1+\varepsilon)OPT
\]

with \(\varepsilon=0.02\).

### 12.2. From time budget

If the time bound is:

\[
T(n,\varepsilon)=O(n^3/\varepsilon),
\]

then reducing \(\varepsilon\) by 10x can increase the \(\varepsilon\)-dependent component by 10x.

A practical selection procedure:

1. Determine maximum allowed time.
2. Estimate n and the cost of one DP update.
3. Compute the number of states for candidate \(\varepsilon\) values.
4. Pick the smallest \(\varepsilon\) that still fits within budget.
5. Measure empirically and verify solution quality on representative data.

Asymptotic bounds provide guidance, though practical constants and memory must also be measured.

### 12.3. Do not mechanically set ε too small

When \(\varepsilon\) is very small:

- State count grows.
- Memory grows.
- Update time grows.
- Arithmetic operations may process larger intermediate numbers.
- Quality improvement may be negligible compared to added cost.

If an exact solution is required, an exact algorithm may be more suitable, depending on problem structure and input size.

## 13. FPTAS and limits from computational hardness

### 13.1. Why does not every problem have an FPTAS?

An FPTAS is a strong result. For some NP-hard problems, a PTAS may exist yet no FPTAS exists unless \(P=NP\), depending on problem conditions.

A common reason is that integer objective values may be bounded by a polynomial in input size for strongly NP-hard problem classes. If an FPTAS existed, we could pick \(\varepsilon\) small enough to force the approximate solution to achieve the exact optimal value.

### 13.2. Integer gap argument

Suppose the optimal value is an integer and bounded above by a polynomial Q(n). For a maximization problem, if the algorithm guarantees:

\[
A_\varepsilon\ge(1-\varepsilon)OPT,
\]

choose:

\[
\varepsilon<\frac{1}{2Q(n)}.
\]

Then:

\[
A_\varepsilon>OPT-\frac12.
\]

Since A has an integer value and cannot exceed OPT, it must equal OPT. An FPTAS runs in polynomial time in \(1/\varepsilon\), and here \(1/\varepsilon\) is polynomial in n. We would have a polynomial-time algorithm solving an NP-hard problem exactly.

Therefore, in problems satisfying assumptions on integer values, objective bounds, and gaps, an FPTAS would imply \(P=NP\).

For minimization problems with integer values, a similar argument applies: pick \(\varepsilon\) so that \(\varepsilon OPT<1\). When:

\[
A_\varepsilon\le(1+\varepsilon)OPT<OPT+1,
\]

and A is an integer at least OPT, we are forced to have A = OPT.

### 13.3. Implications for algorithm design

If a problem is known to be strongly NP-hard, check theoretical results before searching for an FPTAS. More suitable goals may be:

- PTAS.
- Fixed-factor approximation algorithm.
- Parameterized algorithm.
- Empirically evaluated heuristic algorithm.
- FPTAS for a special case or restricted input class.

One should not assert "no FPTAS exists" solely because a problem is NP-hard. Conclusions must rely on an appropriate non-existence theorem and its assumptions.

## 14. Common techniques for building an FPTAS

### 14.1. Rounding down

Rounding down ensures scaled values do not exceed original values. For maximization problems, this is convenient because we can prove total lost profit is bounded.

### 14.2. Rounding up

In minimization problems, costs can be rounded up to avoid underestimating a plan's cost. One must prove total added cost is bounded by \(\varepsilon OPT\) or an allowed additive error.

### 14.3. Grouping values

Values of similar scale can be grouped into the same interval, using a representative for each group and solving the problem on the smaller representative set.

One must control the number of groups and the error from substituting representatives.

### 14.4. State pruning

In some dynamic programs, many states are nearly equivalent. Dominated states can be discarded or a sparser representative set retained.

For example, if two states have the same resource usage but one has profit no larger than the other, the inferior state can be pruned.

### 14.5. Exponential bucketing

Another technique groups values into intervals:

\[
[(1+\delta)^j,(1+\delta)^{j+1}).
\]

The number of intervals can be controlled by the \(\log\) of the ratio between largest and smallest values. One must choose \(\delta\) so that error accumulation across decisions still does not exceed \(\varepsilon\).

Not every scaling technique automatically produces an FPTAS. Both state count and total error must be proved.

## 15. Checking whether an algorithm is truly an FPTAS

When reading or designing an algorithm, ask:

| Question | What to verify |
|---|---|
| What is the quality guarantee? | State the inequality in terms of OPT and ε |
| What domain does ε belong to? | Usually \(0<\varepsilon<1\) |
| How is input size measured? | By encoding bit length |
| Is runtime polynomial in n? | Fixed exponent |
| Is runtime polynomial in \(1/\varepsilon\)? | No \(1/\varepsilon\) in the exponent of n |
| What quantity do DP states depend on? | Avoid direct dependence on large unscaled numbers |
| Are arithmetic bit lengths controlled? | Do not ignore big-number arithmetic costs |
| How much rounding error accumulates? | Prove it does not exceed the budget |
| Is memory polynomial? | Count states and backtracking data |
| Are there boundary cases? | OPT equals 0, no feasible items, ε near 1 |

If runtime is only polynomial in n when ε is fixed, it may be a PTAS. If runtime depends polynomially on W or original total profit, it may only be pseudo-polynomial. All conditions are required to conclude FPTAS.

## 16. Common mistakes

- **Calling every PTAS an FPTAS.** FPTAS requires polynomial time in both input size and \(1/\varepsilon\).
- **Letting the exponent depend on ε.** A bound \(n^{1/\varepsilon}\) is not jointly polynomial in both parameters.
- **Confusing numerical value with encoding length.** A large number may require only a few bits.
- **Treating a pseudo-polynomial algorithm as polynomial in input.** Runtime \(O(nW)\) can be exponential in the bit count of W.
- **Scaling without proving error.** A smaller table does not guarantee the solution remains near-optimal.
- **Bounding per-item error while forgetting item count.** Small errors per item can accumulate into large total error.
- **Ignoring the \(p_{\max}=0\) case.** Handle it separately before dividing by \(p_{\max}\).
- **Failing to discard infeasible items.** An item heavier than capacity cannot serve as the \(p_{\max}\) benchmark.
- **Using uncontrolled floating-point for floor.** Floating-point rounding errors can alter scaled values at boundaries.
- **Counting only operations while ignoring bit count.** Operand lengths and arithmetic operations must be accounted for.
- **Setting ε too small without accounting for memory.** An FPTAS may be polynomial yet still exceed resource budgets.
- **Deducing no FPTAS exists merely because the problem is NP-hard.** Stronger conditions and an appropriate theorem are needed.
- **Treating an approximation guarantee as a practical runtime guarantee.** Theoretical bounds must be checked against constants and real data.

## 17. Self-check exercises

### Exercise 1: Identifying FPTAS

An algorithm has runtime \(O(n^2/\varepsilon^3)\). Is this bound consistent with an FPTAS?

**Solution.** Yes. It is polynomial in n and \(1/\varepsilon\), with fixed exponents.

### Exercise 2: PTAS but not FPTAS

An algorithm has runtime \(O(n^{1/\varepsilon})\). For fixed ε, is it polynomial in n? Is it an FPTAS?

**Solution.** For fixed ε, the exponent \(1/\varepsilon\) is constant so runtime is polynomial in n. However, the exponent depends on ε, so this bound is not jointly polynomial in n and \(1/\varepsilon\). This is a form encountered in PTAS.

### Exercise 3: Numerical value and bit count

About how many bits are needed to binary-encode capacity W equal to \(2^{80}\)? Why is \(O(nW)\) DP not polynomial in encoding length?

**Solution.** \(2^{80}\) needs 81 bits. However, DP needs a state count proportional to \(2^{80}\), which is exponential in 81 bits, so it is only pseudo-polynomial.

### Exercise 4: Rounding step

With \(n=50\), \(p_{\max}=500\), \(\varepsilon=0.1\), what is K?

**Solution.**

\[
K=\frac{0.1\cdot500}{50}=1.
\]

Each profit is divided by 1 and floored.

### Exercise 5: Upper bound on total states

With n = 50 and ε = 0.1, what upper bound limits total scaled profit?

**Solution.**

\[
\sum_i\widehat p_i
\le\frac{n^2}{\varepsilon}
=
\frac{2500}{0.1}
=25\,000.
\]

### Exercise 6: Profit guarantee

An FPTAS for a maximization problem has ε = 0.05. What minimum percentage of OPT is guaranteed for profit?

**Solution.**

\[
(1-\varepsilon)OPT=0.95OPT.
\]

The algorithm achieves at least 95% of OPT.

### Exercise 7: Cumulative error

Each item has rounding deviation less than K. A solution has at most n items. Total deviation is less than what?

**Solution.** Total deviation is less than nK.

### Exercise 8: Why is \(p_{\max}\le OPT\)?

**Solution.** The maximum-profit item after filtering is individually feasible because its weight does not exceed W. An optimal solution can choose that item alone, so OPT is at least that item's profit.

### Exercise 9: Converting the error bound

With \(K=\varepsilon p_{\max}/n\) and \(p_{\max}\le OPT\), prove \(nK\le\varepsilon OPT\).

**Solution.**

\[
nK
=
n\frac{\varepsilon p_{\max}}{n}
=
\varepsilon p_{\max}
\le\varepsilon OPT.
\]

### Exercise 10: Effect of ε

If ε is reduced from 0.2 to 0.02 in the bound \(O(n^3/\varepsilon)\), how does the ε-dependent component change?

**Solution.** \(1/\varepsilon\) increases from 5 to 50, a 10x increase. The runtime bound under the formula increases 10x, while allowed error decreases 10x.

### Exercise 11: Checking a conclusion

An algorithm runs in \(O(nW)\) and gives an exact solution. Can it be called an FPTAS?

**Solution.** Not from that information alone. This is a pseudo-polynomial algorithm in W. An FPTAS requires runtime polynomial in encoding size and \(1/\varepsilon\), as well as a quality-controlling parameter ε.

## 18. Conclusion

FPTAS is an approximation scheme with runtime polynomial in both input encoding size and \(1/\varepsilon\). This is stronger than PTAS, which only requires polynomial time in input size when ε is held fixed. It also differs from pseudo-polynomial algorithms, which can depend directly on large numerical values like capacity or total profit.

In the 0/1 knapsack example, we round profits by:

\[
K=\frac{\varepsilon p_{\max}}{n}.
\]

Total scaled profit does not exceed \(n^2/\varepsilon\), so dynamic programming runs in \(O(n^3/\varepsilon)\) updates. Rounding deviation across at most n items is less than nK, and since \(p_{\max}\le OPT\), total deviation does not exceed \(\varepsilon OPT\). Thus the solution achieves at least:

\[
\boxed{(1-\varepsilon)OPT.}
\]

An FPTAS proof must complete both parts: proving approximation quality and proving runtime polynomiality in both parameters. One must account for data bit counts, state counts, arithmetic operations, and backtracking memory. When choosing ε, balance solution quality against the system's time and memory budgets.
