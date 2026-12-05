# Conditional expectation and the law of total expectation

In the **Computer Science Mathematical Foundations** module, expectation describes the average value of a random quantity, while **conditional expectation** describes the average value when we already know partial information about the trial. The two concepts combine into the law of iterated expectations (also called the law of total expectation): one can compute the overall expectation by computing the expectation in each case and then averaging according to the probabilities of those cases. This rule is very useful when analyzing randomized algorithms, multi-stage systems, request counts, and state-dependent costs.

## 1. Review of expectation

For a discrete random variable `X` with PMF `p_X(x)`, the expectation is defined by:

```text
E[X] = Σ_x x P(X=x)
```

For a continuous random variable with density `f_X(x)`, if the integral converges appropriately:

```text
E[X] = ∫_{-∞}^{∞} x f_X(x) dx
```

Expectation is a weighted average by probability. It is not necessarily a value that the random variable can take. For example, the outcome of a fair die is `1,...,6`, yet the expectation equals `3.5`.

When we gain additional information, the distribution of `X` may change. Conditional expectation gives the average of `X` after updating with that information.

## 2. Expectation given that an event occurs

Let event `A` satisfy `P(A)>0` and let `X` be an integrable random variable. The expectation of `X` given that `A` occurs is defined as:

```text
E[X | A] = E[X · 1_A] / P(A)
```

Where `1_A` is the indicator variable of `A`: equal to `1` if `A` occurs and `0` if `A` does not occur.

For discrete `X`, the equivalent formula is:

```text
E[X | A] = Σ_x x P(X=x | A)
```

We only take the average over the outcomes that are still possible after knowing `A` is true, with the corresponding conditional probabilities.

### 2.1. Example with a die

Roll a fair die and let `X` be the number of dots appearing. Let `A` be the event "outcome is greater than 3":

```text
A = {4,5,6}
P(A) = 3/6 = 1/2
```

Given that `A` occurs, the three outcomes `4,5,6` are equally likely. Therefore:

```text
E[X | A] = (4+5+6)/3 = 5
```

Whereas the original expectation is:

```text
E[X] = (1+2+3+4+5+6)/6 = 3.5
```

The information "number of dots greater than 3" changes the distribution that we use to compute the average.

## 3. Conditional expectation given a random variable

We often know the value of a random variable `Y` instead of knowing only a single event. For discrete `Y` and `P(Y=y)>0`, define:

```text
E[X | Y=y] = Σ_x x P(X=x | Y=y)
```

This is a number corresponding to the specific value `y`.

When it is not yet known which value `Y` takes, the expression:

```text
E[X | Y]
```

is a **random variable**: it takes the value `E[X|Y=y]` when `Y=y`. If we set `g(y)=E[X|Y=y]`, then:

```text
E[X | Y] = g(Y)
```

Therefore, one must distinguish:

- `E[X|Y=y]`: an average value when `Y=y` is known.
- `E[X|Y]`: the random variable recording the average value corresponding to the actual information about `Y`.

### 3.1. Computing from the joint distribution

If `X,Y` are discrete and the joint PMF `p_{X,Y}(x,y)` is known, we have:

```text
P(X=x | Y=y) = P(X=x,Y=y) / P(Y=y)
```

for `P(Y=y)>0`. Therefore:

```text
E[X | Y=y]
= Σ_x x P(X=x,Y=y) / P(Y=y)
```

We can also write `P(X=x,Y=y)=P(X=x|Y=y)P(Y=y)` to convert between joint probability and conditional probability.

### 3.2. Example with a joint distribution table

Suppose `Y` is the load state of a service, taking two values `low` and `high`. `X` is the number of failed requests in a time interval. Given the joint distribution:

| State `Y` | `X=0` | `X=1` | `X=2` | Total |
|---|---:|---:|---:|---:|
| Low | 0.40 | 0.10 | 0.00 | 0.50 |
| High | 0.10 | 0.20 | 0.20 | 0.50 |

When load is known to be low:

```text
E[X | Y=thấp]
= (0·0.40 + 1·0.10 + 2·0.00) / 0.50
= 0.2
```

When load is known to be high:

```text
E[X | Y=cao]
= (0·0.10 + 1·0.20 + 2·0.20) / 0.50
= 1.2
```

Therefore `E[X|Y]` equals `0.2` when load is low and equals `1.2` when load is high. It is a random variable depending on state `Y`.

The unconditional expectation is:

```text
E[X] = 0·0.50 + 1·0.30 + 2·0.20 = 0.7
```

We will see that the value `0.7` is also obtained by averaging the two conditional expectations weighted by the probability of each state.

## 4. Conditional expectation in the continuous case

If `X,Y` have joint density `f_{X,Y}(x,y)` and marginal density `f_Y(y)>0`, the conditional density is:

```text
f_{X|Y}(x|y) = f_{X,Y}(x,y) / f_Y(y)
```

The conditional expectation at `Y=y` is computed by the integral:

```text
E[X | Y=y] = ∫_{-∞}^{∞} x f_{X|Y}(x|y) dx
```

For continuous variables, the probability `P(Y=y)` at a point is usually `0`, so one cannot directly use the ratio `P(X=x,Y=y)/P(Y=y)` as in the discrete case. We use the conditional density or conditional distribution.

If we set `g(y)=E[X|Y=y]`, then the law of iterated expectations takes the integral form:

```text
E[X] = ∫_{-∞}^{∞} g(y) f_Y(y) dy
```

This expression averages the conditional expectations with respect to the density of `Y`.

## 5. Law of iterated expectations

The **law of iterated expectations**, also known as the **law of total expectation**, states:

```text
E[E[X | Y]] = E[X]
```

If `Y` is discrete, the equivalent formula is:

```text
E[X] = Σ_y E[X | Y=y] P(Y=y)
```

Meaning: partition the outcomes into groups according to the value of `Y`, compute the average of `X` within each group, and then average those results weighted by the group probabilities.

### 5.1. Proof for discrete variables

Start from the definition:

```text
E[E[X|Y]]
= Σ_y E[X|Y=y] P(Y=y)
```

Substitute the expression for conditional expectation:

```text
= Σ_y [Σ_x x P(X=x|Y=y)] P(Y=y)
```

Use the multiplication rule of probability:

```text
P(X=x|Y=y)P(Y=y) = P(X=x,Y=y)
```

We obtain:

```text
E[E[X|Y]]
= Σ_y Σ_x x P(X=x,Y=y)
= Σ_x x Σ_y P(X=x,Y=y)
= Σ_x x P(X=x)
= E[X]
```

In the last step, we sum the joint probability over all values of `Y` to obtain the marginal distribution of `X`.

### 5.2. Application to the load state example

In the previous example:

```text
P(Y=thấp) = 0.5
P(Y=cao) = 0.5
E[X|Y=thấp] = 0.2
E[X|Y=cao] = 1.2
```

Therefore:

```text
E[X] = 0.2·0.5 + 1.2·0.5 = 0.7
```

The result matches the direct calculation from the marginal distribution of `X`.

## 6. Total expectation over a partition

The law of iterated expectations can be stated using a finite partition of the sample space. Suppose `A₁,...,Aₙ` are pairwise disjoint, their union equals `Ω`, and `P(Aᵢ)>0`. Then:

```text
E[X] = Σᵢ P(Aᵢ) E[X | Aᵢ]
```

Each `Aᵢ` is a possible case. The formula does not require the events to have equal probability; each conditional expectation is multiplied by the probability of the corresponding case.

For example, a system has three operating modes:

| Mode | Probability | Expected processing minutes when in that mode |
|---|---:|---:|
| Normal | 0.7 | 2 |
| High load | 0.2 | 5 |
| Backup | 0.1 | 8 |

Expected processing time:

```text
E[T] = 0.7·2 + 0.2·5 + 0.1·8
     = 1.4 + 1.0 + 0.8
     = 3.2 phút
```

This is a common calculation when a system has multiple states or multiple execution branches.

## 7. Iterated expectation across multiple levels of information

Sometimes we have multiple levels of information. For example, knowing server region `R`, and then knowing the exact server `S` in that region. We can compute the conditional expectation at the detailed level first, and then average back over the coarser information.

If `Y` and `Z` are discrete random variables, the iterated rule states:

```text
E[E[X | Y,Z] | Y] = E[X | Y]
```

We can understand this as follows:

1. `E[X|Y,Z]` is the expectation after knowing both pieces of information `Y` and `Z`.
2. When keeping only information `Y`, we average these values according to the conditional distribution of `Z` given `Y`.
3. The result is precisely the expectation conditioned only on `Y`.

Example: `Y` is the deployment region (`A` or `B`), `Z` is the server in the region, and `X` is the latency. We can compute the expected latency for each server, and then average according to the probability of selecting a server in each region to obtain `E[X|Y]`.

### 7.1. General form with nested information sets

In advanced probability, information is represented by sigma-algebras. If `H` is coarser information and `G` contains all information of `H` together with additional detailed information (`H ⊆ G`), then:

```text
E[E[X | G] | H] = E[X | H]
```

This is the general form of the law of iterated expectations: after computing the expectation with detailed information, averaging according to coarser information brings us back to the conditional expectation given the coarser information.

We do not need to manipulate sigma-algebras directly in basic discrete examples; we can think of them as levels of information or nested partitions.

## 8. Some important properties of conditional expectation

For integrable random variables and appropriate conditions, conditional expectation satisfies the following properties.

### 8.1. Linearity

For constants `a,b`:

```text
E[aX+bY | Z] = aE[X|Z] + bE[Y|Z]
```

In particular:

```text
E[X+Y | Z] = E[X|Z] + E[Y|Z]
```

It is not necessary to assume `X` and `Y` are independent.

### 8.2. Taking out what is known

If `g(Y)` is a quantity determined by the information `Y`, then:

```text
E[g(Y)X | Y] = g(Y) E[X | Y]
```

For example, when the number of tasks `N` is known, if each task has random cost `Cᵢ`, we can pull `N` outside the conditional expectation when the conditioning and model structure allow it.

### 8.3. Order preservation

If `X≤W` almost surely, then:

```text
E[X|Y] ≤ E[W|Y]
```

If `X≥0`, then `E[X|Y]≥0` almost surely.

### 8.4. Variable already known when conditioning

If `X` is a function of `Y`, meaning `X=h(Y)`, then knowing `Y` means we already know `X`:

```text
E[X | Y] = X
```

### 8.5. Independence

If `X` is independent of `Y`, then information about `Y` does not change the distribution of `X`, therefore:

```text
E[X | Y] = E[X]
```

Conversely, the equality of conditional expectation to expectation is not sufficient to conclude that `X` and `Y` are independent; two variables can be dependent yet have the same conditional mean.

## 9. Application example: random number of tasks and cost per task

A program processes a random number of tasks `N`. Suppose:

- `N` is the number of tasks to process.
- `Cᵢ` is the cost of processing the `i`-th task.
- For each task, the conditional expected cost given `N` equals `μ` and does not depend on the value of `N`.
- Total cost is `T=Σ_{i=1}^{N} Cᵢ`.

When `N=n` is known, linearity of expectation gives:

```text
E[T | N=n] = nμ
```

Therefore:

```text
E[T | N] = Nμ
E[T] = E[E[T|N]]
     = E[Nμ]
     = μ E[N]
```

For example, if the average number of tasks is `E[N]=20` and the average cost per task is `μ=3 ms`, then:

```text
E[T] = 20 × 3 = 60 ms
```

This equality does not require the costs `Cᵢ` to be independent of each other in order to add expectations. What matters is that the conditional expectation of each cost given `N` equals `μ` by the stated assumption. If the cost per task varies with the number of tasks or the system state, the appropriate conditional expectation value must be used.

## 10. Application example: randomized algorithm with two branches

An algorithm chooses one of two strategies:

- Strategy `A` with probability `0.8`, having expected number of comparisons `10` once chosen.
- Strategy `B` with probability `0.2`, having expected number of comparisons `40` once chosen.

Let `C` be the number of comparisons and `S` be the chosen strategy. Then:

```text
E[C] = E[E[C|S]]
     = 0.8·10 + 0.2·40
     = 8 + 8
     = 16
```

We do not need to construct the full distribution of `C` if the goal is only the expectation. We only need to know the probability of each branch and the expected cost within each branch.

This is a common technique when analyzing randomized algorithms: conditioning on the first choice, pivot, input structure, or intermediate state.

## 11. Example with a mixture distribution

Suppose a random variable `X` is generated according to two modes:

- Choose mode `A` with probability `α`.
- Choose mode `B` with probability `1−α`.

In mode `A`, `E[X|A]=μ_A`; in mode `B`, `E[X|B]=μ_B`. The overall expectation is:

```text
E[X] = α μ_A + (1-α) μ_B
```

For example, response time has expectation `100 ms` in cache hit mode and `500 ms` in cache miss mode. If the cache hit probability is `0.9`, then:

```text
E[T] = 0.9·100 + 0.1·500
     = 90 + 50
     = 140 ms
```

The average value depends on the proportion of occurrence of each mode. If the cache hit rate changes, the overall expectation also changes even though the conditional performance of each mode remains unchanged.

## 12. Distinguishing conditional expectation and expectation of a conditioned variable

The following expressions have different meanings:

| Expression | Meaning |
|---|---|
| `E[X]` | Expectation before knowing additional information |
| `E[X|A]` | Expectation given that event `A` occurs; it is a number |
| `E[X|Y=y]` | Expectation given that `Y` takes value `y`; it is a number |
| `E[X|Y]` | Random variable depending on the actual value of `Y` |
| `E[E[X|Y]]` | Expectation of the conditional expectation random variable; equals `E[X]` |

A common mistake is treating `E[X|Y]` as a constant. It is only a constant if the conditional expectation does not depend on the value `Y` (for instance, in the case where `X` is independent of `Y`).

## 13. How to use the law of iterated expectations to solve problems

When the expression `E[X]` is difficult to compute directly, look for a variable `Y` or a partition that makes conditional calculation simpler:

1. Identify the quantity `X` whose expectation is needed.
2. Choose information `Y` that splits the problem into easy-to-analyze cases.
3. Compute `P(Y=y)` for each value `y`.
4. Compute `E[X|Y=y]` in each case.
5. Take the weighted average:

```text
E[X] = Σ_y E[X|Y=y] P(Y=y)
```

6. Check that the cases cover the entire sample space and the probabilities sum to `1`.
7. If there are multiple layers of information, apply the iterated rule from the detailed layer back to the general layer.

Choosing an appropriate conditioning variable is often the most creative part. A good conditioning variable simplifies the remaining structure, such as fixing the number of tasks, the initial state, or the branch that the algorithm chooses.

## 14. Common mistakes

1. **Confusing `E[X|Y=y]` with `E[X|Y]`:** the first expression is a number; the second expression is a random variable.
2. **Forgetting probability weights:** one must not take an unweighted average of conditional expectations if the cases have different probabilities.
3. **Considering only some cases:** the partition must cover the entire sample space.
4. **Overlapping cases:** if using the sum formula over a partition, the cases must be pairwise disjoint.
5. **Conditioning on a zero-probability event using the ratio formula:** `E[X|A]` by basic definition requires `P(A)>0`; the continuous case requires an appropriate conditional distribution.
6. **Assuming conditional expectation is always smaller than the original expectation:** it can be larger or smaller depending on the known information.
7. **Using independence when unproved:** the formula `E[X|Y]=E[X]` requires the independence assumption (or corresponding sufficient condition).
8. **Thinking `E[X|Y]=E[X]` proves independence:** equality of expectations is not enough to determine the entire conditional distribution.
9. **Confusing the law of iterated expectations with the law of total variance:** iterated expectations states `E[E[X|Y]]=E[X]`; total variance is a different formula.
10. **Ignoring integrability:** finite expectation formulas require existence of expectation, such as `E[|X|]<∞`.
11. **For continuous variables, dividing by point probability:** usually `P(Y=y)=0`; one must use conditional density or conditional distribution.
12. **Assuming cost per task has a fixed expectation:** if cost depends on `N` or the state, that dependence must be preserved in the conditional expectation.

## 15. Self-check

1. How is `E[X|A]` defined when `P(A)>0`? Answer: `E[X·1_A]/P(A)`.
2. What kind of quantity is `E[X|Y=y]`? A number, corresponding to the information `Y=y`.
3. What kind of quantity is `E[X|Y]`? A random variable that is a function of the information `Y`.
4. What does the law of iterated expectations state? `E[E[X|Y]]=E[X]`.
5. If `Y` is discrete, what is the law of total expectation formula? `E[X]=Σ_y E[X|Y=y]P(Y=y)`.
6. Why must `E[X|Y=y]` be multiplied by `P(Y=y)`? Because each case contributes according to its probability of occurrence.
7. If `X` is independent of `Y`, what does `E[X|Y]` equal? Equal to `E[X]` almost surely.
8. If `X=h(Y)`, what does `E[X|Y]` equal? Equal to `X` almost surely.
9. Do `X` and `Y` need to be independent to use the law of iterated expectations? No.
10. If `T` is the total cost of `N` tasks and `E[T|N]=Nμ`, what does `E[T]` equal? `μE[N]`.
11. When `Y` is continuous, can one directly use `P(X=x,Y=y)/P(Y=y)`? No; conditional density is usually needed because the probability at a single point is `0`.
12. What does the rule `E[E[X|Y,Z]|Y]=E[X|Y]` interpret? Averaging the conditional expectation given detailed information `Y,Z` while keeping only information `Y` returns the expectation conditioned on `Y`.

Conditional expectation helps compute averages after knowing partial information; the law of iterated expectations allows returning to the overall expectation by averaging the conditional cases according to their probabilities. When solving problems, choose conditioning information that makes each case easy to compute, ensure the cases form a partition, and keep the probability weights accurate.
