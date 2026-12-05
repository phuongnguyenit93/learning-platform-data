# Indices advancing additively, multiplicatively, or by exponentiation

The iteration count of an algorithm depends directly on how its index changes after each iteration. If the index increases by a fixed amount, the iteration count usually grows linearly with the bound. If the index is multiplied by a fixed factor greater than \(1\), the iteration count usually grows only logarithmically. If each iteration raises the index to a power, the iteration count can drop to \(\log\log n\) or even slower.

To analyze properly, we must distinguish **iteration count** from **total work inside the loop body**. A loop running only \(\Theta(\log n)\) iterations can still perform \(\Theta(n)\) operations if each iteration processes an amount of data growing exponentially.

This lesson belongs to **Computer Science Algorithm Analysis**, focusing on analyzing algorithm correctness, time, and memory with respect to input scale. We will model index sequences under addition, multiplication, and exponentiation; derive iteration counts using formulas or recurrences; combine loop body costs; and identify conditions for loops to genuinely terminate.

After this lesson, you can:

- Construct the sequence of index values from an update statement.
- Compute the iteration count of a loop with a fixed additive or multiplicative step.
- Analyze loops whose index is squared or raised to a power.
- Distinguish \(i\leftarrow i^p\) from \(i\leftarrow 2^i\).
- Compute total cost when the loop body does not have constant cost.
- Analyze nested loops and state conditions regarding value domains, numeric types, and termination.

## 1. Starting from the index value sequence

A loop can be described by three components:

1. **Initialization:** the initial value of the index.
2. **Continuation condition:** checks whether the loop continues executing.
3. **Update:** the rule producing the index value for the next iteration.

Example:

~~~text
i = 1
while i <= n:
    process(i)
    i = i + 3
~~~

The index successively takes the values:

\[
1,\ 4,\ 7,\ 10,\ 13,\ldots
\]

If \(n=10\), the loop body runs at values \(1,4,7,10\), i.e., four iterations. Each update adds \(3\).

Another example:

~~~text
i = 1
while i <= n:
    process(i)
    i = 2 * i
~~~

The index sequence is:

\[
1,\ 2,\ 4,\ 8,\ 16,\ 32,\ldots
\]

The index grows faster because it is doubled on each iteration.

With an exponentially advancing loop:

~~~text
i = 2
while i <= n:
    process(i)
    i = i * i
~~~

The index sequence is:

\[
2,\ 4,\ 16,\ 256,\ 65536,\ldots
\]

Each new value is the square of the previous value. This is a very rapid growth rate; the iteration count grows only as \(\log\log n\).

Write down the first few values before guessing the complexity. The sequence usually clarifies the update rule immediately and helps avoid confusing addition, multiplication, and exponentiation.

## 2. Indices advancing additively

Consider the loop:

~~~text
i = i0
while i <= n:
    process(i)
    i = i + d
~~~

where \(i_0\) is the initial value and \(d>0\) is a fixed step size.

After \(k\) updates, the index has the value:

\[
i_k=i_0+kd.
\]

The loop body runs when:

\[
i_0+kd\leq n.
\]

It follows that:

\[
k\leq\frac{n-i_0}{d}.
\]

Since \(k\) is a non-negative integer, the number of loop body executions is:

\[
\boxed{
N(n)=
\left\lfloor\frac{n-i_0}{d}\right\rfloor+1
}
\]

when \(i_0\leq n\). If \(i_0>n\), the loop does not run and the iteration count is \(0\).

If \(i_0\) and \(d\) are positive constants, we have:

\[
N(n)=\Theta(n).
\]

### Example 1: Advancing by one unit

~~~text
for i = 1 to n:
    process(i)
~~~

The index takes the values \(1,2,\ldots,n\), so there are exactly \(n\) iterations:

\[
N(n)=n=\Theta(n).
\]

### Example 2: Advancing by a fixed step greater than one

~~~text
for i = 1 to n step 4:
    process(i)
~~~

The iteration count is:

\[
N(n)=\left\lfloor\frac{n-1}{4}\right\rfloor+1
\]

for \(n\geq 1\). Because the step \(4\) is constant:

\[
N(n)=\Theta(n).
\]

The step size changes the iteration count and coefficient, yet does not change the linear order.

### Example 3: Step size depending on input size

~~~text
for i = 0 to n step d:
    process(i)
~~~

If \(d\) also varies with \(n\), \(d\) must not be treated as a constant. The iteration count has the form:

\[
N(n)=\left\lfloor\frac{n}{d}\right\rfloor+1.
\]

For instance, if \(d=\sqrt n\), the iteration count is \(\Theta(\sqrt n)\); if \(d=n/10\), the iteration count is \(\Theta(1)\) for appropriate values. Always keep the step parameter in the expression until its relationship to \(n\) is known.

### When does an additive loop fail to terminate?

If \(d=0\), the index does not change. If the continuation condition remains true, the loop repeats indefinitely. If \(d<0\) while the condition is \(i\leq n\) and the index initially satisfies the condition, the index decreases further and may never exceed the upper bound.

Therefore, when analyzing an additive loop with condition \(i\leq n\), the standard assumption is \(d>0\).

## 3. Indices advancing multiplicatively

Consider:

~~~text
i = i0
while i <= n:
    process(i)
    i = r * i
~~~

Suppose:

\[
i_0>0,\qquad r>1
\]

and \(r\) is a constant.

After \(k\) updates:

\[
i_k=i_0r^k.
\]

The condition for the loop body to execute is:

\[
i_0r^k\leq n.
\]

Dividing both sides by \(i_0\), then taking the base-\(r\) logarithm:

\[
k\leq\log_r\frac{n}{i_0}.
\]

Therefore, if \(i_0\leq n\), the iteration count is:

\[
\boxed{
N(n)=
\left\lfloor\log_r\frac{n}{i_0}\right\rfloor+1
}
\]

With \(i_0\) and \(r>1\) fixed:

\[
\boxed{N(n)=\Theta(\log n).}
\]

### Example 1: Doubling the index

~~~text
i = 1
while i <= n:
    process(i)
    i = 2 * i
~~~

The index sequence is \(1,2,4,8,\ldots\). After \(k\) updates, the index is \(2^k\). Continuation condition:

\[
2^k\leq n.
\]

Iteration count:

\[
N(n)=\lfloor\log_2 n\rfloor+1
\]

for \(n\geq 1\). Thus, the iteration count is \(\Theta(\log n)\).

### Example 2: Multiplying by a factor other than two

~~~text
i = 3
while i <= n:
    process(i)
    i = 5 * i
~~~

The index values are \(3,15,75,375,\ldots\). Iteration count:

\[
N(n)=
\left\lfloor\log_5\frac{n}{3}\right\rfloor+1
\]

when \(n\geq 3\). Because base \(5\) is a constant greater than \(1\), the result is still \(\Theta(\log n)\).

Changing the logarithm base only multiplies the iteration count by a fixed factor:

\[
\log_r n=\frac{\log_2 n}{\log_2 r}.
\]

### Example 3: Multiplier depending on \(n\)

If the multiplier is \(r(n)>1\), the iteration count is not necessarily \(\Theta(\log n)\). With a factor fixed for each size, the approximate expression is:

\[
N(n)=\Theta\left(
1+\frac{\log(n/i_0)}{\log r(n)}
\right)
\]

when \(i_0\) is fixed and \(n\geq i_0\). For example, if the multiplier is \(n^{1/2}\), the index can exceed the bound in very few iterations. This dependence must not be overlooked.

### Termination conditions for a multiplicative loop

With the condition \(i\leq n\), we require \(i_0>0\) and \(r>1\). If \(r=1\), the index stays constant. If \(0<r<1\), the index shrinks so the condition \(i\leq n\) usually remains true and the loop does not terminate.

If the index is a fixed-width integer, multiplication can overflow. The formulas above assume arithmetic operations do not overflow or the input domain ensures all intermediate values are represented accurately.

## 4. Indices raised to a power

Another update pattern takes the current index itself as the base and raises it to a fixed power:

~~~text
i = a
while i <= n:
    process(i)
    i = i * i
~~~

Here, \(a>1\). After each iteration, the index is squared.

### 4.1. Deriving the sequence formula

With the update:

\[
i_{k+1}=i_k^2,\qquad i_0=a,
\]

we have:

\[
i_0=a,
\]

\[
i_1=a^2,
\]

\[
i_2=(a^2)^2=a^4,
\]

\[
i_3=(a^4)^2=a^8.
\]

Hence:

\[
\boxed{i_k=a^{2^k}.}
\]

The loop continues when:

\[
a^{2^k}\leq n.
\]

Taking the base-\(a\) logarithm:

\[
2^k\leq\log_a n.
\]

Taking the base-\(2\) logarithm:

\[
k\leq\log_2(\log_a n).
\]

The iteration count is:

\[
N(n)=
\left\lfloor\log_2(\log_a n)\right\rfloor+1
\]

when \(n\geq a>1\). Because \(a\) is constant:

\[
\boxed{N(n)=\Theta(\log\log n).}
\]

### 4.2. Example with index starting at two

~~~text
i = 2
while i <= n:
    process(i)
    i = i * i
~~~

Value sequence:

\[
2,\ 4,\ 16,\ 256,\ 65536,\ldots
\]

If \(n=1000\), the loop body executes at \(2,4,16,256\), i.e., four iterations. The next value is \(65536\), exceeding the bound.

Exact iteration count by formula:

\[
N(n)=
\left\lfloor\log_2(\log_2 n)\right\rfloor+1
\]

for \(n\geq2\). When \(n\) grows very large, the iteration count grows only as \(\Theta(\log\log n)\).

### 4.3. Generalizing to power \(p\)

Consider:

\[
i_{k+1}=i_k^p,\qquad p>1,\quad i_0=a>1.
\]

We have:

\[
i_k=a^{p^k}.
\]

The condition \(i_k\leq n\) is equivalent to:

\[
p^k\leq\log_a n.
\]

Iteration count:

\[
N(n)=
\left\lfloor\log_p(\log_a n)\right\rfloor+1.
\]

With \(a,p\) fixed and greater than \(1\):

\[
N(n)=\Theta(\log\log n).
\]

The value of \(p\) affects the concrete iteration count yet does not change the asymptotic order when \(p\) is fixed.

### 4.4. Initialization condition is critical

If starting from \(i_0=1\), the update \(i\leftarrow i^p\) still yields \(i=1\). The loop makes no progress. If \(0<i_0<1\), for \(p>1\), the values approach \(0\) instead of increasing. Therefore, to analyze a power-advancing loop over positive integers, one must start from a value of at least \(2\).

## 5. Distinguishing \(i\leftarrow i^p\) from \(i\leftarrow 2^i\)

These two updates look similar because both use exponentiation, yet the value sequences and iteration counts differ.

**Raising the current index to a fixed power:**

\[
i_{k+1}=i_k^p.
\]

For \(i_0>1\), the sequence has the form:

\[
a,\ a^p,\ a^{p^2},\ a^{p^3},\ldots
\]

The iteration count up to threshold \(n\) is \(\Theta(\log\log n)\).

**Putting the current index into the exponent:**

\[
i_{k+1}=2^{i_k}.
\]

If starting from \(i_0=1\), the sequence is:

\[
1,\ 2,\ 4,\ 16,\ 65536,\ 2^{65536},\ldots
\]

This is power-tower growth. The number of iterations needed to exceed \(n\) is related to the iterated logarithm function \(\log^* n\).

The function \(\log^* n\) is the number of times the base-\(2\) logarithm must be applied consecutively for the value to drop to at most \(1\). Example:

- For \(n=16\): \(16\to4\to2\to1\), so \(\log^*16=3\).
- For \(n=65536=2^{16}\): \(65536\to16\to4\to2\to1\), so \(\log^*65536=4\).

Hence, a loop using the update \(i\leftarrow2^i\) has \(\Theta(\log^* n)\) iterations under appropriate fixed threshold conventions and initialization.

This is a much faster growth rate than \(i\leftarrow i^p\). When reading code, pay attention to whether the variable is in the base or in the exponent.

## 6. Summary table of iteration counts

Assuming initialization constants and update steps satisfy termination conditions:

| Update rule | Typical sequence | Iterations up to threshold \(n\) |
|---|---|---:|
| \(i\leftarrow i+d\), fixed \(d>0\) | \(i_0,i_0+d,i_0+2d,\ldots\) | \(\Theta(n)\) |
| \(i\leftarrow r i\), fixed \(r>1\) | \(i_0,i_0r,i_0r^2,\ldots\) | \(\Theta(\log n)\) |
| \(i\leftarrow i^p\), \(p>1\), \(i_0>1\) | \(a,a^p,a^{p^2},\ldots\) | \(\Theta(\log\log n)\) |
| \(i\leftarrow 2^i\), suitable initialization | \(1,2,4,16,\ldots\) | \(\Theta(\log^* n)\) |

The table only describes the iteration count when each iteration updates exactly according to the stated rule. It does not yet account for the total cost inside the loop body.

## 7. Iteration count is not always total time

Suppose a doubling loop performs only a constant operation:

~~~text
i = 1
while i <= n:
    do_constant_work()
    i = 2 * i
~~~

There are \(\Theta(\log n)\) iterations and each costs \(\Theta(1)\), so the total time is:

\[
T(n)=\Theta(\log n).
\]

However, if the loop body processes \(i\) elements:

~~~text
i = 1
while i <= n:
    for j = 1 to i:
        process(j)
    i = 2 * i
~~~

then the total work is:

\[
T(n)=1+2+4+\cdots+2^k
\]

with \(2^k\leq n<2^{k+1}\). The geometric sum satisfies:

\[
1+2+\cdots+2^k
=2^{k+1}-1
=\Theta(2^k)
=\Theta(n).
\]

Thus, the outer loop has \(\Theta(\log n)\) iterations yet the entire program takes \(\Theta(n)\) time.

### Example: each iteration scans from start to \(n\)

~~~text
i = 1
while i <= n:
    for j = 1 to n:
        process(j)
    i = 2 * i
~~~

Each outer iteration performs \(\Theta(n)\) operations. The outer iteration count is \(\Theta(\log n)\). Total time:

\[
T(n)=\Theta(n\log n).
\]

The general rule is:

\[
T(n)=\sum_{k=0}^{N(n)-1}C(i_k,n),
\]

where \(i_k\) is the index value at iteration \(k\), \(N(n)\) is the iteration count, and \(C(i_k,n)\) is the body cost at that iteration.

Only when \(C(i_k,n)=\Theta(1)\) at every iteration can we take the time as the iteration count multiplied by a constant cost.

## 8. Analyzing nested loops

For nested loops, determine the outer loop iteration count and the cost inside each iteration. One cannot always multiply the two loops' iteration counts directly; one must check whether the inner loop bound depends on the outer index.

### 8.1. Additive outer loop, additive inner loop

~~~text
for i = 1 to n:
    for j = 1 to n:
        process(i, j)
~~~

The outer loop has \(n\) iterations. On each outer iteration, the inner loop has \(n\) iterations. Total:

\[
T(n)=n\cdot n=\Theta(n^2).
\]

### 8.2. Multiplicative outer loop, additive inner loop

~~~text
i = 1
while i <= n:
    for j = 1 to n:
        process(i, j)
    i = 2 * i
~~~

The outer loop has \(\Theta(\log n)\) iterations. Each iteration has \(\Theta(n)\) operations inside:

\[
T(n)=\Theta(n\log n).
\]

### 8.3. Power-advancing outer loop, additive inner loop

~~~text
i = 2
while i <= n:
    for j = 1 to n:
        process(i, j)
    i = i * i
~~~

The outer loop has \(\Theta(\log\log n)\) iterations. Each iteration executes \(n\) operations inside:

\[
T(n)=\Theta(n\log\log n).
\]

### 8.4. Two independent multiplicative loops

~~~text
i = 1
while i <= n:
    j = 1
    while j <= n:
        process(i, j)
        j = 2 * j
    i = 2 * i
~~~

Each loop has \(\Theta(\log n)\) iterations. Because the inner loop restarts for each outer iteration:

\[
T(n)=\Theta((\log n)^2).
\]

### 8.5. Bound depending on outer index

~~~text
for i = 1 to n:
    j = 1
    while j <= i:
        process(i, j)
        j = 2 * j
~~~

For each \(i\), the inner loop has \(\Theta(\log i)\) iterations. The sum is:

\[
T(n)=\sum_{i=1}^{n}\Theta(\log i)
=\Theta(n\log n).
\]

Here, there is no single fixed iteration count identical for every inner loop. We must sum the cost over each \(i\).

## 9. How to formulate a general expression

A reliable workflow when analyzing a loop is:

**Step 1 — Record the initial value.** Identify \(i_0\); do not overlook initial conditions.

**Step 2 — Write the update rule.** For example \(i_{k+1}=i_k+d\), \(i_{k+1}=ri_k\), or \(i_{k+1}=i_k^p\).

**Step 3 — Find the explicit form of the sequence.** Compute the first few terms and deduce a formula in terms of \(k\).

**Step 4 — Solve the stopping condition.** Substitute \(i_k\) into the loop condition and solve the inequality to find the largest \(k\) still executed.

**Step 5 — Deduce the iteration count.** Count the integer indices \(k\) satisfying the condition. Pay attention to \(<\) versus \(\leq\), as they can change the exact iteration count by one.

**Step 6 — Compute the loop body cost.** If each iteration is not constant cost, form the sum \(T(n)=\sum C(i_k,n)\).

**Step 7 — Asymptotically simplify.** Use arithmetic sums, geometric sums, or logarithmic sums as appropriate.

**Step 8 — Verify termination.** Confirm the index actually moves toward falsifying the condition, and does not get stuck due to updates or integer overflow.

### Full example: doubling update and loop body linear in the index

~~~text
i = 1
count = 0
while i <= n:
    count = count + i
    i = 2 * i
~~~

The index sequence is \(1,2,4,\ldots,2^k\), where \(2^k\leq n<2^{k+1}\). The iteration count is \(\lfloor\log_2n\rfloor+1\).

Total value added to count:

\[
\begin{aligned}
T(n)
&=1+2+4+\cdots+2^k\\
&=2^{k+1}-1.
\end{aligned}
\]

Since \(2^k\leq n<2^{k+1}\), we have:

\[
2^k>\frac n2.
\]

Therefore:

\[
\frac n2<T(n)<2n.
\]

It follows that:

\[
\boxed{T(n)=\Theta(n).}
\]

If we only counted iterations, we would conclude \(\Theta(\log n)\), yet that is not the total cost of the program because each iteration adds a different value. This is why both the index sequence and the work inside the loop body must be analyzed.

## 10. Termination conditions and implementation pitfalls

Asymptotic analysis usually assumes arithmetic operations are exact and numeric domains are sufficiently large. In real implementations, several issues can prevent a loop from behaving like its mathematical model.

### 10.1. Update does not change the index

If using:

~~~text
i = 1
while i <= n:
    process(i)
    i = i * 1
~~~

then \(i\) always equals \(1\). If the condition holds initially, the loop does not terminate.

Similarly, additive increase with step \(0\) makes no progress. Always check that the update changes the index in the direction exiting the condition's domain.

### 10.2. Unsuitable multiplier

With the condition \(i\leq n\), the update \(i\leftarrow ri\) requires \(r>1\) and \(i_0>0\) for the index to grow past the bound. Factor \(r=1\) leaves the index unchanged; \(0<r<1\) shrinks the index.

If the condition is \(i\geq n\), the increase/decrease direction and termination condition must be re-analyzed. One cannot mechanically apply the logarithmic formula of a doubling loop.

### 10.3. Initializing to one in a power loop

With the update \(i\leftarrow i^p\), the value \(i=1\) is a fixed point:

\[
1^p=1.
\]

The loop makes no progress if the condition remains true. Verify that the initial value is greater than \(1\) in positive-integer problems.

### 10.4. Integer overflow

With fixed-width integer types, multiplication or exponentiation can overflow before the index exceeds \(n\). An overflowed value may become negative or wrap around to a small value, making the continuation condition true again.

In implementations, one can check before updating or use a sufficiently wide numeric type. In theoretical analysis, state the assumption that needed values are represented accurately.

### 10.5. Floating-point arithmetic

If an index uses floating-point numbers, repeated multiplication can suffer from rounding errors. A value theoretically right at the bound might be represented slightly larger or smaller. For counting loops, use integers whenever possible and design suitable stopping conditions.

### 10.6. Index increases yet condition never becomes false

An increasing index does not guarantee the loop will terminate. For example, if the update is proper yet the condition checks an expression independent of the index, or the bound is modified inside the loop body, the entire program state must be analyzed. Termination depends on the relationship between the update and the tested expression.

## 11. Common errors when determining complexity

**Counting lines of code instead of iterations.** One doubling update line can generate \(\Theta(\log n)\) iterations, while a unit-increment line can generate \(\Theta(n)\) iterations. The index sequence must be solved.

**Confusing multiplication with addition.** The sequence \(1,2,3,\ldots,n\) has \(n\) elements; the sequence \(1,2,4,\ldots,2^k\) has only about \(\log_2 n\) elements up to bound \(n\).

**Confusing \(i\leftarrow i^2\) with \(i\leftarrow 2^i\).** The first update yields \(\Theta(\log\log n)\) iterations; the second yields \(\Theta(\log^* n)\) iterations under suitable initialization.

**Merely multiplying iteration counts of nested loops.** If the inner loop bound depends on the outer index, or the body cost varies with the index, set up a summation instead of multiplying two fixed counts.

**Ignoring loop body cost.** A doubling loop has \(\Theta(\log n)\) iterations yet can have total work \(\Theta(n)\) or \(\Theta(n\log n)\), depending on the loop body.

**Forgetting step sizes depending on \(n\).** An additive step or multiplier is not always constant. If it varies with the input, keep that parameter in the formula.

**Ignoring termination conditions.** A step size of \(0\), an unsuitable multiplier, or initialization at a fixed point can make a loop infinite. Finite complexity is meaningful only when the algorithm terminates on the considered input domain.

**Failing to distinguish mathematical models from implementations.** Overflow, floating-point precision, and large-integer arithmetic costs can alter actual behavior or cost.

## 12. Self-check exercises

### Exercise 1 — Additive advance

~~~text
for i = 2 to n step 5:
    process(i)
~~~

Write the exact iteration count in terms of \(n\) and determine the asymptotic order.

**Hint:** The index has the form \(2+5k\). Solve \(2+5k\leq n\).

### Exercise 2 — Doubling

~~~text
i = 3
while i <= n:
    process(i)
    i = 2 * i
~~~

Determine the iteration count and asymptotic order.

**Hint:** After \(k\) updates, \(i=3\cdot2^k\). Use base-\(2\) logarithms.

### Exercise 3 — Squaring the index

~~~text
i = 2
while i <= n:
    process(i)
    i = i * i
~~~

Write the formula for \(i_k\) and prove the iteration count is \(\Theta(\log\log n)\).

**Hint:** The sequence has the form \(2,2^2,2^4,2^8,\ldots\), i.e., \(i_k=2^{2^k}\).

### Exercise 4 — Distinguishing two updates

Compare the iteration counts of the two loops:

~~~text
A:
i = 2
while i <= n:
    process(i)
    i = i * i

B:
i = 1
while i <= n:
    process(i)
    i = 2^i
~~~

**Hint:** Loop A has \(\Theta(\log\log n)\) iterations; loop B has \(\Theta(\log^* n)\) iterations under the stated iterated-logarithm convention.

### Exercise 5 — Iteration count and total work

~~~text
i = 1
while i <= n:
    for j = 1 to i:
        process(j)
    i = 2 * i
~~~

Determine the outer iteration count and total number of calls to process.

**Hint:** The outer loop has \(\Theta(\log n)\) iterations. Total work is the geometric sum \(1+2+4+\cdots+2^k=\Theta(n)\).

### Exercise 6 — Nested loops

~~~text
i = 1
while i <= n:
    j = 1
    while j <= n:
        process(i, j)
        j = 2 * j
    i = 2 * i
~~~

Determine the total number of operations.

**Answer:** Each loop has \(\Theta(\log n)\) iterations and the two nested loops are independent in their bounds, so the total is \(\Theta((\log n)^2)\).

### Exercise 7 — Checking termination

Consider the loop:

~~~text
i = 1
while i <= n:
    process(i)
    i = i * 1
~~~

For \(n\geq1\), does the loop terminate? Explain.

**Answer:** No. The index always equals \(1\), so the condition \(i\leq n\) always holds.

## 13. Lesson completion criteria

You have mastered analyzing indices advancing additively, multiplicatively, or by exponentiation when you can:

- Identify the initial value, continuation condition, and update rule.
- Write the index sequence in terms of iteration index \(k\).
- Derive \(\Theta(n)\) iterations for a fixed positive additive step.
- Derive \(\Theta(\log n)\) iterations for multiplication by a fixed factor greater than \(1\).
- Derive \(\Theta(\log\log n)\) iterations for the update \(i\leftarrow i^p\) with \(p>1\) and \(i_0>1\).
- Distinguish the update \(i\leftarrow i^p\) from \(i\leftarrow2^i\).
- Compute total cost when the loop body depends on the index.
- Analyze nested loops by multiplying iteration counts or using nested sums as appropriate.
- Check termination conditions, fixed points, overflow, and data-type assumptions.

When analyzing a loop, the update rule determines the index sequence, while the stopping condition determines how many elements of the sequence are executed. Fixed addition produces linear iteration counts; fixed multiplication produces logarithmic iteration counts; raising the current index to a power produces iterated-logarithmic iteration counts. After determining the iteration count, compute the work in the loop body separately to obtain the full time complexity.
