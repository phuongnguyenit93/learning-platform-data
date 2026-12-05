# Pitfalls of applying independence bounds to dependent data

Many familiar probability bounds are built for sums of independent random variables. When applying them to algorithms, we often encounter quantities that look similar: the number of edges satisfying a condition in a random graph, the number of hash function collisions, the number of successful samples, the number of selected vertices, or the number of events occurring in a process. However, the indicator variables of these events can be dependent because they share data, share a source of randomness, or alter one another's state.

A common mistake is knowing the expectation of each variable, adding them together, and immediately applying Chernoff or Hoeffding as if the variables were independent. Linearity of expectation does not need independence, yet strong tail bounds usually require an independence assumption or a special dependence structure that has been proved. Ignoring that condition can make the result seriously wrong.

This lesson distinguishes bounds that do not need independence from bounds that usually rely on independence; uses covariance to see how dependence affects variance; builds a counterexample using perfectly correlated Bernoulli variables; and then presents valid ways to handle dependence such as conditioning, martingales, bounded differences, negative association, and dependency graphs.

This lesson belongs to the **Probabilistic Bounds** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. In randomized algorithm analysis, one must state clearly the source of randomness, the dependence relationships among variables, and the conditions of the inequality before concluding about running time or error probability.

## 1. Sum of random variables model

Consider random variables:

\[
X_1,X_2,\ldots,X_n
\]

and the sum:

\[
S=\sum_{i=1}^{n}X_i.
\]

In algorithms, each \(X_i\) is typically an indicator variable for an event:

\[
X_i=
\begin{cases}
1,&\text{the }i\text{-th event occurs},\\
0,&\text{the }i\text{-th event does not occur.}
\end{cases}
\]

For example:

- \(X_i=1\) if the \(i\)-th trial succeeds.
- \(X_i=1\) if an edge is chosen into the graph.
- \(X_i=1\) if a key collides with an already stored key.
- \(X_i=1\) if a task needs another attempt.
- \(X_i=1\) if an element becomes a new record in a sequence.

We often want to bound:

\[
P(S\ge t),
\]

the probability that the total number of events exceeds threshold \(t\), or:

\[
P(|S-E[S]|\ge t),
\]

the probability that the sum deviates far from expectation.

### 1.1. What does independence mean?

Two variables \(X\) and \(Y\) are independent if for all suitable value sets:

\[
P(X\in A,Y\in B)=P(X\in A)P(Y\in B).
\]

For discrete variables, one can write:

\[
P(X=x,Y=y)=P(X=x)P(Y=y).
\]

A family of variables \(X_1,\ldots,X_n\) is **mutually independent** if the probability of every combination of values factors into the product of individual probabilities:

\[
P(X_1=x_1,\ldots,X_n=x_n)
=
\prod_{i=1}^{n}P(X_i=x_i).
\]

Mutual independence is stronger than pairwise independence. Having every pair of variables independent is not enough to conclude the entire family is mutually independent.

### 1.2. Where does dependence come from?

Some common sources of dependence:

- **Sharing a source of randomness:** multiple variables depend together on one seed, one hidden variable, or one random choice.
- **Sharing data:** two events both examine the same vertex, edge, key, memory slot, or element.
- **Sampling without replacement:** drawing one element changes the composition of the remaining set.
- **Adaptive queries:** choices in later steps depend on outcomes of earlier steps.
- **Global constraints:** the count of events is constrained by a fixed total.
- **Overlapping structures:** two indicator variables describe subpatterns sharing an element or an edge.

Dependence does not necessarily worsen results. There is positive dependence, negative dependence, local dependence, and conditional dependence. What matters is identifying which structure actually exists.

## 2. Results that still hold without independence

Not every probability inequality needs independence. Another mistake is assuming that whenever data is dependent, no probability bound can be derived at all.

### 2.1. Linearity of expectation

For any variables with finite expectations:

\[
\boxed{
E[S]=E\left[\sum_{i=1}^{n}X_i\right]
=\sum_{i=1}^{n}E[X_i].
}
\]

This formula holds no matter how strongly the variables depend on one another.

If \(X_i\) is the indicator variable of event \(A_i\), then:

\[
E[X_i]=P(A_i).
\]

Therefore:

\[
E[S]=\sum_{i=1}^{n}P(A_i).
\]

We can compute the expected number of occurring events solely from the marginal probability of each event, without needing an independence assumption.

**Example:** In an algorithm, there are 100 positions and each position has probability 0.1 of generating an event that needs processing. The expected total number of events is:

\[
E[S]=100\cdot0.1=10.
\]

This conclusion remains valid even if the events are completely dependent. However, it does not tell us the probability of having more than 20 events.

### 2.2. Union bound

For events \(A_1,\ldots,A_n\):

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\le
\sum_{i=1}^{n}P(A_i).
}
\]

This inequality does not require the events to be independent.

It is often used to bound the probability of at least one error occurring:

- At least one check fails.
- At least one key collides with a target key.
- At least one step exceeds budget.
- At least one among several estimates errs beyond threshold.

If each event has probability at most \(\varepsilon_i\), we have:

\[
P(\text{at least one event occurs})
\le\sum_i\varepsilon_i.
\]

If the sum on the right exceeds 1, the bound remains valid but is no longer useful. One can group events, use dependence structure, or find another bound.

### 2.3. Markov's inequality

If \(X\ge0\) and \(E[X]\) is finite, for \(t>0\):

\[
\boxed{
P(X\ge t)\le\frac{E[X]}{t}.
}
\]

Markov does not require independence because it examines only a single sum variable \(X\) and its expectation.

From the example \(E[S]=10\), we deduce:

\[
P(S\ge20)\le\frac{10}{20}=0.5.
\]

This bound may be loose, yet is valid even when the events are completely dependent.

### 2.4. Chebyshev's inequality

If \(X\) has expectation \(\mu\) and finite variance:

\[
\boxed{
P(|X-\mu|\ge t)
\le\frac{\operatorname{Var}(X)}{t^2}.
}
\]

Chebyshev does not require the components forming \(X\) to be independent. However, if \(X\) is a sum of multiple variables, computing the variance of the sum must include covariances.

One must not use the variance sum formula containing only individual variances without proving the covariances equal 0.

## 3. Bounds that usually require independence

Some strong tail bounds rely on factoring the moment-generating function or products of probabilities. When variables are dependent, this factorization step may no longer hold.

### 3.1. Factoring the moment-generating function

For the sum:

\[
S=\sum_{i=1}^{n}X_i,
\]

the moment-generating function is:

\[
E[e^{\lambda S}]
=
E\left[e^{\lambda\sum_iX_i}\right].
\]

If the variables are mutually independent:

\[
\boxed{
E[e^{\lambda S}]
=
\prod_{i=1}^{n}E[e^{\lambda X_i}].
}
\]

Factoring into a product is the key step in many Chernoff proofs.

If the variables are dependent, in general:

\[
E[e^{\lambda\sum_iX_i}]
\ne
\prod_{i=1}^{n}E[e^{\lambda X_i}].
\]

Knowing only the marginal distribution of each \(X_i\) is insufficient to determine the expectation of the exponential product.

### 3.2. Chernoff bounds for independent Bernoulli variables

If \(X_i\) are independent Bernoulli variables and:

\[
S=\sum_{i=1}^{n}X_i,
\qquad
\mu=E[S],
\]

then for \(\delta>0\), one form of the Chernoff bound is:

\[
\boxed{
P(S\ge(1+\delta)\mu)
\le
\left(
\frac{e^\delta}{(1+\delta)^{1+\delta}}
\right)^\mu.
}
\]

A simpler form, for \(\delta>0\):

\[
P(S\ge(1+\delta)\mu)
\le
\exp\left(
-\frac{\mu\delta^2}{2+\delta}
\right).
\]

For \(0<\delta<1\), the commonly used lower bound is:

\[
P(S\le(1-\delta)\mu)
\le
\exp\left(-\frac{\mu\delta^2}{2}\right).
\]

These formulas do not apply automatically to every sum of Bernoulli variables. One must verify the independence assumption or a suitable alternative dependence theorem.

### 3.3. Hoeffding's inequality

If \(X_1,\ldots,X_n\) are independent and:

\[
a_i\le X_i\le b_i,
\]

then for \(t>0\):

\[
\boxed{
P(S-E[S]\ge t)
\le
\exp\left(
-\frac{2t^2}{\sum_{i=1}^{n}(b_i-a_i)^2}
\right).
}
\]

The two-sided bound has an extra factor of 2:

\[
P(|S-E[S]|\ge t)
\le
2\exp\left(
-\frac{2t^2}{\sum_i(b_i-a_i)^2}
\right).
\]

Independence of the input variables is part of the theorem. Knowing only that each variable is bounded in an interval is not enough to apply Hoeffding to the sum.

### 3.4. Why cannot the independence condition be dropped?

Chernoff and Hoeffding proofs control the product of moment-generating functions. If dependence causes variables to rise or fall together, the probability that the sum deviates far from expectation can be vastly larger than in the independent case.

A sum with the same expectation and the same per-component value range can still have an entirely different variance and tail probability.

## 4. Counterexample: perfectly correlated Bernoulli variables

Consider one variable:

\[
Z\sim\operatorname{Bernoulli}(1/2).
\]

Set all variables:

\[
X_1=X_2=\cdots=X_n=Z.
\]

Each \(X_i\) individually is Bernoulli with success probability \(1/2\), yet the variables are completely dependent.

The sum is:

\[
S=\sum_{i=1}^{n}X_i=nZ.
\]

Therefore:

\[
S=
\begin{cases}
0,&\text{with probability }1/2,\\
n,&\text{with probability }1/2.
\end{cases}
\]

Expectation:

\[
\mu=E[S]=\frac n2.
\]

Variance:

\[
\operatorname{Var}(S)
=
\frac{n^2}{4}.
\]

### 4.1. Comparison with the independent case

If \(X_i\) are independent Bernoullis with parameter \(1/2\), the sum follows a binomial distribution:

\[
S_{\text{ind}}\sim\operatorname{Binomial}(n,1/2).
\]

The expectation is still:

\[
E[S_{\text{ind}}]=\frac n2,
\]

but the variance is only:

\[
\operatorname{Var}(S_{\text{ind}})=\frac n4.
\]

Both models have the same marginal probabilities and the same total expectation, yet their variances differ by a factor of \(n\).

### 4.2. Misapplied Chernoff bound

In the completely dependent model:

\[
P(S=n)=\frac12.
\]

Since \(\mu=n/2\), the event \(S=n\) is precisely:

\[
S\ge(1+1)\mu.
\]

If we wrongly apply the independent Chernoff bound with \(\delta=1\), we get:

\[
P(S\ge n)
\overset{\text{wrong}}{\le}
\exp(-\mu/3)
=
\exp(-n/6).
\]

When \(n\) is large, the right-hand side approaches 0 very quickly, whereas the actual probability is always \(1/2\). Hence the misapplied bound cannot be true.

This example shows that merely knowing the variables have the same Bernoulli distribution and the same marginal probability is not enough to use Chernoff.

### 4.3. Meaning in algorithms

Imagine \(n\) components sharing one common random source. If the common source is in a favorable state, all succeed; if not, all fail.

Each component viewed individually has success probability \(1/2\). Yet the total number of successes does not concentrate around \(n/2\); it only equals 0 or \(n\).

If an algorithm needs to guarantee that the number of failing tasks rarely exceeds a threshold, the assumption that tasks are independent must be proved from random generation and data structure.

## 5. Variance formula with covariances

For:

\[
S=\sum_{i=1}^{n}X_i,
\]

the exact variance is:

\[
\boxed{
\operatorname{Var}(S)
=
\sum_{i=1}^{n}\operatorname{Var}(X_i)
+
2\sum_{1\le i<j\le n}
\operatorname{Cov}(X_i,X_j).
}
\]

Where:

\[
\operatorname{Cov}(X_i,X_j)
=
E[X_iX_j]-E[X_i]E[X_j].
\]

- Positive covariance: two variables tend to deviate in the same direction.
- Negative covariance: when one variable increases, the other tends to decrease.
- Zero covariance: two variables are linearly uncorrelated; this is weaker than independence.

If variables are pairwise independent, pairwise covariances equal 0 and:

\[
\operatorname{Var}(S)=\sum_i\operatorname{Var}(X_i).
\]

However, additive variance does not mean the variables are mutually independent. This matters because Chernoff usually needs to control the moment-generating function, not just variance.

### 5.1. Variance in the perfectly correlated example

With \(X_i=Z\), we have:

\[
\operatorname{Var}(X_i)=\frac14
\]

and for \(i\ne j\):

\[
\operatorname{Cov}(X_i,X_j)=\frac14.
\]

Therefore:

\[
\begin{aligned}
\operatorname{Var}(S)
&=\frac n4+
2\binom n2\frac14\\
&=\frac n4+\frac{n(n-1)}4\\
&=\frac{n^2}{4}.
\end{aligned}
\]

The covariances form the main part of the total variance.

### 5.2. When can Chebyshev be used for a sum?

If we can compute:

\[
\operatorname{Var}(S)
=
\sum_i\operatorname{Var}(X_i)
+
2\sum_{i<j}\operatorname{Cov}(X_i,X_j),
\]

then Chebyshev can be applied:

\[
P(|S-E[S]|\ge t)
\le
\frac{\operatorname{Var}(S)}{t^2}.
\]

Independence is not needed. If covariances are unknown, one can use upper bounds for them, or a coarser bound from the problem structure. One must not silently drop the covariance terms.

## 6. Pairwise independence is not mutual independence

Pairwise independence means every pair \(X_i,X_j\) is independent. Mutual independence requires every subset to also be independent.

For example, take two independent uniform random bits, 0 or 1:

\[
X_1,\ X_2\sim\operatorname{Bernoulli}(1/2)
\]

and set:

\[
X_3=X_1\oplus X_2,
\]

where \(\oplus\) is XOR.

Each variable has probability \(1/2\) of equaling 1. Every pair among the three variables is independent, yet the triple is not mutually independent because:

\[
X_1\oplus X_2\oplus X_3=0
\]

always holds.

The sum \(S=X_1+X_2+X_3\) can only equal 0 or 2:

\[
P(S=0)=\frac14,
\qquad
P(S=2)=\frac34.
\]

If three variables were independent Bernoulli \(1/2\), the sum would follow a binomial distribution with values 0, 1, 2, 3. The two models differ even though every pair of variables is independent.

### 6.1. What is pairwise independence enough for?

Pairwise independence is sufficient to:

- Make every covariance between pairs equal to 0.
- Make the variance of the sum equal to the sum of individual variances.
- Apply Chebyshev to the sum after computing the variance.

But pairwise independence is in general insufficient to:

- Factor the moment-generating function into a product of individual generating functions.
- Directly apply every Chernoff bound intended for mutual independence.
- Conclude the distribution of the sum is binomial.
- Compute the intersection probability of a large group of events as the product of individual probabilities.

When a theorem only requires pairwise independence, the weaker assumption can be used. When a theorem requires mutual independence, it must not be replaced by pairwise independence.

## 7. Recognizing dependence in algorithms

Before using an independence bound, identify which random sources actually generate the random variable.

### 7.1. Two events sharing data

If two indicator variables depend on the same element, they can be correlated.

For example, in a random graph, the indicator variable for a triangle appearing depends on the triangle's three edges. Two triangles sharing an edge have dependent indicator variables, even if edges are generated independently.

### 7.2. Sampling without replacement

When drawing an element from a set without replacement, the composition of the remaining set changes. Selection indicators can be negatively dependent.

For example, if drawing exactly \(k\) elements out of \(n\) elements, the sum of selected indicators always equals \(k\). Because the sum is fixed, the indicators cannot be independent if \(0<k<n\).

### 7.3. Adaptive queries

In a randomized algorithm, the second query may be chosen based on the answer to the first query. Then observed outcomes can depend on history, even if fresh random bits generated at each step are independent.

One must distinguish:

- Are the fresh random bits independent of the past?
- Is the event defined from post-query state independent of earlier events?
- Is the conditional probability of the next step uniformly bounded?

Independence of random bits does not automatically imply independence of all events the algorithm constructs from them.

### 7.4. Sharing a hidden variable

A hidden variable can create dependence across multiple observations.

For example, each algorithm run has a success probability depending on the quality of a shared random configuration. When the configuration is good, many steps easily succeed; when the configuration is bad, many steps struggle to succeed.

Steps may be independent **given the configuration**, yet dependent when viewed from outside because they are jointly influenced by that configuration.

## 8. Graph example: independent edges but dependent triangles

Consider the random graph \(G(n,p)\):

- Each edge is present independently with probability \(p\).
- The indicator variable \(X_e\) for edge \(e\) being present is Bernoulli independent of other edges.

For each vertex triple \(T=\{u,v,w\}\), let \(Y_T=1\) if all three edges forming the triangle are present.

Then:

\[
P(Y_T=1)=p^3.
\]

The total number of triangles is:

\[
Z=\sum_TY_T.
\]

The number of vertex triples is \(\binom n3\), so:

\[
E[Z]=\binom n3p^3.
\]

### 8.1. Two vertex-disjoint triangles

If two triangles share no edge, their indicator variables are independent in the \(G(n,p)\) model, because they depend on disjoint edge sets.

### 8.2. Two triangles sharing one edge

If two distinct triangles share edge \(uv\), their indicator variables both depend on the event that edge \(uv\) is present.

Call the two triangles \(T_1,T_2\). When both appear together, five distinct edges in total are required:

\[
P(Y_{T_1}=1,Y_{T_2}=1)=p^5.
\]

Meanwhile:

\[
P(Y_{T_1}=1)P(Y_{T_2}=1)=p^6.
\]

For \(0<p<1\):

\[
p^5>p^6.
\]

Therefore the covariance is positive:

\[
\operatorname{Cov}(Y_{T_1},Y_{T_2})
=p^5-p^6>0.
\]

### 8.3. Lesson from the example

Edge indicator variables are independent, yet triangle indicator variables are not independent because they can share an edge.

One cannot infer that every quantity constructed from independent variables will also be independent. Transformations and overlapping structures can introduce dependence.

To analyze the number of triangles, one can:

- Compute expectation by linearity.
- Compute variance by classifying triangle pairs according to the number of shared edges.
- Use a dependency graph or specialized inequalities for random graphs when assumptions hold.
- Use bounds for dependent variables proved appropriate for the edge structure.

## 9. Sampling without replacement and negative dependence

Negative dependence often appears in sampling without replacement. When one element is chosen, the likelihood of choosing other elements may decrease.

For example, randomly choose exactly \(k\) elements out of \(n\) elements. Set:

\[
X_i=
\begin{cases}
1,&\text{if element }i\text{ is chosen},\\
0,&\text{otherwise.}
\end{cases}
\]

We have:

\[
\sum_{i=1}^{n}X_i=k
\]

in every outcome. Because the sum is fixed, the variables cannot be independent when \(0<k<n\).

Each element has probability:

\[
P(X_i=1)=\frac kn.
\]

For \(i\ne j\):

\[
P(X_i=1,X_j=1)
=
\frac{k(k-1)}{n(n-1)}.
\]

Comparing with the product of marginal probabilities:

\[
\frac{k(k-1)}{n(n-1)}
\le
\left(\frac kn\right)^2.
\]

Therefore, the two indicators have non-positive covariance.

### 9.1. Independence cannot be applied, yet bounds still exist

Some concentration results still hold for sampling without replacement. For instance, Hoeffding-type theorems for sampling without replacement allow bounding the sum of drawn values without pretending the draws are independent.

Points to remember:

- Sampling without replacement is not independent sampling.
- Independent Chernoff proofs must not be used without an alternative theorem.
- Inequalities proved for sampling without replacement or corresponding negative-dependence structures can be used.

Not every form of "negative correlation" is enough to apply every Chernoff bound. One must verify the exact dependence notion required by the theorem.

## 10. Fix: proving independence from underlying random sources

A good way to handle this is to go back to the base random variables.

Suppose the algorithm takes base random variables:

\[
U_1,U_2,\ldots,U_m.
\]

If the \(U_j\) are independent and each outcome \(X_i\) depends only on a distinct subset of the \(U_j\), we can prove the outcomes are independent when the subsets of random sources are disjoint.

Procedure:

1. List the base random bits, sampling steps, or random choices.
2. Determine which sources each outcome variable depends on.
3. Check whether the source sets intersect.
4. If disjoint and base sources are independent, deduce independence by functional structure.
5. If intersecting, analyze the dependence relationship instead of assuming independence.

### 10.1. Example of two hash evaluations

If two keys are hashed using two independent choices from a hash family, certain collision events may be independent under the chosen model.

But if multiple key pairs share a hash key or the same bucket, collision indicator variables can be dependent. One must determine precisely what type of independence the hash family provides: pairwise independent, \(k\)-wise independent, or a stronger property.

### 10.2. k-wise independence

A family of variables is \(k\)-wise independent if every subset of at most \(k\) variables is mutually independent.

This property lies between pairwise independence and mutual independence:

- \(2\)-wise independence is pairwise independence.
- \(n\)-wise independence of \(n\) variables is mutual independence.
- Intermediate levels of \(k\) may suffice for certain moment bounds or specific algorithm analyses.

For example, to compute the \(r\)-th moment of a sum of indicator variables, \(r\)-wise independence may suffice in certain expansions. Yet one must not deduce arbitrary exponential tail bounds from \(k\)-wise independence with small fixed \(k\).

## 11. Fix: conditioning on a hidden variable

If variables depend because they share a hidden variable \(Z\), we can condition on \(Z\).

Suppose \(X_1,\ldots,X_n\) are conditionally independent given \(Z\). Then:

\[
E[e^{\lambda S}\mid Z]
=
\prod_{i=1}^{n}E[e^{\lambda X_i}\mid Z].
\]

We can apply an independence bound conditionally, provided the assumptions are satisfied after fixing \(Z\).

Then take expectation over \(Z\):

\[
P(S\ge t)
=
E[P(S\ge t\mid Z)].
\]

If the conditional bound holds for every value of \(Z\) and the right-hand side is uniformly bounded by \(\varepsilon\), then:

\[
P(S\ge t)\le\varepsilon.
\]

If the bound depends on \(Z\), one must average that bound; one must not arbitrarily replace a random parameter with its expectation.

### 11.1. Law of total covariance

For two variables \(X,Y\) and a hidden variable \(Z\):

\[
\operatorname{Cov}(X,Y)
=
E[\operatorname{Cov}(X,Y\mid Z)]
+
\operatorname{Cov}(E[X\mid Z],E[Y\mid Z]).
\]

If \(X,Y\) are conditionally independent given \(Z\), the first term equals 0. Yet the second term can still be positive.

That is why variables can be independent when knowing a shared configuration, yet dependent when that configuration is unobserved.

### 11.2. When is conditioning useful?

- Multiple queries share one random configuration.
- An algorithm has a phase that picks a random parameter and then executes multiple steps.
- Data is generated according to a common random environment or distribution.
- A hidden variable explains most of the correlation between events.

Conditioning helps when, after fixing the hidden variable, the dependence structure becomes simple and controllable.

## 12. Fix: using martingales

Independence is not the only path to concentration bounds. Martingales are an important tool when steps depend on history yet have controlled conditional expectations.

A sequence:

\[
M_0,M_1,\ldots,M_n
\]

is a martingale with respect to filtration \(\mathcal F_0,\ldots,\mathcal F_n\) if:

1. \(M_i\) is integrable and determined by information up to step \(i\).
2. \(\mathcal F_i\) contains the information of \(\mathcal F_{i-1}\).
3. The conditional expectation satisfies:

\[
E[M_i\mid\mathcal F_{i-1}]=M_{i-1}.
\]

The difference:

\[
D_i=M_i-M_{i-1}
\]

is called a martingale difference. The differences are usually not independent, yet have conditional expectation 0.

### 12.1. Azuma–Hoeffding inequality

If \(M_i\) is a martingale and:

\[
|D_i|\le c_i
\]

almost surely, then:

\[
\boxed{
P(M_n-M_0\ge t)
\le
\exp\left(
-\frac{t^2}{2\sum_{i=1}^{n}c_i^2}
\right).
}
\]

Two-sided bound:

\[
P(|M_n-M_0|\ge t)
\le
2\exp\left(
-\frac{t^2}{2\sum_i c_i^2}
\right).
\]

This is a bound for dependent steps that have a martingale structure and bounded differences. There is no need to assume the differences are independent.

### 12.2. Example: data exposure process

Suppose an algorithm receives a random structure consisting of many components. We reveal one component at a time and set:

\[
M_i=E[f(X)\mid\mathcal F_i],
\]

where \(f(X)\) is the quantity to analyze and \(\mathcal F_i\) is the information revealed after \(i\) steps.

By definition of conditional expectation, \(M_i\) forms a martingale. If revealing one component changes the conditional expectation by at most \(c_i\), Azuma–Hoeffding can be applied.

This technique is frequently used in randomized algorithm analysis, random graphs, and sequential construction processes.

### 12.3. Freedman's inequality

When martingale differences are bounded and information about the sum of conditional variances is available, Freedman can give a sharper bound than Azuma.

The predictable variance quantity is:

\[
V_n=\sum_{i=1}^{n}
E[D_i^2\mid\mathcal F_{i-1}].
\]

The common bound form controls the probability that \(M_n-M_0\) exceeds \(t\) while \(V_n\) does not exceed a threshold \(v\). Conditions and constants must be taken accurately from the version of the theorem being applied.

One must not substitute Freedman with an independent Chernoff formula; it is a martingale theorem with its own assumptions.

## 13. Fix: bounded differences

Sometimes output variables depend on one another, yet the entire outcome is a function of independent random inputs.

Suppose:

\[
f=f(U_1,\ldots,U_m),
\]

where the \(U_i\) are independent. If changing \(U_i\) alone, keeping the other variables fixed, changes the value of \(f\) by at most \(c_i\), then \(f\) satisfies the bounded differences condition.

McDiarmid's inequality gives:

\[
\boxed{
P(f-E[f]\ge t)
\le
\exp\left(
-\frac{2t^2}{\sum_{i=1}^{m}c_i^2}
\right).
}
\]

Two-sided bound:

\[
P(|f-E[f]|\ge t)
\le
2\exp\left(
-\frac{2t^2}{\sum_i c_i^2}
\right).
\]

### 13.1. Difference from Hoeffding

Hoeffding is usually applied directly to a sum of bounded independent variables.

McDiarmid applies to a function that may contain mutually dependent output components, provided:

- The base inputs \(U_i\) are independent.
- Each input has a bounded influence on the function \(f\).

Therefore, we do not need to prove the output indicator variables are independent. We need to prove independence of the input sources and bound the influence of each source.

### 13.2. Example: number of edges of a random graph

In the graph \(G(n,p)\), edge indicator variables are independent. A quantity such as the number of edges is a sum of independent indicators, so Chernoff or Hoeffding can be used.

If examining a more complex quantity such as the number of connected components, component indicators can be strongly dependent. Instead of trying to treat them as independent, one can view the number of connected components as a function of edge indicator variables and study the impact of changing one edge.

If changing one edge changes the number of connected components by at most one unit, one can check the bounded differences condition over the independent edge variables and apply McDiarmid.

One must identify the quantity \(f\) and the maximum change precisely; not every graph property has small influence constants.

## 14. Fix: exploiting negative dependence or special structure

Some families of dependent variables still satisfy concentration inequalities similar to the independent case.

### 14.1. Negative association

A family of variables has negative association if increasing functions on disjoint index sets have non-positive covariance, under the formal definition of this property.

Intuition: when one group of variables takes large values, another disjoint group tends to take smaller values.

Some sampling-without-replacement processes and certain distribution models with negative dependence structure satisfy this property. With the right assumptions, Chernoff-type bounds can be applied to the sum.

However:

- Non-positive pairwise covariance does not necessarily prove negative association.
- Not every negatively dependent system satisfies every independence-like bound.
- One must cite the exact theorem and verify the model satisfies its definition.

### 14.2. Dependency graph

A dependency graph describes which pairs of variables can depend directly. If two vertex sets of the graph have no edges connecting them, the corresponding variable groups may be independent under the dependency-graph definition being used.

This structure is useful when each variable depends only on a local data region.

For example:

- Triangle indicator variables depend on the edges forming the triangle.
- Two triangles can depend on each other if they share an edge.
- Two edge-disjoint triangles are independent in the independent-edge model.

From a dependency graph, theorems such as Janson's or bounds for sums of locally dependent variables can give useful tail probabilities. Each theorem has its own conditions on the dependency graph, marginal probabilities, and how events intersect; there is no single universal formula for every dependency graph.

### 14.3. Grouping into blocks

If variables have strong dependence within blocks yet the blocks are independent of one another, we can:

1. Group the variables into blocks.
2. Sum the contributions of each block.
3. Bound the value range or moments of each block sum.
4. Apply an independence bound to the block sums if they are genuinely independent.

This approach can make the bound weaker because each block has a wider value range, yet it remains valid.

## 15. Comparing tools by assumption

| Tool | Main assumption | Independence between components needed? |
|---|---|---|
| Linearity of expectation | Expectations exist | No |
| Union bound | Measurable events | No |
| Markov | Non-negative variable, finite expectation | No |
| Chebyshev | Finite variance | No |
| Variance sum formula | Must include all covariances | No; independence is a special case |
| Classical Chernoff | Sum of independent Bernoullis or suitable alternative assumption | Yes, in the classical version |
| Hoeffding for sums | Independent and bounded variables | Yes |
| Azuma–Hoeffding | Martingale, bounded differences | Does not need independent differences |
| McDiarmid | Independent base inputs, bounded influence per input | Needs independence of base inputs |
| Bounds for negative association | Must prove exact negative-association property | Does not need full independence |
| Dependency graph bounds | Must prove local dependence structure and theorem assumptions | Does not need full independence |

This table is a guide for choosing tools, not a replacement for the exact theorem statement. When using an inequality, state clearly the variables, thresholds, parameters, and assumptions.

## 16. Checklist before applying an independence bound

The following procedure can be used for an algorithm problem.

### Step 1: Define the random variables

Write clearly which event each variable represents. Avoid vague descriptions like "each step succeeds."

### Step 2: Identify sources of randomness

List the random bits, sampling steps, permutations, edges, or choices generated.

### Step 3: Check independence

For each pair of variables, determine whether they share a source of randomness or data. Then check mutual independence if the theorem requires it.

### Step 4: Determine the level of independence

Distinguish:

- Mutual independence.
- Pairwise independence.
- \(k\)-wise independence.
- Conditional independence.
- Negative association.
- Local dependence via a dependency graph.

Do not replace a strong assumption with a weaker one without a supporting theorem.

### Step 5: Choose the right bound

- Only expectation needed: use linearity.
- Need probability that one of many errors occurs: union bound.
- Have a non-negative sum variable and expectation: Markov.
- Have total variance or covariances: Chebyshev.
- Have bounded independent variables: Hoeffding.
- Have sum of independent Bernoullis: Chernoff.
- Have a martingale and bounded differences: Azuma or Freedman.
- Have independent inputs and bounded influence: McDiarmid.
- Have negative or local dependence: find the corresponding specialized theorem.

### Step 6: Check parameters

Ensure:

- Expectation is the expectation of the exact sum variable.
- Variance includes covariances.
- Threshold lies in the theorem's domain.
- Variables have the required value range or moments.
- Conditional probabilities are computed over the right history.

### Step 7: State a conditional conclusion

A good conclusion should state clearly:

- What the probability bound is.
- Which random model it applies to.
- Which independence or dependence assumption it rests on.
- Which quantity is bounded: number of errors, number of trials, running time, or memory.
- What would change if the assumption no longer held.

## 17. Examples of choosing the right tool in algorithm analysis

### 17.1. Sum of independent coin flips

An algorithm performs \(n\) independent Bernoulli trials with success probability \(p\). Number of successes:

\[
S=\sum_{i=1}^{n}X_i.
\]

Here the variables are mutually independent, so:

\[
E[S]=np
\]

and Chernoff can be used to bound the probability that \(S\) deviates far from \(np\).

### 17.2. Drawing exactly k elements from n elements

Set \(X_i=1\) if element \(i\) is chosen. We know:

\[
\sum_iX_i=k.
\]

The variables are dependent because the sum is fixed. One can compute expectation and covariance directly, or use theorems for sampling without replacement. Do not apply independent Chernoff mechanically.

### 17.3. Number of triangles in a random graph

Edges are independent, yet triangle indicator variables can share an edge. We can compute expectation by linearity, compute variance through triangle pairs, and use dependency-graph tools or random-graph theorems.

### 17.4. Number of connected components

Indicator variables for a vertex belonging to a component are not independent. However, the number of components is a function of the independent edge variables in the \(G(n,p)\) model. If changing one edge changes the component count by at most one, bounded differences can be an appropriate direction.

### 17.5. Adaptive algorithm with conditional success probability

Suppose at step \(i\), the algorithm has conditional success probability at least \(p\), regardless of failure history. Let \(F_i\) be the event of failing at step \(i\). Then:

\[
P(F_i\mid F_1,\ldots,F_{i-1})\le1-p.
\]

It follows that:

\[
P(F_1\cap\cdots\cap F_k)\le(1-p)^k.
\]

Trials do not need to be completely independent; the conditional bound suffices to bound the probability of not yet succeeding. This is an example showing one must examine the actual probability structure rather than merely asking whether variables are independent.

## 18. Common mistakes

- **Adding marginal probabilities and then using Chernoff.** The expected sum may be right, yet Chernoff also needs independence or an alternative assumption.
- **Confusing linearity of expectation with independence.** \(E[\sum X_i]=\sum E[X_i]\) always holds when expectations exist.
- **Using the product of probabilities for dependent events.** The intersection-equals-product formula only holds when events are independent under the required condition.
- **Ignoring covariances.** The variance of a sum must include the \(2\operatorname{Cov}(X_i,X_j)\) terms.
- **Thinking pairwise independence suffices for every bound.** It may suffice to add variances, yet does not automatically permit factoring moment-generating functions like mutual independence.
- **Seeing an independent random source and concluding outputs are independent.** Multiple outputs can share one source or one piece of data.
- **Confusing conditional independence with unconditional independence.** Knowing a hidden variable can make variables conditionally independent while remaining correlated unconditionally.
- **Thinking dependence always weakens bounds in the same way.** Positive, negative, and local dependence have different effects.
- **Using the union bound and then requiring events to be independent.** The union bound does not need independence.
- **Using Chebyshev while skipping how variance is computed.** Chebyshev does not need independence, yet variance must be right.
- **Using Hoeffding just because variables are bounded.** The classical version for sums also requires independence.
- **Applying martingales without defining the filtration.** Past information must be specified and the conditional expectation proved.
- **Applying McDiarmid to dependent inputs.** Base input variables must be proved independent and per-variable influence bounded.
- **Calling any negative correlation negative association.** That is a stronger property than non-positive pairwise covariance.
- **Using a dependency graph without proving independence between non-adjacent groups.** The graph must actually describe dependence under the theorem's definition.
- **Replacing a random parameter with its expectation.** Conditional bounds depending on a hidden variable must be averaged properly.
- **Ignoring adaptivity.** Results from previous steps can alter the distribution of later steps.
- **Reporting a bound as an absolute guarantee.** A probability bound is always tied to a specific error level and random model.

## 19. Self-check exercises

1. Does linearity of expectation require variables to be independent?
2. Does the union bound require events to be independent?
3. State the conditions for applying Markov to a variable \(X\).
4. What information does Chebyshev require?
5. Write the variance formula for the sum \(S=\sum_iX_i\).
6. Why cannot covariances be dropped when variables are dependent?
7. In the counterexample \(X_i=Z\), with \(Z\sim\operatorname{Bernoulli}(1/2)\), what values does the sum \(S\) take?
8. What is the variance of the sum in the perfectly correlated counterexample?
9. Distinguish pairwise independence and mutual independence.
10. Why can triangle indicator variables be dependent even when edges in \(G(n,p)\) are independent?
11. What kind of dependence does sampling without replacement create among element-selection indicators?
12. When can conditioning on a hidden variable be used?
13. How does a martingale differ from a sequence of independent variables?
14. Where does McDiarmid require independence?
15. What type of dependence does a dependency graph help describe?
16. If only each variable's expectation \(p_i\) is known, can one conclude the probability the sum exceeds a threshold using Chernoff?
17. If variables are conditionally independent given \(Z\), does that guarantee they are unconditionally independent?
18. Why does simulation not replace checking a theorem's assumptions?

**Suggested answers**

1. No. It only requires the expectations to exist.
2. No.
3. \(X\ge0\), finite expectation, and threshold \(t>0\).
4. Expectation, finite variance, and deviation threshold \(t>0\).
5. \(\operatorname{Var}(S)=\sum_i\operatorname{Var}(X_i)+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)\).
6. Because variables may rise or fall together; covariances can constitute most of the total variance.
7. \(S=0\) or \(S=n\), each with probability \(1/2\).
8. \(n^2/4\).
9. Pairwise only requires every pair to be independent; mutual requires every subset to be mutually independent.
10. Two triangles can share an edge, so their indicator variables both depend on the state of that edge.
11. Typically negative dependence; the sum of indicators equals the exact number of drawn elements.
12. When a hidden variable explains dependence and after fixing it, the variables become independent or easier to analyze.
13. A martingale only requires the expectation of the next step conditioned on the past to equal the current value; steps do not need to be independent.
14. Base inputs must be independent; the output function has bounded influence when changing each input.
15. Local dependence among variables; groups without connecting edges must be independent under the dependency-graph definition used.
16. No. Independence or an alternative dependence assumption of the bound is needed.
17. No. A shared hidden variable can create unconditional correlation.
18. Because finitely many samples do not prove independence or guarantee an inequality holds for the model.

## 20. Key takeaways

Do not apply independence bounds merely because variables have the same distribution or because we know the marginal probability of each variable.

Key results:

\[
E\left[\sum_iX_i\right]=\sum_iE[X_i]
\]

holds without needing independence;

\[
P\left(\bigcup_iA_i\right)\le\sum_iP(A_i)
\]

also does not need independence;

\[
\operatorname{Var}\left(\sum_iX_i\right)
=
\sum_i\operatorname{Var}(X_i)
+
2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\]

must include covariances.

Classical Chernoff and Hoeffding usually require independence; if data is dependent, look for suitable structures such as conditional independence, martingales, bounded differences, negative association, or dependency graphs. Always identify the source of randomness, dependence relationships, theorem assumptions, and the quantity actually being bounded before concluding about error probability or running time.
