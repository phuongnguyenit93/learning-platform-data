# Geometric progressions and finite geometric sums

Some quantities change by multiplying by the same factor at each step. The number of copies after each round doubles, the remaining value after each halving decreases by half, or an amount of money grows by the same percentage each period. Such processes are modeled by **geometric progressions**.

When we need to add values across multiple steps, we encounter **finite geometric sums**. The sum formula helps quickly compute the sum of very many terms without adding them one by one. In computer science, this structure appears when analyzing algorithms whose size grows or shrinks by a fixed factor, hierarchical trees, loop analysis, and exponential growth models.

This lesson belongs to the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. Understanding geometric sequences and sums helps learners describe step-by-step changes, derive general formulas, and analyze the total cost of algorithms.

## Learning objectives

After the lesson, learners can:

- Recognize a sequence as a geometric progression and identify its common ratio.
- Write the general term when the first term and common ratio are known.
- Compute any term of a geometric progression.
- Compute the finite sum of n terms when the common ratio is different from 1 or equal to 1.
- Explain and prove the sum formula by multiplying and subtracting two expressions.
- Handle cases where the common ratio is 0, negative, greater than 1, or between 0 and 1.
- Model practical problems using geometric progressions and geometric sums.
- Recognize geometric sums in algorithm complexity analysis.

## 1. Geometric sequences

A sequence of numbers \(a_1,a_2,\ldots\) is called a **geometric progression** if there exists a constant r such that each subsequent term equals the previous term multiplied by r:

\[
a_{n+1}=r\,a_n
\]

The constant r is called the **common ratio** of the geometric progression.

Example:

\[
3,\ 6,\ 12,\ 24,\ 48,\ldots
\]

This is a geometric progression with first term \(a_1=3\) and common ratio \(r=2\), because each term equals the immediately preceding term multiplied by 2.

Another example:

\[
81,\ 27,\ 9,\ 3,\ 1,\ldots
\]

It has \(a_1=81\) and \(r=\frac13\).

### 1.1. How to identify the common ratio

If \(a_n\ne0\), we can compute:

\[
r=\frac{a_{n+1}}{a_n}
\]

A sequence is a geometric progression if the ratio between two consecutive terms is constant at every position where division is defined.

For example, with the sequence:

\[
5,\ -10,\ 20,\ -40,\ 80,\ldots
\]

We have:

\[
\frac{-10}{5}=-2,\quad
\frac{20}{-10}=-2,\quad
\frac{-40}{20}=-2
\]

Therefore the common ratio is \(r=-2\).

One should not check only a single pair of terms. One must verify that the same ratio applies to the entire sequence. If a term is 0, using division may not be appropriate; in that case, check the condition \(a_{n+1}=r a_n\) directly.

### 1.2. General term

With first term \(a_1\) and common ratio r:

\[
\begin{aligned}
a_2&=a_1r\\
a_3&=a_1r^2\\
a_4&=a_1r^3\\
&\ \vdots
\end{aligned}
\]

Therefore, the n-th term is:

\[
\boxed{a_n=a_1r^{n-1}}
\]

The exponent is n−1 because to go from the first term to the n-th term, we multiply by r exactly n−1 times.

If the sequence is indexed from 0 with first term \(a_0\), the corresponding formula is:

\[
\boxed{a_n=a_0r^n}
\]

Both formulas describe the same pattern, differing only in indexing. One must clearly identify whether the first term is called \(a_0\) or \(a_1\) before substituting numbers.

### 1.3. Term calculation example

Given a geometric progression with \(a_1=4\), \(r=3\). Compute the sixth term.

Applying the formula:

\[
a_6=a_1r^{6-1}=4\cdot3^5
\]

Since \(3^5=243\), we obtain:

\[
a_6=4\cdot243=972
\]

### 1.4. Special common ratios

**Common ratio \(r=1\).** Every term equals the first term:

\[
a_n=a_1
\]

Example: \(7,7,7,7,\ldots\).

**Common ratio \(r=0\).** For any \(a_1\), the sequence starts with \(a_1\), after which every term equals 0:

\[
a_1,0,0,0,\ldots
\]

**Negative common ratio.** The signs of the terms usually alternate if the first term is nonzero. For example, with r = −2:

\[
1,-2,4,-8,16,\ldots
\]

**Common ratio with absolute value less than 1.** If \(0<|r|<1\), the magnitudes of the terms decrease toward 0, although the signs may alternate when r is negative.

**Common ratio with absolute value greater than 1.** If \(|r|>1\) and \(a_1\ne0\), the magnitudes of the terms grow exponentially.

## 2. Finite geometric sums

The sum of the first n terms of a geometric progression is denoted:

\[
S_n=a_1+a_2+\cdots+a_n
\]

Substituting the general term formula:

\[
S_n=a_1+a_1r+a_1r^2+\cdots+a_1r^{n-1}
\]

Factoring out \(a_1\):

\[
S_n=a_1(1+r+r^2+\cdots+r^{n-1})
\]

### 2.1. Formula when the common ratio is not 1

If \(r\ne1\), the sum of the first n terms is:

\[
\boxed{S_n=a_1\frac{1-r^n}{1-r}}
\]

It can be written in an equivalent form:

\[
\boxed{S_n=a_1\frac{r^n-1}{r-1}}
\]

The two expressions are equal because both the numerator and denominator in the second form are the negatives of the numerator and denominator in the first form.

### 2.2. Formula when the common ratio equals 1

When r = 1, every term equals \(a_1\), so:

\[
\boxed{S_n=na_1}
\]

Do not substitute r = 1 into the fractional formula in the previous section because the denominator \(1-r\) equals 0. This case requires using a separate formula.

### 2.3. Summary table

| Condition | n-th term | Sum of the first n terms |
|---|---|---|
| \(r\ne1\) | \(a_n=a_1r^{n-1}\) | \(S_n=a_1\dfrac{1-r^n}{1-r}\) |
| \(r=1\) | \(a_n=a_1\) | \(S_n=na_1\) |

Where n is a positive integer. If the sequence is indexed from 0 and has first term \(a_0\), the sum of the n terms \(a_0\) to \(a_{n-1}\) is \(a_0(1-r^n)/(1-r)\) when r is not 1.

## 3. Proof of the finite sum formula

We start from:

\[
S_n=a_1+a_1r+a_1r^2+\cdots+a_1r^{n-1}
\]

Multiply both sides by r:

\[
rS_n=a_1r+a_1r^2+\cdots+a_1r^{n-1}+a_1r^n
\]

Subtract the second expression from the first expression. The middle terms cancel pairwise:

\[
S_n-rS_n=a_1-a_1r^n
\]

Factor out common factors:

\[
S_n(1-r)=a_1(1-r^n)
\]

If \(r\ne1\), divide both sides by \(1-r\):

\[
S_n=a_1\frac{1-r^n}{1-r}
\]

That is the finite geometric sum formula.

If \(r=1\), the division above is invalid. Returning to the definition, we have n terms all equal to \(a_1\), so \(S_n=na_1\).

### 3.1. Why does the cancellation work?

The terms of a geometric sum have the consecutive form:

\[
a_1,\ a_1r,\ a_1r^2,\ldots,a_1r^{n-1}
\]

When multiplying the entire sum by r, each term shifts to the next position:

\[
a_1r,\ a_1r^2,\ldots,a_1r^{n-1},a_1r^n
\]

The two sequences are nearly identical; upon subtraction, all intermediate terms cancel out, leaving only the first term and the last term. This is why the formula can compute the sum of n terms with just one exponentiation and a few arithmetic operations.

## 4. Sum calculation examples

### 4.1. Common ratio greater than 1

Compute the sum of the first five terms of the sequence:

\[
2,\ 6,\ 18,\ 54,\ 162,\ldots
\]

We have \(a_1=2\), \(r=3\), \(n=5\). Since \(r\ne1\):

\[
S_5=2\cdot\frac{1-3^5}{1-3}
\]

\[
=2\cdot\frac{1-243}{-2}=242
\]

Verify by direct addition:

\[
2+6+18+54+162=242
\]

### 4.2. Common ratio between 0 and 1

Compute:

\[
16+8+4+2
\]

This is a geometric progression with \(a_1=16\), \(r=\frac12\), \(n=4\):

\[
S_4=16\cdot
\frac{1-(\frac12)^4}{1-\frac12}
\]

\[
=16\cdot\frac{1-\frac1{16}}{\frac12}
=16\cdot\frac{15}{16}\cdot2
=30
\]

The sum equals 30.

### 4.3. Negative common ratio

Compute the sum:

\[
16-8+4-2
\]

We have \(a_1=16\), \(r=-\frac12\), \(n=4\):

\[
S_4=16\cdot
\frac{1-(-\frac12)^4}{1-(-\frac12)}
\]

\[
=16\cdot\frac{1-\frac1{16}}{\frac32}
=16\cdot\frac{15}{16}\cdot\frac23
=10
\]

The negative sign of the common ratio makes the signs of the terms alternate; the sum formula still applies as usual.

### 4.4. Common ratio equal to 1

Compute the sum of 12 terms of the sequence:

\[
5,\ 5,\ 5,\ 5,\ldots
\]

Since r = 1 and \(a_1=5\):

\[
S_{12}=12\cdot5=60
\]

Do not use the formula with denominator \(1-r\) in this case.

### 4.5. Common ratio equal to 0

Given the sequence:

\[
9,\ 0,\ 0,\ 0,\ldots
\]

With \(a_1=9\), r = 0. The sum of the first n terms for positive n is:

\[
S_n=9
\]

Applying the formula for \(r\ne1\):

\[
S_n=9\cdot\frac{1-0^n}{1-0}=9
\]

The result is also correct.

## 5. Finding the first term, common ratio, or number of terms

Besides computing terms and sums, we often need to solve backwards for the parameters of a geometric progression.

### 5.1. Finding the common ratio from two terms

If \(a_1\) and \(a_n\) are known, with \(a_1\ne0\), we have:

\[
a_n=a_1r^{n-1}
\]

It follows that:

\[
r^{n-1}=\frac{a_n}{a_1}
\]

Finding r requires checking for real or integer solutions consistent with the given data. If n−1 is even, the equation may have two opposite-sign solutions; do not automatically choose only the positive root when the problem has not restricted r.

For example, if \(a_1=2\), \(a_4=54\), then:

\[
2r^3=54\Rightarrow r^3=27\Rightarrow r=3
\]

### 5.2. Finding the first term

If \(a_n\), r, and n are known:

\[
a_1=\frac{a_n}{r^{n-1}}
\]

The condition is that the division is defined; in particular, if r = 0 and n is greater than 1, then \(a_n=0\) is not enough to determine \(a_1\).

### 5.3. Finding the number of terms from the sum

For \(r\ne1\) and \(a_1\ne0\), if \(S_n\), \(a_1\), and r are known:

\[
S_n=a_1\frac{1-r^n}{1-r}
\]

We can rearrange to find \(r^n\):

\[
r^n=1-\frac{S_n(1-r)}{a_1}
\]

Then solve for n using logarithms if the given data allows and the expression is valid. In period-counting problems, n must be a non-negative integer or a positive integer according to the problem's convention; a real result from logarithms needs to be re-checked.

## 6. Increasing and decreasing behavior of geometric progressions

The general term:

\[
a_n=a_1r^{n-1}
\]

shows how the magnitude and sign of the terms change according to the common ratio.

| Condition on r | Behavior when \(a_1>0\) |
|---|---|
| \(r>1\) | Positive terms strictly increasing |
| \(r=1\) | Constant sequence |
| \(0<r<1\) | Positive terms decreasing toward 0 |
| \(r=0\) | Equal to 0 from the second term onward |
| \(-1<r<0\) | Alternating signs, magnitude decreasing toward 0 |
| \(r=-1\) | Alternating between two values \(a_1\) and \(-a_1\) |
| \(r<-1\) | Alternating signs, magnitude increasing |

If \(a_1<0\), the signs and increasing/decreasing directions of the numerical values change accordingly; the table above describes the case \(a_1>0\). When considering magnitude, the general rule depends on \(|r|\):

- \(|r|>1\): magnitude grows exponentially when the first term is nonzero.
- \(|r|<1\): magnitude decreases toward 0.
- \(|r|=1\): magnitude stays constant.

### 6.1. Example of growth by a fixed factor

An initial amount is 200 and increases by 10% after each period. After each period, the new amount equals 110% of the previous amount:

\[
r=1+0.10=1.1
\]

After n periods, if the initial period is treated as time 0:

\[
A_n=200(1.1)^n
\]

This is a geometric progression model. One must distinguish “after n periods” from “the n-th term” if using 1-based indexing.

### 6.2. Example of decay by a fixed percentage

A remaining capacity decreases by 20% on each processing step. Each step retains 80% of the previous value:

\[
r=0.8
\]

If there are initially 500 units, after n steps:

\[
A_n=500(0.8)^n
\]

As n increases, the value approaches 0, but in the mathematical model it does not necessarily reach 0 after a finite number of steps.

## 7. Applications of geometric sums in computer science

Geometric sums frequently appear when data size or amount of work changes by a fixed factor after each level or round.

### 7.1. Total number of nodes in a uniformly branching tree

Suppose a rooted tree has every internal node with exactly b child nodes. If the root is at level 0, the maximum number of nodes at each level is:

\[
1,\ b,\ b^2,\ b^3,\ldots,b^h
\]

where h is the depth of the tree. The total number of nodes from level 0 to level h is:

\[
N=1+b+b^2+\cdots+b^h
\]

For \(b\ne1\):

\[
\boxed{N=\frac{b^{h+1}-1}{b-1}}
\]

If b = 1, the tree has only one node at each level, so \(N=h+1\).

For example, a complete binary tree with h = 3:

\[
N=1+2+4+8=15
\]

By the formula:

\[
N=\frac{2^4-1}{2-1}=15
\]

This is the maximum number of nodes when every node at levels prior to h has all two child nodes.

### 7.2. Analyzing halving loops

Consider a process that handles n elements in the first pass, then each subsequent pass handles only half the number of elements of the previous pass:

\[
n,\ \frac n2,\ \frac n4,\ \frac n8,\ldots
\]

If n is a power of 2 and we stop when one element remains, the total units of work is:

\[
W=n+\frac n2+\frac n4+\cdots+1
\]

This is a geometric progression with \(a_1=n\), \(r=\frac12\), and last term 1. Since \(n=2^k\), there are \(k+1\) terms:

\[
W=n\cdot
\frac{1-(\frac12)^{k+1}}{1-\frac12}
=2n-1
\]

Therefore:

\[
W<2n
\]

The total work grows linearly in n, so it has complexity \(O(n)\), even though the number of processing passes only grows as \(O(\log n)\).

One must distinguish the number of iterations from the total amount of work. A single pass can process many elements; a small number of passes does not automatically mean a small total cost.

### 7.3. Analyzing doubling loops

If the number of elements processed each pass doubles:

\[
1,\ 2,\ 4,\ 8,\ldots,2^{k-1}
\]

then the total after k passes is:

\[
W=1+2+4+\cdots+2^{k-1}=2^k-1
\]

This sum grows exponentially in k. Thus, a process in which the amount of work doubles at each round can quickly become expensive.

### 7.4. Divide and conquer and total cost across levels

In some divide-and-conquer algorithms, each level of the recursion tree has a number of subproblems or amount of work that changes geometrically. If the cost at level i is:

\[
C_i=C_0r^i
\]

and there are L levels, the total cost is:

\[
T=C_0+C_0r+\cdots+C_0r^{L-1}
\]

When \(r\ne1\):

\[
T=C_0\frac{1-r^L}{1-r}
\]

This analysis helps estimate total work across all levels. However, one must accurately determine the cost of each level and the number of levels before applying the formula; not every recurrence forms a simple geometric sum.

### 7.5. Data replication across multiple generations

Suppose each node in a network creates b new copies in the next step. The number of new copies at each step has the form:

\[
b,\ b^2,\ b^3,\ldots,b^n
\]

The total number of new copies across n steps is:

\[
b+b^2+\cdots+b^n
=b\frac{b^n-1}{b-1}
\]

with \(b\ne1\). This model can be used to estimate replication load, number of spawned tasks, or propagation scale in a system. When b is greater than 1, the quantity grows very rapidly and requires limiting or control mechanisms.

## 8. Distinguishing finite sums and infinite sums

This lesson focuses on **finite sums**, meaning adding only a definite number n of terms:

\[
S_n=a_1+a_1r+\cdots+a_1r^{n-1}
\]

A related concept is the infinite sum:

\[
a_1+a_1r+a_1r^2+\cdots
\]

An infinite sum is not to be understood simply as applying the finite formula with n equal to infinity. We must examine the limit of the partial sums \(S_n\). When \(|r|<1\), the limit exists and equals \(a_1/(1-r)\); if \(|r|\geq1\), the infinite sum usually does not converge, except for special cases such as the all-zero sequence.

For example, with \(a_1=8\), \(r=\frac12\), the finite sum of four terms is:

\[
8+4+2+1=15
\]

while the infinite sum has value 16 in the limit. These are two different objects: a finite sum has a last term, whereas an infinite sum is defined by a limit.

## 9. Common mistakes

**Confusing the n-th term with the term having exponent n.** With 1-based indexing, the formula is \(a_n=a_1r^{n-1}\). With 0-based indexing, the formula is \(a_n=a_0r^n\).

**Forgetting the case \(r=1\).** The fractional formula has denominator \(1-r\), so it does not apply when r = 1. In that case \(S_n=na_1\).

**Confusing the number of terms with the last exponent.** The sequence from \(a_1\) to \(a_1r^{n-1}\) has n terms, yet the largest exponent is n−1.

**Using the wrong common ratio.** The common ratio is the ratio of a subsequent term divided by the preceding term, not the difference between two terms.

**Ignoring the negative sign of the common ratio.** If r is negative, the signs of the terms alternate. The sum formula still holds, but signs must be kept when substituting numbers.

**Considering only \(r>0\).** A geometric progression can have a negative common ratio or 0.

**Using the finite sum formula for an infinite sum.** An infinite sum requires checking convergence via a limit; one cannot simply replace n with infinity.

**Misjudging complexity from the number of loop iterations.** The cost of each iteration must be summed. An iteration processing n elements and an iteration processing one element have different costs.

**Forgetting to check the first term and time index.** “After n periods” usually corresponds to \(a_0r^n\), whereas “the n-th term” under 1-based indexing is \(a_1r^{n-1}\).

## 10. Procedure for solving geometric progression problems

When encountering a problem, follow these steps:

1. **Determine whether the sequence is a geometric progression.** Check the ratio between consecutive terms or the condition \(a_{n+1}=ra_n\).
2. **Determine the indexing convention.** Clearly state whether the first term is \(a_0\) or \(a_1\).
3. **Find the first term and common ratio.** Record the units and meaning of r if a practical problem involves growth/decay rates.
4. **Choose the appropriate formula.** Use \(a_n=a_1r^{n-1}\) to compute a term; use the \(S_n\) formula to compute a sum.
5. **Check the case of r.** If r = 1, use \(S_n=na_1\); if r is negative, preserve alternating signs properly.
6. **Count the number of terms accurately.** If starting at level 0 and ending at level h, the number of levels is h+1.
7. **Verify the result.** For small n, try adding directly or writing out a few terms to catch index mismatches.
8. **When analyzing algorithms, sum the cost of each level/iteration.** Do not just count the number of iterations; determine the work inside each iteration.

## 11. Self-check exercises

### Exercise 1: Identifying the common ratio

Given the sequence \(4,12,36,108,\ldots\). Find the first term and common ratio.

**Answer:** \(a_1=4\), \(r=3\), because each subsequent term equals the previous term multiplied by 3.

### Exercise 2: Computing a term

A geometric progression has \(a_1=5\), \(r=2\). Compute \(a_8\).

**Answer:** \(a_8=5\cdot2^7=640\).

### Exercise 3: Computing a finite sum

Compute the sum of the first six terms of the geometric progression \(3,6,12,\ldots\).

**Answer:** \(a_1=3\), \(r=2\), \(n=6\):

\[
S_6=3\frac{1-2^6}{1-2}
=3\cdot63=189
\]

### Exercise 4: Case where common ratio equals 1

A sequence has 15 terms, each equal to 4. Compute the sum.

**Answer:** \(r=1\), \(S_{15}=15\cdot4=60\).

### Exercise 5: Negative common ratio

Compute the sum of the first four terms of the sequence \(8,-4,2,-1,\ldots\).

**Answer:** \(a_1=8\), \(r=-\frac12\), \(n=4\):

\[
S_4=8\frac{1-(-\frac12)^4}{1+\frac12}
=8\cdot\frac{15}{16}\cdot\frac23=5
\]

### Exercise 6: Binary tree

A complete binary tree has levels from 0 to 4. Compute the maximum number of nodes.

**Answer:** \(1+2+4+8+16=31\), or \((2^5-1)/(2-1)=31\).

### Exercise 7: Total loop cost

An algorithm processes n elements, then half as many elements, then continues halving down to one element. If n is a power of 2, what is the total number of elements processed?

**Answer:** \(n+n/2+\cdots+1=2n-1\). The total cost is \(O(n)\).

### Exercise 8: Doubling

A process creates 1 task in the first step and the number of new tasks doubles at each step. What is the total number of new tasks in 10 steps?

**Answer:** \(1+2+\cdots+2^9=2^{10}-1=1023\).

## Conclusion

A geometric progression is a sequence in which each term is generated by multiplying the previous term by a fixed common ratio. The n-th term has the form \(a_n=a_1r^{n-1}\). The sum of the first n terms has the formula \(S_n=a_1(1-r^n)/(1-r)\) when \(r\ne1\), and \(S_n=na_1\) when r = 1. The sum formula is proved by multiplying the sum by r and subtracting the two expressions so that the intermediate terms cancel out. In computer science, geometric sums help analyze the number of nodes per level, work that grows or shrinks per round, and the total cost of hierarchical processes.
