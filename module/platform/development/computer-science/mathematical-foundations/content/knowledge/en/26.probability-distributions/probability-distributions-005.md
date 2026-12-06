# Hypergeometric distribution and sampling without replacement

## 1. The problem of sampling without replacement

In many situations, we select a number of elements from a finite set and do not return each selected element to the set before the next selection. This selection method is called **sampling without replacement**.

Examples:

- Selecting a number of products from a batch for quality inspection.
- Drawing multiple cards from a deck without returning the drawn cards to the deck.
- Selecting members from a finite group to participate in an activity.
- Sampling records from a database to estimate the number of records belonging to a certain group.

Because selected elements are not returned, the composition of the remaining set changes after each turn. The selections are therefore not independent. The appropriate probability model for the number of elements belonging to the group of interest in the sample is the **hypergeometric distribution**.

## 2. Definition and parameters

Suppose a finite population has:

- \(N\) elements in total.
- \(K\) elements belonging to the group called **success**.
- \(N-K\) remaining elements, called **failure**.
- Randomly select \(n\) elements, without replacement.

Let \(X\) be the number of success elements in the sample. Then \(X\) has a hypergeometric distribution with parameters \(N,K,n\), denoted

\[
\boxed{X\sim\operatorname{Hypergeometric}(N,K,n).}
\]

The parameters must satisfy

\[
N\ge1,\qquad 0\le K\le N,\qquad 0\le n\le N.
\]

The variable \(X\) counts the number of successes, not the order of draws. For instance, when selecting 3 products from a batch, selecting product A first and B second produces the same sample as selecting B first and A second.

The possible domain of values of \(X\) is the integers \(x\) satisfying

\[
\boxed{\max(0,n-(N-K))\le x\le\min(n,K).}
\]

The lower bound arises because one cannot select more than \(N-K\) failure elements. The upper bound arises because the number of successes cannot exceed the number of successes in the population or the number of elements drawn.

## 3. Probability mass function

Each sample of \(n\) distinct elements is equally likely to be selected. The total number of such samples is

\[
\binom{N}{n}.
\]

For a sample to have exactly \(x\) success elements:

1. Choose \(x\) elements from the \(K\) success elements: there are \(\binom Kx\) ways.
2. Choose \(n-x\) elements from the \(N-K\) failure elements: there are \(\binom{N-K}{n-x}\) ways.

By the multiplication rule, the number of satisfying samples is

\[
\binom Kx\binom{N-K}{n-x}.
\]

Dividing by the total number of samples gives the **probability mass function** (PMF):

\[
\boxed{
P(X=x)=
\frac{\binom Kx\binom{N-K}{n-x}}
{\binom Nn}
}
\]

for \(x\) in the defined domain. Outside this domain, \(P(X=x)=0\).

The combinatorial coefficients automatically eliminate cases where there are not enough elements to choose from. For example, if \(x>K\), one cannot choose \(x\) successes; if \(n-x>N-K\), there are not enough failure elements.

### 3.1. Why do the probabilities sum to 1?

Each sample of \(n\) elements is uniquely classified by its number of successes \(x\). Therefore, the sample groups corresponding to different values of \(x\) form a partition of all samples.

The corresponding combinatorial identity is Vandermonde's identity:

\[
\sum_x\binom Kx\binom{N-K}{n-x}
=\binom Nn.
\]

Dividing both sides by \(\binom Nn\), we have

\[
\sum_xP(X=x)=1.
\]

This is an important check when constructing a probability table for a hypergeometric random variable.

## 4. Example: inspecting a product batch

A batch has 12 products, of which 5 are defective and 7 meet standards. Randomly select 4 products for inspection, without replacement. Let \(X\) be the number of defective products in the sample.

We have

\[
N=12,\qquad K=5,\qquad n=4.
\]

Therefore,

\[
X\sim\operatorname{Hypergeometric}(12,5,4).
\]

Domain of values:

\[
\max(0,4-7)\le X\le\min(4,5),
\]

so \(X\in\{0,1,2,3,4\}\).

The probability of having exactly 2 defective products is

\[
\begin{aligned}
P(X=2)
&=\frac{\binom52\binom72}{\binom{12}4}\\
&=\frac{10\cdot21}{495}\\
&=\frac{14}{33}\\
&\approx0.4242.
\end{aligned}
\]

Thus the probability that the sample has exactly 2 defective products is about \(42.42\%\).

We can also construct the entire distribution:

| Defective products \(x\) | Satisfying samples | \(P(X=x)\) |
|---:|---:|---:|
| 0 | \(\binom50\binom74=35\) | \(35/495\) |
| 1 | \(\binom51\binom73=175\) | \(175/495\) |
| 2 | \(\binom52\binom72=210\) | \(210/495\) |
| 3 | \(\binom53\binom71=70\) | \(70/495\) |
| 4 | \(\binom54\binom70=5\) | \(5/495\) |
| **Total** | **495** | **1** |

The probability of having at least one defective product can be computed using the complementary event:

\[
\begin{aligned}
P(X\ge1)
&=1-P(X=0)\\
&=1-\frac{\binom50\binom74}{\binom{12}4}\\
&=1-\frac{35}{495}\\
&=\frac{92}{99}\\
&\approx92.93\%.
\end{aligned}
\]

Using the complementary event often makes the calculation shorter when the problem asks for “at least one” or “having at least one element belonging to the group”.

## 5. Computing expected value

The expected value of a hypergeometric variable is

\[
\boxed{E[X]=n\frac KN.}
\]

The formula can be proved using indicator variables. Label the \(n\) drawn positions and set

\[
I_i=
\begin{cases}
1,&\text{if the item on draw }i\text{ is a success},\\
0,&\text{if the item on draw }i\text{ is a failure}.
\end{cases}
\]

The total number of successes is

\[
X=I_1+I_2+\cdots+I_n.
\]

Each draw position has probability \(K/N\) of receiving a success, so

\[
E[I_i]=\frac KN.
\]

Using the linearity of expectation, without needing the \(I_i\) to be independent:

\[
\begin{aligned}
E[X]
&=E[I_1]+\cdots+E[I_n]\\
&=n\frac KN.
\end{aligned}
\]

**Interpretation.** If the proportion of successes in the population is \(K/N\), the average number of successes in a sample of size \(n\) equals the sample size multiplied by that proportion.

In the product batch example:

\[
E[X]=4\cdot\frac5{12}=\frac53\approx1.67.
\]

This does not mean a specific sample can contain \(1.67\) defective products. The expected value is the long-run average of the number of defects over many samples taken with the same procedure.

## 6. Variance and finite population correction

The variance of the hypergeometric distribution is

\[
\boxed{
\operatorname{Var}(X)
=n\frac KN\left(1-\frac KN\right)
\frac{N-n}{N-1}
}
\]

for \(N>1\).

The factor

\[
\frac{N-n}{N-1}
\]

is called the **finite population correction factor** in the variance formula. It reflects that sampling without replacement makes the selections dependent and makes the variation of the total number of successes smaller than in a sampling-with-replacement model with the same success proportion.

### 6.1. Proof using indicator variables

With \(p=K/N\), we have

\[
\operatorname{Var}(I_i)=p(1-p).
\]

For two distinct draws \(i\ne j\), the probability that both are successes is

\[
P(I_i=1,I_j=1)=\frac{K}{N}\frac{K-1}{N-1}.
\]

Therefore,

\[
\begin{aligned}
\operatorname{Cov}(I_i,I_j)
&=E[I_iI_j]-E[I_i]E[I_j]\\
&=\frac{K(K-1)}{N(N-1)}-\left(\frac KN\right)^2\\
&=-\frac{p(1-p)}{N-1}.
\end{aligned}
\]

The negative covariance shows that after drawing a success element, the proportion of successes in the remaining population decreases.

Since \(X=\sum_{i=1}^nI_i\), the variance of the sum is

\[
\begin{aligned}
\operatorname{Var}(X)
&=\sum_{i=1}^{n}\operatorname{Var}(I_i)
+2\sum_{i<j}\operatorname{Cov}(I_i,I_j)\\
&=np(1-p)+n(n-1)\left(-\frac{p(1-p)}{N-1}\right)\\
&=np(1-p)\frac{N-n}{N-1}.
\end{aligned}
\]

Substituting \(p=K/N\) yields the variance formula.

### 6.2. Computing variance in the example

With \(N=12\), \(K=5\), \(n=4\):

\[
\begin{aligned}
\operatorname{Var}(X)
&=4\cdot\frac5{12}\cdot\frac7{12}
\cdot\frac{12-4}{12-1}\\
&=\frac{70}{99}\\
&\approx0.7071.
\end{aligned}
\]

The standard deviation is

\[
\sigma_X=\sqrt{\frac{70}{99}}\approx0.841.
\]

## 7. Comparing the hypergeometric distribution with the binomial distribution

Both the hypergeometric distribution and the binomial distribution count the number of successes in \(n\) turns. The difference lies in the sampling mechanism.

| Feature | Hypergeometric | Binomial |
|---|---|---|
| Mechanism | Sampling without replacement | Independent trials with fixed success probability |
| Population | Finite, with \(K\) successes in \(N\) elements | Each turn has success probability \(p\) |
| Success probability across turns | Changes based on previous turn outcomes | Stays constant at \(p\) |
| Independence between turns | Not independent | Independent |
| Expected value | \(nK/N\) | \(np\) |
| Variance | \(np(1-p)(N-n)/(N-1)\) | \(np(1-p)\) |

If sampling with replacement from a population where the success proportion is \(p=K/N\), each turn has the same success probability and the turns are independent. Then the number of successes follows a binomial distribution:

\[
X_{\text{binomial}}\sim\operatorname{Binomial}(n,p).
\]

With sampling without replacement, the turns depend on each other. After drawing a success element, the remaining number of successes decreases by one and the remaining total number of elements also decreases by one.

Therefore, one should not automatically use the binomial distribution for problems involving sampling from a finite population.

## 8. When can it be approximated by the binomial distribution?

When the population is very large compared to the sample size, drawing one element changes the success proportion in the remaining population very little. Then, the hypergeometric distribution can be approximated by the binomial distribution with

\[
p=\frac KN.
\]

Specifically, if \(N\) is large and the sampling fraction \(n/N\) is small, we often use

\[
\operatorname{Hypergeometric}(N,K,n)
\approx
\operatorname{Binomial}\left(n,\frac KN\right).
\]

This is an approximation, not an exact equality. How well it fits depends on the population size, sample size, and required accuracy.

The difference can be seen through the variance:

\[
\operatorname{Var}_{\text{hypergeometric}}(X)
=
\operatorname{Var}_{\text{binomial}}(X)
\frac{N-n}{N-1}.
\]

When \(n/N\) is small, the correction factor is close to 1. When drawing a substantial portion of the population, this factor is noticeably smaller than 1 and the binomial distribution can overestimate the degree of variation.

If drawing the entire population, \(n=N\), the number of successes is determined with certainty to equal \(K\), so the variance is 0. The hypergeometric formula gives this result; the binomial model generally does not reflect this.

## 9. Extension: multiple groups in the population

The model can be extended when the population is divided into multiple groups. Suppose there are \(r\) groups, the \(i\)-th group has \(K_i\) elements, and

\[
K_1+\cdots+K_r=N.
\]

Randomly select \(n\) elements without replacement. Let \(X_i\) be the number of elements selected from group \(i\). Then,

\[
X_1+\cdots+X_r=n.
\]

The probability of obtaining exactly \(x_i\) elements from each group is

\[
\boxed{
P(X_1=x_1,\ldots,X_r=x_r)
=
\frac{\prod_{i=1}^{r}\binom{K_i}{x_i}}
{\binom Nn}
}
\]

with \(0\le x_i\le K_i\) and the sum of \(x_i\) equal to \(n\). This is the **multivariate hypergeometric distribution**.

For example, a warehouse has products belonging to three different types. Selecting an inspection batch without replacement and needing to know the number of products selected from each type. The multivariate model allows describing these counts simultaneously.

## 10. Procedure for identifying and solving hypergeometric problems

When encountering a problem counting elements belonging to a group of interest in a sample, check:

1. Is the population finite and divisible into success/failure groups?
2. What is the population size \(N\)?
3. What is the number of success elements \(K\)?
4. What is the sample size \(n\)?
5. Is the sampling done with or without replacement?
6. Does the target success count \(x\) lie within the valid domain?
7. Use the probability mass function for “exactly \(x\)” questions, sum appropriate values for “at most/at least” questions, or use the complementary event if shorter.

If the problem asks for the average number of successes or degree of variation, use

\[
E[X]=n\frac KN
\]

and

\[
\operatorname{Var}(X)
=n\frac KN\left(1-\frac KN\right)\frac{N-n}{N-1}.
\]

Before computing, clearly identify the unit being drawn as element, product, person, or record; do not confuse the number of success elements in the population with the number of success elements in the sample.

## 11. Common mistakes

- **Using binomial for sampling without replacement:** draws are not independent and the success probability changes with the remaining composition.
- **Forgetting to choose the failure part:** the numerator must count both ways to choose successes and ways to choose failures.
- **Confusing draw order with the selected sample:** the combinatorial formula counts unordered sample sets, matching the number of successes in the sample.
- **Ignoring the domain of values:** \(X\) cannot be negative, greater than \(K\), greater than \(n\), or fail to reach at least \(n-(N-K)\).
- **Forgetting the variance correction factor:** hypergeometric variance includes \((N-n)/(N-1)\), reflecting the finite population effect.
- **Treating the approximation as exact:** the binomial distribution is only a reasonable approximation when the sampling fraction is sufficiently small relative to the population.

## 12. Self-check exercises

**Exercise 1.** A box has 10 components, of which 4 are defective. Randomly select 3 components without replacement. Compute the probability of having exactly 1 defective component.

**Exercise 2.** A deck of cards has 52 cards, of which 13 are hearts. Randomly draw 5 cards without replacement. Compute the probability of having exactly 2 hearts.

**Exercise 3.** A batch has \(N=20\) products, of which \(K=6\) are defective. Sample \(n=5\) products without replacement. Compute the expected value and variance of the number of defective products in the sample.

**Exercise 4.** Explain why the variance of the number of successes when sampling without replacement is smaller than the binomial variance with the same \(n\) and \(p=K/N\), when \(1<n<N\).

**Exercise 5.** A population has 100 elements, of which 20 are success elements. Select 5 elements without replacement. State why one might consider approximating the hypergeometric distribution with the binomial distribution with \(p=0.2\).

**Answer check:**

- Exercise 1:

\[
P(X=1)=
\frac{\binom41\binom62}{\binom{10}3}
=\frac{4\cdot15}{120}
=\frac12.
\]

- Exercise 2:

\[
P(X=2)=
\frac{\binom{13}2\binom{39}3}{\binom{52}5}.
\]

- Exercise 3:

\[
E[X]=5\cdot\frac6{20}=1.5,
\]

\[
\operatorname{Var}(X)
=5\cdot0.3\cdot0.7\cdot\frac{15}{19}
=\frac{63}{76}\approx0.829.
\]

- Exercise 4: The success indicators on two different draws have negative covariance. Therefore their sum has a smaller variance than in the independent-draws case; the correction factor \((N-n)/(N-1)\) is less than 1 when \(n>1\).
- Exercise 5: The sampling fraction is \(5/100=5\%\), which is relatively small. The population composition changes little across draws, so the binomial model with \(p=20/100=0.2\) can be a useful approximation if the allowable error tolerance is appropriate.

The hypergeometric distribution accurately describes the number of elements belonging to a group in a sample drawn from a finite population without replacement. The combinatorial formula determines probabilities, while the expected value and variance give the average number of successes and degree of variation; comparing it with the binomial distribution helps select the appropriate model for each sampling mechanism.