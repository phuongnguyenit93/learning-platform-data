# High-probability conventions and constants in error bounds

*Chapter: Probabilistic Bounds*

In randomized algorithm analysis, we often want to say that a property holds "with very high probability." This phrase only has mathematical meaning when it specifies clearly how the error probability decays with input size, over which source of randomness the probability is taken, and whether constants in the bound depend on any parameters.

A common convention is to say an event \(E_n\) occurs **with high probability** (whp) if there exists a constant \(c>0\) such that:

\[
\Pr(E_n)\ge 1-n^{-c}
\]

for all sufficiently large \(n\). Equivalently, the failure probability is bounded by \(n^{-c}\). In asymptotic notation, a common way to write this is:

\[
\Pr(\neg E_n)=n^{-\Omega(1)}.
\]

This convention is stronger than the statement \(\Pr(E_n)=1-o(1)\), because \(o(1)\) only requires the error probability to approach 0 without specifying the rate. For example, an error probability of \(1/\log n\) approaches 0 but is not bounded by \(n^{-c}\) for any fixed constant \(c>0\) when \(n\) is sufficiently large.

The constants in the bound also matter. In the statement:

\[
\Pr[X_n\le C f(n)]\ge1-n^{-c},
\]

we need to know whether \(C\) and \(c\) are fixed, whether they depend on parameters such as accuracy \(\varepsilon\) or target error level \(\delta\), and from which size \(n_0\) onward the statement holds. These details determine whether the bound is usable for a concrete system or merely describes an asymptotic trend.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies algorithm correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also incorporates lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. High-probability conventions help express probabilistic guarantees accurately when evaluating algorithm cost and reliability.

## 1. Success events and error probabilities

Suppose an algorithm receives an input of size \(n\), uses internal randomness, and produces an output. Let \(E_n\) be the event that the result or property of interest holds properly.

We have:

\[
\Pr(E_n)=1-\Pr(\neg E_n).
\]

In probabilistic analysis, it is often more convenient to bound the **error probability**:

\[
\delta(n)=\Pr(\neg E_n).
\]

If we prove:

\[
\delta(n)\le n^{-c}
\]

for a constant \(c>0\) and all \(n\ge n_0\), then:

\[
\Pr(E_n)\ge1-n^{-c}.
\]

We then say \(E_n\) occurs with high probability under the polynomial convention.

Stating the event \(E_n\) clearly is very important. "The algorithm is correct with high probability," "running time is \(O(n\log n)\) with high probability," and "maximum bucket length is \(O(\log n)\) with high probability" are three different statements. Each statement needs its own event and its own proof.

## 2. Commonly used whp conventions

A common definition:

\[
\boxed{
E_n\text{ occurs whp if }
\Pr(E_n)\ge1-n^{-c}
\text{ for some fixed }c>0.
}
\]

It can be written equivalently:

\[
\Pr(\neg E_n)\le n^{-c}.
\]

In asymptotic texts, we often see:

\[
\Pr(\neg E_n)=n^{-\Omega(1)}.
\]

The notation \(n^{-\Omega(1)}\) means the error probability decays at least as some positive power of \(n\). Specifically, there exist \(c>0\) and \(n_0\) such that the error probability does not exceed \(n^{-c}\) for all \(n\ge n_0\).

Some texts use "with high probability" with a stronger convention, such as requiring that \(1-n^{-c}\) can be achieved for every constant \(c>0\) by tuning algorithm parameters. Because usage is not entirely uniform, a write-up or proof should explicitly state the quantifiers and error bound rather than relying solely on the phrase whp.

## 3. Whp is stronger than probability tending to 1

The statement:

\[
\Pr(E_n)=1-o(1)
\]

only says that:

\[
\Pr(\neg E_n)\to0.
\]

It does not specify the rate of convergence. The error probability may decrease very slowly.

For example:

\[
\Pr(\neg E_n)=\frac1{\log n}.
\]

We have:

\[
\frac1{\log n}\to0,
\]

but for every fixed \(c>0\):

\[
\frac1{\log n}\not=O(n^{-c}).
\]

Therefore, an event occurring with probability \(1-1/\log n\) has probability tending to 1 but does not achieve whp under the polynomial error-probability convention.

Conversely, if:

\[
\Pr(\neg E_n)\le n^{-c}
\]

then the error probability tends to 0, so:

\[
\Pr(E_n)=1-o(1).
\]

Therefore:

\[
\text{whp under a polynomial bound}
\Longrightarrow
\text{probability tending to 1},
\]

but the converse does not hold.

## 4. Polynomial error probability and exponential error probability

Two common bound forms:

**Polynomial bound:**

\[
\Pr(\text{error})\le\frac{C}{n^a}
\]

with \(a,C>0\).

**Exponential bound:**

\[
\Pr(\text{error})\le C e^{-k n^\alpha}
\]

with \(C,k,\alpha>0\).

An exponential bound decays faster than any inverse power of \(n\). Specifically, for any fixed \(c>0\):

\[
e^{-k n^\alpha}=O(n^{-c}).
\]

Therefore, an exponential bound implies whp under the polynomial convention for any fixed exponent \(c\), provided \(k,\alpha\) are positive and independent of \(n\).

A polynomial bound can still be very strong in practice. For example, \(n^{-10}\) is much smaller than \(n^{-1}\) when \(n\) is large. However, when comparing two results, one should record the exponent and constant rather than merely saying both are whp.

## 5. How to understand constants in the bound

Suppose we prove:

\[
\Pr(\text{error})\le C n^{-a}.
\]

Where:

- \(C>0\) is a multiplicative constant.
- \(a>0\) is the decay exponent.
- The bound holds from some size \(n_0\) onward.

If \(C\) does not equal 1, we cannot arbitrarily drop it while keeping the same exponent \(a\) for all \(n\). However, for any \(b<a\), we can absorb \(C\) by lowering the exponent:

\[
C n^{-a}\le n^{-b}
\]

when:

\[
n\ge C^{1/(a-b)}.
\]

Therefore, from \(C n^{-a}\) we deduce \(n^{-b}\) for any \(b<a\), when \(n\) is sufficiently large.

If a concrete numerical bound for finite \(n\) is needed, one must keep \(C\), \(a\), and \(n_0\) in the statement. One should not just write \(n^{-\Omega(1)}\) when a system needs to know the error probability at a specific input size.

## 6. Constants in high-probability time bounds

Let \(T_n\) be the time or number of operations of the algorithm. The statement:

\[
T_n=O(f(n))\quad\text{whp}
\]

is usually understood to mean there exist constants \(C,c>0\) and \(n_0\) such that:

\[
\boxed{
\Pr[T_n\le C f(n)]\ge1-n^{-c}
}
\]

for all \(n\ge n_0\).

The constants \(C,c,n_0\) must not vary with \(n\) in that statement. They may depend on the algorithm, probability model, or parameters kept fixed.

For example, if:

\[
\Pr[T_n\le 12n\log n]\ge1-n^{-3}
\]

for all \(n\ge n_0\), we have a time bound of \(O(n\log n)\) whp. This bound is more concrete than the statement "time is near \(n\log n\) with high probability."

If one wants to prove a lower bound as well to get:

\[
T_n=\Theta(f(n))\quad\text{whp},
\]

one must prove both:

\[
\Pr[T_n\le C_2f(n)]\ge1-\delta_2(n)
\]

and:

\[
\Pr[T_n\ge C_1f(n)]\ge1-\delta_1(n),
\]

with \(C_1,C_2>0\). Using the union bound, the probability that both inequalities hold simultaneously is at least:

\[
1-\delta_1(n)-\delta_2(n).
\]

## 7. Quantifier order must be written explicitly

A whp statement usually has the structure:

\[
\exists C>0,\exists c>0,\exists n_0,\ 
\forall n\ge n_0:
\Pr(E_n)\ge1-n^{-c}.
\]

This quantifier order says that we choose the constants first, then guarantee the probability for all sufficiently large sizes.

If there is another input parameter, such as accuracy \(\varepsilon\), the statement may be:

\[
\Pr[E_{n,\varepsilon}]
\ge1-n^{-c}
\]

with \(c\) independent of \(n\), while the time constant may depend on \(\varepsilon\).

If \(c\) is allowed to depend on \(n\), it is no longer a constant in the asymptotic sense. For example, \(c=1/\log n\) gives:

\[
n^{-c}=e^{-1},
\]

which does not tend to 0. Therefore the exponent in a whp bound must be a positive constant independent of \(n\).

## 8. Which parameters can constants depend on?

Suppose an algorithm needs accuracy \(\varepsilon\) and maximum error probability \(\delta\). The time bound may have the form:

\[
T(n,\varepsilon,\delta)
=O\left(\frac{n}{\varepsilon^2}
\log\frac1\delta\right).
\]

When writing \(O(n)\) as \(n\to\infty\), if \(\varepsilon,\delta\) are held fixed, the hidden constant can depend on them. But if \(\varepsilon=\varepsilon(n)\) or \(\delta=\delta(n)\), one cannot hide that dependence and still conclude the same bound in \(n\).

One should explicitly state:

- Constants independent of \(n\).
- Constants that may depend on \(\varepsilon\).
- Whether the error exponent \(c\) is fixed or chosen as required.
- Which parameters change along with input size.

This is important when converting an asymptotic theorem into a resource budget for an application.

## 9. High probability for every input or on average over inputs?

For a randomized algorithm, probability can be taken over internal random bits \(R\), over a random input \(X\), or over both.

A strong guarantee for every fixed input has the form:

\[
\boxed{
\forall x\in\mathcal X_n,\quad
\Pr_R[\text{error}\mid X=x]\le n^{-c}.
}
\]

This means regardless of which valid input of size \(n\) is chosen, the error probability over internal randomness remains bounded.

An average guarantee over an input distribution only says:

\[
\Pr_{X,R}[\text{error}]\le n^{-c}.
\]

The second statement can hide difficult inputs if they occur with very small probability. When reporting a bound, one must state clearly which source the probability is taken over and whether the bound is uniform over all fixed inputs.

## 10. Union bound and simultaneous events

Suppose multiple properties \(E_1,\ldots,E_q\) must hold simultaneously. If:

\[
\Pr(\neg E_i)\le\delta_i
\]

for each \(i\), then the union bound gives:

\[
\boxed{
\Pr\left(\bigcap_{i=1}^{q}E_i\right)
\ge1-\sum_{i=1}^{q}\delta_i.
}
\]

No independence assumption on the events is needed.

If there are \(q(n)\le n^d\) events and each event has error probability at most:

\[
\delta_i\le n^{-a},
\]

then:

\[
\Pr(\text{at least one error})
\le n^d n^{-a}
=n^{-(a-d)}.
\]

To keep the union error probability at most \(n^{-c}\), one can choose \(a\ge c+d\), with constant adjustments or by choosing a slightly larger exponent if the bound has a multiplicative factor.

This is why an algorithm with many components must have sufficiently strong per-component error bounds. A small error probability for each step may not suffice if the number of steps grows with \(n\).

## 11. Example: many simultaneous checks

Suppose a structure has \(n\) buckets and we want to guarantee a property \(E_i\) for each bucket. If:

\[
\Pr(\neg E_i)\le n^{-4}
\]

for each bucket, the union bound gives:

\[
\Pr(\exists i:\neg E_i)
\le n\cdot n^{-4}
=n^{-3}.
\]

Therefore all \(n\) properties hold simultaneously with probability at least:

\[
1-n^{-3}.
\]

If only a per-bucket error probability of \(1/n\) is known, the union bound only gives an upper bound of 1, creating no useful whp guarantee for all \(n\) buckets.

When the goal is a simultaneous property across many elements, one must account for the probability cost of the union rather than only presenting the individual probability of a single element.

## 12. Example: Hoeffding's bound and sample count

Let \(X_1,\ldots,X_m\) be independent, each in \([0,1]\), and:

\[
\mu=\frac1m\sum_{i=1}^{m}\mathbb E[X_i].
\]

Define the sample mean:

\[
\overline X=\frac1m\sum_{i=1}^{m}X_i.
\]

Hoeffding's inequality gives:

\[
\boxed{
\Pr(|\overline X-\mu|\ge\varepsilon)
\le2e^{-2m\varepsilon^2}.
}
\]

To keep the error probability at most \(\delta\), require:

\[
2e^{-2m\varepsilon^2}\le\delta.
\]

Taking logarithms and solving for \(m\):

\[
\boxed{
m\ge\frac{\ln(2/\delta)}{2\varepsilon^2}.
}
\]

This is a bound with explicit constants in the model of independent variables bounded in \([0,1]\).

If we set \(\delta=n^{-c}\), the required number of samples satisfies:

\[
m\ge\frac{c\ln n+\ln2}{2\varepsilon^2}.
\]

For fixed \(\varepsilon,c\), the number of samples is \(O(\log n)\). The hidden constant depends on \(1/\varepsilon^2\) and \(c\).

## 13. Example: coin flipping and high-probability bounds

Flip \(n\) fair, independent coins. Let \(X_i=1\) if the \(i\)-th flip is heads, otherwise \(X_i=0\). Total number of heads:

\[
S=\sum_{i=1}^{n}X_i.
\]

We have:

\[
\mathbb E[S]=\frac n2.
\]

Each \(X_i\in[0,1]\). By Hoeffding:

\[
\Pr\left(\left|S-\frac n2\right|
\ge\frac n6\right)
\le2\exp\left(-\frac{n}{18}\right).
\]

Because an exponential function decays faster than any inverse polynomial, for every fixed \(c>0\), there exists \(n_0\) such that:

\[
2e^{-n/18}\le n^{-c}
\]

for all \(n\ge n_0\).

Therefore:

\[
\frac n3\le S\le\frac{2n}{3}
\]

with high probability. This example illustrates how an exponential bound implies whp for any fixed polynomial exponent.

## 14. Markov does not automatically give a whp bound of the same order

For a non-negative random variable \(X\), Markov gives:

\[
\Pr(X\ge t)\le\frac{\mathbb E[X]}t.
\]

If:

\[
\mathbb E[X]\le C f(n),
\]

then choosing \(t=n^c f(n)\) gives:

\[
\Pr(X\ge n^c f(n))\le Cn^{-c}.
\]

This proves:

\[
X=O(n^c f(n))\quad\text{whp}
\]

with some constant adjustments or exponent reduction as in the previous section.

But it does **not** prove \(X=O(f(n))\) whp. To get a bound of the same order as the expectation, one usually needs a stronger concentration inequality, a special dependence structure, or a direct argument.

For example, a variable can equal \(n f(n)\) with probability \(1/n\) and 0 otherwise. Its expectation is \(f(n)\), yet the probability that it exceeds \(C f(n)\) remains \(1/n\) for every \(C<n\). An expectation bound does not eliminate expensive runs.

## 15. Error bounds with multiplicative factors

In proofs, results often have the form:

\[
\Pr(\text{error})\le C_1e^{-C_2n}
\]

or:

\[
\Pr(\text{error})\le C_1n^{-a}.
\]

One should not ignore these factors if finite-size evaluation is needed.

For a polynomial bound, if we want:

\[
C_1n^{-a}\le n^{-c},
\]

choose \(c<a\) and require:

\[
n\ge C_1^{1/(a-c)}.
\]

For an exponential bound, to have:

\[
C_1e^{-C_2n}\le n^{-c},
\]

we need \(n\) large enough so that:

\[
C_2n\ge c\ln n+\ln C_1.
\]

The factor \(C_1\) and decay rate \(C_2\) affect the threshold size \(n_0\), even though they do not change the exponential nature of the bound.

## 16. Constants in concentration inequalities

Concentration inequalities often have specific constants. For instance, Hoeffding for independent variables \(X_i\in[a_i,b_i]\):

\[
\Pr\left(\sum_i(X_i-\mathbb E[X_i])\ge t\right)
\le
\exp\left(
-\frac{2t^2}{\sum_i(b_i-a_i)^2}
\right).
\]

Changing one assumption can change the constant or even make the inequality inapplicable:

- If variables are not independent, the independent version of Hoeffding cannot be used directly.
- If the value interval is wider, the denominator increases and the bound weakens.
- If variables are unbounded, another tool or tail assumption is needed.
- If variables are weighted, the exact interval width after multiplying by weights must be used.

When citing a probability bound, one must state the accompanying assumptions rather than only naming the inequality.

## 17. Choosing the error exponent by component count

Suppose there are \(q(n)\) components and all must simultaneously satisfy a property. If:

\[
q(n)\le n^d,
\]

we can give each component an error budget:

\[
\delta_i\le n^{-(c+d+1)}.
\]

Then:

\[
\sum_{i=1}^{q(n)}\delta_i
\le n^d n^{-(c+d+1)}
=n^{-(c+1)}
\le n^{-c}.
\]

We have reserved one extra degree of slack to absorb factors or small differences in the bound.

If the number of components is \(q(n)=O(n^d)\) with multiplicative factor \(K\), one can increase the individual exponent by a positive amount or keep \(K\) in the bound and choose \(n_0\) large enough.

If \(q(n)\) grows exponentially, the per-component error budget must decrease fast enough for the sum to remain small. A polynomial bound for each component may not be enough.

## 18. "With high probability" does not mean "always"

A whp statement allows the existence of failing runs. The failure probability decreases with \(n\), yet for every finite \(n\), that probability may still be positive.

Distinguish:

- **Always true:** no random outcome leads to a violation.
- **Whp:** violation probability is bounded by a small function like \(n^{-c}\).
- **With constant probability:** success probability is at least a positive constant, not necessarily tending to 1.
- **Almost surely:** a concept of probability 1 on a sample space; not synonymous with a finite-size whp bound.

If an algorithm has a small error probability but a wrong output has severe consequences, independent verification checks, repetition amplification, or a deterministic algorithm may be needed to guarantee absolute correctness.

## 19. High-probability bounds and accuracy parameters

Many algorithms have an accuracy parameter \(\varepsilon\) and a target error probability \(\delta\). A good statement should retain both parameters:

\[
\Pr(\text{wrong})\le\delta
\]

and:

\[
T(n,\varepsilon,\delta)
=O\left(g(n,\varepsilon,\log(1/\delta))\right).
\]

For example, with Hoeffding:

\[
m=O\left(\frac{\log(1/\delta)}{\varepsilon^2}\right).
\]

If we choose \(\delta=n^{-c}\), we obtain:

\[
m=O\left(\frac{c\log n}{\varepsilon^2}\right).
\]

If \(c\) is a fixed constant, one can write \(O(\log n/\varepsilon^2)\), but should note clearly that the hidden constant depends on \(c\). If a user requires a very large \(c\), the cost increases accordingly.

## 20. Template for writing a complete whp statement

A statement should specify:

1. The event or quantity being bounded.
2. The source of probability.
3. The constants.
4. The threshold size.
5. Parameter dependencies.

For example:

> For every fixed input \(x\) of size \(n\ge n_0\), probabilities are taken over the internal random bits of the algorithm. There exist constants \(C>0\), \(c>0\), and \(n_0\), independent of \(n\) and \(x\), such that:
>
> \[
> \Pr_R[T(x;R)\le Cn\log n]\ge1-n^{-c}.
> \]
>
> The constants may depend on configuration parameters held fixed. This is a high-probability time bound per input, not a worst-case bound over all random bit strings.

If the bound holds only on average over an input distribution, replace the quantifier "for every fixed input" with a description of the distribution and write probabilities over both \(X,R\).

## 21. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Equating \(1-o(1)\) with whp | \(o(1)\) may decay slower than every inverse polynomial | State error bound \(n^{-c}\) with \(c>0\) |
| Not stating exponent \(c\) | Unknown how fast error probability decays | State \(c\), or at least fixed \(c>0\) |
| Allowing \(c\) to vary with \(n\) | May prevent the bound from tending to 0 | Keep \(c\) independent of \(n\) |
| Dropping factor \(C\) in error bound | Can be wrong at finite sizes | Keep \(C\), or lower exponent and state \(n_0\) |
| Hiding \(\varepsilon,\delta\) dependence inside \(O\) | Bound may not be uniform when parameters vary | State clearly which parameters are held fixed |
| Using per-component bounds for simultaneous conclusions | Total error probability may grow with component count | Apply union bound and allocate error budgets |
| Using Markov to conclude same order as expectation whp | Markov usually needs a threshold larger by a factor of \(n^c\) | Use concentration bounds or a stronger tail argument |
| Not stating whether probability is over input or internal randomness | Two guarantees can differ significantly | Write \(\Pr_R\), \(\Pr_X\), or \(\Pr_{X,R}\) explicitly |
| Treating whp as always true | Bound allows positive error probability | State error level and verification mechanism if needed |
| Using concentration theorem with wrong assumptions | Bound may no longer hold | Check independence, variable bounds, and theorem conditions |

## 22. Checklist for verifying a probability bound

When reading or proving a whp bound yourself:

1. **Identify the event:** what exactly must hold?
2. **Define the random variable:** cost, number of collisions, sample count, or another quantity?
3. **Identify the source of randomness:** input, internal bits, or both?
4. **Write the error probability:** \(\Pr(\neg E_n)\) or \(\Pr[X_n>Cf(n)]\).
5. **Keep the constants:** do not drop factors or exponents without justification.
6. **Check quantifiers:** are the constants independent of \(n\)?
7. **Check parameters:** are \(\varepsilon,\delta\) fixed or varying with \(n\)?
8. **Check the threshold:** from which \(n_0\) does the bound hold?
9. **Combine events:** if multiple properties must hold together, use the union bound.
10. **Compare rates:** distinguish \(1-o(1)\), \(1-n^{-c}\), and \(1-e^{-\Omega(n^\alpha)}\).
11. **Check theorem assumptions:** independence, variable bounds, finite expectation, and other conditions.
12. **Write a complete conclusion:** explicitly state expected, worst-case, or whp.

## 23. Self-check exercises

### Exercise 1

An event occurs with probability at least \(1-1/n^3\) for all sufficiently large \(n\). Can it be said to occur whp under the polynomial convention?

**Answer:** Yes. Choose \(c=3\).

### Exercise 2

The error probability is \(1/\log n\). Is it \(n^{-\Omega(1)}\)?

**Answer:** No. It approaches 0, but slower than every \(n^{-c}\) with fixed \(c>0\).

### Exercise 3

If \(\Pr(\text{error})\le 20n^{-5}\), give a simpler bound of the form \(n^{-c}\) with \(c<5\).

**Answer:** Choose \(c=4\). When \(n\ge20\), \(20n^{-5}\le n^{-4}\).

### Exercise 4

There are \(n^2\) events, each with error probability at most \(n^{-5}\). By the union bound, the probability of at least one error is at most what?

**Answer:**

\[
n^2n^{-5}=n^{-3}.
\]

### Exercise 5

Hoeffding for \(m\) independent samples in \([0,1]\) gives:

\[
\Pr(|\overline X-\mu|\ge\varepsilon)
\le2e^{-2m\varepsilon^2}.
\]

To keep the error probability at most \(\delta\), at least how large must \(m\) be?

**Answer:**

\[
m\ge\frac{\ln(2/\delta)}{2\varepsilon^2}.
\]

### Exercise 6

If \(\mathbb E[X]\le f(n)\), can one conclude \(X=O(f(n))\) whp using Markov alone?

**Answer:** No. Markov only gives \(\Pr[X\ge n^c f(n)]\le n^{-c}\) with a threshold larger by \(n^c\), not a bound of the same order \(f(n)\).

### Exercise 7

Which statement is stronger: "holds with probability \(1-o(1)\)" or "holds with probability at least \(1-n^{-2}\)"?

**Answer:** The bound \(1-n^{-2}\) is stronger because it specifies the decay rate of the error probability. It also implies \(1-o(1)\).

## 24. Conclusion

"With high probability" needs to be defined via a specific error bound. Under the common polynomial convention, an event \(E_n\) occurs whp if its error probability does not exceed \(n^{-c}\) for a fixed constant \(c>0\) when \(n\) is sufficiently large. This is stronger than merely saying the probability tends to 1, yet weaker than a guarantee of absolute correctness.

A complete probabilistic statement must retain multiplicative factors, error exponents, threshold \(n_0\), source of randomness, and parameter dependencies. When combining multiple events, one must sum the error budgets using the union bound; when using concentration inequalities, one must verify the exact assumptions and constants. Explicitly writing quantifiers and error bounds helps distinguish per-input guarantees from distributional averages, turning a qualitative phrase into a verifiable and applicable result.
