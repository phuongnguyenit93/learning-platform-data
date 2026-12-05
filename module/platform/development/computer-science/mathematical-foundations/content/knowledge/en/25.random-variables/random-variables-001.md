# Random variables as functions from sample outcomes to values

When describing a random experiment, we are often interested in a numerical quantity produced from the outcome of the experiment. For example, when tossing two coins, we may be interested in the number of heads; when inspecting a packet, we may be interested in the transmission latency; when running a randomized algorithm, we may be interested in the number of comparisons performed.

A **random variable** is a mathematical tool that turns each possible outcome of an experiment into a numerical value. Thanks to this, we can use concepts such as probability, distribution, and distribution function to describe the quantity of interest.

## 1. From random experiments to random variables

A random experiment is described by a **sample space** \(\Omega\), which is the set of all possible outcomes. A specific outcome is denoted by \(\omega\in\Omega\).

A **random variable** \(X\) is a function mapping from the sample space to the set of real numbers:

\[
\boxed{X:\Omega\longrightarrow\mathbb{R}}
\]

For each outcome \(\omega\), the function \(X\) assigns a single numerical value \(X(\omega)\). This value may be an integer, a real number, or a numerical quantity suited to the problem.

Points to remember:

- \(\omega\) is the outcome of the experiment.
- \(X\) is the mapping rule from outcomes to values.
- \(X(\omega)\) is the value that the random variable takes when outcome \(\omega\) occurs.

The name “random” comes from the fact that the outcome \(\omega\) is unknown before performing the experiment. Once the outcome has been determined, the value \(X(\omega)\) is also determined by the function \(X\).

## 2. Example: Counting the number of heads when tossing two coins

Toss two coins; each coin can land heads (H) or tails (T). The sample space is:

\[
\Omega=\{HH,HT,TH,TT\}.
\]

Define the random variable \(X\) as the number of heads that appear. Then:

| Outcome \(\omega\) | Value \(X(\omega)\) |
|---|---:|
| HH | 2 |
| HT | 1 |
| TH | 1 |
| TT | 0 |

We can write:

\[
X(HH)=2,\quad X(HT)=1,\quad
X(TH)=1,\quad X(TT)=0.
\]

The random variable \(X\) can only take values in the set:

\[
\operatorname{Range}(X)=\{0,1,2\}.
\]

The two outcomes HT and TH are different in the sample space, but are both mapped to the value 1. This shows that a random variable can group multiple experiment outcomes into the same numerical value.

If the two coins are fair and the tosses are independent, the four outcomes are equally likely. Therefore:

\[
\begin{aligned}
P(X=0)&=P(\{TT\})=\frac14,\\
P(X=1)&=P(\{HT,TH\})=\frac24=\frac12,\\
P(X=2)&=P(\{HH\})=\frac14.
\end{aligned}
\]

The random variable has turned a question about H/T strings into a question about a numerical quantity: the number of heads.

## 3. Random variables define events

For a random variable \(X\), a condition on the value of \(X\) corresponds to a set of outcomes in the sample space. For example:

\[
\{X=x\}
=\{\omega\in\Omega:X(\omega)=x\}.
\]

The notation \(\{X=x\}\) is the event that the random variable takes the value \(x\). Similarly:

\[
\{X\leq x\}
=\{\omega\in\Omega:X(\omega)\leq x\}.
\]

For the two-coin-toss example:

- \(\{X=0\}=\{TT\}\).
- \(\{X=1\}=\{HT,TH\}\).
- \(\{X\geq1\}=\{HH,HT,TH\}\).

Therefore:

\[
P(X\geq1)=P(\{HH,HT,TH\})=\frac34.
\]

In general, if \(S\subseteq\mathbb{R}\), we can consider the event:

\[
\{X\in S\}
=\{\omega\in\Omega:X(\omega)\in S\}.
\]

This is a way to bring a set of values of the random variable back into an event of the experiment. In probability, taking the values belonging to \(S\) backward in this way is called the preimage of the set \(S\) under the function \(X\).

## 4. Probability distribution of a random variable

A random variable tells how values are assigned to outcomes; a **probability distribution** tells how likely those values are to occur.

For a value \(x\), the probability that the random variable takes that exact value is:

\[
\boxed{P(X=x)=P(\{\omega\in\Omega:X(\omega)=x\})}.
\]

In the two-coin example:

| Value \(x\) | \(P(X=x)\) |
|---:|---:|
| 0 | \(1/4\) |
| 1 | \(1/2\) |
| 2 | \(1/4\) |

These probabilities are non-negative and sum to 1:

\[
\sum_{x\in\{0,1,2\}}P(X=x)
=\frac14+\frac12+\frac14=1.
\]

For a discrete random variable with a finite or countable set of values, the function:

\[
p_X(x)=P(X=x)
\]

is called the **probability mass function** (PMF). It satisfies:

\[
p_X(x)\geq0,\qquad
\sum_{x\in\operatorname{Range}(X)}p_X(x)=1.
\]

If a value cannot occur, the probability of that value is 0. We can also define \(p_X(x)=0\) for every real value not belonging to the set of possible values.

## 5. Another example: Indicator variable

A random variable is often used to record whether an event occurs or not. For an event \(A\), the **indicator variable** of A is defined as:

\[
\mathbf{1}_A(\omega)=
\begin{cases}
1,&\omega\in A,\\
0,&\omega\notin A.
\end{cases}
\]

An indicator variable takes only two values, 0 and 1. The probability of taking the value 1 is the probability of event A:

\[
P(\mathbf{1}_A=1)=P(A),
\qquad
P(\mathbf{1}_A=0)=1-P(A).
\]

For example, roll a fair die and set:

\[
X=
\begin{cases}
1,&\text{if the number of pips is greater than 4},\\
0,&\text{if the number of pips is not greater than 4}.
\end{cases}
\]

Then:

\[
P(X=1)=\frac{2}{6}=\frac13,\qquad
P(X=0)=\frac{4}{6}=\frac23.
\]

Indicator variables are useful in algorithms and data analysis, such as recording whether a check succeeds, a request fails, or an element satisfies a condition.

## 6. Basic types of random variables

A common classification is based on the set of values that a random variable can take.

### Discrete random variables

A random variable \(X\) is **discrete** if the set of values it can take is finite or countable. Examples:

- The number of heads in a number of coin tosses.
- The number of requests arriving at a server in a time interval.
- The number of defects appearing in a batch of products.
- The number of comparisons of an algorithm on a randomly chosen input.

For a discrete variable, we can list the values and corresponding probabilities using the PMF.

### Continuous random variables

A continuous model is often used to represent measured quantities such as time, distance, temperature, or capacity. In the case where there is a density function \(f_X\), the probability that the variable takes a value in an interval is computed by an integral:

\[
P(a\leq X\leq b)=\int_a^b f_X(x)\,dx.
\]

For a random variable with a density, the probability of taking a single isolated value is 0:

\[
P(X=x)=0.
\]

Therefore, for a continuous variable, we usually ask for the probability that X lies in an interval rather than the probability that X equals a specific real number. Not every random variable with infinitely many values has a density; there are mixed distributions or other cases that require more advanced models.

### Comparison

| Characteristic | Discrete | Continuous with density |
|---|---|---|
| Set of values | Finite or countable | Usually an interval or uncountable set |
| Probability description | PMF \(p_X(x)\) | Density \(f_X(x)\) |
| Probability at a point | Can be positive | Equal to 0 |
| Probability on an interval | Sum the point probabilities in the interval | Integrate the density over the interval |
| Example | Number of faulty packets | Transmission time of a packet |

Choosing a discrete or continuous model depends on the quantity and the precision needed to describe it. Counts of objects are usually discrete; measured times are usually modeled continuously.

## 7. Cumulative distribution function

For any real random variable \(X\), we define the **cumulative distribution function** (CDF):

\[
\boxed{F_X(x)=P(X\leq x)}.
\]

This function gives the probability that the value of X does not exceed the threshold \(x\). Unlike the PMF, which applies directly only to discrete variables, the CDF is defined for both discrete and continuous variables.

Basic properties of the CDF:

1. \(0\leq F_X(x)\leq1\).
2. \(F_X(x)\) is non-decreasing: if \(a\leq b\), then \(F_X(a)\leq F_X(b)\).
3. \(\lim_{x\to-\infty}F_X(x)=0\).
4. \(\lim_{x\to+\infty}F_X(x)=1\).
5. \(F_X\) is right-continuous.

For \(a<b\), the probability on a half-closed interval is computed by:

\[
P(a<X\leq b)=F_X(b)-F_X(a).
\]

### CDF of the number of heads when tossing two coins

We already have:

\[
P(X=0)=\frac14,\quad
P(X=1)=\frac12,\quad
P(X=2)=\frac14.
\]

Therefore:

\[
F_X(x)=
\begin{cases}
0,&x<0,\\
\frac14,&0\leq x<1,\\
\frac34,&1\leq x<2,\\
1,&x\geq2.
\end{cases}
\]

For example:

\[
P(0<X\leq1)=F_X(1)-F_X(0)
=\frac34-\frac14=\frac12.
\]

This is precisely the probability of having exactly one head.

## 8. The distribution of a random variable depends on the mapping

On the same sample space, we can define many different random variables. Each variable focuses on a different feature of the same experiment outcome.

For example, with two coin tosses:

- \(X\): number of heads.
- \(Y\): number of tails.
- \(Z\): indicator variable for the event that the two tosses give the same face.

We have:

| Outcome | \(X\): number of heads | \(Y\): number of tails | \(Z\): same face |
|---|---:|---:|---:|
| HH | 2 | 0 | 1 |
| HT | 1 | 1 | 0 |
| TH | 1 | 1 | 0 |
| TT | 0 | 2 | 1 |

The variables are related:

\[
X+Y=2.
\]

But they describe different quantities. Identifying the right mapping function is the first step before computing a distribution or probability.

## 9. Random variables in computational models

In computer science, a random experiment can be choosing an input, generating random numbers, sampling data, or observing a system with uncertain behavior. A random variable converts complex outcomes into a quantity that can be analyzed.

For example, an algorithm randomly selects an element as a pivot. Let \(\Omega\) be the set of possible pivot choices, and define \(X(\omega)\) as the number of comparisons needed when choosing pivot \(\omega\). Then X is a random variable representing the cost of the partitioning step.

Similarly:

- Number of attempts until a request succeeds.
- Response time of a query.
- Number of nodes visited in a search algorithm.
- Number of errors in a sampled dataset.

Once we have a random variable, we can study the distribution of costs or outcomes rather than only examining a single specific run. The concepts of expectation, variance, and joint distribution will help analyze further in subsequent topics.

## 10. Representing a random variable in a program

For a finite sample space, we can represent a random variable as a function from each outcome to a numerical value. The following example illustrates tossing two coins with equally likely outcomes:

~~~python
from collections import Counter

sample_space = ["HH", "HT", "TH", "TT"]

def number_of_heads(outcome):
    return outcome.count("H")

values = {
    outcome: number_of_heads(outcome)
    for outcome in sample_space
}

counts = Counter(values.values())
distribution = {
    value: count / len(sample_space)
    for value, count in counts.items()
}

print(values)
print(distribution)
~~~

The resulting distribution is:

~~~text
{0: 0.25, 1: 0.5, 2: 0.25}
~~~

The code uses frequencies on a finite equally likely sample space. If the outcomes are not equally likely, one cannot divide the number of cases by the total number of cases; it is necessary to sum the probabilities of the outcomes mapped to the same value:

\[
P(X=x)=\sum_{\omega:X(\omega)=x}P(\{\omega\}).
\]

For an infinite sample space or a continuous variable, it is usually necessary to describe the distribution using a probability formula, PMF, density, or CDF instead of listing every outcome.

## 11. Procedure for constructing a random variable

When modeling a random quantity, carry out the following:

1. Identify the experiment and the sample space \(\Omega\).
2. State clearly the quantity to be observed or counted.
3. Define the function \(X:\Omega\to\mathbb{R}\) and explain \(X(\omega)\) for a specific outcome.
4. Determine the set of values that X can take.
5. Find the outcomes mapped to each value or each interval of values.
6. Use the probabilities of the outcomes to construct the distribution of X.
7. Check that the sum of probabilities equals 1 and all probabilities are non-negative.

A good model must state clearly the units and meaning of the values. For instance, “response time in milliseconds” is a different random variable from “number of requests completed in one second”, even though both are observed from the same system.

## 12. Common mistakes

- **Confusing a random variable with an experiment outcome:** \(\omega\) is the outcome; \(X(\omega)\) is the numerical value assigned by the function.
- **Thinking a random variable still takes a random value after the experiment is over:** once a specific outcome is known, the value of the function is determined.
- **Assuming every outcome produces a different value:** multiple different outcomes can be mapped to the same value.
- **Confusing the range with the sample space:** the range of X is the image of \(\Omega\) under X and is often smaller or has a different element type.
- **Computing \(P(X=x)\) by miscounting outcomes:** one must collect all outcomes \(\omega\) satisfying \(X(\omega)=x\), then sum their probabilities.
- **Treating a continuous variable as having positive probability at a point:** for a variable with a density, the probability at a point is 0; probability is computed over intervals.
- **Confusing PMF with CDF:** the PMF gives the probability at each discrete value; the CDF gives the cumulative probability \(P(X\leq x)\).
- **Failing to state units:** quantities of time, capacity, or cost need clear units to be interpreted correctly.

## 13. Self-check exercises

**Exercise 1.** Toss a coin three times. Define X as the number of heads. What values can X take?

**Answer:** \(X\in\{0,1,2,3\}\).

**Exercise 2.** Toss two fair coins. Compute the probability \(X=1\), where X is the number of heads.

**Answer:** Two outcomes HT and TH give exactly one head:

\[
P(X=1)=\frac{2}{4}=\frac12.
\]

**Exercise 3.** Roll a fair die and set X equal to 1 if the outcome is even, and 0 if the outcome is odd. Find the distribution of X.

**Answer:**

\[
P(X=1)=\frac{3}{6}=\frac12,\qquad
P(X=0)=\frac{3}{6}=\frac12.
\]

**Exercise 4.** With X being the number of heads when tossing two fair coins, compute \(P(X\leq1)\).

**Answer:**

\[
P(X\leq1)=P(X=0)+P(X=1)
=\frac14+\frac12=\frac34.
\]

**Exercise 5.** An experiment has three outcomes \(\omega_1,\omega_2,\omega_3\) with probabilities \(0.2,0.5,0.3\), respectively. A random variable X is defined by \(X(\omega_1)=1\), \(X(\omega_2)=1\), \(X(\omega_3)=2\). Find the distribution of X.

**Answer:** The first two outcomes are both mapped to 1, so:

\[
P(X=1)=0.2+0.5=0.7,\qquad
P(X=2)=0.3.
\]

**Exercise 6.** If \(F_X(2)=0.8\), what does that mean?

**Answer:** The probability that the random variable X takes a value not exceeding 2 is 0.8, that is, \(P(X\leq2)=0.8\).

A random variable is a function connecting the outcome of an experiment to the numerical quantity to be studied. Once the mapping function and its distribution are determined, we have the foundation to describe, compare, and analyze random phenomena in mathematics as well as computer science.
