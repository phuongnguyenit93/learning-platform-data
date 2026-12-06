# Weighted sums such as i * 2^i or i / 2^i

In algorithm analysis, the cost of each group of operations often varies with the index. A level in a recursion tree may have 2ⁱ nodes, each requiring i operations; the total cost of that level is i·2ⁱ. In a probabilistic model, an event at level i may have probability 1/2ⁱ and cost i if it occurs; the expected contribution of that level is i/2ⁱ. The two expressions look quite similar yet behave completely differently: the sum of i·2ⁱ grows very rapidly, whereas the sum of i/2ⁱ converges to a constant.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we use asymptotic notation, recurrence relations, amortized analysis, and probability to evaluate the time, memory, and resources of algorithms. Weighted sums are the tool that connects the costs at individual steps, levels, or cases into the overall total cost. Understanding how to compute and bound these sums helps us analyze recursion trees, size-reduction algorithms, expected running time, and sequences of operations.

After this lesson, you will be able to:

- Recognize weighted sums and explain the meaning of the factor i in each term.
- Compute finite sums of the form sum of i·rⁱ and handle the cases r = 1, r > 1, and 0 < r < 1 separately.
- Derive specific formulas for the sums of i·2ⁱ and i/2ⁱ.
- Distinguish finite sums from convergent infinite series.
- Use weighted sums to analyze level-by-level costs of recursion trees and expected running time.
- Estimate the asymptotic order using the last term, geometric series, or summation formulas.
- Avoid confusing total cost, maximum cost at a single level, and expected value.

## 1. Weighted sums in algorithm analysis

A weighted sum typically has the form:

    S = Σ (weight of level i) × (cost at level i)

The index i may represent a loop iteration number, recursion depth, number of trials, number of size-reduction steps, or a probabilistic state. The weight indicates how many operations belong to that level, with what probability that level occurs, or how much cost each operation contributes.

For example, if at level i there are 2ⁱ nodes and each node requires i operations, the total cost of level i is:

    C_i = i · 2ⁱ

If there are n + 1 levels from 0 to n, the total cost is:

    C(n) = Σ(i = 0..n) i · 2ⁱ

Conversely, if level i occurs with probability 1/2ⁱ and when it occurs the cost is i, the contribution to the expected time is:

    E_i = i · (1/2ⁱ)

The total expectation over the levels is:

    E = Σ(i = 1..∞) i / 2ⁱ

We will see that the first sum has order Θ(n·2ⁿ), whereas the second sum equals 2. The fact that terms contain the same index i does not mean the two sums have the same trend; whether the exponential factor is in the numerator or the denominator determines the growth.

### 1.1. Correctly identifying the meaning of the index

Before computing a sum, determine:

- Whether i starts from 0 or 1.
- Whether the last level is n or n - 1.
- Whether the term i = 0 contributes 0 or has a separate initialization cost.
- Whether each term represents the number of operations, the cost of a group, a probability, or the product of probability and cost.
- Whether the sum is finite with respect to the input size or infinite in a theoretical model.

Differences in summation bounds can change the exact formula. For asymptotic analysis, adding or removing a boundary term usually does not change the order if the remaining terms are of comparable scale; however, summation bounds should not be ignored when a concrete formula is needed or when the first/last term has a special meaning.

### 1.2. Geometric sums as the foundation

Weighted sums are often derived from the geometric sum:

    G_n(r) = 1 + r + r² + ... + rⁿ

For r different from 1:

    G_n(r) = (1 - r⁽ⁿ⁺¹⁾) / (1 - r)

If r = 1 then:

    G_n(1) = n + 1

Three cases to remember:

- If r > 1, the terms grow exponentially and the sum has the same order as the last term.
- If r = 1, all terms are equal so the sum is n + 1.
- If 0 < r < 1, the terms decrease exponentially and the finite sum is bounded by the reduced infinite sum.

The weighted sum i·rⁱ appears when each geometric term is additionally multiplied by the index i. We can derive its formula from G_n(r).

## 2. Deriving the formula for the sum of i·rⁱ

Let:

    W_n(r) = Σ(i = 0..n) i · rⁱ

One way to derive this is to take the derivative of the finite geometric sum and multiply by r. Since:

    G_n(r) = Σ(i = 0..n) rⁱ

we have:

    G'_n(r) = Σ(i = 1..n) i · r⁽ⁱ⁻¹⁾

Multiplying both sides by r:

    r · G'_n(r) = Σ(i = 0..n) i · rⁱ = W_n(r)

The i = 0 term equals 0, so starting the sum at 0 does not change the result.

For r different from 1, using the geometric sum formula:

    G_n(r) = (1 - r⁽ⁿ⁺¹⁾) / (1 - r)

Differentiating and simplifying yields:

    W_n(r) = [r - (n + 1)r⁽ⁿ⁺¹⁾ + n r⁽ⁿ⁺²⁾] / (1 - r)²

This formula applies to the sum from i = 0 to n. It is also the sum from i = 1 to n because the i = 0 term is 0.

### 2.1. The case r = 1

We cannot substitute r = 1 directly into the formula above because the denominator is 0. We compute it separately:

    W_n(1) = Σ(i = 0..n) i
           = 0 + 1 + 2 + ... + n
           = n(n + 1) / 2

Therefore:

    W_n(1) = Θ(n²)

This is the sum of consecutive indices, which commonly appears when the i-th loop iteration performs i operations.

### 2.2. The case r = 2: sum of i·2ⁱ

Substituting r = 2 into the general formula:

    W_n(2) = [2 - (n + 1)2⁽ⁿ⁺¹⁾ + n2⁽ⁿ⁺²⁾] / (1 - 2)²

Since the denominator is 1 and n2⁽ⁿ⁺²⁾ = 2n2⁽ⁿ⁺¹⁾, we simplify:

    W_n(2) = 2 + (n - 1)2⁽ⁿ⁺¹⁾

Thus:

    Σ(i = 1..n) i·2ⁱ = 2 + (n - 1)2⁽ⁿ⁺¹⁾

Checking with a few small values:

| n | Direct sum | Formula |
|---:|---:|---:|
| 1 | 2 | 2 |
| 2 | 2 + 8 = 10 | 10 |
| 3 | 2 + 8 + 24 = 34 | 34 |
| 4 | 2 + 8 + 24 + 64 = 98 | 98 |

### 2.3. Asymptotic order of the sum of i·2ⁱ

From the formula:

    W_n(2) = 2 + (n - 1)2⁽ⁿ⁺¹⁾

For sufficiently large n, the dominant term is (n - 1)2⁽ⁿ⁺¹⁾. Since n - 1 has the same order as n and 2⁽ⁿ⁺¹⁾ = 2·2ⁿ, we have:

    W_n(2) = Θ(n·2ⁿ)

We can understand this result without the exact formula:

- **Lower bound:** the sum contains the last term n·2ⁿ, so W_n(2) ≥ n·2ⁿ.
- **Upper bound:** for all i ≤ n, i ≤ n. Therefore:

      W_n(2) ≤ n Σ(i = 0..n) 2ⁱ
              < n · 2⁽ⁿ⁺¹⁾

The two bounds differ only by a constant factor, so the sum is Θ(n·2ⁿ).

This illustrates a general principle: when terms grow exponentially, the sum usually has the same order as the last term. The factor i makes the sum larger than a plain geometric sum by a factor on the order of n.

## 3. The sum of i/2ⁱ and weighted geometric series

Consider the finite sum:

    H_n = Σ(i = 1..n) i / 2ⁱ

This is the r = 1/2 case of the formula W_n(r). Substituting r = 1/2:

    W_n(1/2)
      = [1/2 - (n + 1)/2⁽ⁿ⁺¹⁾ + n/2⁽ⁿ⁺²⁾] / (1/2)²

Simplifying:

    H_n = 2 - (n + 2)/2ⁿ

Therefore:

    Σ(i = 1..n) i/2ⁱ = 2 - (n + 2)/2ⁿ

Checking with small n:

| n | Direct sum | Formula |
|---:|---:|---:|
| 1 | 1/2 | 1/2 |
| 2 | 1/2 + 2/4 = 1 | 1 |
| 3 | 1 + 3/8 = 1.375 | 1.375 |
| 4 | 1.375 + 4/16 = 1.625 | 1.625 |

### 3.1. The infinite sum equals 2

Since 0 < 1/2 < 1, the terms of the series decrease exponentially. We have:

    H_n = 2 - (n + 2)/2ⁿ

As n approaches infinity, (n + 2)/2ⁿ approaches 0. Therefore:

    Σ(i = 1..∞) i/2ⁱ = 2

This series converges: the sum of the terms, even with infinitely many elements, approaches a finite value.

This result can also be derived using the infinite geometric sum. For 0 < r < 1:

    1 + r + r² + ... = 1/(1 - r)

Differentiating with respect to r and multiplying by r:

    r + 2r² + 3r³ + ... = r/(1 - r)²

Substituting r = 1/2:

    (1/2) / (1/2)² = 2

### 3.2. The remaining tail

From the finite and infinite sum formulas:

    H_n = 2 - (n + 2)/2ⁿ

so the tail from n + 1 onward is:

    Σ(i = n+1..∞) i/2ⁱ = (n + 2)/2ⁿ

The tail decreases rapidly toward 0. This is useful when we want to know the error if we keep only the first n terms of an expected-value series or a cost model.

For example, with n = 10:

    H_10 = 2 - 12/1024
         = 2 - 0.01171875
         = 1.98828125

Just the first 10 terms already give a sum quite close to 2.

### 3.3. Why is the sum of i/2ⁱ bounded?

The term i/2ⁱ decreases exponentially after a few steps. We can compare:

    i/2ⁱ ≤ 2/2⁽ⁱ/2⁾

for sufficiently large i, or use the finite sum formula directly. The simplest way is to observe that:

    H_n = 2 - (n + 2)/2ⁿ < 2

and H_n is non-negative. Thus, every partial sum is bounded above by 2 and increases as positive terms are added. The infinite sum converges.

Having terms approach 0 does not automatically mean the series converges. For example, the harmonic series 1 + 1/2 + 1/3 + ... has terms approaching 0, yet the sum still diverges. Here, the deciding factor is a sufficiently fast exponential decay rate.

## 4. Comparing three forms of weighted sums

Three commonly encountered cases:

| Sum | Formula or order | Behavior |
|---|---|---|
| Σ(i = 1..n) i | n(n + 1)/2 = Θ(n²) | Polynomial growth |
| Σ(i = 1..n) i·2ⁱ | 2 + (n - 1)2⁽ⁿ⁺¹⁾ = Θ(n·2ⁿ) | Exponential growth, with an extra factor n |
| Σ(i = 1..n) i/2ⁱ | 2 - (n + 2)/2ⁿ = Θ(1) | Increases toward the limit 2 |

The factor i increases the weight with the index, while the base determines the trend of the terms:

- With a base greater than 1, terms grow exponentially and the last term dominates the sum.
- With a base equal to 1, the sum becomes the sum of indices and has quadratic order.
- With a base between 0 and 1, terms decrease rapidly enough for the infinite sum to converge.

### 4.1. Sum of i·rⁱ with r > 1

For a constant r greater than 1:

    Σ(i = 1..n) i·rⁱ = Θ(n·rⁿ)

Reason:

- The last term is n·rⁿ, giving a lower bound.
- Every index i does not exceed n, so the sum does not exceed n times the geometric sum.
- The geometric sum from 0 to n has order Θ(rⁿ) when r is a fixed constant greater than 1.

Therefore, the sum has order Θ(n·rⁿ).

### 4.2. Sum of i·rⁱ with 0 < r < 1

For a fixed r in the interval between 0 and 1:

    Σ(i = 1..∞) i·rⁱ = r/(1-r)²

The finite sum is bounded above by that constant. As n grows, the finite sum approaches a positive limit, so:

    Σ(i = 1..n) i·rⁱ = Θ(1)

This is an asymptotic conclusion with respect to n. It does not mean every term is a constant; individual terms approach 0 while the cumulative sum approaches a constant.

### 4.3. If the weight is i² or another polynomial

In some problems, the cost per level is i² instead of i. Then we encounter:

    Σ(i = 1..n) i²·rⁱ

If r > 1 is fixed, the last term still dominates and the sum has order Θ(n²·rⁿ). If 0 < r < 1, the infinite series still converges because a polynomial factor grows slower than exponential decay.

General principle: multiplying a geometric term by a polynomial in i changes the polynomial factor, but the exponential base still determines whether the series converges or grows.

## 5. Application 1: Total level-by-level cost of a recursion tree

A recursion tree can have many nodes at different levels. The total cost depends not only on the depth, but also on the number of nodes and the processing cost per node.

Suppose at level i:

- There are 2ⁱ nodes.
- Each node requires i operations to process.
- The tree has levels from 1 to n.

Cost of level i:

    C_i = i·2ⁱ

Total cost:

    C(n) = Σ(i = 1..n) i·2ⁱ
         = Θ(n·2ⁿ)

If we only count the number of nodes, we get the sum 2 + 4 + ... + 2ⁿ = Θ(2ⁿ). Because each node at level i also takes i operations, the total cost is larger by a factor of n.

### 5.1. When each level only takes i operations in total

Suppose level i has a total cost of i, rather than each node having cost i. Then:

    C(n) = Σ(i = 1..n) i
         = n(n + 1)/2
         = Θ(n²)

Two descriptions that are easy to confuse:

- There are 2ⁱ nodes, each taking i: level total is i·2ⁱ.
- The entire level i takes i: level total is i.

We must determine whether the cost is per node or for the entire level before setting up the sum.

### 5.2. When the cost per level decreases with depth

Suppose the total cost at level i is i/2ⁱ. The total across n levels is:

    C(n) = Σ(i = 1..n) i/2ⁱ < 2

Therefore C(n) = O(1) in this abstract model. If there is also a fixed initialization or finalization cost, the total is still Θ(1).

This result commonly arises when analyzing a sequence of levels where probability or work ratio decreases exponentially.

## 6. Application 2: Expected time

In probabilistic analysis, if event i occurs with probability p_i and the cost when that event occurs is c_i, its contribution to the expectation is:

    p_i · c_i

Total expected time:

    E[C] = Σ p_i · c_i

A weighted sum is the way discrete expectation is computed. Probabilities must be non-negative and the sum of probabilities over all cases must equal 1.

### 6.1. Geometric distribution example

Suppose an independent trial process has success probability 1/2 on each trial. Let X be the number of trials until the first success. Then:

    P(X = i) = (1/2)ⁱ, for i = 1, 2, 3, ...

We verify the sum of probabilities:

    Σ(i = 1..∞) (1/2)ⁱ = 1

Expected number of trials:

    E[X] = Σ(i = 1..∞) i · P(X = i)
         = Σ(i = 1..∞) i/2ⁱ
         = 2

Therefore, even though the process may require many trials in some individual runs, the average number of trials is 2.

### 6.2. Expectation of a cost that varies with the number of trials

Suppose the cost of stopping at the i-th trial is i units. With the distribution above:

    E[C] = Σ(i = 1..∞) i · (1/2)ⁱ = 2

If the cost is i², we need the sum:

    Σ(i = 1..∞) i²/2ⁱ

This sum also converges because the factor 1/2ⁱ decays exponentially faster than the polynomial i² grows. The exact result is 6. It is not necessary to memorize every formula; what matters is recognizing that the expected sum is finite and knowing how to derive or bound it.

### 6.3. Do not omit probabilities arbitrarily

A sum like Σ i/2ⁱ is an expectation only if 1/2ⁱ is genuinely the probability of case i and the distribution is normalized. If the weights do not sum to 1, the sum may be a weighted cost sum, but it is not necessarily an expectation.

When analyzing randomized algorithms, state the probabilistic model clearly: from what distribution the input is drawn, what random choices the algorithm makes, and how the probability of each case is computed.

## 7. Application 3: Cost when size decreases exponentially

An algorithm may process a problem of size n, then continue processing the remaining part whose size is halved:

    n, n/2, n/4, n/8, ...

If the cost at level i is proportional to the remaining size, the total cost has the form:

    n + n/2 + n/4 + ... < 2n

Therefore the sum is O(n).

If the cost at level i is proportional to i times the reduced size portion, we may encounter a sum of the form:

    Σ(i = 1..k) i · n/2ⁱ

Since the infinite sum Σ i/2ⁱ equals 2, we have:

    Σ(i = 1..k) i · n/2ⁱ ≤ 2n

Thus the total cost is O(n).

This is another example of a weighted sum: the term i represents a cost that grows with the level number, while n/2ⁱ represents the remaining data shrinking exponentially.

Distinguish this expression from Σ i/2ⁱ. Here there is an additional factor n, so the sum has order Θ(n), not Θ(1).

## 8. Techniques for estimating sums without exact formulas

In asymptotic analysis, we often only need the order of growth. Several techniques are useful.

### 8.1. Bounding by the last term

If positive terms grow exponentially, the sum is usually no greater than a constant times the last term.

For example:

    S_n = Σ(i = 1..n) i·2ⁱ

We have:

    n·2ⁿ ≤ S_n ≤ n(2⁽ⁿ⁺¹⁾ - 1)

It follows that:

    S_n = Θ(n·2ⁿ)

This technique is faster than expanding the exact formula when only the asymptotic order is needed.

### 8.2. Comparing with a geometric sum

For 0 < r < 1:

    Σ(i = 1..n) i·rⁱ ≤ Σ(i = 1..∞) i·rⁱ
                       = r/(1-r)²

The right-hand side is a constant when r is fixed. Therefore the finite sum is O(1). If r is a fixed positive constant and at least the first term is positive, the sum also has a positive lower bound, so it is Θ(1).

### 8.3. Splitting the summation domain into intervals

Sometimes terms do not increase or decrease monotonically over the entire domain. We can split the sum into intervals:

    S = Σ(i = 1..m) a_i + Σ(i = m+1..n) a_i

and then apply an appropriate bound to each interval. This approach is useful for sums whose terms peak in the middle, or when the cost switches between two regimes.

### 8.4. Comparing the ratio of consecutive terms

For positive a_i, consider:

    a_(i+1) / a_i

If the ratio is greater than a constant greater than 1 from some point onward, the terms grow exponentially and the sum is dominated by the final terms.

If the ratio is less than a constant less than 1 from some point onward, the tail of the sum is bounded by a convergent geometric series.

Example with a_i = i/2ⁱ:

    a_(i+1) / a_i = (i + 1)/(2i)

The ratio approaches 1/2 as i increases, so from some point onward it is smaller than a constant less than 1. Therefore the series converges.

With a_i = i·2ⁱ:

    a_(i+1) / a_i = 2(i + 1)/i

The ratio is greater than 2 and approaches 2, so the terms grow exponentially. The sum has the same order as the last term, accounting for the factor i.

## 9. Common mistakes

**Confusing the position of the base.** i·2ⁱ grows rapidly, whereas i/2ⁱ decreases after the first few terms. Read carefully whether the base is in the numerator or denominator.

**Ignoring the starting index.** A sum starting from i = 0 has a zero first term, whereas a probability sum starting from i = 1 has a different meaning. Write the summation bounds clearly.

**Using the r ≠ 1 formula when r = 1.** The formula has denominator (1 - r)² and therefore does not apply directly for r = 1. When r = 1, evaluate the sum separately as n(n + 1)/2.

**Confusing finite sums with infinite sums.** Σ(i = 1..n) i/2ⁱ is less than 2; it only equals 2 in the limit as n approaches infinity.

**Assuming that terms approaching 0 implies convergence.** That condition is not sufficient. One must examine the rate of decay or apply an appropriate convergence test.

**Confusing cost per node with cost per level.** If there are 2ⁱ nodes and each node costs i, the level cost is i·2ⁱ. If the total cost of the entire level is i, do not multiply by 2ⁱ.

**Calling a sum an expectation without a probability distribution.** Weights must be valid probabilities and the sum of probabilities must equal 1.

**Ignoring the cost of generating the terms.** A model may assign each level a cost i, but if computing i requires processing large data, that cost must also be counted.

## 10. Procedure for analyzing weighted sums

When encountering a sum in an algorithm analysis problem, follow this procedure:

1. **Identify the meaning of a term.** Is it an operation count, node count, cost per node, probability, or product of probability and cost?
2. **Identify the index and summation bounds.** Where does the index start, where does it end, and does it depend on input size?
3. **Reduce to a familiar form.** Check if the sum can be written as Σ i·rⁱ, Σ rⁱ, Σ i, or a polynomial-times-geometric sum.
4. **Separate cases by the base.** Check whether r is greater than 1, equal to 1, or between 0 and 1.
5. **Choose a formula or bound.** Use the exact formula when needed; use the last term or geometric sum when only the asymptotic order is required.
6. **Check convergence if the sum is infinite.** Do not deduce convergence merely from terms approaching 0.
7. **Express the result in terms of the input-size variable.** For example, if n is the recursion tree depth and the leaf count is 2ⁿ, express the sum in terms of n.
8. **Interpret the meaning.** State what the result says about the algorithm's running time, memory, or expectation.

## 11. Self-check exercises

### Exercise 1: Computing an increasing weighted sum

Compute the sum:

    S_n = Σ(i = 1..n) i·2ⁱ

and state its asymptotic order.

**Reference answer:**

    S_n = 2 + (n - 1)2⁽ⁿ⁺¹⁾
        = Θ(n·2ⁿ)

### Exercise 2: Computing a decreasing weighted sum

Compute the finite sum:

    H_n = Σ(i = 1..n) i/2ⁱ

and find the limit as n approaches infinity.

**Reference answer:**

    H_n = 2 - (n + 2)/2ⁿ

Since (n + 2)/2ⁿ approaches 0, the limit equals 2.

### Exercise 3: Analyzing a recursion tree

At level i of a tree, there are 2ⁱ nodes and each node performs i operations. The tree has levels from 1 to n. Write the total cost sum and state the asymptotic order.

**Reference answer:**

    C(n) = Σ(i = 1..n) i·2ⁱ
         = Θ(n·2ⁿ)

### Exercise 4: Computing expected time

A process has probability 1/2ⁱ of stopping on the i-th trial. If the cost when stopping is i, compute the expected cost.

**Reference answer:**

    E[C] = Σ(i = 1..∞) i/2ⁱ = 2

The sum of probabilities Σ(i = 1..∞) 1/2ⁱ equals 1, so this is a valid distribution.

### Exercise 5: Distinguishing two ways of computing level cost

A level has 2ⁱ nodes. In Case A, each node takes i operations. In Case B, the total cost of the entire level is i operations. Write both sums over n levels.

**Reference answer:**

- Case A: Σ(i = 1..n) i·2ⁱ = Θ(n·2ⁿ).
- Case B: Σ(i = 1..n) i = Θ(n²).

### Exercise 6: Identifying convergent series

Explain why the sum Σ(i = 1..∞) i/2ⁱ converges, whereas the sum Σ(i = 1..∞) i·2ⁱ does not converge to a finite value.

**Reference answer:** In the first sum, the denominator grows exponentially and the terms decrease fast enough; the infinite sum formula yields the value 2. In the second sum, the terms grow exponentially, so the terms do not approach 0 and the sum diverges.

## 12. Key takeaways

Weighted sums combine the index with the count, cost, or probability of each level. For the sum of i·2ⁱ, the terms grow exponentially and the finite sum has order Θ(n·2ⁿ). For the sum of i/2ⁱ, the terms decrease rapidly enough for the infinite series to converge, and the sum equals 2.

When analyzing algorithms, identify the meaning of each term before applying a formula. If the sum describes a recursion tree, distinguish cost per node from cost for the entire level. If the sum describes expected running time, verify that the weights form a valid probability distribution. Finally, choose either the exact formula or the asymptotic bound suited to the question being answered.
