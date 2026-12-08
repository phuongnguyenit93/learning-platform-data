# Probability, Conditional Probability, and Independence

A program can answer "2 + 3 = 5" with certainty, yet many real-world problems do not have deterministic answers like that. Networks drop packets, sensors misread values, users skip recommendations, and fraud detectors raise false alarms. **Probability** provides the mathematical language to model, combine, and update uncertainty.

Three concepts are especially vital: **the probability of an event**, **conditional probability given new information**, and **independence between events**. Mastering them avoids common mistakes like thinking "a test is 90% accurate" means "90% of alerts are true", or assuming two failures in separate components must be independent.

This is core mathematical knowledge for computer science, connecting computational thinking, data representation, logic, algorithms, complexity, operating systems, networks, databases, and data-driven decision making.

## Learning Objectives

After this lesson, you can:

1. Describe random experiments, sample spaces, events, and probabilities; identify when counting equally likely cases applies.
2. Use the addition rule, multiplication rule, complement rule, and conditional probability.
3. Apply the law of total probability and Bayes' theorem, and explain the role of **base rates**.
4. Test whether two events are independent; distinguish independence from mutual exclusivity.
5. Distinguish pairwise independence, mutual independence, and conditional independence.
6. Translate formulas into Python examples, check assumptions, and spot pitfalls when estimating probabilities from real data.

## 1. Random Experiments, Sample Spaces, and Events

A **random experiment** is a process whose possible outcomes can be described even though the specific outcome is unknown beforehand. Each single result is an **elementary outcome**.

The **sample space**, denoted \(\Omega\), is the set of all possible outcomes. An **event** is a subset of \(\Omega\). An event occurs when the actual outcome belongs to that subset.

Example: rolling a **fair** six-sided die labeled 1 through 6:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Let:

- \(A=\{2,4,6\}\): "even number".
- \(B=\{4,5,6\}\): "greater than 3".
- \(A\cap B=\{4,6\}\): "both even and greater than 3".
- \(A\cup B=\{2,4,5,6\}\): "even or greater than 3".
- \(A^c=\{1,3,5\}\): "not even", with complement taken in \(\Omega\).

Assuming all six faces are equally likely, \(P(A)=3/6=1/2\) and \(P(B)=3/6=1/2\).

### 1.1. Fundamental Rules of Probability

For any valid probability model:

1. Every event \(A\) satisfies \(0\le P(A)\le 1\).
2. \(P(\Omega)=1\) and \(P(\varnothing)=0\).
3. For **mutually exclusive** events \(A,B\), meaning \(A\cap B=\varnothing\), we have \(P(A\cup B)=P(A)+P(B)\).
4. For a countable family of pairwise mutually exclusive events, the probability of their union equals the sum of their probabilities (*countable additivity*).

The three foundational axioms are **non-negativity**, **normalization**, and **countable additivity**. Other useful rules follow from them.

In a **finite, equally likely sample space**:

\[
P(A)=\frac{\text{number of outcomes in }A}
{\text{total number of possible outcomes}}.
\]

**Warning on assumptions:** this counting formula holds directly only when elementary outcomes are **equally likely**. For a loaded die, faces have unequal probabilities and you must sum face probabilities rather than taking face-count ratios.

### 1.2. Probability Is Not "Absolute Certainty"

A probability of 0.2 is a number in a **model** for an event; it does not mean every batch of five trials produces the event exactly once. Across many independent, identically distributed trials, observed relative frequencies tend to stabilize near the probability as trials grow, yet short runs can fluctuate considerably.

In this lesson, we focus mainly on **discrete events** with well-defined probabilities. For continuous variables, an exact point value can have probability 0 while still being a possible outcome; in that setting, intervals and probability densities are appropriate.

## 2. Addition, Complements, and Set Operations on Events

Set operations correspond to familiar logical conditions:

| Event operation | Logical equivalent | Meaning |
| --- | --- | --- |
| \(A\cap B\) | A **and** B | Both occur |
| \(A\cup B\) | A **or** B (inclusive) | At least one event occurs |
| \(A^c\) | **not** A | A does not occur |
| \(A\setminus B\) | A and not B | A occurs and B does not |

### 2.1. Complement Probability

\[
P(A^c)=1-P(A).
\]

For example, the probability of **not** rolling an even number is \(1-1/2=1/2\).

The complement rule is especially helpful when the target event is complex while its complement is simple. For example, "at least one 6 in three rolls" can be computed via "no 6 in any roll", assuming independent rolls:

\[
P(\text{at least one 6})
=1-\left(\frac56\right)^3
=\frac{91}{216}\approx 42.13\%.
\]

The exponent above relies on **assuming independent rolls**; do not use it if trials influence one another.

### 2.2. General Addition Rule

For any two events:

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A\cap B).}
\]

We subtract the intersection because adding \(P(A)+P(B)\) counts outcomes in both events twice.

In the die example:

\[
P(A\cup B)=\frac36+\frac36-\frac26=\frac46=\frac23.
\]

If `A` and `B` are mutually exclusive, the intersection probability is 0 and the rule simplifies to plain addition. If `A` and `B` can occur together, omitting the intersection overcounts.

## 3. Conditional Probability: New Information Changes the Space

**Conditional probability**, denoted \(P(A\mid B)\), is the probability of `A` **given that B has occurred**:

\[
\boxed{P(A\mid B)=\frac{P(A\cap B)}{P(B)}},
\qquad P(B)>0.
\]

Intuition: once `B` is known, we restrict attention to outcomes inside `B`. Out of those remaining valid outcomes, what fraction also belong to `A`?

### 3.1. Example with the Same Die

Again with \(A=\{2,4,6\}\) and \(B=\{4,5,6\}\):

\[
P(A)=\frac36=\frac12,
\quad
P(B)=\frac36=\frac12,
\quad
P(A\cap B)=\frac26=\frac13.
\]

Hence:

\[
P(A\mid B)=\frac{2/6}{3/6}=\frac23.
\]

Before knowing the roll is greater than 3, the probability of an even number is **1/2**. Once we know the roll can only be 4, 5, or 6, the probability of even rises to **2/3**.

| Outcome | In A: even? | In B: > 3? | Still considered given B? |
| ---: | :---: | :---: | :---: |
| 1 | No | No | No |
| 2 | Yes | No | No |
| 3 | No | No | No |
| 4 | Yes | Yes | Yes |
| 5 | No | Yes | Yes |
| 6 | Yes | Yes | Yes |

Here `B` acts as a **conditioning event**, not a new independent random draw. We are still modeling **the exact same die roll**.

### 3.2. Order Inside the Notation Matters

\(P(A\mid B)\) and \(P(B\mid A)\) are generally **not equal**. In a system example:

- \(A\): "transaction is fraudulent".
- \(B\): "system raises an alert".

\(P(B\mid A)\) measures the alert rate **among fraudulent transactions**; \(P(A\mid B)\) measures the fraud rate **among alerted transactions**. The two questions differ because the conditioning population differs.

### 3.3. When the Conditioning Event Has Probability Zero

The ratio formula above is **undefined when \(P(B)=0\)**. You cannot divide by 0 and declare the probability 0 or 1. In continuous probability, conditioning on a single zero-probability value requires conditional distributions or densities beyond this elementary formula.

## 4. Multiplication Rule and Chain Rule

Rearranging the conditional probability definition gives:

\[
\boxed{P(A\cap B)=P(B)\,P(A\mid B)}
=P(A)\,P(B\mid A).
\]

This is the **multiplication rule**; it holds for all events whenever the conditional probability used is defined. It does not require independence.

### Example: Drawing Two Marbles Without Replacement

A bag holds **2 red marbles** and **1 blue marble**. Draw one at random, then draw a second **without replacement**:

- \(R_1\): first draw is red, \(P(R_1)=2/3\).
- After drawing one red marble, one red and one blue remain, so \(P(R_2\mid R_1)=1/2\).
- Probability both draws are red:

\[
P(R_1\cap R_2)=\frac23\cdot\frac12=\frac13.
\]

Mistakenly assuming independent draws and computing \((2/3)^2=4/9\) gives the wrong answer because the first draw changes the bag's composition.

### Chain Rule for Multiple Events

For three events:

\[
P(A\cap B\cap C)=P(A)\,P(B\mid A)\,P(C\mid A\cap B),
\]

provided the conditional probabilities used are defined. In general, the probability of a sequence of events factors into a product of sequential conditional probabilities.

**Important:** the chain rule **does not** require independence. Replacing conditional probabilities with marginal probabilities is valid only when the corresponding independence assumptions truly hold.

## 5. Law of Total Probability: Computing Probability Across Groups

In many problems, it is easier to compute the probability of event `A` **within each subgroup** than across the entire population directly.

Suppose \(B_1,B_2,\ldots,B_k\) are **pairwise mutually exclusive** groups whose union is \(\Omega\), with all \(P(B_i)>0\). Then:

\[
\boxed{P(A)=\sum_{i=1}^{k}P(A\mid B_i)P(B_i).}
\]

This is the **law of total probability**.

### Example: Anomaly Detection System

Suppose a system has a test model with probabilities:

- \(F\): transaction is truly fraudulent, \(P(F)=1\%=0.01\).
- \(F^c\): transaction is normal, \(P(F^c)=99\%=0.99\).
- \(C\): system raises an alert.
- True-positive rate among fraudulent transactions: \(P(C\mid F)=90\%=0.90\).
- False-positive rate among normal transactions: \(P(C\mid F^c)=5\%=0.05\).

Fraudulent and normal form a **partition**. Therefore:

\[
\begin{aligned}
P(C)
&=P(C\mid F)P(F)+P(C\mid F^c)P(F^c)\\
&=0.90\cdot0.01+0.05\cdot0.99\\
&=0.009+0.0495\\
&=0.0585=5.85\%.
\end{aligned}
\]

That means in this model, **about 5.85% of transactions trigger an alert**, even though only **1% of transactions are actually fraudulent**. The two percentages measure different things.

## 6. Bayes' Theorem: Reversing Conditioning Properly

**Bayes' theorem** computes the probability of a hypothesis after observing evidence:

\[
\boxed{P(F\mid C)=\frac{P(C\mid F)P(F)}{P(C)}},
\qquad P(C)>0.
\]

Substituting numbers from the example above:

\[
\begin{aligned}
P(F\mid C)
&=\frac{0.90\cdot0.01}{0.0585}\\
&=\frac{0.009}{0.0585}
=\frac{2}{13}\\
&\approx 0.153846=15.38\%.
\end{aligned}
\]

**Conclusion:** when a transaction triggers an alert, the probability it is actually fraudulent in this model is roughly **15.38%**, even though the detector catches 90% of fraud.

### 6.1. Thinking in Counts Rather Than Formulas Alone

Consider a **hypothetical batch of 10,000 transactions**, with counts matching the exact rates above for illustration:

| True status | Alerted | Not alerted | Total |
| --- | ---: | ---: | ---: |
| Fraud | 90 | 10 | 100 |
| Normal | 495 | 9,405 | 9,900 |
| **Total** | **585** | **9,415** | **10,000** |

Out of **585** alerted transactions:

- **90** are truly fraudulent.
- **495** are normal transactions flagged falsely.
- The fraud rate among alerted transactions is \(90/585=2/13\approx15.38\%\).

This is an **arithmetic illustration using exact expected counts**, not the outcome of a single real sample: real random samples fluctuate around these counts.

### 6.2. Distinguishing the Metrics

| Metric | Formula | In the example |
| --- | --- | ---: |
| Fraud prevalence (*base rate*) | \(P(F)\) | 1% |
| Sensitivity (*recall*) | \(P(C\mid F)\) | 90% |
| False-positive rate | \(P(C\mid F^c)\) | 5% |
| Specificity | \(P(C^c\mid F^c)\) | 95% |
| Positive predictive value (*precision/PPV*) | \(P(F\mid C)\) | approx. 15.38% |

The **base rate** is critical: when the true event is rare, false alarms from the huge normal group can easily outnumber true alarms. **Base-rate neglect** occurs when someone focuses on sensitivity while ignoring the prior distribution of groups.

### 6.3. Updating Probability Given Evidence

Bayes expresses an update process:

~~~mermaid
flowchart LR
    A["Hypothesis: fraud<br/>P(F) = 1%"] --> C["Combine evidence<br/>P(C|F), P(C|not F)"]
    B["Observation: alert raised"] --> C
    C --> D["Posterior probability<br/>P(F|C) ≈ 15.38%"]
~~~

The result remains a **conditional probability under the model**, not a guarantee that a specific transaction is definitely fraudulent or benign. Decisions to block, review manually, or request verification must weigh error costs, benefits, policies, and user impact.

## 7. Independence: Knowing B Does Not Change A's Probability

Two events `A` and `B` are **independent** when:

\[
\boxed{P(A\cap B)=P(A)P(B).}
\]

When \(P(B)>0\), this is equivalent to:

\[
P(A\mid B)=P(A).
\]

When \(P(A)>0\), it is also equivalent to \(P(B\mid A)=P(B)\).

**Intuition:** knowing `B` occurred provides no information that changes the probability of `A`. Yet independence is a **property of the probability distribution**, not something you can infer merely because two events have different names or happen in different places.

### 7.1. Two Independent Coin Tosses

Suppose two fair coins are tossed **independently**; the sample space has four equally likely outcomes:

\[
\Omega=\{HH,HT,TH,TT\}.
\]

Let A = "first coin is H", B = "second coin is H". Then:

\[
P(A)=P(B)=\frac12,\qquad
P(A\cap B)=\frac14=\frac12\cdot\frac12.
\]

Hence `A` and `B` are independent. If the tosses are coupled by the same mechanism or biased differently, re-specify the model before using this formula.

### 7.2. Two Events on One Die Are Usually Not Independent

With A = "even" and B = "greater than 3" from Section 1:

\[
P(A\cap B)=\frac{2}{6}=\frac13,
\quad
P(A)P(B)=\frac12\cdot\frac12=\frac14.
\]

Because \(1/3\ne1/4\), **A and B are not independent**.

We also see immediately \(P(A\mid B)=2/3\ne P(A)=1/2\): knowing `B` alters the likelihood of `A`.

### 7.3. What Constitutes a Test of Independence?

For an **exactly known distribution**, check independence by comparing \(P(A\cap B)\) with \(P(A)P(B)\).

For **finite observed data**, sample frequencies usually do not match exactly even when the generating mechanism is independent. A small difference **does not automatically prove dependence**; one must assess uncertainty, sample size, and possibly apply an appropriate statistical test.

Conversely, a small sample happening to satisfy \(P(A\cap B)\approx P(A)P(B)\) also **does not prove absolute independence**. It is empirical evidence to be interpreted within a model.

## 8. Independence Does Not Mean Mutually Exclusive

This is a very common confusion:

- **Mutually exclusive:** \(A\cap B=\varnothing\). Two events **cannot occur simultaneously**.
- **Independent:** \(P(A\cap B)=P(A)P(B)\). Knowing one occurred **does not change** the probability of the other.

| Property | Mutually exclusive | Independent |
| --- | --- | --- |
| Core question | Can both happen together? | Does knowing B change A's probability? |
| Mathematical condition | \(P(A\cap B)=0\) (empty intersection for mutually exclusive sets) | \(P(A\cap B)=P(A)P(B)\) |
| Die example | Rolling exactly 1 and rolling exactly 6 | First coin H and second coin H, when independent |
| Two positive-probability events | If mutually exclusive, then **not independent** | If independent, then **not mutually exclusive** |

Why can two positive-probability mutually exclusive events never be independent? Once `A` occurs, `B` definitely cannot occur, so \(P(B\mid A)=0\), whereas \(P(B)>0\).

**Exception to remember:** an event with probability 0 is independent of every event under the product definition. Thus the statement "mutually exclusive implies not independent" requires **both events to have positive probability**. In continuous models, "probability 0" also does not necessarily mean set-theoretically "impossible".

## 9. Conditional Independence: Dependence Can Arise from a Common Cause

Two events `X` and `Y` are **conditionally independent given H** if, given `H` occurring with positive probability:

\[
\boxed{P(X\cap Y\mid H)=P(X\mid H)P(Y\mid H).}
\]

This concept is often stated with a **random variable H**: `X` and `Y` are independent **given the value of H**, meaning the product relation holds for every value of `H` with positive probability.

### 9.1. Example: Two Requests to One Server

Suppose `H` describes server health during a time window:

- `X`: request 1 succeeds.
- `Y`: request 2 succeeds.
- `H` = "healthy"; \(P(H)=0.5\).
- \(H^c\) = "degraded"; \(P(H^c)=0.5\).

Assume **by model**:

- When the server is healthy, each request succeeds with probability 0.9; `X` and `Y` are **conditionally independent given H**.
- When the server is degraded, each request succeeds with probability 0.4; `X` and `Y` are **conditionally independent given \(H^c\)**.

Common-factor diagram:

~~~mermaid
flowchart TD
    H["Server status H"] --> X["Request X succeeds"]
    H --> Y["Request Y succeeds"]
~~~

**Given the server is healthy:**

\[
P(X\cap Y\mid H)=0.9\times0.9=0.81.
\]

**Given the server is degraded:**

\[
P(X\cap Y\mid H^c)=0.4\times0.4=0.16.
\]

**When server status is unknown:**

\[
\begin{aligned}
P(X)&=0.5\cdot0.9+0.5\cdot0.4=0.65,\\
P(Y)&=0.65,\\
P(X\cap Y)&=0.5\cdot0.81+0.5\cdot0.16=0.485.
\end{aligned}
\]

If `X` and `Y` were unconditionally independent, we would have \(P(X\cap Y)=0.65^2=0.4225\). Yet the true model value is **0.485**, so **they are dependent when H is unknown**.

**Interpretation:** both requests share system state. Observing one request succeed raises the likelihood that the server is healthy; that information shifts the probability that the other request also succeeds. Once `H` is known, the model assumes remaining causes of the two outcomes are independent.

### 9.2. Why Conditioning Can Change Independence

**Unconditional independence** and **conditional independence** are different statements. Independence can appear or vanish when new information is revealed. Never automatically assume:

- "Independent given H" \(\Rightarrow\) "independent without knowing H".
- "Independent without knowing H" \(\Rightarrow\) "independent given H".

Whether independence survives conditioning must be verified from the distribution under consideration.

### 9.3. Connection to Machine Learning Models

**Naive Bayes** assumes input features are **conditionally independent given the class label**. That assumption factors the joint probability into a product of simpler probabilities, making computation and estimation efficient. However, if features remain strongly correlated even after knowing the label, output probabilities can become biased or poorly calibrated. The word "naive" highlights this simplifying assumption, not evidence that every dataset obeys it.

## 10. Pairwise Independence Is Not Enough for Mutual Independence

For **three events** `A, B, C`, **pairwise independence** only requires:

\[
\begin{aligned}
P(A\cap B)&=P(A)P(B),\\
P(A\cap C)&=P(A)P(C),\\
P(B\cap C)&=P(B)P(C).
\end{aligned}
\]

For **three events to be mutually independent**, they must also satisfy:

\[
P(A\cap B\cap C)=P(A)P(B)P(C).
\]

### Two-Coin Counterexample

Toss two fair coins independently; the four outcomes HH, HT, TH, TT are equally likely. Define:

- A = "first coin is H": \(\{HH,HT\}\).
- B = "second coin is H": \(\{HH,TH\}\).
- C = "both coins match": \(\{HH,TT\}\).

Each event has probability \(1/2\). The intersection of **any pair** is a single outcome, so it has probability \(1/4=(1/2)(1/2)\). Thus `A, B, C` are **pairwise independent**.

Yet \(A\cap B\cap C=\{HH\}\), with probability \(1/4\), whereas:

\[
P(A)P(B)P(C)=\frac12\cdot\frac12\cdot\frac12=\frac18.
\]

Since \(1/4\ne1/8\), the three events are **not mutually independent**.

For many events, mutual independence requires the product rule to hold for **every subset of at least two events**, not just pairs. This detail matters when analyzing systems with multiple components, sensors, or failure sources.

## 11. Estimating Probabilities from Data: Assumptions, Samples, and Bias

The formulas above use probabilities from a **model**. In practice, those probabilities must often be **estimated** from logs, transactions, experiments, or collected data.

Given a well-defined dataset, we can estimate:

\[
\widehat{P}(A)=\frac{N(A)}{N},
\qquad
\widehat{P}(A\mid B)=\frac{N(A\cap B)}{N(B)},
\quad N(B)>0.
\]

Here \(N\) is the number of observations, \(N(A)\) the count where `A` occurs, and \(N(A\cap B)\) the count where both `A` and `B` occur.

### 11.1. Pitfalls When Measuring from Logs

| Issue | Why is it error-prone? | Right question to ask |
| --- | --- | --- |
| **Non-representative sample** | Logging only active users | Does the sample reflect the target population? |
| **Wrong unit of observation** | One user generates many transactions counted as distinct users | Is the unit user, session, or transaction? |
| **Selection bias** | Checking fraud only on alerted transactions | Do we have data to estimate the non-alerted group? |
| **Non-stationarity over time** | Base rates shift across seasons or releases | Which time window and segment does the probability apply to? |
| **Rare conditioning group** | Very small \(N(B)\) makes estimates noisy | Are there enough observations in `B`? |
| **Missing or wrong labels** | Fraudulent transactions not yet fully verified | How are ground-truth labels generated and updated? |
| **Dependent observations** | Many events originate from the same user or host | Is assuming independent observations justified? |

When \(N(B)=0\), the ratio estimate for \(P(A\mid B)\) **cannot be computed**; that is not enough to conclude the true probability is 0. With small counts, report both **sample sizes** and uncertainty, using confidence intervals or suitable Bayesian models when appropriate.

### 11.2. Independence Is an Assumption That Must Be Justified

"Two packet transmissions at different times" are not necessarily independent: both may suffer from network congestion or a failing router. "Two transactions from two accounts" may belong to the same fraud campaign. Independence is not a default property of distinct timestamps or differently named components.

## 12. Implementing Formulas in Python

The example below uses `Fraction` to keep exact rational values and avoid floating-point rounding error in illustrative calculations. It computes purely on assumed probabilities without accessing real data.

~~~python
from fractions import Fraction


def conditional_probability(p_joint, p_condition):
    """P(A|B) = P(A and B) / P(B)."""
    if p_condition <= 0:
        raise ValueError("Condition probability must be positive")
    if not 0 <= p_joint <= p_condition <= 1:
        raise ValueError("Invalid probabilities")
    return p_joint / p_condition


# Transaction alert model.
p_fraud = Fraction(1, 100)
p_normal = 1 - p_fraud
p_alert_given_fraud = Fraction(9, 10)
p_alert_given_normal = Fraction(1, 20)

# Law of total probability.
p_alert = (
    p_alert_given_fraud * p_fraud
    + p_alert_given_normal * p_normal
)

# Bayes: fraud probability given an alert.
p_fraud_and_alert = p_fraud * p_alert_given_fraud
p_fraud_given_alert = conditional_probability(
    p_fraud_and_alert, p_alert
)

assert p_alert == Fraction(117, 2000)  # 5.85%
assert p_fraud_given_alert == Fraction(2, 13)
print(float(p_fraud_given_alert))       # 0.153846153846...


# Exact independence check example.
def independent(p_a, p_b, p_both):
    return p_both == p_a * p_b


assert independent(
    Fraction(1, 2), Fraction(1, 2), Fraction(1, 4)
)

# Same die: even and > 3 are dependent.
assert not independent(
    Fraction(1, 2), Fraction(1, 2), Fraction(1, 3)
)

# Two requests independent given each server state,
# yet dependent when server state is unknown.
p_healthy = Fraction(1, 2)
p_success = (
    p_healthy * Fraction(9, 10)
    + (1 - p_healthy) * Fraction(2, 5)
)
p_both_success = (
    p_healthy * Fraction(9, 10) ** 2
    + (1 - p_healthy) * Fraction(2, 5) ** 2
)
assert p_success == Fraction(13, 20)  # 0.65
assert p_both_success == Fraction(97, 200)  # 0.485
assert not independent(p_success, p_success, p_both_success)
~~~

**Scope limit:** `==` on `Fraction` checks exact rational equality here. For empirical probabilities stored as `float`, numbers can differ slightly due to rounding; **never** treat a single exact float comparison as decisive proof of statistical independence.

Another layer of the program must validate data sources, sample sizes, assumptions, and estimator reliability before feeding numbers into these formulas.

## 13. Probability in Algorithms and Software Systems

### 13.1. Randomized Algorithms and Pseudorandom Numbers

Algorithms may use random choices for randomized testing, sampling, or simulation. In most languages, standard random libraries supply **pseudorandom numbers**: sequences generated deterministically from a state/seed, not a true physical randomness source.

Python example simulating many die rolls:

~~~python
import random

rng = random.Random(2026)  # fixed seed for reproducibility
trials = 100_000
even_count = 0

for _ in range(trials):
    roll = rng.randint(1, 6)
    if roll % 2 == 0:
        even_count += 1

estimated_probability = even_count / trials
print(estimated_probability)  # usually near 0.5, not forced to 0.5
~~~

A **fixed seed** helps reproduce results during debugging and testing, yet is **unsuitable for security secrets**. For tokens, session keys, or security-critical randomness, use an appropriate cryptographic random generator provided by the platform.

### 13.2. Reliability of Multi-Component Systems

Suppose a request succeeds only when **both service A and service B are up**. If:

- \(P(A\text{ is up})=0.99\),
- \(P(B\text{ is up})=0.98\),
- both events are **independent**,

then the probability both are up is:

\[
0.99\times0.98=0.9702=97.02\%.
\]

**Do not apply this multiplication mechanically** if both services share power, network, a database, or cloud infrastructure: a shared outage can take down both simultaneously. When dependence exists, compute \(P(A\cap B)\) directly or use \(P(A)P(B\mid A)\).

### 13.3. Networks, Queries, and Retries

Packet loss across consecutive sends can be correlated due to congestion. Database queries inside a transaction can depend on lock state and load. When estimating wait time or success probability after `k` retries, check **whether failure rates change over time** and whether retries are truly independent.

If each attempt fails with probability \(q\) and attempts are **independent**, the probability **all k attempts fail** is \(q^k\). However, if the server is completely down across all `k` attempts, closely spaced retries fail together with probability far higher than \(q^k\).

### 13.4. Databases and Updating Probability Estimates

Records can be counted to estimate \(P(A)\) or \(P(A\mid B)\), provided you use **the same time window, same unit of observation, same filters, and a consistent data snapshot**. Running one query for alert counts and another for fraud counts at a different moment can produce inconsistent ratios on changing data.

Illustrative SQL query for grouped counts, assuming a `transactions` table with Boolean columns `is_fraud` and `is_alerted` without `NULL`s:

~~~sql
SELECT
    COUNT(*) AS total_count,
    SUM(CASE WHEN is_fraud = TRUE THEN 1 ELSE 0 END) AS fraud_count,
    SUM(CASE WHEN is_alerted = TRUE THEN 1 ELSE 0 END) AS alert_count,
    SUM(CASE WHEN is_fraud = TRUE AND is_alerted = TRUE
             THEN 1 ELSE 0 END) AS fraud_and_alert_count
FROM transactions;
~~~

Depending on the DBMS, Boolean syntax may vary; `NULL` values also affect comparisons. Before dividing counts, **check that the denominator is greater than 0** and verify the data meets stated assumptions.

## 14. Statistical Dependence, Causation, and Predictability

**Two events being dependent** means knowing one alters the probability of the other. That **does not prove one event causes the other**.

In the server example, observing `X` succeed helps predict `Y` succeeding **because both relate to state H**; it does not mean `X`'s outcome caused `Y`'s outcome.

Similarly, in a learning platform, watching more videos may correlate with higher course completion. Yet if highly motivated learners both watch more videos and complete courses more readily, a confounding variable affects both. Concluding that adding videos **causes** higher completion requires experimental design and controlling for confounders.

| Question | Conclusion type |
| --- | --- |
| "Among learners watching many videos, what is the completion rate?" | Conditional probability |
| "Are watching many videos and completing independent?" | Statistical relationship |
| "Can video viewing help predict completion?" | Predictive ability |
| "Will forcing users to watch more videos raise completion?" | Causal effect, requiring proper experimental design |

These are distinct goals. Conditional probability and Bayes compute within a model, yet do not replace experiments or causal reasoning.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using "favorable / total" without checking equiprobability | Wrong results on loaded dice or weighted data | Specify the probability distribution of outcomes |
| Confusing \(P(A\mid B)\) with \(P(B\mid A)\) | Misjudging alert reliability | Use Bayes' theorem and base rates |
| Adding \(P(A)+P(B)\) when A, B can co-occur | Double-counting the intersection | Subtract \(P(A\cap B)\) |
| Multiplying \(P(A)P(B)\) without independence | Wrong joint probability | Use \(P(A)P(B\mid A)\) |
| Treating mutually exclusive as independent | Ignoring that A happening rules out B | Compare both definitions |
| Assuming pairwise independence implies mutual independence | Wrong probability across three or more events | Check intersections of three or more events too |
| Assuming conditional independence implies unconditional independence | Ignoring a common cause | Use total probability over the conditioning variable |
| Treating one small simulation run as exact probability | Confusing random fluctuation with the true law | Report sample size and uncertainty |
| Equating dependence with causation | Making unsupported causal interventions | Account for confounders and study design |
| Dividing by zero conditioning probability or count | Undefined computation | Check denominator before dividing |
| Treating arbitrary log data as representative | Biased estimates | Clarify target population, sampling, and labels |

## 16. Practice Exercises

### Exercise 1 — Single Die

With a fair die, let `A` be "even" and `B` be "greater than 3". Compute \(P(A)\), \(P(B)\), \(P(A\cap B)\), \(P(A\cup B)\), \(P(A\mid B)\), and determine whether `A` and `B` are independent.

*Reference answer:* respectively \(1/2,\;1/2,\;1/3,\;2/3,\;2/3\); **not independent** because \(1/3\ne1/4\).

### Exercise 2 — Drawing Without Replacement

A bag has 3 red marbles and 2 blue marbles. Draw two marbles **without replacement**. Find the probability both are red. Then state \(P(\text{second red}\mid\text{first red})\) and whether the two draws are independent.

*Reference answer:* \(3/5\times2/4=3/10\); conditional probability is \(1/2\), differing from marginal \(3/5\), so **not independent**.

### Exercise 3 — Fraud Alerts and Base Rate

Keep sensitivity 90% and false-positive rate 5%, but suppose fraud prevalence rises from 1% to **10%**. Recompute \(P(C)\) and \(P(F\mid C)\). Is the result still 15.38%?

*Reference answer:* \(P(C)=0.9\cdot0.1+0.05\cdot0.9=0.135\); \(P(F\mid C)=0.09/0.135=2/3\approx66.67\%\). The base rate shifted the posterior markedly.

### Exercise 4 — Working Backwards from Conditional Probability

Given \(P(A)=0.4\) and \(P(B\mid A)=0.25\). Compute \(P(A\cap B)\). Is there enough information to compute \(P(A\mid B)\)? If not, what else is needed?

*Hint:* \(P(A\cap B)=0.1\); to compute \(P(A\mid B)\), we also need \(P(B)>0\).

### Exercise 5 — Mutually Exclusive and Independent

Given two mutually exclusive events with \(P(A)=0.3\) and \(P(B)=0.2\). Compute \(P(A\cup B)\), \(P(A\cap B)\), and test independence.

*Answer:* \(0.5\), \(0\); not independent because \(0\ne0.3\times0.2\).

### Exercise 6 — Pairwise Independence

Build the table of four outcomes for the two coins in Section 10. For `A, B, C`, count pairwise intersections and the triple intersection, and explain why the three events are only pairwise independent.

### Exercise 7 — Conditioning on Server Status

Using the data from Section 9, compute \(P(Y\mid X)\) when server status is unknown. Compare with \(P(Y)=0.65\).

*Reference answer:* \(P(Y\mid X)=0.485/0.65=97/130\approx0.74615\), larger than \(0.65\), demonstrating unconditional dependence.

### Exercise 8 — Spotting Assumptions in System Reliability

An application uses two services hosted on the same server. Each individual service has uptime 99%. Can you conclude the probability both are up is \(0.99^2\)? List at least three shared failure mechanisms and state what extra quantity must be measured to compute the exact joint probability.

### Exercise 9 — Designing Data Estimates

You have a transaction log table with columns `is_fraud`, `is_alerted`, `timestamp`. Describe the counts required to estimate \(P(F)\), \(P(C\mid F)\), \(P(C\mid F^c)\), and \(P(F\mid C)\). Explain why numerator and denominator should not come from different time windows.

### Exercise 10 — Simulation and Interpreting Results

Write a program simulating 1,000, 10,000, and 100,000 tosses of a fair coin. Compare the observed heads frequency to 0.5. If the frequency at 1,000 tosses differs noticeably from 0.5, does that suffice to prove the generator is broken? What else should you inspect?

## 17. Checklist When Using Probability Formulas

Before putting a probability formula into an algorithm or report, ask:

1. **What are the events?** Are outcome, observation unit, and time clearly defined?
2. **What are the sample space and distribution?** Are outcomes assumed equally likely?
3. **Are you computing marginal, joint, or conditional probability?** Is the conditioning bar \(\mid\) oriented properly?
4. **Is the denominator positive?** If estimating from data, are there enough observations in the conditioning group?
5. **Did you include the intersection in the addition rule?** Are the events truly mutually exclusive?
6. **Did you verify independence before multiplying marginals?** Is there a common cause or conditioning effect?
7. **If using Bayes, is the base rate included?** Do all rates belong to the same population and time period?
8. **Is the result an exact model calculation or a data estimate?** What uncertainty should be reported?
9. **Does the conclusion overreach the evidence?** Is statistical dependence being misstated as causation?
10. **In software deployment, are data and state consistent?** Could caching, network delays, database changes, or retries skew counts?

## Key Takeaways

- **Probability** measures event likelihood within a model; basic rules include \(P(A^c)=1-P(A)\) and \(P(A\cup B)=P(A)+P(B)-P(A\cap B)\).
- **Conditional probability** \(P(A\mid B)\) evaluates `A` within the scope where `B` occurred and requires \(P(B)>0\). **Reversing conditioning** requires Bayes' theorem, typically paired with the law of total probability.
- **Base rates** strongly affect posterior probabilities; high sensitivity does not mean high positive predictive value when the true event is rare.
- **Independence** means \(P(A\cap B)=P(A)P(B)\). **Mutual exclusivity** means two events cannot co-occur; the two concepts are not equivalent.
- **Conditional independence** does not imply unconditional independence, and **pairwise independence** does not imply mutual independence.
- When applying to programs, operating systems, networks, databases, and log analytics, inspect data-generation mechanisms, dependencies, drift over time, label quality, and estimation uncertainty.

**Self-check question:** An anomaly detector has 95% sensitivity. Upon receiving an alert, what additional probabilities do you need to answer "what percent chance is this alert a true anomaly?", and why can you not immediately answer 95%?
