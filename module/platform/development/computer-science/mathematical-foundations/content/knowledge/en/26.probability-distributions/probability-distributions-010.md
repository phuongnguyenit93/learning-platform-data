# Multinomial distribution and multi-category outcomes

In many experiments, each execution can produce one of multiple categories of outcomes. A request can be processed successfully, fail, or be rejected; a product can belong to one of several quality groups; a packet can be classified into multiple states. When repeating the experiment multiple times and focusing on the number of occurrences of each category, the **multinomial distribution** is an appropriate probability model.

The multinomial distribution extends the binomial distribution from two outcome categories to \(r\) categories. It combines two ideas: each independent trial has the same probabilities for each category, and the multinomial coefficient counts the number of different orderings that produce the same tuple of counts.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. The multinomial distribution supports modeling multiple mutually exclusive states, analyzing event frequencies, software testing, and classification problems.

## 1. Multi-category outcome model

Consider an experiment repeated \(n\) times. Each trial:

1. Produces exactly one of \(r\) outcome categories.
2. Has the same probability \(p_i\) of producing category \(i\), for \(i=1,\ldots,r\).
3. Is independent of the other trials.

The probabilities satisfy:

\[
p_i\geq0,\qquad \sum_{i=1}^{r}p_i=1.
\]

Let \(X_i\) be the number of times category \(i\) appears in \(n\) trials. Then:

\[
X_1+X_2+\cdots+X_r=n.
\]

The vector:

\[
\mathbf X=(X_1,X_2,\ldots,X_r)
\]

is the vector counting the number of occurrences of each category.

We write:

\[
\boxed{\mathbf X\sim\operatorname{Multinomial}(n;p_1,\ldots,p_r).}
\]

### Example of outcome categories

A system processes 100 requests. Each request is classified into exactly one of three states:

- Success: probability \(p_1=0.90\).
- Client-side error: probability \(p_2=0.06\).
- Server-side error: probability \(p_3=0.04\).

Let \(X_1,X_2,X_3\) be the numbers of requests belonging to the three states, respectively. We have:

\[
X_1+X_2+X_3=100.
\]

The multinomial distribution describes the probability of every count tuple summing to 100, such as \((90,6,4)\) or \((92,5,3)\).

The model is only appropriate if each request has the same state probabilities and outcomes between requests are independent. If system load causes error probabilities to vary over time or requests influence one another, another model or additional assumptions are needed.

## 2. Multinomial probability formula

Given non-negative integers \(x_1,\ldots,x_r\) satisfying:

\[
x_1+x_2+\cdots+x_r=n.
\]

The probability that the first category appears exactly \(x_1\) times, the second category appears exactly \(x_2\) times, ..., and the \(r\)-th category appears exactly \(x_r\) times is:

\[
\boxed{
P(X_1=x_1,\ldots,X_r=x_r)
=
\frac{n!}{x_1!x_2!\cdots x_r!}
\prod_{i=1}^{r}p_i^{x_i}.
}
\]

Written in full:

\[
P(\mathbf X=\mathbf x)
=
\frac{n!}{x_1!\cdots x_r!}
p_1^{x_1}\cdots p_r^{x_r}.
\]

The coefficient:

\[
\binom{n}{x_1,\ldots,x_r}
=\frac{n!}{x_1!\cdots x_r!}
\]

is called the **multinomial coefficient**. It counts the number of ways to arrange \(n\) positions into \(r\) categories with fixed counts.

If the \(x_i\) are not non-negative integers or their sum differs from \(n\), the probability of that tuple equals 0. If \(p_i=0\), category \(i\) cannot appear; any tuple with \(x_i>0\) also has probability 0. When \(p_i=0\) and \(x_i=0\), the factor \(p_i^{x_i}\) is understood as 1 in this formula.

## 3. Why does the formula have the multinomial coefficient?

First, consider a specific outcome sequence having exactly \(x_i\) occurrences of category \(i\). Because the trials are independent and the probability of each category is constant, the probability of that sequence is:

\[
p_1^{x_1}p_2^{x_2}\cdots p_r^{x_r}.
\]

However, there are many different ordering sequences that produce the same count tuple \((x_1,\ldots,x_r)\). The number of those sequences is:

\[
\binom{n}{x_1,\ldots,x_r}
=\frac{n!}{x_1!\cdots x_r!}.
\]

We can count by choosing positions for each category:

1. Choose \(x_1\) out of \(n\) positions for category 1.
2. Choose \(x_2\) out of the remaining \(n-x_1\) positions for category 2.
3. Continue until the last category.

The number of ways is:

\[
\binom{n}{x_1}
\cdot\binom{n-x_1}{x_2}
\cdots
=\frac{n!}{x_1!\cdots x_r!}.
\]

Sequences with different orderings are disjoint outcomes, so summing their probabilities gives:

\[
P(\mathbf X=\mathbf x)
=
\frac{n!}{x_1!\cdots x_r!}
\prod_{i=1}^{r}p_i^{x_i}.
\]

Thus, the formula consists of the probability of one specific sequence multiplied by the number of sequences having the same frequencies.

## 4. Examples computing probabilities

An independent trial has three outcome categories A, B, C with probabilities:

\[
p_A=0.5,\qquad p_B=0.3,\qquad p_C=0.2.
\]

Perform 10 trials. Compute the probability that A appears 5 times, B appears 3 times, and C appears 2 times.

We have:

\[
(X_A,X_B,X_C)=(5,3,2).
\]

Multinomial coefficient:

\[
\frac{10!}{5!\,3!\,2!}=2520.
\]

Probability of a specific sequence having these counts:

\[
0.5^5\cdot0.3^3\cdot0.2^2.
\]

Therefore:

\[
\begin{aligned}
P(X_A=5,X_B=3,X_C=2)
&=2520(0.5)^5(0.3)^3(0.2)^2\\
&=0.08505.
\end{aligned}
\]

The probability is approximately \(8.505\%\).

### Second example

Perform 4 trials with three outcome categories having probabilities \(0.5\), \(0.3\), \(0.2\). The probability of the count tuple \((2,1,1)\) is:

\[
\begin{aligned}
P(2,1,1)
&=\frac{4!}{2!\,1!\,1!}
(0.5)^2(0.3)(0.2)\\
&=12\cdot0.25\cdot0.3\cdot0.2\\
&=0.18.
\end{aligned}
\]

There are 12 different sequences that produce two A's, one B, and one C.

## 5. Total probability equals 1

The multinomial distribution is a valid probability distribution. We can verify this using the multinomial theorem:

\[
\begin{aligned}
&\sum_{\substack{x_1+\cdots+x_r=n\\x_i\geq0}}
\frac{n!}{x_1!\cdots x_r!}
\prod_{i=1}^{r}p_i^{x_i}\\
&=(p_1+\cdots+p_r)^n\\
&=1^n=1.
\end{aligned}
\]

The sum is taken over all non-negative integer tuples summing to \(n\). Each tuple describes one allocation of frequencies across categories; all those tuples cover every possible outcome.

## 6. Relationship with the binomial distribution

The binomial distribution is a special case of the multinomial distribution when there are only two outcome categories.

If each trial has:

- Success with probability \(p\).
- Failure with probability \(1-p\).

and \(X\) is the number of successes in \(n\) trials, then:

\[
P(X=k)=\binom{n}{k}p^k(1-p)^{n-k}.
\]

This is precisely the multinomial distribution with \(r=2\):

\[
(X_1,X_2)\sim
\operatorname{Multinomial}(n;p,1-p),
\]

where \(X_1=X\) and \(X_2=n-X\).

### Merging multiple categories into two groups

Suppose there are \(r\) outcome categories. Merge a subset of categories \(S\) into the first group and the remaining categories into the second group. The total number of occurrences in group \(S\):

\[
X_S=\sum_{i\in S}X_i
\]

follows a binomial distribution:

\[
\boxed{
X_S\sim\operatorname{Binomial}
\left(n,\sum_{i\in S}p_i\right).
}
\]

For example, with three states success, client error, and server error having probabilities \(0.90\), \(0.06\), \(0.04\), the total number of errors \(X_2+X_3\) follows:

\[
X_2+X_3\sim\operatorname{Binomial}(100,0.10).
\]

We do not need to distinguish the two error types if the question only concerns the total number of failed requests.

## 7. Marginal distribution of each individual count

With:

\[
\mathbf X\sim\operatorname{Multinomial}(n;p_1,\ldots,p_r),
\]

each individual count follows a binomial distribution:

\[
\boxed{X_i\sim\operatorname{Binomial}(n,p_i).}
\]

Reason: at each trial, we only need to ask whether the outcome belongs to category \(i\) or not. This is a success/failure trial with success probability \(p_i\), repeated independently \(n\) times.

Therefore:

\[
P(X_i=k)=\binom{n}{k}p_i^k(1-p_i)^{n-k}.
\]

This allows computing probabilities for a single category without needing to track the detailed counts of all remaining categories.

However, the count variables \(X_1,\ldots,X_r\) are generally not independent, because their sum always equals \(n\). If one category appears more often, fewer positions remain for the other categories.

## 8. Conditional distribution of the counts

Suppose:

\[
\mathbf X\sim\operatorname{Multinomial}(n;p_1,\ldots,p_r)
\]

and it is known that \(X_1=k\). Then there remain \(n-k\) trials belonging to categories \(2,\ldots,r\). The normalized probability of each remaining category is:

\[
\frac{p_i}{1-p_1},\qquad i=2,\ldots,r,
\]

provided \(p_1<1\).

Therefore:

\[
\boxed{
(X_2,\ldots,X_r)\mid X_1=k
\sim
\operatorname{Multinomial}
\left(n-k;
\frac{p_2}{1-p_1},\ldots,\frac{p_r}{1-p_1}\right).
}
\]

### Example

A system has three states A, B, C with probabilities \(0.5\), \(0.3\), \(0.2\). In 10 trials, it is known that A appeared exactly 4 times. Then 6 trials remain belonging to B or C.

In the remaining 6 trials, the conditional probability of B is:

\[
P(B\mid B\text{ or }C)=\frac{0.3}{0.3+0.2}=0.6.
\]

The conditional probability of C is \(0.4\). Therefore:

\[
(X_B,X_C)\mid X_A=4
\sim\operatorname{Multinomial}(6;0.6,0.4).
\]

## 9. Expected value of occurrence counts

For each category \(i\), the number of occurrences has expected value:

\[
\boxed{E[X_i]=np_i.}
\]

This can be proved using indicator variables. Set \(I_{t,i}=1\) if trial \(t\) produces category \(i\), and 0 otherwise. Then:

\[
X_i=\sum_{t=1}^{n}I_{t,i}.
\]

Since \(E[I_{t,i}]=p_i\), linearity of expectation gives:

\[
E[X_i]=\sum_{t=1}^{n}E[I_{t,i}]=np_i.
\]

### Example

A system receives 200 requests. The probability that a request succeeds is \(0.95\). Expected number of successful requests:

\[
E[X_{\text{success}}]=200\cdot0.95=190.
\]

This is the average value across many batches of 200 requests, not a claim that every batch has exactly 190 successful requests.

## 10. Variance and covariance

Because each \(X_i\) has a binomial marginal distribution:

\[
\boxed{\operatorname{Var}(X_i)=np_i(1-p_i).}
\]

For two distinct categories \(i\neq j\):

\[
\boxed{\operatorname{Cov}(X_i,X_j)=-np_ip_j.}
\]

The negative covariance reflects the constraint of a fixed total number of trials. A trial that belongs to category \(i\) cannot simultaneously belong to category \(j\).

### Explanation of the covariance formula

For a single trial \(t\), the two indicator variables \(I_{t,i}\) and \(I_{t,j}\) cannot both equal 1 when \(i\neq j\). Therefore:

\[
E[I_{t,i}I_{t,j}]=0
\]

and:

\[
\operatorname{Cov}(I_{t,i},I_{t,j})
=0-p_ip_j=-p_ip_j.
\]

Trials are independent so the covariance between indicators on two different trials equals 0. Summing contributions from \(n\) trials gives:

\[
\operatorname{Cov}(X_i,X_j)=-np_ip_j.
\]

### Example

With \(n=100\), \(p_A=0.5\), \(p_B=0.3\):

\[
\operatorname{Var}(X_A)=100\cdot0.5\cdot0.5=25,
\]

\[
\operatorname{Cov}(X_A,X_B)
=-100\cdot0.5\cdot0.3=-15.
\]

The two counts tend to vary in opposite directions due to the constant total number of trials.

## 11. Probability generating function

The probability generating function (PGF) of a multinomial count vector is:

\[
\boxed{
G(z_1,\ldots,z_r)
=E\left[\prod_{i=1}^{r}z_i^{X_i}\right]
=\left(\sum_{i=1}^{r}p_i z_i\right)^n.
}
\]

Each trial contributes one factor:

\[
p_1z_1+\cdots+p_rz_r.
\]

Because the \(n\) trials are independent, the generating function of the entire experiment is the \(n\)-th power of that expression.

The coefficient of the monomial \(z_1^{x_1}\cdots z_r^{x_r}\) in the expansion is precisely:

\[
\frac{n!}{x_1!\cdots x_r!}\prod_{i=1}^{r}p_i^{x_i}.
\]

Therefore the PGF encodes the entire multinomial distribution. It is also useful for deriving expected values and moments by differentiating and then substituting \(z_i=1\).

## 12. Estimating probabilities from observed data

Suppose \(n\) independent trials are performed and counts \(x_1,\ldots,x_r\) are observed. Under the multinomial model, the likelihood function with respect to probabilities \(p_i\) is proportional to:

\[
L(p_1,\ldots,p_r)
\propto\prod_{i=1}^{r}p_i^{x_i},
\qquad \sum_i p_i=1.
\]

The maximum likelihood estimate (MLE) of the probability of category \(i\) is the relative frequency:

\[
\boxed{\widehat p_i=\frac{x_i}{n}.}
\]

For example, observing 500 requests comprising 470 successes, 20 client errors, and 10 server errors. Estimates:

\[
\widehat p_{\text{success}}=470/500=0.94,
\]

\[
\widehat p_{\text{client}}=20/500=0.04,
\qquad
\widehat p_{\text{server}}=10/500=0.02.
\]

The estimates sum to 1. They describe observed frequencies and serve as estimates for long-run probabilities under the model; finite data still has sampling error.

## 13. Applications in computer science

### Request status classification

A service may classify each request into success, authentication error, rate-limit error, or server error. If requests are modeled independently with fixed state probabilities, the count vector over a period follows a multinomial distribution.

We can compute the probability of observing exact error counts in each group or evaluate whether actual frequencies differ significantly from the expected model.

### Multi-label testing

A classifier assigns each sample to exactly one of \(r\) classes. If predicted probabilities for each class are treated as fixed across independent samples, the number of samples falling into each class can be modeled by a multinomial distribution.

This helps check class frequencies, evaluate imbalance, and generate simulated data.

### Network traffic analysis

Packets can be divided into multiple protocol types or states. The count vector of packets of each type in a fixed batch can use a multinomial model when independence and constant category probabilities are reasonable assumptions.

If packets arrive in bursts or category probabilities change over time, the basic multinomial model may underestimate dependence or variation.

### Sampling and simulation

Monte Carlo simulations can generate \(n\) independent categorical outcomes according to probabilities \(p_i\), and then count how many times each category occurs. The multinomial distribution accurately describes the count vector in each simulation run.

## 14. Distinguishing multinomial coefficient and multinomial distribution

The two concepts are related but not identical:

| Concept | Expression | Role |
|---|---|---|
| Multinomial coefficient | \(\frac{n!}{x_1!\cdots x_r!}\) | Counts orderings producing the same count tuple |
| Multinomial distribution | \(\frac{n!}{x_1!\cdots x_r!}\prod_i p_i^{x_i}\) | Assigns probability to the count tuple |

The multinomial coefficient depends only on the counts \(n,x_1,\ldots,x_r\). The multinomial distribution also depends on the probabilities \(p_1,\ldots,p_r\).

Even if all \(p_i\) are equal, different count tuples still do not necessarily have the same probability, because the multinomial coefficient and probability powers vary with the tuple.

## 15. Model assumptions and limitations

To use the multinomial distribution, check:

1. There is a fixed number of trials \(n\).
2. Each trial yields exactly one category out of \(r\) mutually exclusive categories covering all outcomes.
3. The probability of category \(i\) is \(p_i\), constant across trials.
4. The trials are independent.

### When probabilities change between trials

If trial \(t\) has probability \(p_{t,i}\) for category \(i\), varying with \(t\), the count vector generally no longer follows a standard multinomial distribution. A related model is the **Poisson multinomial distribution**, used for independent categorical trials with different probability vectors.

### When trials are dependent

If one outcome changes the probabilities of the next trial, the independence assumption is violated. One may need a Markov model, sequence model, or another dependent model.

### When the number of trials is not fixed

If the number of event occurrences in a time interval is random rather than fixed, a Poisson model or other count models may be more appropriate. One should not choose a distribution solely because data has multiple outcome categories.

## 16. Procedure for solving multinomial distribution problems

When encountering a multi-category outcome problem, perform:

1. Identify the number of trials \(n\).
2. List the \(r\) mutually exclusive outcome categories covering all possibilities.
3. Determine the probability \(p_i\) of each category, checking \(\sum_i p_i=1\).
4. Check whether trials are independent and have the same category probabilities.
5. Translate the question into a count tuple \((x_1,\ldots,x_r)\).
6. Check that \(x_i\) are non-negative integers and sum to \(n\).
7. Use the multinomial coefficient multiplied by the product of probabilities raised to corresponding exponents.
8. If interested in only one category or one group of categories, use the binomial marginal distribution.
9. If the count of one category is known, normalize the remaining category probabilities to find the conditional distribution.
10. Check that results lie in \([0,1]\) and sums of mutually exclusive case probabilities match.

## 17. Common mistakes

- **Forgetting the total number of trials:** counts must sum to \(n\).
- **Confusing ordering with counts:** the multinomial distribution describes counts of each category; the multinomial coefficient already counts all orderings.
- **Omitting the multinomial coefficient:** multiplying only \(\prod_i p_i^{x_i}\) gives the probability of one specific sequence, not the probability of the count tuple.
- **Using probabilities that do not sum to 1:** categories must cover all outcomes and \(\sum_i p_i=1\).
- **Treating counts as independent:** their sum is fixed at \(n\), so they depend on each other.
- **Using the binomial distribution for the entire multi-category vector:** the binomial distribution only describes one category or one grouped subset against the rest.
- **Assuming fixed probabilities when data changes over time:** if \(p_i\) varies across trials, another model is needed.
- **Ignoring dependence between trials:** events may influence one another, invalidating the multinomial formula.
- **Confusing the multinomial coefficient with multinomial probability:** the coefficient only counts arrangements; the distribution also multiplies by category probabilities.

## 18. Self-check exercises

**Exercise 1.** A trial has three outcome categories A, B, C with probabilities \(0.2\), \(0.5\), \(0.3\). Perform 5 independent trials. Compute the probability of the count tuple \((1,2,2)\).

**Exercise 2.** There are 4 trials with probabilities of three categories being \(0.5\), \(0.3\), \(0.2\). Compute the probability of the count tuple \((2,1,1)\).

**Exercise 3.** If \(X_1\) is the number of times the first category appears in \(n=8\) trials and \(p_1=0.25\), what is the marginal distribution of \(X_1\)? Write the probability \(P(X_1=2)\).

**Exercise 4.** With \(n=100\), \(p_1=0.4\), \(p_2=0.35\), \(p_3=0.25\), compute \(E[X_1]\), \(\operatorname{Var}(X_1)\), and \(\operatorname{Cov}(X_1,X_2)\).

**Exercise 5.** An experiment has four outcome categories with probabilities \(0.1\), \(0.2\), \(0.3\), \(0.4\). Merge the first two categories into one group. What is the probability of the new group?

**Exercise 6.** With three categories A, B, C having probabilities \(0.5\), \(0.3\), \(0.2\), given that in 10 trials A appeared 4 times, what is the conditional probability of B in the remaining 6 trials?

**Exercise 7.** Can a count tuple \((x_1,x_2,x_3)=(3,2,2)\) belong to a multinomial distribution with \(n=8\)? Explain.

**Exercise 8.** State two core assumptions of the multinomial distribution regarding trials.

### Suggested answers

1. Coefficient is \(5!/(1!2!2!)=30\). Probability \(30(0.2)(0.5)^2(0.3)^2=0.135\).
2. Coefficient is \(4!/(2!1!1!)=12\). Probability \(12(0.5)^2(0.3)(0.2)=0.18\).
3. \(X_1\sim\operatorname{Binomial}(8,0.25)\); \(P(X_1=2)=\binom82(0.25)^2(0.75)^6\).
4. \(E[X_1]=100(0.4)=40\); \(\operatorname{Var}(X_1)=100(0.4)(0.6)=24\); \(\operatorname{Cov}(X_1,X_2)=-100(0.4)(0.35)=-14\).
5. Probability of the new group is \(0.1+0.2=0.3\).
6. \(P(B\mid B\text{ or }C)=0.3/(0.3+0.2)=0.6\).
7. No. Sum \(3+2+2=7\), different from \(n=8\), so that count tuple is not a possible outcome.
8. Each trial yields exactly one category among mutually exclusive and exhaustive categories; trials are independent with the same probability \(p_i\) for each category.

## Conclusion

The multinomial distribution describes the vector of occurrence counts for multiple outcome categories across \(n\) independent trials having the same category probabilities per trial. The probability of a count tuple equals the multinomial coefficient multiplied by the product of component probabilities raised to their occurrence counts. Each individual count follows a binomial distribution; the counts depend on each other because their sum equals \(n\). Expected value, variance, covariance, and conditional distributions provide further insight into the variation of each category. Before applying the formula, verify the fixed number of trials, mutual exclusivity and exhaustiveness of categories, probability stability, and the independence assumption.