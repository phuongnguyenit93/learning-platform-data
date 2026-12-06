# Arithmetic progressions and arithmetic series sums

In many problems, a quantity changes uniformly at each step: each day adds the same number of products, each row of seats has a fixed number of seats more than the previous row, or a loop increments its index by a constant step. Such sequences are modeled by **arithmetic progressions**. When we need to compute the sum of the values in the sequence, we use the **arithmetic series sum** formula.

This topic connects sequences, summation notation, induction, and algorithm analysis. Mastering the formulas not only helps compute sums quickly, but also helps determine the term at a position, deduce the common difference, and analyze the number of loop iterations with a uniform step.

## 1. Definition of an arithmetic progression

A sequence \((a_1,a_2,\ldots)\) is an **arithmetic progression** if the difference between any two consecutive terms is always equal to a constant. That constant is called the **common difference**, denoted \(d\):

\[
a_{k+1}-a_k=d
\]

or equivalently:

\[
a_{k+1}=a_k+d.
\]

With the first term \(a_1\), we have:

\[
a_1,\quad a_1+d,\quad a_1+2d,\quad a_1+3d,\ldots
\]

Examples:

- \(3,7,11,15,\ldots\) has common difference \(d=4\).
- \(20,17,14,11,\ldots\) has common difference \(d=-3\).
- \(5,5,5,5,\ldots\) has common difference \(d=0\).

The common difference can be positive, negative, or 0. An arithmetic progression does not have to be increasing.

## 2. General term formula

Each time the index increases by 1, the value increases by \(d\). From the first term to the \(n\)-th term, we add the common difference exactly \(n-1\) times:

\[
\boxed{a_n=a_1+(n-1)d}
\]

This is the general term formula of an arithmetic progression starting from index 1.

**Example 1.** Given an arithmetic progression with \(a_1=6\), \(d=3\). The 8th term is:

\[
a_8=6+(8-1)\cdot3=27.
\]

**Example 2.** Given \(a_1=25\), \(d=-4\). Then:

\[
a_6=25+5(-4)=5.
\]

The sequence decreases, yet it is still an arithmetic progression.

### 2.1. Recurrence form and explicit form

There are two ways to describe the same sequence:

- **Recurrence form:** gives the first term and the rule to generate the next term, \(a_{k+1}=a_k+d\).
- **Explicit form:** directly computes any term using \(a_n=a_1+(n-1)d\).

The recurrence form describes the sequence generation process; the explicit form is convenient when needing to compute a distant term without generating all preceding terms.

### 2.2. Arithmetic progressions starting at index 0

In programming, indices usually start from 0. If the first term is \(a_0\), the corresponding formula is:

\[
a_k=a_0+kd.
\]

Do not mix \(a_1+(n-1)d\) with \(a_0+nd\) without clearly determining the indexing convention.

## 3. Finding the common difference and the first term

If two terms at different positions are known, the common difference can be found:

\[
a_j-a_i=(j-i)d
\]

so:

\[
\boxed{d=\frac{a_j-a_i}{j-i}}\qquad(i\ne j).
\]

After finding \(d\), substitute into the general term formula to find \(a_1\) or the initial term according to the index convention being used.

**Example.** An arithmetic progression has \(a_3=12\) and \(a_8=32\). Then:

\[
d=\frac{32-12}{8-3}=4.
\]

It follows that:

\[
a_1=a_3-2d=12-8=4.
\]

Thus \(a_n=4+4(n-1)\).

## 4. Finite sum of an arithmetic progression

The sum of the first \(n\) terms is denoted:

\[
S_n=a_1+a_2+\cdots+a_n.
\]

Since \(a_n=a_1+(n-1)d\), the sum formula is:

\[
\boxed{S_n=\frac n2(a_1+a_n)}
\]

Substituting the last term with its explicit formula:

\[
\boxed{S_n=\frac n2\left(2a_1+(n-1)d\right)}
\]

The two formulas are equivalent. The first formula is convenient when the first and last terms are known; the second is convenient when the first term, common difference, and number of terms are known.

### 4.1. Why is the sum formula correct?

Write the sum in forward order:

\[
S_n=a_1+a_2+\cdots+a_{n-1}+a_n.
\]

Rewrite it in reverse order:

\[
S_n=a_n+a_{n-1}+\cdots+a_2+a_1.
\]

Adding the two lines position by position, each pair sums to \(a_1+a_n\):

\[
2S_n=(a_1+a_n)+(a_2+a_{n-1})+\cdots.
\]

There are \(n\) position pairs when counting across both lines, so:

\[
2S_n=n(a_1+a_n).
\]

Therefore:

\[
S_n=\frac n2(a_1+a_n).
\]

This pairing method still holds when \(n\) is odd: the middle term is paired with itself across the two lines, forming twice the middle term.

### 4.2. Sum calculation example

Compute the sum of the first 10 terms of the arithmetic progression:

\[
2,5,8,11,\ldots
\]

We have \(a_1=2\), \(d=3\), \(n=10\). The 10th term:

\[
a_{10}=2+9\cdot3=29.
\]

Therefore:

\[
S_{10}=\frac{10}{2}(2+29)=5\cdot31=155.
\]

## 5. Sums between arbitrary indices

Problems do not always ask for a sum starting from the first term. For an arithmetic progression \((a_k)\), the sum from position \(m\) to \(n\), where \(m\le n\), is:

\[
S_{m,n}=a_m+a_{m+1}+\cdots+a_n.
\]

The number of terms is \(n-m+1\), so:

\[
\boxed{S_{m,n}=\frac{n-m+1}{2}(a_m+a_n)}
\]

If the sequence has the form \(a_k=a_0+kd\), we substitute directly:

\[
S_{m,n}
=\frac{n-m+1}{2}\left((a_0+md)+(a_0+nd)\right).
\]

**Example.** Given \(a_k=5+2k\), compute the sum from \(k=3\) to \(k=8\). We have:

\[
a_3=11,\qquad a_8=21.
\]

There are \(8-3+1=6\) terms, so:

\[
S_{3,8}=\frac62(11+21)=96.
\]

## 6. Connection to the arithmetic mean

The arithmetic series sum equals the number of terms multiplied by the arithmetic mean of the first and last terms:

\[
S_n=n\cdot\frac{a_1+a_n}{2}.
\]

This holds because the terms are evenly spaced. The average value of the sequence equals the arithmetic mean of the two endpoints.

For example, the arithmetic mean of the numbers:

\[
4,7,10,13,16
\]

is:

\[
\frac{4+16}{2}=10.
\]

Since there are 5 terms, the sum is \(5\cdot10=50\).

## 7. Proof of the sum formula by induction

We can prove:

\[
S_n=\frac n2\left(2a_1+(n-1)d\right)
\]

by induction on \(n\).

**Base case:** For \(n=1\):

\[
S_1=a_1
=\frac12(2a_1+0).
\]

The statement holds.

**Inductive step:** Assume the formula holds for \(n\), that is:

\[
S_n=\frac n2(2a_1+(n-1)d).
\]

We have:

\[
\begin{aligned}
S_{n+1}
&=S_n+a_{n+1}\\
&=\frac n2(2a_1+(n-1)d)+(a_1+nd)\\
&=\frac{n+1}{2}(2a_1+nd).
\end{aligned}
\]

This is precisely the formula at \(n+1\). By the principle of induction, the formula holds for all \(n\ge1\).

## 8. Familiar sums that are arithmetic progressions

### 8.1. Sum of the first natural numbers

The sequence:

\[
1,2,3,\ldots,n
\]

is an arithmetic progression with \(a_1=1\), \(d=1\). Therefore:

\[
\boxed{1+2+\cdots+n=\frac{n(n+1)}2}.
\]

### 8.2. Sum of the first odd numbers

The sequence of positive odd numbers:

\[
1,3,5,\ldots,2n-1
\]

has \(a_1=1\), \(d=2\), last term \(2n-1\). The sum is:

\[
\boxed{1+3+\cdots+(2n-1)=n^2}.
\]

### 8.3. Sum of the first even numbers

The sequence:

\[
2,4,6,\ldots,2n
\]

has first term 2, common difference 2, and last term \(2n\). The sum is:

\[
\boxed{2+4+\cdots+2n=n(n+1)}.
\]

### 8.4. Infinite sum of an arithmetic progression

For an infinite sequence, the sum is examined via the limit of partial sums \(S_n\). For the series \(\sum_{k=1}^{\infty}a_k\) to converge, a necessary condition is \(a_n\rightarrow0\).

An arithmetic progression has \(a_n=a_1+(n-1)d\). This sequence approaches 0 only in the case \(d=0\) and \(a_1=0\). Therefore, an infinite arithmetic series converges only when every term is 0; in that case the sum is 0. Every other infinite arithmetic progression has no finite sum.

## 9. Distinguishing arithmetic progressions from geometric progressions

In an arithmetic progression, the difference between two consecutive terms is constant:

\[
a_{k+1}-a_k=d.
\]

In a geometric progression, the ratio between two consecutive terms is constant (when the denominator is nonzero):

\[
\frac{a_{k+1}}{a_k}=r.
\]

Examples:

| Sequence | Type | Pattern |
|---|---|---|
| \(2,5,8,11,\ldots\) | Arithmetic progression | Add 3 |
| \(2,6,18,54,\ldots\) | Geometric progression | Multiply by 3 |
| \(10,7,4,1,\ldots\) | Arithmetic progression | Add \(-3\) |
| \(64,32,16,8,\ldots\) | Geometric progression | Multiply by \(1/2\) |

One should not conclude a sequence is an arithmetic progression simply because the first few terms appear to increase evenly; one must verify the consecutive difference across the entire described rule.

## 10. Applications in computer science

### 10.1. Analyzing loops with a fixed increment

Consider the loop:

~~~text
for (i = 2; i <= 20; i += 3):
    process(i)
~~~

The values of \(i\) are:

\[
2,5,8,11,14,17,20.
\]

This is an arithmetic progression with \(a_1=2\), \(d=3\). The number of iterations \(n\) satisfies:

\[
2+3(n-1)\le20.
\]

It follows that \(n\le7\), so the loop executes 7 times. The sum of the processed index values is:

\[
S_7=\frac72(2+20)=77.
\]

For a general loop starting at \(a\), incrementing by step \(d>0\), and stopping when the value exceeds \(b\), the number of iterations if \(a\le b\) is:

\[
n=\left\lfloor\frac{b-a}{d}\right\rfloor+1.
\]

### 10.2. Total cost with uniform increase

Suppose the cost of a task at step \(k\) is:

\[
c_k=c_1+(k-1)d.
\]

The total cost of \(n\) steps is:

\[
C_n=\frac n2(2c_1+(n-1)d).
\]

If \(d>0\), the sum grows quadratically in \(n\), i.e. \(C_n=\Theta(n^2)\) when \(c_1,d\) are constants and costs are positive. This is useful when analyzing programs in which each subsequent iteration performs a fixed amount more operations than the previous iteration.

### 10.3. Sequential layout models

If rows of data have uniformly increasing numbers of elements, the total number of elements across multiple rows can be computed using the arithmetic series formula. For instance, if the first row has 10 elements, each subsequent row adds 2 elements, and there are 20 rows:

\[
S_{20}=\frac{20}{2}(10+48)=580.
\]

We used \(a_{20}=10+19\cdot2=48\).

## 11. Procedure for solving arithmetic progression problems

When encountering an arithmetic progression and sum problem, one can follow:

1. Identify the first term and indexing convention.
2. Find the common difference from the difference of two consecutive terms or from two known terms.
3. Determine the number of terms to compute.
4. Find the last term using the explicit formula if needed.
5. Apply \(S_n=\frac n2(a_1+a_n)\) or \(S_n=\frac n2(2a_1+(n-1)d)\).
6. Check the sign of the common difference, the number of terms, and the result by estimation.

For a sum from index \(m\) to \(n\), use the count \(n-m+1\), avoiding mistaking it for \(n-m\).

## 12. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Using \(a_n=a_1+nd\) when indexing starts at 1 | Added the common difference one extra time | Use \(a_n=a_1+(n-1)d\) |
| Confusing common difference with ratio | Arithmetic progressions use a constant difference | Subtract consecutive terms |
| Using \(n-m\) as the number of terms | Both endpoints of the index range are included | Use \(n-m+1\) |
| Forgetting to compute the last term | The sum formula requires both exact endpoints | Find \(a_n\) before substituting |
| Assuming the common difference must be positive | The common difference can be negative or 0 | Check the difference, do not assume increasing direction |
| Confusing arithmetic sums with geometric sums | The two sequence types have different formulas | Check consecutive differences or ratios |
| Ignoring integer overflow in programs | Intermediate values may exceed data type range | Use a sufficiently wide type or check bounds |
| Applying infinite sum formulas to arithmetic progressions | Partial sums generally do not converge when terms do not approach 0 | Check convergence conditions before speaking of an infinite sum |

## 13. Self-check exercises

**Question 1.** An arithmetic progression has \(a_1=7\), \(d=5\). Find \(a_{12}\).

**Question 2.** An arithmetic progression has \(a_4=14\) and \(a_9=34\). Find the common difference and the first term.

**Question 3.** Compute the sum of the first 25 terms of the sequence \(3,7,11,\ldots\).

**Question 4.** Compute the sum of terms from \(a_5\) to \(a_{12}\) of the arithmetic progression \(a_k=2+3(k-1)\).

**Question 5.** A loop starts at \(i=1\), increases by 4 each time, and runs while \(i\le30\). How many times does the loop execute? What is the sum of the processed values of \(i\)?

**Question 6.** Why does the arithmetic series sum formula still hold when the number of terms is odd?

**Question 7.** State the difference between an arithmetic progression and a geometric progression.

### Suggested answers

1. \(a_{12}=7+11\cdot5=62\).
2. \(d=(34-14)/(9-4)=4\); \(a_1=a_4-3d=14-12=2\).
3. \(a_{25}=3+24\cdot4=99\); \(S_{25}=25(3+99)/2=1275\).
4. \(a_5=14\), \(a_{12}=35\), there are 8 terms; the sum is \(8(14+35)/2=196\).
5. The values are \(1,5,9,13,17,21,25,29\), which is 8 iterations; the sum is \(8(1+29)/2=120\).
6. When pairing the forward and reverse sums, the middle term is added to itself; the two lines still form exactly \(n\) pairs summing to \(a_1+a_n\).
7. An arithmetic progression has a constant consecutive difference; a geometric progression has a constant consecutive ratio.

## Conclusion

An arithmetic progression is a sequence with a constant difference \(d\) between consecutive terms. With 1-based indexing, the general term is \(a_n=a_1+(n-1)d\), and the sum of the first \(n\) terms is \(S_n=\frac n2(a_1+a_n)=\frac n2(2a_1+(n-1)d)\). The sum formula can be explained by pairing terms from both ends or proved by induction. In computer science, arithmetic progressions help model loop indices, uniformly growing data counts, and total cost across multiple steps.
