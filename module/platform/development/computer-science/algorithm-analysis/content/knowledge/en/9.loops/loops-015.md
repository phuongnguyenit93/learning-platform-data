# The mistake of assuming quadratic cost merely from seeing two nested loops

When reading a program segment with two nested loops, many people immediately conclude the running time is \(O(n^2)\). That conclusion is true only when the iteration counts of the two loops actually produce a product of order \(n^2\), and the cost of each loop body execution is controlled appropriately. The number of loop levels in source code does not by itself determine the number of operations.

An inner loop may run a fixed number of iterations, run \(\log n\) iterations, run \(i\) iterations depending on the outer index, or run only \(n\) iterations in total across the entire program because the control variable is not reset. Conversely, an inner loop may run up to \(n^2\) iterations in each outer iteration, causing two loop levels to yield \(O(n^3)\) total cost. If the loop body calls an \(O(n)\) procedure, cost rises further even though the iteration count does not change.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we evaluate time, memory, and resources with respect to input scale using asymptotic notation, loop analysis, recurrence relations, probability, and amortized analysis. This lesson belongs to the **Loops** chapter and focuses on the mistake of inferring quadratic cost merely from syntactic nesting. We will build a counting approach based on actual iteration counts, bounds of each loop, and body cost.

After this lesson, you can:

- Explain why two nested loops do not automatically have \(\Theta(n^2)\) complexity.
- Determine the inner loop iteration count at each iteration of the outer loop.
- Distinguish the product of iteration counts from total iteration count when loops share a control variable.
- Analyze cases with \(\Theta(n)\), \(\Theta(n\log n)\), \(\Theta(n^2)\), and \(\Theta(n^3)\) complexity.
- State upper bounds, lower bounds, and tight bounds from the cost sum.
- Account for early stopping conditions, step sizes, and non-constant loop body costs.
- Present a well-grounded complexity proof instead of guessing from syntactic nesting depth.

## 1. Nesting depth is not the exponent of n

Consider the pseudocode:

    for i = 1 to n:
        for j = 1 to n:
            work()

The outer loop has \(n\) iterations. For each outer iteration, the inner loop is initialized and runs \(n\) iterations. If work has cost \(\Theta(1)\), the total number of calls to work is:

\[
T(n)=\sum_{i=1}^{n}n=n\cdot n=n^2
\]

In this case, the conclusion \(\Theta(n^2)\) is correct because both conditions are met:

1. The outer loop executes \(\Theta(n)\) iterations.
2. Within each outer iteration, the inner loop executes \(\Theta(n)\) iterations.

However, if either condition changes, the result also changes. The inner loop might run only once, run \(\log n\) times, run according to index \(i\), or not restart from the beginning on each outer iteration.

### 1.1. When is multiplication valid?

If the outer loop has \(A(n)\) iterations and within each outer iteration, the inner loop has exactly \(B(n)\) iterations, while each inner iteration has constant cost, then the number of loop body iterations is:

\[
T(n)=A(n)B(n)
\]

If we only know the outer loop has at most \(A(n)\) iterations and each inner loop has at most \(B(n)\) iterations, we can only deduce an upper bound:

\[
T(n)=O(A(n)B(n))
\]

To conclude \(\Theta(A(n)B(n))\), a corresponding lower bound is also needed: the outer loop must execute sufficiently many iterations and the inner loop must execute sufficiently many iterations across sufficiently many outer iterations.

For example, if the outer loop runs \(n\) times yet the inner loop runs only once, the iteration count is \(\Theta(n)\), not \(\Theta(n^2)\). If the inner loop runs at most \(n\) times yet actually exits immediately on the first iteration, the \(O(n^2)\) bound can be true yet not tight.

### 1.2. Two loops can have different sizes

Not every problem has a single parameter \(n\). If the outer loop runs \(n\) times and the inner loop runs \(m\) times per iteration, the number of operations is:

\[
T(n,m)=\Theta(nm)
\]

Only when \(m\) has the same order as \(n\) can it be written as \(\Theta(n^2)\). If \(m\) is constant, the result is \(\Theta(n)\). If \(m=\log n\), the result is \(\Theta(n\log n)\).

When an input has multiple independent sizes, keep them in the expression until a concrete relationship between them is known. Arbitrarily substituting \(m=n\) can distort the problem model.

## 2. General formula: summing iterations over each outer iteration

Consider the structure:

    for i = 1 to n:
        for j = L(i) to U(i):
            work(i, j)

Suppose bounds are integers and step size is 1. For each value \(i\), the inner loop iteration count is:

\[
K_i=\max(0,U(i)-L(i)+1)
\]

If work has constant cost, the number of loop body iterations is:

\[
T(n)=\sum_{i=1}^{n}K_i
\]

If initialization, checks, and loop updates are also counted, we can use the bound:

\[
T(n)=\Theta\left(
n+\sum_{i=1}^{n}(K_i+1)
\right)
\]

In typical examples, the control part is usually absorbed by the total body iterations or by \(n\). The formula highlights the key point: the inner loop's iteration count can be a function of \(i\), not necessarily equal to a fixed value.

If the cost of the body at pair \((i,j)\) is \(c(i,j)\), the total cost to consider is:

\[
T(n)=\Theta\left(
n+\sum_{i=1}^{n}(K_i+1)
+\sum_{i=1}^{n}\sum_{j=L(i)}^{U(i)}c(i,j)
\right)
\]

Here \(c(i,j)\) is the additional cost of work inside the body; the \(K_i+1\) term counts control and checking operations. If \(c(i,j)\) is defined to already include the control cost of one iteration, merge the corresponding components to avoid double counting.

### 2.1. Questions to ask

Instead of counting pairs of loops, answer step by step:

- How many iterations does the outer loop run?
- On the \(i\)-th outer iteration, where does the inner loop start and end?
- Is the inner loop re-initialized on each outer iteration?
- Is there a break, return, or data condition causing the inner loop to stop early?
- How many operations does each body iteration perform?
- Should worst-case, average-case, or expected analysis be performed?

Only when these questions are answered do we have the basis to set up the sum and derive complexity.

## 3. Example 1: Two loops yet linear time

Consider:

    for i = 1 to n:
        for j = 1 to 3:
            work(i, j)

The outer loop runs \(n\) iterations. The inner loop always runs exactly 3 iterations, independent of \(n\). Total calls to work:

\[
T(n)=\sum_{i=1}^{n}3=3n
\]

Therefore:

\[
T(n)=\Theta(n)
\]

Syntactically, these are still two nested loops. Yet the complexity is linear because the inner loop's iteration count is constant.

### 3.1. Inner loop running by another constant

If the inner loop runs from 0 to 99, the iteration count is still 100. If it runs from 1 to a constant \(c\), the iteration count is \(c\). With \(c\) independent of \(n\), we have:

\[
T(n)=cn=\Theta(n)
\]

Do not assume a loop grows with \(n\) just because it sits inside another loop. Read its actual bounds.

## 4. Example 2: Inner loop running logarithmically

Consider:

    for i = 1 to n:
        j = 1
        while j < n:
            work(i, j)
            j = 2 * j

In each outer iteration, \(j\) starts over from 1 and doubles. After \(k\) iterations, \(j=2^k\). Stopping occurs when:

\[
2^k\geq n
\]

Hence the inner iteration count is \(\lceil\log_2 n\rceil\), for \(n>1\). Total calls to work:

\[
T(n)=n\lceil\log_2 n\rceil
\]

It follows that:

\[
T(n)=\Theta(n\log n)
\]

There are two nested loops yet the result is not \(\Theta(n^2)\). The inner loop only runs logarithmically in the input size.

### 4.1. Inner loop halving instead of doubling

A similar form:

    for i = 1 to n:
        j = n
        while j > 1:
            work(i, j)
            j = floor(j / 2)

Each outer iteration, \(j\) starts at \(n\) and halves. The inner iteration count is \(\Theta(\log n)\), so the total is:

\[
T(n)=\Theta(n\log n)
\]

What matters is that variable \(j\) is reset to \(n\) every time the outer loop starts a new iteration. Therefore, the \(\Theta(\log n)\) cost is paid in each of the \(n\) outer iterations.

## 5. Example 3: Inner loop depending on the outer index

Consider the triangular loop:

    for i = 1 to n:
        for j = 1 to i:
            work(i, j)

At outer iteration \(i\), the inner loop runs \(i\) times. Total:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2)
\]

This example has a quadratic result, yet the reason is the sum of bounds depending on \(i\), not merely because the code has two nested loop lines.

A variant:

    for i = 1 to n:
        for j = i to n:
            work(i, j)

The iteration count at \(i\) is \(n-i+1\). Total:

\[
T(n)=\sum_{i=1}^{n}(n-i+1)
=\frac{n(n+1)}2
=\Theta(n^2)
\]

Both are quadratic, yet the distribution of iteration counts across outer iterations runs in opposite directions: one increases, while the other decreases.

### 5.1. Inner loop bound growing quadratically

Consider:

    for i = 1 to n:
        for j = 1 to i * i:
            work()

At outer iteration \(i\), the inner loop runs \(i^2\) times. Thus:

\[
T(n)=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6
=\Theta(n^3)
\]

Here there are only two loop levels, yet the body iteration count is cubic. Because the inner loop bound at outer iteration \(i\) is \(i^2\), summing over \(n\) outer iterations has order \(n^3\).

This shows that nesting depth does not determine the exponent. The bounds of each loop must be analyzed.

## 6. Example 4: Inner loop with bound n/i

Consider:

    for i = 1 to n:
        for j = 1 to floor(n / i):
            work(i, j)

At outer iteration \(i\), the inner loop runs \(\lfloor n/i\rfloor\) times. Total:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
\]

This sum has the same order as \(n\) times the harmonic number:

\[
T(n)=\Theta(nH_n)=\Theta(n\log n)
\]

Therefore, the two loops produce \(\Theta(n\log n)\) time, not \(\Theta(n^2)\).

If we merely take the maximum inner loop bound \(n\) and multiply by \(n\) outer iterations, we get \(O(n^2)\). That bound is true yet too loose. To get a tight bound, sum over each value \(i\).

## 7. Example 5: Inner loop is not reset

A common counting error is assuming the inner loop runs completely from the start on every outer iteration. That is false if the inner loop's control variable sits outside and is preserved.

Consider:

    j = 0
    for i = 1 to n:
        while j < n:
            work(i, j)
            j = j + 1

The outer loop runs \(n\) iterations. Yet \(j\) is initialized only once before the outer loop. During the first outer iteration, the while loop runs \(n\) times and brings \(j\) to \(n\). In all remaining outer iterations, the condition \(j<n\) is false from the start.

The total number of calls to work is \(n\), not \(n\cdot n\). The condition checks of the while loop still add only linearly many operations in \(n\). Thus:

\[
T(n)=\Theta(n)
\]

### 7.1. Comparison with the reset version

If the initialization \(j=0\) is moved inside the outer loop:

    for i = 1 to n:
        j = 0
        while j < n:
            work(i, j)
            j = j + 1

then the while loop runs \(n\) times on each outer iteration. Total:

\[
T(n)=n\cdot n=\Theta(n^2)
\]

The two code snippets differ only in where the variable is initialized, yet their body execution counts differ by an order of magnitude. Therefore, when counting nested loops, check whether the inner loop is re-initialized.

## 8. Loops with early stopping conditions

A loop may have maximum bound \(n\) yet frequently terminate early due to break, return, or a result-found condition.

Example:

    for i = 1 to n:
        for j = 1 to n:
            if A[i, j] == target:
                break

In each outer iteration, the inner loop runs from 1 up to at most \(n\) times. If target is not found in any row, total checks are \(n^2\). This is the worst case.

If target sits at the first position of every row, the inner loop runs only once per outer iteration, for a total of \(\Theta(n)\). If occurrence positions follow a random distribution, expected analysis under that distribution may be needed.

Therefore, specify the type of analysis:

- **Worst case:** find the input and execution path maximizing iteration count.
- **Best case:** find the input and execution path minimizing iteration count.
- **Average case:** take the average under a clearly stated input distribution.
- **Expected time of a randomized algorithm:** fix the input and average over internal random choices.

Do not use the best-case iteration count to conclude a worst-case bound.

### 8.1. Break only exits the inner loop

In the construct above, break exits the inner loop yet the outer loop continues. Therefore, even if each outer iteration runs the inner loop only once, there are still \(n\) outer iterations in total.

If return is used to exit the entire function, the execution path can stop both loops. Read the exact scope of effect of control statements.

## 9. Two loops do not guarantee quadratic cost if the body has varying cost

Suppose both loops run \(n\) iterations:

    for i = 1 to n:
        for j = 1 to n:
            process(i, j)

If process has cost \(\Theta(1)\), total time is \(\Theta(n^2)\).

If process has cost \(\Theta(\log n)\), total time is:

\[
T(n)=\Theta(n^2\log n)
\]

If process has cost \(\Theta(n)\), total time is:

\[
T(n)=\Theta(n^3)
\]

The number of calls to process is still \(n^2\), yet total cost changes according to the work inside each call.

### 9.1. Calling another algorithm in the body

Consider:

    for i = 1 to n:
        for j = 1 to n:
            binary_search(A, target)

If the array is sorted and each binary search costs \(\Theta(\log n)\), total time is:

\[
T(n)=\Theta(n^2\log n)
\]

Analysis cannot stop at counting \(n^2\) calls. One must multiply or sum the cost of the call executed in the body.

If the call changes data size with \(i,j\), the cost can differ on each call. Then use the total cost sum:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{n}c(i,j)
\]

where \(c(i,j)\) is the cost of the call at that index pair.

## 10. Comparison table of common cases

Assume the outer loop runs from 1 to \(n\), the body has constant cost, and the inner loop variable is reset as shown:

| Inner loop form | Iterations per outer run | Total iterations | Complexity |
|---|---:|---:|---|
| \(j=1,\ldots,3\) | 3 | \(3n\) | \(\Theta(n)\) |
| \(j=1,\ldots,\log n\) | \(\Theta(\log n)\) | \(\Theta(n\log n)\) | \(\Theta(n\log n)\) |
| \(j=1,\ldots,i\) | \(i\) | \(n(n+1)/2\) | \(\Theta(n^2)\) |
| \(j=1,\ldots,n\) | \(n\) | \(n^2\) | \(\Theta(n^2)\) |
| \(j=1,\ldots,i^2\) | \(i^2\) | \(\sum i^2\) | \(\Theta(n^3)\) |
| \(j=1,\ldots,\lfloor n/i\rfloor\) | \(\lfloor n/i\rfloor\) | \(\Theta(n\log n)\) | \(\Theta(n\log n)\) |
| Shared variable \(j\), not reset | At most \(n\) total | \(\Theta(n)\) | \(\Theta(n)\) |

The table applies only under the stated bound and cost assumptions. If the body does not have constant cost or has early stopping, adjust the sum.

## 11. Upper bounds and tight bounds are two different conclusions

Suppose the outer loop runs at most \(n\) times and the inner loop runs at most \(n\) times in each outer iteration. With a constant-cost body, we can conclude:

\[
T(n)=O(n^2)
\]

Yet we cannot automatically conclude:

\[
T(n)=\Theta(n^2)
\]

To obtain \(\Theta(n^2)\), one must prove at least a constant times \(n^2\) iterations execute when \(n\) is sufficiently large. For instance, if each outer iteration has at least \(n/2\) inner iterations in at least \(n/2\) outer iterations, then the sum has lower bound \(\Omega(n^2)\).

Conversely, if the inner loop runs at most a constant number of iterations, the sum has only linear order even though the coarse upper bound \(O(n^2)\) remains true.

### 11.1. Example of a true yet loose upper bound

Consider:

    for i = 1 to n:
        for j = 1 to floor(log2(n)):
            work()

Since \(\log n\leq n\) for sufficiently large \(n\), one can say \(T(n)=O(n^2)\). Yet counting more accurately:

\[
T(n)=n\lfloor\log_2 n\rfloor
=\Theta(n\log n)
\]

The \(O(n^2)\) bound is not wrong, yet does not describe the tight growth rate of the algorithm.

### 11.2. Example needing a lower bound

For the triangular loop \(j=1,\ldots,i\), upper bound:

\[
T(n)\leq n\cdot n=n^2
\]

A lower bound can use the second half of outer iterations. For \(i\geq n/2\), the inner loop runs at least \(n/2\) iterations; there are about \(n/2\) such outer iterations. Therefore:

\[
T(n)\geq \frac n2\cdot\frac n2
=\frac{n^2}{4}
\]

Because we have both an \(O(n^2)\) upper bound and an \(\Omega(n^2)\) lower bound, we conclude \(\Theta(n^2)\).

## 12. Analyzing while loops and mixed nested loops

Not every loop has clear for-style bounds. With while, one must analyze how many state updates occur until the condition becomes false.

### 12.1. Doubling inner loop

    for i = 1 to n:
        j = 1
        while j <= n:
            work()
            j = 2 * j

Each outer iteration has \(\lfloor\log_2 n\rfloor+1\) inner iterations. Total is \(\Theta(n\log n)\).

### 12.2. Additive inner loop with square-root bound

    for i = 1 to n:
        j = 0
        while j * j < n:
            work()
            j = j + 1

The while loop runs about \(\sqrt n\) iterations on each outer run. Total:

\[
T(n)=\Theta(n\sqrt n)
\]

Two loop levels do not yield \(n^2\) because the inner loop runs only \(\Theta(\sqrt n)\) iterations.

### 12.3. Inner loop decreasing by remaining amount

    for i = 1 to n:
        j = n
        while j > 0:
            work()
            j = j - i

For a fixed \(i\), the while loop runs about \(\lceil n/i\rceil\) iterations. Total:

\[
T(n)=\sum_{i=1}^{n}\left\lceil\frac ni\right\rceil
=\Theta(n\log n)
\]

The actual iteration count must be calculated from step size \(i\); one cannot assume the while loop always runs \(n\) times.

## 13. How to read code to avoid false inferences

When reading code with two nested loops, pay attention to these details:

**Where the inner variable is initialized.** If the variable is reset at the start of each outer iteration, the inner loop can run from the beginning again. If initialized outside, total iterations may be bounded only once.

**Upper and lower bounds.** Bounds can be \(n\), \(i\), \(n-i\), \(n/i\), \(\log n\), \(i^2\), or a data-dependent expression.

**Step size.** Adding 1, doubling, halving, or adding \(i\) produces very different iteration counts.

**Early stopping conditions.** break, return, and data-dependent conditions can make actual iterations smaller than the maximum bound.

**Scope of control statements.** break usually exits only the nearest loop; return can terminate the entire function. continue skips the rest of the current iteration yet still returns to check the loop condition.

**Body cost.** A function call, search, or data structure operation may not be \(O(1)\).

**Guarantee type.** Know whether worst-case, best-case, average-case, or expected analysis is being counted. One fast execution path does not prove the worst case is also fast.

## 14. Analysis procedure applicable to any code snippet

Use the following procedure when determining the complexity of two nested loops:

1. **Identify input size variables.** Clearly note whether \(n\) is the number of elements, vertices, string length, or another quantity.
2. **Count outer loop iterations.** Find the exact count or bound in terms of \(n\).
3. **Track the inner loop variable.** Check where it is initialized, whether it is reset, and how it is updated.
4. **Compute inner iterations for each outer iteration.** Write \(K_i\); do not default to \(K_i=n\).
5. **Set up the sum.** If the body has constant cost, use \(\sum_i K_i\). Otherwise, use the sum of costs per execution.
6. **Handle branches and early stops.** Select the execution paths matching the required analysis type.
7. **Find an upper bound.** Use inequalities or known sums to bound the number of operations.
8. **Find a lower bound if \(\Theta\) is needed.** Prove a sufficiently large set of iterations actually occurs.
9. **Check control costs and boundary cases.** Account for condition checks, empty loops, step sizes, and small sizes.
10. **Write the conclusion at the right strength.** If only an upper bound is known, write O; write \(\Theta\) only when both upper and lower bounds have the same order.

This procedure replaces counting syntactic nesting levels with a step-by-step verifiable analysis.

## 15. Self-check exercises

### Exercise 1: Constant inner loop

Consider:

    for i = 1 to n:
        for j = 1 to 5:
            work()

Determine the number of calls to work and the complexity.

**Reference answer:**

\[
T(n)=5n=\Theta(n)
\]

### Exercise 2: Logarithmic inner loop

Consider:

    for i = 1 to n:
        j = 1
        while j < n:
            work()
            j = 2 * j

Determine the total iteration count.

**Reference answer:** On each outer iteration, j doubles until reaching at least n, so the inner loop has \(\Theta(\log n)\) iterations. Total is \(\Theta(n\log n)\).

### Exercise 3: Triangular inner loop

Consider:

    for i = 1 to n:
        for j = 1 to i:
            work()

Set up the sum and prove the tight bound.

**Reference answer:**

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2)
\]

### Exercise 4: Inner loop with quadratic bound

Consider:

    for i = 1 to n:
        for j = 1 to i * i:
            work()

Why is the result cubic even though there are only two loops?

**Reference answer:** The inner loop runs \(i^2\) times at outer iteration i. The sum is \(\sum_{i=1}^{n}i^2=\Theta(n^3)\).

### Exercise 5: Shared control variable

Consider:

    j = 0
    for i = 1 to n:
        while j < n:
            work()
            j = j + 1

Does the inner loop execute n times on every outer iteration?

**Reference answer:** No. j is initialized only once before the outer loop. The while loop runs n times in total during the first outer iteration, after which the condition is false. Total time is \(\Theta(n)\).

### Exercise 6: Inverse bound

Consider:

    for i = 1 to n:
        for j = 1 to floor(n / i):
            work()

Determine the complexity and explain why the \(O(n^2)\) bound is not tight.

**Reference answer:**

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
=\Theta(n\log n)
\]

The \(O(n^2)\) bound takes the maximum iteration count n times n outer iterations, ignoring that the inner bound shrinks as \(1/i\).

### Exercise 7: Non-constant body cost

Two loops both run n iterations. Each body call executes an operation costing \(\Theta(n)\). Determine the total time.

**Reference answer:** There are \(n^2\) body calls, each costing \(\Theta(n)\). Total is \(\Theta(n^3)\).

### Exercise 8: Early stopping condition

An outer loop runs n iterations. In each iteration, the inner loop can run at most n times yet always hits a break condition on the very first iteration. With a constant-cost body, what is the time?

**Reference answer:** Each outer iteration has only one inner body iteration, so total time is \(\Theta(n)\). The \(O(n^2)\) bound remains an upper bound yet is not tight. If the break condition does not always hold and depends on data, one must analyze according to the required guarantee type.

## 16. Takeaways

Two nested loops do not automatically have quadratic complexity. The result depends on the outer loop's actual iteration count, the inner loop's iteration count at each outer iteration, whether the control variable is reset, early stopping conditions, and the loop body cost.

If each outer iteration executes \(\Theta(n)\) inner iterations and the body has constant cost, the total is \(\Theta(n^2)\). If the inner loop runs a constant number of iterations, the total can be \(\Theta(n)\); if it runs \(\Theta(\log n)\) iterations, the total can be \(\Theta(n\log n)\); if the inner bound is \(i^2\), the total can be \(\Theta(n^3)\). Set up the sum over each outer iteration, calculate the body cost accurately, and prove the necessary upper and lower bounds before concluding complexity.
