# Bernoulli distribution and binary trials

Many situations in computer science can be modeled by a question with only two possibilities: whether a packet is received or lost, whether a request succeeds or fails, whether an element belongs to a target set, or whether a test detects a bug. When the outcome of a trial is represented by 1 for “success” and 0 for “failure”, we have a **Bernoulli random variable**.

The Bernoulli distribution is the simplest discrete probability model. It has one parameter \(p\), representing the probability of success; the probability of failure is \(1-p\). From this model, we can compute the expected value and variance, construct indicator variables for events, and form the foundation for the binomial distribution when repeating many independent trials.

## 1. Binary trials

A binary trial is a trial whose observed outcome is divided into exactly two mutually exclusive categories that cover all possibilities in the model:

- **Success**.
- **Failure**.

The label “success” is merely a convention. It does not necessarily mean something good or beneficial; we can define an incident as the outcome to track and assign the value 1 to it.

Examples:

| Situation | Outcome defined as 1 | Outcome defined as 0 |
|---|---|---|
| Sending a packet | Packet is received | Packet is lost |
| Testing a request | Bug detected | No bug detected |
| Checking an element | Element satisfies condition | Element does not satisfy condition |
| Logging in | Login succeeds | Login fails |
| A server | Server is operational | Server is not operational |

To use the Bernoulli model, we need to clearly specify what a single trial is, the criterion for classifying the two outcomes, and the probability of success under the conditions under consideration.

## 2. Definition of a Bernoulli random variable

A random variable \(X\) has a Bernoulli distribution with parameter \(p\), denoted:

\[
X\sim\operatorname{Bernoulli}(p),
\]

if:

\[
X=
\begin{cases}
1,&\text{with probability }p,\\
0,&\text{with probability }1-p.
\end{cases}
\]

Parameter condition:

\[
\boxed{0\le p\le1}.
\]

Where:

- \(X=1\) represents success.
- \(X=0\) represents failure.
- \(p=P(X=1)\) is the probability of success.
- \(1-p=P(X=0)\) is the probability of failure.

The two probabilities sum to 1:

\[
P(X=0)+P(X=1)=(1-p)+p=1.
\]

This is a discrete distribution because the variable \(X\) takes only two values.

## 3. Probability mass function (PMF)

The probability mass function (PMF) of a Bernoulli variable is:

\[
\boxed{
P(X=x)=
\begin{cases}
p,&x=1,\\
1-p,&x=0,\\
0,&x\notin\{0,1\}.
\end{cases}
}
\]

It can be written compactly as:

\[
\boxed{P(X=x)=p^x(1-p)^{1-x},\quad x\in\{0,1\}.}
\]

The compact expression is only used for \(x=0\) or \(x=1\). For other values, the PMF equals 0.

### 3.1. Probability table

| Value \(x\) | \(P(X=x)\) |
|---:|---:|
| 0 | \(1-p\) |
| 1 | \(p\) |
| Other values | 0 |

For example, if the probability that a packet is received is \(p=0.98\), we have:

\[
P(X=1)=0.98,\qquad P(X=0)=0.02.
\]

### 3.2. Checking for a valid PMF

A PMF must satisfy two conditions:

1. All probability values are non-negative.
2. The sum of probabilities over the entire domain equals 1.

For Bernoulli:

\[
p\ge0,\quad1-p\ge0
\]

since \(0\le p\le1\), and:

\[
\sum_xP(X=x)=P(X=0)+P(X=1)=1.
\]

## 4. Cumulative distribution function (CDF)

The cumulative distribution function (CDF) is defined as:

\[
F_X(x)=P(X\le x).
\]

For a Bernoulli variable:

\[
\boxed{
F_X(x)=
\begin{cases}
0,&x<0,\\
1-p,&0\le x<1,\\
1,&x\ge1.
\end{cases}
}
\]

The CDF is non-decreasing and approaches 0 on the very small side and 1 on the very large side. For a discrete variable, the CDF has a step-function form; at \(x=0\), the function jumps to \(1-p\), and at \(x=1\), the function jumps to 1.

## 5. Expected value of a Bernoulli variable

The expected value represents the probability-weighted average over many observations or according to the theoretical model. For a discrete variable:

\[
E[X]=\sum_xxP(X=x).
\]

Since \(X\) only takes 0 and 1:

\[
\begin{aligned}
E[X]
&=0\cdot P(X=0)+1\cdot P(X=1)\\
&=0\cdot(1-p)+1\cdot p\\
&=\boxed p.
\end{aligned}
\]

Therefore:

\[
\boxed{E[X]=p}.
\]

The expected value of a Bernoulli variable is exactly equal to the probability of success.

### 5.1. Interpretation

Suppose \(X=1\) if a request completes within the deadline and \(X=0\) otherwise. If the probability of completing on time is \(0.9\), then:

\[
E[X]=0.9.
\]

The expected value of 0.9 does not mean a single run can produce the result 0.9. Each run still yields only 0 or 1; 0.9 is the average according to the model.

## 6. Variance and standard deviation

Variance measures the degree of dispersion around the expected value:

\[
\operatorname{Var}(X)=E[(X-E[X])^2].
\]

We also have the formula:

\[
\operatorname{Var}(X)=E[X^2]-(E[X])^2.
\]

For \(X\in\{0,1\}\), we have \(X^2=X\). Therefore:

\[
E[X^2]=E[X]=p.
\]

It follows that:

\[
\begin{aligned}
\operatorname{Var}(X)
&=p-p^2\\
&=\boxed{p(1-p)}.
\end{aligned}
\]

The standard deviation is the square root of the variance:

\[
\boxed{\sigma_X=\sqrt{p(1-p)}}.
\]

### 6.1. When is the variance largest?

Consider the function:

\[
g(p)=p(1-p)=p-p^2.
\]

This is a downward-opening parabola, reaching its maximum at \(p=1/2\). At that point:

\[
\operatorname{Var}(X)=\frac12\left(1-\frac12\right)=\frac14.
\]

The variance is largest when the two outcomes have equal probability. If \(p=0\) or \(p=1\), the outcome is already determined with certainty and the variance is 0.

## 7. Example computing all quantities in full

A service has a probability of successfully processing a request of \(p=0.92\). Let \(X=1\) if the request succeeds and \(X=0\) if it fails.

Probabilities:

\[
P(X=1)=0.92,\qquad P(X=0)=0.08.
\]

Expected value:

\[
E[X]=0.92.
\]

Variance:

\[
\operatorname{Var}(X)=0.92\cdot0.08=0.0736.
\]

Standard deviation:

\[
\sigma_X=\sqrt{0.0736}\approx0.2713.
\]

We can interpret \(0.92\) as the average success rate according to the model, and \(0.0736\) as measuring the variation of the success indicator around the expected value.

## 8. Bernoulli variable as an indicator variable

An important use of the Bernoulli distribution is the **indicator random variable**.

For an event \(A\), define:

\[
\boxed{
\mathbf 1_A=
\begin{cases}
1,&A\text{ occurs},\\
0,&A\text{ does not occur}.
\end{cases}
}
\]

Then:

\[
P(\mathbf 1_A=1)=P(A),
\]

so:

\[
\boxed{\mathbf 1_A\sim\operatorname{Bernoulli}(P(A))}.
\]

Expected value:

\[
\boxed{E[\mathbf 1_A]=P(A)}.
\]

An indicator variable converts a true/false statement into a 0/1 number, helping represent the number of times an event occurs as a sum of random variables.

### 8.1. Error counting example

A system executes \(n\) requests. For the \(i\)-th request, set:

\[
X_i=
\begin{cases}
1,&\text{request }i\text{ fails},\\
0,&\text{request }i\text{ succeeds}.
\end{cases}
\]

The total number of failed requests is:

\[
X=X_1+X_2+\cdots+X_n.
\]

By the linearity of expectation:

\[
E[X]=\sum_{i=1}^{n}E[X_i]
=\sum_{i=1}^{n}P(X_i=1).
\]

This result does not require the \(X_i\) to be independent. If each request has the same failure probability \(q\), then:

\[
E[X]=nq.
\]

Independence is only needed for certain other results, such as deriving the binomial distribution or adding variances without covariance terms.

## 9. Two conventions for success and failure

We can choose which event is assigned the value 1. If \(X\sim\operatorname{Bernoulli}(p)\), the variable representing the opposite outcome:

\[
Y=1-X
\]

has the distribution:

\[
Y\sim\operatorname{Bernoulli}(1-p).
\]

Expected value:

\[
E[Y]=1-p.
\]

Variance:

\[
\operatorname{Var}(Y)=\operatorname{Var}(X)=p(1-p).
\]

For example, if \(X=1\) represents a packet being received with probability 0.98, then \(Y=1-X\) represents a packet being lost with probability 0.02. The two variables only differ in the outcome encoding convention; they describe the same trial.

## 10. Connection to Bernoulli trial sequences

A Bernoulli variable describes **one** binary trial. If \(n\) trials are repeated and the trials are independent, each having the same probability of success \(p\), we have a sequence of independent Bernoulli trials.

Let \(X_i\) be the indicator variable for success on the \(i\)-th trial:

\[
X_i\sim\operatorname{Bernoulli}(p).
\]

The total number of successes:

\[
S_n=X_1+\cdots+X_n
\]

has a binomial distribution:

\[
\boxed{S_n\sim\operatorname{Binomial}(n,p)}.
\]

For \(k=0,1,\ldots,n\):

\[
P(S_n=k)=\binom nkp^k(1-p)^{n-k}.
\]

Expected value and variance:

\[
E[S_n]=np,\qquad
\operatorname{Var}(S_n)=np(1-p).
\]

The binomial distribution is the extension for the number of successes in multiple trials; it should not be confused with the Bernoulli distribution of a single trial.

## 11. When is the Bernoulli model appropriate?

The Bernoulli model is appropriate when:

1. The observed outcome of a single trial is classified into exactly two states.
2. The criteria defining the two states are clear and mutually exclusive.
3. The two states cover all outcomes under consideration.
4. The probability of the assigned state matches the conditions and data of the model.

If the outcome has more than two categories, we may need a categorical distribution. If the outcome is a count, time, or continuous value, another appropriate model should be chosen.

### 11.1. No independence assumption is needed for a single trial

A single Bernoulli variable only needs one event and its probability. Independence only arises when considering relationships between multiple trials or multiple events.

For instance, a request sent once can be modeled using Bernoulli with failure probability \(q\), even if the system has other events that depend on it.

### 11.2. Trials do not necessarily have the same probability

If multiple trials are repeated but the probability of success changes by trial, each variable \(X_i\) can still have a Bernoulli distribution:

\[
X_i\sim\operatorname{Bernoulli}(p_i).
\]

However, the sum of these variables in general does not have a standard binomial distribution with a single common parameter \(p\). If the variables are independent but \(p_i\) differ, the sum has a Poisson-binomial distribution.

## 12. Applications in computer science

### 12.1. Component reliability

Suppose a server operates with probability \(p=0.995\) during an observation interval. Let \(X=1\) if the server operates during that interval, and \(X=0\) otherwise.

\[
X\sim\operatorname{Bernoulli}(0.995).
\]

The expected value is 0.995 and the variance is:

\[
0.995\cdot0.005=0.004975.
\]

This model describes a binary state within a defined time interval. If we need to describe the number of failures or the time between failures, we need a different model.

### 12.2. Checking an element

When checking whether an element satisfies condition \(C\), set:

\[
X=\mathbf 1_{\{C\}}.
\]

If the element is randomly drawn from a set where the proportion of elements satisfying the condition is \(p\), then \(X\) is a Bernoulli variable with parameter \(p\), provided the sampling follows the stated model.

### 12.3. Bug detection in a single test

A test run can be encoded as:

\[
X=
\begin{cases}
1,&\text{test detects a bug},\\
0,&\text{no bug detected}.
\end{cases}
\]

If the probability of detecting a bug is \(p\), the expected value of the indicator equals \(p\). When running multiple test suites, the sum of the indicators gives the number of detections; to use the binomial distribution, the additional assumptions of independence and equal detection probability are required.

### 12.4. A step of a randomized algorithm

In a randomized algorithm, a step may succeed with probability \(p\) and fail with probability \(1-p\). A Bernoulli variable describes the outcome of that step. When analyzing the number of successful steps in many independent trials, one can transition to the binomial distribution.

## 13. Simulation implementation examples

Pseudocode to simulate a Bernoulli trial:

~~~text
input p, where 0 <= p <= 1
u = random number uniformly drawn from [0, 1)

if u < p:
    X = 1
else:
    X = 0
return X
~~~

If the pseudorandom number generator produces values uniformly distributed on \([0,1)\), the probability that \(u<p\) equals \(p\). Therefore, the output has a Bernoulli distribution with parameter \(p\), under the ideal model of the generator.

Java example:

~~~java
import java.util.Random;

public class BernoulliTrial {
    public static int trial(double p, Random random) {
        if (p < 0.0 || p > 1.0) {
            throw new IllegalArgumentException("p must be in [0, 1]");
        }
        return random.nextDouble() < p ? 1 : 0;
    }
}
~~~

In practical programs, the random generator should be passed in from outside so that tests can be reproduced with a fixed seed. A pseudorandom generator does not produce absolute physical randomness; the quality of the model depends on the generator and how it is used.

## 14. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Assuming success is always a good outcome | Success is just a label for one of the two outcomes | Explicitly state the 0/1 convention |
| Setting \(p\) as the failure probability but using formulas as if it were the success probability | Parameters are swapped | Clearly write \(p=P(X=1)\) |
| Allowing \(p\) outside \([0,1]\) | Invalid probability | Validate the parameter domain |
| Assuming \(E[X]\) is the outcome of a single trial | The actual outcome is only 0 or 1 | Understand expected value as the model average |
| Confusing variance with standard deviation | Standard deviation is the square root of variance | Use \(\operatorname{Var}(X)=p(1-p)\), \(\sigma=\sqrt{p(1-p)}\) |
| Using Bernoulli for outcomes with multiple states | The model only has two values | Use a categorical distribution or an appropriate model |
| Assuming a single Bernoulli trial requires independence | Independence is a property among multiple variables or trials | Distinguish a single-trial model from a sequence of trials |
| Using the binomial distribution when probability changes per trial | Standard binomial requires the same \(p\) and independent trials | Check assumptions; consider Poisson-binomial |
| Expecting a finite simulation to have a proportion exactly equal to \(p\) | Empirical frequency fluctuates around the probability | Distinguish theoretical probability from observed frequency |

## 15. Self-check exercises

**Question 1.** Define a Bernoulli random variable and state the domain of the parameter \(p\).

**Question 2.** A packet transmission is received with probability 0.97. Let \(X=1\) if received. Write the PMF of \(X\).

**Question 3.** Compute the expected value, variance, and standard deviation of a Bernoulli variable with \(p=0.4\).

**Question 4.** Why does the expected value of a Bernoulli variable equal the probability of success?

**Question 5.** Given an event \(A\) with probability 0.25, determine the distribution of the indicator variable \(\mathbf 1_A\), its expected value, and its variance.

**Question 6.** If \(X\sim\operatorname{Bernoulli}(p)\) and \(Y=1-X\), what is the distribution of \(Y\)?

**Question 7.** State the assumptions needed for the sum of \(n\) Bernoulli variables with the same parameter \(p\) to have a binomial distribution.

**Question 8.** A trial has three outcomes: low, medium, high. Can it be modeled directly with a single Bernoulli variable? Explain.

### Answer key

1. \(X\) takes 1 with probability \(p\), and 0 with probability \(1-p\), where \(0\le p\le1\).
2. \(P(X=1)=0.97\), \(P(X=0)=0.03\).
3. \(E[X]=0.4\); \(\operatorname{Var}(X)=0.4\cdot0.6=0.24\); \(\sigma=\sqrt{0.24}\approx0.4899\).
4. \(E[X]=0(1-p)+1p=p\).
5. \(\mathbf 1_A\sim\operatorname{Bernoulli}(0.25)\); expected value 0.25; variance \(0.25\cdot0.75=0.1875\).
6. \(Y\sim\operatorname{Bernoulli}(1-p)\).
7. The trials are independent and each trial has the same probability of success \(p\); the sum counts the number of successes.
8. No, because a Bernoulli variable only has two states. One can use a categorical distribution or group the outcomes into two groups if the question only needs to distinguish those two groups.

## Conclusion

The Bernoulli distribution models a trial with two outcomes: success with probability \(p\) and failure with probability \(1-p\). The corresponding random variable takes only 1 or 0, has expected value \(p\), variance \(p(1-p)\), and standard deviation \(\sqrt{p(1-p)}\). An indicator variable is a Bernoulli representation for any event. When summing many independent Bernoulli variables with the same parameter, we obtain the binomial distribution; the assumptions of independence and constant probability must be checked separately, rather than inferred solely from each trial having two outcomes.