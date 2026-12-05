# Joint entropy, conditional entropy, and chain rule

In the **Computer Science Mathematical Foundations** module, information theory quantifies the uncertainty of random variables and the amount of information gained when observing data. **Joint entropy** measures the uncertainty of a pair or tuple of random variables; **conditional entropy** measures the remaining uncertainty when another variable is already known; the **chain rule** decomposes the entropy of multiple variables into a sum of conditional entropies. These tools appear in data compression, communications, machine learning, algorithm analysis, and system design.

## 1. Discrete random variables and distributions

Consider two discrete random variables `X` and `Y`, which can take values in finite or countable sets `𝒳` and `𝒴`. The marginal distribution of `X` is:

```text
p_X(x) = P(X=x)
```

The marginal distribution of `Y` is defined similarly. The joint distribution of the pair `(X,Y)` is:

```text
p_{X,Y}(x,y) = P(X=x, Y=y)
```

The joint distribution must be non-negative and sum to `1` over all pairs of values:

```text
p_{X,Y}(x,y) ≥ 0
Σ_x Σ_y p_{X,Y}(x,y) = 1
```

The marginal distributions are computed by summing the joint distribution over the remaining variable:

```text
p_X(x) = Σ_y p_{X,Y}(x,y)
p_Y(y) = Σ_x p_{X,Y}(x,y)
```

For example, `X` may represent a transmitted bit, while `Y` represents a bit received over a noisy communication channel. The joint distribution describes the probability of each sent/received bit pair; from this we can measure the uncertainty of each variable and the amount of information still missing after observing the other variable.

## 2. Entropy of a random variable

For a discrete random variable `X`, Shannon entropy is defined as:

```text
H(X) = -Σ_x p_X(x) log₂ p_X(x)
```

By convention `0 log₂ 0 = 0`, because a value with probability `0` contributes nothing to entropy. When using base-`2` logarithm, the unit of entropy is the **bit**. If the natural logarithm `ln` is used, the unit is typically called the **nat**.

For a countably infinite support, the sum is understood as the sum of a series of non-negative terms and may equal `+∞`. Algebraic manipulations between multiple entropies are typically written under the assumption that the quantities involved are finite, to avoid indeterminate expressions such as `∞−∞`.

Entropy measures the average uncertainty of `X`, not the value of `X` in a single observation. A variable with a distribution concentrated on one value has low entropy; a variable spread evenly across many values has higher entropy.

### 2.1. Example: a coin

For a fair coin, `X∈{0,1}` and:

```text
P(X=0)=1/2
P(X=1)=1/2
```

Then:

```text
H(X) = -(1/2)log₂(1/2) - (1/2)log₂(1/2)
     = 1 bit
```

We need on average one bit to describe the outcome of a fair coin flip in an ideal coding model.

If the coin is biased with `P(X=1)=0.9` and `P(X=0)=0.1`, then:

```text
H(X) = -0.9log₂(0.9) - 0.1log₂(0.1)
     ≈ 0.469 bit
```

Outcome `1` occurs more frequently so the outcome is less surprising; entropy decreases.

### 2.2. Basic properties

For a random variable with finite support:

- `H(X) ≥ 0`.
- `H(X)=0` if and only if `X` is constant almost surely.
- If `X` has at most `m` values with positive probability, then `H(X)≤log₂ m`.
- Equality in the upper bound holds when `X` is uniformly distributed over exactly `m` values.

Therefore entropy is non-negative and is maximized by the uniform distribution when the number of possible values is fixed.

## 3. Joint entropy

The joint entropy of two discrete random variables `X` and `Y` is defined as:

```text
H(X,Y) = -Σ_x Σ_y p_{X,Y}(x,y) log₂ p_{X,Y}(x,y)
```

We view the pair `(X,Y)` as a random variable taking values in the Cartesian product `𝒳×𝒴`. Thus `H(X,Y)` measures the uncertainty of the entire pair, i.e., the average amount of information needed to describe both values simultaneously.

### 3.1. Example: two independent and fair bits

Let `X` and `Y` be two independent bits, each taking `0` or `1` with probability `1/2`. The four pairs have the same probability `1/4`:

| `X` | `Y` | `P(X,Y)` |
|---:|---:|---:|
| 0 | 0 | `1/4` |
| 0 | 1 | `1/4` |
| 1 | 0 | `1/4` |
| 1 | 1 | `1/4` |

Therefore:

```text
H(X,Y) = -4·(1/4)log₂(1/4)
       = 2 bits
```

Each bit has one bit of entropy, and two independent bits carry a total of two bits of entropy.

### 3.2. Example: two completely dependent variables

Suppose `Y=X` and `X` is a fair bit. Then only two pairs can occur:

```text
P(X=0,Y=0)=1/2
P(X=1,Y=1)=1/2
```

The remaining two pairs have probability `0`. Therefore:

```text
H(X,Y) = -(1/2)log₂(1/2) -(1/2)log₂(1/2)
       = 1 bit
```

Knowing `X` already determines `Y`, so the pair has an uncertainty of one bit instead of two bits. Joint entropy reflects this dependence.

## 4. Conditional entropy

The conditional entropy of `X` given `Y` measures the remaining uncertainty about `X` after observing `Y`. For discrete variables:

```text
H(X|Y) = Σ_y P(Y=y) H(X|Y=y)
```

Where the entropy of the conditional distribution at `Y=y` is:

```text
H(X|Y=y) = -Σ_x P(X=x|Y=y) log₂ P(X=x|Y=y)
```

Only values `y` with `P(Y=y)>0` contribute to the sum. We take the remaining entropy in each case `Y=y`, and then average by the probability of that case occurring.

### 4.1. Example: knowing the load state

Suppose `Y` is the load state of a service (`low` or `high`), while `X` indicates whether there is an error (`1`) or not (`0`). Joint distribution:

| `Y` | `X=0` | `X=1` | Total |
|---|---:|---:|---:|
| Low | 0.45 | 0.05 | 0.50 |
| High | 0.10 | 0.40 | 0.50 |

When load is known to be low:

```text
P(X=1|Y=thấp) = 0.05/0.50 = 0.1
P(X=0|Y=thấp) = 0.9
H(X|Y=thấp) = -0.9log₂(0.9)-0.1log₂(0.1)
            ≈ 0.469 bit
```

When load is known to be high:

```text
P(X=1|Y=cao) = 0.40/0.50 = 0.8
P(X=0|Y=cao) = 0.2
H(X|Y=cao) = -0.2log₂(0.2)-0.8log₂(0.8)
           ≈ 0.722 bit
```

Since both states have probability `0.5`:

```text
H(X|Y) = 0.5·0.469 + 0.5·0.722
       ≈ 0.5955 bit
```

Knowing the load state reduces uncertainty about errors compared to when the state is unknown. However, uncertainty remains because the same load state can lead to both error and non-error outcomes.

## 5. Conditional entropy is asymmetric

In general:

```text
H(X|Y) ≠ H(Y|X)
```

Knowing `Y` may help predict `X` better than knowing `X` helps predict `Y`, or vice versa. The degree of uncertainty reduction depends on the joint distribution.

For example, if `Y` is a classification code completely determined from `X`, yet many values of `X` map to the same value of `Y`, then `H(Y|X)=0` while `H(X|Y)` can be positive.

In the case `Y=X`, both conditional entropies equal `0`. But this is only a special case, not a general rule.

## 6. Chain rule for two variables

The **chain rule** states:

```text
H(X,Y) = H(Y) + H(X|Y)
```

Swapping the roles of the two variables, we also have:

```text
H(X,Y) = H(X) + H(Y|X)
```

Interpretation: to describe the pair `(X,Y)`, we can describe `Y` first, and then describe the remaining information about `X` once `Y` is known. The sum of the two average amounts of information equals the joint entropy of the pair.

### 6.1. Proof of the chain rule

For any pair `(x,y)` with positive probability:

```text
p_{X,Y}(x,y) = p_Y(y) p_{X|Y}(x|y)
```

Substituting into the definition of joint entropy:

```text
H(X,Y)
= -Σ_x Σ_y p(x,y) log₂ p(x,y)
= -Σ_x Σ_y p(x,y) log₂[p_Y(y)p(x|y)]
```

Using `log(ab)=log(a)+log(b)`:

```text
H(X,Y)
= -Σ_x Σ_y p(x,y) log₂ p_Y(y)
  -Σ_x Σ_y p(x,y) log₂ p(x|y)
```

In the first sum, summing over `x` gives `p_Y(y)`; in the second sum, grouping by `y` gives conditional entropy. Therefore:

```text
H(X,Y) = -Σ_y p_Y(y)log₂ p_Y(y)
         -Σ_y p_Y(y)Σ_x p(x|y)log₂ p(x|y)
       = H(Y) + H(X|Y)
```

This is a direct proof from the joint distribution and the conditional distribution.

## 7. Chain rule for multiple variables

For three discrete variables `X,Y,Z`, applying the two-variable rule:

```text
H(X,Y,Z) = H(Z) + H(X,Y|Z)
```

Further decomposing the conditional entropy:

```text
H(X,Y|Z) = H(Y|Z) + H(X|Y,Z)
```

Therefore:

```text
H(X,Y,Z) = H(Z) + H(Y|Z) + H(X|Y,Z)
```

We can change the order of variables and obtain equivalent forms, such as:

```text
H(X,Y,Z) = H(X) + H(Y|X) + H(Z|X,Y)
```

For a sequence of variables `X₁,...,Xₙ`, the general chain rule is:

```text
H(X₁,...,Xₙ)
= H(X₁)
  + H(X₂|X₁)
  + H(X₃|X₁,X₂)
  + ...
  + H(Xₙ|X₁,...,Xₙ₋₁)
```

We describe sequentially: the first variable, and then each subsequent variable given all the variables preceding it.

### 7.1. Example with bit strings

Suppose a source generates a three-bit string `X₁,X₂,X₃`. If the bits are independent and fair:

```text
H(X₁,X₂,X₃) = H(X₁)+H(X₂)+H(X₃)
             = 1+1+1 = 3 bits
```

Because independence keeps the distribution of each bit unchanged when the previous bits are known.

If `X₂=X₁` and `X₃=X₂`, then:

```text
H(X₁,X₂,X₃)
= H(X₁)+H(X₂|X₁)+H(X₃|X₁,X₂)
= 1+0+0
= 1 bit
```

Three positions are emitted, but there is only one independent bit of information; the next two bits are determined by the first bit.

## 8. Joint entropy and conditional entropy in a distribution table

Consider the joint distribution table:

| `X` | `Y` | `p(x,y)` |
|---:|---:|---:|
| 0 | 0 | 0.4 |
| 0 | 1 | 0.1 |
| 1 | 0 | 0.1 |
| 1 | 1 | 0.4 |

Both marginal distributions are balanced:

```text
P(X=0)=P(X=1)=0.5
P(Y=0)=P(Y=1)=0.5
H(X)=H(Y)=1 bit
```

Joint entropy:

```text
H(X,Y)
= -2(0.4log₂0.4) - 2(0.1log₂0.1)
≈ 1.7219 bits
```

When `Y=0` is known, the distribution of `X` is `(0.8,0.2)`; when `Y=1` is known, the distribution is `(0.2,0.8)`. Both have the same binary entropy:

```text
H(X|Y=0)=H(X|Y=1)≈0.7219 bit
H(X|Y)≈0.7219 bit
```

The chain rule is verified:

```text
H(Y)+H(X|Y) = 1 + 0.7219 = 1.7219
```

The result matches `H(X,Y)`. Knowing `Y` reduces the entropy of `X` from `1` down to approximately `0.7219` bits.

## 9. Independence and additivity of entropy

Two discrete variables `X` and `Y` are independent when:

```text
p_{X,Y}(x,y)=p_X(x)p_Y(y)
```

Under independence, the joint entropy equals the sum of the marginal entropies:

```text
H(X,Y)=H(X)+H(Y)
```

Substituting into the chain rule:

```text
H(X|Y)=H(X)
H(Y|X)=H(Y)
```

Information about one variable does not change the distribution of the other, so it does not reduce its entropy.

The converse also holds for discrete variables: if `H(X|Y)=H(X)` then `X` and `Y` are independent (ignoring conditioning values with probability `0`).

## 10. Knowing more information does not increase average entropy

An important property of entropy is:

```text
H(X|Y) ≤ H(X)
```

On average, knowing `Y` does not increase the uncertainty about `X`. Equality holds when `X` and `Y` are independent.

We can interpret this through **mutual information**:

```text
I(X;Y) = H(X) - H(X|Y)
       = H(Y) - H(Y|X)
       = H(X)+H(Y)-H(X,Y)
```

`I(X;Y)` measures the average amount of information that `Y` provides about `X` (and equals the amount of information `X` provides about `Y`). For discrete variables, `I(X;Y)≥0`; it equals `0` if and only if the two variables are independent.

One must not infer that any specific observation reduces entropy. An individual value `y` can cause `H(X|Y=y)` to be larger or smaller than `H(X)`. The inequality above concerns the average over all values of `Y`.

## 11. Conditional entropy given multiple variables

For three variables `X,Y,Z`, the conditional entropy given the pair `(Y,Z)` is:

```text
H(X|Y,Z) = Σ_y Σ_z P(Y=y,Z=z) H(X|Y=y,Z=z)
```

Knowing an additional variable does not increase average conditional entropy:

```text
H(X|Y,Z) ≤ H(X|Y)
```

This is a form of repeated conditioning. It states that additional information `Z` cannot cause the average uncertainty about `X` to increase when `Y` is already known.

Conditional chain rule:

```text
H(X,Y|Z) = H(X|Z) + H(Y|X,Z)
         = H(Y|Z) + H(X|Y,Z)
```

We can decompose a pair of variables given a third variable, similarly to the unconditional chain rule.

## 12. Entropy bounds for variables and pairs of variables

If `X` has support consisting of at most `m` values, then:

```text
0 ≤ H(X) ≤ log₂ m
```

For the pair `(X,Y)` with at most `m·n` pairs of values:

```text
H(X,Y) ≤ log₂(mn) = log₂m + log₂n
```

The chain rule and non-negativity of conditional entropy give:

```text
H(X,Y) = H(Y)+H(X|Y) ≥ H(Y)
H(X,Y) ≥ H(X)
```

Thus the joint entropy is not smaller than the entropy of each component variable. If the two variables are independent, the joint entropy equals the sum; if dependent, the joint entropy can be smaller than that sum.

## 13. Entropy and data coding

Entropy is connected to average code length. For a discrete source with probability `p(x)`, the self-information of outcome `x` is:

```text
I(x) = -log₂ p(x)
```

A rare outcome has larger self-information than a common outcome. Entropy is the expectation of self-information:

```text
H(X) = E[-log₂ p_X(X)]
```

In lossless coding using prefix codes, entropy is a lower bound for average code length; good codes can approach this bound when encoding sufficiently long blocks.

When encoding `X` after `Y` is already known, the average number of additional bits needed can be related to `H(X|Y)`. This is the basis of compression with side information, such as compressing data based on a previous frame or based on a known state.

Entropy does not directly tell us the length of every specific code. Coding bounds also depend on decoding requirements, code structure, and whether single symbols or blocks of symbols are encoded.

## 14. Applications in computer science

**Data compression:** the entropy of a source estimates a lower bound on the average number of bits needed to represent data losslessly. Conditional entropy helps model the new information after previous data is known.

**Noisy communications:** joint entropy and conditional entropy describe the relationship between sent bits and received bits. If the received bit is nearly determined given the sent bit, `H(Y|X)` is small; if noise is large, the remaining uncertainty is higher.

**Machine learning:** entropy measures the impurity of labels in a dataset. When splitting a node in a decision tree by attribute `Y`, the reduction in entropy can be used as a criterion for selecting the split.

**Algorithm analysis:** the chain rule allows decomposing the amount of information across steps or input components. It also helps reason about the number of bits needed to describe states and outcomes.

**Security:** entropy can describe the uncertainty of a key or secret, but average Shannon entropy does not replace all security concepts. For secrets where worst-case guessability needs to be measured, min-entropy may be more appropriate.

## 15. Example: information gain in decision trees

Suppose label `X` is `error` or `no error`, with equal probabilities. Then:

```text
H(X)=1 bit
```

An attribute `Y` splits the data into two groups. If after knowing `Y`, the probability of error in each group is `0.1` or `0.9` and the two groups have equal probability, the conditional entropy is:

```text
H(X|Y)=H_b(0.1)≈0.469 bit
```

The information gain is:

```text
IG(X;Y)=H(X)-H(X|Y)
        ≈ 1-0.469
        = 0.531 bit
```

Attribute `Y` helps reduce the average uncertainty about the label by approximately `0.531` bits. If `Y` is independent of `X`, the information gain equals `0`.

## 16. Distinguishing joint entropy, conditional entropy, and mutual information

| Quantity | Formula | Meaning |
|---|---|---|
| Entropy | `H(X)` | Average uncertainty of `X` |
| Joint entropy | `H(X,Y)` | Uncertainty of the entire pair |
| Conditional entropy | `H(X|Y)` | Remaining uncertainty about `X` when `Y` is known |
| Mutual information | `I(X;Y)=H(X)-H(X|Y)` | Reduction in entropy of `X` from knowing `Y` |

Do not confuse `H(X,Y)` with `H(X|Y)`: joint entropy describes the entire pair, whereas conditional entropy only describes the unknown part of `X` given `Y`.

## 17. Common mistakes

1. **Confusing entropy with probability:** entropy is a weighted sum of log probabilities, not the probability of an event.
2. **Forgetting the convention `0 log 0=0`:** values with probability `0` do not contribute to the sum.
3. **Using the wrong logarithm base:** base-`2` log gives bits; natural log gives nats.
4. **Confusing the joint distribution with the product of marginals:** `p(x,y)=p_X(x)p_Y(y)` holds only when the two variables are independent.
5. **Assuming joint entropy always equals the sum of marginal entropies:** true only when the two variables are independent.
6. **Thinking conditional entropy is symmetric:** in general `H(X|Y)` differs from `H(Y|X)`.
7. **Thinking knowing a specific value always reduces entropy:** the inequality holds for the average conditional entropy.
8. **Confusing `H(X|Y)` with `H(X,Y)`:** one quantity is the remaining uncertainty, the other is the uncertainty of the whole pair.
9. **Forgetting weights in conditional entropy:** one must average according to `P(Y=y)`.
10. **Applying the chain rule while dropping conditions:** subsequent terms must condition on all variables that appeared earlier.
11. **Thinking entropy equals `log₂ m` for every distribution:** the upper bound is reached when the distribution is uniform over `m` values.
12. **Using Shannon entropy as the sole measure for security:** some problems require min-entropy or other criteria.
13. **Confusing discrete entropy with differential entropy:** differential entropy of continuous variables has different properties and can be negative.

## 18. Procedure for computing entropy from a distribution table

1. Write down the joint distribution table `p_{X,Y}(x,y)` and check that the sum is `1`.
2. Sum across rows/columns to compute the marginal distributions `p_X(x)` and `p_Y(y)`.
3. Compute `H(X)` and `H(Y)` from the marginal distributions.
4. Compute `H(X,Y)` by summing over cells with positive probability.
5. Compute `P(X=x|Y=y)=p(x,y)/p_Y(y)` for each `y` with positive probability.
6. Compute `H(X|Y=y)` in each case.
7. Take the average `H(X|Y)=Σ_y p_Y(y)H(X|Y=y)`.
8. Check the chain rule `H(X,Y)=H(Y)+H(X|Y)`.
9. If needed to measure the amount of information `Y` provides about `X`, compute `I(X;Y)=H(X)-H(X|Y)`.
10. Check the bounds: entropy is non-negative, `H(X|Y)≤H(X)` and `H(X,Y)≥H(X)`.

## 19. Self-check

1. How is Shannon entropy of a discrete variable defined? `H(X)=-Σ_x p(x)log₂p(x)`.
2. What is the unit of entropy when using base-`2` logarithm? Bit.
3. When does entropy equal `0`? When the variable is constant almost surely.
4. When does entropy reach `log₂m` if the support has `m` values? When the distribution is uniform over those values.
5. What does joint entropy `H(X,Y)` measure? The average uncertainty of the pair of variables.
6. What does conditional entropy `H(X|Y)` measure? The remaining uncertainty about `X` after knowing `Y`.
7. What is the chain rule for two variables? `H(X,Y)=H(Y)+H(X|Y)`.
8. What is the chain rule for three variables? `H(X,Y,Z)=H(X)+H(Y|X)+H(Z|X,Y)`.
9. If `X` and `Y` are independent, what does joint entropy equal? `H(X,Y)=H(X)+H(Y)`.
10. Is `H(X|Y)=H(Y|X)`? No, in general the two quantities are different.
11. How is mutual information computed? `I(X;Y)=H(X)-H(X|Y)`.
12. Why is `H(X|Y)≤H(X)`? Because information about `Y` does not increase average entropy; the difference is the non-negative mutual information.
13. When knowing `Y`, can the entropy of `X` increase in a specific case? Yes; the inequality applies only to the average over all values of `Y`.
14. In decision trees, what does information gain represent? The reduction in average entropy of the label after splitting on an attribute.

Joint entropy describes the uncertainty of multiple variables simultaneously; conditional entropy describes the remaining uncertainty when some variables are already known. The chain rule combines these two concepts into a sequential decomposition, allowing the entropy of a tuple of variables to be computed as the entropy of the first variable plus the subsequent conditional entropies. When solving problems, start from the joint distribution, compute the marginal and conditional distributions, and then use the chain rule to verify the result.
