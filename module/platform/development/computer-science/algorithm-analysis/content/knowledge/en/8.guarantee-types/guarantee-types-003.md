# Average-case requires a specific input distribution

When analyzing an algorithm, we often want to know how fast it runs on the inputs the program will encounter in practice. The worst-case bound gives the maximum possible cost; the best-case bound gives the most favorable case. However, these two bounds do not describe the typical cost if some inputs appear much more frequently than others.

**Average-case analysis** computes the expected cost of an algorithm according to a probability distribution over inputs of the same size. Therefore, saying “the average time is \(O(n)\)” is not enough without stating which distribution the inputs are drawn from. A uniform distribution over all valid inputs, a distribution over the position of the searched element, and a distribution collected from a real system can lead to different results.

This lesson belongs to the **Types of Guarantees** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. In this lesson, the focus is on specifying the input distribution, constructing a random variable representing cost, and computing expectation on a sound basis.

## Learning Objectives

After the lesson, you can:

- Distinguish best case, worst case, and average case.
- Explain why average-case analysis must state the input distribution explicitly.
- Write average cost as an expectation under a distribution \(D_n\).
- Compute the average cost of linear search under different assumptions.
- Distinguish expectation over inputs from expectation due to a randomized algorithm.
- Evaluate the limitations of expectation and how to verify the model using empirical data.

## 1. Three Views of an Algorithm's Cost

Let \(A\) be an algorithm and \(x\) be a valid input. Denote \(T_A(x)\) as the time cost of the algorithm on that specific input, under a chosen model of computation.

For inputs of size \(n\), we commonly consider:

- **Best case:** the minimum cost among inputs of size \(n\).
- **Worst case:** the maximum cost among inputs of size \(n\).
- **Average case:** the expected cost when the input is chosen according to a specified probability distribution.

If \(\mathcal I_n\) is the set of valid inputs of size \(n\), then:

\[
T_{\mathrm{best}}(n)=\min_{x\in\mathcal I_n}T_A(x)
\]

\[
T_{\mathrm{worst}}(n)=\max_{x\in\mathcal I_n}T_A(x)
\]

The two expressions above depend only on the input set and the cost of the algorithm. To define the average case, we additionally need a probability distribution on \(\mathcal I_n\).

## 2. What Is an Input Distribution?

An input distribution describes the occurrence probability of each input or each group of inputs. Denote \(D_n\) as the distribution over valid inputs of size \(n\).

For a discrete input set, set:

\[
P_{D_n}(x)=\Pr[X=x]
\]

where \(X\) is the random variable representing the input drawn according to distribution \(D_n\). The probabilities must be non-negative and sum to 1 over all valid inputs:

\[
\sum_{x\in\mathcal I_n}P_{D_n}(x)=1
\]

The average-case cost of algorithm \(A\) under distribution \(D_n\) is:

\[
\boxed{
T_{\mathrm{avg}}(n;D_n)
=\mathbb E_{X\sim D_n}[T_A(X)]
=\sum_{x\in\mathcal I_n}P_{D_n}(x)T_A(x)
}
\]

Each input contributes its cost multiplied by its probability of occurrence. Common inputs carry larger weight; rare inputs carry smaller weight.

In asymptotic analysis, we usually consider a family of distributions \(\{D_n\}\), meaning each size \(n\) has a corresponding distribution. A conclusion such as \(T_{\mathrm{avg}}(n;D_n)\in O(f(n))\) must be understood as a bound under the stated family of distributions.

### Uniform Distribution Is Only One Choice

If every input in \(\mathcal I_n\) has equal probability, we have the uniform distribution:

\[
P_{D_n}(x)=\frac{1}{|\mathcal I_n|}
\]

Then:

\[
T_{\mathrm{avg}}(n;D_n)
=\frac{1}{|\mathcal I_n|}
\sum_{x\in\mathcal I_n}T_A(x)
\]

However, “every input has equal probability” is not a natural assumption for every application. For example, character strings may not appear uniformly; real-world graphs may skew toward sparse graphs; certain positions in an array may be queried much more often than others.

It is necessary to specify which set the distribution is uniform over. A uniform distribution over all strings of length \(n\), all permutations of \(n\) elements, all arrays with values in a finite domain, or all graphs with \(n\) vertices are different models.

## 3. Complete Example: Linear Search

Given an array \(A\) of \(n\) distinct elements and a target value \(x\). The algorithm checks elements sequentially from the start of the array:

~~~text
LINEAR-SEARCH(A, x):
    for i = 1 to n:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

Let \(C\) be the number of comparisons between array elements and \(x\).

- If \(x\) is at position \(i\), the algorithm performs \(i\) comparisons.
- If \(x\) is not in the array, the algorithm performs \(n\) comparisons.

Therefore, the best case is 1 comparison and the worst case is \(n\) comparisons.

### Case A: Guaranteed to Be Found and Positions Equally Likely

Suppose \(x\) definitely appears exactly once and each position from 1 to \(n\) has equal probability:

\[
\Pr[X\text{ is at position }i]=\frac1n
\]

The expected number of comparisons is:

\[
\begin{aligned}
\mathbb E[C]
&=\sum_{i=1}^{n}i\cdot\frac1n\\
&=\frac1n\sum_{i=1}^{n}i\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\frac{n+1}{2}
\end{aligned}
\]

Therefore:

\[
\mathbb E[C]\in\Theta(n)
\]

In this model, linear search has an average number of comparisons of about half the number of elements. However, the result is still linear in \(n\), the same order as the worst case.

### Case B: Probability of Not Finding Is Significant

Suppose the probability of finding \(x\) is \(p\). If found, the occurrence position is uniformly distributed across the \(n\) positions. If not found, the algorithm must check all \(n\) elements.

Then:

\[
\mathbb E[C]
=p\frac{n+1}{2}+(1-p)n
\]

If \(p\) is a constant independent of \(n\), the expectation still belongs to \(\Theta(n)\). If \(p\) varies with \(n\), the full expression must be kept for analysis.

For example, if \(p=0.8\), most queries find the value, yet the 20% of queries that do not find it still require scanning the entire array. This group of inputs cannot be ignored when computing expectation.

### Case C: Positions Have Different Probabilities

Let \(p_i\) be the probability that the value appears at position \(i\), and \(p_0\) be the probability that the value does not appear. Then:

\[
p_0+\sum_{i=1}^{n}p_i=1
\]

The expected number of comparisons is:

\[
\boxed{
\mathbb E[C]=np_0+\sum_{i=1}^{n}i\,p_i
}
\]

If positions near the front of the array have high probability, the expectation can be considerably smaller than in the uniform-position case. If probability concentrates at the end of the array or in the not-found case, the average cost can be close to \(n\).

The three results above do not contradict each other. They use three different input distributions.

## 4. Computing Expectation by Input Groups

In practice, the input set can be very large, making it hard to enumerate every single case. We can partition inputs into groups \(G_1,G_2,\ldots,G_m\).

Let \(p_j=\Pr[X\in G_j]\) and:

\[
\mu_j=\mathbb E[T_A(X)\mid X\in G_j]
\]

By the law of total expectation:

\[
\boxed{
\mathbb E[T_A(X)]
=\sum_{j=1}^{m}p_j\mu_j
}
\]

This allows computing expectation by:

1. Identifying input groups with similar cost behavior.
2. Computing the probability of each group.
3. Computing the conditional average cost within each group.
4. Multiplying probabilities by conditional costs and summing them up.

For example, a request-processing service has three types of inputs:

| Request group | Probability | Conditional average cost |
| --- | ---: | ---: |
| Cache hit query | \(0.7\) | \(2\) units |
| Cache miss query, data in RAM | \(0.25\) | \(12\) units |
| Query needing external data read | \(0.05\) | \(100\) units |

The average cost under the unit model above is:

\[
0.7\cdot2+0.25\cdot12+0.05\cdot100=10.4
\]

The rarest group accounts for only 5% yet contributes \(5\) units to the expectation, nearly half of the total average cost. This is why both the probability and the cost of each group must be considered, rather than looking only at the most frequent group.

## 5. Distinguishing Input Expectation from Randomized Algorithm Expectation

Two different kinds of randomness can appear in algorithm analysis.

### Deterministic Algorithm on Random Input

For a deterministic algorithm, a fixed input always produces the same execution trace. The cost is a function \(T_A(x)\). The average case takes expectation over inputs:

\[
\mathbb E_{X\sim D_n}[T_A(X)]
\]

The source of randomness lies in the input model.

### Randomized Algorithm on Fixed Input

For a randomized algorithm, the same input can produce different execution traces because the algorithm uses random bits. Let \(R\) denote the random choices:

\[
T_A(x,R)
\]

The expectation over the algorithm's internal randomness on a fixed input \(x\) is:

\[
\mathbb E_R[T_A(x,R)]
\]

The source of randomness lies in the algorithm.

### When Both Input and Algorithm Are Random

If input \(X\) is drawn according to distribution \(D_n\), and at the same time the algorithm uses randomness \(R\), we have:

\[
\mathbb E_{X\sim D_n,R}[T_A(X,R)]
\]

It must be stated clearly which factor the expectation is taken over. One should not call every expectation result “input average”, because the algorithm itself may be the source of randomness.

## 6. Example: Quicksort and Distribution Assumptions

Quicksort chooses a pivot element, partitions elements smaller and larger than the pivot, and recursively sorts the two parts.

If the pivot always falls on the smallest or largest element, the subproblem sizes are heavily unbalanced. The time recurrence has the form:

\[
T(n)=T(n-1)+\Theta(n)
\]

Which yields the worst-case time:

\[
T_{\mathrm{worst}}(n)\in\Theta(n^2)
\]

However, if the pivot is chosen uniformly at random in each call, then for distinct keys, the expected time on a fixed input is:

\[
\mathbb E_R[T(n)]\in\Theta(n\log n)
\]

This result is an expectation over the algorithm's random choices. It does not require the initial input to be drawn randomly.

Another way of analyzing is to consider deterministic quicksort choosing the first element as pivot, but assume the input order is a uniformly random permutation. Then the expectation is taken over the input permutation distribution and also gives \(O(n\log n)\) in the standard model.

The two statements have the same growth form but rely on different sources of randomness. When implementing or proving, the exact assumptions must be stated so the reader understands what guarantee is held.

## 7. Example: Lookup in a Hash Table

A hash table maps keys into storage slots using a hash function. If multiple keys fall into the same slot, the system must handle collisions.

With chaining, each slot holds a list of keys having the same hash value. Let:

- \(m\) be the number of stored keys.
- \(B\) be the number of hash buckets.
- \(\alpha=m/B\) be the load factor.

Under the simple uniform hashing model, each key is assumed equally likely to fall into every bucket and independent under the model's assumption. The expected collision list length scales with \(\alpha\). When \(\alpha\) is kept below a constant, the expected cost of a lookup operation is \(O(1)\).

This conclusion depends on assumptions about the hash function and load factor. If the hash function distributes keys very unevenly, many keys may concentrate into the same bucket and worst-case lookup time can be \(O(m)\).

Therefore, the statement “hash table lookup is \(O(1)\)” must be understood as an expected or average guarantee under specific assumptions, not a promise that every lookup takes constant time.

## 8. The Input Distribution Must Fit the Problem

Choosing the distribution is the step that determines the analysis outcome. A distribution model can be constructed in several ways:

- **Mathematical uniform distribution:** every element of a defined input set has the same probability.
- **Application-domain distribution:** models how users, devices, or systems generate data.
- **Empirical distribution:** estimates probabilities from logs or collected datasets.
- **Conditional distribution:** considers a specific subset such as successful queries, connected graphs, or arrays with many duplicate elements.

When describing a distribution, one must state:

1. The input set or sample space.
2. How input size is held fixed.
3. The probability of each input or the data-generation rule.
4. Assumptions about independence, uniformity, or correlation.
5. Whether the distribution changes with \(n\) or over time.

A random dataset generated from a pseudorandom number generator does not automatically represent real-world data. If an application often encounters structured data, skewed data, or repeated cases, a uniform distribution can mispredict the cost.

### Empirical Distributions and the Risk of Sample Bias

System logs can help estimate cache hit rates, query positions, request sizes, or operation frequencies. However, logs reflect only the observed time window and user group. If load changes seasonally, the product changes, or data experiences drift, the old distribution may no longer fit.

When using empirical data, one should:

- Collect samples broadly enough across time and user groups.
- Retain rare cases that have high cost.
- Check for missing data, logging errors, and sampling bias.
- Update the model when the workload changes.
- Clearly report the dataset and time period used for estimation.

## 9. Expectation Is Not a Guarantee for Individual Runs

Expectation is an aggregate quantity. If:

\[
\mathbb E[T]=100
\]

that does not mean every run takes 100 time units. Most runs might be very fast while a few runs are very slow, or times might cluster around 100.

To better understand the cost distribution, one can examine:

- **Variance:** measures the spread around the expectation.
- **Standard deviation:** the square root of variance.
- **p95 or p99 percentiles:** the threshold that 95% or 99% of runs do not exceed.
- **Exceedance probability:** \(\Pr[T>t]\) for a limit \(t\) of interest.

For example, a service with low average latency but very high p99 can still cause a poor experience for a group of requests. For interactive systems, tail latency is often important alongside expectation.

An expected bound also does not replace a worst-case bound. If the application has safety requirements or hard deadlines, worst-case analysis or an appropriate probabilistic guarantee must also be carried out.

## 10. Workflow for Conducting Average-Case Analysis

When average cost needs to be computed, one can follow this workflow:

1. **Identify the problem and size:** state valid inputs, the size variable, and the resource being measured.
2. **Write the per-input cost:** determine \(T_A(x)\) or a cost random variable.
3. **Choose the distribution:** describe \(D_n\) and explain why it fits the application or theoretical assumption.
4. **Determine the sample space:** list inputs or partition into behavioral groups.
5. **Compute probabilities:** find the probability of each input or each group.
6. **Compute conditional costs:** determine the average cost within each group.
7. **Take the expectation:** use the weighted sum \(\sum p_j\mu_j\) or sum over individual inputs.
8. **Simplify asymptotically:** determine the growth rate in \(n\), keeping other parameters if they affect it.
9. **Compare with other bounds:** place the result alongside best-case, worst-case, or probabilistic bounds when needed.
10. **Validate assumptions:** use benchmarks or workload data to assess whether the distribution is representative.

## 11. Common Pitfalls

- **Saying “average” without stating a distribution:** without \(D_n\), the result is not fully defined.
- **Assuming inputs are equally likely by default:** uniformity must be a stated assumption, not something taken for granted.
- **Confusing input expectation with algorithmic expectation:** the source of randomness must be identified.
- **Counting only the common group:** a rare group with very large cost can still contribute substantially to the expectation.
- **Equating expectation with individual runs:** an expected value does not guarantee every run is near that value.
- **Ignoring the not-found case:** in search, unsuccessful queries usually must scan the entire array.
- **Comparing two algorithms under two different distributions:** for a fair comparison, use the same input model and same size definition.
- **Treating empirical logs as an invariant distribution:** workloads can change over time and user groups.
- **Using average-case instead of worst-case when hard limits exist:** low expectation does not rule out a very slow run.

## Conclusion

Average-case analysis does not merely take a few running times and divide by the number of measurements. It defines a probability distribution over inputs of size \(n\), assigns cost to each input, and computes the expectation weighted by that distribution:

\[
T_{\mathrm{avg}}(n;D_n)
=\mathbb E_{X\sim D_n}[T_A(X)]
\]

The linear search example shows that the same algorithm can have different expectation formulas when the found position, not-found probability, or frequency of each position changes. For randomized algorithms, one must distinguish randomness from inputs from internal randomness of the algorithm. A reliable analysis always states the distribution, assumptions, and resource; while also considering dispersion, the worst case, and empirical data when making deployment decisions.
