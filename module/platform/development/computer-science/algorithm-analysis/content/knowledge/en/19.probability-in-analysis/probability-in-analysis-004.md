# Indicator random variables and counting via sums of indicators

An indicator variable is a random variable that takes only two values: 1 when an event occurs and 0 when the event does not occur. Through this binary encoding, we can express the number of times a phenomenon occurs as a sum of indicator variables. Then, we compute the expectation of the sum by adding the probabilities of the individual events.

This technique is especially useful in the analysis of randomized algorithms. Instead of simulating the entire process or attempting to describe the distribution of a complex quantity directly, we decompose the quantity to be counted into small events, compute the probability for each event, and sum them up. The key point is that linearity of expectation does not require the indicator variables to be independent.

This lesson presents the definition, expectation formula, how to choose the set of events, examples on fixed points of a permutation, the number of used bins, hash collisions, and the number of comparisons of randomized Quicksort. The lesson also distinguishes expectation from variance, tail probabilities, and running-time bounds under different random models.

## 1. Learning objectives

After this lesson, you will be able to:

- Define the indicator variable of an event.
- Compute the expectation of an indicator variable from the event probability.
- Express the count of occurring events as a sum of indicator variables.
- Use linearity of expectation to compute the expectation of a count.
- Explain why an independence assumption is not needed when computing the expectation of a sum.
- Choose an appropriate counting unit for a probabilistic problem in algorithms.
- Compute the expected number of fixed points in a random permutation.
- Compute the expected number of bins with at least one item and the number of colliding pairs.
- Analyze the expected number of comparisons of randomized Quicksort.
- Distinguish expectation, variance, and the probability of rare events occurring.
- Identify clearly whether randomness comes from the input, the algorithm, or both.

## 2. What is an indicator variable?

Given a probability space and an event \(A\). The indicator variable of \(A\), denoted:

\[
I_A=\mathbf{1}[A],
\]

is defined by:

\[
I_A=
\begin{cases}
1 & \text{if event }A\text{ occurs},\\
0 & \text{if event }A\text{ does not occur.}
\end{cases}
\]

An indicator variable answers a simple question: did the event occur or not?

For example, flip a coin and let \(A\) be the event “heads appears”. Then:

- If the outcome is heads, \(I_A=1\).
- If the outcome is tails, \(I_A=0\).

If the coin is balanced:

\[
P(A)=\frac12.
\]

Because an indicator variable takes only values 0 or 1, its expectation equals the event probability:

\[
\begin{aligned}
E[I_A]
&=1\cdot P(A)+0\cdot P(\overline A)\\
&=P(A).
\end{aligned}
\]

Therefore:

\[
\boxed{E[I_A]=P(A).}
\]

This is the foundational formula of the sum-of-indicators technique.

### 2.1. Why does the expectation equal the probability?

The expectation of a discrete random variable is the sum of its possible values multiplied by their corresponding probabilities.

An indicator variable has only two values:

- Value 1 occurs with probability \(P(A)\).
- Value 0 occurs with probability \(1-P(A)\).

The value 0 contributes nothing to the expectation sum, leaving only \(P(A)\).

### 2.2. Example: counting the number of successes

Perform \(m\) trials. Let \(A_i\) be the event that the \(i\)-th trial succeeds. Set:

\[
I_i=\mathbf{1}[A_i].
\]

The number of successful trials is:

\[
X=\sum_{i=1}^{m}I_i.
\]

Each successful trial contributes exactly 1 to the sum; a failed trial contributes 0. Hence this equality holds for every experimental outcome, not just when taking expectation.

If the success probability of the \(i\)-th trial is \(p_i\), we have:

\[
E[X]=\sum_{i=1}^{m}E[I_i]
=\sum_{i=1}^{m}p_i.
\]

The trials do not need to have the same success probability.

## 3. Counting via sums of indicator variables

Suppose we need to count the number of events in a finite collection:

\[
A_1,A_2,\ldots,A_m.
\]

Set the indicator variable:

\[
I_i=\mathbf{1}[A_i].
\]

The number of events that occur is the random variable:

\[
\boxed{X=\sum_{i=1}^{m}I_i.}
\]

This equality holds outcome by outcome in the experiment. If exactly \(r\) events occur, exactly \(r\) indicator variables take the value 1, the remaining variables take 0, and the sum equals \(r\).

Taking expectation on both sides:

\[
E[X]=E\left[\sum_{i=1}^{m}I_i\right].
\]

By linearity of expectation:

\[
E[X]=\sum_{i=1}^{m}E[I_i].
\]

Since \(E[I_i]=P(A_i)\), we obtain:

\[
\boxed{
E[X]=\sum_{i=1}^{m}P(A_i).
}
\]

This formula allows computing the expectation of a count by summing the probabilities of the individual component events.

### 3.1. Linearity does not require independence

This is the most important aspect of the method.

The events \(A_i\) can depend on one another. One event occurring can change the probability of another event. Even so, the equality:

\[
E[I_1+\cdots+I_m]
=
E[I_1]+\cdots+E[I_m]
\]

still always holds for variables with finite expectations.

Independence is not a requirement of linearity of expectation. We only need to determine the marginal probability \(P(A_i)\) of each event accurately.

For example, in a random permutation, the events “position 1 is a fixed point” and “position 2 is a fixed point” depend on each other. We can still compute the expected total number of fixed points by adding the probability for each position.

### 3.2. When is independence needed?

Independence is usually important when computing variance, joint probabilities, or concentration bounds, rather than when computing the expectation of a sum.

For two random variables \(X,Y\):

\[
E[X+Y]=E[X]+E[Y]
\]

does not require independence.

Meanwhile:

\[
Var(X+Y)=Var(X)+Var(Y)+2Cov(X,Y).
\]

To drop the covariance term, we need an appropriate condition, such as \(X,Y\) being independent or at least having zero covariance.

## 4. Workflow for applying the sum-of-indicators technique

A probabilistic counting problem can usually be solved by the following workflow:

1. **Identify the quantity to count.** For example, the number of elements satisfying a condition, number of collisions, number of comparisons, or number of special positions.
2. **Choose the counting units.** Each unit can be a position, an element, a pair of elements, or a pair of keys.
3. **Define the event for each unit.** The event must correspond accurately to that unit being counted in the result.
4. **Create indicator variables.** Assign 1 if the event occurs, 0 if not.
5. **Write the counting equality outcome by outcome.** The quantity to count must equal the sum of the indicator variables.
6. **Compute the probability of each event.** Use the given random model, noting that probabilities may differ across units.
7. **Sum the probabilities.** Apply linearity of expectation.
8. **Simplify the expression.** Find a closed form or asymptotic order in the input size.
9. **Interpret the result.** State clearly which distribution the expectation is over and which quantity is being counted.

The step of choosing the counting unit often determines the difficulty. Choosing one event per object can make the problem much simpler than directly describing the entire distribution of the count.

## 5. Example 1: Number of fixed points in a random permutation

A permutation of \(n\) elements is an arrangement of the elements into \(n\) positions. A fixed point is a position \(i\) containing exactly element \(i\).

We choose uniformly at random one permutation among the \(n!\) permutations. Let \(X\) be the number of fixed points.

### 5.1. Defining indicator variables

For each position \(i\), define the event:

\[
A_i=\{\pi(i)=i\}.
\]

Set:

\[
I_i=\mathbf{1}[\pi(i)=i].
\]

The number of fixed points is:

\[
X=\sum_{i=1}^{n}I_i.
\]

### 5.2. Computing the probability that each position is a fixed point

In a uniform random permutation, the element at position \(i\) is equally likely to be any one of the \(n\) elements.

Only one element matches, which is element \(i\). Therefore:

\[
P(A_i)=\frac1n.
\]

It follows that:

\[
E[I_i]=\frac1n.
\]

### 5.3. Computing the expected number of fixed points

Applying linearity:

\[
\begin{aligned}
E[X]
&=E\left[\sum_{i=1}^{n}I_i\right]\\
&=\sum_{i=1}^{n}E[I_i]\\
&=\sum_{i=1}^{n}\frac1n\\
&=1.
\end{aligned}
\]

Thus:

\[
\boxed{E[X]=1.}
\]

The result does not depend on \(n\), as long as \(n\ge1\).

### 5.4. Why do we not need to check whether the events are independent?

The events \(A_i\) are not independent. If one position has already received an element, the number of remaining elements available for other positions decreases. However, we only need each individual probability \(P(A_i)=1/n\), and then add the probabilities.

An expectation of 1 does not mean every permutation has exactly one fixed point. One permutation may have no fixed points, while another may have many fixed points. The value 1 is the average under the uniform distribution over all permutations.

## 6. Example 2: Expected number of used bins

There are \(m\) items distributed independently and uniformly into \(n\) bins. Each item chooses one of the \(n\) bins with probability \(1/n\).

Let \(X\) be the number of bins with at least one item.

### 6.1. Indicator variable for each bin

For bin \(j\), define:

\[
A_j=\{\text{bin }j\text{ has at least one item}\}.
\]

Set:

\[
I_j=\mathbf{1}[A_j].
\]

Then:

\[
X=\sum_{j=1}^{n}I_j.
\]

### 6.2. Probability that a bin is not used

An item does not land in bin \(j\) with probability:

\[
1-\frac1n.
\]

Since the items are distributed independently, the probability that all \(m\) items avoid bin \(j\) is:

\[
P(\overline{A_j})=
\left(1-\frac1n\right)^m.
\]

Therefore:

\[
P(A_j)=1-\left(1-\frac1n\right)^m.
\]

### 6.3. Computing the expectation

All bins play symmetric roles, so:

\[
E[I_j]=1-\left(1-\frac1n\right)^m.
\]

Summing over \(n\) bins:

\[
\boxed{
E[X]=n\left(1-\left(1-\frac1n\right)^m\right).
}
\]

This is the expected number of used bins after distributing \(m\) items.

### 6.4. Checking boundary cases

- If \(m=0\), no items are distributed and \(E[X]=0\).
- If \(n=1\) and \(m>0\), the single bin is certainly used, so \(E[X]=1\).
- If \(m=1\), exactly one bin is used, and the formula gives \(E[X]=1\).
- When \(m\) is much larger than \(n\), the probability a bin is left empty decreases, so the expected number of used bins approaches \(n\).

### 6.5. Applications in data structures

This model appears when analyzing:

- The number of hash slots with at least one key.
- The number of servers receiving at least one request.
- The number of partitions accessed in a batch of queries.
- The number of non-empty data groups after random distribution.

What must be stated clearly is whether the assignment of items to bins is truly independent and uniform. If choices have a different distribution, the probability that bin \(j\) is unused must be computed under the corresponding model.

## 7. Example 3: Number of colliding pairs in a hash table

There are \(m\) keys hashed independently and uniformly into \(N\) slots. A pairwise collision occurs when two different keys are mapped to the same slot.

Let \(X\) be the number of colliding pairs of keys.

### 7.1. Defining pairwise indicator variables

For each pair of keys \(a,b\), \(a<b\), define:

\[
A_{a,b}=\{h(a)=h(b)\}.
\]

Set:

\[
I_{a,b}=\mathbf{1}[h(a)=h(b)].
\]

Each colliding pair contributes exactly 1, so:

\[
X=\sum_{1\le a<b\le m}I_{a,b}.
\]

The number of pairs of keys is:

\[
\binom m2=\frac{m(m-1)}2.
\]

### 7.2. Probability that a pair collides

For two keys hashed independently and uniformly into \(N\) slots, after knowing the position of the first key, the second key has probability \(1/N\) of landing in that exact slot.

Therefore:

\[
P(A_{a,b})=\frac1N.
\]

It follows that:

\[
E[I_{a,b}]=\frac1N.
\]

### 7.3. Expected number of colliding pairs

Applying linearity:

\[
\begin{aligned}
E[X]
&=\sum_{1\le a<b\le m}E[I_{a,b}]\\
&=\binom m2\frac1N.
\end{aligned}
\]

Hence:

\[
\boxed{
E[X]=\frac{m(m-1)}{2N}.
}
\]

This result gives the expected number of colliding pairs in the independent, uniform hashing model.

### 7.4. Number of colliding pairs differs from number of colliding slots

Suppose three keys land in the same slot. Then:

- The number of slots with a collision is 1.
- The number of colliding pairs of keys is \(\binom32=3\).

These two quantities are different. Pairwise indicator variables count the number of pairs, so a slot containing many keys can contribute more than 1.

If we need to count the number of slots with at least two keys, we must define an indicator variable for each slot:

\[
J_j=\mathbf{1}[\text{slot }j\text{ contains at least two keys}].
\]

Then the number of colliding slots is:

\[
Y=\sum_{j=1}^{N}J_j.
\]

This is a different counting problem, even though it uses the same sum-of-indicators technique.

### 7.5. From expectation to probability of having a collision

Because \(X\) is a non-negative integer, the event of having at least one colliding pair is \(\{X\ge1\}\).

By Markov's inequality:

\[
P(X\ge1)\le E[X].
\]

Therefore:

\[
P(\text{a collision occurs})
\le
\min\left(1,\frac{m(m-1)}{2N}\right).
\]

This is an upper bound. It is not necessarily the exact probability, because multiple colliding pairs can occur together in a single outcome.

## 8. Example 4: Expected number of comparisons of randomized Quicksort

Randomized Quicksort chooses a random pivot in the current segment, partitions elements smaller and larger than the pivot, and recurses on both sides.

Assume the keys are distinct and indexed in increasing order:

\[
z_1<z_2<\cdots<z_n.
\]

We analyze the number of comparisons between pairs of keys. Each pair of keys can be compared at most once in standard Quicksort.

### 8.1. Indicator variables by key pair

For each pair \(i<j\), define:

\[
A_{i,j}=\{\text{Quicksort compares }z_i\text{ with }z_j\}.
\]

Set:

\[
I_{i,j}=\mathbf{1}[A_{i,j}].
\]

The total number of comparisons is:

\[
C=\sum_{1\le i<j\le n}I_{i,j}.
\]

We only need to compute the probability that two keys \(z_i,z_j\) are compared.

### 8.2. When is a pair of keys compared?

Consider the key range in sorted order:

\[
z_i,z_{i+1},\ldots,z_j.
\]

The two keys \(z_i\) and \(z_j\) are compared when one of those two keys becomes the first pivot chosen within this range.

- If \(z_i\) is chosen before any key strictly between them, it is compared with all remaining keys in the unpartitioned segment, including \(z_j\).
- If \(z_j\) is chosen before any key strictly between them, it is also compared with \(z_i\).
- If a key \(z_k\), with \(i<k<j\), is chosen first, this pivot separates \(z_i\) and \(z_j\) into two different branches. Thereafter they can never be compared with each other.

In a random priority ordering equivalent to random pivot selection, every key in the range \(z_i,\ldots,z_j\) is equally likely to become the first pivot of the range.

The range has \(j-i+1\) keys, and there are two favorable choices, namely \(z_i\) or \(z_j\). Therefore:

\[
\boxed{
P(A_{i,j})=\frac{2}{j-i+1}.
}
\]

### 8.3. Computing the expected number of comparisons

Because:

\[
E[I_{i,j}]=P(A_{i,j}),
\]

we have:

\[
\begin{aligned}
E[C]
&=\sum_{1\le i<j\le n}E[I_{i,j}]\\
&=\sum_{1\le i<j\le n}\frac{2}{j-i+1}.
\end{aligned}
\]

Grouping pairs by distance \(d=j-i\). For each \(d\), there are \(n-d\) pairs. Hence:

\[
E[C]
=2\sum_{d=1}^{n-1}\frac{n-d}{d+1}.
\]

Setting \(k=d+1\), we obtain:

\[
\begin{aligned}
E[C]
&=2\sum_{k=2}^{n}\frac{n+1-k}{k}\\
&=2\left((n+1)\sum_{k=2}^{n}\frac1k-(n-1)\right).
\end{aligned}
\]

With the harmonic number:

\[
H_n=\sum_{k=1}^{n}\frac1k,
\]

it follows that:

\[
\boxed{E[C]=2(n+1)H_n-4n.}
\]

Since:

\[
H_n=\ln n+O(1),
\]

we get:

\[
\boxed{E[C]=\Theta(n\log n).}
\]

The sum-of-indicators technique enables computing the expected number of comparisons without finding the full distribution of \(C\), and without assuming the pairwise indicator variables are independent.

### 8.4. Implications for algorithm analysis

The result shows that the expected number of comparisons of randomized Quicksort is \(O(n\log n)\) on any fixed input with distinct keys, when randomness comes from pivot selection.

This is an expectation over the algorithm's random choices. It does not claim that every run uses \(O(n\log n)\) comparisons. A specific run can still take \(\Theta(n^2)\).

## 9. Choosing the counting unit: object, pair, or position?

The sum-of-indicators technique often becomes simple when the right unit is chosen.

| Quantity to count | Appropriate indicator unit | Event being checked |
|---|---|---|
| Number of fixed positions | Each position | The position holds its corresponding element |
| Number of used bins | Each bin | The bin has at least one item |
| Number of colliding pairs | Each pair of keys | Two keys map to the same slot |
| Number of comparisons | Each pair of keys | Two keys are compared |
| Number of successfully processed requests | Each request | The request completes |
| Number of visited vertices | Each vertex | The algorithm visits that vertex |

An indicator event must match the exact unit of the quantity to be counted. If counting colliding pairs, use pair indicators. If counting colliding slots, use slot indicators.

### 9.1. Counting by pairs often creates multiple contributions

One element can participate in multiple pairs. Therefore the number of pairs satisfying a condition is not equal to the number of elements satisfying the condition.

For example, if a slot contains \(r\) keys, the number of colliding pairs in the slot is:

\[
\binom r2.
\]

Counting by pairs accurately reflects the number of collision relationships.

### 9.2. Weights can be used

Sometimes we need to compute the total weight of occurring events. If each event \(A_i\) has a non-negative weight or any fixed weight \(w_i\), set:

\[
X=\sum_{i=1}^{m}w_iI_i.
\]

Then:

\[
\boxed{E[X]=\sum_{i=1}^{m}w_iP(A_i).}
\]

For example, if each comparison between two keys has a different cost \(w_{i,j}\), we can assign weights to the comparison indicators and sum the expected cost of each pair.

## 10. Expectation does not describe the entire distribution

Knowing \(E[X]\) gives the probability-weighted average value, but does not fully convey the degree of fluctuation of \(X\).

Two random variables can have the same expectation yet very different distributions.

Examples:

- The first variable is always equal to 5.
- The second variable equals 0 with probability \(1/2\) and equals 10 with probability \(1/2\).

Both have expectation 5, but the first variable does not fluctuate, whereas the second fluctuates strongly.

Therefore, when analyzing algorithms, one must distinguish the questions:

- What is the average cost?
- Does the cost fluctuate much?
- What is the probability that the cost exceeds a threshold?
- Is there a high-probability guarantee for a specific time bound?

Sums of indicators directly answer the expectation question. Questions about fluctuation require additional probabilistic tools.

## 11. Variance and covariance of a sum of indicators

Given:

\[
X=\sum_{i=1}^{m}I_i.
\]

The variance of the sum is:

\[
Var(X)
=
\sum_{i=1}^{m}Var(I_i)
+
2\sum_{1\le i<j\le m}Cov(I_i,I_j).
\]

For an indicator variable:

\[
Var(I_i)=P(A_i)(1-P(A_i)).
\]

The covariance of two indicator variables is:

\[
Cov(I_i,I_j)
=
P(A_i\cap A_j)-P(A_i)P(A_j).
\]

If two events are independent, the covariance equals 0. If they tend to occur together, the covariance can be positive; if one event makes the other less likely to occur, the covariance can be negative.

### 11.1. Why is expectation easier than variance?

The expectation of a sum only requires individual probabilities:

\[
E[X]=\sum_iP(A_i).
\]

Variance also requires joint probabilities:

\[
P(A_i\cap A_j)
\]

for pairs of events, or a way to control the covariances.

Therefore, a problem can have an expectation that is very easy to compute via sums of indicators, while its variance is significantly harder.

### 11.2. When can an independence assumption be used?

If the indicator variables are pairwise independent, every covariance between two distinct variables equals 0. Then:

\[
Var(X)=\sum_iVar(I_i).
\]

However, pairwise independence does not automatically imply mutual independence. When using stronger concentration inequalities, one must check the exact conditions of that inequality.

## 12. Expectation and probability bounds

From the expectation, we can sometimes derive a simple probability bound.

If \(X\ge0\), Markov's inequality gives:

\[
P(X\ge a)\le\frac{E[X]}a
\]

for \(a>0\).

For example, if the number of colliding pairs \(X\) has expectation \(\lambda\), then:

\[
P(X\ge1)\le\lambda.
\]

This bound is useful when \(\lambda\) is small. If \(\lambda\) is greater than 1, we can replace the bound with 1 because probability never exceeds 1.

When variance is available, Chebyshev's inequality gives:

\[
P(|X-E[X]|\ge a)
\le
\frac{Var(X)}{a^2}.
\]

These bounds do not replace the full distribution, but they can suffice to prove that an algorithm achieves a cost bound with high probability or to assess the risk of a phenomenon occurring many times.

## 13. Where does randomness come from in algorithm analysis?

When using indicator variables, the source of randomness must be clearly identified. There are three common models.

### 13.1. Random input

The algorithm is fixed, but the input is chosen according to a probability distribution.

For example, we analyze how many times a search algorithm must inspect elements when the input is a random permutation. The expectation is computed over the input distribution.

### 13.2. Randomized algorithm

The input is fixed, but the algorithm uses random choices.

For example, randomized Quicksort chooses pivots randomly. The expected number of comparisons is computed over the pivot choices, with a fixed input.

### 13.3. Both input and algorithm are random

If both the input and the algorithm's random choices have distributions, the expectation is computed over the combined probability space. One must describe how the two sources of randomness relate to each other, such as being independent or conditionally dependent.

Failing to state the source of randomness can make an expectation result ambiguous. The same algorithm can have different expectations under different input distributions.

## 14. How to use sums of indicators in algorithm cost evaluation

Suppose the total cost is the number of times a primitive operation occurs. We can define an indicator variable for each opportunity for that operation to occur.

Examples:

- For each pair of elements, an indicator for whether that pair is compared.
- For each hash slot, an indicator for whether that slot receives at least one key.
- For each trial, an indicator for whether the trial succeeds.
- For each edge, an indicator for whether that edge is traversed by the algorithm.
- For each element, an indicator for whether that element is moved or copied.

After writing:

\[
C=\sum_i I_i
\]

or the weighted form:

\[
C=\sum_i w_iI_i,
\]

we have:

\[
E[C]=\sum_iP(A_i)
\]

or:

\[
E[C]=\sum_iw_iP(A_i).
\]

This is a way to turn a question about whole-algorithm cost into many smaller probability questions.

### 14.1. When the cost of an event is not fixed

If the cost of an event depends on the random outcome, we must represent the cost more accurately.

One way is decomposing by cases or using a random variable \(Y_i\) representing the cost portion contributed by unit \(i\):

\[
C=\sum_iY_i.
\]

Then linearity still gives:

\[
E[C]=\sum_iE[Y_i].
\]

An indicator variable is the special case when \(Y_i=w_iI_i\).

### 14.2. Do not double count or omit

Before taking expectation, check the counting equality:

- Is every unit of cost counted exactly once?
- Can an outcome cause the same operation to be counted twice?
- Is there any operation that does not belong to any indicator variable?
- If an event contributes multiple units of cost, do the weights reflect that accurately?

If the equality \(C=\sum_iI_i\) is wrong, subsequent expectation algebra—even if algebraically valid—will not answer the original question.

## 15. Combined example: number of requests served by a randomized server

There are \(m\) independent requests. Each request is routed to server A with probability \(p\), and to another server with probability \(1-p\).

Let \(X\) be the number of requests sent to server A.

For each request \(i\), set:

\[
I_i=
\begin{cases}
1 & \text{if request }i\text{ is sent to A},\\
0 & \text{if not.}
\end{cases}
\]

Then:

\[
X=\sum_{i=1}^{m}I_i.
\]

Since \(P(I_i=1)=p\):

\[
E[I_i]=p.
\]

Therefore:

\[
\boxed{E[X]=mp.}
\]

This result still holds even when the requests are not independent, as long as each request has marginal probability \(p\) of going to A. Independence is needed only for deeper analyses of variance or threshold-exceeding load probabilities.

If each request arriving at A has processing cost \(w_i\), the total cost is:

\[
C=\sum_{i=1}^{m}w_iI_i,
\]

and:

\[
E[C]=p\sum_{i=1}^{m}w_i.
\]

## 16. Common mistakes

- **Thinking indicator variables must be independent to add expectations.** Linearity of expectation does not require independence.
- **Not defining the event accurately.** One must specify which condition makes the indicator variable equal to 1.
- **Choosing the wrong counting unit.** Counting by pairs differs from counting by elements or by bins.
- **Confusing the number of colliding pairs with the number of colliding slots.** A slot with many keys can create multiple pairs.
- **Computing marginal probabilities incorrectly.** One must use the exact distribution of the input or random choices.
- **Inferring that expectation is a guaranteed value.** Expectation is an average over a distribution, not the outcome of every run.
- **Using expectation to claim a bound for every run.** Obtaining high-probability guarantees requires additional probabilistic tools.
- **Ignoring the source of randomness.** One must state clearly whether randomness comes from the input, the algorithm, or both.
- **Using variance formulas like expectation formulas.** Variance includes covariance terms.
- **Assuming events are independent just because they are indexed separately.** Different indices do not imply independence.
- **Not checking the sum-of-indicators equality.** One must ensure the sum actually equals the quantity to be counted on every outcome.
- **Ignoring weights.** If events contribute different costs, a weighted sum of indicators must be used.

## 17. Self-check exercises

### Exercise 1: Expectation of an indicator variable

If event \(A\) occurs with probability \(0.3\), what is the expectation of the indicator variable \(I_A\)?

**Solution.**

\[
E[I_A]=P(A)=0.3.
\]

### Exercise 2: Counting the number of successes

There are 10 trials, each with success probability \(0.2\). Without assuming the trials are independent, what is the expected total number of successes?

**Solution.**

Let \(I_i\) be the indicator that trial \(i\) succeeds. Then:

\[
E[X]=\sum_{i=1}^{10}E[I_i]=10\cdot0.2=2.
\]

### Exercise 3: Fixed points

How many fixed points does a uniform random permutation of \(n\) elements have in expectation?

**Solution.**

Each position has probability \(1/n\) of being a fixed point. Summing \(n\) probabilities:

\[
E[X]=n\cdot\frac1n=1.
\]

### Exercise 4: Used bins

There are 2 independent items distributed uniformly into 4 bins. What is the expected number of used bins?

**Solution.**

\[
E[X]=4\left(1-\left(1-\frac14\right)^2\right)
=4\left(1-\frac9{16}\right)
=\frac74.
\]

### Exercise 5: Hash collisions

There are 5 keys hashed independently and uniformly into 10 slots. What is the expected number of colliding pairs of keys?

**Solution.**

\[
E[X]=\binom52\frac1{10}
=\frac{10}{10}=1.
\]

### Exercise 6: Pair compared in Quicksort

In randomized Quicksort, what is the probability that a pair of keys with ranks \(i<j\) is compared?

**Solution.**

\[
P(A_{i,j})=\frac{2}{j-i+1},
\]

because the pair is compared when one of the two endpoints is the first pivot chosen in the segment of \(j-i+1\) keys.

### Exercise 7: Expectation and independence

Two indicator variables \(I_1,I_2\) are dependent. Which equality still holds?

**Solution.**

\[
E[I_1+I_2]=E[I_1]+E[I_2].
\]

Linearity of expectation does not require independence.

### Exercise 8: Variance

For \(X=I_1+I_2\), what term appears in the variance formula besides the sum of the two variances?

**Solution.**

\[
Var(X)=Var(I_1)+Var(I_2)+2Cov(I_1,I_2).
\]

The covariance is zero only under suitable conditions, such as when the two variables are independent.

### Exercise 9: Interpreting expectation

An algorithm has expected number of comparisons \(O(n\log n)\). Can we conclude that every run has at most \(O(n\log n)\) comparisons?

**Solution.** No. Expectation is the average over the specified source of randomness. Some runs can cost more. To bound the probability of exceeding a threshold, additional tail probability analysis is required.

## 18. Conclusion

An indicator variable turns an event into a binary quantity: 1 if the event occurs, 0 if not. If the quantity to be counted is a sum of indicator variables, linearity of expectation allows summing the probabilities of the individual events:

\[
X=\sum_iI_i
\quad\Longrightarrow\quad
E[X]=\sum_iP(A_i).
\]

This method does not require the events to be independent. It is used to compute the expected number of fixed points, used bins, colliding pairs, and comparisons of randomized Quicksort.

To apply it properly, clearly identify the quantity to be counted, choose the event unit, prove the sum-of-indicators equality, and compute probabilities under the exact random model. Expectation does not describe the entire distribution; when variance or threshold-exceedance probability is needed, one must examine covariances and use additional appropriate probabilistic tools.
