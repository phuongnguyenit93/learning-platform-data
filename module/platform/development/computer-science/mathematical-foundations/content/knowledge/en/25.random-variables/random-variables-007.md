# Independence of random variables

Two random variables are called **independent** when knowing the value of one variable does not change the probability distribution of the other. Mathematically, this means that the probability that two variables simultaneously fall into any two sets of values equals the product of their individual probabilities. For discrete variables, this condition is equivalent to the joint probability mass function factoring into the product of the two marginal mass functions; for continuous variables with densities, the joint density also factors into the product of the two marginal densities.

Independence is an important assumption when computing probabilities of multiple trials, analyzing sums of random quantities, and evaluating randomized algorithms. However, pairwise independence does not necessarily mean mutual independence, and zero covariance is not sufficient to conclude that two variables are independent.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, this content helps learners model random phenomena in the language of probability, reason about expectation and variance, and clearly understand the necessary conditions before applying probability formulas. The lesson presents the definition, ways to recognize independence, consequences, and important counterexamples.

## 1. Definition of independence

Suppose \((\Omega,\mathcal F,\mathbb P)\) is a probability space. Two random variables \(X,Y\) are called **independent** if for all Borel sets \(A,B\subseteq\mathbb R\):

\[
\boxed{
\mathbb P(X\in A,\ Y\in B)
=
\mathbb P(X\in A)\mathbb P(Y\in B)
}
\]

Meaning of the definition:

- \(\mathbb P(X\in A)\) is the probability that variable \(X\) takes a value belonging to \(A\).
- \(\mathbb P(Y\in B)\) is the probability that variable \(Y\) takes a value belonging to \(B\).
- \(\mathbb P(X\in A,Y\in B)\) is the probability that both conditions occur simultaneously.

If the equality holds for every pair of sets \(A,B\), the two variables are independent. Checking only a few values or a few individual events is not sufficient to prove independence.

### 1.1. Independence of events defined by random variables

For a set of values \(A\), the event:

\[
E_A=\{\omega\in\Omega\mid X(\omega)\in A\}
\]

is the event that \(X\) takes a value in \(A\). Similarly, \(F_B=\{Y\in B\}\).

The definition of independence can be written as:

\[
\mathbb P(E_A\cap F_B)
=
\mathbb P(E_A)\mathbb P(F_B)
\]

Therefore, two random variables are independent when every event determined separately from each variable is independent of the other.

### 1.2. Interpretation in terms of information

If \(X,Y\) are independent and \(\mathbb P(Y\in B)>0\), then:

\[
\mathbb P(X\in A\mid Y\in B)
=
\frac{\mathbb P(X\in A,Y\in B)}
{\mathbb P(Y\in B)}
\]

Substituting the definition of independence:

\[
\mathbb P(X\in A\mid Y\in B)
=
\frac{\mathbb P(X\in A)\mathbb P(Y\in B)}
{\mathbb P(Y\in B)}
\]

Hence:

\[
\boxed{
\mathbb P(X\in A\mid Y\in B)
=
\mathbb P(X\in A)
}
\]

When \(Y\) is known to belong to \(B\), the probability that \(X\) belongs to \(A\) does not change. This is the intuitive understanding of independence.

Note the condition \(\mathbb P(Y\in B)>0\) so that the conditional probability according to the formula above is defined.

## 2. Recognition via the joint distribution

The joint distribution describes the probabilities of the values that two variables take simultaneously. From the joint distribution, we can check independence by comparing with the product of the marginal distributions.

### 2.1. Two discrete random variables

For two discrete variables \(X,Y\), the joint probability mass function is:

\[
p_{X,Y}(x,y)=\mathbb P(X=x,Y=y)
\]

The marginal probability mass functions:

\[
p_X(x)=\mathbb P(X=x),\qquad
p_Y(y)=\mathbb P(Y=y)
\]

The two variables are independent if and only if:

\[
\boxed{
p_{X,Y}(x,y)=p_X(x)p_Y(y)
}
\]

for all pairs of values \(x,y\).

This condition is the discrete version of the general definition. If only a few cells in the probability table satisfy the equality, we still cannot conclude that the two variables are independent.

### 2.2. Example: two independent coin tosses

Toss a fair coin twice. Let:

- \(X=1\) if the first toss lands heads, \(X=0\) if it lands tails.
- \(Y=1\) if the second toss lands heads, \(Y=0\) if it lands tails.

The outcome space consists of four equally likely cases:

\[
\Omega=\{(0,0),(0,1),(1,0),(1,1)\}
\]

Each case has probability \(1/4\). Joint distribution:

| \(X\) | \(Y\) | \(p_{X,Y}(x,y)\) |
|---:|---:|---:|
| 0 | 0 | \(1/4\) |
| 0 | 1 | \(1/4\) |
| 1 | 0 | \(1/4\) |
| 1 | 1 | \(1/4\) |

Both marginal distributions are:

\[
p_X(0)=p_X(1)=\frac12,\qquad
p_Y(0)=p_Y(1)=\frac12
\]

For all \(x,y\in\{0,1\}\):

\[
p_{X,Y}(x,y)
=\frac14
=\frac12\cdot\frac12
=p_X(x)p_Y(y)
\]

Therefore \(X,Y\) are independent.

### 2.3. Non-independent example

Randomly choose one of the four pairs:

\[
(0,0),\ (0,1),\ (1,0),\ (1,1)
\]

but keep only three outcomes:

\[
\Omega'=\{(0,0),(0,1),(1,0)\}
\]

with equal probability \(1/3\). Let \(X,Y\) be the two coordinates.

We have:

\[
\mathbb P(X=0)=\frac23,\qquad
\mathbb P(Y=0)=\frac23
\]

Whereas:

\[
\mathbb P(X=0,Y=0)=\frac13
\]

If independent, the joint probability would have to equal:

\[
\mathbb P(X=0)\mathbb P(Y=0)
=\frac23\cdot\frac23=\frac49
\]

But \(1/3\ne4/9\), so the two variables are not independent.

## 3. Recognition via the cumulative distribution function

The joint cumulative distribution function of \(X,Y\) is defined as:

\[
F_{X,Y}(x,y)
=
\mathbb P(X\le x,\ Y\le y)
\]

The marginal distribution functions are:

\[
F_X(x)=\mathbb P(X\le x),\qquad
F_Y(y)=\mathbb P(Y\le y)
\]

The two variables are independent if and only if:

\[
\boxed{
F_{X,Y}(x,y)=F_X(x)F_Y(y)
\quad\text{for all }x,y\in\mathbb R
}
\]

This is a general criterion, applicable to discrete variables, continuous variables, and variables with mixed distributions alike.

We only need to compare the probabilities of rectangles of the form \((-\infty,x]\times(-\infty,y]\) for all \(x,y\). These rectangles determine the joint distribution, so the condition above is equivalent to the definition of independence.

## 4. Two continuous variables and probability density

If \((X,Y)\) has joint probability density \(f_{X,Y}(x,y)\), the marginal densities are computed by integrating:

\[
f_X(x)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dy
\]

\[
f_Y(y)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx
\]

Then \(X,Y\) are independent if and only if:

\[
\boxed{
f_{X,Y}(x,y)=f_X(x)f_Y(y)
}
\]

almost everywhere, meaning a set of area 0 can be ignored.

### 4.1. Example: uniform distribution on a rectangle

Suppose the joint density is:

\[
f_{X,Y}(x,y)=
\begin{cases}
1,&0\le x\le1,\ 0\le y\le1\\
0,&\text{outside the above region}
\end{cases}
\]

Marginal densities:

\[
f_X(x)=
\begin{cases}
1,&0\le x\le1\\
0,&\text{outside the region}
\end{cases}
\]

and similarly:

\[
f_Y(y)=
\begin{cases}
1,&0\le y\le1\\
0,&\text{outside the region}
\end{cases}
\]

Therefore:

\[
f_{X,Y}(x,y)=f_X(x)f_Y(y)
\]

almost everywhere. The two variables are independent and uniform on the interval \([0,1]\).

### 4.2. Example: joint density not factoring into a product

Consider the density:

\[
f_{X,Y}(x,y)=
\begin{cases}
2,&0<y<x<1\\
0,&\text{otherwise}
\end{cases}
\]

This is a valid density because:

\[
\int_0^1\int_0^x2\,dy\,dx
=\int_0^1 2x\,dx=1
\]

Marginal density of \(X\):

\[
f_X(x)=\int_0^x2\,dy=2x
\qquad(0<x<1)
\]

Marginal density of \(Y\):

\[
f_Y(y)=\int_y^1 2\,dx=2(1-y)
\qquad(0<y<1)
\]

If independent, the joint density would have to equal:

\[
f_X(x)f_Y(y)=4x(1-y)
\]

in the region \(0<y<x<1\). This expression does not equal the constant 2 on that region. Therefore \(X,Y\) are not independent.

## 5. Independence of multiple random variables

For \(n\) random variables \(X_1,\ldots,X_n\), **mutual independence** means that for all Borel sets \(A_1,\ldots,A_n\):

\[
\boxed{
\mathbb P(X_1\in A_1,\ldots,X_n\in A_n)
=
\prod_{i=1}^{n}\mathbb P(X_i\in A_i)
}
\]

The condition must hold for every choice of value sets for all variables.

Mutual independence ensures that the joint distribution of the entire tuple of variables factors into the product of the marginal distributions. For discrete variables:

\[
p_{X_1,\ldots,X_n}(x_1,\ldots,x_n)
=
\prod_{i=1}^{n}p_{X_i}(x_i)
\]

If the variables have a joint density, the corresponding condition is:

\[
f_{X_1,\ldots,X_n}(x_1,\ldots,x_n)
=
\prod_{i=1}^{n}f_{X_i}(x_i)
\]

almost everywhere.

### 5.1. Pairwise independence

A family of variables is **pairwise independent** if every pair of distinct variables is independent:

\[
\mathbb P(X_i\in A,X_j\in B)
=
\mathbb P(X_i\in A)\mathbb P(X_j\in B)
\]

for all \(i\ne j\) and all Borel sets \(A,B\).

Mutual independence implies pairwise independence. The converse does not hold in general.

### 5.2. Counterexample: pairwise independent but not mutually independent

Independently choose two fair bits \(X,Y\), each taking 0 or 1 with probability \(1/2\). Set:

\[
Z=X\oplus Y
\]

where \(\oplus\) is the XOR operation:

- \(0\oplus0=0\)
- \(0\oplus1=1\)
- \(1\oplus0=1\)
- \(1\oplus1=0\)

Table of outcomes:

| \(X\) | \(Y\) | \(Z=X\oplus Y\) | Probability |
|---:|---:|---:|---:|
| 0 | 0 | 0 | \(1/4\) |
| 0 | 1 | 1 | \(1/4\) |
| 1 | 0 | 1 | \(1/4\) |
| 1 | 1 | 0 | \(1/4\) |

Each variable takes 0 and 1 with probability \(1/2\). For each pair among \((X,Y)\), \((X,Z)\), \((Y,Z)\), the four value pairs have probability \(1/4\). Therefore, each pair is independent.

However:

\[
\mathbb P(X=0,Y=0,Z=0)=\frac14
\]

Whereas if all three were mutually independent, this probability would have to equal:

\[
\mathbb P(X=0)\mathbb P(Y=0)\mathbb P(Z=0)
=\frac12\cdot\frac12\cdot\frac12
=\frac18
\]

The two values differ, so the three variables are not mutually independent.

This example proves that checking every pair is still not enough to conclude that a collection of multiple variables is mutually independent.

### 5.3. Independence and identical distribution

Two concepts often appear together but are different:

- **Independence:** the value of one variable provides no probabilistic information about the other.
- **Identically distributed:** the variables have the same probability distribution.

A sequence of variables is called **independent and identically distributed** (i.i.d.) when both conditions are satisfied. Independent variables do not necessarily have to have the same distribution; variables with the same distribution also do not necessarily have to be independent.

## 6. Consequences for functions of random variables

If \(X,Y\) are independent and \(g,h\) are measurable functions, then:

\[
\boxed{g(X)\text{ and }h(Y)\text{ are independent}}
\]

The reason is that the event \(g(X)\in A\) is equivalent to \(X\in g^{-1}(A)\). The preimage \(g^{-1}(A)\) is a set of values of \(X\). Similarly for \(h(Y)\). Applying the definition of independence to the two preimage sets, we have:

\[
\begin{aligned}
&\mathbb P(g(X)\in A,h(Y)\in B)\\
&=\mathbb P(X\in g^{-1}(A),Y\in h^{-1}(B))\\
&=\mathbb P(X\in g^{-1}(A))
  \mathbb P(Y\in h^{-1}(B))
\end{aligned}
\]

Therefore, the two variables after transformation remain independent.

For example, if the processing times of two tasks \(X,Y\) are independent, then the quantities \(X^2\) and \(\log(1+Y)\) are also independent, provided the functions are defined on the corresponding ranges.

Conversely, two functions of the same variable are usually not independent. For instance, \(X\) and \(X^2\) are dependent because knowing \(X\) determines \(X^2\) exactly.

## 7. Independence, expectation, and covariance

Independence produces many useful formulas for computing expectation and variance.

### 7.1. Expectation of a product

If \(X,Y\) are independent and the necessary expectations exist (for example, \(X,Y\) are integrable), then:

\[
\boxed{
\mathbb E[XY]=\mathbb E[X]\mathbb E[Y]
}
\]

For discrete variables, we can see this directly:

\[
\begin{aligned}
\mathbb E[XY]
&=\sum_x\sum_y xy\,p_{X,Y}(x,y)\\
&=\sum_x\sum_y xy\,p_X(x)p_Y(y)\\
&=\left(\sum_x xp_X(x)\right)
  \left(\sum_y yp_Y(y)\right)\\
&=\mathbb E[X]\mathbb E[Y]
\end{aligned}
\]

This formula often helps split a double sum into a product of two single sums.

### 7.2. Zero covariance

The covariance of \(X,Y\) is defined as:

\[
\operatorname{Cov}(X,Y)
=
\mathbb E[(X-\mathbb E[X])(Y-\mathbb E[Y])]
\]

When the variables have finite second moments, we have:

\[
\operatorname{Cov}(X,Y)
=
\mathbb E[XY]-\mathbb E[X]\mathbb E[Y]
\]

If \(X,Y\) are independent, the expectation of the product factors, so:

\[
\boxed{\operatorname{Cov}(X,Y)=0}
\]

Thus independence implies being uncorrelated when the necessary moments are finite.

### 7.3. Zero covariance does not imply independence

Consider:

\[
X\sim U(-1,1),\qquad Y=X^2
\]

We have:

\[
\mathbb E[X]=0
\]

and by symmetry:

\[
\mathbb E[X^3]=0
\]

Hence:

\[
\operatorname{Cov}(X,Y)
=\mathbb E[X^3]-\mathbb E[X]\mathbb E[X^2]
=0
\]

But \(Y\) is completely determined by \(X\), so the two variables are dependent.

We can check using two events:

\[
A=\{|X|\le1/2\},\qquad
B=\{Y\le1/4\}
\]

Because \(Y=X^2\), the two events \(A,B\) are in fact the same event. Therefore:

\[
\mathbb P(A)=\mathbb P(B)=\frac12
\]

and:

\[
\mathbb P(A\cap B)=\frac12
\ne\frac14
=\mathbb P(A)\mathbb P(B)
\]

Thus \(X,Y\) are not independent even though the covariance is 0.

**Key takeaway:** independence is a stronger condition than being uncorrelated. Covariance only measures linear relationship; it can equal 0 even when nonlinear dependence remains.

## 8. Variance of a sum of independent variables

For two variables with finite variance:

\[
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)
+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
\]

If \(X,Y\) are independent, the covariance equals 0, so:

\[
\boxed{
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y)
}
\]

In general, if \(X_1,\ldots,X_n\) are pairwise independent and have finite variance:

\[
\boxed{
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=
\sum_{i=1}^{n}\operatorname{Var}(X_i)
}
\]

Here, pairwise independence is already sufficient for the variance formula because the formula only contains pairwise covariances. However, to conclude that the distribution of the sum is the convolution of all the marginal distributions, we need mutual independence.

## 9. Distribution of a sum of independent variables

When \(X,Y\) are independent, the distribution of \(S=X+Y\) is computed by combining the marginal distributions.

### 9.1. Discrete case: convolution

For integer-valued discrete variables:

\[
\begin{aligned}
\mathbb P(S=n)
&=\mathbb P(X+Y=n)\\
&=\sum_k\mathbb P(X=k,Y=n-k)
\end{aligned}
\]

By independence:

\[
\boxed{
p_S(n)=\sum_k p_X(k)p_Y(n-k)
}
\]

This is the **convolution** of two probability mass functions.

### 9.2. Continuous case

If \(X,Y\) are independent and have densities, the density of \(S=X+Y\) is:

\[
\boxed{
f_S(s)=
\int_{-\infty}^{\infty}
f_X(x)f_Y(s-x)\,dx
}
\]

This is also convolution, but using an integral instead of a sum.

### 9.3. Example: sum of Bernoulli trials

Suppose \(X_1,\ldots,X_n\) are independent and:

\[
\mathbb P(X_i=1)=p,\qquad
\mathbb P(X_i=0)=1-p
\]

Each \(X_i\) is a Bernoulli variable with parameter \(p\). Set:

\[
S_n=X_1+\cdots+X_n
\]

Then \(S_n\) counts the number of successes in \(n\) independent trials and has a binomial distribution:

\[
\boxed{
\mathbb P(S_n=k)
=
\binom nk p^k(1-p)^{n-k}
}
\]

with \(k=0,1,\ldots,n\).

Expectation and variance:

\[
\mathbb E[S_n]=np
\]

\[
\operatorname{Var}(S_n)=np(1-p)
\]

Independence allows multiplying the probabilities of specific outcome sequences and summing the cases with the same number of successes.

## 10. Moment generating functions and characteristic functions

Independence also helps analyze sums through probability transforms.

### 10.1. Moment generating function

The moment generating function of \(X\), if it exists in a neighborhood of \(t=0\), is:

\[
M_X(t)=\mathbb E[e^{tX}]
\]

If \(X,Y\) are independent and the moment generating functions exist at \(t\), then:

\[
\begin{aligned}
M_{X+Y}(t)
&=\mathbb E[e^{t(X+Y)}]\\
&=\mathbb E[e^{tX}e^{tY}]\\
&=\mathbb E[e^{tX}]\mathbb E[e^{tY}]
\end{aligned}
\]

Therefore:

\[
\boxed{M_{X+Y}(t)=M_X(t)M_Y(t)}
\]

For mutually independent variables:

\[
M_{\sum_iX_i}(t)=\prod_iM_{X_i}(t)
\]

This is a convenient way to find the distribution of a sum or derive moments when the moment generating function determines the distribution.

### 10.2. Characteristic function

The characteristic function always exists for any random variable:

\[
\phi_X(t)=\mathbb E[e^{itX}]
\]

If \(X,Y\) are independent:

\[
\boxed{
\phi_{X+Y}(t)=\phi_X(t)\phi_Y(t)
}
\]

Unlike the moment generating function, the characteristic function is always defined because \(|e^{itX}|=1\). It is a general tool in studying the distribution of sums of independent variables.

## 11. Conditional independence

Two variables may not be independent when considering the entire probability space, yet become independent when a certain piece of information or state is known.

For three random variables \(X,Y,Z\), we say \(X,Y\) are **conditionally independent given \(Z\)** if the conditional distribution of \(X,Y\) factors into the product of the individual conditional distributions, at appropriate conditioning values.

In the case where the condition is an event \(C\) with positive probability, we write:

\[
\boxed{
\mathbb P(A\cap B\mid C)
=
\mathbb P(A\mid C)\mathbb P(B\mid C)
}
\]

where \(A\) is an event determined from \(X\), and \(B\) is an event determined from \(Y\).

Conditional independence differs from ordinary independence. That two variables are independent given \(Z\) does not necessarily mean they are independent when ignoring \(Z\), and the converse does not always hold either.

### 11.1. Intuitive example

Suppose two measurement results \(X,Y\) are independent when the environmental state \(Z\) is known. But when \(Z\) is unknown, both tend to vary together with the environmental state. When pooling multiple states of \(Z\) together, \(X,Y\) can become dependent.

This model appears in Bayesian networks, hierarchical probabilistic models, and data analysis. When computing probabilities, one must clearly identify whether we are considering a conditional distribution or a marginal distribution.

## 12. How to check independence in a problem

When given random variables, follow these steps:

1. **Identify variable types:** discrete, continuous, or mixed.
2. **Find marginal distributions:** determine \(p_X,p_Y\), or \(f_X,f_Y\), or the cumulative distribution functions.
3. **Find the joint distribution:** determine \(p_{X,Y}\), \(f_{X,Y}\), or \(F_{X,Y}\).
4. **Check factorization into a product:** compare the joint distribution with the product of the marginal distributions.
5. **If there are multiple variables:** distinguish checking each pair from the mutual independence condition.
6. **If using moments:** check conditions for the existence of moments; remember that zero covariance does not prove independence.
7. **If conditioning is present:** identify clearly the known information and check the conditional distribution.
8. **Conclude using the definition:** state which probability or distribution equality is satisfied or violated.

A few calculations such as \(\mathbb E[XY]=\mathbb E[X]\mathbb E[Y]\) can confirm a consequence of independence under suitable conditions, but cannot replace the definition when proving independence is required.

## 13. Common mistakes

1. **Confusing independence with zero correlation:** independence implies zero covariance if moments are finite, but the converse is false.
2. **Checking only one pair of values:** independence requires equality for all sets of values, not just one cell in a table.
3. **Confusing pairwise independence with mutual independence:** each pair being independent does not guarantee the entire collection of variables is independent.
4. **Thinking independence means identically distributed:** variables can be independent yet have different distributions.
5. **Thinking identically distributed means independent:** two variables can have the same distribution yet be strongly dependent.
6. **Forgetting the positive probability condition when using conditional probability:** the formula dividing by \(\mathbb P(B)\) is only used when \(\mathbb P(B)>0\).
7. **Using the product of densities without a density assumption:** the density criterion applies only when the joint distribution and marginal distributions have suitable densities.
8. **Ignoring the “almost everywhere” condition:** two densities are considered equal if they differ only on a set of measure zero.
9. **Using the sum-of-variances formula without checking covariance:** variance splits into a sum only when cross-covariances are 0; independence is a sufficient condition.
10. **Confusing conditional independence with ordinary independence:** one must retain the conditioning information in the probability being considered.

## 14. Self-check exercises

**Exercise 1.** When are two discrete variables \(X,Y\) independent?

**Answer:** When:

\[
p_{X,Y}(x,y)=p_X(x)p_Y(y)
\]

for all pairs of values \(x,y\).

**Exercise 2.** Can two independent variables have different distributions?

**Answer:** Yes. Independence describes the probabilistic relationship between variables, while being identically distributed is a separate property.

**Exercise 3.** If \(X,Y\) are independent and have finite expectations, what is the formula for the expectation of the product?

**Answer:**

\[
\mathbb E[XY]=\mathbb E[X]\mathbb E[Y]
\]

**Exercise 4.** Is zero covariance sufficient to conclude independence?

**Answer:** No. For example, \(X\sim U(-1,1)\), \(Y=X^2\) has zero covariance, yet \(Y\) is determined by \(X\), so the two variables are dependent.

**Exercise 5.** Are three pairwise independent variables necessarily mutually independent?

**Answer:** No. One can choose \(X,Y\) to be two independent fair bits and \(Z=X\oplus Y\). Each pair is independent, yet all three are not mutually independent.

**Exercise 6.** What distribution does the sum of \(n\) independent Bernoulli variables with the same parameter \(p\) have?

**Answer:** A binomial distribution:

\[
S_n\sim\operatorname{Binomial}(n,p)
\]

with:

\[
\mathbb P(S_n=k)=\binom nkp^k(1-p)^{n-k}
\]

**Exercise 7.** If \(X,Y\) are independent and \(g,h\) are measurable functions, are the two variables \(g(X),h(Y)\) independent?

**Answer:** Yes. Transforming each variable separately by a measurable function preserves independence.

## Conclusion

Two random variables are independent when the probability that they simultaneously belong to any two value sets equals the product of the individual probabilities. For discrete variables, this condition is equivalent to factoring the joint probability mass function; for continuous variables with densities, it is equivalent to factoring the joint density. For multiple variables, one must distinguish pairwise independence from mutual independence.

Independence allows factoring the expectation of a product, adding variances, and computing the distribution of a sum via convolution or transform functions. However, zero covariance only indicates linear uncorrelatedness and is not sufficient to conclude independence. When solving problems, return to the joint distribution definition, check the exact type of independence required, and clearly state conditions on moments, densities, or conditional probabilities.
