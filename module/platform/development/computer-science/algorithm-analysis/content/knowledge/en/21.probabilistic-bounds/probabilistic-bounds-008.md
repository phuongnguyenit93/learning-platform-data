# Bounding the height of randomized structures at a conceptual level

Many data structures use randomness to achieve a balanced shape without maintaining balance via rotations or complex restructuring. A skip list is an example: each element is promoted to higher levels according to independent coin flips. The structure can have a random height, yet we still want to guarantee that this height does not exceed a level too large relative to the number of elements.

An effective analysis approach is to find a **one-sided upper bound** on the probability that the height exceeds a threshold. We do not need to know the exact distribution of the maximum height; we only need to bound the probability that each individual element reaches a high level, then use the **union bound** to bound the probability that at least one element reaches that level. From this bound, we choose a threshold in terms of the number of elements \(n\) and target failure probability \(\delta\).

This lesson uses the skip list as the primary model to derive an \(O(\log n+\log(1/\delta))\) height bound with probability at least \(1-\delta\), also computes the expectation of the maximum height, and explains how to choose the promotion probability parameter. Next, we generalize the argument to structures whose height tails decay exponentially, distinguish upper bounds from lower bounds, and point out limitations when inferring search time or applying the result to other randomized trees.

## 1. Random height and the goal of a one-sided bound

For a multi-level or tree-like data structure, **height** describes the number of levels or the number of edges on the longest path, depending on convention. Height affects the number of vertical steps traversed during search, update, or structure traversal.

If the structure is built using random choices, the height is a random variable \(H_n\), where \(n\) is the number of elements. We often want to prove:

\[
P(H_n\ge h)\le\delta
\]

for a sufficiently small threshold \(h\) and a sufficiently low failure probability \(\delta\).

This is an **upper-tail bound**: it bounds the probability that height exceeds the threshold. An equivalent statement is:

\[
P(H_n<h)\ge1-\delta.
\]

When \(\delta\) is small, we say the bound holds with high probability (abbreviated w.h.p.). One must always state clearly how \(\delta\) depends on \(n\). For example, \(\delta=n^{-c}\) with constant \(c>0\) gives a strong guarantee as \(n\) grows.

A height bound is not automatically a bound for every aspect of the structure. It directly limits the number of levels or vertical depth; to deduce search time, one must also analyze the number of horizontal steps at each level.

## 2. The skip list model

A skip list stores sorted keys at the base level. Every node appears at level 0. When creating a node, we repeatedly flip a coin:

- With probability \(p\), the node is promoted up one more level.
- With probability \(1-p\), the promotion process stops.

The coin flips are independent. Each node uses its own sequence of random choices, independent of other nodes.

Let \(L_i\) be the number of times the \(i\)-th node is promoted above the base level. Then:

\[
L_i\in\{0,1,2,\ldots\}.
\]

If \(L_i=0\), the node exists only at level 0. If \(L_i=3\), the node is present at levels 0, 1, 2, and 3.

For an integer \(h\ge0\), in order to have \(L_i\ge h\), the node must win at least the first \(h\) consecutive coin flips. Because each win has probability \(p\):

\[
\boxed{P(L_i\ge h)=p^h.}
\]

This is the geometric tail of a single node's height. From here, we will derive a bound for the maximum height of the entire skip list.

## 3. Maximum height

For \(n\) nodes, define the maximum number of promotions:

\[
H_n=\max_{1\le i\le n}L_i.
\]

Under this convention, the highest level has index \(H_n\), while the total number of levels numbered from 0 is \(H_n+1\). Some sources call \(H_n+1\) the height; the difference is only one unit and does not change the asymptotic order.

The event \(H_n\ge h\) means **at least one** of the \(n\) nodes is promoted to \(h\) levels or higher:

\[
\{H_n\ge h\}
=\bigcup_{i=1}^{n}\{L_i\ge h\}.
\]

We need to bound the probability of the union of these events.

## 4. Union bound

For any events \(A_1,\ldots,A_n\), the union bound gives:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
\le\sum_{i=1}^{n}P(A_i).
\]

Equality is not guaranteed because the events may overlap. The useful point is that this inequality **does not require the events to be independent**.

Applying with \(A_i=\{L_i\ge h\}\):

\[
\begin{aligned}
P(H_n\ge h)
&=P\left(\bigcup_{i=1}^{n}\{L_i\ge h\}\right)\\
&\le\sum_{i=1}^{n}P(L_i\ge h)\\
&=\sum_{i=1}^{n}p^h\\
&=np^h.
\end{aligned}
\]

Because probability cannot exceed 1, we have the bound:

\[
\boxed{P(H_n\ge h)\le\min(1,np^h).}
\]

This is the most important one-sided upper bound of the lesson. We have converted the geometric tail \(p^h\) of one node into the bound \(np^h\) for the maximum height across \(n\) nodes.

### 4.1. Why is independence not needed in this step?

The union bound only sums the probabilities of individual events. Therefore, to prove the upper bound \(np^h\), we only need to know:

\[
P(L_i\ge h)\le p^h
\]

for each node. Node heights can depend on one another and the union bound still holds.

In a standard skip list, promotion choices are usually generated independently. Independence will be useful when computing exact distributions or proving a lower bound for the maximum height, but is unnecessary for the upper bound just derived.

## 5. Choosing a threshold from a target error probability

We want:

\[
P(H_n\ge h)\le\delta.
\]

From the union bound, a sufficient condition is:

\[
np^h\le\delta.
\]

For \(0<p<1\), taking logarithms:

\[
h\ln p\le\ln(\delta/n).
\]

Since \(\ln p<0\), when dividing both sides by \(\ln p\), the inequality direction flips:

\[
h\ge\frac{\ln(n/\delta)}{\ln(1/p)}.
\]

Setting:

\[
\log_{1/p}x=\frac{\ln x}{\ln(1/p)},
\]

we obtain the condition:

\[
\boxed{
h\ge\log_{1/p}\left(\frac{n}{\delta}\right).
}
\]

Choosing the integer:

\[
\boxed{
h=\left\lceil\log_{1/p}\left(\frac{n}{\delta}\right)\right\rceil
}
\]

gives:

\[
P(H_n\ge h)\le\delta
\]

and:

\[
\boxed{P(H_n<h)\ge1-\delta.}
\]

This is the height bound in terms of the desired confidence level. It shows that the required height grows logarithmically in the number of elements and logarithmically in the inverse of the error probability.

## 6. Asymptotic order interpretation

From the threshold formula:

\[
h=O\left(\log_{1/p}n+\log_{1/p}(1/\delta)\right).
\]

If \(p\) is a constant strictly between 0 and 1, we have:

\[
\boxed{h=O(\log n+\log(1/\delta)).}
\]

Some common cases:

- If \(\delta=1/10\) is a constant, \(h=O(\log n)\).
- If \(\delta=1/n\), \(h=O(\log n)\), with a larger coefficient than when \(\delta\) is fixed.
- If \(\delta=1/n^c\), with constant \(c>0\), \(h=O(\log n)\).
- If \(\delta=e^{-n}\) is desired, the sufficient threshold under this bound is \(O(n+\log n)\); requiring an extremely small error probability increases the threshold substantially.

Therefore, the statement "height is \(O(\log n)\) with high probability" needs to specify the high-probability level. For example, choosing \(\delta=n^{-c}\) for a fixed \(c\) gives:

\[
h\ge\log_{1/p}(n^{c+1})
=(c+1)\log_{1/p}n.
\]

## 7. Numerical example: one million nodes, promotion probability one half

Suppose:

\[
n=10^6,\qquad p=\frac12,\qquad\delta=10^{-9}.
\]

We need:

\[
h\ge\log_2\left(\frac{10^6}{10^{-9}}\right)
=\log_2(10^{15})
\approx49.83.
\]

Choose \(h=50\). Then:

\[
\begin{aligned}
P(H_n\ge50)
&\le10^6\left(\frac12\right)^{50}\\
&\approx8.89\times10^{-10}\\
&<10^{-9}.
\end{aligned}
\]

Thus with probability at least \(1-10^{-9}\), no node is promoted 50 levels or higher. The highest level has index less than 50, under the convention \(H_n=\max_iL_i\).

This is a sufficient bound. It does not claim that the actual probability equals \(8.89\times10^{-10}\), nor does it say that height is frequently near 50. The upper bound is designed to guarantee that the exceedance probability does not exceed the chosen level.

## 8. Expectation bound for the maximum height

Beyond the probability of exceeding a threshold, we can bound the expectation:

\[
\mathbb{E}[H_n].
\]

For a non-negative integer variable \(H_n\), the tail-sum formula is:

\[
\mathbb{E}[H_n]
=\sum_{h=1}^{\infty}P(H_n\ge h).
\]

From the union bound:

\[
P(H_n\ge h)\le\min(1,np^h).
\]

Choose:

\[
r=\left\lceil\log_{1/p}n\right\rceil.
\]

For \(h\le r\), use the simple bound \(P(H_n\ge h)\le1\). For \(h>r\), use \(np^h\):

\[
\begin{aligned}
\mathbb{E}[H_n]
&\le r+\sum_{h=r+1}^{\infty}np^h\\
&=r+n\frac{p^{r+1}}{1-p}.
\end{aligned}
\]

Because \(r\ge\log_{1/p}n\), we have \(p^r\le1/n\), so:

\[
n\frac{p^{r+1}}{1-p}
\le\frac{p}{1-p}.
\]

Therefore:

\[
\boxed{
\mathbb{E}[H_n]
\le\left\lceil\log_{1/p}n\right\rceil
+\frac{p}{1-p}.
}
\]

With fixed \(p\), the expected maximum height is \(O(\log n)\). If counting the number of levels instead of the number of promotions, add 1.

## 9. Lower bound to understand height scale

The upper bound tells us that height rarely exceeds a threshold. To see that the logarithmic threshold reflects the true scale, we can use independence between node heights in a standard skip list.

For each node:

\[
P(L_i<h)=1-p^h.
\]

If the heights are independent:

\[
\begin{aligned}
P(H_n<h)
&=P(L_1<h,\ldots,L_n<h)\\
&=(1-p^h)^n\\
&\le e^{-np^h},
\end{aligned}
\]

where \(1-u\le e^{-u}\) is used.

Choosing \(h=\lfloor\log_{1/p}n\rfloor\), we have \(p^h\ge1/n\), so:

\[
P(H_n<h)\le e^{-1}.
\]

It follows that:

\[
P(H_n\ge h)\ge1-e^{-1}.
\]

With probability at least about 0.632, the height reaches at least a level of order \(\log_{1/p}n\). This is a lower bound with constant probability, showing that the maximum height truly has logarithmic scale in this model.

The lower-bound result uses the independence assumption among node heights. The upper bound in earlier sections did not need that assumption. The two arguments serve different purposes and should not have their conditions swapped.

## 10. A general theorem for maximum height

The skip list is just one example. Suppose there are \(n\) objects with random height quantities \(X_1,\ldots,X_n\), and there exists \(0<q<1\) such that:

\[
\forall i,\forall h\ge0,\qquad
P(X_i\ge h)\le q^h.
\]

Define:

\[
M_n=\max_{1\le i\le n}X_i.
\]

By the union bound:

\[
\boxed{P(M_n\ge h)\le nq^h.}
\]

Therefore, with:

\[
h=\left\lceil\log_{1/q}(n/\delta)\right\rceil,
\]

we have:

\[
P(M_n<h)\ge1-\delta.
\]

This theorem does not require the \(X_i\) to be independent. It only requires individual tail bounds that decay exponentially.

### 10.1. Meaning of exponential tails

The condition \(P(X_i\ge h)\le q^h\) says that each step increase in height reduces the probability of reaching that level by a constant factor. When there are \(n\) objects, the number of objects creating opportunities for a large height grows linearly with \(n\). One must increase \(h\) logarithmically in \(n\) to compensate for those opportunities.

This is a common argument pattern in combinatorial probability:

1. Identify the bad event at one object.
2. Bound the probability of the bad event at that object.
3. Count the number of objects that can cause the event.
4. Use the union bound.
5. Choose the threshold so total probability does not exceed \(\delta\).

## 11. Choosing the promotion probability \(p\)

The parameter \(p\) affects both the height and the number of nodes appearing at upper levels.

- Small \(p\): the probability a node is promoted drops quickly, maximum height is usually lower, yet upper levels are sparser and horizontal spacing between tall nodes can be large.
- Large \(p\): many nodes are promoted, upper levels are denser, and maximum height grows with base \(1/p\).

From the bound:

\[
h\approx\frac{\ln(n/\delta)}{\ln(1/p)},
\]

we see that as \(p\) approaches 1, \(\ln(1/p)\) goes to 0 and the height bound increases. As \(p\) decreases, the height bound decreases.

However, choosing a very small \(p\) does not necessarily make search faster. An overly sparse level can force the algorithm to traverse many nodes at lower levels before reaching the search target. Therefore, one must jointly evaluate height, horizontal steps, pointer memory, and update cost.

In common implementations, \(p=1/2\) is a simple balanced choice: each level has an expected number of nodes about half of the level immediately below. Yet the optimal choice depends on the cost model and workload.

## 12. Expected number of nodes at each level

Let \(N_h\) be the number of nodes promoted at least \(h\) levels. We can write:

\[
N_h=\sum_{i=1}^{n}I_i^{(h)},
\]

where \(I_i^{(h)}=1\) if node \(i\) reaches level \(h\), and 0 otherwise.

Because:

\[
\mathbb{E}[I_i^{(h)}]=p^h,
\]

linearity of expectation gives:

\[
\boxed{\mathbb{E}[N_h]=np^h.}
\]

Independence is not needed to compute the expectation of a sum. When \(np^h\) is less than 1, the expected number of nodes at that level is less than one. This provides the intuition for why the maximum height typically appears around:

\[
h\approx\log_{1/p}n.
\]

Note: an expected number of nodes at level \(h\) smaller than one does not mean that level is guaranteed to be empty. Probability bounds for being empty or having at least one node must be derived separately.

## 13. From height to search time

In a skip list, search starts at the highest level, moves horizontally until the next step would overshoot the target key, then steps down one level. The number of vertical steps does not exceed the number of levels. Thus, a height bound limits the vertical movement portion of a search path.

However, search time also includes the number of horizontal steps. A skip list of height \(O(\log n)\) can still search slowly if a level has a very long gap and the algorithm must scan many nodes horizontally.

In the standard skip list model, promotion counts follow a geometric distribution. The spacing between nodes appearing at a higher level has finite expectation, depending on \(p\). Standard expectation analysis combines:

- \(O(\log_{1/p}n)\) expected levels.
- \(O(1/p)\) expected horizontal steps per level under the standard search model.

Therefore, for fixed \(p\):

\[
\mathbb{E}[T_{\text{search}}]=O(\log n).
\]

This is a result on expected search time. To prove a search-time bound with high probability, one needs an additional tail analysis for the total number of horizontal steps; a height bound alone is insufficient.

## 14. Bounding height is not bounding every path in every tree

The skip list result relies on a very specific model: each node's height has a geometric tail. One cannot automatically apply the same formula to:

- Binary search trees built by random insertion order.
- Random recursive trees.
- Treaps with random priorities.
- Hierarchical structures using a different promotion rule.

Each structure has its own height-generation mechanism and dependence relationships. To use the union bound, one must first prove a bound:

\[
P(\text{object }i\text{ has height}\ge h)\le q^h
\]

or an equivalent tail bound. Without that bound, the formula \(nq^h\) has no basis.

For a random binary search tree, height is the result of insertion order and ancestor relationships among keys. One cannot treat node heights as independent geometric variables like in a skip list.

## 15. How loose can the union bound be?

The union bound does not account for overlap between events. If many nodes reach a high level due to a common cause, the sum of individual probabilities can be significantly larger than the true union probability.

In a skip list, if node heights are independent, we have the exact formula:

\[
P(H_n<h)=(1-p^h)^n,
\]

and:

\[
P(H_n\ge h)=1-(1-p^h)^n.
\]

When \(np^h\) is small, a first-order approximation gives:

\[
1-(1-p^h)^n\approx np^h.
\]

Thus, the union bound is quite sharp in the small-tail regime. When \(np^h\) is not small, the bound \(np^h\) can exceed 1 and reduces to the trivial bound 1.

If a more exact probability is needed, one can use the independence formula or suitable concentration inequalities. Nevertheless, the union bound is usually enough to prove asymptotic order and is easy to apply to structures with dependence.

## 16. From probability bounds to operational parameter choices

Suppose a system tolerates at most \(\delta\) probability that height exceeds the threshold. Parameter-selection procedure:

1. Determine the maximum number of elements \(n_{\max}\) the structure can hold.
2. Choose promotion probability \(p\) according to the time-memory trade-off.
3. Choose target error probability \(\delta\).
4. Compute:

   \[
   h=\left\lceil\log_{1/p}(n_{\max}/\delta)\right\rceil.
   \]

5. Allocate an appropriate maximum number of levels or specify a policy when exceeding the threshold.
6. Evaluate horizontal-step and update costs, not just height.
7. Check the random number generator and independence of promotion decisions.

If the structure has a hard cap on levels \(H_{\max}\), truncating the height can alter the distribution and guarantees of the structure. One must separately prove that this cap does not break correctness or required performance.

## 17. Example comparing two promotion probabilities

Suppose \(n=10^6\) and we want \(\delta=10^{-6}\).

With \(p=1/2\):

\[
h\ge\log_2(10^{12})\approx39.86,
\]

so choose \(h=40\).

With \(p=1/4\):

\[
h\ge\log_4(10^{12})\approx19.93,
\]

so choose \(h=20\).

The height bound for \(p=1/4\) is lower in number of levels, but that does not automatically prove the structure is faster. When \(p=1/4\), the expected horizontal spacing between nodes promoted to the next level is larger than when \(p=1/2\). One must compare total vertical and horizontal cost, pointers per node, and memory cost.

## 18. Handling small or empty element counts

The logarithmic formulas assume \(n>0\) and \(0<\delta<1\).

- If \(n=0\), the structure is empty and height may be defined by convention as 0 or undefined; the convention must be stated.
- If \(n=1\), height is the promotion count of a single node and still has tail \(p^h\).
- If \(\delta\) is close to 1, the threshold can be very small; the probability bound is then not a strong guarantee.
- If \(\delta\) is very small, \(h\) grows as \(\log(1/\delta)\).

In algorithms, empty structures must be handled explicitly before accessing the highest level or first node. Probabilistic analysis does not replace boundary conditions in implementation.

## 19. Simulation to check intuition

A simple simulation can generate \(n\) independent geometric heights and then take the maximum:

~~~text
SIMULATE-MAX-HEIGHT(n, p):
    maximum = 0

    for i = 1 to n:
        level = 0
        while RANDOM() < p:
            level = level + 1
        maximum = max(maximum, level)

    return maximum
~~~

Repeating the simulation many times allows observing the distribution of \(H_n\), threshold-exceedance frequency, and how loose the bound \(np^h\) is.

Simulation is useful for catching implementation bugs or checking intuition about constants. It does not replace a proof: an event with very small probability may not appear in a finite number of simulation runs.

When measuring:

- Use independent random streams across simulation runs.
- Record \(n,p,h\) and the number of simulation repetitions.
- Compare observed frequencies with the theoretical bound.
- Do not conclude probability is 0 just because no exceedance has been observed yet.

## 20. Assumptions of the proof

Before using the result, check:

| Assumption | Role |
|---|---|
| At each trial, promotion probability equals \(p\), independent across trials of one node | Produces geometric tail \(p^h\) |
| Node heights are independent of one another | Gives exact max distribution formula and lower bound in Section 9 |
| There are \(n\) nodes considered | Gives the number of events in the union bound |
| Maximum height is \(\max_iL_i\) | Relates height event to union of node events |
| \(0<p<1\) | Ensures tail decays with level |
| \(0<\delta<1\) | Defines target error probability level |

Independence between nodes is not needed for the upper bound via the union bound. However, it is needed for the exact distribution formula and the lower bound in Section 9.

## 21. Generalizing when promotion probability varies

If promotion probability at level \(j\) is \(p_j\), there is no longer a single fixed \(p\) for all levels. The probability that a node reaches at least \(h\) levels is:

\[
P(L_i\ge h)=\prod_{j=0}^{h-1}p_j.
\]

Therefore:

\[
P(H_n\ge h)
\le n\prod_{j=0}^{h-1}p_j.
\]

We choose \(h\) such that:

\[
n\prod_{j=0}^{h-1}p_j\le\delta.
\]

If the \(p_j\) decrease fast enough, the height can be lower than in the fixed-probability promotion model. However, the actual product of probabilities must be computed; one must not replace it with \(p^h\) without a uniform bound \(p_j\le p\).

If only \(p_j\le p<1\) for all \(j\) is known, we have:

\[
\prod_{j=0}^{h-1}p_j\le p^h
\]

and can reuse the bound \(np^h\).

## 22. Probability bounds with input-scale targets

In algorithm analysis, \(\delta\) is often chosen as a function of \(n\):

### 22.1. Inverse-polynomial error probability

Choose:

\[
\delta=n^{-c}
\]

with \(c>0\). Then:

\[
h\ge(c+1)\log_{1/p}n.
\]

Height remains \(O(\log n)\) with probability at least \(1-n^{-c}\).

### 22.2. Error probability smaller than any fixed inverse polynomial

Choose:

\[
\delta=e^{-(\log n)^2}.
\]

Then:

\[
h\ge
\log_{1/p}n+
\frac{(\log n)^2}{\ln(1/p)}.
\]

The threshold grows as \(O((\log n)^2)\), stronger than a logarithmic bound when a very small error probability is required.

### 22.3. Exponentially small error probability in \(n\)

If choosing \(\delta=e^{-cn}\) with \(c>0\), the threshold under the union bound is:

\[
h\ge
\frac{\ln n+cn}{\ln(1/p)}
=O(n).
\]

This is a very strong guarantee, yet has a fairly large threshold. When choosing a confidence level, one must balance error probability against resources used to reserve height capacity.

## 23. Distinguishing three types of statements about height

| Statement | Meaning |
|---|---|
| \(\mathbb{E}[H_n]=O(\log n)\) | Average height over random distribution is logarithmic |
| \(P(H_n\le c\log n)\ge1-\delta\) | Height does not exceed logarithmic threshold with probability at least \(1-\delta\) |
| \(H_n=O(\log n)\) with high probability | Asymptotic phrasing; must specify how \(\delta\) depends on \(n\) if a quantitative confidence level is needed |

Small expectation does not automatically give a strong tail bound. Markov can be used to derive a probability bound from expectation, but the bound is usually loose. In a skip list, we have a geometric tail for each node, so the union bound gives a direct and stronger bound.

## 24. Common mistakes

- **Confusing one node's height with maximum height.** \(P(L_i\ge h)=p^h\) is the probability for one node; all \(n\) nodes must be considered to bound the maximum.
- **Forgetting to multiply by \(n\).** The union bound gives \(P(H_n\ge h)\le np^h\), not just \(p^h\).
- **Choosing the wrong logarithm base.** With promotion probability \(p\), the appropriate base is \(1/p\): \(h\ge\log_{1/p}(n/\delta)\).
- **Failing to flip the inequality when dividing by \(\ln p<0\).** This is a common sign error when solving for \(h\).
- **Thinking the union bound requires independence.** The upper bound does not need independence; it only needs marginal probabilities.
- **Using the exact formula \((1-p^h)^n\) without independence across nodes.** That formula needs an independence assumption; the union bound does not.
- **Equating height with search time.** A height bound limits vertical steps, but horizontal steps must also be analyzed.
- **Inferring bounds for other randomized trees from skip lists.** One must prove the height distribution specific to that structure.
- **Saying "with high probability" without stating \(\delta\).** One must specify the error level in terms of \(n\).
- **Treating simulation as proof.** Finite experiments do not replace a probability bound.
- **Ignoring level-counting conventions.** Height measured by promotions vs. actual level count differs by one unit.
- **Choosing \(p\) solely to reduce height.** Horizontal spacing, pointer count, and memory cost must also be accounted for.

## 25. Procedure for proving a height bound

When needing to bound the height of a randomized structure, follow these steps:

1. Precisely define height and the level-counting convention.
2. Identify the individual objects that can generate the maximum height.
3. For one object, compute or bound \(P(X_i\ge h)\).
4. Check which independence assumptions are needed for the individual bound.
5. Express the event that the maximum exceeds \(h\) as a union of individual events.
6. Use the union bound to obtain a bound on \(P(M_n\ge h)\).
7. Set that bound at most \(\delta\) and solve for \(h\).
8. Round the threshold to an appropriate integer.
9. If expectation is needed, use the tail-sum formula.
10. If wanting a search-time conclusion, also analyze horizontal cost or other steps.
11. Clearly state whether the bound is expected, high-probability, or absolute worst-case.

## 26. Self-check exercises

**Question 1.** In a skip list, what is the probability that a node is promoted at least \(h\) levels?

**Answer:** \(p^h\), because the node must pass \(h\) independent coin flips, each succeeding with probability \(p\).

**Question 2.** If there are \(n\) nodes, what is the union bound for the probability that the maximum height is at least \(h\)?

**Answer:** \(P(H_n\ge h)\le np^h\), or formally tighter, \(\min(1,np^h)\).

**Question 3.** How should \(h\) be chosen so that the exceedance probability is at most \(\delta\)?

**Answer:** Choose \(h\ge\log_{1/p}(n/\delta)\), typically taking the integer ceiling of the expression.

**Question 4.** Why does the upper bound via the union bound not require node heights to be independent?

**Answer:** The union bound holds for any collection of events; it only needs the probability of each individual event.

**Question 5.** Why is a height bound not enough to conclude skip list search time?

**Answer:** Height only bounds the number of downward vertical steps across levels. One must also bound the number of horizontal steps at each level.

**Question 6.** If an error probability \(\delta=n^{-c}\) is desired, what order is sufficient for height under the union bound with fixed \(p\)?

**Answer:** \(h=O(\log n)\); specifically one can choose \(h\ge(c+1)\log_{1/p}n\).

**Question 7.** Can \(np^h\) be applied directly to the height of a random binary search tree?

**Answer:** No. First one must prove a tail bound \(p^h\) for an appropriate object or event in that tree model; node heights do not have independent geometric distributions like in a skip list.

---

For a skip list, a node's height has a geometric tail \(P(L_i\ge h)=p^h\). The maximum height of \(n\) nodes exceeds threshold \(h\) only if at least one node reaches that level, so the union bound gives \(P(H_n\ge h)\le np^h\). Choosing \(h=\lceil\log_{1/p}(n/\delta)\rceil\) guarantees height is less than \(h\) with probability at least \(1-\delta\), and the tail-sum formula gives expectation \(O(\log n)\) for fixed \(p\). This upper bound does not require independence across nodes, even though the exact distribution and lower bound may require that assumption. When applying the result, one must keep the probability model and height convention accurate, and distinguish level count from full search time.
