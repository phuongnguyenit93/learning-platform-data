# Sampling with replacement versus without replacement

In the probabilistic analysis of algorithms, the sampling method directly affects probability distributions, independence of draws, collision/duplicate probability, and execution cost. **Sampling with replacement** allows an element to be chosen multiple times; after each draw, the element is returned to the population. **Sampling without replacement** removes the chosen element from subsequent draws, so each element appears at most once.

The two models can have the same expected value for a quantity while having different variances and probabilities for individual outcomes. Therefore, one model cannot be substituted for the other merely because both choose randomly. When analyzing algorithms, one must state clearly the population, number of draws, replacement rule, whether order is counted, and the quantity being measured.

This lesson belongs to the **Probability in Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability, while also considering lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on probabilistic models of sampling with and without replacement, binomial and hypergeometric distributions, expectation, variance, duplicate probability, along with applications in randomized algorithms and data processing.

## 1. Population and sample models

Suppose there is a finite population of \(N\) distinct elements:

\[
U=\{u_1,u_2,\ldots,u_N\}.
\]

We draw \(n\) times, where \(n\) is the number of samples to collect. An element may carry a property of interest, such as:

- A record labeled faulty or non-faulty.
- An edge belonging to a weight group.
- A key belonging to a set of keys to be queried.
- A customer belonging to a converted or unconverted group.

Let \(K\) be the number of elements in the population having the “success” property. The population success proportion is:

\[
p=\frac KN,\qquad 0\leq p\leq1.
\]

We are interested in the random variable \(X\), the number of successful elements in a sample of \(n\) draws.

Two models must be distinguished:

1. **With replacement:** after each draw, the element is returned to the population. Every subsequent draw again has all \(N\) elements available.
2. **Without replacement:** the drawn element is removed from the population for subsequent draws. The same element cannot be chosen twice.

In both models, if every element initially has an equal chance of being chosen, the sample is random according to the stated design. However, the conditional probabilities after prior draws are different.

## 2. Sampling with replacement

On each draw with replacement:

- The population still has \(N\) elements.
- The probability of choosing a specific element is always \(1/N\).
- If the draws use independent random sources, the outcomes of the draws are independent.
- An element can appear multiple times in the outcome sequence.

For example, a population of four elements:

\[
U=\{A,B,C,D\}.
\]

A valid sampling sequence can be:

~~~text
A, C, A, D, A
~~~

Element \(A\) appears three times. Each occurrence is a separate draw outcome, even though they reference the same population element.

If we examine a specific element \(u_j\), the number of times it is drawn in \(n\) draws with replacement follows a binomial distribution with success probability \(1/N\):

\[
X_j\sim\operatorname{Binomial}\left(n,\frac1N\right).
\]

Therefore:

\[
\mathbb E[X_j]=\frac nN,
\qquad
\operatorname{Var}(X_j)=n\frac1N\left(1-\frac1N\right).
\]

## 3. Sampling without replacement

On each draw without replacement:

- The remaining population size decreases by one after each choice.
- A drawn element can no longer be chosen again.
- The probability of choosing a specific element on the next draw depends on what has already been drawn.
- A sample consists of \(n\) distinct elements when \(n\leq N\).

With the same four-element population, a sample without replacement can be:

~~~text
A, C, D, B
~~~

But cannot be:

~~~text
A, C, A, D
~~~

because \(A\) was already chosen on the first draw.

If we care only about the set of chosen elements and every subset of size \(n\) has equal probability, this is a **simple random sample without replacement**. If we also care about order, we have an ordered sample of \(n\) distinct elements; each ordered sequence has probability \(1/(N)_n\), where:

\[
(N)_n=N(N-1)\cdots(N-n+1)
\]

is the falling factorial.

Without replacement requires \(n\leq N\). If more than \(N\) draws are needed, we must change models or split into multiple batches with replacement.

## 4. Conditional probability and independence

Suppose the population has \(K\) successful elements out of \(N\) elements.

### 4.1. With replacement

The probability that a draw succeeds is always:

\[
\Pr(\text{success on draw }i)=\frac KN=p.
\]

Regardless of whether the previous draw succeeded or failed, the population's success proportion does not change. With independent draws:

\[
\Pr(A_i\cap A_j)=\Pr(A_i)\Pr(A_j)
\]

for two events on two different draws.

### 4.2. Without replacement

If the first draw yields a successful element, the second draw has success probability:

\[
\frac{K-1}{N-1}.
\]

If the first draw yields a failure element, the second draw has success probability:

\[
\frac K{N-1}.
\]

The probability on the next draw changes according to the previous outcome. Hence the success indicators across individual draws are not independent.

However, the marginal probability of each draw is still \(K/N\), since all positions in the sample order are symmetric. Therefore, the expected number of successes in \(n\) draws without replacement is still \(nK/N\), even though the distribution and variance differ from the with-replacement model.

## 5. Binomial distribution when sampling with replacement

Let \(X\) be the number of times a successful element is drawn in \(n\) draws with replacement. Each draw is an independent Bernoulli trial with success probability \(p=K/N\).

Therefore:

\[
\boxed{X\sim\operatorname{Binomial}(n,p).}
\]

Probability of having exactly \(x\) successes:

\[
\boxed{
\Pr(X=x)=
\binom nx p^x(1-p)^{n-x},
\quad x=0,1,\ldots,n.
}
\]

Where:

\[
\binom nx=\frac{n!}{x!(n-x)!}
\]

is the number of ways to choose \(x\) successful positions out of \(n\) draws.

Expectation and variance:

\[
\boxed{\mathbb E[X]=np}
\]

and:

\[
\boxed{\operatorname{Var}(X)=np(1-p).}
\]

The expectation can be derived by setting \(I_i=1\) if draw \(i\) succeeds and \(I_i=0\) if it fails:

\[
X=\sum_{i=1}^{n}I_i.
\]

By linearity of expectation:

\[
\mathbb E[X]=\sum_{i=1}^{n}\mathbb E[I_i]
=np.
\]

Since the indicators are independent, the variance of the sum equals the sum of the variances:

\[
\operatorname{Var}(X)
=\sum_{i=1}^{n}p(1-p)
=np(1-p).
\]

## 6. Hypergeometric distribution when sampling without replacement

For simple random sampling without replacement, to have exactly \(x\) successful elements:

- Choose \(x\) elements from the \(K\) successful elements.
- Choose \(n-x\) elements from the remaining \(N-K\) elements.
- The total number of subsets of size \(n\) is \(\binom Nn\).

Therefore:

\[
\boxed{
\Pr(X=x)=
\frac{\binom Kx\binom{N-K}{n-x}}{\binom Nn}.
}
\]

This is the **hypergeometric distribution**:

\[
X\sim\operatorname{Hypergeometric}(N,K,n).
\]

Valid values of \(x\) must satisfy:

\[
\max(0,n-(N-K))\leq x\leq\min(n,K).
\]

Expectation:

\[
\boxed{\mathbb E[X]=n\frac KN=np.}
\]

Variance:

\[
\boxed{
\operatorname{Var}(X)
=np(1-p)\frac{N-n}{N-1}
}
\]

when \(N>1\). The factor:

\[
\frac{N-n}{N-1}
\]

is called the finite population correction factor in this variance expression.

When \(n=N\), the sample contains the entire population, so \(X=K\) with certainty and the variance equals 0. The formula above also yields 0.

## 7. Why is the variance smaller without replacement?

In sampling with replacement, the draws are independent. A successful outcome does not reduce the chance of success on the next draw.

In sampling without replacement, if a successful element has already been drawn, the number of remaining successful elements decreases. This creates negative dependence between draws and makes the total number of successes fluctuate less.

For \(0<n<N\), the factor:

\[
\frac{N-n}{N-1}<1.
\]

Therefore:

\[
\operatorname{Var}_{\mathrm{without}}(X)
<
\operatorname{Var}_{\mathrm{with}}(X)
\]

when \(0<p<1\).

This is why sampling without replacement generally provides a more accurate estimate of a proportion in a finite population for the same sample size, when the sampling design is simple random sampling and other conditions are equal.

## 8. Example: two red elements among four elements

Suppose the population has:

~~~text
Đỏ, Đỏ, Xanh, Xanh
~~~

We draw \(n=2\) times and let \(X\) be the number of red elements drawn. Then:

\[
N=4,\quad K=2,\quad p=\frac12.
\]

### 8.1. With replacement

Each draw has probability \(1/2\) of red, independently:

\[
\Pr(X=2)=\left(\frac12\right)^2=\frac14.
\]

\[
\Pr(X=0)=\left(\frac12\right)^2=\frac14.
\]

\[
\Pr(X=1)=2\cdot\frac12\cdot\frac12=\frac12.
\]

Expectation:

\[
\mathbb E[X]=2\cdot\frac12=1.
\]

Variance:

\[
\operatorname{Var}(X)
=2\cdot\frac12\cdot\frac12
=\frac12.
\]

### 8.2. Without replacement

There are \(\binom42=6\) subsets of size 2, equally likely:

- Choosing both red: 1 way.
- Choosing both blue: 1 way.
- Choosing one red and one blue: 4 ways.

Therefore:

\[
\Pr(X=2)=\frac16,\quad
\Pr(X=0)=\frac16,\quad
\Pr(X=1)=\frac46=\frac23.
\]

Expectation:

\[
\mathbb E[X]=2\cdot\frac24=1.
\]

Variance:

\[
\operatorname{Var}(X)
=2\cdot\frac12\cdot\frac12
\cdot\frac{4-2}{4-1}
=\frac13.
\]

The two models have the same expectation of 1, yet the probability of drawing two elements of the same color and the variance differ. One cannot infer that two distributions are the same merely from equal expectations.

## 9. Probability an element is chosen at least once

Consider a specific element \(u\) in the population.

### 9.1. With replacement

Each draw fails to choose \(u\) with probability \(1-1/N\). The draws are independent, so the probability \(u\) does not appear in any of the \(n\) draws is:

\[
\left(1-\frac1N\right)^n.
\]

Therefore:

\[
\boxed{
\Pr(u\text{ appears at least once})
=1-\left(1-\frac1N\right)^n.
}
\]

### 9.2. Without replacement

If \(n\leq N\), every subset of size \(n\) is equally likely. The probability of not choosing \(u\) is:

\[
\frac{\binom{N-1}{n}}{\binom Nn}
=\frac{N-n}{N}.
\]

Therefore:

\[
\boxed{
\Pr(u\text{ is chosen})=\frac nN.
}
\]

This probability holds because in a sample without replacement, each element has marginal probability \(n/N\) of appearing.

## 10. Expected number of distinct elements in a sample with replacement

When sampling with replacement, the number of draws is \(n\), but the number of distinct elements may be smaller than \(n\) due to duplicates.

Let \(D\) be the number of distinct elements that appear. For each element \(u_j\), set:

\[
I_j=
\begin{cases}
1,&u_j\text{ appears at least once},\\
0,&\text{otherwise}.
\end{cases}
\]

Then:

\[
D=\sum_{j=1}^{N}I_j.
\]

By linearity of expectation:

\[
\begin{aligned}
\mathbb E[D]
&=\sum_{j=1}^{N}\Pr(I_j=1)\\
&=N\left[1-\left(1-\frac1N\right)^n\right].
\end{aligned}
\]

Thus:

\[
\boxed{
\mathbb E[D]
=N\left[1-\left(1-\frac1N\right)^n\right].
}
\]

For \(n\) small compared to \(N\), the expected number of distinct elements is close to \(n\). As \(n\) grows, duplicates increase and \(\mathbb E[D]\) approaches \(N\).

For sampling without replacement:

\[
D=n
\]

with certainty, so \(\mathbb E[D]=n\).

## 11. Probability of at least one duplicate

With \(n\) draws with replacement from \(N\) equally likely elements, assume \(n\leq N\). The probability that no element repeats is:

\[
\Pr(\text{no duplicate})
=\frac{N}{N}\cdot\frac{N-1}{N}
\cdots\frac{N-n+1}{N}.
\]

Therefore:

\[
\boxed{
\Pr(\text{no duplicate})
=\frac{(N)_n}{N^n}.
}
\]

Probability of having at least one duplicate:

\[
\boxed{
\Pr(\text{has duplicate})
=1-\frac{(N)_n}{N^n}.
}
\]

If \(n>N\), a duplicate is guaranteed by the pigeonhole principle.

When \(n\) is small compared to \(N\), we can use the approximation:

\[
\Pr(\text{has duplicate})
\approx 1-\exp\left(-\frac{n(n-1)}{2N}\right).
\]

If the duplicate probability is still small, expanding further approximates to:

\[
\Pr(\text{has duplicate})
\approx\frac{n(n-1)}{2N}.
\]

This is a form of the birthday paradox. It shows that only on the order of \(\sqrt N\) draws are needed to produce a significant duplicate probability, even when the population has a large \(N\) elements.

For sampling without replacement, the duplicate probability is 0 by definition.

## 12. Coupon collector problem

An important application of sampling with replacement is the coupon collector problem. On each independent draw, we choose uniformly one of \(N\) types. The goal is to have seen all \(N\) types.

When \(k\) distinct types have been collected, the probability the next draw is a new type equals:

\[
\frac{N-k}{N}.
\]

The expected number of draws to receive the next new type is:

\[
\frac{N}{N-k}.
\]

Let \(X_k\) be the waiting count to increase the number of collected types from \(k\) to \(k+1\). By linearity of expectation:

\[
\begin{aligned}
\mathbb E[T]
&=\sum_{k=0}^{N-1}\mathbb E[X_k]\\
&=\sum_{k=0}^{N-1}\frac{N}{N-k}\\
&=N\sum_{j=1}^{N}\frac1j.
\end{aligned}
\]

Let the harmonic number be:

\[
H_N=\sum_{j=1}^{N}\frac1j.
\]

We have:

\[
\boxed{\mathbb E[T]=NH_N=\Theta(N\log N).}
\]

With sampling without replacement from exact \(N\) types and drawing all \(N\) elements, the number of draws is exactly \(N\). This difference is huge: with replacement can repeat many already seen types, while without replacement guarantees each draw provides a new element.

If only \(k<N\) types need to be collected, the corresponding expectation formula is:

\[
\mathbb E[T_k]
=N(H_N-H_{N-k}).
\]

## 13. Binomial approximation to the hypergeometric

The hypergeometric distribution accurately describes the number of successes in a sample without replacement. When the population is large and the sample forms a small fraction, the dependence between draws is weaker; the binomial distribution can be a useful approximation.

The two distributions have the same expectation:

\[
\mathbb E[X]=np.
\]

But the variances differ:

\[
\operatorname{Var}_{\mathrm{with}}(X)=np(1-p),
\]

\[
\operatorname{Var}_{\mathrm{without}}(X)
=np(1-p)\frac{N-n}{N-1}.
\]

If \(n/N\) is very small, the correction factor is close to 1:

\[
\frac{N-n}{N-1}\approx1.
\]

In that case, the binomial distribution can approximate the hypergeometric for practical calculations. If the sample makes up a significant portion of the population, the correction factor cannot be ignored.

The rule “sample smaller than about 5% of the population” is sometimes used as a practical guideline to treat draws as nearly independent; this is an empirical rule of thumb, not a universal theorem. Required accuracy and the form of the quantity being estimated may demand stricter conditions.

## 14. Estimating the population mean

Suppose each element \(u_i\) has a fixed value \(y_i\). Population mean:

\[
\mu=\frac1N\sum_{i=1}^{N}y_i.
\]

We draw \(n\) samples and use the sample mean:

\[
\overline Y=\frac1n\sum_{j=1}^{n}Y_j.
\]

### 14.1. With replacement

The \(Y_j\) are independent and identically distributed uniformly on the population. If the variance of a single draw is:

\[
\sigma_N^2=\frac1N\sum_{i=1}^{N}(y_i-\mu)^2,
\]

then:

\[
\mathbb E[\overline Y]=\mu,
\qquad
\operatorname{Var}(\overline Y)=\frac{\sigma_N^2}{n}.
\]

### 14.2. Without replacement

Define the population variance under the finite-sample convention:

\[
S^2=\frac1{N-1}\sum_{i=1}^{N}(y_i-\mu)^2.
\]

For simple random sampling without replacement:

\[
\mathbb E[\overline Y]=\mu
\]

and:

\[
\boxed{
\operatorname{Var}(\overline Y)
=\left(1-\frac nN\right)\frac{S^2}{n}.
}
\]

The factor:

\[
1-\frac nN
\]

is the finite population correction under the \(S^2\) variance convention above.

When sampling the entire population, \(n=N\), the sample mean equals the population mean exactly and the variance is 0. When \(n\ll N\), the correction is close to 1.

## 15. Sampling in randomized algorithms

In algorithms, sampling can be used to:

- Estimate a statistic without scanning all data.
- Select candidates for a pivot or partitioning structure.
- Randomly check a subset of constraints.
- Obtain a subset for training, testing, or evaluation.
- Select a number of edges, vertices, or records for inspection.

The model must match the question.

If each choice is desired to be an independent trial from the same distribution, use sampling with replacement. If a subset of distinct elements is desired, use sampling without replacement.

For example, when selecting 100 records to inspect:

- With replacement: a record may be inspected multiple times and some records may not appear.
- Without replacement: there are exactly 100 distinct records if the population has at least 100 records.

If the inspection result of a record is fixed, sampling with replacement provides no new information when selecting the same record again. That can reduce the effective number of distinct samples.

## 16. Sampling with replacement using random indices

If an array has \(N\) elements and supports random access:

~~~text
SAMPLE-WITH-REPLACEMENT(A, n):
    result = empty list
    repeat n times:
        j = RANDOM-INTEGER(0, length(A) - 1)
        append A[j] to result
    return result
~~~

If the random generator chooses each index uniformly, each draw has probability \(1/N\). With an independent generator, the draws are independent.

Time:

\[
T(n)=O(n)
\]

and memory for the result list:

\[
S(n)=O(n).
\]

If each sample only needs to be processed and discarded, auxiliary memory can be reduced to \(O(1)\), excluding input data memory.

## 17. Sampling without replacement using partial Fisher-Yates

If the array can be reordered, partial Fisher-Yates selects \(n\) distinct elements:

~~~text
PARTIAL-FISHER-YATES(A, n):
    N = length(A)
    for i = 0 to n - 1:
        j = RANDOM-INTEGER(i, N - 1)
        swap(A[i], A[j])
    return A[0 .. n - 1]
~~~

At step \(i\), the algorithm uniformly picks a position in the unchosen part \([i,N-1]\) and places that element at position \(i\). After this step, the element at position \(i\) is not revisited.

The number of possible ordered choices is:

\[
N(N-1)\cdots(N-n+1)=(N)_n.
\]

Each ordered sequence is generated with probability:

\[
\frac1N\cdot\frac1{N-1}\cdots\frac1{N-n+1}
=\frac1{(N)_n}.
\]

Therefore, all ordered sequences of \(n\) distinct elements are equally likely. Discarding order, all subsets of size \(n\) are also equally likely.

The algorithm uses \(O(n)\) random selections and swaps, but usually modifies the input array. If the array must be kept intact, it can be copied first, increasing memory to \(O(N)\), or reservoir sampling can be used if data arrives as a stream.

## 18. Reservoir sampling for data streams

When data is too large or can only be read in a single pass, we cannot store the entire array and swap. Reservoir sampling selects a sample without replacement of size \(k\) from a stream of \(N\) unknown-size elements.

Reservoir Sampling algorithm (Algorithm R):

~~~text
RESERVOIR-SAMPLE(stream, k):
    R = first k elements of stream

    for i = k to N - 1:
        j = RANDOM-INTEGER(0, i)
        if j < k:
            R[j] = next stream element

    return R
~~~

When processing the \((i+1)\)-th element, the algorithm chooses a uniform integer in \([0,i]\). If \(j<k\), the new element replaces the element currently at position \(j\) in the reservoir.

### 18.1. Why does each element have probability \(k/N\) of being kept?

Consider an element at position \(t\), with \(t\geq k\). When it arrives:

\[
\Pr(\text{placed into reservoir})=\frac{k}{t+1}.
\]

Afterward, for this element to remain in the reservoir until the end of the stream, it must not be replaced in subsequent steps.

At the step processing element \(i+1\), with \(i>t\), the probability that an element already in the reservoir is not replaced is:

\[
1-\frac1{i+1}=\frac i{i+1},
\]

because only one index choice replaces the position holding it.

Therefore:

\[
\begin{aligned}
\Pr(t\text{ remains in final sample})
&=\frac{k}{t+1}
\prod_{i=t+1}^{N-1}\frac{i}{i+1}\\
&=\frac{k}{t+1}\cdot\frac{t+1}{N}\\
&=\frac{k}{N}.
\end{aligned}
\]

The elements in the initial \(k\) positions also have final probability \(k/N\), since each initial element can be replaced across steps by the same symmetric mechanism.

The algorithm produces a simple random sample without replacement. Time is \(O(N)\), auxiliary memory is \(O(k)\), and only a single pass over the stream is needed.

## 19. Repeated sampling until enough distinct elements are obtained

A simple way to draw \(n\) elements without replacement is:

1. Draw a random element with replacement.
2. If the element has not appeared yet, add it to the result set.
3. If it has already appeared, discard the draw and try again.
4. Stop when \(n\) distinct elements are obtained.

This method is correct if each draw is uniform and only unseen elements are accepted. However, the cost can be large when \(n\) is close to \(N\).

When \(k\) distinct elements have been obtained, the probability the next draw yields a new element is:

\[
\frac{N-k}{N}.
\]

The expected number of trials to obtain the next new element is:

\[
\frac{N}{N-k}.
\]

Expected total number of trials to obtain \(n\) distinct elements:

\[
\mathbb E[T_n]
=\sum_{k=0}^{n-1}\frac{N}{N-k}
=N(H_N-H_{N-n}).
\]

If \(n\) is small compared to \(N\), the cost is close to \(n\). If \(n=N\), the cost becomes \(NH_N=\Theta(N\log N)\).

To draw a large sample or nearly the entire population, partial Fisher-Yates or a dedicated algorithm is usually more efficient than retrying and deduplicating.

## 20. Memory cost and deduplication data structures

Sampling with replacement can output each draw directly; if the whole sequence must be stored, memory is \(O(n)\).

Sampling without replacement must ensure no duplicates are chosen. Options include:

- Permutation array or Fisher-Yates: usually requires random access and may modify the array.
- Reservoir sampling: \(O(k)\) memory for a sample of size \(k\), suitable for data streams.
- Hash set: stores already chosen elements, \(O(1)\) expected duplicate check per draw; \(O(k)\) memory cost.
- Bitmap: suitable when the element domain is bounded integer indices, requiring \(O(N)\) bits.

If using a hash set and resampling until enough samples are collected, the expected total number of trials must be accounted for separately. One cannot simply write \(O(k)\) operations while ignoring trials rejected due to duplicates.

## 21. Sampling and estimating algorithm running time

Suppose a dataset consists of \(N\) queries, each with processing time \(y_i\). We want to estimate the average time by sampling \(n\) queries.

If sampling with replacement:

- The same query may be measured multiple times.
- Results reflect run-to-run variation if running time has random noise.
- Measurements are independent only when the environment and random source are appropriately modeled.

If sampling without replacement:

- Each query in the set is measured at most once.
- The sample covers distinct queries better when \(n\) is not too small.
- With a finite population and fixed measurements, the variance of the sample mean has the finite population correction factor.

If the goal is measuring timing noise of the same task, sampling with replacement or deliberate repetition may be appropriate. If the goal is surveying distinct input cases, sampling without replacement is usually more reasonable.

## 22. Sampling in Quickselect and pivot selection

A pivot-selection algorithm may draw several random candidates and use their median as the pivot.

If selecting \(s\) positions with replacement:

- A position may be chosen multiple times.
- The sample may contain fewer than \(s\) distinct elements.
- Duplicate observations provide no additional information about other positions.

If selecting \(s\) positions without replacement:

- There are exactly \(s\) distinct positions when \(s\leq N\).
- The sample is a simple random subset if the algorithm chooses uniformly.
- Analyzing the sample rank requires the hypergeometric model instead of assuming independent draws.

Without replacement is usually suitable when surveying a subset of distinct elements is desired. With replacement can still be used in some probabilistic algorithms, but the possibility of duplicates must be included in analyzing pivot quality.

## 23. Concentration bounds and probability of deviating from expectation

To analyze a randomized algorithm, expectation is not enough if guarantees are needed against running too slowly or large deviations. Concentration bounds are also needed.

For \(X\sim\operatorname{Binomial}(n,p)\), Chernoff bounds give upper bounds on the probability \(X\) deviates from \(np\). For example, for \(0<\delta\leq1\):

\[
\Pr(X\geq(1+\delta)np)
\leq\exp\left(-\frac{\delta^2np}{3}\right).
\]

For sampling without replacement, Hoeffding-type bounds also apply to sums of bounded values; sampling without replacement typically concentrates at least as well as or better than independent sampling under suitable conditions.

If values in the population lie in the interval \([a,b]\), for simple random sampling without replacement, one form of Hoeffding's bound is:

\[
\Pr(|\overline Y-\mu|\geq\varepsilon)
\leq
2\exp\left(
-\frac{2n\varepsilon^2}{(b-a)^2}
\right).
\]

These bounds help turn expectation statements into probabilistic guarantees. When using an inequality, one must check the conditions on independence, value bounds, and sampling method.

## 24. Distinguishing sequence probability and subset probability

With sampling with replacement, an ordered outcome sequence of length \(n\) has probability:

\[
\frac1{N^n}
\]

if each draw is uniform and independent.

With sampling without replacement, an ordered sequence of \(n\) distinct elements has probability:

\[
\frac1{(N)_n}.
\]

If order is discarded, a subset of size \(n\) has probability:

\[
\frac1{\binom Nn}.
\]

Do not use denominator \(N^n\) for subsets without replacement, or use \(\binom Nn\) to count ordered sequences without handling the permutation factor.

For example, subset \(\{A,B\}\) has \(2!\) orderings: \(A,B\) and \(B,A\). The probability of the subset is the sum of the probabilities of these two sequences.

## 25. When are the two models nearly the same?

If \(n/N\) is small, the probability of redrawing an already selected element in the with-replacement model is low. Then:

- The expected number of successes in both models is the same.
- The hypergeometric variance is close to the binomial variance.
- The duplicate probability in sampling with replacement may be small.

However, “nearly the same” must be quantified according to the quantity to be analyzed. For example:

- With \(n\) on the order of \(\sqrt N\), the duplicate probability may already be significant.
- With a very small success rate \(p\), relative differences in variance may still matter.
- If the algorithm is sensitive to a duplicate sample, even a small duplicate probability can affect correctness or running time.

When an approximation is unnecessary, use the exact distribution of the sampling design.

## 26. Assumptions about uniformity and source of randomness

The formulas above assume each element has an equal chance of being chosen and the random source performs selections according to the required distribution.

In programs:

- RANDOM-INTEGER(a,b) must choose uniformly over integers in the closed interval.
- If taking modulo on a random integer whose range is not divisible by the number of choices, modulo bias can occur.
- If a pseudorandom generator has state or periodicity, draws are not necessarily strictly independent.
- If the population changes during sampling, the static \(N,K\) model no longer applies directly.

For probabilistic algorithms, state clearly whether results are based on an ideal random model or a specific pseudorandom generator. Theoretical analysis typically assumes independent uniform choices; implementation must avoid bias from how numbers are generated.

## 27. Populations with unequal selection weights

Not every design selects uniformly. If element \(u_i\) has weight \(w_i\), its selection probability can be:

\[
\Pr(u_i)=\frac{w_i}{\sum_j w_j}.
\]

When sampling with replacement, if every draw uses the same weight distribution independently, the draws are independent and identically distributed.

When sampling without replacement with weights, there are several different designs:

- Probability proportional to weight at each step and updating remaining weights.
- Sampling with pre-specified inclusion probabilities.
- Weighted reservoir algorithms.

There is no single hypergeometric formula for all weighted designs without replacement. The hypergeometric formula in earlier sections requires simple random sampling with equal selection probabilities.

## 28. Summary comparison

| Property | With replacement | Without replacement |
|---|---|---|
| Population size between draws | Always \(N\) | Decreases after each draw |
| Duplicate element selection | Possible | Impossible |
| Independence between draws | Yes, if drawn independently and identically | No; draws are dependent |
| Number of successes | Binomial | Hypergeometric |
| Expected number of successes | \(np\) | \(np\) |
| Variance of number of successes | \(np(1-p)\) | \(np(1-p)(N-n)/(N-1)\) |
| Number of distinct elements in sample | Random | Exactly \(n\) |
| Number of ordered samples | \(N^n\) | \((N)_n\) |
| Suitable for | Independent trials, repeated simulations | Distinct subsets, finite-population inspection |

## 29. Workflow for choosing a model in algorithm analysis

When a problem says “draw \(n\) elements randomly”, clarify:

1. **Population:** how many elements \(N\) are there, and does it change during sampling?
2. **Goal:** do we need an observation sequence, a distinct subset, or the count of occurrences of a property?
3. **Replacement:** can a chosen element be chosen again?
4. **Uniformity:** does every element have the same probability of being chosen?
5. **Order:** are two samples with different orders considered different outcomes?
6. **Random variable:** are we counting successes, distinct elements, duplicates, or completion time?
7. **Distribution:** use binomial for independent draws with replacement; use hypergeometric for simple random sampling without replacement.
8. **Expectation and variance:** compute both if variability needs to be assessed.
9. **Tail probabilities:** use concentration bounds when threshold-exceedance probability is needed.
10. **Implementation cost:** account for random number generation time, duplicate checking, sample storage, and data access.
11. **Approximation:** replace hypergeometric with binomial only when sample-to-population ratio and error are acceptable.
12. **Verification:** test cases \(n=0\), \(n=1\), \(n=N\), \(K=0\), \(K=N\), and boundary ranges.

## 30. Common mistakes

- **Thinking the two models have the same distribution because they have the same expectation:** the expected number of successes is \(np\) for both, yet variance and individual outcome probabilities differ.
- **Assuming draws without replacement are independent:** prior outcomes alter the remaining population.
- **Using the binomial distribution for without-replacement samples:** hypergeometric must be used for simple random sampling from a finite population.
- **Forgetting duplicate elements in with-replacement samples:** drawing \(n\) times does not mean having \(n\) distinct elements.
- **Using subset probability formulas for ordered sequences:** distinguish \(\binom Nn\) from \((N)_n\).
- **Using approximations when the sample forms a large fraction:** the finite population correction factor can be important.
- **Ignoring retry costs when deduplicating:** sampling without replacement by sampling with replacement and discarding duplicates can take many trials when \(n\) is close to \(N\).
- **Treating reservoir as automatically uniform:** the algorithm must have a proof of the selection probability of each element or subset.
- **Ignoring modulo bias:** how random numbers are converted to indices can make probabilities non-uniform.
- **Using the hypergeometric formula for weighted sampling:** that formula holds only for equiprobable simple random sampling.
- **Measuring only the average:** when running time or sample count has a long tail, variance and threshold-exceedance probabilities must be examined.
- **Ignoring storage costs:** sampling without replacement often requires a deduplication mechanism or sample storage structure.

## 31. Self-check

**Question 1.** What is the fundamental difference between sampling with replacement and without replacement?

**Answer:** With replacement returns the chosen element to the population so it can be chosen again; without replacement removes that element from subsequent draws.

**Question 2.** Which distribution does the number of successes in \(n\) independent draws with replacement follow?

**Answer:** The binomial distribution \(\operatorname{Binomial}(n,p)\), with \(p=K/N\).

**Question 3.** Which distribution does the number of successes in a simple random sample without replacement follow?

**Answer:** The hypergeometric distribution with parameters \(N,K,n\).

**Question 4.** Why do both models have the same expected number of successes \(np\)?

**Answer:** Each sample position has marginal probability \(p=K/N\) of being a success; applying linearity of expectation does not require the indicators to be independent.

**Question 5.** What is the variance of the number of successes when sampling without replacement?

**Answer:** \(np(1-p)(N-n)/(N-1)\), smaller than the binomial variance when \(0<n<N\) and \(0<p<1\).

**Question 6.** What is the probability of having at least one duplicate in \(n\) draws with replacement from \(N\) elements, when \(n\leq N\)?

**Answer:** \(1-(N)_n/N^n\), with \((N)_n=N(N-1)\cdots(N-n+1)\).

**Question 7.** How much auxiliary memory does reservoir sampling of size \(k\) require?

**Answer:** \(O(k)\), independent of having to store the entire stream of \(N\) elements.

**Question 8.** When can the hypergeometric distribution be approximated by the binomial?

**Answer:** When the population is large and the sample fraction \(n/N\) is small, so that the dependence due to no replacement is sufficiently weak for the required accuracy.

## Conclusion

Sampling with replacement keeps the population unchanged at every draw and creates independent trials if the random source is independent; the number of successes follows a binomial distribution. Sampling without replacement produces distinct elements and dependent draws; the number of successes follows a hypergeometric distribution. The two models share the same expectation \(np\) yet differ in variance by the finite population correction factor. Differences also appear in duplicate probability, number of distinct elements, and the coupon collector problem. In algorithms, choose the right model for the goal, use Fisher-Yates or reservoir sampling when distinct samples are needed, account for duplicate-checking cost, and use the binomial approximation only when the large-population, small-sample condition is met.
