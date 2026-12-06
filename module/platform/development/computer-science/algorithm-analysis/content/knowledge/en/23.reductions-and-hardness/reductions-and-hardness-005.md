# Distinguishing polynomial, pseudo-polynomial, and exponential algorithms

When evaluating the complexity of an algorithm, we must measure time in terms of the **representation length of the input**, not merely in terms of the numerical values contained in the input. This distinction is especially important for problems with large integers such as knapsack, subset sum, scheduling, or partitioning.

An algorithm with running time \(O(nW)\), where \(n\) is the number of items and \(W\) is the knapsack capacity, is commonly called **pseudo-polynomial**. It is polynomial in the numerical value \(W\), yet if \(W\) is encoded in binary then the input requires only \(\Theta(\log W)\) bits to represent \(W\). Therefore \(O(nW)\) can grow exponentially in the representation length of the capacity.

Conversely, an algorithm with running time \(O(L^c)\), where \(L\) is the total number of bits of the input and \(c\) is a constant, is a polynomial-time algorithm in the input size. A brute-force algorithm \(O(2^n)\) is typically exponential in the number of elements \(n\), and since \(n\) is also bounded by the input length, it is an exponential-time algorithm in the input size under standard encoding models.

This lesson distinguishes the three types of running time, explains the effect of binary and unary encodings, analyzes dynamic programming for knapsack and subset sum, compares them with brute force and meet-in-the-middle, and relates them to weak/strong hardness and approximation algorithms. The goal is to read a running-time expression accurately and determine which quantity it is polynomial in.

This lesson belongs to the chapter **Reductions and Hardness** of the module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module studies correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. When classifying algorithms, one must state clearly the computational model, input encoding length, numerical parameters, and type of guarantee considered. There are no additional notes for this lesson.

## 1. Input length is the standard measure

Suppose the input contains \(n\) integers:

\[
a_1,a_2,\ldots,a_n.
\]

If the numbers are encoded in binary, the number of bits required to represent a non-negative number \(a_i\) is:

\[
\Theta(\log(a_i+1)).
\]

Ignoring delimiters and certain encoding details, the total input length has the form:

\[
L=\Theta\left(
n+\sum_{i=1}^{n}\log(a_i+1)
\right).
\]

Hence, \(L\) depends on the count of numbers and the bit count of each number, rather than being proportional to their arithmetic sum.

### 1.1. A large number can have a short representation

For example:

\[
W=1\,000\,000\,000.
\]

This value is nearly one billion, yet its binary representation needs only about 30 bits. An algorithm executing \(W\) steps cannot be called polynomial in the number of bits of \(W\), because the step count is nearly one billion while the representation length is only about 30.

Similarly, the number:

\[
W=2^b
\]

has a binary representation with \(b+1\) bits, yet a loop running \(W\) times performs \(2^b\) steps. That time is exponential in \(b\).

### 1.2. Binary encoding and unary encoding

There are two ways to represent a positive integer \(W\):

- **Binary:** uses \(\Theta(\log W)\) bits.
- **Unary:** uses \(W\) symbols, i.e., \(\Theta(W)\) bits.

Example with \(W=8\):

~~~text
Binary: 1000
Unary:  11111111
~~~

An algorithm with running time \(O(nW)\):

- Can be pseudo-polynomial when \(W\) is binary-encoded.
- Becomes polynomial in the input length if \(W\) is unary-encoded, because the encoding length is already at least proportional to \(W\).

This is why pseudo-polynomial time is often described as polynomial in the numerical values of the integer parameters, rather than polynomial in the number of bits used to encode them.

### 1.3. Why must parameters be stated explicitly?

Suppose two algorithms have running times:

\[
T_1(n,W)=O(nW)
\]

and:

\[
T_2(n,W)=O(n^3).
\]

One cannot conclude the first algorithm is polynomial merely because the expression \(nW\) has two variables and each variable appears with a fixed exponent. If \(W\) can be exponential in the representation length, the first algorithm is not polynomial in the binary input size.

To classify properly, one must substitute numerical parameters with their relationships to the encoding length.

## 2. Polynomial-time algorithms

An algorithm has polynomial time in the input length \(L\) if there exists a constant \(c\) such that:

\[
T(L)=O(L^c).
\]

Familiar examples:

\[
O(L),\quad O(L\log L),\quad O(L^2),\quad O(L^3),\quad O(L^{10}).
\]

All exponents must be constants independent of the input.

### 2.1. Polynomial in element count is not necessarily polynomial in the input

If each element is an integer that can be very large, an \(O(n^2)\) algorithm counting unit arithmetic operations may not fully capture the bit cost.

In the bit model, adding two \(b\)-bit numbers usually requires \(O(b)\) bit operations; multiplying large numbers has a cost depending on the multiplication algorithm. Therefore one must distinguish:

- The number of arithmetic operations on integers.
- The bit cost to execute those operations.
- The representation length of intermediate data.

In word-RAM, an operation on a \(w\)-bit word can be counted as \(O(1)\), but the numbers must fit within the allowed number of words. When numbers exceed one word, one must count the number of words or the bit cost.

### 2.2. Polynomial in multiple parameters

An algorithm with running time:

\[
O(n^2W^3)
\]

is polynomial in \(n\) and the numerical value \(W\). However, if \(W\) is binary-encoded, this can still be pseudo-polynomial time.

To call an algorithm polynomial in the input, one must prove:

\[
n^2W^3\le L^c
\]

for a constant \(c\) over all valid inputs of the model. Without such a relation, one cannot conclude polynomial time.

### 2.3. Examples of polynomial-time algorithms

Finding the maximum element among \(n\) integers requires \(n-1\) comparisons:

\[
T(n)=O(n).
\]

If comparing two numbers of length at most \(b\) bits takes \(O(b)\) bit operations, the total bit cost can be \(O(nb)\). With \(L=\Omega(nb)\) in the case of representations of comparable length, this remains polynomial time in \(L\).

Sorting with merge sort requires \(O(n\log n)\) comparisons and element moves in a fixed-cost element model. If keys have variable length, comparison cost must also be accounted for in terms of bit count.

## 3. Pseudo-polynomial algorithms

A pseudo-polynomial algorithm has running time polynomial in the number of elements and the **numerical values** of integer parameters, though not necessarily polynomial in the number of bits used to encode those parameters.

A typical form:

\[
T(n,W)=O(nW^c)
\]

with constant \(c\), where \(W\) is a binary-encoded integer value.

The word “pseudo” does not mean the algorithm is wrong or useless. It merely emphasizes that polynomiality is measured with respect to a numerical quantity, not the standard representation length.

### 3.1. Why can pseudo-polynomial time be exponential?

If \(W\) is encoded using \(b\) bits, then:

\[
W<2^b.
\]

An \(O(nW)\) algorithm may need:

\[
O(n2^b)
\]

steps when \(W\) is near \(2^b\). This is exponential in \(b\), even though the original expression is linear in \(W\).

### 3.2. When does pseudo-polynomial become polynomial?

If there is a bound:

\[
W\le L^d
\]

for a constant \(d\), then:

\[
O(nW^c)=O(nL^{dc})
\]

is polynomial in \(L\), provided \(n\le L\).

This commonly happens when numerical values are bounded by a polynomial in the number of elements. Then the pseudo-polynomial algorithm is also polynomial on that restricted class of inputs.

### 3.3. Pseudo-polynomial is not a single function type

An algorithm may depend on multiple numerical quantities:

\[
T(n,W,V)=O(nWV).
\]

It is pseudo-polynomial if the running time is polynomial in the numerical values \(W,V\) and the number of elements, yet is not guaranteed polynomial in the bit lengths of \(W,V\).

There are also algorithms depending on the sum of values:

\[
\Sigma=\sum_{i=1}^{n}a_i.
\]

Running time \(O(n\Sigma)\) is pseudo-polynomial in the input values if \(\Sigma\) can be exponential in the encoding length.

## 4. Exponential-time algorithms

An algorithm has exponential running time in a parameter \(n\) if the time grows as:

\[
T(n)=2^{\Theta(n)}
\]

or more generally:

\[
T(n)=c^n
\]

with constant \(c>1\).

Examples:

- \(2^n\).
- \(3^n\).
- \(1.5^n\).
- \(2^{n/2}\).

These algorithms typically arise when iterating over all subsets, all assignments, or all orderings of \(n\) objects.

### 4.1. Brute force over subsets

A set of \(n\) elements has \(2^n\) subsets. If checking each subset takes polynomial cost, total time is usually:

\[
O(2^n\operatorname{poly}(L)).
\]

This is an exponential-time algorithm in the number of elements.

### 4.2. Exponential in the input length

If \(n\le L\), a \(2^n\) algorithm is exponential in \(L\) in the worst case. However, in numerical problems, one must check which parameter sits in the exponent.

For example:

\[
2^{\log W}=W.
\]

This expression is exponential in \(\log W\), yet only linear in the value \(W\). If \(\log W\) is the binary encoding length, then \(W\) is exponential in the input length. An expression may be called exponential in one parameter and pseudo-polynomial under another way of measuring.

### 4.3. Not every slow algorithm is exponential

Growth classes to distinguish:

| Time form | Typical classification in \(n\) |
|---|---|
| \(O(n^2)\) | Polynomial |
| \(O(n^5)\) | Polynomial |
| \(O(n^{\log n})\) | Superpolynomial, not fixed exponential \(c^n\) |
| \(O(2^{\sqrt n})\) | Subexponential in \(n\), yet superpolynomial |
| \(O(2^n)\) | Exponential |
| \(O(n!)\) | Superexponential |

One should not lump all non-polynomial times into a single “exponential” group. There are intermediate levels such as \(n^{\log n}\) or \(2^{\sqrt n}\).

## 5. Comparison table of the three types

| Algorithm type | Polynomial in which quantity? | Example | Can be exponential in bit length? |
|---|---|---|---|
| Polynomial | Input encoding length \(L\) | \(O(L^3)\) | No, by definition |
| Pseudo-polynomial | Number of elements and numerical values of parameters | \(O(nW)\) | Yes |
| Exponential | A size parameter appears in the exponent | \(O(2^n)\) | Yes, if the parameter relates linearly to \(L\) |

### 5.1. Same expression, classification depends on encoding

Consider an algorithm running in \(O(nW)\).

- If \(W\) is unary-encoded, the input length contains \(\Theta(W)\) symbols; the algorithm can be polynomial in the input.
- If \(W\) is binary-encoded, the length contains only \(\Theta(\log W)\) bits; the algorithm is pseudo-polynomial and can be exponential in the encoding of \(W\).
- If the problem guarantees \(W\le n^3\), the algorithm is polynomial on that class of inputs.

One should not classify an expression without stating the encoding and parameter bounds.

## 6. Core example: 0/1 knapsack problem

There are \(n\) items. Item \(i\) has:

- Weight \(w_i\), a positive integer.
- Value \(v_i\), a non-negative integer.

The knapsack has capacity \(W\). Each item may be selected at most once. The goal is to choose a subset of items with total weight at most \(W\) and maximum total value.

### 6.1. Dynamic programming by capacity

Let:

\[
DP[i][c]
\]

be the maximum value achievable when considering the first \(i\) items with maximum capacity \(c\).

Base case:

\[
DP[0][c]=0.
\]

For the \(i\)-th item:

\[
DP[i][c]=
\begin{cases}
DP[i-1][c],&w_i>c,\\
\max(DP[i-1][c],DP[i-1][c-w_i]+v_i),&w_i\le c.
\end{cases}
\]

There are \((n+1)(W+1)\) states, each computed in constant time under the unit-cost arithmetic model:

\[
T(n,W)=O(nW).
\]

Space for the full table is:

\[
S(n,W)=O(nW).
\]

### 6.2. Optimizing space to one dimension

We only need row \(i-1\) to compute row \(i\), so we can use a single array:

~~~text
KNAPSACK_01(weights, values, W):
    dp[0..W] = 0

    for i = 1 to n:
        for c = W downto weights[i]:
            dp[c] = max(
                dp[c],
                dp[c - weights[i]] + values[i]
            )

    return dp[W]
~~~

Iterating \(c\) downward ensures each item is used only once. If iterating upward, an item could be used multiple times in the same pass, corresponding to the unbounded knapsack variant.

Complexity:

\[
T(n,W)=O(nW),
\qquad
S(n,W)=O(W).
\]

This algorithm remains pseudo-polynomial when \(W\) is binary-encoded.

### 6.3. Why is \(O(nW)\) not necessarily polynomial?

Suppose the capacity is:

\[
W=2^b-1.
\]

The binary representation length of \(W\) is \(b\) bits. The algorithm has running time:

\[
O(n2^b).
\]

If \(n\) and \(b\) are quantities proportional to the input length, the time can grow exponentially in the number of bits.

This is the classic example of a pseudo-polynomial algorithm: the number of states depends on the numerical value of the capacity, not just the number of bits used to represent it.

### 6.4. When is this algorithm practical?

The \(O(nW)\) dynamic programming can be very effective when:

- \(W\) is moderate.
- \(W\) is bounded by a small polynomial in \(n\).
- Time and memory limits allow storing \(W+1\) states.
- Weights are non-negative integers.

It can become infeasible when \(W\) is very large, even if the number of items \(n\) is small.

## 7. Second example: Subset Sum

Given positive integers:

\[
a_1,a_2,\ldots,a_n
\]

and a target \(T\). Ask whether there is any subset whose sum equals \(T\)?

### 7.1. Dynamic programming

Let:

\[
DP[i][s]=
\begin{cases}
\text{true},&\text{if there is a subset of the first }i\text{ numbers summing to }s,\\
\text{false},&\text{otherwise.}
\end{cases}
\]

Base cases:

\[
DP[0][0]=\text{true},
\qquad
DP[0][s]=\text{false}\quad(s>0).
\]

Recurrence:

\[
DP[i][s]
=
DP[i-1][s]
\lor
\left(s\ge a_i\land DP[i-1][s-a_i]\right).
\]

There are \(O(nT)\) states, so:

\[
T(n,T)=O(nT).
\]

Space can be optimized to \(O(T)\) by updating sums in descending order.

### 7.2. One-dimensional update

~~~text
SUBSET_SUM(A, T):
    reachable[0..T] = false
    reachable[0] = true

    for x in A:
        for s = T downto x:
            reachable[s] =
                reachable[s] OR reachable[s - x]

    return reachable[T]
~~~

Descending iteration ensures each element is used only once. If iterating ascending, the current element could be reused within the same loop.

The algorithm has pseudo-polynomial time \(O(nT)\) and space \(O(T)\).

### 7.3. Binary-encoded target sum

If \(T\) has \(b\) bits, \(T\) can be close to \(2^b\). Then \(O(nT)\) can be exponential in \(b\).

An expression linear in \(T\) does not imply linear in the representation length of \(T\).

## 8. Brute force and meet-in-the-middle

Pseudo-polynomial dynamic programming is not the only option for knapsack or subset sum.

### 8.1. Brute force over all subsets

With \(n\) elements, there are \(2^n\) subsets. We can iterate over each subset, compute the sum, and check the condition.

~~~text
SUBSET_SUM_BRUTE_FORCE(A, T):
    for each subset S of A:
        if sum(S) == T:
            return true

    return false
~~~

The time is typically:

\[
O(2^n\operatorname{poly}(L)),
\]

with space that can be \(O(n)\) if traversing by DFS and not storing all subsets.

This is exponential time in the number of elements.

### 8.2. Meet-in-the-middle

Split the \(n\) elements into two halves, each half having roughly \(n/2\) elements.

1. Generate all subset sums of the first half.
2. Generate all subset sums of the second half.
3. Sort one list of sums.
4. For each sum in the first list, search for the needed complementary sum in the second list.

The number of subsets in each half is roughly:

\[
2^{n/2}.
\]

Typical time and space:

\[
T(n)=O(2^{n/2}\operatorname{poly}(n)),
\qquad
S(n)=O(2^{n/2}).
\]

This is still an exponential algorithm in \(n\), yet faster than \(2^n\) brute force in the exponent.

### 8.3. Comparing the three approaches

| Method | Typical time | Auxiliary space | Classification |
|---|---:|---:|---|
| Brute force | \(O(2^n\operatorname{poly}(L))\) | \(O(n)\) with DFS | Exponential in \(n\) |
| Meet-in-the-middle | \(O(2^{n/2}\operatorname{poly}(n))\) | \(O(2^{n/2})\) | Exponential in \(n\) |
| DP by target \(T\) | \(O(nT)\) | \(O(T)\) | Pseudo-polynomial in \(T\) |

No single method is always best. If \(n\) is small while \(T\) is huge, meet-in-the-middle can outperform DP. If \(T\) is moderate, DP is usually suitable.

## 9. Weak hardness and strong hardness

The existence of pseudo-polynomial algorithms relates to how numerical problems are classified as NP-hard.

### 9.1. Weakly NP-hard

A numerical problem is called weakly NP-hard in common usage if:

- The problem is NP-hard when numbers are binary-encoded.
- There exists a pseudo-polynomial algorithm for the corresponding exact variant.

Typical examples:

- Subset Sum.
- 0/1 Knapsack in an appropriate decision or optimization form.

Dynamic programming \(O(nT)\) or \(O(nW)\) is a pseudo-polynomial algorithm. It does not prove the problem has a polynomial-time algorithm under binary encoding, because \(T,W\) can be exponential in the bit count.

### 9.2. Strongly NP-hard

A problem is strongly NP-hard if hardness persists even when numerical values are bounded by a polynomial in the number of elements, according to the definition and problem version under consideration.

A commonly used interpretation: the problem remains NP-hard when numbers are unary-encoded.

A classic example is 3-Partition. The problem remains strongly NP-hard under its standard arithmetic constraints.

### 9.3. Why does this distinction matter?

If a problem has a pseudo-polynomial algorithm and the numbers are polynomially bounded in \(n\), that algorithm becomes polynomial in the input. Therefore, for strongly NP-hard problems, the existence of a general pseudo-polynomial algorithm would lead to strong consequences such as \(P=NP\) in standard models.

Conversely, a weakly NP-hard problem can have a pseudo-polynomial DP while still having no polynomial-time algorithm under binary encoding if \(P\ne NP\).

### 9.4. Do not over-infer

The terms weakly and strongly NP-hard have technical definitions depending on problem class and encoding. One should not conclude a problem is weakly NP-hard merely because a pseudo-polynomial algorithm was found for a different variant; one must ensure it is the same problem, the same exactness requirement, and the same input domain.

## 10. Polynomial, pseudo-polynomial, and strong/weak: relationships

| Concept | Main question |
|---|---|
| Polynomial-time | Is the time polynomial in the number of bits of the input? |
| Pseudo-polynomial-time | Is the time polynomial in the numerical values of integer parameters? |
| Weakly NP-hard | Is the problem NP-hard yet has a pseudo-polynomial algorithm under standard classification? |
| Strongly NP-hard | Does hardness remain when numerical values are polynomially bounded or unary-encoded under the standard variant? |
| Exponential-time | Does time grow exponentially in the size parameter under consideration? |

### 10.1. An inference diagram

For a numerical problem:

~~~text
Có thuật toán O(n^c * W^d)?
        |
        v
W có bị chặn bởi poly(L)?
        |
   +----+----+
   |         |
  Có       Không
   |         |
   v         v
Polynomial  Pseudo-polynomial
            theo W
                 |
                 v
        Có thể exponential
        theo bit-length log W
~~~

This diagram helps classify algorithms, though it does not replace accurately specifying \(L\), \(n\), \(W\), and input bounds.

## 11. Approximation algorithms and FPTAS

When an NP-hard problem has a pseudo-polynomial algorithm, one can sometimes build an approximation algorithm running in polynomial time in the input size and required precision.

An **FPTAS** (fully polynomial-time approximation scheme) is a family of algorithms taking parameter \(\varepsilon>0\), returning a solution of near-optimal quality under an approximation guarantee, with running time polynomial in the input size and \(1/\varepsilon\).

For a maximization problem, a guarantee typically has the form:

\[
\text{value(solution)}
\ge
(1-\varepsilon)\operatorname{OPT}.
\]

For a minimization problem, a common form is:

\[
\text{value(solution)}
\le
(1+\varepsilon)\operatorname{OPT}.
\]

One must check the specific problem definition and approximation factor.

### 11.1. FPTAS for knapsack

The 0/1 knapsack problem has an FPTAS based on scaling or rounding values to reduce the number of states to consider. Instead of solving exactly with full values, the algorithm constructs a rounded problem such that the resulting solution has quality at least \(1-\varepsilon\) times the optimum.

Points to distinguish:

- Pseudo-polynomial DP gives an exact solution depending on \(W\) or total value.
- FPTAS gives a near-optimal solution, with time polynomial in \(n\) and \(1/\varepsilon\).
- An FPTAS does not prove the exact problem belongs to P.

### 11.2. Approximation is not an exact solution

If an application requires an absolutely optimal solution, an FPTAS cannot replace an exact algorithm. If a small error is acceptable, it can be a more practical choice than pseudo-polynomial DP on very large numbers.

## 12. Distinguishing pseudo-polynomial from parameterized algorithms

In parameterized analysis, the input has size \(L\) and a parameter \(k\). A fixed-parameter tractable (FPT) algorithm has running time:

\[
T(L,k)=f(k)L^c,
\]

where \(c\) is a constant independent of \(k\).

The function \(f(k)\) can be exponential, for example \(2^k\). The algorithm is still FPT because the dependence on input size \(L\) has a fixed exponent.

### 12.1. FPT is not synonymous with pseudo-polynomial

- Pseudo-polynomial depends on the numerical values of integer parameters, such as \(W\).
- FPT depends on a structural parameter \(k\), with time \(f(k)L^c\).
- A numerical parameter can be used as an FPT parameter, yet one must then properly analyze the FPT definition and the relationship between \(k\), the numerical value, and the encoding length.

For example, \(O(2^kL^3)\) is FPT in \(k\). If \(k=\log W\), the expression becomes \(O(WL^3)\), which can be pseudo-polynomial in \(W\). Classification depends on which parameter is chosen and how it is encoded.

### 12.2. XP

An XP algorithm has the form:

\[
T(L,k)=L^{f(k)}.
\]

For each fixed value of \(k\), the time is polynomial in \(L\), yet the exponent depends on \(k\). This is not general FPT form because FPT requires the exponent of \(L\) to be a constant independent of \(k\).

One should not call \(L^k\) FPT merely because \(k\) is small in some experiments.

## 13. How to read a complexity expression

When encountering a running-time expression, follow these steps:

1. Identify the encoding length \(L\).
2. List the element count \(n\) and numerical values \(W,T,V,\Sigma\).
3. Determine whether numbers are binary-encoded or unary-encoded.
4. Rewrite numerical values in terms of bit counts, e.g., \(W<2^{b_W}\).
5. Substitute that relation into the running-time expression.
6. Check whether there exists a constant exponent in \(L\).
7. State whether time is measured in arithmetic operations, word-RAM, or bit-complexity.
8. If the algorithm is approximate, also record the error guarantee.
9. If there is a parameter \(k\), check whether it is of FPT or XP form.
10. Conclude polynomial, pseudo-polynomial, exponential, or superpolynomial in the appropriate parameter.

### 13.1. Classification examples

| Running time | Condition | Remark |
|---|---|---|
| \(O(n^2)\) | \(n\le L\) | Polynomial in \(L\) |
| \(O(nW)\) | \(W\) binary, not polynomially bounded | Pseudo-polynomial; can be exponential in \(\log W\) |
| \(O(nW)\) | \(W\le n^3\) | Polynomial on the restricted input class |
| \(O(n2^n)\) | \(n\) is element count | Exponential in \(n\) |
| \(O(2^{n/2})\) | \(n\) is element count | Exponential, though meet-in-the-middle improves the exponent |
| \(O(2^kL^3)\) | \(k\) is parameter | FPT in \(k\) |
| \(O(L^k)\) | \(k\) is parameter | XP, not necessarily FPT |
| \(O(n^3+W^2)\) | \(W\) binary | Has a pseudo-polynomial component |

## 14. Input encoding can change complexity

A problem can become easier or harder when changing how numbers are represented.

### 14.1. Unary encoding

If a number \(W\) is represented by \(W\) symbols, an \(O(W)\) algorithm is linear in that representation.

However, unary encoding is not a practical representation for large integers because it is very space-consuming. It is useful in theory to distinguish weak and strong hardness.

### 14.2. Binary encoding

Binary encoding represents large numbers more compactly. This is why numerical problems can be NP-hard when numbers are binary-encoded, even though they have pseudo-polynomial algorithms.

### 14.3. Small-value constraints

If the problem guarantees:

\[
W\le n^c
\]

for fixed \(c\), then an \(O(nW)\) algorithm runs in:

\[
O(n^{c+1}),
\]

which is polynomial in \(n\).

Hence, two versions with the same problem name can have different complexities if one version bounds numerical values.

## 15. Space cost of pseudo-polynomial algorithms

Pseudo-polynomial algorithms typically also use memory depending on numerical values.

Example of knapsack DP:

- Two-dimensional table: \(O(nW)\) cells.
- One-dimensional table: \(O(W)\) cells.

If each cell stores a value with \(b_v\) bits, bit memory can be \(O(Wb_v)\), not counting indices and auxiliary structures.

A table with \(W+1\) entries does not mean it only takes \(O(\log W)\) bits. The number of cells is \(W+1\), and each cell needs at least some bits to represent its state.

When \(W\) is binary-encoded, space \(O(W)\) can also be exponential in the representation length of \(W\).

## 16. Pitfalls to avoid

- **Seeing constant exponents and concluding polynomial.** \(O(nW)\) is not polynomial in binary inputs if \(W\) can be exponential in the bit count.
- **Measuring by value instead of encoding length.** Standard time classification uses input representation length.
- **Calling a pseudo-polynomial algorithm a polynomial algorithm.** One must explicitly state numerical parameters and encoding.
- **Assuming pseudo-polynomial is always exponential.** It can be polynomial if numerical values are polynomially bounded or unary-encoded.
- **Grouping all superpolynomial times into exponential.** \(n^{\log n}\) and \(2^{\sqrt n}\) are not \(c^n\) with constant \(c>1\).
- **Confusing \(O(2^{n/2})\) with polynomial.** It is still exponential in \(n\), though faster than \(2^n\).
- **Ignoring bit cost of large numbers.** Integer addition is not always \(O(1)\) in the bit model.
- **Confusing exact DP with FPTAS.** FPTAS returns an approximate solution under a guarantee, not necessarily an absolute optimum.
- **Confusing weakly NP-hard with strongly NP-hard.** The two concepts describe hardness under different encoding constraints and numerical bounds.
- **Deducing a problem is in P from a pseudo-polynomial DP.** This only holds when numerical values are polynomially bounded in the input length.
- **Confusing FPT with XP.** FPT has a fixed exponent on \(L\); XP allows the exponent to depend on the parameter.
- **Ignoring space.** Pseudo-polynomial DP can have an excessively large table even when per-state transition time is simple.
- **Comparing algorithms across different input classes.** An algorithm may be polynomial when \(W\) is small without having that guarantee on general inputs.

## 17. Self-check exercises

1. What is the order of the binary representation length of a positive integer \(W\)?
2. Why might an \(O(nW)\) algorithm not be polynomial in the input size?
3. Distinguish binary encoding and unary encoding.
4. When does an \(O(nW)\) algorithm become polynomial in \(n\)?
5. What class does an \(O(2^n)\) algorithm belong to if \(n\) is the number of input elements?
6. Is \(O(n^{\log n})\) polynomial time?
7. Why is \(O(2^{n/2})\) still exponential?
8. State the dynamic programming recurrence for knapsack by capacity.
9. Why must the update loop for 0/1 knapsack iterate capacity downward?
10. What are the time and space complexities of one-dimensional knapsack DP?
11. State the DP recurrence for Subset Sum.
12. Why is Subset Sum DP \(O(nT)\) pseudo-polynomial when \(T\) is binary-encoded?
13. How does meet-in-the-middle reduce the exponent of brute force?
14. Distinguish weakly NP-hard and strongly NP-hard.
15. Why does a strongly NP-hard problem generally lack a general pseudo-polynomial algorithm if \(P\ne NP\), under standard definitions?
16. How does an FPTAS differ from exact DP?
17. Distinguish FPT and XP.
18. Why must one account for the bit cost of operations on large integers?
19. If \(W\le n^4\), how is an \(O(nW)\) algorithm classified in \(n\)?
20. If \(W=2^b\), how is the time \(O(nW)\) written in terms of \(b\)?

**Suggested answers**

1. \(\Theta(\log W)\) bits.
2. Because \(W\) can be exponential in the number of bits used to represent it.
3. Binary uses \(\Theta(\log W)\) bits; unary uses \(\Theta(W)\) symbols.
4. When \(W\) is bounded by a polynomial in \(n\) or in the input length.
5. Exponential in \(n\).
6. No; this is superpolynomial time.
7. Because \(2^{n/2}=(\sqrt2)^n\), with base greater than 1.
8. \(DP[i][c]=\max(DP[i-1][c],DP[i-1][c-w_i]+v_i)\) when \(w_i\le c\), otherwise keep the old value.
9. To avoid using the same item multiple times in a single update pass.
10. \(O(nW)\) time, \(O(W)\) auxiliary space.
11. \(DP[i][s]=DP[i-1][s]\lor DP[i-1][s-a_i]\) when \(s\ge a_i\), together with base states.
12. Because \(T\) can be near \(2^b\) even though only \(b\) bits are needed to represent it.
13. Split into two halves and enumerate roughly \(2^{n/2}\) sums for each half.
14. Weakly NP-hard has a pseudo-polynomial algorithm under standard classification; strongly NP-hard remains NP-hard when numerical values are polynomially bounded or unary-encoded under the standard variant.
15. Because when numbers are polynomially bounded, a pseudo-polynomial algorithm becomes polynomial, contradicting NP-hardness if \(P\ne NP\).
16. FPTAS gives an approximate solution with error \(\varepsilon\), in time polynomial in \(L\) and \(1/\varepsilon\); exact DP returns an optimal solution and may depend on large numerical values.
17. FPT has the form \(f(k)L^c\) with \(c\) independent of \(k\); XP has the form \(L^{f(k)}\).
18. Because the bit count of operands can grow with the input and an operation may require many bit operations.
19. \(O(n^5)\), which is polynomial in \(n\).
20. \(O(n2^b)\), exponential in the bit count \(b\) in the case \(W=2^b\).

## 18. Key takeaways

- **Polynomial:** running time polynomial in input encoding length.
- **Pseudo-polynomial:** running time polynomial in the number of elements and numerical values of integer parameters; can be exponential in their bit count.
- **Exponential:** running time such as \(2^{\Theta(n)}\) or \(c^n\) in the size parameter under consideration.

Binary encoding gives large numbers a short representation, so algorithms iterating over numerical values can take very large time. Knapsack and Subset Sum clearly illustrate this via \(O(nW)\) or \(O(nT)\) DP. When numerical values are polynomially bounded, a pseudo-polynomial algorithm can become polynomial. Correctly distinguishing these classes helps clarify the relationship between weak/strong hardness, exact algorithms, approximation algorithms, and complexity hypotheses.
