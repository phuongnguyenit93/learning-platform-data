# Convergence loops and data-dependent stopping conditions

Many algorithms do not know in advance how many iterations they will need to execute. They keep updating state until the data satisfies some condition: the error is small enough, two endpoints are close enough, the remainder equals zero, no further improvement occurs, or no more elements remain to process. These are **convergence loops** or loops with data-dependent stopping conditions.

Unlike loops that run exactly \(n\) times, the iteration count of this type of loop depends on input values, intermediate states, stopping thresholds, and update rules. To analyze time, we must answer two separate questions: is the algorithm guaranteed to stop, and if it stops, how many iterations does it need?

This lesson belongs to **Computer Science Algorithm Analysis**, focusing on analyzing correctness, time, and memory by input scale. We will model state across iterations, distinguish convergence from finite termination, prove stopping conditions using progress quantities, estimate iteration counts from error bounds, and analyze examples such as bisection, Newton's method, and Euclid's algorithm.

After this lesson, you can:

- Describe a data-dependent loop using state and stopping conditions.
- Distinguish a sequence converging to a limit from an algorithm that genuinely terminates.
- Use a variant function or decreasing integer quantity to prove a loop stops.
- Compute iteration counts when error decreases additively or by a fixed ratio.
- Analyze loops stopping by absolute, relative, or residual thresholds.
- Separate iteration count from per-iteration cost and clearly state input parameters affecting complexity.

## 1. Modeling data-dependent loops

Let \(x_k\) be the algorithm's state after \(k\) updates. The state can be a number, a vector, a search interval, a candidate set, or a data structure.

A general loop has the form:

~~~text
state = initial_state(input)

while not stop_condition(state, input):
    state = update(state, input)

return state
~~~

The update rule determines the next state:

\[
x_{k+1}=F(x_k,\text{input}).
\]

The stopping condition is a predicate depending on state and possibly directly on the input:

\[
P(x_k,\text{input})=\text{true}.
\]

The number of loop body executions is the smallest integer \(N\geq0\) such that the stopping condition holds at the corresponding state. If the stopping condition holds initially, \(N=0\). If it never holds, the algorithm does not terminate.

The general cost is:

\[
T(\text{input})
=
\sum_{k=0}^{N-1} C(x_k,\text{input})
+
C_{\text{init}}+C_{\text{final}},
\]

where \(C(x_k,\text{input})\) is the cost of one update iteration, while the last two terms represent initialization and result-returning costs.

If each iteration costs \(\Theta(1)\), time usually has the same order as \(N\). If each iteration scans data, performs big-integer arithmetic, or updates a data structure, per-iteration costs must be summed.

### Example: looping until the residual is small enough

~~~text
x = initial_value
while abs(x) > epsilon:
    x = update(x)
return x
~~~

The iteration count depends on:

- The initial value of \(x\).
- The update rule.
- The error threshold \(\epsilon\).
- How abs and update are computed in the machine model.

Therefore, the analysis result can be \(T(x_0,\epsilon)\), not just \(T(n)\). If the input also has size \(n\), a multi-parameter expression \(T(n,\epsilon)\) may be needed.

## 2. Distinguishing convergence and finite termination

These two concepts are related yet not synonymous.

**Convergence** is a property of a sequence of states. For example, \(x_k\to L\) means the states approach the limit \(L\) as \(k\) grows without bound.

**Finite termination** means that after finitely many iterations, the program's stopping condition becomes true and the algorithm exits the loop.

A sequence can converge without ever reaching the exact limit. Example:

\[
x_{k+1}=\frac{x_k}{2},\qquad x_0=1.
\]

We have:

\[
x_k=\frac{1}{2^k}.
\]

The sequence converges to \(0\), yet \(x_k>0\) for every finite \(k\). Consequently, the loop:

~~~text
x = 1
while x != 0:
    x = x / 2
~~~

does not terminate in exact real arithmetic.

If the condition is replaced with:

~~~text
while x > epsilon:
    x = x / 2
~~~

with \(\epsilon>0\), the loop will terminate after finitely many iterations, because \(x_k\) eventually becomes less than or equal to \(\epsilon\).

### Three questions to keep separate

1. **Does it make progress?** Does the state move in the desired direction or can it get stuck?
2. **Does it converge?** Does the sequence of states or errors approach a limit?
3. **Does it stop in finite time?** Is the stopping condition satisfied after finitely many iterations?

Merely proving the error approaches \(0\) is insufficient to prove a loop terminates if the stopping condition requires the error to equal exactly \(0\). Conversely, an algorithm can terminate in finite time without any convergence process, such as a search loop that stops when found or at the end of an array.

## 3. Proving loop termination using a progress quantity

To prove a loop stops, we usually find a progress measure, also called a *variant* or ranking function.

A useful ranking function typically satisfies:

- Its values lie in a well-ordered set, such as non-negative integers.
- Each executed iteration strictly decreases its value.
- While the loop continues, its value stays within the valid domain.

Because there is no infinite strictly decreasing sequence of non-negative integers, the loop must terminate.

### Example: halving a positive integer

~~~text
x = n
while x > 0:
    x = floor(x / 2)
~~~

Choose the ranking function:

\[
V(x)=x.
\]

If \(x>0\), after the update:

\[
x'=\left\lfloor\frac{x}{2}\right\rfloor<x.
\]

Meanwhile \(x'\) remains a non-negative integer. Because \(V(x)\) strictly decreases among non-negative integers, the loop terminates.

We can also compute the iteration count. After \(k\) iterations:

\[
x_k=\left\lfloor\frac{n}{2^k}\right\rfloor.
\]

The loop continues while \(x_k>0\), i.e., \(2^k\leq n\). The iteration count is:

\[
N(n)=\lfloor\log_2 n\rfloor+1
\]

for \(n\geq1\). Therefore:

\[
N(n)=\Theta(\log n).
\]

The ranking function proves termination; the sequence formula quantifies time. The two steps have different goals.

### Strict decrease alone is not enough

If the state is a positive real number and each iteration halves it:

\[
x_{k+1}=x_k/2,
\]

then \(x_k\) strictly decreases and is bounded below by \(0\), yet the loop does not necessarily terminate if the condition requires \(x=0\). The property "decreasing and bounded below" can prove convergence, yet does not guarantee reaching the stop value in finitely many steps.

With real numbers, one needs an additional condition such as a positive threshold \(\epsilon\), a proof that the state hits the exact stopping value, or another finiteness argument.

## 4. Stopping condition by absolute error

In numerical algorithms, we typically have a current estimate \(x_k\) and want the error to be smaller than threshold \(\epsilon\).

If the true root/solution is \(x^*\), the absolute error is:

\[
e_k=|x_k-x^*|.
\]

An ideal stopping condition might be:

\[
e_k\leq\epsilon.
\]

In practice, the algorithm usually does not know \(x^*\), so it may use the residual, interval width, or change between consecutive estimates as a proxy criterion. The relationship between the tested quantity and true error must be proven separately.

### Error decreasing by a fixed ratio

Suppose there exists \(q\) with \(0<q<1\) such that:

\[
e_{k+1}\leq q e_k.
\]

Applying repeatedly:

\[
e_k\leq q^k e_0.
\]

To guarantee \(e_k\leq\epsilon\), it suffices that:

\[
q^k e_0\leq\epsilon.
\]

If \(e_0>\epsilon>0\), taking logarithms:

\[
k\ln q\leq\ln(\epsilon/e_0).
\]

Because \(\ln q<0\), when dividing both sides by \(\ln q\), the inequality direction flips:

\[
k\geq
\frac{\ln(e_0/\epsilon)}{\ln(1/q)}.
\]

Therefore, the required iteration count has the bound:

\[
\boxed{
N=O\left(\log\frac{e_0}{\epsilon}\right)
}
\]

when \(q\) is a constant less than \(1\). If each iteration actually reduces error only by a fixed ratio and does not stop early, the iteration count is usually \(\Theta(\log(e_0/\epsilon))\).

### Example: halving the error

If:

\[
e_{k+1}=\frac{e_k}{2},
\]

then:

\[
e_k=\frac{e_0}{2^k}.
\]

The condition \(e_k\leq\epsilon\) is equivalent to:

\[
k\geq\log_2\frac{e_0}{\epsilon}.
\]

The required iteration count is:

\[
N=
\max\left(
0,\left\lceil\log_2\frac{e_0}{\epsilon}\right\rceil
\right).
\]

This result shows that desired accuracy is also part of the problem size. Reducing \(\epsilon\) tenfold only adds a number of iterations proportional to \(\log 10\), rather than multiplying iterations by ten.

## 5. Stopping condition by relative error

Absolute error is not always suitable. An error of \(10^{-4}\) can be tiny when the solution has magnitude \(10^3\), yet huge when the solution has magnitude \(10^{-8}\).

Relative error typically has the form:

\[
e_{\mathrm{rel}}
=
\frac{|x_k-x^*|}{|x^*|}
\]

when \(x^*\neq0\). If the solution can be zero or close to \(0\), this formula is unstable; a practical form normalizes by a positive scale:

\[
e_{\mathrm{scaled}}
=
\frac{|x_k-x^*|}{\max(1,|x_k|,|x^*|)}.
\]

The stopping condition may require relative error not to exceed \(\epsilon\).

When error shrinks by ratio \(q\), the iteration count still has logarithmic form in the ratio between initial error and threshold. However, one must identify the exact quantity that is shrinking: absolute error, relative error, or residual. They cannot be substituted for one another without proving their relationship.

### Combined absolute and relative criterion

A common criterion in numerical computing is:

\[
|x_{k+1}-x_k|
\leq
\epsilon_{\mathrm{abs}}
+
\epsilon_{\mathrm{rel}}|x_{k+1}|.
\]

where:

- \(\epsilon_{\mathrm{abs}}\) is the absolute tolerance.
- \(\epsilon_{\mathrm{rel}}\) is the relative tolerance.
- The left-hand side measures the change between two consecutive estimates.

This criterion is useful in practice, yet a small change between two iterations does not automatically prove the estimate is near the true solution. The algorithm may be progressing very slowly, stuck due to rounding, or converging to a point that is not the desired solution. A mathematical argument linking the stopping criterion to true error is required.

## 6. Example: the bisection method

Suppose function \(f\) is continuous on interval \([a,b]\), with:

\[
f(a)f(b)<0.
\]

By the intermediate value theorem, at least one root exists in the interval. The bisection method takes the midpoint:

\[
m=\frac{a+b}{2},
\]

then selects the half-interval that still has opposite signs at its endpoints.

After each iteration, the interval width shrinks by half.

~~~text
left = a
right = b

while right - left > epsilon:
    mid = (left + right) / 2

    if f(left) * f(mid) <= 0:
        right = mid
    else:
        left = mid

return (left + right) / 2
~~~

Here, the invariant is that the current interval still contains at least one root, by the hypothesis and update rule. The interval width after \(k\) iterations is:

\[
L_k=\frac{b-a}{2^k}.
\]

Stopping condition:

\[
L_k\leq\epsilon.
\]

It follows that:

\[
\frac{b-a}{2^k}\leq\epsilon
\quad\Longrightarrow\quad
k\geq\log_2\frac{b-a}{\epsilon}.
\]

The required iteration count is:

\[
\boxed{
N=
\max\left(
0,\left\lceil\log_2\frac{b-a}{\epsilon}\right\rceil
\right)
}
\]

and:

\[
N=O\left(\log\frac{b-a}{\epsilon}\right).
\]

If each iteration evaluates \(f(m)\) at cost \(C_f\), total time has the form:

\[
T=
O\left(
C_f\log\frac{b-a}{\epsilon}
\right).
\]

If \(C_f\) depends on data size or numeric bit length, keep that cost in the model.

### Convergence does not mean finding an exact root

Bisection generates nested intervals whose widths approach \(0\). When stopping at \(\epsilon>0\), the algorithm terminates finitely and returns an approximation with controllable positional error. It does not necessarily return an exact root, unless arithmetic or data has special structure.

In floating-point arithmetic, check the case where the midpoint rounds to one of the endpoints. Then the update may fail to shorten the interval. A robust implementation must detect no-progress states or use stopping criteria suited to machine precision.

## 7. Example: Newton's method and quadratic convergence

Newton's method finds a root of \(f(x)=0\) via the update:

\[
x_{k+1}
=
x_k-\frac{f(x_k)}{f'(x_k)}
\]

when the derivative exists and is nonzero.

The loop may stop when the residual is small enough:

\[
|f(x_k)|\leq\epsilon,
\]

or when two consecutive estimates are sufficiently close:

\[
|x_{k+1}-x_k|\leq\epsilon.
\]

These are practical criteria. They are not always equivalent to solution error \(|x_k-x^*|\); the relationship also depends on the derivative and conditioning of the problem.

### Quadratic convergence near a root

If root \(x^*\) is a simple root, \(f\) is sufficiently smooth, and the initial guess is sufficiently close to the root, Newton's method typically has the error property:

\[
e_{k+1}\leq C e_k^2
\]

for a constant \(C>0\) inside an appropriate convergence region.

Taking logarithms of the error:

\[
\ln\frac1{e_{k+1}}
\geq
2\ln\frac1{e_k}-\ln C.
\]

Ignoring the constant once inside the convergence region, accuracy in number of correct digits roughly doubles with each iteration. Therefore, the iteration count to reach error \(\epsilon\) has order:

\[
N=O\left(\log\log\frac1\epsilon\right)
\]

after the initial phase and under the stated convergence assumptions.

This is a very fast rate compared to linear convergence, yet is not a global guarantee for all functions and all starting points. Newton's method can diverge, enter cycles, hit a zero derivative, or move toward an undesired root if conditions are unsuitable.

### Why must assumptions be stated?

Merely writing "Newton's method takes \(O(\log\log(1/\epsilon))\) time" without stating initial conditions and convergence region is too broad. One must clarify:

- Is the root a simple root?
- Does the derivative exist and stay nonzero in the considered region?
- Is the initial point sufficiently close to the root?
- What is the cost of computing \(f\) and \(f'\)?
- Is the stopping criterion based on true error or residual?

Total time is the iteration count times the cost per iteration, plus initialization and checking costs. If evaluating \(f\) and \(f'\) costs \(C_f(n)\) and \(C_{f'}(n)\), the cost per iteration can be:

\[
C_{\mathrm{iter}}(n)
=
\Theta(C_f(n)+C_{f'}(n)).
\]

## 8. Example: Euclid's algorithm for greatest common divisor

Euclid's algorithm computes \(\gcd(a,b)\) for two non-negative integers. When \(b>0\), it updates:

\[
(a,b)\leftarrow(b,a\bmod b).
\]

~~~text
while b != 0:
    r = a mod b
    a = b
    b = r

return a
~~~

Each iteration replaces the current pair with a pair whose second number is the remainder. We have:

\[
0\leq a\bmod b<b
\]

when \(b>0\). Hence, the second number is a non-negative integer and strictly decreases. The loop terminates when the remainder equals \(0\).

### Iteration count bound

In the sequence of remainders, every two steps reduce the value by at least half. Therefore, the number of steps is:

\[
O(\log\min(a,b))
\]

for positive inputs, by the Euclidean division step bound.

This bound can be seen from the fact that input pairs producing the maximum iteration counts relate to consecutive Fibonacci numbers. The \(k\)-th Fibonacci number grows exponentially in \(k\), so only \(O(\log \min(a,b))\) steps are needed to reach the smallest value.

When analyzing under the bit model, integer division does not necessarily have constant cost. When \(a,b\) have at most \(B\) bits, one must also include the cost of division and modulo on \(B\)-bit numbers. A bound on iteration count is not automatically a bound on bit time.

This example has two notable points:

- A decreasing integer ranking function proves the algorithm terminates.
- The decay rate of remainders gives a logarithmic bound on iteration count.

## 9. Loops stopping by data and case analysis

A loop with a data-dependent condition typically has varying iteration counts across inputs of the same size.

Consider linear search:

~~~text
i = 0
while i < n and A[i] != target:
    i = i + 1
~~~

If the target is found at the first position, the loop runs very few iterations. If the target is at the end or absent, the loop can scan the entire array.

For \(n\) elements:

- Best case: \(\Theta(1)\).
- Worst case: \(\Theta(n)\).
- Average case: depends on the distribution of the target's position.

If the position of appearance is uniformly distributed and the target is guaranteed to be present, the expected number of comparisons is:

\[
\frac{n+1}{2}=\Theta(n).
\]

If data usually contains the target near the front, expectation can be smaller. Average time must not be inferred solely from the stopping condition; an input distribution must be specified.

### Data-structure stopping conditions

Some loops terminate when:

- The queue is empty in BFS.
- The stack has no more elements to process.
- No edges or elements satisfy a condition.
- No relaxation step changes any distance.
- The candidate set stops changing.

In these cases, the iteration count depends on the data and state structure. One can use remaining elements, unexamined edges, or a potential function to prove termination and bound total work.

### When states can repeat

If updates can return the algorithm to an already-visited state, the loop can run forever. An iterative algorithm needs a way to prevent cycles, such as marking visited states, decreasing a ranking quantity, or proving an objective function improves along an order that cannot revisit states.

Not every quantity that "seems to make progress" is a termination proof. One must show explicitly that it strictly decreases or has a finite structure guaranteeing no infinite looping.

## 10. Analyzing total time when per-iteration cost varies

Iteration count is only part of complexity. If the \(k\)-th iteration costs \(C_k\), total cost is:

\[
T(n)=\sum_{k=0}^{N(n)-1}C_k.
\]

Several common situations:

| Iteration count | Cost per iteration | Total time |
|---|---|---|
| \(\Theta(\log n)\) | \(\Theta(1)\) | \(\Theta(\log n)\) |
| \(\Theta(\log n)\) | \(\Theta(n)\) | \(\Theta(n\log n)\) |
| \(\Theta(\log n)\) | Proportional to \(2^k\) | Can be \(\Theta(n)\) if geometric sum stops near \(n\) |
| \(\Theta(\log\log n)\) | \(\Theta(n)\) | \(\Theta(n\log\log n)\) |
| Data-dependent \(N(x)\) | \(\Theta(1)\) | \(\Theta(N(x))\) |

For example, a loop iterating until error drops below \(\epsilon\) may need \(O(\log(1/\epsilon))\) iterations. If each iteration performs an \(n\)-element scan, total time is:

\[
O\left(n\log\frac1\epsilon\right).
\]

If each iteration performs an operation on \(B\)-bit numbers, add arithmetic cost in \(B\) under the bit model.

## 11. Choosing an appropriate stopping criterion

A good stopping criterion must both reflect the problem's accuracy requirement and ensure the algorithm can check it in practice.

### 11.1. Stopping by interval width

Used when the algorithm maintains an interval containing the root or answer:

\[
b_k-a_k\leq\epsilon.
\]

One must prove the interval still contains the answer across every update and the width shrinks at a fast enough rate.

### 11.2. Stopping by residual

Used when there is an equation or condition to satisfy:

\[
\|F(x_k)\|\leq\epsilon.
\]

A small residual can indicate an approximate solution, yet the level of solution error also depends on the conditioning of \(F\). If the derivative is near \(0\) or the problem is ill-conditioned, a small residual does not guarantee the solution is close.

### 11.3. Stopping by state change

A common criterion is:

\[
\|x_{k+1}-x_k\|\leq\epsilon.
\]

This criterion is easy to compute yet can stop prematurely if the algorithm progresses very slowly. It can also report small changes due to rounding error while the state has not reached the solution.

### 11.4. Stopping by maximum iterations

In practical systems, a limit \(N_{\max}\) may be set to prevent infinite execution:

~~~text
iteration = 0
while not converged() and iteration < max_iterations:
    update()
    iteration = iteration + 1

if not converged():
    report_non_convergence()
~~~

This limit guarantees the program exits the loop after at most \(N_{\max}\) iterations, yet does not prove convergence. Results must distinguish "converged" from "stopped due to reaching the limit."

## 12. Machine precision and stagnation states

In exact real arithmetic, a quantity can keep changing infinitely many times with shrinking steps. On a computer, floating-point numbers have finite precision.

Several situations can occur:

- Updates smaller than the spacing between representable numbers, causing the new value to equal the old value.
- The midpoint of a bisection interval rounding to one of the endpoints.
- A computed residual equaling \(0\) due to rounding even though the solution is not exact.
- Measured error decreasing and then rising slightly due to accumulated arithmetic error.

Therefore, a numerical loop must account for machine precision and stopping criteria. One can use absolute and relative tolerances, detect unchanged state, or cap iteration counts. However, when stopping due to stagnation or hitting a limit, the program must report the right status so the caller does not mistake it for successful convergence.

## 13. Procedure for analyzing data-dependent loops

When reading a loop without a fixed iteration count, proceed in order:

1. **Identify the state:** which variables determine the next step and stopping condition?
2. **Write the continuation condition:** negate the stopping condition to know when the loop keeps running.
3. **Model the update:** write \(x_{k+1}=F(x_k,\text{input})\).
4. **Find a progress quantity:** pick a strictly decreasing non-negative integer or an error decreasing by a proven rule.
5. **Prove termination:** verify the stopping condition is reached after finitely many steps; if only convergence is proven, check whether the stopping threshold is positive.
6. **Compute iteration count:** solve the inequality for \(k\), or bound the number of steps.
7. **Compute cost per iteration:** include data operations, arithmetic, memory accesses, and I/O if any.
8. **Select the analysis type:** best case, worst case, average over inputs, or expected over random choices.
9. **State full parameters:** \(T(n,\epsilon)\), \(T(a,b)\), or \(T(n,B)\) may be needed, not just a single variable.
10. **Check implementation:** see whether overflow, floating-point error, fixed points, and iteration limits have an impact.

### Reporting template

A clear conclusion can be written as follows:

"For an input of size \(n\), initial error \(e_0\), and threshold \(\epsilon>0\), if each iteration satisfies \(e_{k+1}\leq q e_k\) with constant \(0<q<1\), then the iteration count does not exceed \(O(\log(e_0/\epsilon))\). If the cost per iteration is \(C(n)\), total time is \(O(C(n)\log(e_0/\epsilon))\). The conclusion assumes updates are performed accurately and the error condition has been proven valid."

This phrasing states convergence condition, stopping threshold, per-iteration cost, and assumptions.

## 14. Common errors

**Equating convergence with termination.** A sequence can approach a limit without ever reaching the exact limit in finitely many iterations. Check the actual stopping condition.

**Proving only that a quantity decreases.** A positive real quantity that strictly decreases can still decrease infinitely many times. To prove finite termination, use a strictly decreasing non-negative integer quantity or an equivalent finiteness argument.

**Ignoring the threshold \(\epsilon\).** Iteration count usually depends on required accuracy. If \(\epsilon\) varies with the input, keep it in the time function.

**Using residual as error without proof.** A small residual does not always guarantee the solution is close. Conditions on derivatives, conditioning, or an appropriate error theorem are needed.

**Confusing iteration count with total time.** Each iteration may scan data, perform big-integer division, or update complex structures. Per-iteration costs must be summed.

**Claiming Newton's method always converges quadratically.** Quadratic convergence holds only in a suitable region and under suitable assumptions. Poor starting points or zero derivatives can cause the algorithm to fail.

**Failing to distinguish stopping by success from stopping by limit.** Reaching the error threshold and hitting the maximum iteration count are two different states.

**Ignoring floating-point error.** Updates can round to an unchanged state. A theoretically progressing loop may stagnate on a machine.

**Failing to state the data source.** If iteration count depends on element positions, graph structure, or input distribution, average-case results require corresponding assumptions.

## 15. Self-check exercises

### Exercise 1 — Integer halving

~~~text
x = n
while x > 0:
    x = floor(x / 2)
~~~

Prove the loop terminates and determine the iteration count in terms of \(n\).

**Hint:** Choose \(V(x)=x\) as the ranking function. After \(k\) iterations, \(x_k=\lfloor n/2^k\rfloor\).

### Exercise 2 — Error decreasing by a ratio

An algorithm has error satisfying:

\[
e_{k+1}\leq 0.8e_k.
\]

If the initial error is \(e_0\) and we need \(e_k\leq\epsilon\), find an iteration count bound.

**Hint:**

\[
0.8^k e_0\leq\epsilon
\quad\Longrightarrow\quad
k\geq
\frac{\ln(e_0/\epsilon)}{\ln(1/0.8)}.
\]

### Exercise 3 — Interval bisection

An initial interval has width \(L_0=20\). Each iteration halves the interval. We need width at most \(10^{-3}\). Write the inequality determining the minimum iteration count.

**Hint:**

\[
\frac{20}{2^k}\leq10^{-3}.
\]

It follows that \(k\geq\lceil\log_2(20000)\rceil\).

### Exercise 4 — Convergent yet not stopping exactly

Consider \(x_0=1\), \(x_{k+1}=x_k/3\). Does the sequence converge to \(0\)? Does a loop with condition \(x\neq0\) terminate in exact real arithmetic?

**Answer:** The sequence converges to \(0\), yet \(x_k=3^{-k}>0\) for all finite \(k\), so the loop does not terminate.

### Exercise 5 — Cost per iteration

A loop has iteration count \(\Theta(\log(1/\epsilon))\). Each iteration scans an array of \(n\) elements. Write the total time in terms of \(n\) and \(\epsilon\).

**Answer:**

\[
T(n,\epsilon)=\Theta\left(n\log\frac1\epsilon\right)
\]

if the per-iteration scan cost is \(\Theta(n)\) and the assumptions on iteration count hold.

### Exercise 6 — Newton's method

State at least three assumptions to check before using Newton's quadratic convergence conclusion to estimate iteration count.

**Hint:** Simple root, sufficiently smooth function, nonzero derivative in the considered region, starting point sufficiently close to the root, and the algorithm having entered the convergence region.

### Exercise 7 — Euclid's algorithm

For positive integers \(a,b\), Euclid's algorithm updates \((a,b)\leftarrow(b,a\bmod b)\). Which quantity should be chosen to prove the algorithm terminates?

**Answer:** The second number \(b\), which is a non-negative integer and strictly decreases on each iteration when \(b>0\).

### Exercise 8 — Stopping due to a limit

An algorithm stops when the error is small enough or when it has run 100 iterations. If it exits at the 100th iteration yet the error still exceeds the threshold, can we conclude the algorithm has converged?

**Answer:** No. It stopped due to reaching the iteration limit; a non-converged status must be reported.

## 16. Lesson completion criteria

You have mastered analyzing convergence loops and data-dependent stopping conditions when you can:

- Write the state across iterations and express the update rule.
- Distinguish convergence of a sequence from finite termination of a program.
- Choose a non-negative integer ranking function to prove a loop stops.
- Compute iteration counts when error decreases by a fixed ratio.
- Analyze stopping conditions by absolute error, relative error, residual, or interval width.
- Explain the iteration count of the bisection method and its assumptions.
- State the conditions for Newton's method to have quadratic convergence and avoid overgeneralizing.
- Prove Euclid's algorithm terminates and has a logarithmic iteration count.
- Separate per-iteration cost from iteration count to set up the total time sum.
- Distinguish termination by convergence from termination by hitting an iteration limit.
- Recognize effects of floating-point error, overflow, and input distributions.

Data-dependent loops require analyzing state, stopping conditions, and the cost of each iteration. A convergence proof is insufficient if the program requires reaching the exact limit; a termination proof also does not tell the iteration count unless a progress bound is established. When clearly modeling the error threshold, decay law, and update cost, we can evaluate time in terms of both input size and required precision.
