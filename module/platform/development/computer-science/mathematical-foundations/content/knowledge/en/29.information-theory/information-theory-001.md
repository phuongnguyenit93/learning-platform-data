# Self-information and surprise of an outcome

## 1. How much information does an outcome carry?

Suppose a monitoring system records the state of a server. The state "operating normally" appears almost all the time, while the state "disconnected" is very rare. When receiving a disconnection notification, we usually find it more noteworthy than a normal notification. Information theory captures this intuition by assigning a larger amount of information to an outcome with a smaller probability.

The quantity that measures the amount of information associated with a specific outcome is called **self-information** or **surprisal**. It depends on the probability of the outcome under a defined probability model.

An outcome that is certain to occur provides no new information under this measure. A rare outcome has a large amount of self-information. The logarithmic formula turns the inverse relationship between probability and surprise into a convenient additive operation.

## 2. Definition of self-information

Given an event \(A\) with probability \(P(A)=p\), where \(0<p\le1\). The self-information of event \(A\), in logarithm base \(b>1\), is defined as:

\[
\boxed{I(A)=-\log_b P(A).}
\]

If we consider a specific outcome \(x\) of a discrete random variable \(X\), we write:

\[
\boxed{I(x)=-\log_b P(X=x).}
\]

Since probability lies in \((0,1]\), \(I(A)\ge0\). As probability decreases, self-information increases.

### 2.1. Choosing the logarithm base and units

The unit of self-information depends on the base \(b\):

| Base \(b\) | Unit | Formula |
|---:|---|---|
| 2 | bit | \(I(A)=-\log_2P(A)\) |
| \(e\) | nat | \(I(A)=-\ln P(A)\) |
| 10 | hartley (dit) | \(I(A)=-\log_{10}P(A)\) |

In computer science and data coding, the bit is the most commonly used unit. When the base is not explicitly stated, the examples in this lesson default to base-2 logarithm.

The units differ only by a change-of-base factor:

\[
I_{\mathrm{nat}}(A)=I_{\mathrm{bit}}(A)\ln 2.
\]

Changing the base does not alter the ordering of surprise levels across outcomes; it only changes the scale.

### 2.2. Boundary cases

- If \(P(A)=1\), then \(I(A)=-\log_b1=0\). A certain event produces no surprise.
- If \(0<P(A)<1\), self-information is positive.
- If \(P(A)=0\), the formula has the limit \(I(A)\to+\infty\) as probability approaches 0. A probability-0 event cannot occur in a discrete model; therefore there is no observed outcome to assign a finite value under this formula.

Do not substitute negative probabilities or probabilities greater than 1 into the formula. If a model assigns such probabilities, the model itself is invalid.

## 3. Properties of self-information

### 3.1. Smaller probability yields larger self-information

The function \(-\log_b p\) is decreasing in \(p\) on the interval \(0<p\le1\). Therefore:

\[
P(A)<P(B)\quad\Longrightarrow\quad I(A)>I(B).
\]

For example, an alert with probability 1/1000 carries more self-information than an alert with probability 1/10. This only speaks to rarity under the probability model; it does not by itself tell us which alert is more important in terms of practical consequences.

### 3.2. Self-information of independent events is additive

If \(A\) and \(B\) are independent, then

\[
P(A\cap B)=P(A)P(B).
\]

The self-information of both occurring together is

\[
\begin{aligned}
I(A\cap B)
&=-\log_b P(A\cap B)\\
&=-\log_b(P(A)P(B))\\
&=-\log_bP(A)-\log_bP(B)\\
&=I(A)+I(B).
\end{aligned}
\]

Therefore:

\[
\boxed{I(A\cap B)=I(A)+I(B)\quad\text{when }A,B\text{ are independent}.}
\]

If two events are dependent, one must not automatically add their individual self-informations. Instead, conditional probability must be used:

\[
P(A\cap B)=P(A)P(B\mid A),
\]

so

\[
\boxed{I(A\cap B)=I(A)+I(B\mid A),}
\]

where \(I(B\mid A)=-\log_bP(B\mid A)\) is the conditional self-information of \(B\) given that \(A\) has occurred.

### 3.3. An outcome in a uniform space

If an experiment has \(N\) equally likely outcomes, each outcome has probability \(1/N\). The self-information of an outcome is

\[
I(x)=-\log_2\frac1N=\log_2N\text{ bits}.
\]

For example, flipping a fair coin has two equally likely outcomes, so each outcome carries 1 bit of self-information. Rolling a fair die has six outcomes, so each outcome carries \(\log_2 6\approx2.585\) bits.

## 4. Examples of computing self-information

### 4.1. Flipping a fair coin

For a fair coin:

\[
P(\text{heads})=P(\text{tails})=\frac12.
\]

The self-information of each outcome is

\[
I(\text{heads})=-\log_2\frac12=1\text{ bit}.
\]

The two outcomes have the same probability and therefore the same self-information.

### 4.2. Rolling a fair die

For a fair six-sided die, each face has probability \(1/6\). The self-information when face 4 appears is

\[
I(4)=-\log_2\frac16=\log_2 6\approx2.585\text{ bits}.
\]

If we consider the event "rolling an even number", the probability is \(3/6=1/2\), so

\[
I(\text{even})=-\log_2\frac12=1\text{ bit}.
\]

Note that the specific outcome "face 4" and the event "even number" are not the same object: face 4 is a single outcome, whereas an even number is an event consisting of three outcomes.

### 4.3. A rare alert

Suppose in an operational model, the probability that a server disconnects within a given time period is \(0.001\). The self-information of this event in bits is

\[
\begin{aligned}
I(\text{disconnected})
&=-\log_2(0.001)\\
&\approx9.966\text{ bits}.
\end{aligned}
\]

If the event "server operating normally" has probability \(0.999\), its self-information is

\[
I(\text{normal})=-\log_2(0.999)\approx0.00144\text{ bits}.
\]

The disconnection message has much higher surprise under this model. However, self-information does not measure the severity of an incident; severity also depends on impact, downtime, and service requirements.

## 5. Conditional self-information

When prior information is already known, the probability of a subsequent outcome may change. For two events \(A,B\), if \(P(A)>0\), the conditional probability is

\[
P(B\mid A)=\frac{P(A\cap B)}{P(A)}.
\]

Conditional self-information is defined as:

\[
\boxed{I(B\mid A)=-\log_bP(B\mid A).}
\]

Conditional self-information measures the remaining surprise about \(B\) after \(A\) is known. If \(A\) makes \(B\) certain, \(P(B\mid A)=1\) and \(I(B\mid A)=0\). If \(A\) makes \(B\) less likely, conditional self-information increases.

### Example: two coin flips

Flip a fair coin twice. Let:

- \(A\): the first flip lands heads.
- \(B\): the second flip lands heads.

The two flips are independent, so

\[
P(B\mid A)=P(B)=\frac12.
\]

Therefore:

\[
I(B\mid A)=-\log_2\frac12=1\text{ bit}.
\]

Knowing the outcome of the first flip does not change the surprise of the second flip.

If we replace the experiment with drawing two cards consecutively without replacement, the first outcome can change the probabilities for the second. In that case, conditional self-information must be computed from the updated probability.

## 6. Self-information of a sequence of outcomes

Suppose we observe a sequence of outcomes \(x_1,x_2,\ldots,x_n\). The joint probability can be factored by the chain rule:

\[
P(x_1,\ldots,x_n)
=P(x_1)\prod_{i=2}^{n}P(x_i\mid x_1,\ldots,x_{i-1}).
\]

Taking the negative logarithm of both sides:

\[
\boxed{
I(x_1,\ldots,x_n)
=I(x_1)+\sum_{i=2}^{n}I(x_i\mid x_1,\ldots,x_{i-1}).
}
\]

This is the general additive form for a sequence of outcomes, without requiring the outcomes to be independent. Each term contributes the amount of new information after the prior history is known.

If \(X_1,\ldots,X_n\) are independent, the conditional probabilities equal their corresponding marginal probabilities. Then:

\[
I(x_1,\ldots,x_n)=\sum_{i=1}^{n}I(x_i).
\]

### Example: independent bit string

Suppose each bit is generated independently, with probability \(1/4\) for 1 and \(3/4\) for 0. The probability of the string 101 is

\[
P(101)=\frac14\cdot\frac34\cdot\frac14
=\frac3{64}.
\]

The self-information of the string is:

\[
\begin{aligned}
I(101)
&=-\log_2\frac3{64}\\
&=\log_2\frac{64}{3}\\
&\approx4.415\text{ bits}.
\end{aligned}
\]

We can also sum the self-information of each bit:

\[
I(1)+I(0)+I(1)
=2+\log_2\frac43+2
\approx4.415\text{ bits}.
\]

The two methods yield the same result because the bits are independent.

## 7. Connection to information coding

Self-information has an important interpretation in coding: rare outcomes require a longer description if we want to efficiently encode many outcomes with different probabilities.

For an outcome \(x\) with probability \(p(x)\), the ideal code length under the information measure is

\[
\ell(x)\approx-\log_2p(x).
\]

If the probability is the reciprocal of a power of 2, such as \(p(x)=2^{-k}\), then the self-information is exactly \(k\) bits. A \(k\)-bit binary code can represent one of \(2^k\) distinct strings.

In practice, codeword lengths must be integers in bits, and codewords usually must satisfy unique decodability conditions such as the prefix property. Therefore, the code length of an individual outcome need not equal its self-information exactly. Coding algorithms such as Huffman coding and arithmetic coding aim to achieve an average length close to the limit determined by entropy.

Self-information is the amount of information of an outcome that has occurred; entropy is the average value of self-information before the outcome is known. The two concepts are closely related but not identical.

## 8. Distinguishing self-information from entropy

Given a discrete random variable \(X\) with outcomes \(x\) and probabilities \(p(x)\). The self-information of an outcome is

\[
I(x)=-\log_2p(x).
\]

The entropy of \(X\) is the expectation of self-information:

\[
\boxed{
H(X)=E[I(X)]
=-\sum_xp(x)\log_2p(x).
}
\]

Therefore:

- \(I(x)\) depends on the specific outcome that occurred.
- \(H(X)\) describes the average amount of self-information before observing the outcome.

### Example: fair coin and biased coin

For a fair coin, both outcomes have probability \(1/2\), so each outcome carries 1 bit and the entropy is 1 bit.

For a coin with probability of heads \(0.9\) and tails \(0.1\):

\[
I(\text{heads})=-\log_2(0.9)\approx0.152,
\]

\[
I(\text{tails})=-\log_2(0.1)\approx3.322.
\]

The tails outcome is rarer and thus carries more self-information. But entropy is a weighted average:

\[
\begin{aligned}
H(X)
&=0.9(-\log_2 0.9)+0.1(-\log_2 0.1)\\
&\approx0.469\text{ bits}.
\end{aligned}
\]

The entropy is less than 1 bit because heads occurs very frequently, so on average we are less surprised than with a fair coin.

## 9. Self-information in anomaly detection

A practical application is detecting rare events in logs, network traffic, or user behavior. If a probability model assigns a very low probability to an observed sample, that sample has high self-information and can be flagged for inspection.

For example, a login system has a probability model for location, time, and device. A login from an unseen device may have a low probability under the model, and therefore high self-information. The system can use this score as an alert signal.

However, caution is needed:

1. A rare event is not necessarily a dangerous event. A user may be traveling on business or legitimately switching devices.
2. An inaccurate probability model or unrepresentative training data can cause normal events to be assigned overly low probabilities.
3. Self-information only evaluates rarity under the model, not the cause or intent.
4. In data with dependencies, conditional probabilities or an appropriate sequence model must be used rather than multiplying marginal probabilities as if all events were independent.

A practical system usually combines self-information with risk thresholds, business rules, and additional verification steps.

## 10. Common misconceptions

1. **Thinking small probability produces small self-information.** The formula has a negative sign in front of the logarithm; the smaller the probability, the larger the self-information.
2. **Confusing self-information with probability.** Probability lies in \([0,1]\), whereas self-information is non-negative and can grow arbitrarily large as probability approaches 0.
3. **Ignoring the logarithm base.** Values in bits, nats, and hartleys differ; the unit must be stated clearly when reporting.
4. **Adding self-information of dependent events.** Direct addition only applies under independence; in general, conditional self-information is required.
5. **Confusing self-information with entropy.** Self-information is the value for a specific outcome; entropy is the average over a distribution.
6. **Treating a high surprise score as proof of a fault.** A rare event can be completely valid; the model and context must be checked.
7. **Using point density as probability.** For continuous variables, the probability of a single point is usually 0. One must compute the probability of an interval or region before taking the logarithm.

## 11. Procedure for computing self-information

When solving a problem, follow this sequence:

1. Clearly identify whether the object under consideration is a specific outcome or an event consisting of multiple outcomes.
2. Determine the probability of the object under the model and check \(0<p\le1\).
3. Choose the logarithm base matching the desired unit; in digital computing problems, base 2 is typically chosen.
4. Compute \(I=-\log_b p\), keeping sufficient digits in intermediate steps and rounding at the final result.
5. If considering multiple events, check independence before adding self-informations; if dependent, use conditional probability.
6. If considering a sequence, factor the joint probability using the chain rule.
7. Interpret the value in terms of rarity under the model, without inferring severity or causality directly.

## 12. Self-check exercises

**Exercise 1.** An outcome has probability \(1/8\). How many bits is the self-information of the outcome?

\[
I=-\log_2\frac18=3\text{ bits}.
\]

**Exercise 2.** One event has probability \(0.25\), and another event has probability \(0.5\). If they are independent, what is the self-information of both occurring together?

Due to independence, the joint probability is \(0.25\cdot0.5=0.125=1/8\). Therefore:

\[
I(A\cap B)=-\log_2\frac18=3\text{ bits}.
\]

The result also equals \(-\log_2 0.25-\log_2 0.5=2+1=3\) bits.

**Exercise 3.** An event has probability \(0.01\). Compute its self-information in bits, rounded to three decimal places.

\[
I=-\log_2(0.01)\approx6.644\text{ bits}.
\]

**Exercise 4.** If \(P(B\mid A)=1\), what is the conditional self-information of \(B\) given \(A\)?

\[
I(B\mid A)=-\log_2(1)=0\text{ bits}.
\]

Once \(A\) is known, event \(B\) is certain, so no surprise remains.

**Exercise 5.** Two events \(A\) and \(B\) are independent, with \(P(A)=1/4\) and \(P(B)=1/8\). How many bits is the self-information of the outcome that both occur?

\[
P(A\cap B)=\frac14\cdot\frac18=\frac1{32},
\qquad I(A\cap B)=\log_2 32=5\text{ bits}.
\]

**Exercise 6.** Why is an event with high self-information not necessarily a security incident?

Self-information only reflects low probability under a model. The event may be rare yet legitimate, or the model may not have learned all normal behaviors sufficiently. Drawing conclusions about security requires additional context, other signals, and verification steps.

These exercises respectively check the basic formula, additivity under independence, the bit unit, conditional self-information, and how to interpret surprise scores in applications.
