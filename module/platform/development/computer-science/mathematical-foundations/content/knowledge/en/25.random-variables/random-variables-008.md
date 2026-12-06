# Indicator random variables and counting events

When an experiment has multiple events that can occur, we often want to know how many of those events occurred. Examples: how many requests are processed successfully, how many servers are active, how many pairs of people share a birthday, or how many bins remain empty after distributing objects.

A very useful representation is assigning each event an **indicator random variable**: equal to 1 if the event occurs and 0 if not. When we sum the indicator variables, we obtain the number of events that occurred. This way of writing helps compute expectations using linearity, even when the events are dependent on one another; at the same time, it allows analyzing variance through covariance.

## 1. From events to random variables

### 1.1. Events in the sample space

A random experiment has a sample space \(\Omega\). Each outcome \(\omega\in\Omega\) describes a possible realization. An event \(A\) is a subset of \(\Omega\):

\[
A\subseteq\Omega.
\]

Event \(A\) occurs when the observed outcome \(\omega\) belongs to \(A\).

For example, roll a fair die:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

The event of rolling an even number:

\[
A=\{2,4,6\}.
\]

We have \(P(A)=3/6=1/2\).

### 1.2. Random variables

A random variable is a function that assigns a numerical value to each outcome of the experiment:

\[
X:\Omega\rightarrow\mathbb{R}.
\]

The value of \(X\) is unknown before the experiment takes place, because it depends on the random outcome. After observing the outcome \(\omega\), we know the value \(X(\omega)\).

For example, if rolling a die and setting \(X\) equal to the number of pips shown, then \(X\) takes one of the values 1 through 6.

### 1.3. Indicator random variables

For an event \(A\), the **indicator variable** of A is denoted \(\mathbf{1}_A\) or \(I_A\), defined as:

\[
\boxed{
I_A(\omega)=
\begin{cases}
1,&\omega\in A,\\
0,&\omega\notin A.
\end{cases}
}
\]

An indicator variable has only two values:

- 1 if the event occurs.
- 0 if the event does not occur.

Therefore, \(I_A\) is a Bernoulli random variable with parameter \(p=P(A)\).

### 1.4. Example: even-number indicator

Roll a die and let \(A\) be the event of rolling an even number. Then:

| Outcome \(\omega\) | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|
| \(I_A(\omega)\) | 0 | 1 | 0 | 1 | 0 | 1 |

If the outcome is 4 then \(I_A=1\); if the outcome is 5 then \(I_A=0\).

## 2. Basic properties of indicator variables

### 2.1. Bernoulli distribution

Set \(p=P(A)\). Because \(I_A\) only takes 0 or 1:

\[
P(I_A=1)=p,\qquad P(I_A=0)=1-p.
\]

This is precisely the Bernoulli distribution:

\[
I_A\sim\operatorname{Bernoulli}(p).
\]

### 2.2. Square of an indicator variable

Because \(I_A\) only takes 0 and 1,

\[
0^2=0,\qquad1^2=1.
\]

Therefore:

\[
\boxed{I_A^2=I_A.}
\]

This identity holds for every outcome of the experiment, not just in expectation.

### 2.3. Indicator variable of the complementary event

The complementary event \(A^c\) occurs precisely when A does not occur. Therefore:

\[
\boxed{I_{A^c}=1-I_A.}
\]

If A occurs, the right-hand side equals 0; if A does not occur, the right-hand side equals 1.

### 2.4. Intersection of two events

Two events A and B occur together when both indicator variables equal 1. Therefore:

\[
\boxed{I_{A\cap B}=I_AI_B.}
\]

Multiplication acts like a logical AND on the two values 0 and 1.

### 2.5. Union of two events

The event \(A\cup B\) occurs if at least one of A or B occurs. We have:

\[
\boxed{I_{A\cup B}=I_A+I_B-I_AI_B.}
\]

If both occur together, the sum \(I_A+I_B\) equals 2 so we must subtract 1 for the result to remain 1. If only one event occurs, the sum is already 1; if neither occurs, the expression equals 0.

### 2.6. Multiple events

For events \(A_1,\ldots,A_n\):

\[
I_{\cap_{i=1}^{n}A_i}=\prod_{i=1}^{n}I_{A_i}.
\]

The indicator variable of the union can be written:

\[
I_{\cup_{i=1}^{n}A_i}
=1-\prod_{i=1}^{n}(1-I_{A_i}).
\]

These formulas turn operations on events into algebraic operations on 0–1 indicator variables.

## 3. Expectation of an indicator variable

### 3.1. Direct calculation

With \(I_A\sim\operatorname{Bernoulli}(p)\):

\[
\begin{aligned}
E[I_A]
&=0\cdot P(I_A=0)+1\cdot P(I_A=1)\\
&=0\cdot(1-p)+1\cdot p\\
&=p.
\end{aligned}
\]

Since \(p=P(A)\), we have the important result:

\[
\boxed{E[I_A]=P(A).}
\]

The expectation of an indicator variable is the probability that the corresponding event occurs.

### 3.2. Intuitive meaning

If we repeat the experiment very many times and record 1 when A occurs, 0 when A does not occur, the average of the indicator values will approach the probability of A by the law of large numbers under appropriate conditions.

For example, if the probability that a request is processed successfully is 0.9, the success indicator has expectation 0.9. This does not mean a specific request succeeds “0.9 times”; it describes the long-run average of the sequence of 0 and 1 values.

### 3.3. Variance

Because \(I_A^2=I_A\):

\[
E[I_A^2]=E[I_A]=p.
\]

Variance:

\[
\begin{aligned}
\operatorname{Var}(I_A)
&=E[I_A^2]-(E[I_A])^2\\
&=p-p^2\\
&=\boxed{p(1-p)}.
\end{aligned}
\]

The variance is largest when \(p=1/2\), equal to \(1/4\). If \(p=0\) or \(p=1\), the indicator variable is no longer random and the variance equals 0.

## 4. Representing event counts by a sum of indicator variables

### 4.1. Number of events occurring

Let \(A_1,A_2,\ldots,A_n\) be events. Set:

\[
\boxed{
N=\sum_{i=1}^{n}I_{A_i}.
}
\]

For each outcome of the experiment, each event that occurs contributes 1 to the sum; each event that does not occur contributes 0. Therefore N equals the exact number of events that occurred.

N takes integer values:

\[
N\in\{0,1,\ldots,n\}.
\]

### 4.2. Example: number of tests passed

A student takes 5 tests. Let \(A_i\) be the event that the i-th test meets the requirement. Set:

\[
N=I_{A_1}+I_{A_2}+I_{A_3}+I_{A_4}+I_{A_5}.
\]

If the results are respectively Pass, Fail, Pass, Pass, Fail, then:

\[
N=1+0+1+1+0=3.
\]

N is precisely the number of tests passed.

### 4.3. Event occurring exactly once

If we want to indicate the event that exactly one among \(A_1,\ldots,A_n\) occurs, we can write:

\[
I_{\{N=1\}}.
\]

Another expression is:

\[
\boxed{
I_{\{N=1\}}
=\sum_{i=1}^{n}
I_{A_i}\prod_{j\ne i}(1-I_{A_j}).
}
\]

Each term equals 1 when event \(A_i\) occurs and all remaining events do not occur. At an outcome where exactly one event occurs, exactly one term equals 1.

### 4.4. Event occurring at least once

Indicator of the event that at least one \(A_i\) occurs:

\[
\boxed{
I_{\{N\geq1\}}
=1-\prod_{i=1}^{n}(1-I_{A_i}).
}
\]

This is the indicator variable of the union:

\[
I_{\cup_i A_i}=I_{\{N\geq1\}}.
\]

Note that \(N\) and \(I_{\{N\geq1\}}\) are two different variables. If three events occur simultaneously, N equals 3 while the “at least one” indicator still equals 1.

## 5. Expected number of events: linearity

### 5.1. General formula

With:

\[
N=\sum_{i=1}^{n}I_{A_i},
\]

linearity of expectation gives:

\[
\begin{aligned}
E[N]
&=E\left[\sum_{i=1}^{n}I_{A_i}\right]\\
&=\sum_{i=1}^{n}E[I_{A_i}]\\
&=\sum_{i=1}^{n}P(A_i).
\end{aligned}
\]

Therefore:

\[
\boxed{
E[N]=\sum_{i=1}^{n}P(A_i).
}
\]

### 5.2. Independence is not needed

This is one of the most important applications of indicator variables: **linearity of expectation does not require the events to be independent**.

The events can depend strongly on each other. As long as the probability of each individual event can be determined, we can still sum them to compute the expected number of events that occur.

Independence will be needed for some simpler distribution or variance formulas, but is not needed to compute the expectation of a sum.

### 5.3. Example: number of successful requests

A system receives 4 requests. The success probabilities of each request are respectively:

\[
0.95,\quad0.90,\quad0.80,\quad0.75.
\]

Set \(I_i=1\) if request i succeeds and 0 if it fails. Number of successful requests:

\[
N=I_1+I_2+I_3+I_4.
\]

Expectation:

\[
\begin{aligned}
E[N]
&=0.95+0.90+0.80+0.75\\
&=\boxed{3.40}.
\end{aligned}
\]

In the long run, the system processes 3.4 requests successfully per group of 4 requests on average. No assumption that the requests are independent is needed for this result.

### 5.4. Expectation is not necessarily an integer

N always takes integer values, but \(E[N]\) can be a real number. The value 3.4 does not describe a specific single run; it is the probability-weighted average of all possible outcomes.

## 6. Distribution of a sum of indicator variables

### 6.1. When indicators are independent with the same probability

If \(I_1,\ldots,I_n\) are independent and:

\[
P(I_i=1)=p
\]

for all i, then:

\[
N=\sum_{i=1}^{n}I_i
\]

has a binomial distribution:

\[
\boxed{N\sim\operatorname{Binomial}(n,p).}
\]

Probability that exactly k events occur:

\[
\boxed{
P(N=k)=\binom nk p^k(1-p)^{n-k}.
}
\]

There are \(\binom nk\) ways to choose k indicators equal to 1; each configuration has probability \(p^k(1-p)^{n-k}\) by independence.

### 6.2. When probabilities differ

If the indicators are independent but:

\[
P(I_i=1)=p_i
\]

are not necessarily equal, the sum N has a Poisson binomial distribution.

Expectation:

\[
E[N]=\sum_{i=1}^{n}p_i.
\]

Variance:

\[
\operatorname{Var}(N)=\sum_{i=1}^{n}p_i(1-p_i),
\]

because the indicators are independent so the covariances equal 0.

One cannot use the binomial formula with a single common p if the success probabilities differ, unless a justified transformation or approximation is made.

### 6.3. When indicators are dependent

If the events are dependent, the sum N is still defined and the expectation formula still holds:

\[
E[N]=\sum_iP(A_i).
\]

However, the distribution of N is usually no longer binomial or Poisson binomial. To find \(P(N=k)\), one must model the dependence or use appropriate probability rules.

## 7. Variance of the number of events

### 7.1. Expanding the square

With:

\[
N=\sum_{i=1}^{n}I_i,
\]

we have:

\[
N^2=\left(\sum_iI_i\right)^2
=\sum_iI_i^2+2\sum_{i<j}I_iI_j.
\]

Since \(I_i^2=I_i\):

\[
E[N^2]=\sum_iP(A_i)
+2\sum_{i<j}P(A_i\cap A_j).
\]

Then:

\[
\operatorname{Var}(N)=E[N^2]-(E[N])^2.
\]

### 7.2. Variance formula via covariance

Written compactly using covariance:

\[
\boxed{
\operatorname{Var}(N)
=\sum_{i=1}^{n}\operatorname{Var}(I_i)
+2\sum_{i<j}\operatorname{Cov}(I_i,I_j).
}
\]

For indicator variables:

\[
\operatorname{Var}(I_i)=p_i(1-p_i),
\]

and:

\[
\begin{aligned}
\operatorname{Cov}(I_i,I_j)
&=E[I_iI_j]-E[I_i]E[I_j]\\
&=P(A_i\cap A_j)-p_ip_j.
\end{aligned}
\]

Therefore:

\[
\boxed{
\begin{aligned}
\operatorname{Var}(N)
={}&\sum_i p_i(1-p_i)\\
&+2\sum_{i<j}
\left(P(A_i\cap A_j)-p_ip_j\right).
\end{aligned}
}
\]

### 7.3. Interpreting covariance

- If \(\operatorname{Cov}(I_i,I_j)>0\), the two events tend to occur together or not occur together more than in the independent case with the same marginal probabilities.
- If the covariance is negative, one event occurring tends to make the other event less likely to occur.
- If the covariance equals 0, the two indicator variables are uncorrelated; this is not always sufficient to conclude independence.

Independence implies zero covariance, but the converse is not true in general.

### 7.4. When is the variance just the sum of variances?

If the indicators are pairwise independent, all covariances equal 0. Then:

\[
\boxed{
\operatorname{Var}(N)=\sum_i p_i(1-p_i).
}
\]

To compute the variance of a sum, pairwise independence is sufficient. To conclude that the entire distribution of the sum has the Poisson binomial form, we need the indicators to be mutually independent.

## 8. Example: number of successes in trials

### 8.1. Independent trials with the same probability

A device performs 10 independent trials. Each trial succeeds with probability \(p=0.8\). Let N be the number of successful trials.

\[
N\sim\operatorname{Binomial}(10,0.8).
\]

Expectation:

\[
E[N]=10\cdot0.8=8.
\]

Variance:

\[
\operatorname{Var}(N)=10\cdot0.8\cdot0.2=1.6.
\]

Standard deviation:

\[
\sigma_N=\sqrt{1.6}\approx1.265.
\]

### 8.2. Probability of exactly 8 successes

\[
\begin{aligned}
P(N=8)
&=\binom{10}{8}(0.8)^8(0.2)^2\\
&\approx0.3020.
\end{aligned}
\]

Having expectation equal to 8 does not mean the probability that N equals 8 is 1. Expectation is the mean of the distribution; the probability at a specific value needs to be computed separately.

### 8.3. Trials with unequal probabilities

If 10 trials are independent but the success probabilities are \(p_1,\ldots,p_{10}\) respectively, the expectation is still:

\[
E[N]=\sum_{i=1}^{10}p_i.
\]

The variance is also the sum of \(p_i(1-p_i)\) due to independence. However, the simple binomial probability formula no longer applies with a single common p.

## 9. Example: counting the number of birthday-matching pairs

### 9.1. Defining indicators per pair

Suppose there are \(n\) people, and ignoring leap years, assume each person's birthday is independent and uniformly distributed over 365 days.

For each pair of people \(i<j\), define:

\[
I_{ij}=
\begin{cases}
1,&\text{if person }i\text{ and }j\text{ share a birthday},\\
0,&\text{if they have different birthdays}.
\end{cases}
\]

Number of birthday-matching pairs:

\[
\boxed{
N=\sum_{1\leq i<j\leq n}I_{ij}.
}
\]

There are \(\binom n2\) pairs of people.

### 9.2. Expectation

For each pair:

\[
P(I_{ij}=1)=\frac1{365}.
\]

By linearity of expectation:

\[
\begin{aligned}
E[N]
&=\sum_{i<j}E[I_{ij}]\\
&=\binom n2\frac1{365}.
\end{aligned}
\]

Thus:

\[
\boxed{E[N]=\frac{n(n-1)}{2\cdot365}.}
\]

It is not necessary to assume all pairwise indicators are independent to compute this expectation.

### 9.3. Example with 23 people

With \(n=23\):

\[
\binom{23}{2}=253,
\]

so:

\[
E[N]=\frac{253}{365}\approx0.693.
\]

This means the average number of birthday-matching pairs is about 0.693 across groups of 23 people sampled under the stated assumptions.

### 9.4. Do not confuse expected number of pairs with probability of at least one pair

\[
E[N]\approx0.693
\]

does not mean the probability of having at least one birthday-matching pair equals 69.3%. N can equal 0, 1, 2, or more; expectation sums the values weighted by probability.

The probability of having at least one birthday-matching pair is:

\[
P(N\geq1)=1-P(N=0).
\]

In the uniform and independent birthday model, for \(n\leq365\):

\[
P(N=0)=\frac{365\cdot364\cdots(365-n+1)}{365^n}.
\]

Therefore:

\[
P(N\geq1)
=1-\prod_{j=0}^{n-1}\left(1-\frac j{365}\right).
\]

This is a different quantity from \(E[N]\).

## 10. Example: number of empty bins in the occupancy problem

### 10.1. Model

There are \(n\) balls dropped independently into \(m\) bins. Each ball chooses a bin with probability \(1/m\). Set \(I_j=1\) if bin j is empty and 0 if bin j has at least one ball.

Number of empty bins:

\[
N_0=\sum_{j=1}^{m}I_j.
\]

### 10.2. Probability a bin is empty

A ball does not fall into bin j with probability \(1-1/m\). Because the balls are distributed independently:

\[
P(I_j=1)=\left(1-\frac1m\right)^n.
\]

### 10.3. Expected number of empty bins

\[
\begin{aligned}
E[N_0]
&=\sum_{j=1}^{m}E[I_j]\\
&=m\left(1-\frac1m\right)^n.
\end{aligned}
\]

Therefore:

\[
\boxed{
E[N_0]=m\left(1-\frac1m\right)^n.
}
\]

The result does not require the indicators “bin j is empty” to be independent. In fact, they are dependent because the balls are distributed independently yet each ball goes into only one bin.

### 10.4. Covariance between two empty bins

For two distinct bins i and j, for both to be empty, every ball must avoid both bins. The probability:

\[
P(I_i=1,I_j=1)=\left(1-\frac2m\right)^n
\]

when \(m\geq2\).

Set:

\[
q=\left(1-\frac1m\right)^n.
\]

Covariance:

\[
\operatorname{Cov}(I_i,I_j)
=\left(1-\frac2m\right)^n-q^2.
\]

For \(n>0\) and \(m\geq2\), this expression is non-positive, showing that one bin being empty decreases the likelihood that another bin is also empty in a model with a fixed number of balls.

### 10.5. Variance of the number of empty bins

Since the indicators have the same probability q:

\[
\begin{aligned}
\operatorname{Var}(N_0)
={}&m q(1-q)\\
&+m(m-1)
\left[
\left(1-\frac2m\right)^n-q^2
\right].
\end{aligned}
\]

The factor \(m(m-1)\) appears because the variance formula has \(2\sum_{i<j}\), and the number of pairs of bins is \(\binom m2\).

## 11. Counting events and probability of at least one event

### 11.1. Two different quantities

With:

\[
N=\sum_i I_{A_i},
\]

we have:

- \(E[N]\): average number of events occurring.
- \(P(N\geq1)\): probability that at least one event occurs.

We always have:

\[
\boxed{P(N\geq1)\leq E[N].}
\]

Because \(N\geq I_{\{N\geq1\}}\) for all outcomes, taking expectations gives the inequality above. This is an instance of Markov's inequality for a non-negative variable at threshold 1.

### 11.2. When the events are independent

If \(A_1,\ldots,A_n\) are independent:

\[
P(N=0)=P(A_1^c\cap\cdots\cap A_n^c)
=\prod_{i=1}^{n}(1-p_i).
\]

Therefore:

\[
\boxed{
P(N\geq1)=1-\prod_{i=1}^{n}(1-p_i).
}
\]

If not independent, one cannot automatically use this product. In that case, one needs to know the intersection probabilities of the complementary events or use inclusion–exclusion, dependence models, or probability bounds.

### 11.3. Union bound

By the union bound:

\[
P(N\geq1)=P\left(\bigcup_iA_i\right)
\leq\sum_iP(A_i)=E[N].
\]

This bound does not require independence. It is often useful when the exact probability is hard to compute while the sum of individual event probabilities is easy to determine.

## 12. Generalizing counting with indicators

### 12.1. Counting elements satisfying a property

Given a set of objects \(x_1,\ldots,x_n\) and a property P. Set:

\[
I_i=I_{\{x_i\text{ satisfies P}\}}.
\]

The number of objects satisfying P is:

\[
N_P=\sum_{i=1}^{n}I_i.
\]

Expectation:

\[
E[N_P]=\sum_{i=1}^{n}P(x_i\text{ satisfies P}).
\]

### 12.2. Counting vertices with degree satisfying a condition

In a random graph, set \(I_v=1\) if vertex v has degree 0 (isolated vertex), and 0 otherwise. Number of isolated vertices:

\[
N_{\text{isolated}}=\sum_{v\in V}I_v.
\]

The expected number of isolated vertices equals the sum of probabilities that each vertex is isolated. If edges are generated independently with probability p in the Erdős–Rényi graph \(G(n,p)\), the probability that a vertex is isolated is:

\[
P(I_v=1)=(1-p)^{n-1}.
\]

Therefore:

\[
\boxed{
E[N_{\text{isolated}}]=n(1-p)^{n-1}.
}
\]

### 12.3. Counting constraint violations

In software testing, each constraint can be assigned an indicator equal to 1 if violated. The sum of indicators is the number of constraints violated in one run. The expectation of the sum gives the average number of violations, useful when evaluating quality across many random runs.

## 13. Computing programmatically

### 13.1. Representing an indicator

In Python, an indicator can be represented by a Boolean value converted to an integer:

~~~python
def indicator(event_happened):
    return int(bool(event_happened))

outcomes = [True, False, True, True, False]
count = sum(indicator(x) for x in outcomes)

print(count)  # 3
~~~

True is converted to 1 and False to 0. The sum yields the number of true events.

### 13.2. Computing the expected number of events

If the probability of each event is already known:

~~~python
def expected_count(probabilities):
    if any(p < 0 or p > 1 for p in probabilities):
        raise ValueError("probabilities must be between 0 and 1")
    return sum(probabilities)

probabilities = [0.95, 0.90, 0.80, 0.75]
print(expected_count(probabilities))  # 3.4
~~~

The function only sums the marginal probabilities. It does not need independence information because the expectation of a sum is linear.

### 13.3. Variance when indicators are independent

~~~python
def independent_count_variance(probabilities):
    if any(p < 0 or p > 1 for p in probabilities):
        raise ValueError("probabilities must be between 0 and 1")
    return sum(p * (1 - p) for p in probabilities)
~~~

This function is only correct when the indicators are pairwise independent (so that the covariances equal 0). If the events are dependent, one must include the intersection probabilities or covariances.

### 13.4. General variance computation

With the covariance matrix \(\Sigma\) of the indicator vector:

\[
\mathbf{I}=(I_1,\ldots,I_n)^T,
\]

we have:

\[
\boxed{
\operatorname{Var}(N)
=\mathbf{1}^T\Sigma\mathbf{1}.
}
\]

Here \(\mathbf{1}\) is the all-ones vector. This formula sums all variances on the diagonal and twice each covariance off the diagonal.

## 14. Procedure for solving problems using indicator variables

When needing to count the number of objects or events satisfying a condition, follow these steps:

1. **Identify the set of objects:** what events or objects need to be considered?
2. **Define indicators:** set \(I_i=1\) when object i satisfies the condition, and 0 otherwise.
3. **Write the counting sum:** \(N=\sum_i I_i\).
4. **Compute the expectation:** use \(E[N]=\sum_iP(A_i)\), without adding an unstated independence assumption.
5. **If the distribution is needed:** determine whether the indicators are mutually independent and whether their probabilities are equal.
6. **If the variance is needed:** compute each \(p_i(1-p_i)\) and the covariances.
7. **If the probability of at least one is needed:** consider \(P(N\geq1)\), often using the complementary event or inclusion–exclusion.
8. **Check the counting method:** each object must be counted exactly once; if counting pairs, triples, or configurations, identify the unit of counting clearly.

The indicator technique is especially useful when listing all outcomes is very difficult, while the probability of each component event is easy to compute.

## 15. Common mistakes

- **Confusing an indicator variable with a probability:** an indicator variable takes 0 or 1 in each outcome; a probability is a fixed number in \([0,1]\).
- **Thinking \(I_A\) always equals \(P(A)\):** the indicator is a random value, whereas \(P(A)\) is its expectation.
- **Confusing the sum of indicators with the indicator of the union:** \(N\) counts the number of events; \(I_{\cup_iA_i}\) only tells whether there is at least one event.
- **Assuming independence to compute expectation:** linearity of expectation does not require independence.
- **Using the binomial formula when probabilities differ:** a Poisson binomial distribution is needed if the indicators are independent but do not have the same p.
- **Ignoring covariance in variance:** if events are dependent, the variance of the sum has cross terms.
- **Confusing uncorrelated with independent:** zero covariance is not sufficient to conclude independence in general.
- **Confusing pairwise independence with mutual independence:** with more than two variables, these two conditions are different.
- **Equating expectation with the probability of at least one:** \(E[N]\) and \(P(N\geq1)\) are two different quantities.
- **Adding probabilities of non-disjoint events:** to compute the probability of a union, one must avoid double-counting intersections.
- **Counting the wrong unit:** in the birthday problem, the number of matching pairs is not the same as the number of people belonging to matching pairs.
- **Applying the independent-variance formula to the empty-bins problem:** the empty-bin indicators are dependent when the number of balls is fixed.

## 16. Self-check

1. How is an indicator variable \(I_A\) defined?
2. Why is \(I_A^2=I_A\)?
3. Prove \(E[I_A]=P(A)\).
4. What is the variance of a Bernoulli(p) indicator variable?
5. Write the indicator variables of the intersection and union of two events in terms of \(I_A,I_B\).
6. If \(N\) is the number of events occurring among \(A_1,\ldots,A_n\), write N as a sum.
7. Why does \(E[N]=\sum_iP(A_i)\) not require independence?
8. When does N have a binomial distribution?
9. What additional terms does the variance of a sum of indicators have when the events are dependent?
10. Distinguish pairwise independence and mutual independence.
11. Why is \(E[N]\) not \(P(N\geq1)\)?
12. Write the expected number of empty bins when n balls are distributed independently and uniformly into m bins.

**Suggested answers:**

1. \(I_A=1\) if A occurs, and 0 if A does not occur.
2. Because both possible values 0 or 1 satisfy \(x^2=x\).
3. \(E[I_A]=0(1-p)+1p=p=P(A)\).
4. \(p(1-p)\).
5. \(I_{A\cap B}=I_AI_B\), \(I_{A\cup B}=I_A+I_B-I_AI_B\).
6. \(N=\sum_{i=1}^{n}I_{A_i}\).
7. Because linearity of expectation holds for any finite sum of random variables with finite expectations.
8. When the indicators are mutually independent and have the same success probability p.
9. The covariances \(2\sum_{i<j}\operatorname{Cov}(I_i,I_j)\).
10. Pairwise independence checks each pair of variables; mutual independence requires multiplicative factorization for every subset.
11. N can be greater than 1; expectation counts the total number of events, whereas the probability \(N\geq1\) only measures having at least one event.
12. \(E[N_0]=m(1-1/m)^n\).

## 17. Connection to subsequent topics

Indicator variables turn a counting question into a sum of Bernoulli random variables. Thanks to \(E[I_A]=P(A)\) and linearity of expectation, we can compute the average count without knowing the full joint distribution or assuming independence. When variance is needed, covariance tells how the dependence between events affects the variation of the sum.

This technique is used in the birthday problem, occupancy problems, random graphs, system reliability, algorithm testing, and data analysis. It is also the foundation for studying probability inequalities, the law of large numbers, and distribution approximations for sums of many random variables.
