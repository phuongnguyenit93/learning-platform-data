# Marginal and conditional distributions

When studying two random quantities at the same time, we often know their distribution jointly. However, many questions concern only one quantity, or seek to know how one quantity changes when the value of the other quantity is known. **Marginal distributions** answer the first question by eliminating the other variable from the joint distribution. **Conditional distributions** describe the distribution of one variable when information about the other variable is known.

These two concepts appear in data analysis, predictive models, statistical inference, and machine learning algorithms. They help transition from a joint probability model to individual information or information after observing a condition.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Mastering marginal and conditional distributions helps interpret random data, model dependence, and compute probabilities after making an observation.

## 1. Joint distribution of two random variables

Given two random variables \(X\) and \(Y\). The **joint distribution** describes the probabilities that values of \(X\) and \(Y\) occur together.

For discrete random variables, the joint probability mass function (joint PMF) is:

\[
p_{X,Y}(x,y)=P(X=x,Y=y).
\]

This function must satisfy:

\[
p_{X,Y}(x,y)\geq0
\]

and:

\[
\sum_x\sum_y p_{X,Y}(x,y)=1.
\]

The sum is taken over all possible pairs of values of \(X\) and \(Y\).

For continuous random variables, the joint distribution is usually described by a joint probability density \(f_{X,Y}(x,y)\). The density is non-negative and its integral over the entire plane equals 1:

\[
f_{X,Y}(x,y)\geq0,\qquad
\int_{-\infty}^{\infty}\int_{-\infty}^{\infty}
f_{X,Y}(x,y)\,dx\,dy=1.
\]

The probability that \((X,Y)\) falls into a region \(D\) is computed by:

\[
P((X,Y)\in D)=\iint_D f_{X,Y}(x,y)\,dx\,dy.
\]

The joint distribution is the source of information for deriving marginal distributions and conditional distributions.

## 2. Marginal distribution of a discrete random variable

The **marginal distribution** of \(X\) describes the probabilities of \(X\) without distinguishing which value \(Y\) takes. To compute the probability \(X=x\), we sum the joint probability over all possible values of \(Y\):

\[
\boxed{p_X(x)=\sum_y p_{X,Y}(x,y).}
\]

Similarly:

\[
\boxed{p_Y(y)=\sum_x p_{X,Y}(x,y).}
\]

This is the operation of **summing out the remaining variable** (marginalization).

### Example: joint distribution table

Suppose \(X\) is the number of errors detected in a testing session, taking values \(0,1,2\). The variable \(Y\) indicates whether the testing session is of type A or B. The joint distribution is given by the table:

| \(X\) | \(Y=A\) | \(Y=B\) | Row total |
|---:|---:|---:|---:|
| 0 | 0.10 | 0.20 | 0.30 |
| 1 | 0.20 | 0.10 | 0.30 |
| 2 | 0.10 | 0.30 | 0.40 |
| **Column total** | **0.40** | **0.60** | **1.00** |

Each cell in the table is a joint probability. The sum of the cells equals 1, so this is a valid distribution.

To find the marginal distribution of \(X\), sum along each row:

\[
\begin{aligned}
p_X(0)&=0.10+0.20=0.30,\\
p_X(1)&=0.20+0.10=0.30,\\
p_X(2)&=0.10+0.30=0.40.
\end{aligned}
\]

To find the marginal distribution of \(Y\), sum along each column:

\[
\begin{aligned}
p_Y(A)&=0.10+0.20+0.10=0.40,\\
p_Y(B)&=0.20+0.10+0.30=0.60.
\end{aligned}
\]

Marginal distributions answer individual questions:

- The probability that a session has exactly one error is \(P(X=1)=0.30\).
- The probability that a session is of type B is \(P(Y=B)=0.60\).

When taking the marginal distribution, we no longer retain information about how \(X\) combines with each value of \(Y\). Dependence information can be lost after summing.

## 3. Marginal distribution of a continuous random variable

With joint density \(f_{X,Y}(x,y)\), the marginal density of \(X\) is computed by integrating with respect to \(y\):

\[
\boxed{f_X(x)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dy.}
\]

Similarly:

\[
\boxed{f_Y(y)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx.}
\]

If the region where the joint density is non-zero is bounded, we only need to integrate over the corresponding region; outside that region the density is 0.

### Example: uniform density on a triangle

Given the joint density:

\[
f_{X,Y}(x,y)=
\begin{cases}
2,&0<y<x<1,\\
0,&\text{other cases.}
\end{cases}
\]

The region with positive density is the triangle lying below the line \(y=x\), above \(y=0\), with \(0<x<1\).

First, check the total probability:

\[
\int_0^1\int_0^x 2\,dy\,dx
=\int_0^1 2x\,dx
=1.
\]

Thus this is a valid probability density.

For \(0<x<1\), the marginal density of \(X\) is:

\[
\begin{aligned}
f_X(x)
&=\int_0^x2\,dy\\
&=2x.
\end{aligned}
\]

Outside the interval \((0,1)\), \(f_X(x)=0\).

For \(0<y<1\), the marginal density of \(Y\) is:

\[
\begin{aligned}
f_Y(y)
&=\int_y^1 2\,dx\\
&=2(1-y).
\end{aligned}
\]

Outside the interval \((0,1)\), \(f_Y(y)=0\).

We can verify:

\[
\int_0^1 2x\,dx=1,\qquad
\int_0^1 2(1-y)\,dy=1.
\]

Both marginal densities integrate to 1.

### Marginal distributions and cumulative distribution functions

The joint cumulative distribution function is:

\[
F_{X,Y}(x,y)=P(X\leq x,Y\leq y).
\]

The marginal cumulative distribution functions can be obtained by taking limits:

\[
F_X(x)=\lim_{y\to+\infty}F_{X,Y}(x,y),
\]

\[
F_Y(y)=\lim_{x\to+\infty}F_{X,Y}(x,y).
\]

For continuous variables with a density, differentiating the marginal distribution function with respect to the corresponding variable yields the marginal density at appropriate points.

## 4. Conditional distribution of a discrete variable

When \(Y=y\) is known, we are interested in the distribution of \(X\) in the cases where the condition \(Y=y\) occurs. If \(P(Y=y)>0\), the conditional probability is:

\[
P(X=x\mid Y=y)
=\frac{P(X=x,Y=y)}{P(Y=y)}.
\]

Therefore:

\[
\boxed{
p_{X\mid Y}(x\mid y)
=\frac{p_{X,Y}(x,y)}{p_Y(y)}
}
\]

when \(p_Y(y)>0\).

Similarly, if \(p_X(x)>0\):

\[
\boxed{
p_{Y\mid X}(y\mid x)
=\frac{p_{X,Y}(x,y)}{p_X(x)}.
}
\]

### Computing conditional distributions from the example table

Using the table in section 2. We know \(Y=A\) has probability \(0.40\). Then:

\[
\begin{aligned}
P(X=0\mid Y=A)&=\frac{0.10}{0.40}=0.25,\\
P(X=1\mid Y=A)&=\frac{0.20}{0.40}=0.50,\\
P(X=2\mid Y=A)&=\frac{0.10}{0.40}=0.25.
\end{aligned}
\]

Conditional distribution of \(X\) given \(Y=A\):

| Value \(x\) | \(P(X=x\mid Y=A)\) |
|---:|---:|
| 0 | 0.25 |
| 1 | 0.50 |
| 2 | 0.25 |
| **Total** | **1.00** |

If \(Y=B\) is known, we divide the probabilities in column B by \(0.60\):

\[
\begin{aligned}
P(X=0\mid Y=B)&=\frac{0.20}{0.60}=\frac13,\\
P(X=1\mid Y=B)&=\frac{0.10}{0.60}=\frac16,\\
P(X=2\mid Y=B)&=\frac{0.30}{0.60}=\frac12.
\end{aligned}
\]

Each conditional distribution sums to 1. The distribution of \(X\) changes according to information about \(Y\), showing that the two variables can be dependent on each other.

## 5. Conditional distribution of a continuous variable

For continuous variables, the probability at a single point is usually 0:

\[
P(Y=y)=0.
\]

Therefore, one cannot directly substitute \(P(Y=y)\) into the denominator of the conditional probability formula as in the discrete case. We use conditional density.

If \(f_Y(y)>0\), the conditional density of \(X\) given \(Y=y\) is written:

\[
\boxed{
f_{X\mid Y}(x\mid y)
=\frac{f_{X,Y}(x,y)}{f_Y(y)}.
}
\]

Similarly, if \(f_X(x)>0\):

\[
\boxed{
f_{Y\mid X}(y\mid x)
=\frac{f_{X,Y}(x,y)}{f_X(x)}.
}
\]

The formulas are understood at conditioning values where the marginal density is positive and in the almost-everywhere sense. In continuous probability, conditional distributions at individual points of probability 0 need to be defined via a version of conditional distribution; the density formula is the standard usage in models with a joint density.

### Checking the conditional density

For each valid \(y\), the conditional density must be non-negative and integrate over \(x\) to 1:

\[
\int_{-\infty}^{\infty}f_{X\mid Y}(x\mid y)\,dx=1.
\]

Indeed:

\[
\begin{aligned}
\int_{-\infty}^{\infty}f_{X\mid Y}(x\mid y)\,dx
&=\frac{1}{f_Y(y)}
\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx\\
&=\frac{f_Y(y)}{f_Y(y)}=1.
\end{aligned}
\]

The condition \(f_Y(y)>0\) permits this division.

### Example: conditional distribution in the triangular region

With the joint density in section 3:

\[
f_{X,Y}(x,y)=2\quad\text{when }0<y<x<1,
\]

we already found:

\[
f_X(x)=2x,\qquad 0<x<1,
\]

\[
f_Y(y)=2(1-y),\qquad 0<y<1.
\]

For \(0<x<1\), the conditional density of \(Y\) given \(X=x\) is:

\[
f_{Y\mid X}(y\mid x)
=\frac{2}{2x}
=\frac1x,\qquad 0<y<x.
\]

Outside the interval \(0<y<x\), the density equals 0. Check:

\[
\int_0^x\frac1x\,dy=1.
\]

Thus, given \(X=x\), \(Y\) is uniformly distributed on the interval \((0,x)\).

In the reverse direction, for \(0<y<1\):

\[
f_{X\mid Y}(x\mid y)
=\frac{2}{2(1-y)}
=\frac{1}{1-y},\qquad y<x<1.
\]

Therefore, given \(Y=y\), \(X\) is uniformly distributed on \((y,1)\).

The two conditional distributions describe two different views of the same joint distribution.

## 6. Product rule of probability

From the definition of conditional probability, for events \(A,B\) with \(P(B)>0\):

\[
P(A\cap B)=P(A\mid B)P(B).
\]

If \(P(A)>0\), we also have:

\[
P(A\cap B)=P(B\mid A)P(A).
\]

Therefore:

\[
\boxed{P(A\cap B)=P(A\mid B)P(B)=P(B\mid A)P(A).}
\]

This is the product rule. It states that the probability that two events occur together equals the conditional probability of one event multiplied by the probability of the conditioning event.

### Form for discrete variables

For \(p_Y(y)>0\):

\[
p_{X,Y}(x,y)=p_{X\mid Y}(x\mid y)p_Y(y).
\]

Similarly:

\[
p_{X,Y}(x,y)=p_{Y\mid X}(y\mid x)p_X(x).
\]

### Form for densities

In the case with densities:

\[
f_{X,Y}(x,y)=f_{X\mid Y}(x\mid y)f_Y(y),
\]

at points where the conditional and marginal densities are appropriately defined. This formula is a way to decompose the joint density into a conditional density and a marginal density.

## 7. Law of total probability

The marginal distribution can be recovered from the conditional distributions.

For discrete variables:

\[
\boxed{
p_X(x)=\sum_y p_{X\mid Y}(x\mid y)p_Y(y).
}
\]

This is the **law of total probability** over the variable \(Y\). We partition the cases across all values of \(Y\), then sum their probabilities.

For continuous variables:

\[
\boxed{
f_X(x)=\int_{-\infty}^{\infty}
f_{X\mid Y}(x\mid y)f_Y(y)\,dy.
}
\]

### Example using the table

From the table in section 2:

\[
P(X=1\mid Y=A)=0.5,\qquad P(Y=A)=0.4,
\]

\[
P(X=1\mid Y=B)=\frac16,\qquad P(Y=B)=0.6.
\]

Therefore:

\[
\begin{aligned}
P(X=1)
&=P(X=1\mid Y=A)P(Y=A)\\
&\quad+P(X=1\mid Y=B)P(Y=B)\\
&=0.5\cdot0.4+\frac16\cdot0.6\\
&=0.2+0.1=0.3.
\end{aligned}
\]

The result matches the row total for \(X=1\) in the marginal distribution.

## 8. Independence and relationship with conditional distributions

Two random variables \(X,Y\) are independent if information about one variable does not change the distribution of the other.

For discrete variables, the independence condition is:

\[
\boxed{p_{X,Y}(x,y)=p_X(x)p_Y(y)}
\]

for all pairs of values.

When \(p_Y(y)>0\), dividing both sides by \(p_Y(y)\):

\[
p_{X\mid Y}(x\mid y)=p_X(x).
\]

Therefore, if \(X\) and \(Y\) are independent, knowing \(Y=y\) does not change the distribution of \(X\). Similarly:

\[
p_{Y\mid X}(y\mid x)=p_Y(y)
\]

when \(p_X(x)>0\).

For continuous variables with a density, the corresponding condition is:

\[
\boxed{f_{X,Y}(x,y)=f_X(x)f_Y(y)}
\]

almost everywhere. Then the conditional density equals the marginal density at valid conditioning values.

### Checking independence using a probability table

With the table in section 2:

\[
p_X(0)=0.30,\qquad p_Y(A)=0.40.
\]

If \(X,Y\) were independent, then:

\[
p_{X,Y}(0,A)=0.30\cdot0.40=0.12.
\]

But the table gives \(p_{X,Y}(0,A)=0.10\). The two values differ, so \(X\) and \(Y\) are not independent.

We also see:

\[
P(X=0\mid Y=A)=0.25\neq0.30=P(X=0).
\]

Information \(Y=A\) changes the probability \(X=0\), so the two variables are dependent.

## 9. Conditional distribution does not imply causality

If the distribution of \(X\) changes when \(Y\) is known, we have evidence of statistical dependence between the two variables. That alone does not prove \(Y\) causes changes in \(X\).

For example, the number of visits to a page and the amount of displayed ads may both increase during peak hours. The conditional distribution may show that high visit counts often come with more ads. But both may be influenced by the time of day.

Conditional distributions describe probabilistic associations. To conclude causality, additional study design, assumptions, or appropriate inference methods are needed.

## 10. Conditional expectation

From the conditional distribution, we can compute the expectation of one variable when another variable is known.

For discrete \(X\) and \(p_Y(y)>0\):

\[
\boxed{
E[X\mid Y=y]
=\sum_x x\,p_{X\mid Y}(x\mid y).
}
\]

For continuous variables with a conditional density:

\[
\boxed{
E[X\mid Y=y]
=\int_{-\infty}^{\infty}
x f_{X\mid Y}(x\mid y)\,dx,
}
\]

when the integral exists.

Conditional expectation is an average value after information about \(Y\) is known. It can vary with \(y\).

### Discrete example

From the probability table in section 2, when \(Y=A\):

\[
\begin{aligned}
E[X\mid Y=A]
&=0\cdot0.25+1\cdot0.50+2\cdot0.25\\
&=1.
\end{aligned}
\]

When \(Y=B\):

\[
\begin{aligned}
E[X\mid Y=B]
&=0\cdot\frac13+1\cdot\frac16+2\cdot\frac12\\
&=\frac76.
\end{aligned}
\]

Information about the testing session type changes the expected number of errors.

### Law of total expectation

For discrete \(Y\):

\[
\boxed{E[X]=\sum_y E[X\mid Y=y]P(Y=y).}
\]

For continuous \(Y\), the sum is replaced by an integral:

\[
E[X]=\int E[X\mid Y=y]f_Y(y)\,dy.
\]

This is a way to compute the overall expectation by averaging the conditional expectations over the distribution of the conditioning variable.

## 11. Conditional variance and law of total variance

Conditional variance is computed from the conditional distribution:

\[
\operatorname{Var}(X\mid Y=y)
=E[X^2\mid Y=y]-\big(E[X\mid Y=y]\big)^2.
\]

It describes the degree of variation of \(X\) after fixing the information \(Y=y\).

The law of total variance states:

\[
\boxed{
\operatorname{Var}(X)
=E[\operatorname{Var}(X\mid Y)]
+\operatorname{Var}(E[X\mid Y]).
}
\]

The two components have meaning:

- \(E[\operatorname{Var}(X\mid Y)]\): the average variation remaining within each conditioning group.
- \(\operatorname{Var}(E[X\mid Y])\): the variation between the expectations of different conditioning groups.

This identity shows that total variation can be decomposed into within-group variation and between-group variation.

## 12. Applications in computer science

### Prediction and classification

In a classification problem, \(Y\) can be the class label and \(X\) a feature. The distribution:

\[
P(X=x\mid Y=y)
\]

tells how the feature \(X\) is distributed in class \(y\). A probabilistic classifier can combine conditional distributions with prior probabilities \(P(Y=y)\).

### Language models

For two consecutive words or tokens \(X,Y\), the conditional distribution:

\[
P(Y=y\mid X=x)
\]

expresses the probability that the next token is \(y\) when the current token is \(x\). Longer sequence models often use conditional distributions given the context:

\[
P(X_t\mid X_1,\ldots,X_{t-1}).
\]

### Software error analysis

Let \(X\) be the number of errors and \(Y\) be the execution environment. The marginal distribution \(P_X\) describes the overall number of errors, while \(P(X=x\mid Y=y)\) describes the number of errors in a specific environment. If the conditional distributions differ significantly, looking only at overall figures can mask issues in one environment.

### Sensor networks and time-series data

If \(X\) is temperature and \(Y\) is humidity, the joint distribution describes the combination of the two quantities. Marginal distributions describe each quantity separately; the conditional distribution \(f_{X\mid Y}(x\mid y)\) describes temperature when humidity is known.

## 13. Problem-solving procedure

When given a joint distribution and asked to find marginal or conditional distributions, follow these steps:

1. **Identify variable types:** discrete or continuous.
2. **Read the range of values:** determine all values or regions where the joint distribution is non-zero.
3. **Check normalization:** the sum of probabilities or integral of the joint distribution must equal 1.
4. **Find marginal distributions:** sum over the remaining variable if discrete; integrate over the remaining variable if continuous.
5. **Check marginal normalization:** the sum or integral of each marginal distribution must equal 1.
6. **Find conditional distributions:** divide the joint probability by a positive marginal probability, or divide the joint density by the marginal density on the valid region.
7. **Check conditional normalization:** the sum or integral of the conditional distribution must equal 1.
8. **Check independence if asked:** check whether the joint distribution factors into the product of the two marginal distributions.

For continuous variables, the integration limits must be determined accurately from the support region. Setting wrong limits is a common cause of unnormalized marginal densities.

## 14. Common mistakes

- **Confusing joint distribution with marginal distribution:** the joint distribution retains information about both variables; the marginal distribution has summed or integrated out the remaining variable.
- **Summing along the wrong direction:** to find \(p_X(x)\), one must sum over all values \(y\); to find \(p_Y(y)\), one must sum over all values \(x\).
- **Integrating over the wrong region:** integration limits must follow the region where the joint density is non-zero.
- **Forgetting normalization:** both marginal distributions and conditional distributions must sum or integrate to 1.
- **Dividing by a zero marginal probability:** the discrete conditional distribution at \(y\) by the ratio formula is only defined when \(P(Y=y)>0\).
- **Using a ratio of point probabilities for continuous variables:** for continuous variables \(P(Y=y)=0\); conditional density must be used.
- **Confusing independence with zero correlation:** independence implies zero correlation when appropriate expectations and variances exist, but zero correlation in general is not enough to conclude independence.
- **Treating dependence as causality:** a conditional distribution describes association, not automatically determining cause.
- **Confusing conditional distribution with marginal distribution:** additionally knowing \(Y=y\) can change the distribution of \(X\).

## 15. Self-check exercises

**Exercise 1.** Given the joint distribution table:

| \(X\) | \(Y=0\) | \(Y=1\) |
|---:|---:|---:|
| 0 | 0.15 | 0.25 |
| 1 | 0.20 | 0.10 |
| 2 | 0.10 | 0.20 |

Compute the two marginal distributions.

**Exercise 2.** Using the table in Exercise 1, compute \(P(X=1\mid Y=0)\).

**Exercise 3.** Using the table in Exercise 1, compute \(P(Y=1\mid X=2)\).

**Exercise 4.** Given the joint density \(f_{X,Y}(x,y)=2\) on the region \(0<y<x<1\), and 0 outside the region. Find \(f_X(x)\) and \(f_Y(y)\).

**Exercise 5.** For the density in Exercise 4, find \(f_{Y\mid X}(y\mid x)\).

**Exercise 6.** Under what condition are two discrete variables independent?

**Exercise 7.** A variable \(X\) has \(P(X=0\mid Y=A)=0.2\), \(P(Y=A)=0.4\), \(P(X=0\mid Y=B)=0.5\), \(P(Y=B)=0.6\). Compute \(P(X=0)\).

**Exercise 8.** Why can we not directly use \(P(Y=y)\) as the denominator in the conditional probability formula when \(Y\) is continuous?

**Exercise 9.** Given \(E[X\mid Y=0]=2\), \(E[X\mid Y=1]=5\), \(P(Y=0)=0.7\), \(P(Y=1)=0.3\). Compute \(E[X]\).

### Suggested answers

1. \(p_X(0)=0.40\), \(p_X(1)=0.30\), \(p_X(2)=0.30\); \(p_Y(0)=0.45\), \(p_Y(1)=0.55\). The sums equal 1.
2. \(P(X=1\mid Y=0)=0.20/0.45=4/9\).
3. \(P(Y=1\mid X=2)=0.20/(0.10+0.20)=2/3\).
4. \(f_X(x)=2x\) for \(0<x<1\); \(f_Y(y)=2(1-y)\) for \(0<y<1\); equal to 0 outside those intervals.
5. \(f_{Y\mid X}(y\mid x)=1/x\) when \(0<y<x<1\), and 0 outside the region; integrating with respect to \(y\) from 0 to \(x\) equals 1.
6. \(p_{X,Y}(x,y)=p_X(x)p_Y(y)\) for all pairs of values.
7. \(P(X=0)=0.2\cdot0.4+0.5\cdot0.6=0.38\).
8. For continuous variables, the probability at a point equals 0. Use the conditional density \(f_{X\mid Y}(x\mid y)=f_{X,Y}(x,y)/f_Y(y)\) where the marginal density is positive.
9. \(E[X]=2\cdot0.7+5\cdot0.3=2.9\).

## Conclusion

Marginal distributions are derived from the joint distribution by summing over the remaining variable in the discrete case or integrating in the continuous case. Conditional distributions describe the distribution of one variable when information about another variable is known; for discrete variables, we divide the joint probability by the marginal probability, while for continuous variables we use the ratio of densities. The product rule and the law of total probability link these distributions. Comparing a conditional distribution with a marginal distribution is also a way to check dependence between variables. When computing, one must check the range of values, the positive denominator condition, and the normalization of each distribution.
