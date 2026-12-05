## Loops

# Counting iterations from index ranges

When analyzing algorithms, we often encounter loops iterating over a sequence of indices: from 0 to n - 1, from L to R, or incrementing the index by a step s. To evaluate running time, we first need to determine precisely which index values the loop produces and how many times the loop body is executed.

This lesson belongs to algorithm analysis: combining correctness reasoning with a cost model to derive the number of execution steps as a function of input size. The focus is on loops whose index changes by a fixed step, how to handle open and closed bounds, increasing or decreasing steps, as well as how to count nested loops.

After this lesson, the learner can:

- List the sequence of index values that a loop actually traverses.
- Calculate the number of loop body executions from the start bound, end bound, and step size.
- Distinguish the number of condition checks, index updates, and loop body executions.
- Accurately count nested loops with independent or mutually dependent bounds.
- Convert iteration counts into a time function and recognize common counting errors.

## 1. What does a loop do?

Consider the familiar loop form:

    for (i = a; i < b; i = i + d) {
        // loop body
    }

Written this way, a loop typically consists of four activities:

1. **Initialization:** assigns the initial value i = a, executed once.
2. **Condition check:** tests i < b before each possible execution of the loop body.
3. **Body execution:** runs the statements inside while the condition is true.
4. **Update:** changes the index to i + d after each iteration of the body.

Three quantities must be distinguished:

- **Number of iterations:** the number of index values that satisfy the condition and therefore cause the loop body to execute.
- **Number of condition checks:** for a standard for loop that terminates normally, this quantity equals the number of iterations plus one. The final check evaluates to false and stops the loop.
- **Number of updates:** in the standard loop form, the index is updated once after each body execution, so it equals the number of iterations.

Example:

    for (i = 0; i < 4; i++) {
        process(i);
    }

The index values are 0, 1, 2, 3. The loop body runs 4 times, the update executes 4 times, and the condition is checked 5 times. Do not take the 5 condition checks as the number of body executions.

The convention above applies to loops that terminate normally, without break, return, exceptions, or irregular index modifications inside the body. When such constructs appear, the actual control flow must be examined.

## 2. Counting formulas for a fixed positive step

Suppose:

- The index starts at an integer a.
- Each iteration increases the index by a positive integer d.
- The condition is i < b or i <= b.
- The index is not modified elsewhere in the loop body.

The sequence of indices has the form:

\[
a,\ a+d,\ a+2d,\ a+3d,\ \ldots
\]

At the k-th iteration, starting the count k from 0, the index is:

\[
i_k = a + kd
\]

The number of iterations is precisely the number of integer values k >= 0 that make i_k satisfy the continuation condition.

### 2.1. Open upper bound: i < b

The condition for the k-th iteration to run is:

\[
a + kd < b
\]

It follows that:

\[
k < \frac{b-a}{d}
\]

For a < b, the number of non-negative integers satisfying the condition is:

\[
\boxed{N = \left\lceil \frac{b-a}{d} \right\rceil}
\]

If a >= b, the loop runs zero iterations. The two cases can be combined as:

\[
\boxed{N = \max\left(0,\left\lceil \frac{b-a}{d} \right\rceil\right)}
\]

where ceil(x) is the operation of rounding up to the nearest integer greater than or equal to x.

Example:

    for (i = 2; i < 11; i += 3) {
        process(i);
    }

The index sequence is 2, 5, 8. The next value is 11, which does not satisfy i < 11. Therefore:

\[
N = \left\lceil \frac{11-2}{3} \right\rceil
  = \lceil 3 \rceil
  = 3
\]

Another example:

    for (i = 2; i < 10; i += 3) {
        process(i);
    }

The sequence is still 2, 5, 8, so there are 3 iterations. The formula gives:

\[
N = \left\lceil \frac{10-2}{3} \right\rceil
  = \lceil 2.67 \rceil
  = 3
\]

The second example shows that one cannot simply divide the distance by the step size and discard the remainder. If a remaining portion of the distance is enough for the index to stay smaller than the bound, one more iteration must be counted.

### 2.2. Closed upper bound: i <= b

In this case, the condition to run is:

\[
a + kd \le b
\]

For a <= b, the number of iterations is:

\[
\boxed{N = \left\lfloor \frac{b-a}{d} \right\rfloor + 1}
\]

If a > b, the number of iterations is 0. The notation floor(x) is the operation of rounding down to the nearest integer less than or equal to x.

Example:

    for (i = 2; i <= 11; i += 3) {
        process(i);
    }

The index sequence is 2, 5, 8, 11, so:

\[
N = \left\lfloor \frac{11-2}{3} \right\rfloor + 1
  = 3 + 1
  = 4
\]

Comparing the two conditions:

| Loop | Index sequence | Iterations |
|---|---|---:|
| i = 2; i < 11; i += 3 | 2, 5, 8 | 3 |
| i = 2; i <= 11; i += 3 | 2, 5, 8, 11 | 4 |
| i = 2; i < 10; i += 3 | 2, 5, 8 | 3 |
| i = 2; i <= 10; i += 3 | 2, 5, 8 | 3 |

Using < versus <= changes the iteration count only when the upper bound is actually a value that the index sequence can reach.

### 2.3. General formulas for bounds and positive step

For d > 0, one can quickly look up:

| Continuation condition | Iterations |
|---|---|
| i < b | If a < b: ceil((b-a)/d), otherwise 0 |
| i <= b | If a <= b: floor((b-a)/d) + 1, otherwise 0 |

The formulas assume a, b, d are integers and d is positive. If the step size is a floating-point number, counting also depends on the language's number representation and rounding rules; integer formulas should not be applied mechanically.

## 3. Decreasing loops and negative steps

Not every loop increases its index. With a decreasing step, the indices have the form:

\[
a,\ a-q,\ a-2q,\ldots
\]

In this section, let q denote the magnitude of the decrement step, i.e., q > 0, and each update is i = i - q.

### 3.1. Condition i > b

With an open lower bound, the indices must be greater than b. The number of iterations is:

\[
\boxed{N = \max\left(0,\left\lceil \frac{a-b}{q} \right\rceil\right)}
\]

Example:

    for (i = 10; i > 3; i -= 2) {
        process(i);
    }

The index sequence is 10, 8, 6, 4. The next value is 2, which is no longer greater than 3. Number of iterations:

\[
N = \left\lceil \frac{10-3}{2} \right\rceil = 4
\]

### 3.2. Condition i >= b

With a closed lower bound:

\[
\boxed{
N =
\begin{cases}
\left\lfloor \frac{a-b}{q} \right\rfloor + 1, & a \ge b\\
0, & a < b
\end{cases}
}
\]

Example:

    for (i = 10; i >= 3; i -= 2) {
        process(i);
    }

The index sequence is still 10, 8, 6, 4. The next index is 2, so the bound 3 is not reached. The number of iterations is still 4.

Quick reference table for decreasing steps:

| Continuation condition | Iterations |
|---|---|
| i > b | max(0, ceil((a-b)/q)) |
| i >= b | If a >= b: floor((a-b)/q) + 1, otherwise 0 |

A common point of confusion is that a condition with equality does not guarantee the loop executes an extra iteration. The extra iteration occurs only if the index sequence actually hits the exact bound.

### 3.3. Step size 0 or moving away from the bound

If the condition is i < b but the index is updated with i = i - 1, a loop starting with a < b will not progress toward termination; the index keeps getting smaller. Similarly, a step size of 0 keeps the index unchanged. Such loops may fail to terminate.

When counting iterations, check the update direction before applying any formula. A formula is meaningful only when the index sequence moves toward making the continuation condition false.

## 4. Counting directly from index ranges

In algorithms, indices are often determined from array sizes or data segments.

### 4.1. Traversing an entire array

An array with n elements indexed from 0 to n - 1:

    for (i = 0; i < n; i++) {
        process(array[i]);
    }

The indices are:

\[
0,1,2,\ldots,n-1
\]

There are exactly n iterations when n > 0; if n = 0, the loop does not run. Thus, the iteration count is n assuming n is a non-negative size.

If the data structure uses 1-based indexing from 1 to n:

    for (i = 1; i <= n; i++) {
        process(array[i]);
    }

The iteration count is also n. The two indexing conventions differ, yet traverse the same number of elements.

### 4.2. Traversing a closed interval [L, R]

If every integer from L to R is visited once, the number of elements is:

\[
\boxed{N = \max(0,R-L+1)}
\]

For example, the interval [4, 9] consists of 4, 5, 6, 7, 8, 9, which has 6 elements. Do not use R - L for a closed interval because that omits one endpoint.

For a half-open interval [L, R), meaning L is included and R is excluded, the number of elements is:

\[
\boxed{N = \max(0,R-L)}
\]

Half-open intervals are often convenient when representing an array slice: the length of the segment from position L up to before R is exactly R - L.

### 4.3. Traversing an interval with step size greater than 1

Consider the loop:

    for (i = L; i <= R; i += s) {
        process(i);
    }

For s > 0, if L <= R, the number of iterations is:

\[
\boxed{N = \left\lfloor \frac{R-L}{s} \right\rfloor + 1}
\]

If L > R, the number of iterations is 0.

For example, visiting positions 3, 6, 9, 12 in the interval from 3 to 13 with step 3:

\[
N = \left\lfloor \frac{13-3}{3} \right\rfloor + 1
  = 3 + 1
  = 4
\]

The bound 13 does not appear in the sequence because 13 cannot be reached by starting at 3 and adding 3 each time.

### 4.4. The range function with an exclusive end bound

Some languages, such as Python, provide half-open sequences: the end bound is excluded from the result.

    for i in range(start, stop, step):
        process(i)

- If step > 0, the number of elements is max(0, ceil((stop - start) / step)).
- If step < 0, the number of elements is max(0, ceil((start - stop) / abs(step))).
- If step = 0, Python raises an error because the step size must be nonzero.

Example:

    list(range(2, 11, 3))

The generated sequence is 2, 5, 8, consisting of 3 elements. The bound 11 is excluded from the sequence.

When reading source code, determine the bound convention of the language or API being used. A closed-interval formula cannot be applied to a half-open sequence without adjustment.

## 5. From iteration count to running time

Counting the iterations does not complete the running time analysis. One must also know the cost of the loop body.

Let:

- N be the number of body executions.
- c(i_k) be the cost of the body at the iteration with index i_k.
- c_0 be the cost of initialization and other fixed operations.

Then the total cost can be expressed as:

\[
T = c_0 + \sum_{k=0}^{N-1} c(i_k)
\]

If the loop body performs an amount of work bounded by a constant, independent of the index or input size, then:

\[
T(N)=\Theta(N)
\]

Example:

    for (i = 0; i < n; i++) {
        count++;
    }

Each iteration performs only one variable increment, so the time is \Theta(n).

However, if the loop body also contains a data traversal, the cost of each iteration may vary. In that case, the costs must be summed over each iteration rather than concluding solely from the outer iteration count.

Example:

    for (i = 1; i <= n; i++) {
        for (j = 1; j <= i; j++) {
            count++;
        }
    }

The outer loop runs n iterations. On the iteration with i = 1, the inner loop runs 1 iteration; on iteration i = 2, the inner loop runs 2 iterations; and so on. The total number of count++ executions is:

\[
T(n)=1+2+\cdots+n
\]

Using the arithmetic series sum formula:

\[
T(n)=\frac{n(n+1)}{2}
\]

Therefore:

\[
T(n)=\Theta(n^2)
\]

This is why the actual bounds of each loop must be determined, especially when the bounds depend on an outer loop index.

## 6. Counting nested loops

### 6.1. Two independent ranges

If the outer loop runs N_1 iterations and each of its iterations runs the inner loop for exactly N_2 iterations, the total number of inner body executions is:

\[
N = N_1 \times N_2
\]

Example:

    for (i = 0; i < n; i++) {
        for (j = 0; j < m; j++) {
            process(i, j);
        }
    }

The outer loop has n iterations; in each iteration, the inner loop has m iterations. The inner body runs n * m times. If m = n, the count is n^2, corresponding to \Theta(n^2) time when the inner body has constant cost.

Direct multiplication is valid only when the inner loop iteration count does not vary with the outer iteration.

### 6.2. Inner loop bound depending on the outer loop

Example:

    for (i = 0; i < n; i++) {
        for (j = 0; j <= i; j++) {
            process(i, j);
        }
    }

For each value of i, the inner loop runs i + 1 iterations. The total count is:

\[
N = \sum_{i=0}^{n-1}(i+1)
  = 1+2+\cdots+n
  = \frac{n(n+1)}{2}
\]

Thus, the time is \Theta(n^2) if each call to process has constant cost.

If the inner loop condition is j < i, the total iteration count will be:

\[
N = \sum_{i=0}^{n-1}i
  = \frac{n(n-1)}{2}
\]

Both belong to \Theta(n^2), but the exact iteration counts differ. When proving an exact bound, checking array indices, or computing an exact operation count, this difference matters.

### 6.3. Viewing loops as a domain of index pairs

Nested loops can be understood by counting pairs (i, j) satisfying the conditions:

- The outer loop determines the values of i.
- For each i, the inner loop determines the allowed values of j.
- Each valid pair corresponds to one execution of the inner body.

Under the condition 0 <= j <= i < n, the index pairs form a triangular region. Under 0 <= i < n and 0 <= j < m, the index domain is a rectangle with n * m pairs.

This perspective helps avoid confusion when multiple bounds depend on one another. Write the sum over the outer variable first, then simplify.

## 7. Loops not advancing or decreasing by a fixed step

The arithmetic-progression formulas in earlier sections do not apply directly to every loop. If the index is multiplied, divided, or updated by another rule, describe the sequence of values and solve the termination inequality.

Example:

    i = 1;
    while (i <= n) {
        process(i);
        i = i * 2;
    }

The index sequence is:

\[
1,2,4,8,\ldots,2^k
\]

The loop continues while:

\[
2^k \le n
\]

For n >= 1, the largest value of k is \lfloor \log_2 n \rfloor. Because k starts at 0, the number of iterations is:

\[
N = \lfloor \log_2 n \rfloor + 1
\]

Hence the time is \Theta(\log n) if the loop body has constant cost.

The general procedure remains the same:

1. Write the index value at the k-th iteration.
2. Substitute that value into the continuation condition.
3. Solve the inequality to find the valid values of k.
4. Count the number of non-negative integer values of k.

With a fixed additive step, the sequence is an arithmetic progression. With a fixed multiplicative factor, the sequence is usually a geometric progression. Identifying the sequence type accurately is a key step before choosing a formula.

## 8. Connection to correctness and termination

The iteration count is part of reasoning about algorithm behavior. A correct loop must process all intended indices and terminate after finitely many iterations.

During analysis, check three points:

- **Start:** does the initial value lie within the intended range? If the range is empty, does the loop run 0 iterations as desired?
- **Progress:** does each update move the index closer to violating the continuation condition? Does the step have the right sign and is it nonzero?
- **Termination point:** does the value immediately after the last iteration make the condition false? Is any index skipped or processed twice?

A common termination proof technique is to pick a non-negative integer quantity, called a termination variant, such that it decreases after every iteration and cannot decrease forever. For an increasing loop from a to b, one can use the remaining distance to the bound, provided the update and condition ensure the distance moves toward 0.

Also pay attention to the language's numeric types. If an index uses a fixed-width integer and addition overflows, the theoretical index sequence may differ from actual runtime behavior. In algorithms handling large data, ensure the data type is wide enough to hold the bounds and update results.

## 9. Common counting errors

1. **Confusing open and closed bounds.** Loops with i < n and i <= n can differ by one iteration.
2. **Forgetting to add 1 on a closed interval.** The integer interval from L to R has R - L + 1 elements when L <= R.
3. **Ignoring the remainder.** With a step size greater than 1, ceil or floor must be used according to the condition; plain integer division can give the wrong answer.
4. **Assuming at least one iteration always runs.** If the initial value already violates the condition, the loop runs 0 iterations.
5. **Confusing condition checks with body executions.** A normally terminating loop checks the condition one extra final time.
6. **Multiplying nested loop counts even when bounds depend on each other.** A summation is needed when the inner loop iteration count changes with the outer loop.
7. **Ignoring the update direction.** A wrong-sign or zero step can keep the loop from terminating.
8. **Counting only iterations while ignoring body cost.** A loop of n iterations with a \Theta(n)-cost body can produce \Theta(n^2) total time.

A helpful habit is to list the first few index values and the value immediately after the last iteration. This often catches off-by-one errors before applying a formula.

## 10. Comprehensive examples

### Example 1: Step does not divide the interval length

    for (i = 3; i < 20; i += 4) {
        process(i);
    }

The index sequence is 3, 7, 11, 15, 19. There are 5 iterations:

\[
N = \left\lceil \frac{20-3}{4} \right\rceil
  = \lceil 4.25 \rceil
  = 5
\]

After the last iteration, i becomes 23 and the condition 23 < 20 is false.

### Example 2: Decreasing step hitting the exact bound

    for (i = 20; i >= 2; i -= 3) {
        process(i);
    }

The index sequence is 20, 17, 14, 11, 8, 5, 2. There are 7 iterations:

\[
N = \left\lfloor \frac{20-2}{3} \right\rfloor + 1
  = 6 + 1
  = 7
\]

After the last iteration, i becomes -1 and the condition i >= 2 is false.

### Example 3: Counting pairs of indices

    for (i = 1; i <= n; i++) {
        for (j = i; j <= n; j++) {
            process(i, j);
        }
    }

For each i, the inner loop runs from i to n, giving n - i + 1 iterations. The total count is:

\[
N = \sum_{i=1}^{n}(n-i+1)
  = n+(n-1)+\cdots+1
  = \frac{n(n+1)}{2}
\]

Hence, if the inner body has constant cost, the time is \Theta(n^2).

### Example 4: Loop body cost depending on indices

    for (i = 1; i <= n; i++) {
        for (j = 1; j <= i; j++) {
            for (k = 1; k <= 3; k++) {
                process(i, j, k);
            }
        }
    }

For each i, there are i values of j; for each pair (i, j), the k loop runs exactly 3 iterations. The total number of process calls is:

\[
N = 3\sum_{i=1}^{n}i
  = 3\cdot\frac{n(n+1)}{2}
\]

The factor of 3 does not affect the growth rate, so the time is \Theta(n^2).

## 11. Self-check exercises

### Exercise 1

How many times does the following loop execute its body?

    for (i = 4; i < 25; i += 5) {
        work();
    }

**Answer:** The index sequence is 4, 9, 14, 19, 24, giving 5 iterations. Formula:

\[
N = \left\lceil \frac{25-4}{5} \right\rceil
  = \lceil 4.2 \rceil
  = 5
\]

### Exercise 2

How many times does the following loop execute its body?

    for (i = 18; i >= 6; i -= 4) {
        work();
    }

**Answer:** The index sequence is 18, 14, 10, 6, giving 4 iterations:

\[
N = \left\lfloor \frac{18-6}{4} \right\rfloor + 1
  = 3 + 1
  = 4
\]

### Exercise 3

Determine how many times the inner body executes:

    for (i = 0; i < n; i++) {
        for (j = 0; j < 2 * i; j++) {
            work();
        }
    }

**Answer:** For each i, the inner loop runs 2i iterations. The total count is:

\[
N = \sum_{i=0}^{n-1}2i
  = 2\cdot\frac{(n-1)n}{2}
  = n(n-1)
\]

Thus, the time is \Theta(n^2) when work() has constant cost.

### Exercise 4

A loop starts at i = 1, multiplies i by 2 on each iteration, and continues while i < n. For n > 1, how many iterations are there?

**Answer:** The values are 1, 2, 4, ... The iteration with exponent k runs when 2^k < n, i.e., k < log2(n). The number of non-negative integers satisfying the condition is:

\[
N = \lceil \log_2 n \rceil
\]

The time is \Theta(\log n).

## 12. Practical workflow when analyzing a loop

When encountering a new piece of code, proceed step by step:

1. Identify the initial value of the index.
2. Write down the continuation condition, especially whether it is <, <=, >, or >=.
3. Identify the update operation and direction of change of the index.
4. Write the index sequence at the k-th iteration.
5. Solve the condition to find the valid values of k, and also check the empty-range case.
6. If there are multiple loops, determine which bounds are independent and which are dependent; use multiplication or summation accordingly.
7. Compute the loop body cost and sum it over all iterations.
8. Double-check by listing the index sequence for a small input.

An accurate iteration count helps construct the time function. Afterward, use asymptotic notation to describe the growth rate when the input size is large. With a constant-cost body, the iteration count usually determines the time order directly; with a variable-cost body, the total cost over the indices is the basis for the conclusion.
