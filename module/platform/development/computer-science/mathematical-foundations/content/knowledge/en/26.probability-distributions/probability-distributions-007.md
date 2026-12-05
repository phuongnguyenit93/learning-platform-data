# Discrete and continuous uniform distributions

When randomly selecting a face of a fair die, each face has an equal probability. When uniformly selecting a point on a line segment, intervals of the same length have the same probability of being chosen. Both situations express the idea of “uniformity”, but the object being selected is different: a die has a finite number of distinct outcomes, whereas a point on a segment has uncountably infinitely many values.

The **discrete uniform distribution** assigns the same probability to every value in a finite set. The **continuous uniform distribution** has a constant density over a finite interval. Distinguishing these two types avoids confusing the probability of a point with probability density, and ensures choosing the right formula when computing probabilities, expected values, variance, or performing simulations.

This lesson belongs to the **Probability Distributions** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. Uniform models appear in randomized algorithms, sampling, simulation, testing, and data analysis. We will construct each distribution from assumptions, derive its probability mass or density function, and compare calculations across the two types of sample spaces.

After this lesson, you can:

- Distinguish discrete and continuous random variables.
- Write the probability mass function of the discrete uniform distribution.
- Write the density and cumulative distribution function of the continuous uniform distribution.
- Compute event probabilities, expected value, and variance in both models.
- Explain why a single point has probability 0 in the continuous uniform distribution.
- Transform a uniform random variable on `[0,1]` to another interval.
- Choose the uniform model matching the assumptions and recognize when the uniformity assumption is unreasonable.

## 1. General idea of a uniform distribution

A uniform distribution expresses balance among outcomes in the modeled domain. However, how “outcomes having equal chances” is interpreted depends on the type of sample space.

- For a finite set of discrete values, every value has the same probability.
- For a continuous interval, the probability density is constant; therefore the probability of a subinterval is proportional to the length of that subinterval.

These two definitions are not interchangeable. In the continuous model, it is impossible to assign the same positive probability to every point because there are uncountably infinitely many points in an interval.

### Choosing the right random object

For example, “pick a number from 1 to 10” can have two meanings:

- Pick an integer in `{1,2,...,10}`: there are 10 discrete outcomes.
- Pick a real number in `[1,10]`: there are uncountably infinitely many continuous outcomes.

If chosen uniformly, the two models give different probabilities. In the discrete model, each integer has probability `1/10`. In the continuous model, the probability of a specific point such as `X=4` equals 0; the probability of an interval is computed from its length.

## 2. Discrete uniform distribution

A random variable X has a **discrete uniform distribution** on a non-empty finite set:

\[
S=\{x_1,x_2,\ldots,x_n\}
\]

if every value in S has the same probability:

\[
\boxed{P(X=x_i)=\frac1n,\quad i=1,2,\ldots,n.}
\]

The function `p_X(x)=P(X=x)` is called the **probability mass function** (PMF). Specifically:

\[
p_X(x)=
\begin{cases}
\dfrac1n,&x\in S,\\
0,&x\notin S.
\end{cases}
\]

The sum of probabilities over the entire domain equals 1:

\[
\sum_{x\in S}p_X(x)=n\cdot\frac1n=1.
\]

The discrete uniform distribution in this sense requires a finite set of values. On a countably infinite set, one cannot assign the same positive probability to every point while keeping the sum equal to 1; if assigning probability 0 to each point, the sum of probabilities also equals 0.

### Cumulative distribution function

For a finite set S of n values, the cumulative distribution function is:

\[
F_X(x)=P(X\le x)
=\frac{|\{s\in S:s\le x\}|}{n}.
\]

If S is consecutive integers `{a,a+1,...,b}`, let `n=b−a+1`, then:

\[
F_X(x)=
\begin{cases}
0,&x<a,\\
\dfrac{\lfloor x\rfloor-a+1}{n},&a\le x<b,\\
1,&x\ge b.
\end{cases}
\]

This function is a step function: it increases by `1/n` at each integer value in the support.

### Example: fair die

Let X be the number of dots showing when rolling a fair six-sided die. Then:

\[
S=\{1,2,3,4,5,6\},\qquad P(X=k)=\frac16.
\]

Probability of getting an even number:

\[
P(X\in\{2,4,6\})=\frac16+\frac16+\frac16=\frac12.
\]

Probability of getting a number greater than 4:

\[
P(X>4)=P(X=5)+P(X=6)=\frac26=\frac13.
\]

### Uniform distribution on consecutive integers

A common case is when X takes one of the integers:

\[
\{a,a+1,\ldots,b\},\qquad a\le b,
\]

where a,b are integers. The number of possible values is:

\[
n=b-a+1.
\]

Therefore:

\[
\boxed{P(X=k)=\frac1{b-a+1},\quad k=a,a+1,\ldots,b.}
\]

For example, uniformly picking an integer from 10 to 15 has 6 outcomes. The probability of picking a prime number is:

\[
P(X\in\{11,13\})=\frac26=\frac13.
\]

### Probability of a set of values

For any subset `A⊆S`:

\[
\boxed{P(X\in A)=\frac{|A|}{|S|}.}
\]

This is the counting formula when individual values are equally likely. If set A contains r values out of n total values, the probability equals `r/n`.

## 3. Expected value and variance of the discrete uniform distribution

For X uniform on `S={x₁,...,xₙ}`, the expected value is:

\[
\begin{aligned}
E[X]
&=\sum_{i=1}^{n}x_iP(X=x_i)\\
&=\frac1n\sum_{i=1}^{n}x_i.
\end{aligned}
\]

Because every value has equal weight, the expected value is the arithmetic mean of the values in the set.

Variance:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2,}
\]

where:

\[
E[X^2]=\frac1n\sum_{i=1}^{n}x_i^2.
\]

### Case of integers from a to b

If X is uniform on `{a,a+1,...,b}`, let `n=b−a+1`. The average of a sequence of consecutive integers is the average of the two endpoints:

\[
\boxed{E[X]=\frac{a+b}{2}.}
\]

The variance is:

\[
\boxed{\operatorname{Var}(X)=\frac{n^2-1}{12}
=\frac{(b-a+1)^2-1}{12}.}
\]

The standard deviation is the square root of the variance:

\[
\sigma_X=\sqrt{\frac{n^2-1}{12}}.
\]

### Example: uniformly picking an integer from 1 to 6

With `X∼Uniform{1,2,3,4,5,6}`, we have:

\[
E[X]=\frac{1+6}{2}=3.5.
\]

Variance:

\[
\operatorname{Var}(X)=\frac{6^2-1}{12}
=\frac{35}{12}.
\]

The expected value 3.5 is not an outcome that can appear on a die; it is the long-run average of the number of dots over many rolls.

## 4. Continuous uniform distribution

A continuous random variable X has a **continuous uniform distribution** on the interval `[a,b]`, with `a<b`, if the probability density is constant on that interval and equals 0 outside the interval.

The probability density function (PDF) is:

\[
\boxed{
f_X(x)=
\begin{cases}
\dfrac1{b-a},&a\le x\le b,\\
0,&\text{outside }[a,b].
\end{cases}}
\]

Common notation:

\[
\boxed{X\sim U(a,b).}
\]

The density must integrate to 1 over the entire axis:

\[
\int_{-\infty}^{\infty}f_X(x)\,dx
=\int_a^b\frac1{b-a}\,dx=1.
\]

The density `1/(b−a)` is not the probability at a point. Probability is computed by integrating the density over a set of positive length.

### Example: uniformly picking on the interval [2,8]

If `X∼U(2,8)`, the density is:

\[
f_X(x)=
\begin{cases}
\dfrac16,&2\le x\le8,\\
0,&\text{outside this interval}.
\end{cases}
\]

Probability that X lies in `[3,5]`:

\[
P(3\le X\le5)
=\int_3^5\frac16\,dx
=\frac{2}{6}=\frac13.
\]

The interval `[3,5]` has length 2 while the entire interval `[2,8]` has length 6, so the probability equals the length ratio `2/6`.

## 5. Cumulative distribution function of the continuous uniform distribution

The cumulative distribution function (CDF) is defined as:

\[
F_X(x)=P(X\le x).
\]

With `X∼U(a,b)`, we consider three regions:

- If `x<a`, no value of X is less than or equal to x, so the probability equals 0.
- If `a≤x≤b`, integrate the density from a to x.
- If `x>b`, the entire support interval has been covered, so the probability equals 1.

Therefore:

\[
\boxed{
F_X(x)=
\begin{cases}
0,&x<a,\\
\dfrac{x-a}{b-a},&a\le x\le b,\\
1,&x>b.
\end{cases}}
\]

Within the interval `[a,b]`, the CDF is a straight line increasing steadily from 0 to 1.

### Computing interval probabilities using the CDF

For `a≤c≤d≤b`:

\[
P(c\le X\le d)=F_X(d)-F_X(c)
=\frac{d-c}{b-a}.
\]

For a continuous random variable, the probability at each individual point equals 0, so one can change closed or open endpoint signs without changing the interval probability:

\[
P(c\le X\le d)
=P(c<X<d)
=P(c<X\le d).
\]

This is not true in general for discrete variables, where a single point can have positive probability.

## 6. Why is the probability at a single point equal to 0?

With `X∼U(a,b)`, the density is finite and constant. The probability that X equals a specific point c in `[a,b]` is:

\[
P(X=c)=\int_c^c\frac1{b-a}\,dx=0.
\]

A point has length equal to 0, so the area under the density over that point equals 0.

One should not interpret `P(X=c)=0` as “X cannot take the value c”. In the continuous model, X can still take any value in the interval; it is just that each individual value has probability 0. Positive probability is assigned to sets of positive length, such as an interval.

### Example

If `X∼U(0,1)`:

\[
P(X=0.5)=0,
\]

but:

\[
P(0.49\le X\le0.51)=0.02.
\]

A small interval around 0.5 has length 0.02 and therefore has probability 0.02.

## 7. Expected value and variance of the continuous uniform distribution

With `X∼U(a,b)`, the expected value is computed by integration:

\[
\begin{aligned}
E[X]
&=\int_a^b x f_X(x)\,dx\\
&=\frac1{b-a}\int_a^b x\,dx\\
&=\frac1{b-a}\left[\frac{x^2}{2}\right]_a^b\\
&=\frac{a+b}{2}.
\end{aligned}
\]

Therefore:

\[
\boxed{E[X]=\frac{a+b}{2}.}
\]

This is the midpoint of the interval.

To compute the variance, first:

\[
\begin{aligned}
E[X^2]
&=\frac1{b-a}\int_a^b x^2\,dx\\
&=\frac{b^3-a^3}{3(b-a)}\\
&=\frac{a^2+ab+b^2}{3}.
\end{aligned}
\]

Hence:

\[
\begin{aligned}
\operatorname{Var}(X)
&=E[X^2]-(E[X])^2\\
&=\frac{a^2+ab+b^2}{3}
-\left(\frac{a+b}{2}\right)^2\\
&=\boxed{\frac{(b-a)^2}{12}}.
\end{aligned}
\]

Standard deviation:

\[
\boxed{\sigma_X=\frac{b-a}{\sqrt{12}}.}
\]

### Example: uniform arrival time within 10 minutes

Suppose the arrival time of a request, measured in minutes after the start mark, is modeled by `X∼U(0,10)`. Then:

\[
E[X]=5,\qquad
\operatorname{Var}(X)=\frac{100}{12}=\frac{25}{3}.
\]

Probability that the request arrives in the first 2 minutes:

\[
P(0\le X\le2)=\frac2{10}=0.2.
\]

This is an idealized model. In real systems, arrival times may cluster during peak hours or be affected by load; then the density is no longer uniform.

## 8. Comparing the two uniform distributions

| Feature | Discrete uniform | Continuous uniform |
|---|---|---|
| Domain of values | Finite set | Finite continuous interval |
| Describing function | PMF `p(x)` | PDF `f(x)` |
| Probability of one value | `1/n` on n values | 0 at each point |
| Probability of a set | Sum PMF over values | Integrate PDF over set |
| Normalization condition | Sum of PMF equals 1 | Integral of PDF equals 1 |
| Expected value | Average of values | Midpoint `(a+b)/2` |
| Variance on standard domain | `(n²−1)/12` for n consecutive integers | `(b−a)²/12` |

The similarity is that probability is distributed evenly across discrete elements or according to length on an interval. The difference lies in how it is measured: counting values in the discrete model, measuring length in the continuous model.

## 9. Transformation from the standard uniform distribution

A random variable `U∼U(0,1)` can be linearly transformed to create a uniform distribution on any interval `[a,b]`, with `a<b`.

Set:

\[
\boxed{X=a+(b-a)U.}
\]

As U ranges from 0 to 1, X ranges from a to b. Because the transformation is linear and increasing, interval probabilities are preserved proportionally to length. Therefore:

\[
X\sim U(a,b).
\]

Conversely, if `X∼U(a,b)`, we have:

\[
U=\frac{X-a}{b-a}\sim U(0,1).
\]

### Transformation of expected value and variance

With `X=a+cU`, where `c=b−a>0`:

\[
E[X]=a+cE[U]=a+\frac c2=\frac{a+b}{2}.
\]

\[
\operatorname{Var}(X)=c^2\operatorname{Var}(U)
=\frac{(b-a)^2}{12}.
\]

### Example

A generator produces `U∼U(0,1)`. To generate a uniform real number on `[20,50]`, set:

\[
X=20+30U.
\]

If U takes the value 0.4, then X equals 32. The theoretical model gives `X∼U(20,50)`.

## 10. Simulating the discrete uniform distribution

To generate a uniform integer from a to b, we need every integer in the range to have the same probability. If a generator provides independent and fair bits, **rejection sampling** can be used:

```text
uniformInteger(a, b):
    n = b - a + 1
    k = ceil(log2(n))

    repeat:
        r = random k-bit integer in [0, 2^k - 1]
    until r < n

    return a + r
```

When accepted, r can be any number in `0,...,n−1`. Each value is generated by exactly one k-bit sequence and the bit sequences have equal probabilities, so the returned result is uniform on `{a,...,b}`.

If n is a power of 2, no values are rejected. If n is not a power of 2, some values of r in `[n,2^k−1]` are rejected; this rejection avoids bias.

### Why not always use the modulo operation?

A common shorthand is:

```text
return a + (randomInteger(0, M - 1) mod n)
```

The modulo operation only gives a uniform distribution if the number of source values M is divisible by n. Otherwise, some remainders appear more often than other remainders. For example, taking a uniform number from 0 to 7 and taking modulo 6: remainders 0 and 1 have two source values mapped to them, whereas 2,3,4,5 have only one source value. The result is biased.

In practical implementations, one should use a reliable library's uniform integer generator or an appropriate rejection method. The theoretical model assumes a fair bit source; the quality of a pseudorandom generator is a separate issue.

## 11. Simulating the continuous uniform distribution

If we have a generator `U∼U(0,1)`, we create a continuous uniform variable on `[a,b]` by:

```text
uniformReal(a, b):
    u = randomReal(0, 1)
    return a + (b - a) * u
```

In the mathematical model, U has a continuous uniform distribution on `[0,1]`. In a computer, real numbers are represented with finite precision so the set of generated values is finite; the actual result is a discrete approximation of the continuous model.

### Verifying simulation

To evaluate a uniform generator, one can:

- Divide the domain into subintervals of equal length and compare frequencies falling into each subinterval.
- For a discrete uniform distribution, count the frequency of each value.
- Compare sample mean and sample variance with the theoretical values.
- Repeat across many independent samples and use appropriate statistical tests.

Observed frequencies do not necessarily equal theoretical probabilities in a finite sample. Small discrepancies can occur due to random variation; testing needs to consider sample size and significance level.

## 12. When is the uniform distribution assumption appropriate?

The uniform distribution is a modeling assumption, not an automatic conclusion from not knowing which outcome will occur.

### Usually appropriate situations

- Rolling a die manufactured and tested to have equally likely faces.
- Uniformly picking an index from an array via an unbiased sampling mechanism.
- Picking a real position on a segment via a mechanism with constant density per unit length.
- Picking an element from a finite list via a uniform selection procedure.

### Situations requiring caution

- Picking a person from a list where people have different selection weights.
- Picking request arrival times in a system whose load varies over time.
- Using a biased pseudorandom generator or unbalanced modulo mapping.
- Picking a real number by choosing a finite number of decimal digits; this mechanism creates a discrete set, not an exact continuous distribution.
- Randomly picking a point on a shape where the selection mechanism may make the density non-uniform by area.

When the model is not uniform, one must determine the appropriate distribution from the data-generating mechanism or given assumptions, instead of forcing the uniform formula.

## 13. Common mistakes

- **Confusing PMF with PDF:** PMF assigns probabilities to individual discrete values; PDF is density, not point probability.
- **Assuming every value in an interval has equal probability:** for continuous variables, interval probability is proportional to length; the probability of each point equals 0.
- **Using `1/n` for a continuous model:** an interval contains uncountably infinitely many points, so positive probability cannot be divided equally among individual points.
- **Forgetting that the number of integer values is `b−a+1`:** both endpoints are counted in the set of integers from a to b.
- **Using the wrong interval length:** for `U(a,b)`, the denominator is `b−a`, not `b−a+1`.
- **Forgetting the condition `a<b`:** if a=b, the density formula `1/(b−a)` is undefined; the degenerate case needs a separate model.
- **Thinking density greater than 1 is wrong:** density is probability per unit length; it can be greater than 1 if the support interval is short, as long as the integral equals 1.
- **Confusing expected value with a possible outcome:** expected value can lie between discrete values and does not have to belong to the domain of values.
- **Using modulo causing bias:** if the source domain size is not divisible by the number of target values, the number of source values mapped to each remainder can differ.
- **Treating computer floating-point numbers as exact continuous values:** computers only represent finitely many values; the continuous model is an idealization.
- **Inferring a uniform distribution from lack of information:** not knowing the mechanism does not mean all outcomes are equally likely.

## 14. Procedure for solving uniform distribution problems

When encountering a problem, follow these steps:

1. **Identify variable type:** does X take discrete or continuous values?
2. **Identify the support:** a finite set S or an interval `[a,b]`? What do the two endpoints mean?
3. **Check the uniformity assumption:** why are discrete values equally likely or why is the continuous density constant?
4. **Choose the appropriate function:** PMF for discrete, PDF and CDF for continuous.
5. **Compute the event:** sum probabilities of values or integrate density over the target region.
6. **Compute characteristics if needed:** use a sum for discrete expected value or an integral for continuous expected value; compute variance from `E[X²]−E[X]²`.
7. **Check normalization:** sum of PMF or integral of PDF must equal 1.
8. **Check units and bounds:** probabilities lie in `[0,1]`; for continuous variables, density has units of inverse length.
9. **State model limitations:** distinguish the theoretical distribution from how an actual number generator operates.

| If the problem states... | Common model | Calculation tool |
|---|---|---|
| Uniformly pick one item out of n items | Discrete uniform | `P(X=x)=1/n` |
| Uniformly pick an integer from a to b | Discrete uniform on consecutive integers | `1/(b−a+1)` |
| Uniformly pick a real number on `[a,b]` | Continuous uniform `U(a,b)` | `f(x)=1/(b−a)` |
| Compute probability of lying in `[c,d]` | Depends on variable type | Count values or `(d−c)/(b−a)` |
| Generate uniform real from `U(0,1)` | Linear transformation | `X=a+(b−a)U` |

## 15. Self-check exercises

**Exercise 1 – Die.** Let X be the number of dots when rolling a fair die. Write the PMF of X and compute `P(X≥4)`, `E[X]`, and `Var(X)`.

**Exercise 2 – Consecutive integers.** Uniformly pick an integer from 12 to 20. Compute the probability of picking a number divisible by 3, the expected value, and the variance.

**Exercise 3 – Arbitrary value set.** X is uniform on the set `{−2,0,3,7}`. Compute the PMF, `E[X]`, and `Var(X)`.

**Exercise 4 – Continuous density.** Given `X∼U(2,8)`. Write the PDF and CDF; compute `P(3≤X≤5)`, `P(X>6)`, and `P(X=4)`.

**Exercise 5 – Expected value and variance.** With `X∼U(−1,5)`, compute the expected value, variance, and standard deviation.

**Exercise 6 – Linear transformation.** If `U∼U(0,1)` and `X=10+20U`, determine the distribution of X, its expected value, and its variance.

**Exercise 7 – Point and interval.** Explain why for `X∼U(0,1)`, `P(X=0.25)=0` but `P(0.2≤X≤0.3)=0.1`.

**Exercise 8 – Integer simulation.** Suppose we want to generate a uniform integer from 0 to 5 using a uniform 3-bit source. Explain why modulo 6 is biased and describe rejection sampling.

**Exercise 9 – Model selection.** For each situation, determine whether to use a discrete or continuous uniform model and state the required assumptions: (a) pick one day out of 7 days with equal probability; (b) pick a time within one hour with constant density; (c) pick an integer from 100 to 999; (d) pick a real number from the interval `[−2,4]`.

**Comprehensive exercise:** A system simulates the completion time of a task in the interval from 4 to 12 seconds using `X∼U(4,12)`. Write the PDF and CDF; compute the probability that the task completes within the first 3 seconds of the interval, the probability that it takes more than 10 seconds, the expected value, and the variance. Then propose how to generate X from a variable `U∼U(0,1)` and state one reason why the uniform model may not fit real data.

The discrete uniform distribution divides probability equally among each value in a finite set; the continuous uniform distribution keeps density constant over an interval and computes probability by length. Before using formulas, identify the variable type, value domain, and outcome-generating mechanism. When simulating, ensure the mapping does not introduce bias and distinguish the idealized continuous model from finite real numbers in a computer.