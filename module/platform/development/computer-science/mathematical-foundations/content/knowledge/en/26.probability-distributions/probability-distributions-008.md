# Exponential distribution and waiting times

In a computer system, we are often interested in the time we must wait before an event occurs: the next packet arriving at a server, the next request sent to a queue, a component failing, or a task completing. If events appear at a stable average rate and do not depend on history under an appropriate model, the **exponential distribution** is a fundamental model for waiting time.

The exponential distribution has an exponentially decaying density, a rate parameter \(\lambda\), and the memoryless property: knowing that we have already waited a period of time without the event occurring does not change the distribution of the remaining waiting time. This property makes the exponential distribution especially useful in queueing models, reliability, and Poisson processes.

This lesson constructs the exponential distribution from the density function and survival probability, explains memorylessness, connects it to Poisson event counts, computes expected value and quantiles, and then extends to waiting times for multiple events and multiple competing clocks.

## 1. Random variable representing waiting time

Let \(T\) be the time from a starting point until the first event occurs. Because time is non-negative:

\[
T\ge0
\]

We can set \(T\) to be:

- The time from when a server is ready until receiving the next request.
- The time from when a component starts operating until it fails.
- The time between two consecutive packets arriving at a network node.
- The waiting time until a randomized task completes.

Waiting time is usually modeled by a continuous random variable. Instead of asking for the probability that an event occurs at exact second \(t\), we ask for the probability that it occurs before \(t\), after \(t\), or within a time interval.

## 2. Definition of the exponential distribution

A random variable \(T\) has an **exponential distribution** with rate parameter \(\lambda>0\), denoted:

\[
T\sim\operatorname{Exp}(\lambda)
\]

if its probability density function (PDF) is:

\[
\boxed{
f_T(t)=
\begin{cases}
\lambda e^{-\lambda t},&t\ge0\\
0,&t<0
\end{cases}}
\]

Where:

- \(t\) is the waiting time.
- \(\lambda\) is the average event rate per unit time.
- \(e\) is the base of the natural logarithm.

The parameter \(\lambda\) must be positive. The unit of \(\lambda\) is the reciprocal of the time unit. If time is measured in seconds, \(\lambda\) has units of events/second; if time is measured in minutes, \(\lambda\) has units of events/minute.

### Checking the density

The density is non-negative because \(\lambda>0\) and \(e^{-\lambda t}>0\). Integrating over the non-negative time domain:

\[
\begin{aligned}
\int_{-\infty}^{+\infty}f_T(t)\,dt
&=\int_0^{+\infty}\lambda e^{-\lambda t}\,dt\\
&=\left[-e^{-\lambda t}\right]_0^{+\infty}\\
&=0-(-1)=1
\end{aligned}
\]

Thus this is a valid probability density.

## 3. Cumulative distribution function and survival probability

The cumulative distribution function (CDF) is:

\[
F_T(t)=P(T\le t)
\]

For \(t<0\), waiting time cannot be negative so \(F_T(t)=0\). For \(t\ge0\):

\[
\begin{aligned}
F_T(t)
&=\int_0^t\lambda e^{-\lambda u}\,du\\
&=\left[-e^{-\lambda u}\right]_0^t\\
&=1-e^{-\lambda t}
\end{aligned}
\]

Therefore:

\[
\boxed{
F_T(t)=
\begin{cases}
0,&t<0\\
1-e^{-\lambda t},&t\ge0
\end{cases}}
\]

The **survival function** gives the probability that the waiting time exceeds \(t\):

\[
S_T(t)=P(T>t)
\]

For \(t\ge0\):

\[
\boxed{S_T(t)=1-F_T(t)=e^{-\lambda t}}
\]

The CDF increases from 0 to 1, while the survival function decreases from 1 to 0.

### Probability within an interval

For \(0\le a<b\):

\[
\begin{aligned}
P(a<T\le b)
&=F_T(b)-F_T(a)\\
&=(1-e^{-\lambda b})-(1-e^{-\lambda a})\\
&=\boxed{e^{-\lambda a}-e^{-\lambda b}}
\end{aligned}
\]

Because the exponential distribution has a density, the probability at an exact point in time equals 0. Therefore, using \(<\) or \(\le\) at the endpoints does not change the interval probability.

## 4. Meaning of the rate parameter \(\lambda\)

The parameter \(\lambda\) controls the waiting behavior:

- Large \(\lambda\): events have a higher occurrence rate, so waiting times are usually shorter.
- Small \(\lambda\): events occur more slowly, so waiting times are usually longer.

One should not confuse the rate \(\lambda\) with the average waiting time \(1/\lambda\).

| Quantity | Formula | Unit if \(T\) is measured in seconds |
|---|---|---|
| Rate | \(\lambda\) | seconds\(^{-1}\) |
| Average waiting time | \(1/\lambda\) | seconds |
| Waiting time variance | \(1/\lambda^2\) | seconds\(^2\) |
| Standard deviation | \(1/\lambda\) | seconds |

For example, if the average arrival rate is 4 requests per second, we use \(\lambda=4\ \text{s}^{-1}\). The average waiting time between two requests is:

\[
E[T]=\frac14\text{ seconds}=250\text{ ms}
\]

An average rate does not mean every waiting interval equals 250 ms. Each waiting interval is still a random value.

## 5. Examples computing waiting-time probabilities

Suppose the interarrival time between requests arriving at a service follows an exponential distribution with rate:

\[
\lambda=3\text{ requests/hour}
\]

### Probability of having to wait more than 30 minutes

Convert 30 minutes to \(0.5\) hours. Using the survival function:

\[
\begin{aligned}
P(T>0.5)
&=e^{-3\cdot0.5}\\
&=e^{-1.5}\\
&\approx\boxed{0.2231}
\end{aligned}
\]

The probability of having to wait more than half an hour is about 22.31%.

### Probability that the event occurs between 10 and 30 minutes

Convert to hours: 10 minutes is \(1/6\) hour, 30 minutes is \(1/2\) hour.

\[
\begin{aligned}
P(1/6<T\le1/2)
&=e^{-3(1/6)}-e^{-3(1/2)}\\
&=e^{-0.5}-e^{-1.5}\\
&\approx0.6065-0.2231\\
&=\boxed{0.3834}
\end{aligned}
\]

Thus the probability that the event occurs in that interval is about 38.34%.

### Probability that the event occurs in the first 10 minutes

\[
\begin{aligned}
P(T\le1/6)
&=1-e^{-3(1/6)}\\
&=1-e^{-0.5}\\
&\approx\boxed{0.3935}
\end{aligned}
\]

All three calculations use the same rate parameter and the same time unit.

## 6. Memoryless property

A special feature of the exponential distribution is the **memoryless property**:

\[
\boxed{P(T>s+t\mid T>s)=P(T>t)}
\]

for \(s,t\ge0\).

The left-hand side is the probability of having to wait more than an additional \(t\) time units, given that we have already waited \(s\) units without the event occurring. The right-hand side is simply the probability of having to wait more than \(t\) units from the start.

### Proof

By definition of conditional probability:

\[
P(T>s+t\mid T>s)
=\frac{P(T>s+t\ \cap\ T>s)}{P(T>s)}
\]

Since \(s,t\ge0\), the event \(T>s+t\) implies \(T>s\). Therefore:

\[
P(T>s+t\mid T>s)
=\frac{P(T>s+t)}{P(T>s)}
\]

Substituting the survival function \(S_T(u)=e^{-\lambda u}\):

\[
\begin{aligned}
P(T>s+t\mid T>s)
&=\frac{e^{-\lambda(s+t)}}{e^{-\lambda s}}\\
&=e^{-\lambda t}\\
&=P(T>t)
\end{aligned}
\]

The property is proved.

### Interpretation with an example

A server receives requests under a model where interarrival times follow an exponential distribution with rate 3 requests/hour. We have already waited 20 minutes without a new request. The probability of having to wait more than an additional 10 minutes is still:

\[
P(T_{\text{remaining}}>1/6)
=e^{-3(1/6)}=e^{-0.5}\approx0.6065
\]

There is no need to add the 20 minutes already waited to the forecast time. Under the exponential model, time already waited does not change the distribution of the remaining time.

This does not say the event is bound to happen soon, nor does it say the remaining waiting time equals the average waiting time. It only asserts that the conditional distribution of the remaining waiting time is identical to the initial distribution.

## 7. The exponential distribution as the memoryless continuous distribution

Memorylessness is a very special property. If \(T\) is a non-negative random variable with a continuous distribution and positive survival function on the domain under consideration, the memoryless condition is equivalent to:

\[
S(s+t)=S(s)S(t)
\]

For a continuous survival function, non-degenerate solutions of this functional equation have the form:

\[
S(t)=e^{-\lambda t}
\]

with \(\lambda>0\). That is precisely the survival function of the exponential distribution.

Therefore, in the class of non-degenerate continuous distributions on non-negative time, the exponential distribution is the unique memoryless model.

Other time distributions, such as the uniform distribution, truncated normal distribution, or Weibull with shape parameter different from 1, generally do not have the memoryless property.

## 8. Hazard function and instantaneous event rate

In survival and reliability analysis, the **hazard rate** describes the rate at which an event occurs in a very short interval, given that the event has not occurred before.

For a random variable with a density:

\[
h(t)=\lim_{\Delta t\to0^+}
\frac{P(t\le T<t+\Delta t\mid T\ge t)}{\Delta t}
\]

When the functions are sufficiently smooth, we have:

\[
\boxed{h(t)=\frac{f_T(t)}{S_T(t)}}
\]

For the exponential distribution:

\[
h(t)=\frac{\lambda e^{-\lambda t}}{e^{-\lambda t}}
=\boxed{\lambda}
\]

The hazard function is constant, independent of time already survived or waited.

### Meaning in reliability

If \(T\) is the time until a component fails, the exponential model assumes the instantaneous failure rate is always \(\lambda\), as long as the component is still operating.

The survival function:

\[
R(t)=P(T>t)=e^{-\lambda t}
\]

is interpreted as the probability that the component is still operating after time \(t\).

This model is appropriate when assuming a nearly constant failure hazard. It does not describe every stage of a component's life cycle well: early-life failures due to manufacturing defects or wear-out increasing with age can cause the hazard to change over time.

## 9. Expected value, variance, and standard deviation

With \(T\sim\operatorname{Exp}(\lambda)\), the expected value is:

\[
\begin{aligned}
E[T]
&=\int_0^\infty t\lambda e^{-\lambda t}\,dt\\
&=\boxed{\frac1\lambda}
\end{aligned}
\]

This can be computed by integration by parts. Choose \(u=t\), \(dv=\lambda e^{-\lambda t}dt\), so \(du=dt\), \(v=-e^{-\lambda t}\). The boundary term at infinity vanishes and the remaining part is:

\[
\int_0^\infty e^{-\lambda t}\,dt=\frac1\lambda
\]

Second moment:

\[
E[T^2]=\int_0^\infty t^2\lambda e^{-\lambda t}\,dt
=\frac{2}{\lambda^2}
\]

Therefore the variance:

\[
\begin{aligned}
\operatorname{Var}(T)
&=E[T^2]-(E[T])^2\\
&=\frac2{\lambda^2}-\frac1{\lambda^2}\\
&=\boxed{\frac1{\lambda^2}}
\end{aligned}
\]

Standard deviation:

\[
\boxed{\sigma_T=\frac1\lambda}
\]

For the exponential distribution, the standard deviation equals the expected value. That reflects a relatively large relative variation in waiting times.

### Example

If \(\lambda=0.2\) events/minute:

\[
E[T]=5\text{ minutes}
\]

\[
\operatorname{Var}(T)=25\text{ minutes}^2,\qquad
\sigma_T=5\text{ minutes}
\]

An average waiting time of 5 minutes does not mean most waiting times cluster tightly around 5 minutes; the distribution has a long right tail.

## 10. Median and waiting-time quantiles

The \(p\)-th quantile is the time \(t_p\) such that:

\[
F_T(t_p)=p
\]

For the exponential distribution:

\[
1-e^{-\lambda t_p}=p
\]

It follows that:

\[
e^{-\lambda t_p}=1-p
\]

Taking the logarithm:

\[
\boxed{t_p=-\frac{\ln(1-p)}{\lambda}}
\]

### Median

The median corresponds to \(p=0.5\):

\[
\boxed{t_{0.5}=\frac{\ln2}{\lambda}}
\]

The median is smaller than the expected value because \(\ln2\approx0.693<1\).

### 90% quantile

With \(p=0.9\):

\[
t_{0.9}=-\frac{\ln0.1}{\lambda}
=\frac{\ln10}{\lambda}
\]

The 90% quantile is the threshold that 90% of waiting times do not exceed.

In system monitoring, quantiles often provide important complementary information to the mean value. If we need to bound the waiting time of most requests, we should look at an appropriate quantile instead of looking only at \(E[T]\).

## 11. Connection to the Poisson process

The exponential distribution is closely tied to a **homogeneous Poisson process** with rate \(\lambda\). Let \(N(t)\) be the number of events occurring in a time interval of length \(t\), measured from the start mark.

In a homogeneous Poisson process:

\[
N(t)\sim\operatorname{Poisson}(\lambda t)
\]

Therefore:

\[
P(N(t)=k)=e^{-\lambda t}\frac{(\lambda t)^k}{k!}
\]

The waiting time \(T_1\) until the first event is greater than \(t\) if and only if no events have occurred during that time interval:

\[
\begin{aligned}
P(T_1>t)
&=P(N(t)=0)\\
&=e^{-\lambda t}\frac{(\lambda t)^0}{0!}\\
&=\boxed{e^{-\lambda t}}
\end{aligned}
\]

This is precisely the survival function of the exponential distribution. Therefore:

\[
T_1\sim\operatorname{Exp}(\lambda)
\]

### Interarrival times between events

In a homogeneous Poisson process, the time intervals between two consecutive events are independent and identically distributed exponential random variables with rate \(\lambda\):

\[
T_1,T_2,\ldots\overset{\text{iid}}{\sim}
\operatorname{Exp}(\lambda)
\]

This independence and identical distribution rely on the assumptions of the Poisson process: constant rate and independent event counts across disjoint time intervals.

### Distinguishing rate and event count

- \(\lambda\) is the average rate per unit time.
- \(N(t)\) is the number of events in time interval \(t\).
- \(T_1\) is the waiting time until the first event.

The quantities are related by:

\[
E[N(t)]=\lambda t,\qquad E[T_1]=\frac1\lambda
\]

One must not confuse \(N(t)\), which is a discrete random variable, with \(T_1\), which is a continuous random variable.

## 12. Waiting time until the \(k\)-th event: Erlang distribution

Let \(T_1,\ldots,T_k\) be independent interarrival times between consecutive events in a homogeneous Poisson process, each having distribution \(\operatorname{Exp}(\lambda)\). The time from the start until the \(k\)-th event is:

\[
S_k=T_1+\cdots+T_k
\]

The sum of \(k\) independent exponential variables with the same rate follows an **Erlang** distribution (a special case of the Gamma distribution), with density:

\[
\boxed{
f_{S_k}(t)=
\begin{cases}
\dfrac{\lambda^k t^{k-1}e^{-\lambda t}}{(k-1)!},
&t\ge0\\
0,&t<0
\end{cases}}
\]

The CDF equals 0 when \(t<0\). For \(t\ge0\):

\[
\boxed{
F_{S_k}(t)=
1-e^{-\lambda t}\left(\sum_{j=0}^{k-1}\frac{(\lambda t)^j}{j!}\right),
\quad t\ge0
}
\]

Expected value and variance:

\[
E[S_k]=\frac{k}{\lambda},\qquad
\operatorname{Var}(S_k)=\frac{k}{\lambda^2}
\]

For example, if requests arrive according to a Poisson process with rate 2 requests/minute, the waiting time until the third request has expected value:

\[
E[S_3]=\frac32\text{ minutes}
\]

The waiting time until the first event follows an exponential distribution; the waiting time until the \(k\)-th event follows an Erlang distribution when \(k>1\).

## 13. Multiple competing events: exponential clocks

Suppose there are \(m\) independent event types. The waiting time until an event of type \(i\) is:

\[
T_i\sim\operatorname{Exp}(\lambda_i)
\]

and the \(T_i\) are independent. We are interested in the time until the first event across all types:

\[
T_{\min}=\min(T_1,\ldots,T_m)
\]

### Distribution of the minimum time

For \(t\ge0\):

\[
\begin{aligned}
P(T_{\min}>t)
&=P(T_1>t,\ldots,T_m>t)\\
&=\prod_{i=1}^{m}P(T_i>t)\\
&=\prod_{i=1}^{m}e^{-\lambda_i t}\\
&=e^{-t\sum_{i=1}^{m}\lambda_i}
\end{aligned}
\]

Therefore:

\[
\boxed{
T_{\min}\sim
\operatorname{Exp}\left(\sum_{i=1}^{m}\lambda_i\right)
}
\]

Independent rates add together.

### Probability of which event type occurs first

With two independent clocks:

\[
T_1\sim\operatorname{Exp}(\lambda_1),\quad
T_2\sim\operatorname{Exp}(\lambda_2)
\]

we have:

\[
P(T_1<T_2)=\frac{\lambda_1}{\lambda_1+\lambda_2}
\]

In general:

\[
\boxed{
P(T_i=\min_jT_j)=
\frac{\lambda_i}{\sum_{j=1}^{m}\lambda_j}
}
\]

because the variables have densities, the probability that two clocks tie at the exact same moment equals 0.

### Example

A server has two independent event types:

- New requests arrive at a rate of 4 times/second.
- A health-check signal arrives at a rate of 1 time/second.

The time until the next event of any type has total rate:

\[
\lambda_{\text{total}}=4+1=5\text{ events/second}
\]

Probability that the next event is a new request:

\[
P(\text{request arrives first})=\frac45=0.8
\]

The probability that the health-check signal arrives first is \(1/5=0.2\).

This result relies on the assumption that the two clocks are independent and have constant rates.

## 14. Applications in queues and computer systems

### Interarrival time between requests

If requests arrive according to a homogeneous Poisson process with rate \(\lambda\), the time intervals between two consecutive requests follow an exponential distribution. This model is commonly used as an input assumption in queueing theory.

### Service time

A queueing model may assume that the service time of each request is independent and follows an exponential distribution with rate \(\mu\). When combined with a Poisson arrival stream, the model is commonly called M/M/1 if there is one server and the corresponding queueing assumptions are satisfied.

Not every real system has exponential arrival times or service times. This is a model for analysis; data and assumptions must be checked before using the results.

### Time to failure

If the failure hazard of a component is constant with age, the time to failure can be modeled by the exponential distribution. The probability of still operating after time \(t\) is:

\[
R(t)=e^{-\lambda t}
\]

This model is simple and memoryless. If hazard increases due to wear-out or decreases after an early-failure phase, another model with time-varying hazard must be used.

### Event simulation

To simulate exponentially distributed interarrival times, if \(U\sim U(0,1)\), inverse transform sampling can be used:

\[
\boxed{T=-\frac{\ln U}{\lambda}}
\]

The resulting variable has distribution \(\operatorname{Exp}(\lambda)\). In implementation, \(U=0\) must be avoided so as not to take the logarithm of 0; pseudorandom number generators are typically handled to produce values in an appropriate open interval.

## 15. Checking a waiting-time model

Before choosing the exponential distribution, examine:

1. **Is the quantity non-negative?** Waiting times must be 0 or greater.
2. **Is the rate stable?** If the event rate changes over time, a homogeneous exponential model may not be appropriate.
3. **Are interarrival intervals independent?** A homogeneous Poisson process assumes counts on disjoint time intervals are independent.
4. **Is the hazard nearly constant?** This is an important signature of the exponential model in time-to-event analysis.
5. **Is memorylessness reasonable?** If time already waited changes the likelihood of the event occurring soon, the exponential model may not fit.
6. **Are units of \(\lambda\) consistent?** Do not mix a rate per second with time in minutes when computing \(\lambda t\).
7. **Are there multiple event mechanisms?** If there are multiple independent clocks, competing risks and total rate must be considered.

One can estimate \(\lambda\) from independent waiting-time data using the reciprocal of the sample mean:

\[
\widehat{\lambda}=\frac{1}{\overline{T}}
\]

This is the maximum likelihood estimate for an independent sample from the exponential distribution. However, estimating the parameter does not prove that the data truly follows an exponential distribution; model goodness of fit must be evaluated separately.

## 16. Distinguishing the exponential distribution from other time distributions

| Distribution | Characteristics | Model example |
|---|---|---|
| Exponential \(\operatorname{Exp}(\lambda)\) | Constant hazard, memoryless | Interarrival times of homogeneous Poisson |
| Weibull | Hazard can increase or decrease over time | Lifetimes with wear-out or changing risk |
| Gamma/Erlang | Sum of multiple independent exponential waiting times | Time until the \(k\)-th event |
| Log-normal | Logarithm of time is normally distributed | Time governed by many multiplicative factors |
| Continuous uniform | All subintervals of equal length have equal probability | Random time within a fixed window |

One should not choose the exponential distribution just because the quantity is time. There must be a reason based on the event-generating mechanism or empirical evidence supporting the constant-rate assumption.

## 17. Common mistakes

- **Confusing rate \(\lambda\) with average time:** expected value is \(1/\lambda\), not \(\lambda\).
- **Wrong units:** in \(e^{-\lambda t}\), the product \(\lambda t\) must be dimensionless.
- **Using density instead of probability:** \(f_T(t)\) is not \(P(T=t)\); interval probability must be integrated.
- **Confusing CDF with survival function:** \(F_T(t)=1-e^{-\lambda t}\), whereas \(P(T>t)=e^{-\lambda t}\).
- **Forgetting the domain \(t\ge0\):** negative waiting time has probability 0.
- **Misunderstanding memorylessness:** time already waited does not change the distribution of the remaining wait, but it does not guarantee the event will happen immediately.
- **Applying to changing rates:** the exponential distribution has constant hazard; time-varying rates usually require another model.
- **Assuming all inter-event times are independent exponential:** this holds in a homogeneous Poisson process, not in every event process.
- **Summing rates of dependent events:** the total-rate formula in competing clocks requires independent waiting times.
- **Using the exponential distribution for waiting until the \(k>1\)-th event:** the sum of \(k\) exponential waiting intervals follows an Erlang distribution, no longer a single exponential distribution.

## 18. Procedure for solving exponential distribution problems

When encountering a waiting-time problem:

1. Identify the random variable \(T\) and the time unit.
2. Check whether model assumptions fit the exponential distribution.
3. Determine the rate \(\lambda\) in the right unit.
4. Choose the formula: density, CDF, survival function, or interval probability.
5. Given having waited \(s\) without occurrence, use memorylessness to compute additional waiting time.
6. If mean, variance, or quantiles are needed, use the corresponding formulas.
7. If waiting until the \(k\)-th event, use the Erlang distribution.
8. If there are multiple independent clocks, use the total rate and the probability of which clock triggers first.
9. Check that probabilities lie in \([0,1]\), times are non-negative, and units are consistent.

## 19. Self-check

**Exercise 1.** If \(T\sim\operatorname{Exp}(2)\), what is the expected waiting time?

\[
E[T]=\frac12
\]

If \(\lambda\) has units of events/minute, then the expected value is \(0.5\) minutes.

**Exercise 2.** With \(\lambda=0.5\) events/second, what is the probability of waiting more than 4 seconds?

\[
P(T>4)=e^{-0.5\cdot4}=e^{-2}\approx0.1353
\]

**Exercise 3.** If we have waited 5 minutes without the event occurring, does the probability of having to wait more than an additional 2 minutes change?

No. By memorylessness:

\[
P(T>5+2\mid T>5)=P(T>2)=e^{-2\lambda}
\]

**Exercise 4.** A Poisson process has rate 6 events/hour. What is the average waiting time between two events?

\[
E[T]=\frac16\text{ hour}=10\text{ minutes}
\]

**Exercise 5.** Two independent clocks have rates 2 and 3 times/minute, respectively. What is the rate of the time until the first event?

\[
\lambda_{\min}=2+3=5\text{ times/minute}
\]

Probability that the first clock triggers first:

\[
P(T_1<T_2)=\frac25=0.4
\]

**Exercise 6.** What distribution does the time until the fourth event in a homogeneous Poisson process have?

It is the sum of four independent exponential waiting intervals with the same rate, so it has an Erlang distribution with shape \(k=4\) and rate \(\lambda\).

**Exercise 7.** A component has an exponentially distributed time to failure with \(\lambda=0.01\) times/hour. What is the probability that it is still operating after 100 hours?

\[
R(100)=P(T>100)=e^{-0.01\cdot100}=e^{-1}\approx0.3679
\]

The exponential distribution describes waiting time with a constant rate and has the memoryless property. The density function, CDF, and survival function allow computing probabilities before, after, or within a time interval; expected value and quantiles summarize typical waiting levels. When tied to a Poisson process, the exponential distribution describes the spacing between events, while the sum of multiple waiting intervals forms the Erlang distribution. Choosing the right model requires checking the rate, independence, units, and the actual mechanism generating the events.