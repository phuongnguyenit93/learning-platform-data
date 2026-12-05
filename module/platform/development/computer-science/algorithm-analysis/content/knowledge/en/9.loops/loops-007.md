# Harmonic sums from index-dependent step sizes

In a nested loop, the number of runs of the inner loop need not be the same across every outer loop iteration. If the step size of the inner loop depends on the current outer loop index, each iteration may execute roughly \(n/i\) times. Summing the execution counts over all values \(i\) yields the harmonic sum:

\[
H_n=\sum_{i=1}^{n}\frac1i.
\]

This sum grows as \(\log n\), so a loop with an index-dependent step size can produce \(\Theta(n\log n)\) total time, even though looking at individual outer iterations shows the iteration count shrinking. This lesson shows how to count iterations accurately, convert counting into a sum, prove upper and lower bounds, and then extend to step sizes of other forms.

## 1. Learning objectives

After this lesson, you can:

- Recognize loops whose step size depends on the outer loop index.
- Accurately count the number of iterations of a loop level with a fixed step size within each outer iteration.
- Convert iteration counts into a harmonic-form sum.
- Prove \(H_n=\Theta(\log n)\) by integral comparison.
- Prove the sum \(\sum_{i=1}^{n}\lfloor n/i\rfloor\) has order \(\Theta(n\log n)\).
- Distinguish an index-dependent step size from a multiplicative step based on the current value.
- Analyze variants with step sizes proportional to \(i\) or \(i^p\).
- Identify when the \(\Theta(n\log n)\) bound no longer holds because the stopping condition or loop body cost changes.
- Present counting arguments with floor, ceiling, and boundary cases.

## 2. Loop pattern that generates a harmonic sum

Consider the pseudocode:

~~~text
for i = 1 to n:
    j = i
    while j <= n:
        do_constant_work()
        j = j + i
~~~

The outer loop successively takes values \(i=1,2,\ldots,n\). Once \(i\) is fixed, the inner loop starts at \(j=i\) and increases \(j\) by exactly \(i\) each time.

The values of \(j\) during the \(i\)-th outer iteration are:

\[
i,2i,3i,\ldots,ki
\]

subject to \(ki\le n\). The largest positive integer \(k\) satisfying that condition is:

\[
k=\left\lfloor\frac ni\right\rfloor.
\]

Therefore, the outer iteration with index \(i\) executes the inner body exactly \(\lfloor n/i\rfloor\) times.

The total number of inner body executions is:

\[
T(n)=
\sum_{i=1}^{n}
\left\lfloor\frac ni\right\rfloor.
\]

If each inner body execution has constant cost, the running time has the same order as this sum.

### 2.1. Counting table for a small input

For \(n=12\), the inner loop iteration counts at each outer iteration are as follows:

| Outer index \(i\) | Values of \(j\) | Iteration count |
|---:|---|---:|
| 1 | 1, 2, 3, ..., 12 | 12 |
| 2 | 2, 4, 6, 8, 10, 12 | 6 |
| 3 | 3, 6, 9, 12 | 4 |
| 4 | 4, 8, 12 | 3 |
| 5 | 5, 10 | 2 |
| 6 | 6, 12 | 2 |
| 7 | 7 | 1 |
| 8 | 8 | 1 |
| 9 | 9 | 1 |
| 10 | 10 | 1 |
| 11 | 11 | 1 |
| 12 | 12 | 1 |

Total number of iterations:

\[
12+6+4+3+2+2+1+1+1+1+1+1=35.
\]

The table shows that the iteration count decreases as \(i\) grows. However, one cannot take only the first or last iteration's count to represent the entire loop. The counts of all iterations must be summed.

### 2.2. Why does \(n/i\) appear?

In the outer iteration with index \(i\), each step of the inner loop jumps over \(i\) units. The interval from \(i\) to \(n\) therefore contains approximately \(n/i\) steps.

The exact iteration count uses the floor function:

\[
\left\lfloor\frac ni\right\rfloor.
\]

When finding asymptotic order, the floor usually does not change the growth rate, yet that fact must be proven using upper and lower bounds.

## 3. The harmonic sum

The \(n\)-th harmonic sum is defined as:

\[
H_n=\sum_{i=1}^{n}\frac1i
=1+\frac12+\frac13+\cdots+\frac1n.
\]

The terms decrease, yet the sum does not converge to a constant. It grows slowly, logarithmically.

For all \(n\ge1\), we have the bounds:

\[
\boxed{
\ln(n+1)\le H_n\le1+\ln n
}
\]

Therefore:

\[
\boxed{H_n=\Theta(\log n)}.
\]

Here \(\log\) can use any fixed base greater than 1, because changing the base only multiplies by a constant.

### 3.1. Lower bound proof via integrals

Consider the function:

\[
f(x)=\frac1x.
\]

The function is positive and decreasing on \([1,+\infty)\). For each integer \(i\ge1\), on the interval \([i,i+1]\), we have:

\[
\frac1x\le\frac1i.
\]

Integrating both sides over that interval:

\[
\int_i^{i+1}\frac1x\,dx
\le\frac1i.
\]

Summing the inequalities from \(i=1\) to \(n\):

\[
\int_1^{n+1}\frac1x\,dx
\le
\sum_{i=1}^{n}\frac1i.
\]

It follows that:

\[
\ln(n+1)\le H_n.
\]

Since \(\ln(n+1)=\Theta(\log n)\), this gives an \(\Omega(\log n)\) lower bound.

### 3.2. Upper bound proof via integrals

For \(i\ge2\), on the interval \([i-1,i]\), because \(1/x\) is decreasing:

\[
\frac1i\le\frac1x.
\]

Integrating over that interval:

\[
\frac1i\le
\int_{i-1}^{i}\frac1x\,dx.
\]

Summing from \(i=2\) to \(n\):

\[
\sum_{i=2}^{n}\frac1i
\le
\int_1^n\frac1x\,dx.
\]

Adding the first term:

\[
H_n
\le
1+\int_1^n\frac1x\,dx
=1+\ln n.
\]

Hence \(H_n=O(\log n)\).

Combining the upper and lower bounds:

\[
\ln(n+1)\le H_n\le1+\ln n
\]

so \(H_n=\Theta(\log n)\).

## 4. Proving the total iteration count is \(\Theta(n\log n)\)

We already have:

\[
T(n)=\sum_{i=1}^{n}
\left\lfloor\frac ni\right\rfloor.
\]

To find the asymptotic order, we prove both sides.

### 4.1. Upper bound

For every real number \(x\):

\[
\lfloor x\rfloor\le x.
\]

Applying this to each term:

\[
\begin{aligned}
T(n)
&=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor\\
&\le\sum_{i=1}^{n}\frac ni\\
&=n\sum_{i=1}^{n}\frac1i\\
&=nH_n.
\end{aligned}
\]

Since \(H_n=O(\log n)\), it follows that:

\[
T(n)=O(n\log n).
\]

### 4.2. Lower bound

For every \(x\ge1\), we have:

\[
\lfloor x\rfloor\ge\frac x2.
\]

Indeed, if \(1\le x<2\), the left-hand side is 1 and is greater than or equal to \(x/2\). If \(x\ge2\), we have \(\lfloor x\rfloor\ge x-1\ge x/2\).

For \(1\le i\le n\), we have \(n/i\ge1\), so:

\[
\left\lfloor\frac ni\right\rfloor
\ge\frac{n}{2i}.
\]

Summing from \(i=1\) to \(n\):

\[
\begin{aligned}
T(n)
&\ge\sum_{i=1}^{n}\frac{n}{2i}\\
&=\frac n2H_n.
\end{aligned}
\]

Since \(H_n=\Omega(\log n)\), it follows that:

\[
T(n)=\Omega(n\log n).
\]

### 4.3. Conclusion

We have both bounds:

\[
T(n)=O(n\log n)
\]

and:

\[
T(n)=\Omega(n\log n).
\]

Therefore:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

This result assumes the inner body has cost \(\Theta(1)\), the outer loop runs from 1 to \(n\), and the step size of the inner loop equals the current outer iteration's index \(i\).

## 5. A variant starting from 0

Consider the code:

~~~text
for i = 1 to n:
    j = 0
    while j < n:
        do_constant_work()
        j = j + i
~~~

In the outer iteration with index \(i\), the values of \(j\) are:

\[
0,i,2i,\ldots,ki
\]

with \(ki<n\). The iteration count is:

\[
\left\lceil\frac ni\right\rceil.
\]

Total number of iterations:

\[
T_0(n)=\sum_{i=1}^{n}\left\lceil\frac ni\right\rceil.
\]

For \(x>0\):

\[
x\le\lceil x\rceil\le x+1.
\]

Therefore:

\[
nH_n
\le T_0(n)
\le nH_n+n.
\]

Since \(nH_n=\Theta(n\log n)\) and \(n=O(n\log n)\), we have:

\[
T_0(n)=\Theta(n\log n).
\]

Starting from 0 and using the less-than-\(n\) condition changes the exact iteration count, yet does not change the asymptotic order.

## 6. Step sizes proportional to the outer index

The step size does not have to equal \(i\) exactly. If the step size is a constant multiple of \(i\), the harmonic sum still appears.

Consider:

~~~text
for i = 1 to n:
    j = i
    while j <= n:
        do_constant_work()
        j = j + 3 * i
~~~

In the \(i\)-th outer iteration, the values of \(j\) are:

\[
i,4i,7i,10i,\ldots
\]

The largest non-negative integer \(k\) satisfying:

\[
i+3ki\le n.
\]

Thus, the exact iteration count is:

\[
\left\lfloor\frac{n-i}{3i}\right\rfloor+1.
\]

This expression has order \(\Theta(n/i)\): when \(i\) is a fixed fraction of \(n\), both are positive constants; when \(i\) is smaller, the iteration count is proportional to \(n/i\). Summing over outer iterations gives a sum of the form:

\[
\sum_{i=1}^{n}\Theta\left(\frac ni\right)
=\Theta(nH_n)
=\Theta(n\log n).
\]

In general, if step size \(d(i)\) satisfies:

\[
d(i)=\Theta(i)
\]

and the inner loop traverses an interval of length \(\Theta(n)\), the iteration count at iteration \(i\) has order \(\Theta(n/i)\). The total time is \(\Theta(n\log n)\) when the loop body has constant cost and the corresponding stopping conditions hold.

### 6.1. Step size is \(i+c\)

For a constant \(c\ge0\), the step size \(d(i)=i+c\) still has order \(\Theta(i)\) when \(i\) is sufficiently large. The iteration count at iteration \(i\), starting at \(j=i\), is:

\[
\left\lfloor\frac{n-i}{i+c}\right\rfloor+1.
\]

A fixed number of initial iterations with small indices each contribute \(O(n)\), so their sum is \(O(n)\). For the remaining iterations, the iteration count has order \(\Theta(n/i)\). Because:

\[
\sum_{i=i_0}^{n}\frac ni=\Theta(n\log n)
\]

for any fixed threshold \(i_0\ge1\), the total iteration count remains \(\Theta(n\log n)\).

### 6.2. Step size with a coefficient depending on \(n\)

If the step size is \(d(i,n)=n+i\), then the step size is already at least \(n\). The inner loop may run only once or not at all, depending on the start point and stopping condition.

In that case, one cannot replace the step size with \(i\) to apply the harmonic sum. One must rewrite the iteration count from the actual stopping condition.

## 7. Generalization with step size \(i^p\)

A useful extension is letting the step size grow as a power of the outer index.

Suppose in outer iteration \(i\), the inner loop starts at a positive integer \(d_i\), increments by \(d_i\) each time, and:

\[
d_i=\Theta(i^p)
\]

with fixed \(p\ge0\). When \(d_i\le n\), the exact iteration count is:

\[
\left\lfloor\frac{n}{d_i}\right\rfloor.
\]

If \(d_i>n\), that iteration does not execute the inner loop. The total iteration count is:

\[
S_p(n)=\sum_{\substack{1\le i\le n\\d_i\le n}}
\left\lfloor\frac{n}{d_i}\right\rfloor,
\]

with \(d_i=\Theta(i^p)\). The hidden constants in \(\Theta\) notation remain fixed as \(n\) grows.

Main cases:

| Step size form | Typical total iteration sum | Asymptotic order |
|---|---|---|
| \(d_i=\Theta(1)\) | \(\sum \Theta(n)\) | \(\Theta(n^2)\) |
| \(d_i=\Theta(i^p)\), \(0\le p<1\) | \(\sum \Theta(n/i^p)\) | \(\Theta(n^{2-p})\) |
| \(d_i=\Theta(i)\) | \(nH_n\) | \(\Theta(n\log n)\) |
| \(d_i=\Theta(i^p)\), \(p>1\) | Iterations with \(i\lesssim n^{1/p}\) | \(\Theta(n)\) |

### 7.1. Case \(0\le p<1\)

Since \(d_i=\Theta(i^p)\), there exist positive constants \(a,b\) and a fixed threshold \(i_0\) such that \(a i^p\le d_i\le b i^p\) for all \(i\ge i_0\). When \(0\le p<1\), for \(i_0\le i\le n\):

\[
\frac{n}{d_i}\ge\frac{n}{b i^p}
\ge\frac{n^{1-p}}{b}.
\]

The right-hand side grows unboundedly with \(n\), so for sufficiently large \(n\), every iteration \(i_0\le i\le n\) has \(d_i\le n\), and the floor only changes the expression by a constant factor. Therefore:

\[
\left\lfloor\frac{n}{d_i}\right\rfloor
=\Theta\left(\frac{n}{i^p}\right)
\]

over this index range.

We need to evaluate:

\[
n\sum_{i=1}^{n}\frac1{i^p}.
\]

For \(0\le p<1\), the sum of reciprocal powers has order:

\[
\sum_{i=1}^{n}\frac1{i^p}
=\Theta(n^{1-p}).
\]

Indices smaller than \(i_0\) contribute only \(O(n)\), lower than the \(n^{2-p}\) order. Therefore:

\[
S_p(n)=\Theta(n^{2-p}).
\]

When \(p=0\), the step size is constant and the result becomes \(\Theta(n^2)\). As \(p\) approaches 1 from below, the order approaches the \(n\log n\) form.

### 7.2. Case \(p=1\)

For \(p=1\), there exist constants \(a,b>0\) such that \(ai\le d_i\le bi\) for sufficiently large \(i\). We can increase \(b\) to ensure \(b\ge1\). We examine both sides.

Upper bound: for every iteration with \(d_i\le n\):

\[
\left\lfloor\frac{n}{d_i}\right\rfloor
\le\frac{n}{a i}.
\]

The small indices excluded from \(ai\le d_i\) are finite in number and each contributes \(O(n)\). Therefore:

\[
S_1(n)\le O(n)+\frac na H_n
=O(n\log n).
\]

Lower bound: for \(i\le n/(2b)\) and sufficiently large \(i\), we have \(d_i\le bi\le n/2\). Hence \(n/d_i\ge2\), so:

\[
\left\lfloor\frac{n}{d_i}\right\rfloor
\ge\frac{n}{2d_i}
\ge\frac{n}{2bi}.
\]

Summing over indices from a fixed threshold up to \(\lfloor n/(2b)\rfloor\):

\[
S_1(n)
\ge
\frac{n}{2b}
\sum_{i=i_0}^{\lfloor n/(2b)\rfloor}\frac1i
=\Omega(n\log n).
\]

Combining both sides:

\[
S_1(n)=\Theta(n\log n).
\]

This is the harmonic sum case.

### 7.3. Case \(p>1\)

Upper bound, using \(d_i\ge a i^p\) for sufficiently large indices, while counting finitely many small indices separately:

\[
S_p(n)
\le
O(n)+\frac na\sum_{i=1}^{n}\frac1{i^p}
\le
O(n)+\frac na\sum_{i=1}^{\infty}\frac1{i^p}.
\]

Since \(p>1\), the series of reciprocal powers converges, so the infinite sum is a constant. Therefore:

\[
S_p(n)=O(n).
\]

The lower bound comes from iteration \(i=1\), which has \(d_1=\Theta(1)\) and \(\Theta(n)\) iterations. Hence:

\[
S_p(n)=\Omega(n).
\]

Combining:

\[
S_p(n)=\Theta(n).
\]

This shows that when the step size grows faster than linearly in the outer index, the total work of the inner loop can drop to linear order.

## 8. Distinguishing additive steps from multiplicative steps

The following two loops follow different patterns:

~~~text
j = i
while j <= n:
    do_constant_work()
    j = j + i
~~~

and:

~~~text
j = i
while j <= n:
    do_constant_work()
    j = 2 * j
~~~

In the first snippet, the additive step is \(i\), so the values of \(j\) form an arithmetic progression:

\[
i,2i,3i,\ldots
\]

The iteration count is \(\Theta(n/i)\).

In the second snippet, the value of \(j\) doubles after each iteration:

\[
i,2i,4i,8i,\ldots
\]

The iteration count is:

\[
\Theta\left(\log\frac ni\right)
\]

when \(i\le n\).

If the second snippet is placed inside an outer loop \(i=1,\ldots,n\), the total iteration count is:

\[
\sum_{i=1}^{n}\Theta\left(\log\frac ni+1\right).
\]

This sum has order \(\Theta(n)\), because:

\[
\sum_{i=1}^{n}\log\frac ni
=
n\log n-\log(n!)
=\Theta(n)
\]

by Stirling's formula or integral comparison.

Therefore, do not see variable \(i\) in an update statement and conclude a harmonic sum exists. One must determine whether the variable is increased additively by an amount or multiplied by a factor.

## 9. Interpretation via divisible pairs

The sum:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
\]

also has a combinatorial interpretation.

For each \(i\), there are \(\lfloor n/i\rfloor\) positive multiples of \(i\) not exceeding \(n\):

\[
i,2i,3i,\ldots.
\]

Hence \(T(n)\) counts the number of pairs of positive integers \((i,k)\) satisfying:

\[
1\le i\le n,\qquad 1\le k,\qquad ik\le n.
\]

Equivalently, it counts the number of pairs \((i,j)\) such that:

\[
1\le i\le j\le n,\qquad i\mid j.
\]

This perspective is useful in programs that enumerate multiples, factor divisors, or traverse pairs with a divisibility relation.

For example, if for each number \(i\) a program iterates through all multiples of \(i\) not exceeding \(n\), the total number of traversals is \(\Theta(n\log n)\). This is the exact same count as a loop with step size \(j\mathrel{+}=i\).

## 10. When the loop body does not have constant cost

The results above assume each run of the inner body has cost \(\Theta(1)\). If the cost depends on \(i\), \(j\), or data state, that cost must be included in the sum.

Suppose the cost of the inner body in outer iteration \(i\) is \(w(i)\), independent of \(j\). Then:

\[
T(n)=
\sum_{i=1}^{n}
w(i)\left\lfloor\frac ni\right\rfloor.
\]

For example, if \(w(i)=i\), we have:

\[
T(n)=
\sum_{i=1}^{n}
i\left\lfloor\frac ni\right\rfloor.
\]

Since:

\[
i\left\lfloor\frac ni\right\rfloor
\le n,
\]

we get \(T(n)\le n^2\). Meanwhile, for every \(i\le n/2\), the term has size at least a constant times \(n\), so the sum has lower bound \(\Omega(n^2)\). Therefore \(T(n)=\Theta(n^2)\).

If the body cost depends on both \(i\) and \(j\), one must write:

\[
T(n)=
\sum_{i=1}^{n}
\sum_{\substack{j=i,\,2i,\ldots\\j\le n}}
w(i,j).
\]

Only then should one choose an appropriate method to bound the sum.

## 11. Procedure for analyzing a loop with index-dependent step sizes

The following procedure can be used to avoid guessing growth order from code appearance:

1. **Identify the outer loop variable.** Record the value domain of index \(i\) and the outer iteration count.
2. **Fix one outer iteration.** Treat \(i\) as a constant while analyzing the inner loop.
3. **Write the value sequence of the inner loop variable.** Identify the start value, step size, and stopping condition.
4. **Solve the stopping inequality.** Find the largest or smallest integer satisfying the condition.
5. **Count the exact number of iterations.** Use floor or ceiling matching the loop condition.
6. **Set up the sum over the outer index.** Add the iteration counts across all iterations.
7. **Separate the loop body cost.** If the body does not have constant cost, multiply or add the corresponding cost.
8. **Find an upper bound.** One can use \(\lfloor x\rfloor\le x\), the harmonic sum, or integral comparison.
9. **Find a lower bound.** Choose a sufficiently large index range or use \(\lfloor x\rfloor\ge x/2\) when \(x\ge1\).
10. **Conclude the asymptotic order.** Write \(\Theta\) only when both bounds have the same order.
11. **Check boundary conditions.** The step size must be positive for the loop to progress; examine \(n=0\) or \(n=1\) separately if needed.

## 12. Common errors

- **Multiplying the outer iteration count by the maximum inner iteration count.** This often yields \(O(n^2)\), which is too loose because the inner count shrinks with \(i\).
- **Using \(n/i\) as the exact iteration count.** The exact count usually involves floor or ceiling.
- **Forgetting to sum over all values of \(i\).** The cost of one outer iteration is not the cost of the entire algorithm.
- **Treating the harmonic sum as constant.** \(H_n\) grows unboundedly and has order \(\Theta(\log n)\).
- **Concluding \(\Theta(n\log n)\) solely from an upper bound.** A lower bound must also be proven.
- **Confusing additive steps with multiplicative steps.** Update \(j=j+i\) produces an arithmetic progression; update \(j=2j\) produces a geometric progression.
- **Allowing a step size of 0.** The loop may never reach the stopping condition.
- **Ignoring the inequality sign of the stopping condition.** Conditions \(j<n\) and \(j\le n\) can produce iteration counts differing by one.
- **Keeping the same conclusion when the loop body has varying cost.** The cost of each execution must be included.
- **Applying the harmonic sum formula when the step size is not proportional to \(i\).** If the step size is \(i^p\), the corresponding sum of reciprocal powers must be evaluated.
- **Failing to identify which variable is held fixed.** Within an outer iteration, the step \(i\) is fixed; if the inner loop modifies \(i\) itself, the analysis model must differ.

## 13. Self-check exercises

### Exercise 1: Counting iterations

Consider the code:

~~~text
for i = 1 to n:
    j = i
    while j <= n:
        work()
        j = j + i
~~~

Write the sum of the number of inner loop body executions.

**Solution.** For each \(i\), variable \(j\) takes the values \(i,2i,\ldots,ki\) with \(ki\le n\). Hence there are \(\lfloor n/i\rfloor\) iterations. The sum is:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor.
\]

### Exercise 2: Finding the asymptotic order

Use the harmonic sum to prove that the sum in Exercise 1 has order \(\Theta(n\log n)\).

**Solution.** Upper bound:

\[
T(n)\le nH_n=O(n\log n).
\]

Since \(n/i\ge1\), we have \(\lfloor n/i\rfloor\ge n/(2i)\). Thus:

\[
T(n)\ge\frac n2H_n=\Omega(n\log n).
\]

Hence \(T(n)=\Theta(n\log n)\).

### Exercise 3: Changing the starting point

The inner loop starts from \(j=0\), runs while \(j<n\), and increments \(j\) by \(i\). What is the iteration count in outer iteration \(i\)?

**Solution.** The values are \(0,i,2i,\ldots,ki<n\). The iteration count is:

\[
\left\lceil\frac ni\right\rceil.
\]

The sum still has order \(\Theta(n\log n)\), because:

\[
nH_n\le
\sum_{i=1}^{n}\left\lceil\frac ni\right\rceil
\le nH_n+n.
\]

### Exercise 4: Doubling step size

In each outer iteration \(i\), the inner loop starts at \(j=i\), then multiplies \(j\) by 2 until \(j>n\). What order is the inner loop's iteration count?

**Solution.** The values are \(i,2i,4i,\ldots\). After \(k\) steps, the value is \(2^ki\). The continuation condition is \(2^ki\le n\), so the iteration count is \(\Theta(\log(n/i)+1)\). This is a geometric-progression problem, different from the additive step \(i\).

### Exercise 5: Quadratic step size

Suppose in outer iteration \(i\), the inner loop step size is \(i^2\), and the iteration count has the form \(\lfloor n/i^2\rfloor\). Prove the sum has order \(\Theta(n)\).

**Solution.** Upper bound:

\[
\sum_{i=1}^{n}\left\lfloor\frac n{i^2}\right\rfloor
\le n\sum_{i=1}^{\infty}\frac1{i^2}
=O(n),
\]

because the reciprocal-squares series converges. The lower bound comes from the term \(i=1\), equal to \(n\), so the sum is \(\Omega(n)\). Combining both sides, the sum is \(\Theta(n)\).

### Exercise 6: Index-dependent loop body cost

For the loop in Exercise 1, suppose each body execution has cost \(i\). Write the cost sum and find an asymptotic bound.

**Solution.**

\[
T(n)=\sum_{i=1}^{n}i\left\lfloor\frac ni\right\rfloor.
\]

Each term does not exceed \(n\), so \(T(n)\le n^2\). For \(1\le i\le n/2\), we have \(n/i\ge2\) and:

\[
i\left\lfloor\frac ni\right\rfloor
\ge i\frac{n}{2i}
=\frac n2.
\]

There are \(\Theta(n)\) such indices, so \(T(n)=\Omega(n^2)\). Conclusion:

\[
T(n)=\Theta(n^2).
\]

### Exercise 7: Identifying an analysis error

An analyst claims that the outer loop runs \(n\) times, each time the inner loop runs at most \(n\) times, so the algorithm takes \(\Theta(n^2)\) time. Why is this conclusion not right?

**Solution.** That argument only gives an \(O(n^2)\) upper bound. It does not prove an \(\Omega(n^2)\) lower bound, and ignores that the inner loop's iteration count depends on \(i\). With step size \(j\mathrel{+}=i\), the exact sum is \(\sum_i\lfloor n/i\rfloor\), which has order \(\Theta(n\log n)\).

## 14. Conclusion

When the inner loop's step size depends on the outer loop index, the iteration count of each iteration can decrease inversely with that index. With step size equal to \(i\), the iteration count is \(\lfloor n/i\rfloor\), so the total number of inner body executions is:

\[
\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
=\Theta(nH_n)
=\Theta(n\log n).
\]

To analyze correctly, fix the outer index, solve the stopping condition to count iterations accurately, and then sum over all iterations. The harmonic sum appears when the iteration count has the form \(n/i\); other step sizes can produce sums of reciprocal powers or geometric sums. Always check the starting point, stopping condition, positivity of the step size, and loop body cost before concluding the time order.
