# Proving lower bounds and combining into Θ bounds

When analyzing a recursive algorithm, we often obtain a formula describing the running time, such as T(n) = 2T(n/2) + n. Solving a recurrence can give us an upper bound, a lower bound, or a tight result. To conclude T(n) = Θ(g(n)), we need to prove both sides: T(n) = O(g(n)) and T(n) = Ω(g(n)). A plausible algebraic manipulation or a guess from a few small values is not enough to assert a tight bound.

This lesson focuses on how to prove lower bounds of recurrences, and then combine them with upper bounds to obtain Θ. We use recursion trees to see the mandatory work at the leaves and at each level, use the substitution method to present inductive proofs, and cross-check the results with the cases of the Master theorem.

This lesson belongs to the **Solving Recurrences** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, problem hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

## Learning objectives

After this lesson, you will be able to:

- State precisely the meaning of Ω, O, and Θ.
- Read a recursion tree to find the minimum work an algorithm must perform.
- Prove a lower bound from the leaf count or the total work at each level.
- Use the substitution method and induction to prove T(n) = Ω(g(n)).
- Combine a lower bound with the corresponding upper bound to conclude Θ(g(n)).
- Apply these ideas to common divide-and-conquer recurrences.
- Recognize the conditions and limitations when using the Master theorem.

## 1. Three notations to distinguish

Let T(n) be the running time of the algorithm on an input of size n and g(n) be a positive function for sufficiently large n.

### 1.1. Upper bound O

We say T(n) = O(g(n)) if there exist constants c > 0 and n₀ such that:

~~~text
0 <= T(n) <= c * g(n), với mọi n >= n0
~~~

The O bound indicates that T(n) grows no faster than g(n), ignoring constant factors and small values of n. It is often used to prove that an algorithm does not exceed a certain cost level.

### 1.2. Lower bound Ω

We say T(n) = Ω(g(n)) if there exist c > 0 and n₀ such that:

~~~text
T(n) >= c * g(n), với mọi n >= n0
~~~

The Ω bound indicates that the algorithm must spend at least an amount of work of order g(n) under the model and assumptions under consideration. To prove a lower bound, one must demonstrate the mandatory work; merely observing that an expression has a g(n) term is not enough without establishing the direction of the inequality.

### 1.3. Tight bound Θ

We say T(n) = Θ(g(n)) if there exist c₁, c₂ > 0 and n₀ such that:

~~~text
c1 * g(n) <= T(n) <= c2 * g(n), với mọi n >= n0
~~~

Equivalently, T(n) = O(g(n)) and T(n) = Ω(g(n)). The Θ bound states that the growth rate of T(n) is determined up to a constant factor.

### 1.4. Relationship between bounds

| Result | Meaning | What needs to be proved |
| --- | --- | --- |
| O(g(n)) | Grows no faster than g(n) | An inequality from above |
| Ω(g(n)) | No smaller than g(n) in order | An inequality from below |
| Θ(g(n)) | Grows at the same order as g(n) | Both sides |

For example, T(n) = O(n²) does not allow concluding T(n) = Θ(n²), because T(n) could also be Θ(n log n), Θ(n), or smaller. An additional lower bound Ω(n²) is needed to combine into Θ(n²).

## 2. Recurrence model and assumptions

Consider a divide-and-conquer recurrence of the form:

~~~text
T(n) = a * T(n / b) + f(n)
~~~

Where:

- a >= 1 is the number of subproblems at each call.
- b > 1 is the size reduction factor.
- f(n) is the cost outside the recursive calls, such as splitting data and combining results.
- T(n) has a base value when n is sufficiently small.

For simplicity, first assume n is a power of b, costs are non-negative, T(n) = Θ(1) at base sizes, and f(n) >= 0. Afterward, floor, ceiling, and non-power sizes can be handled by adjusting constants or using equivalent size ranges.

The non-negativity assumption is very important. If a recurrence has negative terms, one cannot sum costs at the levels and use that sum as a lower bound while ignoring possible cancellation.

## 3. Lower bound from the leaf count of a recursion tree

A recursion tree represents the child calls. The root is a problem of size n; each node spawns a child nodes of size n/b. The process stops when the size reaches the base case.

### 3.1. Tree height

After h levels, the subproblem size is n/b^h. The tree hits the base case when:

~~~text
n / b^h = 1
b^h = n
h = log_b(n)
~~~

Therefore the height is Θ(log n), with the log base only affecting a constant factor.

### 3.2. Leaf count

Each node spawns a child nodes, so the number of nodes at level i is a^i. At the leaf level h, the number of leaves is:

~~~text
L = a^h
  = a^(log_b n)
  = n^(log_b a)
~~~

Set p = log_b(a). Then L = n^p.

If each leaf requires at least a positive constant amount of work, the total work at the leaves is at least cL with c > 0. Therefore:

~~~text
T(n) = Omega(n^p)
~~~

This is the natural lower bound coming from the number of base-case subproblems. It does not depend on whether the cost at internal nodes is large or small, provided the costs are non-negative.

### 3.3. Example: T(n) = 3T(n/2) + n

Here a = 3 and b = 2. The number of leaves is:

~~~text
L = n^(log_2 3)
~~~

Each leaf costs Θ(1), so the leaves alone already require Ω(n^(log₂3)) time. Since log₂3 is greater than 1, this lower bound grows faster than n. The work n at the root cannot make the total time smaller.

The lower bound from leaves is a simple way to prove, though not always tight. If f(n) is significantly larger than the work of the leaves, internal levels can produce a stronger lower bound.

## 4. Lower bound from total work at each level

At level i of the tree, there are a^i nodes. Each node processes a problem of size n/b^i and performs non-recursive cost f(n/b^i). The total non-recursive cost of level i is:

~~~text
W_i = a^i * f(n / b^i)
~~~

With non-negative costs, the total time is at least the sum of costs at any set of levels we choose. Therefore:

~~~text
T(n) >= sum(W_i, i in S)
~~~

where S is a valid set of levels. This is the basis for proving Ω by finding many levels that together contribute a significant amount of work.

### 4.1. Case where work per level is constant in n

Consider T(n) = 2T(n/2) + n. At level i:

~~~text
W_i = 2^i * (n / 2^i) = n
~~~

Each internal level has total cost Θ(n). The tree has Θ(log n) levels before reaching the leaves. Thus the total cost of internal levels is:

~~~text
T(n) = Omega(n log n)
~~~

This is a stronger lower bound than the Ω(n) bound obtained solely from the leaf count.

### 4.2. Case where total work decreases across levels

Consider T(n) = 2T(n/2) + n². At level i:

~~~text
W_i = 2^i * (n / 2^i)^2
    = n^2 / 2^i
~~~

The first level's cost is n²; subsequent levels decrease exponentially. Considering just the root level already gives T(n) = Ω(n²). Deeper levels do not take away this lower bound.

### 4.3. Case where total work increases toward the leaves

Consider T(n) = 4T(n/2) + n. At level i:

~~~text
W_i = 4^i * (n / 2^i)
    = n * 2^i
~~~

Total work increases across levels. The leaf level has 4^(log₂n) = n² nodes, so the leaves alone give the bound Ω(n²).

### 4.4. Recognition rule from the tree

| Total cost per level | Source of strong lower bound |
| --- | --- |
| Approximately constant | Number of levels times cost per level |
| Geometrically decreasing | The first few levels, usually the root |
| Geometrically increasing | The final levels, especially the leaves |

This is a qualitative view. For a formal proof, write W_i, select a sequence of levels, and show their sum has the desired lower bound.

## 5. Proving lower bounds by the substitution method

The substitution method starts with a guess T(n) = Ω(g(n)), and then proves the guess by induction. The name "substitution" comes from substituting the inductive hypothesis for child calls into the recurrence.

### 5.1. Proof steps

1. Guess the function g(n) based on a recursion tree, the Master theorem, or an expansion.
2. State a strong enough claim, such as T(n) >= c g(n) for all n >= n₀.
3. Choose a constant c > 0 and threshold n₀ matching the base cases.
4. Assume the statement holds for sizes smaller than n.
5. Substitute the inductive hypotheses into the recurrence and manipulate to obtain T(n) >= c g(n).
6. Check the base sizes and small values of n separately.

A lower bound proof needs the right direction of inequality. If the recurrence is T(n) = aT(n/b)+f(n) with non-negative terms, substituting a lower bound for T(n/b) yields a lower bound for T(n).

### 5.2. Example: proving Ω(n log n)

Consider:

~~~text
T(n) = 2T(n/2) + n
T(1) = d, với d > 0
~~~

We want to prove T(n) = Ω(n log₂n). Assume n is a power of 2.

Choose c = 1/2. We prove T(n) >= c n log₂n for sufficiently large n. Assume this holds at n/2. Then:

~~~text
T(n) = 2T(n/2) + n
     >= 2 * [c * (n/2) * log2(n/2)] + n
     = c*n*(log2(n) - 1) + n
     = c*n*log2(n) + n - c*n
~~~

For c <= 1, the expression n - c*n is non-negative. Therefore:

~~~text
T(n) >= c*n*log2(n)
~~~

Choose threshold n₀ large enough so that the statement holds at the base cases. We have T(n) = Ω(n log n).

The recursion tree already suggested the result because each level has total cost n and there are Θ(log n) levels. The substitution method turns that observation into an inductive proof.

### 5.3. Example: proving Ω(n^p) from the leaf count

Consider T(n) = 3T(n/2) + n with T(1) = d > 0. Set p = log₂3. We only need to prove the number of leaves of the tree is n^p and each leaf costs at least d.

If n = 2^h, the number of leaves is 3^h = (2^h)^(log₂3) = n^p. The total cost at the leaves is at least d n^p, hence T(n) >= d n^p. It follows that T(n) = Ω(n^p).

This argument is a direct proof via tree structure; it can also be rewritten as induction if one wants to follow the substitution template.

### 5.4. Be careful with the inductive hypothesis

One must not assume the statement holds for n and use it to prove the statement at n. For size-reducing recurrences, the inductive hypothesis must apply to n/b or child sizes smaller than n.

If there are floor or ceiling operations, child sizes may be floor(n/b) and ceiling(n/b). Then one must state the hypothesis for all sufficiently large m < n and choose constants to cover both branches.

## 6. Combining a lower bound with an upper bound to get Θ

After obtaining a lower bound, an upper bound with the same function g(n) is needed. If the two sides differ, one cannot yet conclude Θ for the function under consideration.

### 6.1. Combining principle

Suppose we have proved:

~~~text
T(n) >= c1 * g(n), với n >= n1
T(n) <= c2 * g(n), với n >= n2
~~~

Choose n₀ = max(n₁,n₂). For all n >= n₀, both inequalities hold simultaneously:

~~~text
c1 * g(n) <= T(n) <= c2 * g(n)
~~~

Therefore T(n) = Θ(g(n)). This is a mandatory concluding step; one must not write Θ just because one of the two sides has been proved.

### 6.2. Complete example: T(n) = 2T(n/2) + n

We already proved the lower bound Ω(n log n) by counting work at each level or by induction. Now prove the upper bound.

At level i, the total non-recursive cost equals n. There are log₂n internal levels, so the total cost of internal levels is O(n log n). The number of leaves is n; each leaf costs Θ(1), so leaf cost is O(n). In total:

~~~text
T(n) = O(n log n) + O(n)
     = O(n log n)
~~~

Combining both sides:

~~~text
T(n) = Omega(n log n)
T(n) = O(n log n)
T(n) = Theta(n log n)
~~~

### 6.3. Example: T(n) = 2T(n/2) + n²

Lower bound: the cost at the root is already n², so T(n) = Ω(n²).

Upper bound: at level i, the cost is n²/2^i. The sum of internal levels is bounded by a geometric progression:

~~~text
n^2 + n^2/2 + n^2/4 + ... < 2n^2
~~~

The leaves have total cost Θ(n), not exceeding order n². Therefore T(n) = O(n²). Combining:

~~~text
T(n) = Theta(n^2)
~~~

### 6.4. Example: T(n) = 3T(n/2) + n

Set p = log₂3 > 1. The lower bound from leaves is Ω(n^p). The cost at level i is 3^i(n/2^i) = n(3/2)^i, growing geometrically toward the leaves. The total cost of levels and leaves is bounded above by a constant times n^p. Therefore T(n) = O(n^p). Combining both sides:

~~~text
T(n) = Theta(n^(log_2 3))
~~~

This example shows that work at deep levels and the number of leaves can dominate both the lower bound and the upper bound.

### 6.5. Lower bound and upper bound of different orders

Suppose we only have Ω(n) and O(n²). That only tells us:

~~~text
c*n <= T(n) <= C*n^2
~~~

We do not yet know whether T(n) is Θ(n), Θ(n log n), Θ(n²), or a function in between. At least one side must be tightened until the two functions match.

## 7. Connection to the Master theorem

For the standard recurrence:

~~~text
T(n) = a*T(n/b) + f(n)
a >= 1, b > 1
~~~

set p = log_b(a). The Master theorem compares f(n) with n^p. The three cases below give Θ results; each result can be understood as a combination of the lower bound and upper bound from the recursion tree.

### 7.1. Case 1: leaves dominate

If there exists ε > 0 such that:

~~~text
f(n) = O(n^(p-epsilon))
~~~

then:

~~~text
T(n) = Theta(n^p)
~~~

The lower bound Ω(n^p) comes from the leaf count. The upper bound holds because the total cost at internal levels does not exceed a geometric progression bounded by the order of the leaves.

### 7.2. Case 2: multiple levels contribute together

If:

~~~text
f(n) = Theta(n^p * log^k(n)), với k >= 0
~~~

then:

~~~text
T(n) = Theta(n^p * log^(k+1)(n))
~~~

Each level has total cost Θ(n^p log^k(n)); there are Θ(log n) levels. Summing the levels gives an extra log n factor. This is simultaneously the view for both the lower bound and the upper bound.

### 7.3. Case 3: cost at the root and upper levels dominates

If there exists ε > 0 such that:

~~~text
f(n) = Omega(n^(p+epsilon))
~~~

and the regularity condition holds: there exists c < 1 such that for sufficiently large n:

~~~text
a * f(n/b) <= c * f(n)
~~~

then:

~~~text
T(n) = Theta(f(n))
~~~

The regularity condition ensures costs at deeper levels drop fast enough compared to the parent level. The lower bound Ω(f(n)) comes directly from the cost at the root; the sum of the remaining levels and leaves is bounded above by a geometric progression.

### 7.4. Summary table

| Comparing f(n) with n^p | Result | Intuitive source of lower bound |
| --- | --- | --- |
| f(n) = O(n^(p-ε)) | Θ(n^p) | Leaf count |
| f(n) = Θ(n^p log^k n) | Θ(n^p log^(k+1)n) | Θ(log n) levels of the same order |
| f(n) = Ω(n^(p+ε)) and regular | Θ(f(n)) | Cost at the root |

One must not apply Case 3 without checking the regularity condition. If f(n) oscillates strongly or the recurrence is not in standard form, one needs to use a recursion tree, substitution, or a more general theorem.

## 8. Lower bounds by expanding the recurrence

It is not always necessary to draw the entire tree. We can substitute the recurrence repeatedly to bring T(n) down to the base cases.

### 8.1. Unit-decrement recurrence

Consider:

~~~text
T(n) = T(n - 1) + 1
T(1) = d
~~~

Expand:

~~~text
T(n) = T(n - 2) + 2
     = T(n - 3) + 3
     = ...
     = T(1) + (n - 1)
~~~

Since T(1) is a positive constant, T(n) >= n-1. It follows that T(n) = Ω(n). On the other hand, the expanded expression also gives T(n) = O(n), so T(n) = Θ(n).

### 8.2. Halving recurrence

Consider:

~~~text
T(n) = T(n/2) + 1
T(1) = d
~~~

After k expansions:

~~~text
T(n) = T(n/2^k) + k
~~~

Stop when n/2^k = 1, i.e., k = log₂n. Therefore T(n) = d + log₂n = Θ(log n). The number of recursive steps produces the lower bound Ω(log n), while the full expansion gives the upper bound O(log n) as well.

### 8.3. Recurrence with inequalities

Sometimes only the following is known:

~~~text
T(n) >= a*T(n/b) + f(n)
~~~

If a, f(n), and T(n) are non-negative, we can still use a recursion tree to produce a lower bound. Each substitution only makes the right-hand side less than or equal to T(n), so after many levels we obtain a sum of mandatory costs.

Conversely, if only T(n) <= aT(n/b)+f(n) is known, we have a basis for proving an upper bound. One cannot reverse the direction of the inequality without additional assumptions.

## 9. Choosing the right source for a lower bound

A recurrence may contain multiple sources of cost. Check each source before choosing a proof approach.

### 9.1. Bound from cost at the root

If f(n) >= c g(n) with c > 0, and T(n) includes the cost f(n) along with non-negative child costs, then immediately:

~~~text
T(n) >= f(n) >= c*g(n)
~~~

Hence T(n) = Ω(g(n)). This is usually the fastest way when the non-recursive cost is already large.

### 9.2. Bound from leaf count

If the tree has L(n) leaves and each leaf requires at least a positive constant amount of cost, then T(n) = Ω(L(n)). This is the appropriate choice when the number of subproblems at the bottom grows rapidly.

### 9.3. Bound from a group of levels

If each level in a band has total cost at least c g(n), and the band has q(n) levels, then:

~~~text
T(n) >= c * q(n) * g(n)
~~~

For example, q(n) = Θ(log n) and g(n) = n^p gives Ω(n^p log n). This is why computing W_i is needed instead of only counting leaves.

### 9.4. Bound from a single branch

With the recurrence T(n) >= T(n/b) + f(n), simply following one branch from root to leaf gives:

~~~text
T(n) >= f(n) + f(n/b) + ... + f(1)
~~~

This bound can be useful when the branching factor is unclear or the tree is unbalanced. However, a single branch reflects only the mandatory work along that path; if multiple branches are executed, adding the other branches can yield a stronger bound.

## 10. From a recurrence bound to an algorithm bound

Two types of statements must be distinguished:

- **Lower bound of a recurrence T(n):** proves the time of the algorithm being modeled by the recurrence is at least Ω(g(n)).
- **Lower bound of a problem:** proves every algorithm in a given computational model requires at least Ω(g(n)) operations in the stated case.

A specific algorithm may run in Θ(n²), but that does not prove the problem requires Ω(n²) for every algorithm. Another, faster algorithm may exist.

For example, a sorting algorithm using two loops can have time Θ(n²). To prove that every comparison-based sorting algorithm requires Ω(n log n), one must use a separate argument about the number of input permutations and the leaves of a decision tree; one cannot just look at the recurrence of one specific algorithm.

### 10.1. State the model and analysis case clearly

The lower bound depends on what is being counted:

- Worst-case, average-case, or best-case.
- Number of comparisons, arithmetic operations, bit operations, or I/O.
- RAM model, word-RAM, bit model, or external-memory model.
- Input size n and how that size is measured.

A bound Ω(n) in terms of operations is not automatically a bound Ω(n) in terms of disk reads if each operation can process a block of multiple elements.

## 11. Handling base cases and non-divisible sizes

Recursion trees are often presented with n being a power of b to keep formulas concise. Real algorithms may split into floor(n/b), ceiling(n/b), or parts differing in size by one unit.

### 11.1. Floor and ceiling

If a recurrence has the form:

~~~text
T(n) = a*T(ceil(n/b)) + f(n)
~~~

then the height still has order Θ(log n) when b > 1 is fixed. The leaf count and leaf sizes may differ across branches, but can usually be bounded by corresponding balanced trees to deduce the same asymptotic order.

One should not replace floor/ceiling with n/b in an exact equality. One can use it as an approximation to guess, but the proof needs inequalities covering all child sizes.

### 11.2. Base cases

An inductive proof must cover a finite set of base sizes. When using T(n) >= c g(n), choose c small enough so the inequality holds over the entire base interval. If needed, increase n₀ and check values of n in the range from 1 to n₀ separately.

The constant c does not need to be optimal; it only needs to be positive and make the inequality hold.

### 11.3. Logarithms and bases

In asymptotic notation, log₂n, log₃n, and ln n differ by a constant factor. Therefore Θ(n log₂n) = Θ(n ln n). However, when solving a specific recurrence or computing the number of levels, use the same base to avoid algebraic discrepancies.

## 12. Common mistakes when proving lower bounds

- **Proving only O and concluding Θ:** an upper bound does not say whether the algorithm can be faster.
- **Counting leaves while forgetting per-leaf cost:** the bound Ω(L) requires each leaf to cost at least a positive constant.
- **Ignoring work at internal levels:** the leaf count can give a weaker bound than the total work of multiple levels.
- **Summing level costs in the wrong direction:** lower bounds need non-negative costs and >= inequalities.
- **Confusing a bound of one algorithm with a bound of the problem:** a recurrence for one algorithm does not prove a limit for all algorithms.
- **Applying Master when the form does not match:** recurrences without uniform branching factor and subproblem sizes may need another tool.
- **Forgetting the regularity condition in Master case 3:** f(n) being larger than n^p alone is not enough to conclude Θ(f(n)).
- **Ignoring base cases:** induction is incomplete without verifying initial values.
- **Treating floor/ceiling as equalities:** one must prove inequalities for the actual child sizes.
- **Failing to state the cost model:** operation counts, bit counts, and I/O counts can lead to different bounds.

## 13. Self-check exercises

### Exercise 1: Bound from leaf count

For T(n) = 5T(n/2) + n and T(1) = 1, compute the leaf count of the recursion tree and deduce a lower bound.

**Answer hint:** h = log₂n, leaf count is 5^h = n^(log₂5). Each leaf costs a positive constant so T(n) = Ω(n^(log₂5)).

### Exercise 2: Bound from each level

For T(n) = 2T(n/2) + n, what is the total non-recursive cost at level i? What lower bound is obtained by summing the levels?

**Answer hint:** W_i = 2^i(n/2^i) = n. There are Θ(log n) internal levels so T(n) = Ω(n log n).

### Exercise 3: Combining bounds

You have proved T(n) = Ω(n²) and T(n) = O(n² log n). Can you conclude T(n) = Θ(n²)? What else is needed?

**Answer hint:** Not yet; the two bounds do not yet have the same function. One needs to improve the upper bound to O(n²) or find a corresponding stronger lower bound, and then combine both sides.

### Exercise 4: Substitution method

For T(n) = 2T(n/2) + n and T(1) = 1, outline a proof of T(n) = Ω(n log n) by induction.

**Answer hint:** guess T(n) >= c n log₂n. Assume it holds for n/2; substitute into the recurrence to get T(n) >= c n(log₂n-1)+n. Choose c <= 1 so the expression is at least c n log₂n, then check the base case.

### Exercise 5: Root cost

For T(n) = 2T(n/2) + n³ and non-negative child costs, what direct lower bound can be deduced?

**Answer hint:** the cost at the root is already n³ so T(n) >= n³, i.e., Ω(n³).

### Exercise 6: Distinguishing recurrence bounds and problem bounds

An algorithm solving problem X takes Θ(n²) time. Can we conclude every algorithm solving X requires Ω(n²)? Why?

**Answer hint:** no. The result only describes the algorithm under consideration. A lower bound for the problem must prove that every algorithm in the specified model requires that amount of work.

### Exercise 7: Checking Master

Given T(n) = 2T(n/2) + n². Determine p = log₂2 and check the regularity condition to select the Master case.

**Answer hint:** p = 1; f(n)=n²=Ω(n^(1+1)). We have 2f(n/2)=2(n/2)²=n²/2 <= c n² with c=1/2<1. Master case 3 gives T(n)=Θ(n²).

## Conclusion

To prove T(n) = Ω(g(n)), point out the mandatory work of the recurrence: cost at the root, leaf count, total cost of a band of levels, or cost along a single branch. Recursion trees help identify the source of the lower bound; the substitution method turns the guess into an inductive proof with explicit constants and base cases.

To conclude T(n) = Θ(g(n)), one must have both T(n) = Ω(g(n)) and T(n) = O(g(n)) with the same function g(n). When combining two inequalities, choose threshold n₀ large enough so that both hold simultaneously. The Master theorem provides a systematic way to obtain tight bounds for uniform-division recurrences, though each case has its own conditions, especially the regularity condition in case 3.

Finally, state clearly whether the bound describes a specific algorithm's recurrence or a limit of the entire problem, and specify the cost model and analysis case. A good lower bound proof does not just present the Ω symbol; it explains precisely which work is mandatory and why it cannot be less.
