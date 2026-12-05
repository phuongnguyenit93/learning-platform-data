# Almost sure, in-probability, and in-distribution convergence

## 1. Why are there multiple modes of convergence?

In probability, we often consider a sequence of random variables

\[
X_1,X_2,\ldots
\]

and want to describe what happens as the index \(n\) increases. For example, \(X_n\) may be the error of a randomized algorithm after \(n\) steps, the sample mean after \(n\) observations, or the outcome of an increasingly long simulation.

The concept “\(X_n\) gets close to \(X\)” can have several meanings:

- For almost every outcome of the experiment, the value \(X_n\) approaches the value \(X\).
- The probability that \(X_n\) deviates from \(X\) by more than a threshold shrinks to 0.
- The probability distribution of \(X_n\) approaches the distribution of \(X\), even though individual values may not be close to each other on the same trial.

These three interpretations correspond to **almost sure convergence**, **convergence in probability**, and **convergence in distribution**. They have different levels of strength and serve different analytical goals.

When comparing two random variables outcome by outcome \(\omega\), we need them to be defined on the same probability space. Convergence in distribution only compares distributions, so it does not require the two random variables to be constructed on the same space.

## 2. Almost sure convergence

Let \(X_n\) and \(X\) be real-valued random variables on the same probability space \((\Omega,\mathcal F,P)\). We say \(X_n\) **converges almost surely** to \(X\), denoted

\[
\boxed{X_n\xrightarrow{\text{a.s.}}X,}
\]

if

\[
P\left(\left\{\omega:
\lim_{n\to\infty}X_n(\omega)=X(\omega)
\right\}\right)=1.
\]

In other words, with probability 1, the sequence of real numbers \(X_1(\omega),X_2(\omega),\ldots\) converges to \(X(\omega)\). There may exist an exceptional set of outcomes of probability 0 on which convergence does not occur.

An equivalent formulation is: for every \(\varepsilon>0\),

\[
P\left(
\limsup_{n\to\infty}
\{|X_n-X|>\varepsilon\}
\right)=0.
\]

Here, the event \(\limsup A_n\) is the event that the events \(A_n\) occur infinitely often. Thus, the condition states that with probability 1, a deviation greater than \(\varepsilon\) occurs only finitely many times, for every \(\varepsilon>0\).

### 2.1. Simple example

Consider an arbitrary random variable \(X\) and set

\[
X_n=X+\frac1n.
\]

For every outcome \(\omega\),

\[
X_n(\omega)=X(\omega)+\frac1n
\longrightarrow X(\omega).
\]

Because convergence occurs at every \(\omega\), we have

\[
X_n\xrightarrow{\text{a.s.}}X.
\]

This example is stronger than almost sure convergence requires: there are no exceptional outcomes at all.

### 2.2. Meaning

Almost sure convergence describes outcome-by-outcome behavior of the experiment. It is useful when we want to assert that a random process, once an outcome \(\omega\) is fixed, eventually approaches the limiting value.

For example, in a simulation, almost sure convergence can be interpreted as saying that with probability 1, the sequence of results from a single increasingly long run will approach the stated limit. This does not mean every run must converge; there can still be an exceptional set of runs with probability 0.

## 3. Convergence in probability

We say \(X_n\) **converges in probability** to \(X\), denoted

\[
\boxed{X_n\xrightarrow{P}X,}
\]

if for every \(\varepsilon>0\),

\[
\boxed{
\lim_{n\to\infty}
P(|X_n-X|>\varepsilon)=0.
}
\]

This condition says that the probability of a deviation larger than any fixed positive threshold approaches 0.

Unlike almost sure convergence, we do not require the sequence \(X_n(\omega)\) to converge for each outcome \(\omega\). At each index \(n\), we only control the probability of the set of outcomes with a large deviation.

### 3.1. Example

Suppose \(X_n\) has the distribution

\[
P(X_n=1)=\frac1n,\qquad
P(X_n=0)=1-\frac1n.
\]

Set the limiting variable \(X=0\). For \(0<\varepsilon<1\),

\[
P(|X_n-X|>\varepsilon)
=P(X_n=1)
=\frac1n\longrightarrow0.
\]

For \(\varepsilon\ge1\), the probability of a deviation larger than \(\varepsilon\) equals 0. Therefore,

\[
X_n\xrightarrow{P}0.
\]

This example describes a random variable that increasingly takes the value 0 with high probability. However, from the individual marginal distributions above alone, one cannot conclude almost sure convergence; one needs to know how the variables \(X_n\) are jointly constructed on a single probability space.

### 3.2. Checking via deviation probability

To prove convergence in probability, the usual procedure is:

1. Fix an arbitrary \(\varepsilon>0\).
2. Identify the event \(|X_n-X|>\varepsilon\).
3. Compute or upper-bound the probability of that event.
4. Show that the upper bound approaches 0 as \(n\to\infty\).

If we can find a sequence \(b_n(\varepsilon)\) such that

\[
P(|X_n-X|>\varepsilon)
\le b_n(\varepsilon)
\quad\text{and}\quad
b_n(\varepsilon)\to0,
\]

then we can conclude \(X_n\xrightarrow{P}X\).

A commonly used tool is Markov's inequality. If \(E[|X_n-X|]\) exists and approaches 0, then

\[
P(|X_n-X|>\varepsilon)
\le\frac{E[|X_n-X|]}{\varepsilon}
\longrightarrow0.
\]

Therefore, convergence in absolute mean \(E[|X_n-X|]\to0\) is a sufficient condition for convergence in probability.

## 4. Convergence in distribution

We say \(X_n\) **converges in distribution** to \(X\), denoted

\[
\boxed{X_n\xrightarrow{d}X,}
\]

if the cumulative distribution function of \(X_n\) converges to the cumulative distribution function of \(X\) at every continuity point of the limiting function:

\[
\boxed{
F_{X_n}(x)\longrightarrow F_X(x)
\quad\text{at every continuity point }x\text{ of }F_X.
}
\]

This is also called weak convergence of probability distributions.

The condition only requires convergence at the continuity points of the limiting CDF. At a jump point, the CDF values are not required to converge according to the formula above.

### 4.1. Example of a discontinuity point of the limiting CDF

Set \(X_n=1/n\) and \(X=0\) as constant random variables. Then, for every \(n\), \(X_n\) has value \(1/n\), while \(X\) has value 0.

We have

\[
F_{X_n}(x)=
\begin{cases}
0,&x<1/n,\\
1,&x\ge1/n,
\end{cases}
\qquad
F_X(x)=
\begin{cases}
0,&x<0,\\
1,&x\ge0.
\end{cases}
\]

For every \(x<0\), both CDFs equal 0. For every \(x>0\), once \(n\) is large enough we have \(1/n<x\), so both CDFs equal 1. Therefore, the CDF converges at every continuity point of \(F_X\).

At \(x=0\), we have

\[
F_{X_n}(0)=0,\qquad F_X(0)=1.
\]

The two values do not converge to each other here, but \(x=0\) is a discontinuity point of \(F_X\), so that does not violate the definition of convergence in distribution.

In this example, \(X_n\) also converges almost surely and in probability to \(X\), and hence also converges in distribution.

### 4.2. Interpretation via bounded continuous test functions

An equivalent characterization of convergence in distribution is

\[
E[g(X_n)]\longrightarrow E[g(X)]
\]

for every continuous and bounded function \(g:\mathbb R\to\mathbb R\).

This perspective is useful when computing the CDF directly is inconvenient. It says that every continuous, bounded measurement on the value of the random variable has an expectation that approaches the corresponding value of the limiting variable.

Convergence in distribution focuses on the shape of the probability distribution. It does not require \(X_n\) and \(X\) to be close to each other on the same outcome of the experiment.

## 5. Relationships among the three modes of convergence

The three modes of convergence have implication relationships:

\[
\boxed{
X_n\xrightarrow{\text{a.s.}}X
\quad\Longrightarrow\quad
X_n\xrightarrow{P}X
\quad\Longrightarrow\quad
X_n\xrightarrow{d}X.
}
\]

These two implication directions hold under the standard conditions of the definitions above. The reverse directions do not hold in general.

### 5.1. Almost sure implies in probability

Suppose \(X_n\to X\) almost surely. For a given \(\varepsilon>0\), set

\[
I_n=\mathbf 1_{\{|X_n-X|>\varepsilon\}}.
\]

Since \(X_n(\omega)\to X(\omega)\) with probability 1, with probability 1 we have \(I_n(\omega)\to0\). At the same time, \(0\le I_n\le1\). By the bounded convergence theorem,

\[
\begin{aligned}
P(|X_n-X|>\varepsilon)
&=E[I_n]\\
&\longrightarrow0.
\end{aligned}
\]

This holds for every \(\varepsilon>0\), so \(X_n\to X\) in probability.

### 5.2. In probability implies in distribution

Suppose \(X_n\to X\) in probability. Choose a continuity point \(x\) of \(F_X\) and a number \(\delta>0\). We have the bounds:

\[
\begin{aligned}
F_X(x-\delta)
-P(|X_n-X|>\delta)
&\le F_{X_n}(x),\\
F_{X_n}(x)
&\le F_X(x+\delta)
+P(|X_n-X|>\delta).
\end{aligned}
\]

As \(n\to\infty\), the probability of a deviation larger than \(\delta\) approaches 0. Because \(x\) is a continuity point of \(F_X\), letting \(\delta\downarrow0\) makes both bounds \(F_X(x-\delta)\) and \(F_X(x+\delta)\) approach \(F_X(x)\).

It follows that

\[
F_{X_n}(x)\longrightarrow F_X(x)
\]

at every continuity point of \(F_X\). Therefore \(X_n\to X\) in distribution.

### 5.3. Relationship diagram

~~~text
Hội tụ gần chắc chắn
          |
          v
Hội tụ theo xác suất
          |
          v
Hội tụ theo phân phối
~~~

Each arrow is an implication theorem. One must not reverse the direction of the arrows without additional assumptions.

## 6. The converse fails: in probability does not imply almost sure

Consider the probability space \(\Omega=[0,1)\) with uniform probability. For each integer \(k\ge0\) and \(j=0,1,\ldots,2^k-1\), set the index

\[
n=2^k+j
\]

and define

\[
X_n(\omega)=
\begin{cases}
1,&\dfrac{j}{2^k}\le\omega<
\dfrac{j+1}{2^k},\\
0,&\text{otherwise}.
\end{cases}
\]

Consecutive blocks of indices have lengths \(1,2,4,8,\ldots\), respectively. For each \(n\) in block \(k\), the variable \(X_n\) equals 1 on an interval of length \(2^{-k}\). Therefore,

\[
P(X_n=1)=2^{-k}\longrightarrow0.
\]

Set \(X=0\). For every \(0<\varepsilon<1\),

\[
P(|X_n-X|>\varepsilon)=2^{-k}\to0.
\]

Thus \(X_n\to0\) in probability.

However, for every \(\omega\in[0,1)\), in each block \(k\) there is exactly one interval containing \(\omega\). Therefore, in each block there is exactly one index \(n\) such that \(X_n(\omega)=1\). As \(k\) grows, new blocks keep appearing, so \(X_n(\omega)=1\) infinitely often. At the same time, from blocks of length at least 2 onward, there are also infinitely many indices giving the value 0.

Hence, for every \(\omega\in[0,1)\), the sequence \(X_n(\omega)\) does not converge to 0. We have convergence in probability without almost sure convergence.

This example shows that the probability of deviation at each index can shrink toward 0 while a specific outcome \(\omega\) can still experience large deviations infinitely often.

## 7. The converse fails: in distribution does not imply in probability

Take \(\Omega=[0,1]\) with the uniform distribution and set

\[
U(\omega)=\omega,\qquad
X(\omega)=U(\omega),\qquad
X_n(\omega)=1-U(\omega)
\]

for all \(n\).

Because \(U\) and \(1-U\) both have the uniform distribution on \([0,1]\), \(X_n\) has the same distribution as \(X\) for every \(n\). Therefore,

\[
X_n\xrightarrow{d}X.
\]

However,

\[
|X_n-X|=|1-2U|
\]

does not depend on \(n\). For example,

\[
P(|X_n-X|>1/2)=1/2
\]

for all \(n\), so this probability does not approach 0. Therefore \(X_n\) does not converge in probability to \(X\), and also does not converge almost surely to \(X\).

This example shows that two random variables can have identical distributions while their values on the same outcome still differ significantly.

## 8. Subsequence theorem

An important result that clarifies the relationship between convergence in probability and almost sure convergence is the **subsequence theorem**:

\[
\boxed{
X_n\xrightarrow{P}X
\quad\Longleftrightarrow\quad
\text{every subsequence of }(X_n)
\text{ has a further subsequence that converges a.s. to }X.
}
\]

Meaning of the theorem:

- If \(X_n\) converges in probability, we can select from any subsequence a smaller subsequence that converges almost surely.
- Conversely, if every subsequence contains a subsequence converging almost surely to \(X\), then the original sequence must converge in probability.

### 8.1. Why can an almost surely convergent subsequence be chosen?

Suppose \(X_n\to X\) in probability. We successively choose indices \(n_k\) large enough so that

\[
P(|X_{n_k}-X|>2^{-k})<2^{-k}.
\]

Then,

\[
\sum_{k=1}^{\infty}
P(|X_{n_k}-X|>2^{-k})
<\infty.
\]

By the first Borel–Cantelli lemma, the probability that the events \(|X_{n_k}-X|>2^{-k}\) occur infinitely often equals 0. Therefore, with probability 1, from some sufficiently large index onward we have

\[
|X_{n_k}-X|\le2^{-k}.
\]

The right-hand side approaches 0, so \(X_{n_k}\to X\) almost surely.

This result is very useful when we need to extract a subsequence with stronger convergence behavior from a sequence known only to converge in probability.

## 9. Comparison table of the three modes of convergence

| Criterion | Almost sure | In probability | In distribution |
|---|---|---|---|
| Notation | \(X_n\to X\) a.s. | \(X_n\to X\) in probability | \(X_n\to X\) in distribution |
| Main condition | Pointwise convergence for each \(\omega\), up to a probability-0 set | \(P(|X_n-X|>\varepsilon)\to0\) for all \(\varepsilon>0\) | CDF converges at continuity points of the limiting CDF |
| Comparing values on the same space | Yes | Yes | Not needed |
| Description | Behavior of most sample paths | Probability of large deviation | Shape of the distribution |
| Strength | Strongest of the three | Intermediate | Weakest of the three |
| Implies | In probability, in distribution | In distribution | Does not imply the two stronger modes |

## 10. Choosing the convergence mode in practical problems

The choice of concept depends on the question to be answered.

**When caring about the behavior of individual runs:** use almost sure convergence. For example, wanting to assert that a simulation algorithm produces results approaching a limiting value with probability 1 as the number of steps increases.

**When caring about the probability of error:** use convergence in probability. For example, wanting to prove that the probability an estimator's error exceeds a threshold \(\varepsilon\) approaches 0 as the number of observations grows.

**When caring about the limiting distribution:** use convergence in distribution. For example, wanting to prove that the distribution of a standardized statistic approaches the normal distribution, as in the central limit theorem. This conclusion describes the distribution of the statistic at large sample sizes; it does not automatically assert that the values of the statistic on individual outcomes approach a fixed random variable.

In the analysis of randomized algorithms, different questions require different modes of convergence. Small error with high probability is an in-probability statement; the distribution of standardized running time approaching a limiting law is an in-distribution statement; stable behavior across almost all infinite runs is an almost sure statement.

## 11. Common mistakes

- **Reversing the implication arrows:** almost sure implies in probability, and in probability implies in distribution. The reverse directions do not hold in general.
- **Thinking convergence in distribution compares values pointwise:** convergence in distribution only compares probability laws, without requiring \(X_n(\omega)\) to be close to \(X(\omega)\).
- **Checking only a single threshold \(\varepsilon\):** convergence in probability requires the condition to hold for every \(\varepsilon>0\).
- **Requiring the CDF to converge at every point:** convergence is only needed at the continuity points of the limiting CDF.
- **Confusing small deviation probability with deviations occurring only finitely often:** convergence in probability examines each index individually; almost sure convergence controls whether deviations occur infinitely often along a sample path.
- **Assuming independence automatically:** the definitions and the two basic implication theorems do not require the sequence of random variables to be independent.
- **Ignoring the probability space:** almost sure convergence and convergence in probability compare variables on the same space; convergence in distribution only needs to compare their distributions.

## 12. Self-check exercises

**Problem 1.** State the definitions of almost sure convergence, convergence in probability, and convergence in distribution. In the definition of convergence in distribution, why are only continuity points of the limiting CDF considered?

**Problem 2.** Let \(X_n=X+1/n\), where \(X\) is a real random variable. Prove that \(X_n\) converges almost surely, in probability, and in distribution to \(X\).

**Problem 3.** Let \(P(X_n=1)=1/n\), \(P(X_n=0)=1-1/n\), and \(X=0\). Prove that \(X_n\to X\) in probability.

**Problem 4.** On \([0,1]\) with the uniform distribution, set \(X=U\) and \(X_n=1-U\) for all \(n\). Prove that \(X_n\to X\) in distribution but not in probability.

**Problem 5.** Explain in words the difference between “the probability of a large deviation at index \(n\) approaches 0” and “with probability 1, large deviations occur only finitely many times”.

**Problem 6.** If \(X_n\to X\) in probability, what does the subsequence theorem allow us to conclude about subsequences of \((X_n)\)?

**Check answers:**

- Problem 1:
  - Almost sure: \(P(\lim_n X_n=X)=1\).
  - In probability: \(P(|X_n-X|>\varepsilon)\to0\) for all \(\varepsilon>0\).
  - In distribution: \(F_{X_n}(x)\to F_X(x)\) at every continuity point of \(F_X\). At a discontinuity point, the limiting CDF has a jump, so the values at that exact point do not need to converge according to the requirement of the definition.

- Problem 2: For every \(\omega\), \(X_n(\omega)-X(\omega)=1/n\to0\), so it converges almost surely. Almost sure convergence implies convergence in probability and convergence in distribution.

- Problem 3: For \(0<\varepsilon<1\),

\[
P(|X_n-X|>\varepsilon)=P(X_n=1)=\frac1n\to0.
\]

For \(\varepsilon\ge1\), the probability equals 0. Hence convergence in probability holds.

- Problem 4: \(1-U\) and \(U\) both have the uniform distribution on \([0,1]\), so the CDFs are identical and converge in distribution. However, \(P(|X_n-X|>1/2)=P(|1-2U|>1/2)=1/2\) for all \(n\), so it does not converge in probability.

- Problem 5: Convergence in probability controls the probability of deviation at each individual index. Almost sure convergence controls the entire sequence on each outcome, requiring that with probability 1 there are no deviations exceeding the threshold after a sufficiently large time.

- Problem 6: Every subsequence of \((X_n)\) has a further subsequence that converges almost surely to \(X\).

The three modes of convergence describe three different levels of control over a sequence of random variables. Mastering the definitions, implication relationships, and counterexamples helps choose the right tool when studying limits of estimators, simulations, and randomized algorithms.
