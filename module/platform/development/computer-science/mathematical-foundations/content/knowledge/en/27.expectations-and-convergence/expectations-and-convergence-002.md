# Linearity of expectation

## 1. Expectation of a random variable

Expectation describes the probabilistic average value of a random variable. It is an important quantity when analyzing random outcomes, evaluating algorithms, and estimating the average cost of a system.

If \(X\) is a discrete random variable with probability mass function \(p_X(x)=P(X=x)\), the expectation is defined by

\[
E[X]=\sum_x xP(X=x),
\]

when this sum converges absolutely, that is, \(E[|X|]<\infty\).

If \(X\) has probability density \(f_X\), we have

\[
E[X]=\int_{-\infty}^{+\infty}x f_X(x)\,dx,
\]

provided that the integral of \(|x|f_X(x)\) is finite.

Expectation is not necessarily a value that the random variable can take. For example, when tossing a fair coin and setting \(X=1\) if heads and \(X=0\) if tails, we have \(E[X]=1/2\), even though \(X\) only takes 0 or 1.

When computing the expectation of the sum of multiple random variables, we do not need to construct their entire joint distribution. The property that allows this is **linearity of expectation**.

## 2. Theorem of linearity of expectation

Let \(X_1,X_2,\ldots,X_n\) be random variables with finite expectations. For real constants \(a_1,a_2,\ldots,a_n\), we have

\[
\boxed{
E\left[\sum_{i=1}^{n}a_iX_i\right]
=\sum_{i=1}^{n}a_iE[X_i].
}
\]

Case of two random variables:

\[
\boxed{E[X+Y]=E[X]+E[Y].}
\]

With a constant \(c\) and coefficient \(a\),

\[
\boxed{E[aX+c]=aE[X]+c.}
\]

The theorem states that the expectation of a linear combination equals the linear combination of the expectations. The coefficients \(a_i\) and \(c\) are fixed numbers, not random variables.

The finite expectation condition ensures that additions and subtractions do not encounter indeterminate expressions such as \(+\infty-\infty\). If the random variables are non-negative, linearity still holds in the extended sense where expectations may equal \(+\infty\).

## 3. Proof of linearity

### 3.1. Discrete random variables case

Suppose \(X,Y\) are two discrete random variables with finite expectations. We have

\[
E[X+Y]
=\sum_{x,y}(x+y)P(X=x,Y=y).
\]

Split the sum into two parts:

\[
\begin{aligned}
E[X+Y]
&=\sum_{x,y}xP(X=x,Y=y)\\
&\quad+\sum_{x,y}yP(X=x,Y=y).
\end{aligned}
\]

In the first sum, summing the joint probability over all values \(y\) gives the marginal probability \(P(X=x)\). Similarly, the second sum gives the marginal probability of \(Y\). Therefore,

\[
\begin{aligned}
E[X+Y]
&=\sum_x xP(X=x)+\sum_y yP(Y=y)\\
&=E[X]+E[Y].
\end{aligned}
\]

In this proof, we did not assume that \(X\) and \(Y\) are independent. The joint distribution may contain any form of dependence as long as the expectations exist finitely.

### 3.2. Random variables with a joint density case

If \((X,Y)\) has joint density \(f_{X,Y}(x,y)\), then

\[
\begin{aligned}
E[X+Y]
&=\int_{-\infty}^{+\infty}
\int_{-\infty}^{+\infty}
(x+y)f_{X,Y}(x,y)\,dx\,dy\\
&=\int\int x f_{X,Y}(x,y)\,dx\,dy\\
&\quad+\int\int y f_{X,Y}(x,y)\,dx\,dy\\
&=E[X]+E[Y].
\end{aligned}
\]

Splitting the integral is guaranteed by the integrability condition of the random variables. A similar argument applies to a finite sum of multiple variables.

### 3.3. Finite sum case

From the two-variable property, applying repeatedly:

\[
\begin{aligned}
E[X_1+\cdots+X_n]
&=E[(X_1+\cdots+X_{n-1})+X_n]\\
&=E[X_1+\cdots+X_{n-1}]+E[X_n]\\
&=\cdots=\sum_{i=1}^{n}E[X_i].
\end{aligned}
\]

Multiplying each variable by a constant \(a_i\) and using \(E[a_iX_i]=a_iE[X_i]\), we obtain the general form of the theorem.

## 4. Linearity does not require independence

This is the most important point when using the theorem: **random variables do not need to be independent for the expectation of the sum to equal the sum of the expectations**.

For example, toss a fair coin once and set \(X=1\) if heads, \(X=0\) if tails. Set \(Y=X\). The two variables \(X,Y\) are completely dependent because they always have the same value.

We have

\[
E[X]=E[Y]=\frac12.
\]

Despite the dependence, we still have

\[
E[X+Y]=E[2X]=1
=E[X]+E[Y].
\]

Independence is often needed when computing joint probabilities or the expectation of a product, but is not needed for linearity of a sum.

### 4.1. Example: sampling without replacement

A box has \(N\) items, of which \(K\) items meet requirements. Randomly select \(n\) items without replacement. Let \(I_i\) be the indicator variable indicating that the item at draw position \(i\) meets requirements:

\[
I_i=
\begin{cases}
1,&\text{if the }i\text{-th item meets requirements},\\
0,&\text{if the }i\text{-th item does not meet requirements}.
\end{cases}
\]

The total number of items meeting requirements in the sample is

\[
X=I_1+\cdots+I_n.
\]

By symmetry of the draw order, each position has probability \(K/N\) of meeting requirements. Therefore,

\[
E[I_i]=\frac KN.
\]

The indicator variables are dependent due to sampling without replacement, yet linearity still gives

\[
\boxed{E[X]=\sum_{i=1}^{n}E[I_i]=n\frac KN.}
\]

We compute the expectation without listing all samples or assuming the draws are independent.

## 5. Indicator variables: a tool for applying linearity

An **indicator variable** of event \(A\), denoted \(\mathbf 1_A\), is defined by

\[
\mathbf 1_A=
\begin{cases}
1,&\text{if }A\text{ occurs},\\
0,&\text{if }A\text{ does not occur}.
\end{cases}
\]

The expectation of an indicator variable equals the probability of the event:

\[
\boxed{E[\mathbf 1_A]=P(A).}
\]

Indeed,

\[
E[\mathbf 1_A]
=1\cdot P(A)+0\cdot P(A^c)
=P(A).
\]

Suppose \(X\) counts the number of events \(A_1,\ldots,A_n\) that occur. Then,

\[
X=\sum_{i=1}^{n}\mathbf 1_{A_i}.
\]

By linearity,

\[
\boxed{E[X]=\sum_{i=1}^{n}P(A_i).}
\]

This formula still holds even when the events are dependent on each other. This is a very useful technique in combinatorial probability: instead of directly counting all configurations, we count the contribution of each individual event and then sum the expectations.

### 5.1. Example: number of fixed points in a random permutation

There are \(n\) objects randomly assigned to \(n\) positions, with each permutation equally likely. Let \(X\) be the number of objects that end up in their original position.

For each position \(i\), set \(I_i=1\) if the object originally at position \(i\) remains there, and 0 otherwise. Then,

\[
X=I_1+\cdots+I_n.
\]

An object has probability \(1/n\) of being placed in its correct position, so

\[
E[I_i]=\frac1n.
\]

By linearity,

\[
E[X]=\sum_{i=1}^{n}\frac1n=1.
\]

Therefore, the average number of objects in the correct position is always 1, regardless of what \(n\) is. The indicator variables are not independent, but that does not affect the expectation calculation.

## 6. Applications in algorithm analysis

Linearity of expectation often helps analyze the number of operations, number of collisions, or number of elements satisfying a condition in randomized algorithms.

### 6.1. Number of used buckets in a hash table

Suppose \(n\) keys are hashed independently and uniformly into \(m\) buckets. Let \(X\) be the number of buckets with at least one key.

For each bucket \(j\), set \(I_j=1\) if that bucket is used and \(I_j=0\) if the bucket is empty. We have

\[
X=\sum_{j=1}^{m}I_j.
\]

A bucket is empty if none of the \(n\) keys fall into it. That probability is

\[
P(I_j=0)=\left(1-\frac1m\right)^n.
\]

Therefore,

\[
E[I_j]=P(I_j=1)
=1-\left(1-\frac1m\right)^n.
\]

Applying linearity:

\[
\boxed{
E[X]=m\left[1-\left(1-\frac1m\right)^n\right].
}
\]

We do not need to prove that the indicator variables \(I_1,\ldots,I_m\) are independent. In fact, the occupancy states of the buckets are dependent because the total number of keys is fixed; the expectation formula still holds.

**Example.** 10 keys are hashed into 5 buckets. The expected number of used buckets is

\[
E[X]=5\left[1-\left(\frac45\right)^{10}\right]
\approx4{,}463.
\]

This value is the average number of buckets over many random hashes, not the number of buckets guaranteed to occur in every run.

### 6.2. Number of colliding pairs of keys

Suppose \(n\) keys are hashed independently and uniformly into \(m\) buckets. Let \(X\) be the number of pairs of keys that fall into the same bucket.

For each pair of keys \(\{i,j\}\), set \(I_{ij}=1\) if the two keys are in the same bucket. The collision probability of a pair is

\[
P(I_{ij}=1)=\frac1m.
\]

There are \(\binom n2\) pairs of keys, so

\[
X=\sum_{1\le i<j\le n}I_{ij}.
\]

From linearity:

\[
\boxed{E[X]=\binom n2\frac1m.}
\]

Collision indicator variables between pairs can be dependent. For instance, the event that key 1 collides with key 2 and the event that key 1 collides with key 3 both involve the location of key 1. We can still sum the probability of each pair without computing the joint distribution of all indicator variables.

## 7. Distinguishing expectation of a sum from expectation of a product

Linearity for a sum:

\[
E[X+Y]=E[X]+E[Y].
\]

However, in general,

\[
\boxed{E[XY]\ne E[X]E[Y].}
\]

The equality \(E[XY]=E[X]E[Y]\) holds if \(X,Y\) are independent and the necessary expectations exist. If they are dependent, the product may have an expectation different from the product of the two expectations.

**Example.** Let \(X\) be a Bernoulli variable with \(P(X=1)=P(X=0)=1/2\), and set \(Y=X\). Then,

\[
E[XY]=E[X^2]=E[X]=\frac12,
\]

whereas

\[
E[X]E[Y]=\frac12\cdot\frac12=\frac14.
\]

The two results are different. In this example, \(X,Y\) are completely dependent.

This difference is often described by covariance:

\[
\operatorname{Cov}(X,Y)=E[XY]-E[X]E[Y].
\]

If \(X,Y\) are independent and have finite variances, the covariance is 0. However, linearity of the expectation of a sum does not require covariance to be 0.

## 8. Finite sums and infinite sums

The linearity theorem is stated directly for finite sums. For a sequence of random variables \(X_1,X_2,\ldots\), one cannot automatically interchange expectation with an infinite sum solely from the finite formula.

A safe case is when all \(X_i\ge0\). Then, the monotone convergence theorem allows writing in the extended sense:

\[
E\left[\sum_{i=1}^{\infty}X_i\right]
=\sum_{i=1}^{\infty}E[X_i].
\]

If the variables can take negative values, an appropriate convergence condition is needed. A commonly used sufficient condition is

\[
\sum_{i=1}^{\infty}E[|X_i|]<\infty.
\]

Then the series converges absolutely in the integral sense and expectation can be interchanged with summation:

\[
E\left[\sum_{i=1}^{\infty}X_i\right]
=\sum_{i=1}^{\infty}E[X_i].
\]

Without a guaranteeing condition, swapping summation and expectation may be invalid. Therefore, when dealing with the number of steps of an algorithm that might run indefinitely or total cost over infinitely many stages, one must check the convergence condition instead of mechanically applying the finite formula.

## 9. Procedure for solving problems using linearity

When you need to compute the expectation of a quantity built from multiple components, you can follow these steps:

1. Identify the total quantity \(X\) to be computed.
2. Decompose \(X\) into a sum of simple variables: \(X=\sum_iX_i\).
3. If \(X\) counts the number of events, choose an indicator variable \(I_i\) for each event.
4. Compute \(E[X_i]\) or \(P(A_i)\) individually.
5. Sum the expectations according to the linearity theorem.
6. Check integrability conditions; for infinite sums, state the condition that allows interchanging summation and expectation.
7. Do not assume independence by default. Only consider independence if the problem asks for a product, variance, or joint probability.

A good decomposition often determines how simple the solution is. A problem may have a huge number of configurations yet require only a few marginal probabilities to compute the expectation.

## 10. Common misconceptions

- **Thinking independence is required to add expectations:** linearity holds for dependent variables if the expectations exist.
- **Confusing expectation of a sum with expectation of a product:** \(E[X+Y]\) always equals the sum of expectations under appropriate conditions, while \(E[XY]\) generally does not equal \(E[X]E[Y]\).
- **Forgetting indicator variables:** for counting quantities, representing them as a sum of indicator variables often makes the calculation shorter.
- **Treating expectation as a guaranteed value:** expectation may not be a value that the random variable can take in a single trial.
- **Ignoring finiteness conditions:** the finite sum theorem does not automatically permit swapping expectation with an infinite sum.
- **Computing unnecessary joint distributions:** when only the expectation of a sum is needed, usually only the marginal expectations of individual components are needed.

## 11. Self-check exercises

**Exercise 1.** Given \(E[X]=3\), \(E[Y]=-2\). Compute \(E[4X-3Y+5]\). Do we need to assume \(X,Y\) are independent?

**Exercise 2.** There are 8 jobs. The \(i\)-th job takes random time \(T_i\) with \(E[T_i]=i\) minutes. Compute the expected total sequential processing time. Do the times need to be independent?

**Exercise 3.** A random permutation of \(n\) elements has \(X\) fixed points (elements in the right position). Use indicator variables to prove \(E[X]=1\).

**Exercise 4.** \(n\) keys are hashed independently and uniformly into \(m\) buckets. Use indicator variables to compute the expected number of colliding pairs of keys.

**Exercise 5.** Let \(X,Y\) be two random variables with \(Y=X\), where \(X\) takes 0 and 1 with equal probability. Compute \(E[X+Y]\), \(E[XY]\), and \(E[X]E[Y]\). Explain why the two operations do not follow the same rule.

**Check answers:**

- Exercise 1:

\[
E[4X-3Y+5]
=4E[X]-3E[Y]+5
=12+6+5=23.
\]

No independence assumption is needed.

- Exercise 2:

\[
E\left[\sum_{i=1}^{8}T_i\right]
=\sum_{i=1}^{8}i
=\frac{8\cdot9}{2}=36\text{ minutes}.
\]

There is no need to assume the times are independent, provided each expectation is finite.

- Exercise 3: Set \(I_i=1\) if the element at position \(i\) is in its original position. Then \(P(I_i=1)=1/n\), \(X=\sum I_i\), so \(E[X]=n(1/n)=1\).

- Exercise 4: There are \(\binom n2\) pairs of keys. Each pair lands in the same bucket with probability \(1/m\). Therefore, the expected number of colliding pairs is \(\binom n2/m\).

- Exercise 5:

\[
E[X+Y]=E[2X]=1,
\]

\[
E[XY]=E[X^2]=\frac12,\qquad
E[X]E[Y]=\frac14.
\]

Linearity applies to sums; the expectation of a product does not split into the product of two expectations when the two variables are dependent.

Linearity of expectation is a foundational tool for analyzing random quantities built from multiple components. By expressing a counting sum as a sum of indicator variables, we can often compute the expectation solely from the probability of each event, even when the events are dependent on each other.
