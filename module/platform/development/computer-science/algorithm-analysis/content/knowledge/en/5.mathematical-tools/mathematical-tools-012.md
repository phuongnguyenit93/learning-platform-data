# Fundamental inequalities and their applicability conditions

Algorithm analysis often reduces to proving that a quantity does not exceed or is not smaller than another expression. We need to bound the total number of iterations, the total cost of recursion levels, the probability of an event occurring, or the size of an intermediate result. These transformations rely heavily on inequalities.

Knowing the name of an inequality is not enough to use it correctly. Every inequality has conditions on the domain of values, the signs of variables, non-negativity, differentiability, or independence. If conditions are ignored, a transformation step may reverse direction or no longer hold. This lesson systematizes the inequalities commonly used in algorithm analysis and shows how to check assumptions before applying them.

## 1. Learning objectives

After this lesson, you can:

- Recognize and correctly use comparison rules, the triangle inequality, and the absolute value inequality.
- Apply the arithmetic mean – geometric mean inequality, Cauchy–Schwarz inequality, and Bernoulli's inequality.
- Use logarithmic and exponential inequalities to transform growth expressions.
- Bound sums using integral comparison, geometric sums, and harmonic sums.
- Choose an appropriate inequality to analyze loops, recursive algorithms, and probability.
- Check signs, domains, and other conditions before transforming.
- Distinguish a valid but loose bound from a bound tight enough to deduce the asymptotic order.

## 2. Basic rules when transforming inequalities

For two real numbers \(a,b\), the notation \(a\le b\) means \(b-a\ge0\). Transformations must preserve the correct comparison direction.

### 2.1. Adding and subtracting the same quantity

For every real number \(c\):

\[
a\le b\iff a+c\le b+c.
\]

For example, from \(n\le 2n+3\), subtracting \(n\) from both sides gives \(0\le n+3\).

### 2.2. Multiplying or dividing by a positive or negative number

If \(c>0\), multiplying or dividing both sides by \(c\) preserves the direction:

\[
a\le b\implies ca\le cb.
\]

If \(c<0\), the direction of the inequality must be reversed:

\[
a\le b\implies ca\ge cb.
\]

For example:

\[
2\le5
\quad\text{but}\quad
-2\ge-5.
\]

This is a common mistake when solving inequalities containing parameters that may be negative. Before dividing by an expression such as \(n-3\), one must determine its sign on the domain under consideration.

### 2.3. Squaring both sides

Squaring does not always preserve order. If \(0\le a\le b\), then:

\[
a^2\le b^2.
\]

If both sides can be negative, squaring may lose order information. For instance, \(-5<-2\), but \(25>4\).

For any two real numbers, if we already know \(|a|\le|b|\), we can square to obtain \(a^2\le b^2\). This condition must be proven before squaring.

### 2.4. Monotonic functions

If a function \(f\) is increasing on an interval and \(a\le b\) belong to that interval, then:

\[
f(a)\le f(b).
\]

If \(f\) is decreasing, the comparison direction reverses. For example:

- The function \(x\mapsto x^2\) is increasing on \([0,+\infty)\).
- The function \(x\mapsto\ln x\) is increasing on \((0,+\infty)\).
- The function \(x\mapsto 1/x\) is decreasing on \((0,+\infty)\).

Therefore, \(0<a\le b\) implies \(1/a\ge1/b\), not the other way around.

### 2.5. Adding inequalities

If \(a_i\le b_i\) for all \(i\), then:

\[
\sum_{i=1}^{n}a_i\le\sum_{i=1}^{n}b_i.
\]

This is the core transformation when bounding a total cost. If each loop iteration has cost \(c_i\le u_i\), the total cost does not exceed \(\sum_i u_i\).

## 3. Triangle inequality and absolute value

For all real numbers \(x,y\):

\[
|x+y|\le |x|+|y|.
\]

More generally:

\[
\left|\sum_{i=1}^{n}x_i\right|
\le
\sum_{i=1}^{n}|x_i|.
\]

This inequality allows bounding the magnitude of a sum by the sum of the magnitudes of individual components, even when the components have different signs.

A form commonly used to bound errors is:

\[
|x-y|\le |x-z|+|z-y|.
\]

It states that the distance from \(x\) to \(y\) is no greater than the total distance going through an intermediate point \(z\).

### Example: accumulated error

Suppose an iterative computation produces errors \(e_1,e_2,\ldots,e_n\). The total error \(E=\sum_i e_i\) satisfies:

\[
|E|
\le
\sum_{i=1}^{n}|e_i|.
\]

If each step has \(|e_i|\le\varepsilon\), then:

\[
|E|\le n\varepsilon.
\]

This is a simple bound for accumulated error. It may be loose if the errors cancel one another out, but it always holds without needing assumptions about signs or independence.

## 4. Arithmetic mean – geometric mean inequality (AM–GM)

For \(n\) non-negative real numbers \(x_1,\ldots,x_n\), we have:

\[
\boxed{
\frac{x_1+x_2+\cdots+x_n}{n}
\ge
\sqrt[n]{x_1x_2\cdots x_n}
}
\]

Or equivalently:

\[
x_1+x_2+\cdots+x_n
\ge n(x_1x_2\cdots x_n)^{1/n}.
\]

Important condition: all \(x_i\) must be non-negative. Equality holds if and only if all numbers are equal.

### 4.1. Two-number form

For \(a,b\ge0\):

\[
a+b\ge2\sqrt{ab}.
\]

For example, if \(x>0\), then:

\[
x+\frac{1}{x}\ge2.
\]

Because \(x\) and \(1/x\) are both positive and their product equals 1.

### 4.2. Using AM–GM to bound a product

If the sum \(x_1+\cdots+x_n=S\) is fixed and the variables are non-negative, AM–GM gives:

\[
x_1x_2\cdots x_n\le\left(\frac{S}{n}\right)^n.
\]

This means that for a fixed sum, the product reaches its maximum value when the variables are equal.

### 4.3. Example in algorithm analysis

Suppose an algorithm splits the input into \(a\) parts of sizes \(n_1,\ldots,n_a\), with total size:

\[
n_1+\cdots+n_a=n.
\]

If we need to bound the product of the part sizes, AM–GM gives:

\[
n_1n_2\cdots n_a\le\left(\frac{n}{a}\right)^a.
\]

This bound is useful when analyzing the number of choices or configurations formed by multiple groups with a fixed total size.

Do not apply AM–GM directly if any variable is negative. When there are zero terms, the inequality still holds, but the radical expression and sign conditions must be handled properly.

## 5. Cauchy–Schwarz inequality

For two sequences of real numbers \(a_1,\ldots,a_n\) and \(b_1,\ldots,b_n\):

\[
\boxed{
\left(\sum_{i=1}^{n}a_ib_i\right)^2
\le
\left(\sum_{i=1}^{n}a_i^2\right)
\left(\sum_{i=1}^{n}b_i^2\right)
}
\]

The inequality holds for all real numbers. Equality holds when the two vectors are linearly dependent, meaning there exists a constant \(\lambda\) such that \(a_i=\lambda b_i\) for all \(i\), or one of the two vectors is the zero vector.

A familiar form when choosing \(b_i=1\):

\[
\left(\sum_{i=1}^{n}a_i\right)^2
\le
n\sum_{i=1}^{n}a_i^2.
\]

Which implies the always-safe form:

\[
\left|\sum_{i=1}^{n}a_i\right|
\le
\sqrt{n\sum_{i=1}^{n}a_i^2}.
\]

### 5.1. Bounding the sum of uneven values

For \(n\) values \(a_i\), if the sum of squares \(\sum_i a_i^2\) is known, Cauchy–Schwarz allows bounding the absolute sum without knowing each individual value:

\[
\sum_{i=1}^{n}|a_i|
\le
\sqrt{n\sum_{i=1}^{n}a_i^2}.
\]

Here we apply the inequality to the sequence \(|a_i|\) and the all-ones sequence.

### 5.2. Example: bounding a sum of products

If \(a_i,b_i\) are real numbers, we have:

\[
\sum_i a_ib_i
\le
\sqrt{\sum_i a_i^2}\sqrt{\sum_i b_i^2}.
\]

In algorithm analysis, this form is useful when the total cost is a sum of products of two per-element quantities, but we only know the sum of squares of each sequence.

For example, if \(a_i\) is the number of operations of the \(i\)-th component and \(b_i\) is its weight, Cauchy–Schwarz bounds the weighted total cost. One must check whether the sums of squares are finite and already bounded in terms of the input size.

## 6. Bernoulli's inequality

For an integer \(r\ge1\) and \(x\ge-1\), Bernoulli's inequality has the form:

\[
\boxed{(1+x)^r\ge1+rx}
\]

For \(x\ge0\), this form also holds for real \(r\ge1\). In algorithm analysis, the case \(x\ge0\) and integer \(r\) is commonly encountered.

### 6.1. Example: proving exponential growth

For \(x\ge0\), we have:

\[
(1+x)^r\ge1+rx.
\]

Choosing \(x=1\) yields \(2^r\ge1+r\). This bound shows that an exponential function grows at least faster than linear, though proving a tighter asymptotic relation may require an additional argument.

### 6.2. A simple reciprocal inequality

For \(x\ge0\):

\[
\frac{1}{1+x}\le1.
\]

For \(0\le x\le1\), we also have:

\[
1-x\le\frac{1}{1+x}.
\]

Indeed, multiplying both sides by \(1+x>0\) leads to \(1-x^2\le1\), which is equivalent to \(-x^2\le0\).

Do not apply a form of Bernoulli's inequality to negative exponents or negative bases without first proving the corresponding domain and inequality direction.

## 7. Logarithmic and exponential inequalities

Logarithms and exponential functions appear frequently when analyzing the number of recursion levels, exponential growth, and sums of reciprocal form.

### 7.1. Logarithm bounded by a straight line

For \(x>-1\):

\[
\boxed{\ln(1+x)\le x}
\]

Equality holds at \(x=0\). This can be proved by considering the function:

\[
g(x)=x-\ln(1+x).
\]

We have \(g(0)=0\) and:

\[
g'(x)=1-\frac{1}{1+x}=\frac{x}{1+x}.
\]

The function is decreasing on \((-1,0)\) and increasing on \((0,+\infty)\), so it attains its minimum value of 0 at \(x=0\).

For \(x\ge0\), a useful lower bound is:

\[
\frac{x}{1+x}\le\ln(1+x).
\]

It can be proved by considering \(h(x)=\ln(1+x)-x/(1+x)\), which has \(h(0)=0\) and \(h'(x)=x/(1+x)^2\ge0\).

Combining the two bounds:

\[
\frac{x}{1+x}\le\ln(1+x)\le x
\qquad(x\ge0).
\]

### 7.2. Exponential function always lies above its tangent

For every real number \(x\):

\[
\boxed{1+x\le e^x}
\]

This is a form of the tangent inequality for the exponential function. When \(x\) is small, both sides are close; as \(x\) increases, the exponential function grows faster than the straight line.

If \(x\ge0\), one can deduce:

\[
(1+x)^n\le e^{nx}
\]

by applying \(1+x\le e^x\) and then raising both non-negative sides to the integer power \(n\).

This form is useful when a product of many factors can be turned into the exponential of a sum.

### 7.3. Comparing logarithm bases

For \(a>0\), \(a\ne1\), \(x>0\):

\[
\log_a x=\frac{\ln x}{\ln a}.
\]

If \(a>1\), \(\ln a>0\); if \(0<a<1\), \(\ln a<0\). Therefore, when changing bases and multiplying or dividing inequalities, one must check the sign of \(\ln a\).

In asymptotic analysis, for fixed bases greater than 1:

\[
\log_a n=\Theta(\log_b n)
\]

for all \(a,b>1\). The difference is only a constant factor.

## 8. Geometric sums

For \(r\ne1\):

\[
1+r+r^2+\cdots+r^k=\frac{r^{k+1}-1}{r-1}.
\]

Cases to remember:

- If \(r>1\), the sum has order \(\Theta(r^k)\).
- If \(0\le r<1\), the sum is bounded above by \(1/(1-r)\), independent of \(k\).
- If \(r=1\), the sum equals \(k+1\).

For \(0\le r<1\), the infinite sum converges:

\[
\sum_{i=0}^{\infty}r^i=\frac{1}{1-r}.
\]

### 8.1. Example: doubling loop

Consider the code snippet:

~~~text
i = 1
while i <= n:
    do_constant_work()
    i = 2 * i
~~~

The values of the counter variable are \(1,2,4,\ldots,2^k\). The loop stops when \(2^k>n\), so the number of iterations is \(\lfloor\log_2 n\rfloor+1\) for \(n\ge1\). The running time is \(\Theta(\log n)\).

### 8.2. Example: total cost growing exponentially

If the cost at level \(i\) is \(3^i\) for \(i=0,\ldots,k\), the sum is:

\[
1+3+\cdots+3^k=\frac{3^{k+1}-1}{2}
=\Theta(3^k).
\]

The sum is dominated by the last term. Conversely, if the cost at level \(i\) is \(1/2^i\), the sum from level 0 to \(k\) is less than 2 and bounded by a constant.

Do not say every geometric sum has the order of its last term. The result depends on whether the common ratio is greater than, equal to, or less than 1.

## 9. Harmonic sums and integral comparison

The harmonic sum is:

\[
H_n=\sum_{i=1}^{n}\frac1i.
\]

It grows logarithmically. For all \(n\ge1\):

\[
\boxed{
\ln(n+1)\le H_n\le1+\ln n
}
\]

Therefore:

\[
H_n=\Theta(\log n).
\]

### 9.1. Integral comparison idea

The function \(f(x)=1/x\) is positive and decreasing on \((0,+\infty)\). For \(i\ge1\), we have:

\[
\int_i^{i+1}\frac{1}{x}\,dx
\le
\frac1i.
\]

Summing from \(i=1\) to \(n\):

\[
\int_1^{n+1}\frac{1}{x}\,dx
\le H_n.
\]

Which gives:

\[
\ln(n+1)\le H_n.
\]

To obtain an upper bound, for \(i\ge2\):

\[
\frac1i\le\int_{i-1}^{i}\frac1x\,dx.
\]

Summing the terms:

\[
H_n
=1+\sum_{i=2}^{n}\frac1i
\le1+\int_1^n\frac1x\,dx
=1+\ln n.
\]

### 9.2. Application: uneven nested loops

Consider the code snippet:

~~~text
for i = 1 to n:
    for j = 1 to floor(n / i):
        do_constant_work()
~~~

The number of executions of the inner body is:

\[
\sum_{i=1}^{n}\left\lfloor\frac{n}{i}\right\rfloor.
\]

Since \(\lfloor x\rfloor\le x\):

\[
\sum_{i=1}^{n}\left\lfloor\frac{n}{i}\right\rfloor
\le
n\sum_{i=1}^{n}\frac1i
=nH_n
=O(n\log n).
\]

On the other hand, for \(1\le i\le n\), we have \(\lfloor n/i\rfloor\ge n/(2i)\). Therefore the sum is also at least:

\[
\frac n2 H_n=\Omega(n\log n).
\]

Hence the sum has order \(\Theta(n\log n)\).

## 10. Bounding sums with integrals

If \(f(x)\) is non-negative and decreasing on \([1,\infty)\), the sum and integral satisfy the relation:

\[
\int_1^{n+1}f(x)\,dx
\le
\sum_{i=1}^{n}f(i)
\le
f(1)+\int_1^n f(x)\,dx.
\]

This formula is useful when the sum is difficult to compute directly but an antiderivative is easy to find.

### 10.1. Sums of reciprocal powers

For \(p>0\), consider:

\[
S_p(n)=\sum_{i=1}^{n}\frac{1}{i^p}.
\]

- If \(p>1\), the sum is bounded by a constant as \(n\to\infty\).
- If \(p=1\), the sum has order \(\Theta(\log n)\).
- If \(0<p<1\), the sum has order \(\Theta(n^{1-p})\).

These conclusions can be derived by integral comparison with the function \(x^{-p}\).

### 10.2. Sums of positive powers

For \(p\ge0\):

\[
\sum_{i=1}^{n}i^p=\Theta(n^{p+1}).
\]

A simple upper bound is \(n\cdot n^p=n^{p+1}\). To get a lower bound, it suffices to consider indices \(i\) from \(\lceil n/2\rceil\) to \(n\). There are \(\Theta(n)\) terms and each term is at least \((n/2)^p\), so the sum is at least \(\Omega(n^{p+1})\).

## 11. Inequalities in loop and recurrence analysis

Inequalities often appear when converting a program structure into a sum.

### 11.1. Loop decreasing by a fixed amount

If a counter variable starts at \(n\) and decreases each time by an amount \(d>0\), the number of iterations does not exceed:

\[
\left\lceil\frac{n}{d}\right\rceil.
\]

If \(d\) is a constant, the number of iterations is \(O(n)\). If \(d\) depends on \(n\), one must keep the expression \(n/d\) and examine the exact stopping condition.

### 11.2. Loop decreasing by a ratio

If each iteration replaces \(x\) with \(x/c\), with \(c>1\), after \(k\) iterations:

\[
x_k=\frac{n}{c^k}.
\]

It stops when \(x_k<1\), so \(c^k>n\) and \(k=\Theta(\log n)\).

If \(x\) is replaced by \(\alpha x\), \(0<\alpha<1\), then:

\[
x_k=\alpha^k n.
\]

The stopping condition is equivalent to \(\alpha^k n<1\), leading to \(k=\Theta(\log n)\) when \(\alpha\) is a fixed constant.

### 11.3. Bounding total cost in a recursion tree

Suppose the cost at level \(i\) is:

\[
C_i=a^i f(n/b^i).
\]

The total cost is:

\[
T(n)=\sum_{i=0}^{L-1}C_i+C_{\mathrm{leaf}}.
\]

If we can prove \(C_{i+1}\le qC_i\) with \(0\le q<1\), the sum of the levels is bounded by:

\[
\sum_{i=0}^{L-1}C_i
\le
C_0\sum_{i=0}^{\infty}q^i
=\frac{C_0}{1-q}.
\]

If conversely \(C_{i+1}\ge qC_i\) with \(q>1\), the last levels may dominate the sum. One must check the ratio between two levels and the leaf cost before concluding.

## 12. Basic probability inequalities

Several inequalities also help analyze randomized algorithms. For a non-negative random variable \(X\), Markov's inequality gives:

\[
\boxed{
\Pr(X\ge t)\le\frac{\mathbb{E}[X]}{t}
}
\qquad(t>0).
\]

The condition \(X\ge0\) is essential. If the variable can be negative, this inequality cannot be applied directly.

If \(X\) has finite variance, Chebyshev's inequality gives:

\[
\Pr(|X-\mathbb{E}[X]|\ge t)
\le
\frac{\operatorname{Var}(X)}{t^2}.
\]

Chebyshev's inequality does not require a normal distribution or independence, but it requires finite variance. If the random variables are independent and satisfy suitable conditions, stronger bounds such as Chernoff bounds can be used; one must not apply Chernoff just because a variable is a random variable without checking the independence assumption or the permitted form of dependence.

### Example: using Markov to bound the probability of exceeding a threshold

Suppose the number of trials \(X\) is a non-negative random variable and \(\mathbb{E}[X]\le 20\). Then:

\[
\Pr(X\ge100)\le\frac{20}{100}=0.2.
\]

This is an upper bound on the probability, not a claim that the probability equals 0.2. The bound may be loose, but it remains valid under the stated assumptions.

## 13. How to choose an appropriate inequality

When needing to prove a bound, examine the structure of the expression first:

| Expression form | Typically suitable tool | Conditions to check |
|---|---|---|
| Sum of absolute values | Triangle inequality | Is it necessary to take the absolute value of the whole sum? |
| Sum and product of non-negative numbers | AM–GM | Are all variables non-negative? |
| Sum of products of two sequences | Cauchy–Schwarz | Are the sums of squares finite and bounded? |
| Power of \(1+x\) | Bernoulli | Are the domain of \(x\), the exponent, and the base valid? |
| Logarithm of \(1+x\) | \(\ln(1+x)\le x\) | Is \(x>-1\) and is the logarithm defined? |
| Product of many factors near 1 | \(1+x\le e^x\) | Are the factors non-negative and is exponentiation valid? |
| Geometric series sum | Geometric sum formula | Is the common ratio less than, equal to, or greater than 1? |
| Sum of a decreasing function | Integral comparison | Is the function non-negative, continuous, and decreasing on the interval considered? |
| Probability of exceeding a threshold | Markov or Chebyshev | Is the variable non-negative or does it have finite variance? |

There is no need to choose the most complicated inequality. A simple, valid, easily verifiable, and sufficiently tight bound is usually better than a sophisticated transformation with unclear assumptions.

## 14. Procedure for proving a bound

When writing a proof using inequalities, one can follow this sequence:

1. **Define the quantity to be bounded.** Clearly write the sum, product, probability, or number of iterations.
2. **State the domain of values.** Are the variables integers or real numbers? Non-negative or possibly negative? Can they equal 0?
3. **Choose the inequality.** Identify the expression form matching the available assumptions.
4. **Check the direction.** If multiplying or dividing, determine the sign of the factor; if applying a function, check monotonicity.
5. **Substitute known bounds.** Clearly state which inequality is used for which term.
6. **Add or multiply bounds.** Only add inequalities with the same direction; when multiplying, check that factors are non-negative.
7. **Simplify in terms of input size.** Use geometric sums, harmonic sums, or integrals if needed.
8. **Check tightness.** If a \(\Theta\) conclusion is needed, both an upper bound and a lower bound must be proved.
9. **Examine boundary cases.** Check \(n=0\), \(n=1\), variables equal to 0, or equality cases if they belong to the problem domain.

A proof can be valid yet yield a loose bound. For instance, from \(n\le n^2\) for \(n\ge1\), we deduce \(O(n^2)\), but if the quantity is actually \(n\), the bound \(O(n)\) is more useful. To find the asymptotic order, try to keep the bound as tight as possible.

## 15. Common mistakes

- **Multiplying or dividing without checking signs.** Dividing by an expression that may be negative reverses the inequality direction.
- **Squaring both sides arbitrarily.** Squaring only preserves order when signs or absolute values are controlled.
- **Using AM–GM with negative variables.** AM–GM requires non-negative numbers.
- **Forgetting Cauchy–Schwarz conditions.** The inequality holds for finite real sequences, but one needs to know the sums of squares to derive a useful bound.
- **Applying Bernoulli outside its domain.** One must check the base \(1+x\), the sign of \(x\), and the exponent.
- **Using \(\ln(1+x)\le x\) when the logarithm is undefined.** The condition is \(x>-1\).
- **Assuming every geometric sum is dominated by its last term.** This only holds in the increasing form when the common ratio is greater than 1.
- **Using integral comparison for a non-monotonic function without splitting the interval.** The sum–integral formula requires assumptions on monotonicity and sign.
- **Concluding a tight bound from one side.** Proving \(O(g(n))\) is not enough to conclude \(\Theta(g(n))\).
- **Ignoring constants and starting thresholds.** Asymptotic notation only requires the inequality to hold from a sufficiently large \(n_0\), but the constant and threshold must exist.
- **Applying probability bounds without their assumptions.** Markov requires a non-negative variable; Chebyshev requires finite variance; stronger bounds have their own conditions.
- **Simplifying too early.** Keep the sum expression explicit before using \(O\), \(\Omega\), \(\Theta\) notation.

## 16. Self-check exercises

### Exercise 1: Direction-reversal rule

Given \(a\le b\) and \(c<0\). Which inequality holds after multiplying both sides by \(c\)?

**Solution.**

\[
ca\ge cb.
\]

The direction must reverse because \(c\) is negative.

### Exercise 2: AM–GM

For \(x>0\), prove:

\[
x+\frac{4}{x}\ge4.
\]

**Solution.** Apply AM–GM to the two non-negative numbers \(x\) and \(4/x\):

\[
x+\frac4x
\ge2\sqrt{x\cdot\frac4x}
=4.
\]

Equality holds when \(x=2\).

### Exercise 3: Cauchy–Schwarz

Prove for real numbers \(a_1,\ldots,a_n\):

\[
\left(\sum_{i=1}^{n}a_i\right)^2
\le n\sum_{i=1}^{n}a_i^2.
\]

**Solution.** Apply Cauchy–Schwarz with \(b_i=1\):

\[
\left(\sum_i a_i\cdot1\right)^2
\le
\left(\sum_i a_i^2\right)
\left(\sum_i1^2\right)
=n\sum_i a_i^2.
\]

### Exercise 4: Harmonic sum

Use integral comparison to explain why:

\[
\sum_{i=1}^{n}\frac1i=O(\log n).
\]

**Solution.** The function \(1/x\) is positive and decreasing on \([1,\infty)\), therefore:

\[
H_n\le1+\int_1^n\frac1x\,dx
=1+\ln n.
\]

It follows that \(H_n=O(\log n)\).

### Exercise 5: Doubling loop

A loop starts with \(i=1\), multiplies \(i\) by 3 each time, and stops when \(i>n\). Determine the number of iterations in terms of \(n\).

**Solution.** After \(k\) iterations, \(i=3^k\). The stopping condition is \(3^k>n\), so \(k>\log_3 n\). The number of iterations is \(\lfloor\log_3 n\rfloor+1\) for \(n\ge1\), therefore the time is \(\Theta(\log n)\).

### Exercise 6: Markov

A non-negative random variable \(X\) has expectation equal to 12. Find an upper bound for \(\Pr(X\ge60)\).

**Solution.** By Markov's inequality:

\[
\Pr(X\ge60)\le\frac{\mathbb{E}[X]}{60}
=\frac{12}{60}=0.2.
\]

This is an upper bound, not necessarily the exact probability.

## 17. Conclusion

Inequalities are tools to turn a hard-to-analyze expression into a manageable bound. The triangle inequality handles signed sums; AM–GM relates sums and products of non-negative numbers; Cauchy–Schwarz bounds sums of products; Bernoulli's inequality and logarithmic–exponential inequalities support growth comparisons; geometric sums, harmonic sums, and integral comparison help evaluate cost across multiple loops or recursion levels. Markov's and Chebyshev's inequalities help bound probabilities when the corresponding assumptions are satisfied.

Before each transformation, check the domain of values, signs, monotonicity, and conditions of the inequality. After obtaining an upper bound, ask yourself whether a lower bound is also needed to conclude \(\Theta\). Explicitly stating assumptions and maintaining the correct inequality direction keeps algorithm analysis results both rigorous and verifiable.