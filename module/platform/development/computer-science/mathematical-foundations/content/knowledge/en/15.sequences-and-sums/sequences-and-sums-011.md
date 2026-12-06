# Basic inequalities and bounding summations

When analyzing a sequence or an algorithm, we often do not need to know the exact value of a sum. Many times it suffices to prove that the sum does not exceed an upper bound, is no smaller than a lower bound, or grows at a certain rate when the input size is large. Inequalities provide the tools to carry out such arguments.

In discrete mathematics and computer science, bounding summations appears when counting iterations, analyzing nested loops, estimating operation counts, proving memory bounds, and comparing growth rates. This lesson presents commonly used inequality rules, basic summation formulas, and how to combine them to find bounds.

## 1. Rules for manipulating inequalities

### 1.1. Adding the same number

For real numbers \(a,b,c\), if:

\[
a\leq b,
\]

then:

\[
a+c\leq b+c.
\]

Adding or subtracting the same number on both sides does not change the direction of an inequality.

For example, from \(n\leq 2n+3\), we can subtract \(n\) from both sides to get \(0\leq n+3\).

### 1.2. Multiplying or dividing by a positive number

If \(a\leq b\) and \(c>0\), then:

\[
ac\leq bc,\qquad \frac{a}{c}\leq\frac{b}{c}.
\]

The direction of the inequality is preserved when multiplying or dividing by a positive number.

### 1.3. Multiplying or dividing by a negative number

If \(a\leq b\) and \(c<0\), then:

\[
ac\geq bc.
\]

The direction of the inequality is reversed when multiplying or dividing by a negative number.

Example:

\[
2<5\quad\Longrightarrow\quad -2>-5.
\]

A common mistake is multiplying both sides by an expression containing variables without checking the sign of that expression. Before multiplying or dividing, one must determine whether the expression is positive, negative, or possibly zero.

### 1.4. Taking reciprocals

If \(0<a\leq b\), then:

\[
\frac1a\geq\frac1b.
\]

On positive numbers, the function \(1/x\) decreases: the larger the original number, the smaller its reciprocal.

For example, with \(k\geq1\):

\[
\frac1{k+1}\leq\frac1k.
\]

### 1.5. Squaring

If \(0\leq a\leq b\), then:

\[
a^2\leq b^2.
\]

The non-negativity condition is very important. If negative numbers are allowed, squaring does not preserve order across the entire number line: for instance \(-3<-2\) yet \(9>4\).

### 1.6. Term-by-term comparison and summation

If:

\[
a_k\leq b_k\qquad (1\leq k\leq n),
\]

then:

\[
\sum_{k=1}^{n}a_k\leq
\sum_{k=1}^{n}b_k.
\]

This is the most important sum-comparison principle: simply bound each term in the same direction and add them together.

If \(0\leq a_k\leq b_k\), the sum of non-negative terms also satisfies:

\[
0\leq\sum_{k=1}^{n}a_k
\leq\sum_{k=1}^{n}b_k.
\]

## 2. Triangle inequality and absolute value comparisons

### 2.1. Absolute value

For a real number \(x\):

\[
|x|=
\begin{cases}
x,&x\geq0,\\
-x,&x<0.
\end{cases}
\]

Absolute value represents the distance from \(x\) to 0. Some basic properties:

\[
|x|\geq0,\qquad |-x|=|x|,\qquad |xy|=|x||y|.
\]

### 2.2. Triangle inequality

For two real or complex numbers \(a,b\):

\[
\boxed{|a+b|\leq|a|+|b|.}
\]

Applying repeatedly for \(n\) numbers:

\[
\left|\sum_{k=1}^{n}a_k\right|
\leq\sum_{k=1}^{n}|a_k|.
\]

Since:

\[
-|a_k|\leq a_k\leq|a_k|,
\]

the sum also satisfies:

\[
-\sum_{k=1}^{n}|a_k|
\leq\sum_{k=1}^{n}a_k
\leq\sum_{k=1}^{n}|a_k|.
\]

### 2.3. Application when terms have signs

If a sum has both positive and negative terms, one cannot simply sum upper bounds of the positive terms while ignoring negative terms. The triangle inequality gives a safe upper bound:

\[
\left|a_1+a_2+\cdots+a_n\right|
\leq |a_1|+|a_2|+\cdots+|a_n|.
\]

This bound is sometimes not tight, because it ignores possible cancellation between opposite-sign terms. However, it is always useful when a simple bound is needed.

## 3. Arithmetic mean – geometric mean inequality

### 3.1. Statement

For \(n\) non-negative real numbers \(x_1,\ldots,x_n\):

\[
\boxed{
\frac{x_1+x_2+\cdots+x_n}{n}
\geq
\sqrt[n]{x_1x_2\cdots x_n}.
}
\]

This is the **arithmetic mean – geometric mean** (AM–GM) inequality.

Written equivalently:

\[
\sum_{k=1}^{n}x_k
\geq n\sqrt[n]{\prod_{k=1}^{n}x_k}.
\]

Equality holds if and only if the numbers \(x_1,\ldots,x_n\) are all equal.

### 3.2. The two-number case

For \(a,b\geq0\):

\[
\frac{a+b}{2}\geq\sqrt{ab}.
\]

Squaring both non-negative sides gives:

\[
\frac{(a+b)^2}{4}\geq ab
\]

or:

\[
(a-b)^2\geq0.
\]

Equality holds when \(a=b\).

### 3.3. Using AM–GM to bound sums

Suppose \(x_1,\ldots,x_n>0\) and their product is known:

\[
\prod_{k=1}^{n}x_k=P.
\]

AM–GM gives:

\[
\sum_{k=1}^{n}x_k\geq nP^{1/n}.
\]

This is a lower bound for the sum. For example, if \(x_1x_2x_3x_4=16\), then:

\[
x_1+x_2+x_3+x_4
\geq4\sqrt[4]{16}=8.
\]

### 3.4. Application to bounding expressions of the form \(x+n/x\)

For \(x>0\) and \(n>0\):

\[
x+\frac{n}{x}
\geq2\sqrt{x\cdot\frac{n}{x}}
=2\sqrt n.
\]

AM–GM helps find a lower bound without solving an optimization problem via derivatives.

## 4. Cauchy–Schwarz inequality

### 4.1. Statement

For two sequences of real numbers \(a_1,\ldots,a_n\) and \(b_1,\ldots,b_n\):

\[
\boxed{
\left(\sum_{k=1}^{n}a_kb_k\right)^2
\leq
\left(\sum_{k=1}^{n}a_k^2\right)
\left(\sum_{k=1}^{n}b_k^2\right).
}
\]

This is the **Cauchy–Schwarz** inequality.

A special case, choosing \(b_k=1\):

\[
\boxed{
\left(\sum_{k=1}^{n}a_k\right)^2
\leq n\sum_{k=1}^{n}a_k^2.
}
\]

Therefore:

\[
\left|\sum_{k=1}^{n}a_k\right|
\leq\sqrt{n\sum_{k=1}^{n}a_k^2}.
\]

### 4.2. Example

Let \(a_1,\ldots,a_n\) be real numbers. If:

\[
\sum_{k=1}^{n}a_k^2\leq M,
\]

then:

\[
\left|\sum_{k=1}^{n}a_k\right|
\leq\sqrt{nM}.
\]

We converted a bound on the sum of squares into a bound on the absolute value of the sum.

### 4.3. Equality case

Equality in Cauchy–Schwarz holds when the two vectors \((a_1,\ldots,a_n)\) and \((b_1,\ldots,b_n)\) are linearly dependent, i.e., one vector is a multiple of the other (including the zero vector case).

In the special case \(b_k=1\), equality holds when all \(a_k\) are equal.

### 4.4. When to use it?

Cauchy–Schwarz is useful when:

- Needing to bound the sum of products of two sequences.
- Knowing the sum of squares but needing to bound the ordinary sum.
- Analyzing errors or sums of components.
- Converting a multi-variable expression into a product of two easily bounded quantities.

## 5. Bernoulli's inequality and logarithms

### 5.1. Bernoulli's inequality

For an integer \(n\geq0\) and a real number \(x\geq-1\):

\[
\boxed{(1+x)^n\geq1+nx.}
\]

For example, with \(x\geq0\):

\[
(1+x)^n\geq1+nx.
\]

This inequality is often used to bound powers or prove that a sequence increases.

### 5.2. Two basic logarithm bounds

For \(x>-1\):

\[
\boxed{\ln(1+x)\leq x.}
\]

For \(x\geq0\), we also have:

\[
\boxed{\frac{x}{1+x}\leq\ln(1+x)\leq x.}
\]

These bounds allow replacing logarithms with simpler rational expressions when evaluating sums.

Substituting \(x=1/k\), with \(k\geq1\):

\[
\frac{1}{k+1}
\leq\ln\left(1+\frac1k\right)
\leq\frac1k.
\]

This is a key step for bounding the harmonic sum.

### 5.3. Bound for the exponential function

For all real numbers \(x\):

\[
1+x\leq e^x.
\]

In particular, for \(x\geq0\), the power \((1+x)^n\) can be bounded above by \(e^{nx}\):

\[
(1+x)^n\leq e^{nx}.
\]

Combining with Bernoulli:

\[
1+nx\leq(1+x)^n\leq e^{nx}
\qquad(x\geq0).
\]

These bounds are useful when analyzing products of many factors close to 1, or probabilities and step-by-step growth.

## 6. Arithmetic series sum

### 6.1. Sum of the first natural numbers

The sum:

\[
S_n=1+2+\cdots+n
\]

has the formula:

\[
\boxed{S_n=\frac{n(n+1)}2.}
\]

One proof pairs the first and last numbers:

\[
1+n=2+(n-1)=\cdots=n+1.
\]

There are \(n\) terms; pairing gives total \(n(n+1)\), then divide by two because each term is counted twice.

### 6.2. Sum of an arbitrary arithmetic progression

For an arithmetic progression with first term \(a\), common difference \(d\), and \(n\) terms:

\[
a+(a+d)+\cdots+(a+(n-1)d)
=\frac{n}{2}\left(2a+(n-1)d\right).
\]

### 6.3. Growth bounds

For \(n\geq1\):

\[
\frac{n^2}{2}
\leq\frac{n(n+1)}2
\leq n^2.
\]

Therefore:

\[
\sum_{k=1}^{n}k=\Theta(n^2).
\]

Here \(\Theta(n^2)\) means the sum is bounded below and above by positive constants times \(n^2\), for sufficiently large \(n\).

## 7. Sum of squares and sum of cubes

### 7.1. Sum of squares

We have:

\[
\boxed{
\sum_{k=1}^{n}k^2
=1^2+2^2+\cdots+n^2
=\frac{n(n+1)(2n+1)}6.
}
\]

Expanding shows the highest-degree term is \(n^3/3\). Therefore:

\[
\sum_{k=1}^{n}k^2=\Theta(n^3).
\]

### 7.2. Sum of cubes

A neat formula is:

\[
\boxed{
\sum_{k=1}^{n}k^3
=\left(\frac{n(n+1)}2\right)^2.
}
\]

Since the sum of natural numbers is \(\Theta(n^2)\), the square of that sum is \(\Theta(n^4)\). Therefore:

\[
\sum_{k=1}^{n}k^3=\Theta(n^4).
\]

### 7.3. General power sum

For a fixed real number \(p\geq0\):

\[
\boxed{
\sum_{k=1}^{n}k^p=\Theta(n^{p+1}).
}
\]

This result can be proved by comparing with the integral of the increasing function \(x^p\). We will use the integral method in a later section.

## 8. Geometric series sum

### 8.1. Finite sum formula

For \(r\ne1\):

\[
\boxed{
\sum_{k=0}^{n}r^k
=1+r+r^2+\cdots+r^n
=\frac{r^{n+1}-1}{r-1}.
}
\]

If \(r=1\), the sum has \(n+1\) terms equal to 1, so the sum is \(n+1\).

### 8.2. The case \(0\leq r<1\)

For \(0\leq r<1\):

\[
1+r+\cdots+r^n
\leq\frac{1}{1-r}.
\]

As \(n\rightarrow\infty\), the sum approaches:

\[
\boxed{\sum_{k=0}^{\infty}r^k=\frac1{1-r}.}
\]

This is an example of an infinite sum having a finite value.

### 8.3. The case \(r>1\)

For \(r>1\), the sum grows at the same order as its largest term:

\[
\sum_{k=0}^{n}r^k=\Theta(r^n).
\]

Because:

\[
r^n\leq\sum_{k=0}^{n}r^k
\leq\frac{r^{n+1}}{r-1}.
\]

For algorithm analysis, a loop whose iteration count grows by powers usually generates exponential cost.

## 9. Harmonic sum

### 9.1. Definition

The \(n\)-th harmonic sum is:

\[
\boxed{
H_n=\sum_{k=1}^{n}\frac1k
=1+\frac12+\frac13+\cdots+\frac1n.
}
\]

This sum grows slower than any positive power of \(n\), yet still remains unbounded as \(n\) approaches infinity.

### 9.2. Lower bound using logarithms

From:

\[
\ln\left(1+\frac1k\right)\leq\frac1k,
\]

summing from \(k=1\) to \(n\):

\[
\sum_{k=1}^{n}\ln\left(1+\frac1k\right)
\leq H_n.
\]

The logarithms on the left-hand side telescope by logarithm properties:

\[
\ln2+\ln\frac32+\cdots+\ln\frac{n+1}{n}
=\ln(n+1).
\]

It follows that:

\[
\boxed{\ln(n+1)\leq H_n.}
\]

### 9.3. Upper bound using logarithms

For \(k\geq2\):

\[
\frac1k\leq\int_{k-1}^{k}\frac1x\,dx.
\]

Summing from \(k=2\) to \(n\):

\[
\sum_{k=2}^{n}\frac1k
\leq\int_1^n\frac1x\,dx
=\ln n.
\]

Therefore:

\[
\boxed{H_n\leq1+\ln n.}
\]

Combining both bounds:

\[
\boxed{\ln(n+1)\leq H_n\leq1+\ln n.}
\]

Thus:

\[
H_n=\Theta(\log n).
\]

### 9.4. Meaning in algorithms

The harmonic sum frequently appears when the inner loop runs approximately \(n/i\) times in the \(i\)-th outer iteration:

\[
\sum_{i=1}^{n}\frac{n}{i}
=nH_n
=\Theta(n\log n).
\]

This is a common source of \(O(n\log n)\) complexity.

## 10. Bounding sums using integrals

### 10.1. Comparison principle

Let \(f(x)\geq0\) be a decreasing function on \([1,\infty)\). For each integer \(k\geq1\), on the interval \([k,k+1]\):

\[
f(k+1)\leq f(x)\leq f(k).
\]

Integrating and summing the intervals, we obtain:

\[
\boxed{
\int_1^{n+1}f(x)\,dx
\leq\sum_{k=1}^{n}f(k)
\leq f(1)+\int_1^nf(x)\,dx.
}
\]

This is the integral criterion for bounding sums of non-negative decreasing functions.

### 10.2. Example with the harmonic sum

Choose \(f(x)=1/x\), which is positive and decreasing on \([1,\infty)\). We get:

\[
\int_1^{n+1}\frac1x\,dx
\leq H_n
\leq1+\int_1^n\frac1x\,dx.
\]

Therefore:

\[
\ln(n+1)\leq H_n\leq1+\ln n.
\]

### 10.3. Sum of inverse squares

Choose \(f(x)=1/x^2\):

\[
\sum_{k=1}^{n}\frac1{k^2}
\leq1+\int_1^n\frac1{x^2}\,dx.
\]

For \(n\geq1\):

\[
\int_1^n\frac1{x^2}\,dx
=1-\frac1n<1.
\]

It follows that:

\[
\sum_{k=1}^{n}\frac1{k^2}<2.
\]

Thus the sum of inverse squares is bounded above by a constant independent of \(n\). The infinite sum \(\sum_{k=1}^{\infty}1/k^2\) converges; proving its exact value is not necessary to obtain this upper bound.

### 10.4. Power sums via integrals

In the case \(p=0\), the sum equals \(n\), so the result holds. For \(p>0\), the function \(f(x)=x^p\) is non-decreasing on \([0,\infty)\). On \([k-1,k]\), we have \(x^p\leq k^p\), so:

\[
\int_0^n x^p\,dx
\leq\sum_{k=1}^{n}k^p.
\]

On the other hand, on \([k,k+1]\), \(x^p\geq k^p\), so:

\[
\sum_{k=1}^{n}k^p
\leq\int_1^{n+1}x^p\,dx.
\]

Evaluating the integrals:

\[
\frac{n^{p+1}}{p+1}
\leq\sum_{k=1}^{n}k^p
\leq\frac{(n+1)^{p+1}-1}{p+1}.
\]

Both bounds have order \(n^{p+1}\), so:

\[
\sum_{k=1}^{n}k^p=\Theta(n^{p+1}).
\]

## 11. Telescoping sums

### 11.1. Idea of cancellation

A sum of the form:

\[
\sum_{k=1}^{n}(a_k-a_{k+1})
\]

is called a telescoping sum if the intermediate terms cancel when expanded:

\[
(a_1-a_2)+(a_2-a_3)+\cdots+(a_n-a_{n+1})
=a_1-a_{n+1}.
\]

Therefore:

\[
\boxed{
\sum_{k=1}^{n}(a_k-a_{k+1})
=a_1-a_{n+1}.
}
\]

### 11.2. Example of partial fraction decomposition

We have:

\[
\frac1{k(k+1)}
=\frac1k-\frac1{k+1}.
\]

Therefore:

\[
\begin{aligned}
\sum_{k=1}^{n}\frac1{k(k+1)}
&=\sum_{k=1}^{n}\left(\frac1k-\frac1{k+1}\right)\\
&=1-\frac1{n+1}\\
&=\frac{n}{n+1}.
\end{aligned}
\]

It follows that the sum is always less than 1 and approaches 1 as \(n\) increases without bound.

### 11.3. When to look for telescoping form?

If a term has a denominator that is a product of two consecutive expressions, or has the form of a difference between two nearly identical fractions, try decomposing into:

\[
a_k-a_{k+1}.
\]

This method often yields an exact formula, tighter than bounding each term individually.

## 12. Term-wise sum comparison

### 12.1. Simple upper bound

If \(0\leq a_k\leq M\) for all \(1\leq k\leq n\), then:

\[
0\leq\sum_{k=1}^{n}a_k\leq nM.
\]

If \(a_k\leq M_k\), we have:

\[
\sum_{k=1}^{n}a_k\leq\sum_{k=1}^{n}M_k.
\]

This is a direct bounding approach when each term has an easily computed bound.

### 12.2. Splitting the summation range into segments

Sometimes a single bound does not fit all indices. We can split the sum:

\[
\sum_{k=1}^{n}a_k
=\sum_{k=1}^{m}a_k+\sum_{k=m+1}^{n}a_k
\]

and use two different bounds on the two segments.

For example, if \(a_k\leq1\) for all \(k\), while \(a_k\leq1/k\) when \(k\geq m\), then:

\[
\sum_{k=1}^{n}a_k
\leq m+\sum_{k=m+1}^{n}\frac1k.
\]

Splitting segments is useful when terms change behavior across a threshold.

### 12.3. Separating the largest term

For non-negative numbers:

\[
\sum_{k=1}^{n}a_k
\leq n\max_{1\leq k\leq n}a_k.
\]

Sometimes a tighter bound can be obtained by separating out the largest term or a few initial terms:

\[
\sum_{k=1}^{n}a_k
=a_1+\sum_{k=2}^{n}a_k.
\]

Initial terms may be large, while the tail may decay rapidly and be easy to bound by an integral or geometric progression.

## 13. Sums in algorithm analysis

### 13.1. Linear nested loops

Consider:

    count = 0
    for i in range(1, n + 1):
        for j in range(1, i + 1):
            count += 1

The outer loop runs \(n\) times. In the \(i\)-th outer iteration, the inner loop runs \(i\) times. The total number of inner loop body executions is:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2).
\]

One should not merely multiply the maximum iteration counts of the two loops as \(n\cdot n\) and conclude that as exact; counting via sums gives the actual iteration count and growth order.

### 13.2. Loops with iteration count decreasing by index

Consider:

    count = 0
    for i in range(1, n + 1):
        for j in range(1, n // i + 1):
            count += 1

The inner loop runs \(\lfloor n/i\rfloor\) times in the \(i\)-th outer iteration. Because:

\[
\frac ni-1
\leq\left\lfloor\frac ni\right\rfloor
\leq\frac ni,
\]

we have:

\[
nH_n-n
\leq T(n)
\leq nH_n.
\]

With \(H_n=\Theta(\log n)\), it follows that:

\[
T(n)=\Theta(n\log n).
\]

### 13.3. Doubling loop

Consider:

    i = 1
    while i <= n:
        process(i)
        i *= 2

After \(k\) updates, \(i=2^k\). The loop stops when:

\[
2^k>n.
\]

It follows that:

\[
k>\log_2 n.
\]

The number of iterations is \(\lfloor\log_2 n\rfloor+1\) for \(n\geq1\), so:

\[
T(n)=\Theta(\log n).
\]

### 13.4. Geometric sum in divide-and-conquer algorithms

If each level of a process has cost decreasing by half:

\[
n+\frac n2+\frac n4+\cdots+1,
\]

then this is a geometric sum with common ratio \(1/2\), so:

\[
n+\frac n2+\frac n4+\cdots+1<2n.
\]

The total cost across all levels is \(O(n)\), even though there are multiple levels.

### 13.5. Harmonic sum in divisor-stepping loops

A common pattern is:

    for i in range(1, n + 1):
        for j in range(i, n + 1, i):
            process(j)

In the \(i\)-th outer iteration, the inner loop processes multiples of \(i\) not exceeding \(n\), which has \(\lfloor n/i\rfloor\) elements. Total number of executions:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
=\Theta(n\log n).
\]

This is an example showing that analyzing an algorithm may require combining floor-function bounds with harmonic sums.

## 14. Choosing the right bound

When needing to evaluate a sum, consider tools according to the characteristics of the terms:

| Form of sum or term | Usually suitable tool | Typical bound or result |
|---|---|---|
| \(1+2+\cdots+n\) | Arithmetic series formula | \(\Theta(n^2)\) |
| \(1^2+2^2+\cdots+n^2\) | Sum of squares formula | \(\Theta(n^3)\) |
| \(r^0+r^1+\cdots+r^n\) | Geometric progression | \(O(1)\) if \(0\leq r<1\); \(\Theta(r^n)\) if fixed \(r>1\) |
| \(\sum 1/k\) | Integral or logarithm comparison | \(\Theta(\log n)\) |
| \(\sum 1/k^p,\;p>1\) | Integral comparison | Bounded above by a constant |
| \(\sum k^p,\;p\geq0\) | Integral comparison | \(\Theta(n^{p+1})\) |
| \(\sum(a_k-a_{k+1})\) | Telescoping | Only two boundary terms remain |
| Sum with alternating/signed terms | Triangle inequality | \(\left|\sum a_k\right|\leq\sum|a_k|\) |
| Sum of products of two sequences | Cauchy–Schwarz | Bounded by product of two squared norms |

A good bound must be both correct and sufficiently useful. A bound that is too loose can still prove a limit, but may not suffice to determine the growth order.

## 15. Procedure for bounding a sum

A summation problem can be solved in the following sequence:

1. **Identify the index domain:** where does the sum start, where does it end, are any indices skipped?
2. **Check signs:** are the terms non-negative or are there negative terms; this determines whether direct comparison suffices or absolute values are needed.
3. **Look for structure:** arithmetic progression, geometric progression, power sum, harmonic, telescoping, or another form.
4. **Choose tools:** use formulas, term-wise comparison, AM–GM, Cauchy–Schwarz, logarithms, or integrals.
5. **Split segments if needed:** handle initial terms and the tail separately, or split at a threshold.
6. **Add the bounds:** preserve inequality directions and applicability conditions.
7. **Simplify growth order:** drop constants and lower-order terms when the goal is \(\Theta\), \(O\), or \(\Omega\).
8. **Verify the bound:** test with small values and check equality or boundary conditions to catch index errors.

When proving \(T(n)=\Theta(g(n))\), one must have both an upper bound and a lower bound:

\[
c_1g(n)\leq T(n)\leq c_2g(n)
\]

with positive constants \(c_1,c_2>0\) and all sufficiently large \(n\). Proving only one direction yields only \(O\) or \(\Omega\), not enough to conclude \(\Theta\).

## 16. Common mistakes

- **Multiplying by an expression of unknown sign:** can reverse the direction of the inequality.
- **Taking reciprocals without requiring positivity:** the reciprocal rule needs appropriate conditions.
- **Squaring both sides containing negative numbers:** squaring does not preserve order across the whole number line.
- **Adding bounds in mismatched directions:** when adding inequalities, the same direction must be maintained.
- **Ignoring absolute values:** a sum with negative terms can cancel; if bounding magnitude, use \(\left|\sum a_k\right|\leq\sum|a_k|\).
- **Confusing the harmonic sum with the sum of inverse squares:** \(H_n\) grows like \(\log n\), while \(\sum 1/k^2\) is bounded.
- **Applying the geometric progression formula when \(r=1\):** this case must be handled separately.
- **Forgetting the starting index:** a sum from \(k=0\) can differ from a sum from \(k=1\) by one term.
- **Using integrals without checking monotonicity:** integral bounds depend on whether the function increases or decreases and on the domain considered.
- **Concluding \(\Theta\) from one bound:** both upper and lower bounds are needed.
- **Using an overly loose bound:** an \(O(n^2)\) bound cannot replace a \(\Theta(n\log n)\) conclusion when a tighter order is needed.

## 17. Self-check

1. When multiplying both sides of an inequality by a negative number, what happens?
2. If \(0<a\leq b\), compare \(1/a\) and \(1/b\).
3. State the triangle inequality for a sum of \(n\) numbers.
4. What bound does AM–GM give for a sum when the product of non-negative numbers is known?
5. Write the special case of Cauchy–Schwarz with \(b_k=1\).
6. Compute \(1+2+\cdots+n\).
7. To which growth order does the sum \(1+2+\cdots+n\) belong?
8. What logarithmic upper and lower bounds does the sum \(1+1/2+\cdots+1/n\) have?
9. Why is the sum \(\sum_{k=1}^{n}1/k^2\) bounded above independently of \(n\)?
10. What does the telescoping sum \(\sum_{k=1}^{n}(a_k-a_{k+1})\) simplify to?
11. Why does a loop with inner iteration count \(\lfloor n/i\rfloor\) produce a \(\Theta(n\log n)\) sum?
12. What must be proved to conclude \(T(n)=\Theta(g(n))\)?

**Suggested answers:**

1. The direction of the inequality is reversed.
2. \(1/a\geq1/b\).
3. \(\left|\sum_{k=1}^{n}a_k\right|\leq\sum_{k=1}^{n}|a_k|\).
4. \(\sum x_k\geq n(\prod x_k)^{1/n}\).
5. \((\sum a_k)^2\leq n\sum a_k^2\).
6. \(n(n+1)/2\).
7. \(\Theta(n^2)\).
8. \(\ln(n+1)\leq H_n\leq1+\ln n\).
9. Integral comparison gives \(\sum 1/k^2<2\).
10. \(a_1-a_{n+1}\).
11. Because the sum lies between \(nH_n-n\) and \(nH_n\), and \(H_n=\Theta(\log n)\).
12. Both a lower bound \(c_1g(n)\leq T(n)\) and an upper bound \(T(n)\leq c_2g(n)\) with positive constants for sufficiently large \(n\).

## 18. Connections to subsequent topics

Inequalities allow replacing an unwieldy expression with a simpler one while still controlling an upper or lower bound. By combining summation formulas, term-by-term comparison, integrals, and telescoping cancellation, we can evaluate many sums that commonly arise in algorithm analysis.

Pay attention to the conditions of each inequality, especially variable signs and transformation directions. In complexity analysis, a correct but overly loose bound can obscure the true growth rate; the goal is to find bounds tight enough to distinguish linear, logarithmic, polynomial, and exponential sums.
