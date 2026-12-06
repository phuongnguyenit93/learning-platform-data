# Valid but loose upper bounds and finding tight Θ bounds

When analyzing an algorithm, we often start with an upper bound such as \(O(n^2)\). This bound may be true: it guarantees that from a sufficiently large input size onward, the running time does not exceed a constant times \(n^2\). However, a true upper bound does not necessarily describe the growth rate tightly. If the algorithm actually needs only linear time, writing \(O(n^2)\) is still true yet obscures its real performance.

To describe the growth order accurately, we usually want to find a function \(g(n)\) that bounds the cost function both above and below. When both bounds have the same order, we have the notation \(\Theta(g(n))\). This lesson explains why Big-O can be loose, how to recognize a loose bound, and how to construct the two proofs needed to find a tight bound.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain why a function can belong to many different \(O(g(n))\) classes.
- Distinguish a valid upper bound, a tight upper bound, and an asymptotic tight bound.
- State the definition of \(\Theta\) using two constants and a sufficiently large threshold.
- Combine an upper bound \(O(g(n))\) and a lower bound \(\Omega(g(n))\) to conclude \(\Theta(g(n))\).
- Use dominant terms, ratio division, and the sandwich method to find the growth order.
- Prove upper and lower bounds for loops, sums, and recurrence relations.
- Avoid concluding \(\Theta\) when two bounds speak about two different cases or two different models.
- Present results along with assumptions about the input, resource, and case under consideration.

## 2. Big-O is an upper bound, not a unique answer

Given two non-negative functions \(f(n)\) and \(g(n)\), we write:

\[
f(n)\in O(g(n))
\]

if there exist constants \(c>0\) and \(n_0\) such that:

\[
0\le f(n)\le c\,g(n)
\qquad\text{for all }n\ge n_0.
\]

The definition only requires \(g(n)\) to upper-bound \(f(n)\) from a sufficiently large size onward. It does not require \(g(n)\) to be the smallest or tightest possible function.

### 2.1. A function can have many upper bounds

Consider:

\[
f(n)=4n+7.
\]

For \(n\ge1\), we have \(7\le7n\), so:

\[
f(n)=4n+7\le11n.
\]

Therefore \(f(n)\in O(n)\).

Since \(n\le n^2\) when \(n\ge1\), from this upper bound it also follows that:

\[
f(n)\in O(n^2).
\]

Similarly, \(f(n)\in O(n^3)\), \(O(2^n)\), and many other upper-bound classes. All are true by definition, yet their usefulness differs.

Among the bounds just mentioned, \(O(n)\) is tighter because it accurately describes the growth order of the function. The bounds \(O(n^2)\) and \(O(n^3)\) are still valid yet looser.

### 2.2. Loose bounds can distort understanding

Suppose a program performs about \(10n\) operations. If only \(O(n^3)\) is reported, readers might think the cost grows nearly cubically. That conclusion is not asserted by Big-O, yet the presentation lacks information about the true order.

A loose upper bound is often still useful in the early stages of a proof or when only a safety guarantee is needed. However, when comparing algorithms, evaluating scalability, or determining cost by input scale, one should seek a tight bound if possible.

### 2.3. Do not equate Big-O with worst case

Big-O only describes a relationship between two functions. Before writing \(O(g(n))\), one must identify which cost function is under consideration.

For example:

- Best-case time \(T_{\mathrm{best}}(n)\in O(n)\).
- Worst-case time \(T_{\mathrm{worst}}(n)\in O(n^2)\).
- Expected time \(T_{\mathrm{exp}}(n)\in O(n\log n)\).

These statements do not contradict because they apply to different functions. To conclude a tight bound, the upper bound and lower bound must apply to the same cost function, the same case type, and the same model.

## 3. Tight bound \(\Theta\)

We write:

\[
f(n)\in\Theta(g(n))
\]

if there exist constants \(c_1,c_2>0\) and \(n_0\) such that:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\qquad\text{for all }n\ge n_0.
\]

This means \(f(n)\) is bounded both above and below by constant multiples of \(g(n)\). The two functions have the same asymptotic growth order.

We can write equivalently:

\[
f(n)\in\Theta(g(n))
\iff
f(n)\in O(g(n))
\text{ and }
f(n)\in\Omega(g(n)).
\]

In which:

- \(O(g(n))\) provides the upper bound.
- \(\Omega(g(n))\) provides the lower bound.
- \(\Theta(g(n))\) combines both bounds of the same order.

### 3.1. Example: finding \(\Theta\) for a polynomial function

Given:

\[
f(n)=5n^2+3n+8.
\]

For \(n\ge1\):

\[
5n^2\le f(n).
\]

On the other hand, \(3n\le3n^2\) and \(8\le8n^2\), so:

\[
f(n)\le16n^2.
\]

Combining:

\[
5n^2\le f(n)\le16n^2
\qquad(n\ge1).
\]

Choosing \(c_1=5\), \(c_2=16\), \(n_0=1\), we get:

\[
\boxed{f(n)\in\Theta(n^2)}.
\]

### 3.2. Why are both sides needed?

Proving only:

\[
f(n)\le16n^2
\]

only tells us \(f(n)\in O(n^2)\). The function \(f(n)\) could still grow much slower, such as \(f(n)=n\) or \(f(n)=n\log n\).

Proving only:

\[
f(n)\ge5n^2
\]

only tells us \(f(n)\in\Omega(n^2)\). The function could grow faster, such as \(n^3\).

Only when we have both inequalities with the same function \(g(n)\) do we conclude \(\Theta(g(n))\).

## 4. Distinguishing loose upper bounds and tight bounds through examples

Consider three functions:

\[
f_1(n)=n,\qquad
f_2(n)=n\log n,\qquad
f_3(n)=n^2.
\]

When \(n\) is sufficiently large:

\[
n\in O(n\log n)
\]

as well as \(n\in O(n^2)\) and:

\[
n\log n=O(n^2).
\]

Yet the corresponding \(\Theta\) classes differ:

\[
f_1(n)=\Theta(n),
\]

\[
f_2(n)=\Theta(n\log n),
\]

\[
f_3(n)=\Theta(n^2).
\]

An upper bound \(O(n^2)\) is not enough to distinguish these three functions. To know the true order, we need to find a lower bound or use a growth-comparison method.

| Cost function | Valid upper bound | Tight bound |
|---|---|---|
| \(n\) | \(O(n^2)\), \(O(n\log n)\) | \(\Theta(n)\) |
| \(n\log n\) | \(O(n^2)\) | \(\Theta(n\log n)\) |
| \(n^2\) | \(O(n^2)\), \(O(n^3)\) | \(\Theta(n^2)\) |
| \(3^n\) | \(O(4^n)\) | \(\Theta(3^n)\) |

This table shows that finding a true upper bound is usually easier than proving a tight bound.

## 5. Method 1: Keeping the dominant term

For a polynomial:

\[
f(n)=a_kn^k+a_{k-1}n^{k-1}+\cdots+a_1n+a_0,
\]

where \(a_k>0\) and \(k\) is fixed, the highest-degree term dominates when \(n\) is sufficiently large. We have:

\[
f(n)\in\Theta(n^k).
\]

### 5.1. Proving by bounding both sides

Example:

\[
f(n)=7n^3+4n^2+9n+2.
\]

For \(n\ge1\), lower-order terms do not exceed corresponding multiples of \(n^3\). Therefore:

\[
7n^3\le f(n)\le22n^3.
\]

Hence:

\[
f(n)\in\Theta(n^3).
\]

General approach:

1. Keep the highest-degree term to form the lower bound.
2. Use \(n^j\le n^k\) for \(j\le k\), \(n\ge1\), to bound lower-order terms.
3. Add the coefficients into one constant to obtain the upper bound.
4. Choose \(n_0\) so that all inequalities hold.

### 5.2. When terms have negative coefficients

If a polynomial has negative coefficients, one cannot take only the highest-degree term as a lower bound and ignore the rest. Example:

\[
f(n)=n^2-100n.
\]

For \(n\ge200\), we have:

\[
n^2-100n\ge\frac12n^2.
\]

At the same time, for \(n\ge1\):

\[
f(n)\le n^2.
\]

Therefore, from a sufficiently large threshold onward:

\[
\frac12n^2\le f(n)\le n^2,
\]

so \(f(n)\in\Theta(n^2)\). The function may be negative at some small values; asymptotic definitions only consider from \(n_0\) onward, yet the function must belong to an appropriate domain and be non-negative on the domain under consideration.

## 6. Method 2: Using the limit of the ratio

For functions that are positive from a sufficiently large threshold onward, consider:

\[
R(n)=\frac{f(n)}{g(n)}.
\]

If the limit exists:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=c
\]

and \(0<c<\infty\), then:

\[
f(n)\in\Theta(g(n)).
\]

The reason is that from a sufficiently large threshold onward, the ratio lies between two positive constants, meaning there exist \(c_1,c_2>0\) such that:

\[
c_1\le\frac{f(n)}{g(n)}\le c_2.
\]

Multiplying by \(g(n)>0\) gives the definition of \(\Theta\).

### 6.1. Limit cases

If the ratio limit exists and the functions are positive:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}
=
\begin{cases}
0 &\Rightarrow f(n)\in o(g(n)),\\
c,\ 0<c<\infty &\Rightarrow f(n)\in\Theta(g(n)),\\
+\infty &\Rightarrow f(n)\in\omega(g(n)).
\end{cases}
\]

- Limit equals 0: \(f\) is strictly smaller than \(g\) in growth rate.
- Limit is a finite positive constant: the two functions have the same order.
- Limit is infinite: \(f\) grows strictly faster than \(g\).

If the limit does not exist, the table above cannot be used to conclude; one must examine the definition directly or choose another method.

### 6.2. Example: comparing \(n\log n\) with \(n^2\)

Consider:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}.
\]

We know:

\[
\lim_{n\to\infty}\frac{\log n}{n}=0.
\]

Therefore:

\[
n\log n\in o(n^2),
\]

and in particular \(n\log n\in O(n^2)\). Yet one cannot conclude \(n\log n\in\Theta(n^2)\).

### 6.3. Example: comparing two polynomials

Given:

\[
f(n)=3n^2+2n,\qquad g(n)=n^2.
\]

We have:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}
=
\lim_{n\to\infty}\left(3+\frac2n\right)=3.
\]

Since \(3\) is a finite positive constant:

\[
f(n)\in\Theta(n^2).
\]

### 6.4. When can L'Hôpital's rule be used?

When considering differentiable real functions and limits with an appropriate indeterminate form such as \(0/0\) or \(\infty/\infty\), L'Hôpital's rule can help compute the ratio limit. However, the conditions of the theorem must be checked; do not apply it mechanically to sequences or expressions not satisfying the hypotheses.

In many algorithmic problems, comparing via direct inequalities is shorter and clearer. Limits are a tool, not a mandatory requirement to prove \(\Theta\).

## 7. Method 3: Sandwiching between two bounds of the same order

If we find two inequalities:

\[
c_1g(n)\le f(n)\le c_2g(n)
\]

with \(c_1,c_2>0\) and all \(n\ge n_0\), then immediately we have:

\[
f(n)\in\Theta(g(n)).
\]

This is the sandwich method. It is especially useful when the function has floor signs, ceiling signs, sums, or expressions not easily simplified into closed form.

### 7.1. Example: sum with floor signs

Consider:

\[
S(n)=\sum_{i=1}^{n}\left\lfloor\frac{n}{i}\right\rfloor.
\]

Upper bound:

\[
\left\lfloor\frac{n}{i}\right\rfloor\le\frac{n}{i},
\]

so:

\[
S(n)\le n\sum_{i=1}^{n}\frac1i
=nH_n=O(n\log n).
\]

Lower bound: for \(x\ge1\), we have \(\lfloor x\rfloor\ge x/2\). Since \(n/i\ge1\) for \(1\le i\le n\):

\[
\left\lfloor\frac{n}{i}\right\rfloor
\ge\frac{n}{2i}.
\]

Therefore:

\[
S(n)\ge\frac n2H_n=\Omega(n\log n).
\]

Combining both sides:

\[
\boxed{S(n)\in\Theta(n\log n)}.
\]

### 7.2. Sandwiching a power sum

Consider:

\[
S(n)=\sum_{i=1}^{n}i^p,\qquad p\ge0
\]

with \(p\) fixed.

Upper bound:

\[
S(n)\le n\cdot n^p=n^{p+1}.
\]

Lower bound: consider indices from \(\lceil n/2\rceil\) to \(n\). There are at least a constant times \(n\) terms, and each term is at least \((n/2)^p\). Therefore:

\[
S(n)\ge c\,n\left(\frac n2\right)^p
=c\,2^{-p}n^{p+1}
\]

for some constant \(c>0\). Hence:

\[
S(n)\in\Theta(n^{p+1}).
\]

This method does not need to compute the exact sum.

## 8. Method 4: Directly counting operations

For algorithms, finding \(\Theta\) usually starts by counting how many times basic operations execute.

### 8.1. Single linear loop

~~~text
for i = 1 to n:
    do_constant_work()
~~~

The loop runs exactly \(n\) times. If each iteration performs a number of operations bounded above and below by positive constants, the total cost is:

\[
T(n)=\Theta(n).
\]

Upper bound: each iteration has at most \(c_2\) operations, so \(T(n)\le c_2n+c_0\).

Lower bound: each iteration needs at least \(c_1>0\) operations, so \(T(n)\ge c_1n\).

### 8.2. Two nested loops

~~~text
for i = 1 to n:
    for j = 1 to n:
        do_constant_work()
~~~

The inner body runs \(n\) times for each value \(i\), and there are \(n\) values of \(i\). The total number of runs is:

\[
n\cdot n=n^2.
\]

If the cost per run is a positive constant, the time is \(\Theta(n^2)\).

### 8.3. Triangular loop

~~~text
for i = 1 to n:
    for j = 1 to i:
        do_constant_work()
~~~

Total number of times the inner body executes:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2.
\]

For \(n\ge1\):

\[
\frac12n^2\le\frac{n(n+1)}2\le n^2.
\]

Therefore:

\[
T(n)\in\Theta(n^2).
\]

### 8.4. Lower bound must be computed on the same case

Suppose a loop has a condition allowing it to stop early. Counting \(n\) iterations only in the worst case does not give a lower bound for the best case.

Example:

~~~text
for i = 1 to n:
    if A[i] == target:
        return i
return NOT_FOUND
~~~

- Best case: the first element equals the target, needing only one check, \(\Theta(1)\).
- Worst case: the element is at the end or does not exist, needing \(n\) checks, \(\Theta(n)\).

To conclude that the worst-case time is \(\Theta(n)\), we prove an upper bound \(O(n)\) for all inputs of size \(n\), then exhibit a family of inputs forcing the algorithm to perform \(\Omega(n)\) operations.

## 9. Finding a \(\Theta\) bound for loops decreasing by a factor

Consider:

~~~text
i = 1
while i <= n:
    do_constant_work()
    i = 2 * i
~~~

After \(k\) iterations, the value of \(i\) is \(2^k\). The loop stops when \(2^k>n\), so the number of iterations is approximately \(\log_2 n\).

Upper bound: after \(\lceil\log_2 n\rceil+1\) iterations, the condition is definitely false. Therefore the number of iterations is \(O(\log n)\).

Lower bound: for all \(k<\lfloor\log_2 n\rfloor\), we have \(2^k\le n\), so the loop continues. Therefore there are at least a constant times \(\log n\) iterations when \(n\) is sufficiently large, meaning \(\Omega(\log n)\).

Combining:

\[
T(n)\in\Theta(\log n).
\]

The important condition is that the multiplicative factor 2 is fixed. If the factor depends on \(n\), the number of iterations may change.

## 10. Finding a \(\Theta\) bound for cost sums

Many algorithms produce a cost sum:

\[
T(n)=\sum_{i=1}^{n}c_i.
\]

We can find a tight bound by bounding each term or selecting a sufficiently large group of terms.

### 10.1. Upper bound by bounding every term

If \(c_i\le u(n)\) for all \(i\), then:

\[
T(n)\le n\,u(n).
\]

This is usually a simple way to find an upper bound.

### 10.2. Lower bound using a group of terms

If there exists an index set of \(\Theta(n)\) elements and each term in that set is at least \(v(n)\), then:

\[
T(n)\ge c\,n\,v(n)
\]

for some constant \(c>0\). This is a way to find a lower bound without having to evaluate every term.

### 10.3. Example: harmonic sum

For:

\[
H_n=\sum_{i=1}^{n}\frac1i,
\]

integral comparison yields:

\[
\ln(n+1)\le H_n\le1+\ln n.
\]

Both sides have order \(\log n\), so:

\[
H_n\in\Theta(\log n).
\]

If only using the upper bound \(H_n\le1+\ln n\), we have only proved \(O(\log n)\). The lower bound is the missing part needed to conclude \(\Theta\).

## 11. Finding a \(\Theta\) bound for recurrence relations

A recurrence relation can be bounded using a recursion tree, the Master theorem, or the substitution method. When finding \(\Theta\), both an upper bound and a lower bound are needed, or a theorem that gives a tight conclusion under the right hypotheses must be applied.

### 11.1. Example: halving and linear work

Consider:

\[
T(n)=2T(n/2)+n,\qquad T(1)=\Theta(1).
\]

At level \(i\):

- There are \(2^i\) subproblems.
- Each subproblem has size \(n/2^i\).
- Non-recursive work per node is proportional to the subproblem size.

Total work at level \(i\):

\[
2^i\cdot\frac{n}{2^i}=n.
\]

There are \(\Theta(\log n)\) levels, so the total work at internal levels is \(\Theta(n\log n)\). The leaves have total cost \(\Theta(n)\), which does not exceed the internal-level part. Therefore:

\[
T(n)\in\Theta(n\log n).
\]

### 11.2. Example: one subproblem and constant cost

Consider:

\[
T(n)=T(n/2)+1,\qquad T(1)=\Theta(1).
\]

Each level has only one subproblem and constant cost. The size halves across each level, so there are \(\Theta(\log n)\) levels. Therefore:

\[
T(n)\in\Theta(\log n).
\]

### 11.3. Example: decreasing size by one unit

Consider:

\[
T(n)=T(n-1)+1,\qquad T(1)=\Theta(1).
\]

Unrolling:

\[
T(n)=T(1)+(n-1).
\]

Therefore:

\[
T(n)\in\Theta(n).
\]

These examples show that the number of levels, number of nodes per level, and cost per node must all be considered. Counting only recursion depth is insufficient if each level has multiple subproblems.

## 12. Algorithm lower bound and problem lower bound

When finding a tight bound, two objects must be distinguished:

- **Algorithm lower bound:** proving a specific algorithm requires at least a certain amount of work on a specified case.
- **Problem lower bound:** proving every algorithm in a stated model of computation requires at least that amount of work.

For example, if a comparison-based sorting algorithm has worst-case time \(O(n\log n)\), and we separately prove this algorithm has worst-case time \(\Omega(n\log n)\), then its worst-case time is \(\Theta(n\log n)\).

If at the same time the sorting problem in the comparison model has a lower bound \(\Omega(n\log n)\), that algorithm achieves the asymptotically optimal order in this model.

A problem lower bound must state the model. A lower bound in the comparison model does not automatically apply to algorithms that can exploit a bounded integer key domain or stronger operations.

## 13. Pairs of bounds insufficient to conclude \(\Theta\)

Having an upper bound and a lower bound does not automatically allow concluding \(\Theta\). The two bounds must have the same order.

### 13.1. \(O(n^2)\) and \(\Omega(n)\)

If:

\[
f(n)\in O(n^2)
\quad\text{and}\quad
f(n)\in\Omega(n),
\]

we cannot yet conclude \(f(n)\in\Theta(n^2)\) or \(\Theta(n)\).

For example, \(f(n)=n\log n\) satisfies both conditions above yet has order \(\Theta(n\log n)\).

### 13.2. \(O(n^2)\) and \(\Omega(n^2/\log n)\)

These two bounds are quite close together yet still do not give \(\Theta(n^2)\), because:

\[
\frac{n^2}{\log n}
\]

is not a constant multiple of \(n^2\). The lower bound is lower by a \(\log n\) factor, and this factor is not bounded by a constant.

One can conclude two separate relations:

\[
f(n)\in\Omega\left(\frac{n^2}{\log n}\right)
\qquad\text{and}\qquad
f(n)\in O(n^2),
\]

yet further proof is needed to obtain a tighter bound.

### 13.3. Bounds belonging to two different cases

Suppose we prove:

\[
T_{\mathrm{best}}(n)\in O(n)
\]

and:

\[
T_{\mathrm{worst}}(n)\in\Omega(n^2).
\]

One cannot combine these two results to say the running time of the algorithm is \(\Theta(n^2)\) or \(\Theta(n)\). They describe two different functions.

## 14. Procedure for finding tight bounds in practice

Once an initial upper bound is available, one can proceed through these steps:

1. **Write the cost function clearly.** Identify whether it is best-case, worst-case, average-case, or expected time; whether measuring time, memory, or operation count.
2. **Verify the existing upper bound.** Is the bound valid by definition? Do the constants and threshold \(n_0\) exist?
3. **Look for simplifications.** For polynomials, find the highest-degree term; for sums, find a formula or integral comparison; for recurrences, analyze the levels.
4. **Find a lower bound.** Count mandatory operations, pick a large group of terms, or construct a family of inputs forcing the algorithm to do substantial work.
5. **Compare the two orders.** If the upper and lower bounds share the same function \(g(n)\), conclude \(\Theta(g(n))\).
6. **If they do not match yet, refine.** Perhaps the upper bound is too loose, the lower bound is too weak, or the problem needs another parameter.
7. **Check assumptions.** Ensure both bounds use the same model, encoding, input size, and case.
8. **Write a conditional conclusion.** State clearly the asymptotic order and the scope to which the proof applies.

A helpful approach is to preserve the exact counting expression before simplifying. For example, from:

\[
T(n)=\sum_{i=1}^{n}i
\]

we can find both bounds directly, rather than only estimating with a large upper bound.

## 15. Common mistakes

- **Treating \(O(g(n))\) as a tight bound.** Big-O only requires an upper bound; it can be loose.
- **Using \(O(n^3)\) when \(\Theta(n^2)\) has already been proved.** The \(O(n^3)\) bound is true yet loses important information.
- **Concluding \(\Theta\) from one side.** Both \(O(g(n))\) and \(\Omega(g(n))\) are needed.
- **Combining two bounds of different orders.** \(O(n^2)\) and \(\Omega(n)\) do not uniquely determine the growth order.
- **Combining bounds of best case and worst case.** Two different cost functions cannot be used as the two sides of the same \(\Theta\) proof.
- **Forgetting the factor must be constant.** One cannot treat \(\log n\) as a constant when claiming \(n^2/\log n\) is a lower bound of \(\Theta(n^2)\).
- **Ignoring the threshold \(n_0\).** An inequality does not need to hold for all small inputs, yet must hold from a fixed threshold onward.
- **Finding a lower bound just by glancing at source code.** One must prove the algorithm actually has to perform that number of operations on a valid family of inputs.
- **Using a problem lower bound in the wrong model.** A lower bound in the comparison model does not automatically apply to every model of computation.
- **Failing to state the quantity being counted.** Number of comparisons, number of RAM operations, and actual running time are different resources.

## 16. Self-check exercises

### Exercise 1: Identifying loose bounds

Given \(f(n)=6n+10\). Which conclusions are true?

- \(f(n)\in O(n)\).
- \(f(n)\in O(n^2)\).
- \(f(n)\in\Theta(n)\).
- \(f(n)\in\Theta(n^2)\).

**Solution.** The first three conclusions are true. We have \(6n\le f(n)\) and \(f(n)\le16n\) for \(n\ge1\), so \(f(n)\in\Theta(n)\). Since \(n\le n^2\), the function also belongs to \(O(n^2)\). The conclusion \(\Theta(n^2)\) is false because \(f(n)/n^2\to0\).

### Exercise 2: Is it enough to conclude \(\Theta\)?

Given \(f(n)\in O(n^2)\) and \(f(n)\in\Omega(n\log n)\). Can we conclude \(f(n)\in\Theta(n^2)\)?

**Solution.** No. The two bounds have different orders. The function \(n\log n\) satisfies both conditions yet does not belong to \(\Theta(n^2)\).

### Exercise 3: Finding \(\Theta\) for a triangular loop

An outer loop runs \(n\) times. On the \(i\)-th iteration, the inner loop runs \(i\) times. Determine the total number of times the inner body executes.

**Solution.**

\[
T(n)=\sum_{i=1}^{n}i=\frac{n(n+1)}2.
\]

For \(n\ge1\):

\[
\frac12n^2\le T(n)\le n^2.
\]

Therefore \(T(n)\in\Theta(n^2)\).

### Exercise 4: Using ratio limits

Given \(f(n)=n^2+5n\), \(g(n)=n^2\). Determine the asymptotic relationship.

**Solution.**

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}
=
\lim_{n\to\infty}\left(1+\frac5n\right)=1.
\]

The limit is a finite positive constant, so \(f(n)\in\Theta(g(n))=\Theta(n^2)\).

### Exercise 5: Algorithm bound and problem bound

A comparison-based sorting algorithm has worst-case time \(O(n\log n)\) on \(n\) distinct keys. The lower bound of the sorting problem in the comparison model is \(\Omega(n\log n)\). Is this enough to conclude the algorithm has worst-case time \(\Theta(n\log n)\)?

**Solution.** Yes. The algorithm is assumed to be correct, comparison-based, and processing \(n\) distinct keys, so the lower bound of the problem in the comparison model also applies to it. We have an upper bound \(O(n\log n)\) and a lower bound \(\Omega(n\log n)\) for the same worst-case time. Combining both sides, the worst-case time is \(\Theta(n\log n)\).

### Exercise 6: Loose upper bound in a report

A program is proved to take \(\Theta(n\log n)\) time. The writer only reports \(O(n^2)\). Is this statement true, and what information is lost?

**Solution.** The statement \(O(n^2)\) is true because \(n\log n=O(n^2)\). However, it loses the information that the time grows at order \(n\log n\), which is lower than quadratic. When comparing algorithms or predicting large-scale behavior, report the tight bound \(\Theta(n\log n)\) if it has already been proved.

## 17. Conclusion

A Big-O upper bound can be true yet loose because the definition only requires the function to be bounded above from a sufficiently large threshold onward. A function can belong to many Big-O classes, yet only some classes closely reflect its growth order. To conclude \(\Theta(g(n))\), both an upper bound \(O(g(n))\) and a lower bound \(\Omega(g(n))\) must be proved for the same cost function.

Tight bounds can be found by identifying the dominant term, examining ratio limits, sandwiching between two expressions of the same order, or directly counting operations. For loops, sums, and recurrences, build both sides instead of stopping at a convenient estimate. Finally, always keep the input case, model of computation, and measured resource consistent so that the \(\Theta\) conclusion is genuinely meaningful.
