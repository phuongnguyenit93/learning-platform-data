# Poisson distribution and event-count modeling

Many problems in computer science and everyday life require predicting the **number of times an event occurs within a fixed observation interval**: the number of requests arriving at a server in one second, the number of defects appearing in a product batch, the number of calls to a call center in ten minutes, or the number of packets lost over a time period. When events appear randomly, relatively independently, and at a stable average rate, the Poisson distribution is a useful probability model.

The Poisson distribution describes a random variable taking non-negative integer values. The parameter \(\lambda\) indicates the average number of events in the interval under consideration. From this single parameter, we can compute the probability of having no events, exactly k events, or at least a certain number of events.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, the Poisson distribution connects discrete random variables, expected value, variance, modeling, and data analysis. The focus of this lesson is to clearly understand the meaning of \(\lambda\), the conditions for using the model, and how to interpret results in counting problems.

## Learning objectives

After this lesson, learners can:

- Define the Poisson distribution and its probability mass function.
- Explain the parameter \(\lambda\) as the expected number of events in an observation interval.
- Convert an event rate into a Poisson parameter according to interval length.
- Compute the probability of having exactly k, zero, at least, or at most a given number of events.
- Recognize the relationship between the Poisson distribution and the binomial distribution in the rare-event limit.
- Use expected value, variance, and the additivity property of independent Poisson variables.
- Distinguish the Poisson distribution from a Poisson process.
- Evaluate assumptions and limitations when applying an event-counting model.

## 1. The event-counting problem

A **count variable** is a random variable representing the number of times an event occurs within an observation domain. The observation domain can be:

- A time interval, such as the number of requests in one minute.
- A spatial region, such as the number of faults per meter of cable.
- A product unit, such as the number of defects on a circuit board.
- An amount of data, such as the number of corrupted packets per million transmitted packets.

Let X be the number of events in the observation domain. Since X counts occurrences, the domain of values of X is:

\[
X\in\{0,1,2,3,\ldots\}
\]

We often need to answer questions such as:

- What is the probability that no requests arrive in one second?
- What is the probability of having exactly three defects in a batch?
- What is the probability that a server receives at least five requests within a time interval?
- How does the average number of events change when doubling the observation time?

The Poisson distribution provides a simple model for this type of count variable.

### 1.1. Example of a count

Suppose an API receives an average of 12 requests per second. In a specific second, the number of requests might be 8, 10, 12, 15, or another non-negative integer. An average value of 12 does not mean every second has exactly 12 requests.

If the arrival rate is stable and requests appear independently under the model's assumptions, we can use a Poisson distribution with parameter \(\lambda=12\) to describe the number of requests in one second.

If observing for half a second, the corresponding parameter is 6; if observing for two seconds, the parameter is 24. The parameter must be tied to the specific observation interval.

## 2. Definition of the Poisson distribution

A discrete random variable X has a **Poisson distribution** with parameter \(\lambda\) if:

\[
\boxed{
P(X=k)=\frac{e^{-\lambda}\lambda^k}{k!},
\quad k=0,1,2,\ldots
}
\]

We write:

\[
X\sim\operatorname{Poisson}(\lambda)
\]

Where:

- \(\lambda\geq0\) is the parameter of the distribution.
- \(e\) is the base of the natural logarithm, approximately 2.71828.
- \(k!\) is the factorial of k, with \(0!=1\).
- k is the number of events for which the probability is computed.

When \(\lambda=0\), X equals 0 with probability 1. In ordinary counting models, we usually consider \(\lambda>0\).

### 2.1. Probability mass function

The function:

\[
f(k)=P(X=k)=\frac{e^{-\lambda}\lambda^k}{k!}
\]

is called the probability mass function (PMF).

For each k, f(k) gives the probability of having exactly k events in the observation interval.

### 2.2. Checking the sum of probabilities

A valid probability distribution must have probabilities summing to 1. For Poisson:

\[
\begin{aligned}
\sum_{k=0}^{\infty}P(X=k)
&=\sum_{k=0}^{\infty}
\frac{e^{-\lambda}\lambda^k}{k!}\\
&=e^{-\lambda}
\sum_{k=0}^{\infty}\frac{\lambda^k}{k!}\\
&=e^{-\lambda}e^\lambda\\
&=1
\end{aligned}
\]

We use the exponential series expansion:

\[
e^\lambda=\sum_{k=0}^{\infty}\frac{\lambda^k}{k!}
\]

Because the sum of probabilities equals 1 and all terms are non-negative, the PMF formula defines a valid distribution.

### 2.3. Role of the parameter lambda

\(\lambda\) is the expected number of events in the exact observation domain under consideration. It is not the probability of an event, nor does it have to be an integer.

Examples:

- \(\lambda=0.5\): on average half an event in one observation interval.
- \(\lambda=3\): on average three events in that interval.
- \(\lambda=20\): on average twenty events in that interval.

X still takes only non-negative integer values, even though \(\lambda\) can be a decimal number.

## 3. Computing probabilities from the Poisson formula

### 3.1. Probability of exactly k events

Given \(X\sim\operatorname{Poisson}(\lambda)\). The probability of exactly k events is computed directly:

\[
P(X=k)=\frac{e^{-\lambda}\lambda^k}{k!}
\]

**Example:** A system logs an average of 3 alerts per hour. Suppose the number of alerts follows a Poisson model. The probability of having exactly 2 alerts in one hour is:

\[
\begin{aligned}
P(X=2)
&=\frac{e^{-3}3^2}{2!}\\
&=\frac{9e^{-3}}{2}\\
&\approx0.2240
\end{aligned}
\]

Thus the probability of having exactly two alerts is approximately 22.40%.

### 3.2. Probability of zero events

Set k = 0:

\[
\boxed{P(X=0)=e^{-\lambda}}
\]

With \(\lambda=3\):

\[
P(X=0)=e^{-3}\approx0.0498
\]

That is, the probability of having no alerts in an hour is approximately 4.98%.

### 3.3. Probability of at least one event

The event “at least one” is the complement of “zero events”:

\[
\boxed{P(X\geq1)=1-e^{-\lambda}}
\]

With \(\lambda=3\):

\[
P(X\geq1)=1-e^{-3}\approx0.9502
\]

Thus the probability of having at least one alert is approximately 95.02%.

### 3.4. Probability of at most k events

For a non-negative integer k:

\[
\boxed{
P(X\leq k)=
\sum_{i=0}^{k}\frac{e^{-\lambda}\lambda^i}{i!}
}
\]

This is the cumulative distribution function (CDF) at k.

For example, with \(\lambda=3\), the probability of having at most two alerts is:

\[
\begin{aligned}
P(X\leq2)
&=P(X=0)+P(X=1)+P(X=2)\\
&=e^{-3}\left(1+3+\frac{3^2}{2}\right)\\
&\approx0.4232
\end{aligned}
\]

### 3.5. Probability of at least k events

We use the complementary event:

\[
\boxed{P(X\geq k)=1-P(X\leq k-1)}
\]

For k from 1 upward:

\[
P(X\geq k)
=1-\sum_{i=0}^{k-1}
\frac{e^{-\lambda}\lambda^i}{i!}
\]

For example, with \(\lambda=3\), the probability of having at least two alerts is:

\[
\begin{aligned}
P(X\geq2)
&=1-P(X=0)-P(X=1)\\
&=1-e^{-3}(1+3)\\
&\approx0.8009
\end{aligned}
\]

### 3.6. Probability of falling within an interval

For two integers \(a,b\) satisfying \(0\leq a\leq b\):

\[
P(a\leq X\leq b)
=\sum_{k=a}^{b}
\frac{e^{-\lambda}\lambda^k}{k!}
\]

Or using the CDF:

\[
P(a\leq X\leq b)
=P(X\leq b)-P(X\leq a-1)
\]

If a = 0, we adopt the convention \(P(X\leq-1)=0\).

## 4. Relationship with the binomial distribution

The Poisson distribution can be derived as a limit of the binomial distribution when there are very many opportunities for an event to occur, each opportunity has a very small probability of success, yet the expected number of successes remains at a finite level.

Suppose:

\[
X_n\sim\operatorname{Binomial}(n,p)
\]

and choose:

\[
p=\frac{\lambda}{n}
\]

Then the expected number of successes is:

\[
np=\lambda
\]

Keeping \(\lambda\) fixed and letting n grow very large, p approaches 0. For fixed k:

\[
\begin{aligned}
P(X_n=k)
&=\binom nk
\left(\frac{\lambda}{n}\right)^k
\left(1-\frac{\lambda}{n}\right)^{n-k}\\
&\longrightarrow
\frac{\lambda^k}{k!}e^{-\lambda}
\end{aligned}
\]

The right-hand side is precisely the PMF of the Poisson distribution.

### 4.1. Intuition about rare events

Divide a time interval into n tiny subintervals. In each tiny subinterval, the probability of having one event is very small; the probability of having multiple events in the same tiny subinterval is also very small.

If the tiny subintervals are nearly independent and the total expected number of events across the entire observation interval is \(\lambda\), the total number of events can be approximated by Poisson(\(\lambda\)).

For example, a hardware fault has a very small probability per operating cycle. If there are very many nearly independent cycles, the number of faults during an operating interval can be approximated by the Poisson distribution.

### 4.2. When is the Poisson approximation to the binomial useful?

The approximation is usually useful when:

- n is large.
- p is small.
- The product \(np=\lambda\) is at a finite level.
- The trials are independent or nearly independent.

There is no single threshold of n and p applicable to every problem. One must compare the acceptable error, especially when tail probabilities of the distribution are the key target.

## 5. Event rate and observation interval

In many problems, we know the average rate instead of knowing \(\lambda\) directly.

Suppose events occur at an average rate of r events per unit time. If observing for duration T and the rate is stable, the Poisson parameter is:

\[
\boxed{\lambda=rT}
\]

The units of r and T must be compatible. If r is measured in events/minute, then T must be measured in minutes.

### 5.1. Example changing the time interval

A service receives an average of 6 requests per minute. Suppose the rate is stable.

- In 1 minute: \(\lambda=6\).
- In 30 seconds: \(\lambda=6\cdot0.5=3\).
- In 5 minutes: \(\lambda=6\cdot5=30\).

If X is the number of requests in 30 seconds, then:

\[
X\sim\operatorname{Poisson}(3)
\]

The probability of having no requests in 30 seconds:

\[
P(X=0)=e^{-3}\approx0.0498
\]

### 5.2. Unit conversion must be consistent

Suppose a system receives an average of 120 requests per hour. The rate per minute is:

\[
r=\frac{120}{60}=2
\quad\text{requests/minute}
\]

In 15 minutes:

\[
\lambda=2\cdot15=30
\]

One must not multiply 120 by 15 because those two quantities use different units of hours and minutes.

### 5.3. Observation domain is not always time

The formula \(\lambda=rT\) can be extended to exposure quantities other than time. Examples:

- Number of bugs per million lines of code.
- Number of defects per meter of material.
- Number of failures per thousand machine operating hours.

If \(\rho\) is the rate per unit of exposure and E is the amount of exposure, we set:

\[
\lambda=\rho E
\]

What matters is that the unit of the rate matches the unit of the observed quantity.

## 6. Poisson process

The Poisson distribution describes the number of events in a chosen interval. A **homogeneous Poisson process** describes how events appear over time such that the numbers of events in different intervals satisfy certain properties.

Let \(N(t)\) be the number of events that have occurred from time 0 to time t. With a constant rate r:

\[
N(t)\sim\operatorname{Poisson}(rt)
\]

Therefore:

\[
P(N(t)=k)=\frac{e^{-rt}(rt)^k}{k!}
\]

### 6.1. Core assumptions

A homogeneous Poisson process is usually described by three properties:

1. **Independent increments:** the numbers of events in disjoint time intervals are independent.
2. **Stationary increments:** the distribution of the number of events in an interval depends only on the interval length, not on the starting position.
3. **Single event in a very small interval:** for \(\Delta t\) sufficiently small:

\[
P(N(\Delta t)=1)=r\Delta t+o(\Delta t)
\]

and:

\[
P(N(\Delta t)\geq2)=o(\Delta t)
\]

The notation \(o(\Delta t)\) denotes a quantity approaching 0 faster than \(\Delta t\) as \(\Delta t\) approaches 0. Thus the probability of having two or more events is very small relative to the interval length.

These three properties express a stable average rate, independence between intervals, and the fact that events do not frequently cluster into multiple occurrences within an infinitesimally small interval.

### 6.2. Poisson distribution and Poisson process

| Concept | Description |
|---|---|
| Poisson distribution | Number of events in a fixed observation interval |
| Poisson process | Mechanism by which events occur over time |
| Parameter \(\lambda\) | Expected number of events in a specific interval |
| Rate r | Expected number of events per unit time |

If one only needs to count events in a single interval and accepts the model, the Poisson PMF is sufficient. If one needs to describe arrival times or relationships across multiple intervals, the entire Poisson process must be considered.

### 6.3. Waiting time between events

In a homogeneous Poisson process with rate r, the waiting time W until the next event follows an exponential distribution:

\[
W\sim\operatorname{Exponential}(r)
\]

The cumulative distribution function is:

\[
P(W\leq t)=1-e^{-rt},\qquad t\geq0
\]

and the probability of having to wait longer than t is:

\[
P(W>t)=e^{-rt}
\]

This matches the probability of having no events in an interval of length t of the Poisson process. This is the connection between the Poisson counting model and the exponential waiting-time model.

The interarrival times between consecutive arrivals are also independent and identically distributed exponential variables with rate r in a homogeneous Poisson process.

## 7. Expected value and variance

If:

\[
X\sim\operatorname{Poisson}(\lambda)
\]

then:

\[
\boxed{\mathbb E[X]=\lambda}
\]

and:

\[
\boxed{\operatorname{Var}(X)=\lambda}
\]

The standard deviation is:

\[
\boxed{\sigma_X=\sqrt{\lambda}}
\]

### 7.1. Meaning

The expected value \(\lambda\) is the average number of events if the same observation conditions are repeated many times. The variance \(\lambda\) describes the degree of variation around the average value.

For example, if the number of requests per minute follows a Poisson distribution with \(\lambda=9\):

- The average number of requests per minute is 9.
- The variance is 9 squared requests in count units.
- The standard deviation is 3 requests.

The result does not mean every minute has between 6 and 12 requests; the standard deviation only describes dispersion, not a guaranteed bound.

### 7.2. Moment generating function

The moment generating function of X is:

\[
M_X(t)=\mathbb E[e^{tX}]
=\exp\left(\lambda(e^t-1)\right)
\]

Differentiating at t = 0 gives:

\[
M_X'(0)=\lambda
\]

and:

\[
M_X''(0)=\lambda^2+\lambda
\]

It follows that:

\[
\operatorname{Var}(X)
=M_X''(0)-\left(M_X'(0)\right)^2
=\lambda
\]

The moment generating function also helps derive distributional properties and sums of independent Poisson variables.

## 8. Important properties

### 8.1. Sum of independent Poisson variables

If X and Y are independent, with:

\[
X\sim\operatorname{Poisson}(\lambda_1),
\qquad
Y\sim\operatorname{Poisson}(\lambda_2)
\]

then:

\[
\boxed{X+Y\sim
\operatorname{Poisson}(\lambda_1+\lambda_2)}
\]

This property extends to multiple independent variables:

\[
\sum_{i=1}^{n}X_i
\sim
\operatorname{Poisson}\left(
\sum_{i=1}^{n}\lambda_i
\right)
\]

**Example:** A server receives requests from two independent sources. Source A averages 4 requests/minute, and source B averages 7 requests/minute. The total number of requests per minute has the distribution:

\[
X_A+X_B\sim\operatorname{Poisson}(4+7)
=\operatorname{Poisson}(11)
\]

Independence is a crucial condition. Two variables that are individually Poisson-distributed but dependent on each other do not necessarily have a Poisson-distributed sum.

### 8.2. Event classification (thinning)

Suppose the total number of events is:

\[
N\sim\operatorname{Poisson}(\lambda)
\]

and each event is independently classified into group A with probability q, and into group B with probability \(1-q\). Then:

\[
N_A\sim\operatorname{Poisson}(q\lambda)
\]

\[
N_B\sim\operatorname{Poisson}((1-q)\lambda)
\]

The two counts \(N_A\) and \(N_B\) are independent.

**Example:** A system receives an average of 10 events per hour. Each event is marked as priority with probability 0.2, independently of other events. The number of priority events in an hour has the distribution:

\[
N_{\text{priority}}\sim\operatorname{Poisson}(10\cdot0.2)
=\operatorname{Poisson}(2)
\]

The thinning property is useful when splitting network traffic, classifying errors, or randomly sampling from an event stream.

### 8.3. Changing the observation interval length

In a homogeneous Poisson process with rate r, the count in an interval of length T has parameter rT. If the interval length is scaled by a factor of a, the parameter and expected value also scale by a factor of a:

\[
\lambda_{\text{new}}=a\lambda_{\text{old}}
\]

For example, an average of 2 events in 5 minutes corresponds to an average of 6 events in 15 minutes, if the rate is constant.

One must not conclude that the probability of having at least one event also scales linearly. That probability is:

\[
1-e^{-\lambda}
\]

so it increases with \(\lambda\) but is always less than 1.

### 8.4. Location of the highest probability

The ratio of two consecutive probabilities is:

\[
\frac{P(X=k+1)}{P(X=k)}
=\frac{\lambda}{k+1}
\]

If \(k+1<\lambda\), the probability increases when moving from k to k+1. If \(k+1>\lambda\), the probability decreases. Therefore the mode (the value with the highest probability) is:

- \(\lfloor\lambda\rfloor\), if \(\lambda\) is not an integer.
- If \(\lambda\) is a positive integer, there are two modes: \(\lambda-1\) and \(\lambda\).

The mode does not necessarily equal the expected value in all cases; when \(\lambda\) is an integer, the distribution has two adjacent modal values.

## 9. Efficient probability computation

For small k, one can substitute directly into the PMF. For large k, directly computing the factorial \(k!\) and power \(\lambda^k\) can cause overflow or loss of precision.

### 9.1. Computing sequentially from the first probability

We start with:

\[
P(X=0)=e^{-\lambda}
\]

Then use the recurrence:

\[
\boxed{
P(X=k+1)=P(X=k)\frac{\lambda}{k+1}
}
\]

For example, if \(\lambda=3\):

\[
P(X=0)=e^{-3}
\]

\[
P(X=1)=P(X=0)\cdot3
\]

\[
P(X=2)=P(X=1)\cdot\frac32
\]

We do not need to recompute powers and factorials for each k.

### 9.2. Pseudocode to compute the PMF

~~~text
poissonPMF(lambda, k):
    if lambda < 0 or k < 0 or k is not an integer:
        return invalid

    if lambda == 0:
        if k == 0:
            return 1
        return 0

    p = exp(-lambda)

    for i = 1 to k:
        p = p * lambda / i

    return p
~~~

The pseudocode is suitable for illustrating the formula. When \(\lambda\) is very large or k is very large, floating-point calculations can suffer from underflow or loss of precision; specialized statistical libraries typically use log-gamma, log-probabilities, or more stable algorithms.

### 9.3. Computing tail probabilities

To compute \(P(X\geq k)\), one can use:

\[
P(X\geq k)=1-P(X\leq k-1)
\]

However, when the CDF probability is very close to 1, subtraction can cause loss of numerical precision. In practical computation, one should use the survival function (SF) or log-survival function if provided by the library.

## 10. Parameter estimation from data

Suppose we observe the number of events in multiple intervals of the same length:

\[
x_1,x_2,\ldots,x_n
\]

If the intervals have the same conditions and are independent under the Poisson model, the maximum likelihood estimate of \(\lambda\) is the sample mean:

\[
\boxed{
\widehat{\lambda}
=\bar{x}
=\frac{x_1+x_2+\cdots+x_n}{n}
}
\]

This aligns with the meaning of \(\lambda\): the average number of events in an observation interval.

### 10.1. Estimation example

The number of errors recorded in five intervals of equal length are:

\[
2,\ 1,\ 0,\ 3,\ 4
\]

Parameter estimate:

\[
\widehat{\lambda}
=\frac{2+1+0+3+4}{5}=2
\]

The estimated model is:

\[
X\sim\operatorname{Poisson}(2)
\]

We can use this model to compute probabilities for an interval of the same length under similar conditions.

### 10.2. When intervals have different lengths

If interval i has exposure \(E_i\) and the common rate to estimate is r, the count \(X_i\) has parameter \(rE_i\). The maximum likelihood estimate for the rate is:

\[
\boxed{
\widehat r=
\frac{\sum_i x_i}{\sum_i E_i}
}
\]

For example, observing a total of 30 errors over 100 machine operating hours yields an estimated rate of:

\[
\widehat r=\frac{30}{100}=0.3
\quad\text{errors/hour}
\]

If using this rate to predict the number of errors in 10 hours assuming a stable rate:

\[
\widehat\lambda=0.3\cdot10=3
\]

### 10.3. Estimation is not equivalent to model validation

The sample mean can always be calculated, but that does not prove the data follows a Poisson distribution. Independence, stability of the rate, and agreement between empirical variance and Poisson expectation must be checked.

## 11. Checking assumptions and goodness of fit

The Poisson distribution has several characteristic signatures. Checking these signatures helps avoid using the model just because the data consists of counts.

### 11.1. Comparing mean and variance

For Poisson:

\[
\mathbb E[X]=\operatorname{Var}(X)=\lambda
\]

In data, we can compare the sample mean and sample variance:

- Variance significantly larger than mean: there may be **overdispersion**, due to changing rate, event clustering, or dependence.
- Variance significantly smaller than mean: there may be **underdispersion**, due to capping mechanisms or events tending to be evenly spaced.
- Two values close together: consistent with one signature of Poisson, but not enough to prove the entire model is correct.

### 11.2. Checking rate over time

If the average number of requests during the day is higher than at night, a single rate for the entire day may not be appropriate. One can split the data into more homogeneous time windows, or use a Poisson model with a time-varying rate.

If events occur in clusters, such as one error triggering a cascade of subsequent errors, the independence assumption may be violated.

### 11.3. Comparing observed frequencies and predicted frequencies

With an estimated \(\lambda\), the probability of each value k is computed by the PMF. If there are n observation intervals, the expected number of times k events are seen is:

\[
\text{Expected frequency at k}
=nP(X=k)
\]

We can compare this with the actually observed counts. When using a chi-squared test, groups with too small expected frequencies usually need to be merged; the test's conditions must be ensured to hold.

### 11.4. Signs the model is not yet appropriate

Consider another model or an extended model if:

- The rate changes strongly over time or across conditions.
- Events tend to occur in clusters.
- One event increases or decreases the likelihood of the next event occurring.
- There is a hard cap on the maximum number of events in an interval.
- Zeros appear more often than the Poisson level predicts.

Options may include an inhomogeneous Poisson model, a negative binomial model for overdispersion, a zero-inflated model, or a time-dependent model. Model selection should be based on the data-generating mechanism and analysis objective.

## 12. Application examples in computer science

### 12.1. Number of requests arriving at a server

A server receives an average of 120 requests per minute. Suppose requests arrive according to a homogeneous Poisson process.

Rate per second:

\[
r=\frac{120}{60}=2
\quad\text{requests/second}
\]

Let X be the number of requests in one second. Then:

\[
X\sim\operatorname{Poisson}(2)
\]

Probability of having no requests in one second:

\[
P(X=0)=e^{-2}\approx0.1353
\]

Probability of having exactly three requests:

\[
\begin{aligned}
P(X=3)
&=\frac{e^{-2}2^3}{3!}\\
&=\frac{4}{3}e^{-2}\\
&\approx0.1804
\end{aligned}
\]

Probability of having at least one request:

\[
P(X\geq1)=1-e^{-2}\approx0.8647
\]

The results describe the number of requests in each second if the rate and model assumptions remain stable. They do not predict exactly how many requests will arrive in the very next second.

### 12.2. Number of defects in a product batch

A production line averages 0.4 defects per product. Suppose the number of defects in a product can be modeled by Poisson.

For one product:

\[
X\sim\operatorname{Poisson}(0.4)
\]

Probability that a product has no defects:

\[
P(X=0)=e^{-0.4}\approx0.6703
\]

Probability that a product has at least one defect:

\[
P(X\geq1)=1-e^{-0.4}\approx0.3297
\]

If considering 10 independent products under the same conditions, the expected total number of defects according to the model is:

\[
\lambda_{\text{total}}=10\cdot0.4=4
\]

Since the sum of independent Poisson variables is still Poisson, the number of defects in the entire batch follows:

\[
X_{\text{batch}}\sim\operatorname{Poisson}(4)
\]

The independence assumption between products needs to be examined. If a defect in one product affects the next product, this simple model may not be appropriate.

### 12.3. Alerting when load increases

An API normally receives an average of 5 requests per second. If we need to estimate the number of requests in 2 seconds, the parameter is:

\[
\lambda=5\cdot2=10
\]

Probability of having at most 8 requests in two seconds:

\[
P(X\leq8)=
\sum_{k=0}^{8}\frac{e^{-10}10^k}{k!}
\]

We can compute this sum with a calculator or statistical library. If the question asks for the probability of exceeding threshold 8, use:

\[
P(X>8)=1-P(X\leq8)
\]

In operations, one must distinguish the probability of exceeding a threshold from the probability of system overload. The system is only overloaded if threshold 8 truly reflects the processing capacity within the two-second window and requests are not handled concurrently in another way.

## 13. Distinguishing Poisson from some other counting models

| Model | Typical situation | Characteristics |
|---|---|---|
| Binomial | Counting successes in n fixed trials | Finite number of trials, success probability p |
| Poisson | Counting events in a time interval or exposure amount | Support of non-negative integers, parameter is expected count |
| Negative binomial | Counting data with variance larger than mean | Can describe overdispersion |
| Hypergeometric | Counting target-type elements in a sample drawn without replacement | Success count depends on finite population composition |

### 13.1. Poisson and binomial

Binomial fits when there are n distinct opportunities and each opportunity has success probability p. Poisson usually fits when there are very many small opportunities, events are rare, and the product \(np\) is a finite average level.

If n is not large or p is not small, the exact binomial distribution should be used instead of automatically approximating with Poisson.

### 13.2. Poisson and negative binomial

Poisson constrains the expected value and variance to be equal. If count data has variance significantly larger than the expected value, negative binomial is often more flexible because it allows variance to be larger than the mean.

One should not choose negative binomial solely based on a small sample; data, event-generating mechanisms, and model goodness of fit must be checked.

### 13.3. Inhomogeneous Poisson

If the event rate changes over time, we can use an inhomogeneous Poisson process with rate \(r(t)\). The number of events in the interval from a to b follows a Poisson distribution with parameter:

\[
\lambda_{a,b}=\int_a^b r(t)\,dt
\]

Counts on disjoint intervals remain independent under the model, but the distribution of counts depends on the integral of the rate over each interval, not solely on the interval length.

## 14. Common mistakes

**Confusing \(\lambda\) with probability.** \(\lambda\) is the expected number of events in the observation interval, which can be greater than 1 and is not restricted to the interval [0,1].

**Not specifying the observation interval.** Parameter 3 could be three events per minute or three events per hour; the unit and corresponding interval must be stated.

**Forgetting to convert units.** A rate per minute must be multiplied by time in minutes; a rate per hour must be multiplied by the number of hours.

**Using non-integer k.** A count variable takes only non-negative integers. The PMF formula applies only for \(k=0,1,2,\ldots\).

**Confusing the probability of exactly k with at least k.** \(P(X=k)\) is only a single value; \(P(X\geq k)\) must sum probabilities from k upward or use the complementary event.

**Summing probabilities over the wrong range.** \(P(X\leq k)\) includes values from 0 to k; \(P(X<k)\) includes only up to k−1.

**Using Poisson summation when variables are dependent.** The sum of independent Poisson variables is Poisson. Knowing only that each variable has a Poisson distribution is not enough to conclude the sum is also Poisson.

**Assuming a constant rate in every situation.** Peak-hour traffic, temperature-dependent errors, or seasonal events can cause the rate to change.

**Ignoring event clustering.** If one event triggers many other events, the independence assumption and homogeneous Poisson model can fail.

**Treating the average as a guaranteed value.** \(\lambda=5\) does not mean every interval has exactly 5 events; it is the long-run average under the model.

**Concluding the model is right just because mean equals variance.** This is one consistent sign, not sufficient proof. Further checks of distribution, independence, and rate are needed.

**Using tail probability to conclude overload without considering capacity.** Operational thresholds and how the system handles concurrent events must be clearly specified.

## 15. Procedure for building a Poisson model

When encountering an event-counting problem, follow this sequence:

1. **Define the event.** State exactly what counts as one occurrence.
2. **Define the observation domain.** Choose the time interval, space, or exposure amount.
3. **Determine the rate.** Compute the average number of events per corresponding unit.
4. **Compute the parameter.** Use \(\lambda=rT\) or \(\lambda=\rho E\), ensuring consistent units.
5. **Check assumptions.** Evaluate whether the rate is stable, whether events are approximately independent, and whether there is clustering.
6. **Define the event of interest.** Distinguish exactly k, at most k, at least k, or falling within an interval.
7. **Choose the formula.** Use PMF, CDF, or complementary event.
8. **Compute and interpret.** State the result as a probability or percentage, clearly specifying the observation interval.
9. **Evaluate limitations.** Compare the model with data and state conditions that could bias predictions.

## 16. Self-check exercises

### Exercise 1: Identifying the parameter

A system receives an average of 8 requests per minute. Determine the Poisson parameter for the number of requests in 15 seconds.

**Answer:** 15 seconds equals 0.25 minutes:

\[
\lambda=8\cdot0.25=2
\]

### Exercise 2: Probability of zero events

If \(X\sim\operatorname{Poisson}(2)\), compute \(P(X=0)\).

**Answer:**

\[
P(X=0)=e^{-2}\approx0.1353
\]

### Exercise 3: Probability of exactly k

If \(X\sim\operatorname{Poisson}(3)\), compute \(P(X=2)\).

**Answer:**

\[
P(X=2)=\frac{e^{-3}3^2}{2!}
=4.5e^{-3}\approx0.2240
\]

### Exercise 4: At least one event

If there are on average 0.5 events in an interval, what is the probability of having at least one event?

**Answer:**

\[
P(X\geq1)=1-e^{-0.5}\approx0.3935
\]

### Exercise 5: At most one event

With \(X\sim\operatorname{Poisson}(2)\), compute \(P(X\leq1)\).

**Answer:**

\[
\begin{aligned}
P(X\leq1)
&=P(X=0)+P(X=1)\\
&=e^{-2}+2e^{-2}\\
&=3e^{-2}\approx0.4060
\end{aligned}
\]

### Exercise 6: At least two events

With \(X\sim\operatorname{Poisson}(2)\), compute \(P(X\geq2)\).

**Answer:**

\[
P(X\geq2)=1-3e^{-2}\approx0.5940
\]

### Exercise 7: Expected value and variance

A count variable has a Poisson distribution with parameter 7. What are its expected value, variance, and standard deviation?

**Answer:**

\[
\mathbb E[X]=7,\quad
\operatorname{Var}(X)=7,\quad
\sigma=\sqrt7\approx2.646
\]

### Exercise 8: Adding two independent streams

Two independent event streams have counts Poisson(3) and Poisson(5) in the same interval. What is the distribution of their sum?

**Answer:**

\[
X+Y\sim\operatorname{Poisson}(3+5)
=\operatorname{Poisson}(8)
\]

### Exercise 9: Classifying events

A stream has an average of 20 events per hour. Each event is independently selected into group A with probability 0.1. What parameter does the number of group A events per hour have?

**Answer:**

\[
\lambda_A=20\cdot0.1=2
\]

The group A count follows Poisson(2) by the thinning property.

### Exercise 10: Parameter estimation

In four equal intervals, the observed event counts are 1, 2, 3, 2. Estimate \(\lambda\) for each interval.

**Answer:**

\[
\widehat\lambda=\frac{1+2+3+2}{4}=2
\]

### Exercise 11: Rate conversion

A system logs an average of 90 errors per hour. What is the expected number of errors in 20 minutes?

**Answer:** 20 minutes equals one-third of an hour:

\[
\lambda=90\cdot\frac13=30
\]

### Exercise 12: Checking assumptions

A service receives requests that surge sharply during peak hours and drop sharply at night. What issue might arise when using a single fixed Poisson parameter for the entire day?

**Answer:** The rate is not stable over time, so the stationary increments assumption of a homogeneous Poisson process does not hold. One can split into time windows or use an inhomogeneous Poisson process with a time-varying rate.

## Conclusion

The Poisson distribution models the number of events in an observation interval with parameter \(\lambda\) as the expected number of events. The probability mass function is \(P(X=k)=e^{-\lambda}\lambda^k/k!\); both expected value and variance equal \(\lambda\). When rate r and interval length T are known, we use \(\lambda=rT\). The model connects to the rare-event limit of the binomial distribution, has an additivity property for independent variables, and supports random event classification. To use it properly, clearly specify units, verify a stable rate, independence, and goodness of fit to the data; probability results must always be interpreted within the scope of those assumptions.