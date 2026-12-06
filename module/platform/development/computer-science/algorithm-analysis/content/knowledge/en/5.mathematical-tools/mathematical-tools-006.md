# Sums of i, i^2, and fixed powers

## Sums of i, i², and fixed powers

When analyzing running time, many nested loops do not perform the same number of operations on every iteration. For example, an inner loop may run i times during the i-th iteration of the outer loop. In that case, the total number of operations is not calculated by simply multiplying the iteration counts of the two loops; we must sum the iteration count of the inner loop over all values of i.

The sums:

\[
1+2+\cdots+n,\qquad
1^2+2^2+\cdots+n^2,\qquad
1^3+2^3+\cdots+n^3
\]

appear frequently in algorithm analysis. They allow us to convert a per-iteration counting expression into an exact formula and then determine the order of growth using asymptotic notation.

This lesson belongs to the **Mathematical Tools** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

After this lesson, learners can:

- Compute the sum of consecutive integers and the sums of squares and cubes.
- Adjust formulas when the index starts at 0 or at an arbitrary bound.
- Use power sums to accurately count the number of executions of a loop body.
- Prove summation formulas by induction or summation manipulation.
- Deduce the asymptotic order of the sum of i to the power p when p is a fixed non-negative integer.
- Identify and fix common counting errors in nested loops.

## 1. Why do we need summation formulas?

Consider the program:

    for i = 1 to n:
        for j = 1 to i:
            process(i, j)

The outer loop runs n iterations. However, the number of iterations of the inner loop varies with i:

- When i = 1, the inner loop runs 1 time.
- When i = 2, the inner loop runs 2 times.
- When i = 3, the inner loop runs 3 times.
- ...
- When i = n, the inner loop runs n times.

The total number of calls to process is:

\[
T(n)=1+2+\cdots+n
\]

If we only say that the outer loop has n iterations and the inner loop has at most n iterations, we can conclude an upper bound of O(n²), but we do not yet have an exact formula. The summation formula tells us:

\[
T(n)=\frac{n(n+1)}{2}
\]

Therefore:

\[
T(n)=\Theta(n^2)
\]

Writing the sum is the bridging step between the loop structure and the time function. When a loop bound depends on the outer index, a sum usually describes the number of operations more accurately than multiplication.

## 2. Sum of consecutive integers

### 2.1. Summation formula from 1 to n

For a non-negative integer n:

\[
\boxed{\sum_{i=1}^{n} i = \frac{n(n+1)}{2}}
\]

When n = 0, the empty sum is defined to be 0 by convention, and the formula also gives 0.

For example, with n = 5:

\[
1+2+3+4+5=\frac{5\cdot6}{2}=15
\]

### 2.2. Why is the formula correct?

We can pair the first number with the last number:

\[
(1+n),\ (2+(n-1)),\ (3+(n-2)),\ldots
\]

Each pair sums to n + 1. If n is even, there are n/2 pairs. If n is odd, there are (n - 1)/2 pairs and one middle number equal to (n + 1)/2. In both cases, the sum is:

\[
\frac{n(n+1)}{2}
\]

Another way is to write the sum in forward and reverse order:

\[
S=1+2+\cdots+(n-1)+n
\]

\[
S=n+(n-1)+\cdots+2+1
\]

Adding the two rows column by column, each column sums to n + 1 and there are n columns:

\[
2S=n(n+1)
\]

It follows that:

\[
S=\frac{n(n+1)}{2}
\]

### 2.3. Sum from 0 to n - 1

In many programming languages, array indices start at 0. Then:

\[
\boxed{\sum_{i=0}^{n-1} i = \frac{n(n-1)}{2}}
\]

For example:

\[
0+1+2+3+4=\frac{5\cdot4}{2}=10
\]

The two formulas differ because the two sequences have different terms:

| Range | Sequence | Sum |
|---|---|---|
| \(1 \le i \le n\) | 1, 2, ..., n | \(n(n+1)/2\) |
| \(0 \le i < n\) | 0, 1, ..., n - 1 | \(n(n-1)/2\) |

Both sums are in \(\Theta(n^2)\), but they must not be substituted for each other when exact counting is needed.

### 2.4. Sum over an arbitrary interval

For two integers \(1 \le L \le R\):

\[
\boxed{
\sum_{i=L}^{R} i
=
\frac{R(R+1)}{2}
-
\frac{(L-1)L}{2}
}
\]

We take the sum from 1 to R and subtract the part from 1 to L - 1.

For example:

\[
4+5+6+7+8
=
\frac{8\cdot9}{2}-\frac{3\cdot4}{2}
=36-6=30
\]

If L > R, the interval has no elements and the sum is defined to be 0 by convention.

## 3. Sum of squares

### 3.1. Summation formula from 1 to n

For a non-negative integer n:

\[
\boxed{
\sum_{i=1}^{n} i^2
=
\frac{n(n+1)(2n+1)}{6}
}
\]

For example, with n = 4:

\[
1^2+2^2+3^2+4^2
=1+4+9+16=30
\]

The formula gives:

\[
\frac{4\cdot5\cdot9}{6}=30
\]

### 3.2. Proof using the difference of two cubes

We use the identity:

\[
(i+1)^3-i^3=3i^2+3i+1
\]

Summing both sides from i = 0 to n - 1:

\[
\sum_{i=0}^{n-1}\left((i+1)^3-i^3\right)
=
3\sum_{i=0}^{n-1}i^2
+
3\sum_{i=0}^{n-1}i
+
n
\]

The left-hand side simplifies as a telescoping sum:

\[
n^3-0^3=n^3
\]

Let:

\[
S_2=\sum_{i=0}^{n-1}i^2
\]

and use the sum of consecutive integers formula:

\[
\sum_{i=0}^{n-1}i=\frac{n(n-1)}{2}
\]

We have:

\[
n^3=3S_2+\frac{3n(n-1)}{2}+n
\]

It follows that:

\[
\begin{aligned}
3S_2
&=n^3-\frac{3n(n-1)}{2}-n\\
&=\frac{n(n-1)(2n-1)}{2}
\end{aligned}
\]

Therefore:

\[
\sum_{i=0}^{n-1}i^2
=
\frac{n(n-1)(2n-1)}{6}
\]

Shifting the index range to 1 through n gives the formula:

\[
\sum_{i=1}^{n}i^2
=
\frac{n(n+1)(2n+1)}{6}
\]

### 3.3. Sum of squares from 0 to n - 1

The formula commonly used in loops with 0-based indexing is:

\[
\boxed{
\sum_{i=0}^{n-1}i^2
=
\frac{n(n-1)(2n-1)}{6}
}
\]

For example, with n = 5:

\[
0^2+1^2+2^2+3^2+4^2
=0+1+4+9+16=30
\]

The formula gives:

\[
\frac{5\cdot4\cdot9}{6}=30
\]

### 3.4. Sum of squares over an interval

For \(1 \le L \le R\):

\[
\boxed{
\sum_{i=L}^{R}i^2
=
\frac{R(R+1)(2R+1)}{6}
-
\frac{(L-1)L(2L-1)}{6}
}
\]

For example:

\[
4^2+5^2+6^2
=
\frac{6\cdot7\cdot13}{6}
-
\frac{3\cdot4\cdot5}{6}
=91-10=81
\]

This approach applies generally to sums that have a prefix sum formula: compute the sum up to R and subtract the sum up to L - 1.

## 4. Sum of cubes

For a non-negative integer n:

\[
\boxed{
\sum_{i=1}^{n}i^3
=
\left(\frac{n(n+1)}{2}\right)^2
}
\]

The sum of cubes equals the square of the sum of consecutive integers.

For example, with n = 4:

\[
1^3+2^3+3^3+4^3
=1+8+27+64=100
\]

Meanwhile:

\[
\left(\frac{4\cdot5}{2}\right)^2=10^2=100
\]

For indices from 0 to n - 1:

\[
\boxed{
\sum_{i=0}^{n-1}i^3
=
\left(\frac{n(n-1)}{2}\right)^2
}
\]

We can verify with n = 5:

\[
0^3+1^3+2^3+3^3+4^3
=0+1+8+27+64=100
\]

and:

\[
\left(\frac{5\cdot4}{2}\right)^2=10^2=100
\]

The cube sum formula is useful when the inner loop has an iteration count proportional to i² and we need to sum that cost over i.

## 5. Table of commonly used summation formulas

The table below summarizes the formulas from 1 to n. The empty sum when n = 0 is understood to be 0.

| Sum | Exact formula | Asymptotic order |
|---|---|---|
| \(\sum_{i=1}^{n}1\) | \(n\) | \(\Theta(n)\) |
| \(\sum_{i=1}^{n}i\) | \(n(n+1)/2\) | \(\Theta(n^2)\) |
| \(\sum_{i=1}^{n}i^2\) | \(n(n+1)(2n+1)/6\) | \(\Theta(n^3)\) |
| \(\sum_{i=1}^{n}i^3\) | \([n(n+1)/2]^2\) | \(\Theta(n^4)\) |
| \(\sum_{i=1}^{n}i^4\) | \(n(n+1)(2n+1)(3n^2+3n-1)/30\) | \(\Theta(n^5)\) |

From the table we can recognize the pattern: the sum of p-th powers has order of growth p + 1 when p is fixed.

It is necessary to distinguish between the number of terms and the number of additions. For example, the sum from i = 1 to n has exactly n terms. The sum from i = 0 to n - 1 also has n terms, even though the first number is 0.

## 6. Sum of fixed p-th powers

### 6.1. General rule

Consider:

\[
S_p(n)=\sum_{i=1}^{n}i^p
\]

where p is a non-negative integer and **is held fixed as n grows**.

Then:

\[
\boxed{
S_p(n)=\Theta(n^{p+1})
}
\]

A more precise form for the leading term is:

\[
\boxed{
S_p(n)=\frac{n^{p+1}}{p+1}+O(n^p)
}
\]

The full summation formula for the p-th power is a polynomial in n of degree p + 1. The coefficient of the highest-degree term is \(1/(p+1)\). The lower-order coefficients depend on p.

Examples:

- p = 0: the sum of n ones is n.
- p = 1: the sum is a degree-2 polynomial.
- p = 2: the sum is a degree-3 polynomial.
- p = 3: the sum is a degree-4 polynomial.

### 6.2. Understanding the order of growth via integral bounds

For a fixed non-negative integer p, the function \(f(x)=x^p\) is non-decreasing on the non-negative domain of x. Therefore, we can bound the sum with integrals:

\[
\int_0^n x^p\,dx
\le
\sum_{i=1}^{n}i^p
\le
\int_1^{n+1}x^p\,dx
\]

Evaluating the integral:

\[
\int x^p\,dx=\frac{x^{p+1}}{p+1}
\]

It follows that:

\[
\frac{n^{p+1}}{p+1}
\le
S_p(n)
\le
\frac{(n+1)^{p+1}-1}{p+1}
\]

Both the lower bound and the upper bound have order \(n^{p+1}\). By the definition of Theta notation:

\[
S_p(n)=\Theta(n^{p+1})
\]

This proof method is especially useful when we do not need to memorize the exact summation formula for each power.

### 6.3. Why must p be fixed?

The conclusion \(\Theta(n^{p+1})\) assumes that p is a constant independent of n. If the exponent p also varies with n, we cannot apply this conclusion mechanically.

For example, the sum:

\[
\sum_{i=1}^{n}i^n
\]

is fundamentally different from the sum \(\sum_{i=1}^{n}i^2\). In the first case, the exponent grows along with n; the fixed-degree formula does not describe its growth rate.

When analyzing, state clearly whether p is a constant, such as p = 2 or p = 5, or whether p is a parameter that varies with the input size.

### 6.4. Sum of a polynomial

Suppose the cost on iteration i is a polynomial:

\[
c(i)=a_p i^p+a_{p-1}i^{p-1}+\cdots+a_1i+a_0
\]

with fixed coefficients. The total cost is:

\[
T(n)=\sum_{i=1}^{n}c(i)
\]

We can split the sum:

\[
T(n)
=
a_p\sum_{i=1}^{n}i^p
+
a_{p-1}\sum_{i=1}^{n}i^{p-1}
+\cdots+
a_0n
\]

If \(a_p\ne0\) and the total cost is non-negative over the domain considered, the highest-degree term dominates:

\[
T(n)=\Theta(n^{p+1})
\]

For example:

\[
c(i)=3i^2+2i+5
\]

then:

\[
\begin{aligned}
T(n)
&=\sum_{i=1}^{n}(3i^2+2i+5)\\
&=3\sum_{i=1}^{n}i^2
+2\sum_{i=1}^{n}i+5n\\
&=\Theta(n^3)
\end{aligned}
\]

## 7. Proving power sums by telescoping

A general technique to derive power sum formulas is to use the difference of two consecutive powers:

\[
(i+1)^{p+1}-i^{p+1}
\]

By the binomial expansion:

\[
(i+1)^{p+1}-i^{p+1}
=
(p+1)i^p
+
\binom{p+1}{2}i^{p-1}
+\cdots+1
\]

Summing from i = 0 to n - 1, consecutive powers on the left-hand side cancel in a telescoping chain:

\[
\sum_{i=0}^{n-1}
\left((i+1)^{p+1}-i^{p+1}\right)
=n^{p+1}
\]

The right-hand side becomes a combination of the sums:

\[
\sum_{i=0}^{n-1}i^p,\quad
\sum_{i=0}^{n-1}i^{p-1},\quad \ldots
\]

Since the lower-degree sums can be computed beforehand, we solve for the p-th power sum. Starting from the constant sum and increasing p step by step, this method shows that the p-th power sum is a polynomial of degree p + 1.

Example p = 2:

\[
(i+1)^3-i^3=3i^2+3i+1
\]

Summing the identities and then using the degree-1 sum yields the degree-2 sum, as carried out in Section 3.

The chaining technique is also called a telescoping sum. It is useful in proving summation formulas, analyzing recurrences, and many discrete mathematics problems.

## 8. Applying to nested loops

### 8.1. Inner loop runs i times

    for i = 1 to n:
        for j = 1 to i:
            work()

Total number of calls to work:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
\]

Therefore:

\[
T(n)=\Theta(n^2)
\]

### 8.2. Inner loop runs i squared times

    for i = 1 to n:
        for j = 1 to i * i:
            work()

On iteration i, the inner loop runs i² times. The sum is:

\[
T(n)=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}{6}
\]

Thus:

\[
T(n)=\Theta(n^3)
\]

### 8.3. Inner loop runs i to the power p times

    for i = 1 to n:
        for j = 1 to i^p:
            work()

With p being a fixed positive integer:

\[
T(n)=\sum_{i=1}^{n}i^p
=\Theta(n^{p+1})
\]

If p = 3, the time is \(\Theta(n^4)\). If p = 4, the time is \(\Theta(n^5)\).

### 8.4. Three loops with mutually dependent bounds

Consider:

    for i = 1 to n:
        for j = 1 to i:
            for k = 1 to j:
                work()

For each i, the j loop runs from 1 to i. For each j, the k loop runs j times. The total number of calls to work is:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}j
\]

Using the degree-1 summation formula for the inner sum:

\[
\begin{aligned}
T(n)
&=\sum_{i=1}^{n}\frac{i(i+1)}{2}\\
&=\frac{1}{2}\left(
\sum_{i=1}^{n}i^2+\sum_{i=1}^{n}i
\right)
\end{aligned}
\]

Substituting the formulas:

\[
T(n)
=
\frac{1}{2}
\left(
\frac{n(n+1)(2n+1)}{6}
+
\frac{n(n+1)}{2}
\right)
\]

Simplifying:

\[
\boxed{T(n)=\frac{n(n+1)(n+2)}{6}}
\]

Therefore:

\[
T(n)=\Theta(n^3)
\]

This example shows that nested sums can be solved from the inside out: compute the sum over k first, then the sum over j, and finally the sum over i.

## 9. Changing bounds and shifting indices

Summation formulas are usually written from 1 to n, but source code may use different bounds. This can be handled by shifting indices or using prefix sums.

Define:

\[
F_p(n)=\sum_{i=1}^{n}i^p
\]

where p is a non-negative integer and \(F_p(0)=0\). Then, for \(1\le L\le R\):

\[
\boxed{
\sum_{i=L}^{R}i^p
=
F_p(R)-F_p(L-1)
}
\]

For example, the sum of squares from 5 to 10 is:

\[
F_2(10)-F_2(4)
\]

\[
=
\frac{10\cdot11\cdot21}{6}
-
\frac{4\cdot5\cdot9}{6}
=385-30=355
\]

If a loop uses indices from 0 to n - 1, we can change variables j = i + 1 to bring the sum into the form from 1 to n, or use the formula stated earlier for the range 0 to n - 1.

### 9.1. Half-open intervals

A half-open interval [L, R) includes L but excludes R. For 1 <= L <= R, if each index is summed once:

\[
\sum_{i=L}^{R-1}i
=
F_1(R-1)-F_1(L-1)
\]

If L = R, the interval is empty and the sum equals 0.

If L = 0, we can directly use the formula from 0 to R - 1: the sum of indices is R(R - 1)/2.

Half-open intervals are commonly used in array processing because the interval length is R - L. When converting to a summation formula, remember that the bound R is not included.

### 9.2. Step bounds

If a loop only takes indices spaced by a step d:

    for i = L; i <= R; i += d:
        work(i)

the indices are:

\[
L,\ L+d,\ L+2d,\ldots
\]

This is no longer the sum of all consecutive integers. If the cost on iteration k is (L + kd) to the power p, we need to sum:

\[
\sum_{k=0}^{m-1}(L+kd)^p
\]

This can be expanded via the binomial theorem into sums of powers of k from 0 to m - 1. With non-negative and fixed L, fixed d and p, the order of growth in m is still \(\Theta(m^{p+1})\) when p is positive.

Do not replace a step-sampled sequence with the full sum from L to R if an exact iteration count is needed.

## 10. From exact formulas to asymptotic notation

Asymptotic notation describes the growth rate when n is large, so lower-order terms and constant factors can be dropped when concluding the order.

For example:

\[
\frac{n(n+1)}{2}
=
\frac{n^2+n}{2}
\]

The highest-degree term is n²/2, so:

\[
\frac{n(n+1)}{2}=\Theta(n^2)
\]

Similarly:

\[
\frac{n(n+1)(2n+1)}{6}
=
\frac{2n^3+3n^2+n}{6}
\]

The highest-degree term is n³/3, therefore:

\[
\sum_{i=1}^{n}i^2=\Theta(n^3)
\]

For a sum of fixed p-th powers:

\[
\sum_{i=1}^{n}i^p=\Theta(n^{p+1})
\]

### 10.1. When can bound differences be ignored?

The two sums:

\[
\sum_{i=1}^{n}i^2
\quad\text{and}\quad
\sum_{i=0}^{n-1}i^2
\]

have different exact formulas, yet both are \(\Theta(n^3)\). Therefore, if only the asymptotic order is needed, a difference of one term at the beginning or end usually does not change the conclusion.

However, bounds must not be ignored when:

- An exact count of loop body executions is needed.
- It is necessary to prove there is no out-of-bounds array access.
- Small inputs or edge cases matter.
- The actual number of operations between two implementations must be compared.
- The bound varies with another parameter rather than differing by a mere constant.

Compute accurately first, then simplify asymptotically afterward.

## 11. Common mistakes

1. **Multiplying the outer loop iteration count by the maximum bound of the inner loop and treating it as the exact count.** If the inner bound depends on i, a sum must be set up.
2. **Confusing the sum from 0 to n - 1 with the sum from 1 to n.** The iteration counts may be equal, but the values of the terms differ.
3. **Forgetting the first or last term.** The closed interval [L, R] has R - L + 1 elements; the half-open interval [L, R) has R - L elements.
4. **Confusing the sum of squares with the square of the sum.** The sum of i² differs from the square of the sum of i.
5. **Assuming the sum of i to the power p has order p.** There are n terms, each of magnitude at most on the order of n to the power p, so the sum has order p + 1.
6. **Using the fixed-power formula when p varies with n.** The conclusion \(\Theta(n^{p+1})\) requires p to be fixed.
7. **Keeping only the largest term before properly handling the sum.** Set up the sum correctly first, then determine the order.
8. **Ignoring the cost of the loop body.** If the body has cost c(i), we must sum c(i), not merely count the number of iterations.

A quick verification trick is to substitute a small number like 3 or 4 for n, list every term, and compare with the formula. This catches many off-by-one errors.

## 12. Self-check exercises

### Exercise 1: Sum of consecutive integers

Compute the number of times the loop body executes:

    for i = 1 to 20:
        work()

**Answer:**

There are 20 iterations, equivalent to:

\[
\sum_{i=1}^{20}1=20
\]

### Exercise 2: Sum from 0 to n - 1

How many times does the following loop execute its body if n = 8?

    for i = 0 to n - 1:
        for j = 0 to i:
            work()

**Answer:**

The inner loop runs i + 1 times. Total number of iterations:

\[
\sum_{i=0}^{7}(i+1)
=
1+2+\cdots+8
=
\frac{8\cdot9}{2}=36
\]

### Exercise 3: Sum of squares

Compute:

\[
1^2+2^2+\cdots+10^2
\]

**Answer:**

\[
\frac{10\cdot11\cdot21}{6}=385
\]

### Exercise 4: Asymptotic order of a loop

    for i = 1 to n:
        for j = 1 to i * i:
            work()

**Answer:**

Total iterations of the inner body:

\[
T(n)=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}{6}
\]

Therefore:

\[
T(n)=\Theta(n^3)
\]

### Exercise 5: Sum of fixed-degree powers

An outer loop runs i from 1 to n. On each iteration, the inner loop runs i⁴ times. What is the time order if the inner body has constant cost?

**Answer:**

\[
T(n)=\sum_{i=1}^{n}i^4
\]

With a fixed exponent of 4:

\[
T(n)=\Theta(n^{4+1})=\Theta(n^5)
\]

### Exercise 6: Counting three loops

    for i = 1 to n:
        for j = 1 to i:
            for k = 1 to j:
                work()

Compute the exact formula and the asymptotic order.

**Answer:**

\[
\begin{aligned}
T(n)
&=\sum_{i=1}^{n}\sum_{j=1}^{i}j\\
&=\sum_{i=1}^{n}\frac{i(i+1)}{2}\\
&=\frac{1}{2}
\left(
\frac{n(n+1)(2n+1)}{6}
+
\frac{n(n+1)}{2}
\right)\\
&=\frac{n(n+1)(n+2)}{6}
\end{aligned}
\]

Thus:

\[
T(n)=\Theta(n^3)
\]

## 13. Procedure for using power sums in algorithm analysis

When encountering a loop with index-dependent bounds, follow these steps:

1. Determine the exact value of the index on each iteration and the termination condition.
2. Count the number of times the inner loop body runs on the i-th iteration.
3. Write the sum over the outer loop index, paying attention to closed and open bounds.
4. If the body has multiple operations, express the cost per iteration as a function c(i).
5. Choose the appropriate summation formula: constant sum, sum of i, sum of i², sum of i³, or sum of i to the power p.
6. If the bound does not start at 1, use prefix sums and subtraction or index shifting.
7. Compute the exact formula if needed, then take the highest-degree term to deduce Theta.
8. Verify the result by listing a few small values of n.

Summation formulas are a fundamental tool for converting index-varying iteration counts into time functions. In particular, for fixed p, the sum of p-th powers has a growth rate of \(\Theta(n^{p+1})\). Recognizing the right summation form makes nested loop analysis clear, accurate, and consistent with the algorithm's cost model.
