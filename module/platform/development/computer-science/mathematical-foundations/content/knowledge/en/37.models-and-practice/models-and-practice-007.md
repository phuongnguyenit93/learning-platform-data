# Building probability models and testing independence assumptions

A probability model describes possible outcomes, how likely they are to occur, and how random variables relate to one another. When building a model, an assumption commonly used to simplify calculations is **independence**: knowing the value of one variable does not change the distribution of another. This assumption can be reasonable in certain experimental designs, yet false when variables share a common cause, compete for shared resources, or are related over time.

Building a good model requires clearly defining the sample space, random variables, joint distribution, marginal distributions, and conditional distributions. We then explicitly state which variables are assumed independent, under what conditions they are independent, and whether that assumption is supported by design, domain knowledge, or data. Statistical tests can detect evidence of dependence, but they cannot prove independence merely because the independence hypothesis was not rejected.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, this topic connects probability, random variables, statistical inference, and system modeling. This lesson presents how to construct probability models, definitions of independence, confusing counterexamples, methods for testing the assumption with data, and an evaluation workflow before using a model for inference.

## 1. Constructing a probability space

A basic probability model consists of three components:

\[
(\Omega,\mathcal F,P)
\]

Where:

- \(\Omega\) is the **sample space**, the set of all possible outcomes.
- \(\mathcal F\) is the collection of events allowed to be assigned probabilities, typically a \(\sigma\)-algebra.
- \(P\) is the probability function, satisfying \(P(A)\ge0\), \(P(\Omega)=1\), and countable additivity over disjoint events.

For a finite or countable sample space, we usually specify the probability of each outcome directly. For a continuous space, a distribution or probability density is needed.

### 1.1. Example: tossing two coins

Toss two fair coins. Sample space:

\[
\Omega=\{HH,HT,TH,TT\}
\]

Each outcome has probability \(1/4\).

Let:

- \(X=1\) if the first coin lands heads, and \(X=0\) otherwise.
- \(Y=1\) if the second coin lands heads, and \(Y=0\) otherwise.

We obtain the joint distribution table:

| \(X\) | \(Y\) | Probability |
|---:|---:|---:|
| 0 | 0 | \(1/4\) |
| 0 | 1 | \(1/4\) |
| 1 | 0 | \(1/4\) |
| 1 | 1 | \(1/4\) |

This model is well defined because we have stated the experiment, possible outcomes, and probability assignment rule.

### 1.2. Choosing the unit of observation and variables

Before assigning distributions, we must answer:

- What entity does a single observation represent: a user, network request, transaction session, or algorithm run?
- Are the variables discrete, continuous, or categorical?
- How are missing values, outliers, and not-applicable cases handled?
- Are observations collected independently by design, or are there groups, repeated measurements, or time ordering?

If a single user appears hundreds of times in the data, those rows are usually not hundreds of independent observations. The sampling unit directly affects the probability model and standard errors.

## 2. Random variables and joint distributions

A **random variable** is a measurable function from a probability space into a value set, usually \(\mathbb R\):

\[
X:\Omega\to\mathbb R
\]

With multiple random variables \(X_1,\ldots,X_n\), we are interested in the random vector:

\[
\mathbf X=(X_1,\ldots,X_n)
\]

The distribution of this vector is called the **joint distribution**. It simultaneously describes the probability that the variables take certain values or fall into certain regions.

### 2.1. Discrete joint distribution

For two discrete variables \(X,Y\), the joint probability mass function:

\[
p_{X,Y}(x,y)=P(X=x,Y=y)
\]

satisfies:

\[
p_{X,Y}(x,y)\ge0,\qquad
\sum_x\sum_y p_{X,Y}(x,y)=1
\]

The probability of an event of the form \(X\in A,Y\in B\) is the sum of the corresponding joint probabilities.

### 2.2. Continuous joint distribution

For two continuous variables with joint density \(f_{X,Y}(x,y)\):

\[
P((X,Y)\in D)
=
\iint_D f_{X,Y}(x,y)\,dx\,dy
\]

Density is not the probability at a single point. For continuous variables:

\[
P(X=x)=0
\]

for each individual value \(x\) in ordinary cases with a density. Probability is computed over intervals or regions with positive area/measure.

### 2.3. Marginal distributions

From the joint distribution, we obtain the distribution of each individual variable by summing or integrating over the remaining variable.

For discrete variables:

\[
p_X(x)=\sum_y p_{X,Y}(x,y)
\]

\[
p_Y(y)=\sum_x p_{X,Y}(x,y)
\]

For continuous variables:

\[
f_X(x)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dy
\]

\[
f_Y(y)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx
\]

Marginal distributions describe each variable individually. They do not retain full information about how the two variables relate to each other.

### 2.4. Marginal distribution example

For the two-coin table above:

\[
P(X=1)=P(X=1,Y=0)+P(X=1,Y=1)=\frac12
\]

Similarly:

\[
P(Y=1)=\frac12
\]

We also have:

\[
P(X=1,Y=1)=\frac14
\]

This provides the basis for checking independence between \(X\) and \(Y\).

## 3. Conditional probability and Bayes' rule

For an event \(B\) with \(P(B)>0\), the conditional probability of \(A\) given \(B\) is:

\[
\boxed{
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
}
\]

It measures the probability of \(A\) restricted to the cases where \(B\) has occurred.

From the definition:

\[
\boxed{
P(A\cap B)=P(A\mid B)P(B)
}
\]

This is the multiplication rule. Swapping the roles of the two events also gives:

\[
P(A\cap B)=P(B\mid A)P(A)
\]

If \(P(B)>0\), Bayes' rule states:

\[
\boxed{
P(A\mid B)=
\frac{P(B\mid A)P(A)}{P(B)}
}
\]

Bayes' rule updates the probability of a hypothesis after observing evidence. It frequently appears in classification, diagnosis, fraud detection, and probabilistic inference.

### 3.1. Conditional distributions

For discrete variables:

\[
p_{X\mid Y}(x\mid y)
=
\frac{p_{X,Y}(x,y)}{p_Y(y)}
\]

when \(p_Y(y)>0\).

For continuous variables, if \(f_Y(y)>0\):

\[
f_{X\mid Y}(x\mid y)
=
\frac{f_{X,Y}(x,y)}{f_Y(y)}
\]

Independence can be described by the conditional distribution of one variable remaining unchanged when the other variable is known.

## 4. Independence between two events

Two events \(A,B\) are said to be **independent** if:

\[
\boxed{
P(A\cap B)=P(A)P(B)
}
\]

If \(P(B)>0\), this is equivalent to:

\[
P(A\mid B)=P(A)
\]

Knowing that \(B\) occurred does not change the probability of \(A\). Similarly, if \(P(A)>0\), we have \(P(B\mid A)=P(B)\).

If equality does not hold, the two events are dependent.

### 4.1. Example of independence

Toss a fair coin twice:

- \(A\): the first toss lands heads.
- \(B\): the second toss lands heads.

We have:

\[
P(A)=P(B)=\frac12
\]

and:

\[
P(A\cap B)=\frac14
=\frac12\cdot\frac12
\]

Therefore \(A,B\) are independent.

### 4.2. Example of dependence

Draw a card from a standard deck without replacement:

- \(A\): the first card drawn is an Ace.
- \(B\): the second card drawn is an Ace.

If an Ace was drawn on the first turn, the number of remaining Aces decreases. The probability on the next turn changes:

\[
P(B\mid A)=\frac3{51}
\]

whereas:

\[
P(B)=\frac4{52}
\]

The two probabilities are not equal, so the events are dependent.

## 5. Independence between random variables

Two random variables \(X,Y\) are independent if for all measurable sets \(A,B\):

\[
\boxed{
P(X\in A,Y\in B)
=
P(X\in A)P(Y\in B)
}
\]

For discrete variables, this is equivalent to:

\[
\boxed{
p_{X,Y}(x,y)=p_X(x)p_Y(y)
}
\]

for every pair of values.

For continuous variables with a joint density, the corresponding condition holds almost everywhere:

\[
\boxed{
f_{X,Y}(x,y)=f_X(x)f_Y(y)
}
\]

If two variables are independent, the joint distribution factorizes into the product of the marginal distributions.

### 5.1. Checking via conditional distributions

When conditional distributions are defined, \(X,Y\) are independent when the distribution of \(X\) does not depend on the value of \(Y\):

\[
p_{X\mid Y}(x\mid y)=p_X(x)
\]

or in the continuous case:

\[
f_{X\mid Y}(x\mid y)=f_X(x)
\]

for appropriate conditioning values.

### 5.2. Independence and covariance

Covariance:

\[
\operatorname{Cov}(X,Y)
=
E[(X-E[X])(Y-E[Y])]
\]

can also be written as:

\[
\operatorname{Cov}(X,Y)=E[XY]-E[X]E[Y]
\]

If \(X,Y\) are independent and the required expectations exist, then:

\[
E[XY]=E[X]E[Y]
\]

so:

\[
\boxed{\operatorname{Cov}(X,Y)=0}
\]

Two variables with zero covariance are called linearly uncorrelated. The converse does not hold in general: being uncorrelated does not mean independent.

## 6. Counterexample: uncorrelated yet still dependent

Let \(X\) be uniformly distributed on \([-1,1]\), and set:

\[
Y=X^2
\]

Then \(Y\) is completely determined by \(X\), so the two variables are dependent.

However:

\[
E[X]=0
\]

and:

\[
E[XY]=E[X^3]=0
\]

Therefore:

\[
\operatorname{Cov}(X,Y)
=E[XY]-E[X]E[Y]=0
\]

This example demonstrates that zero covariance is not enough to conclude independence.

If \(X,Y\) are jointly Gaussian, zero covariance implies independence. This result relies on the joint Gaussian assumption; it cannot be applied to arbitrary pairs of variables.

## 7. Pairwise independence and mutual independence

With three random variables \(X,Y,Z\), we must distinguish two concepts.

**Pairwise independence:** every pair among the three variables is independent:

\[
X\perp Y,\qquad X\perp Z,\qquad Y\perp Z
\]

**Mutual independence:** the joint distribution of all three variables factorizes into the product of the three marginal distributions:

\[
p_{X,Y,Z}(x,y,z)
=
p_X(x)p_Y(y)p_Z(z)
\]

in the discrete case; for continuous variables, the corresponding densities are used.

Mutual independence implies pairwise independence, but pairwise independence does not imply mutual independence.

### 7.1. Example of pairwise independence without mutual independence

Take two independent bits \(U,V\), each taking values 0 and 1 with probability \(1/2\). Set:

\[
X=U,\qquad Y=V,\qquad Z=U\oplus V
\]

where \(\oplus\) is the XOR operation.

Four triples can occur, each with probability \(1/4\):

\[
(0,0,0),\quad
(0,1,1),\quad
(1,0,1),\quad
(1,1,0)
\]

Each individual variable is a fair bit. Each pair takes all four combinations with probability \(1/4\), so each pair is independent.

However, the triple cannot take arbitrary values: we always have:

\[
Z=X\oplus Y
\]

For instance:

\[
P(X=0,Y=0,Z=0)=\frac14
\]

whereas:

\[
P(X=0)P(Y=0)P(Z=0)=\frac18
\]

The two sides differ, so the three variables are not mutually independent.

When a model has three or more variables, checking only pairwise independence is insufficient to confirm joint independence.

## 8. Conditional independence

Two variables \(X,Y\) are conditionally independent given \(Z\), denoted:

\[
\boxed{X\perp Y\mid Z}
\]

if once \(Z\) is known, information about \(Y\) does not change the conditional distribution of \(X\), and vice versa.

For discrete variables:

\[
p_{X,Y\mid Z}(x,y\mid z)
=
p_{X\mid Z}(x\mid z)
p_{Y\mid Z}(y\mid z)
\]

for values \(z\) with positive probability.

Equivalently, in terms of the joint distribution:

\[
p_{X,Y,Z}(x,y,z)
=
p_{X\mid Z}(x\mid z)
p_{Y\mid Z}(y\mid z)
p_Z(z)
\]

### 8.1. Example: two variables independent within each group

Suppose \(Z\) is device type. Within each device type, processing time \(X\) and request size \(Y\) may be independent if the data-generating process is designed that way.

However, if device types with different configurations and loads are pooled together, \(X,Y\) may become dependent because both vary with \(Z\).

Conditional independence is a key concept in probabilistic graphical models, Bayesian networks, regression, and stratified data analysis.

### 8.2. Conditioning can create or remove dependence

Independence is not necessarily preserved under conditioning. A third variable can explain an observed association between two variables, or conditioning on a common effect variable can induce a new association.

Therefore, when stating \(X\perp Y\mid Z\), one must specify what \(Z\) is and why conditioning aligns with the data-generating mechanism.

## 9. Factorizing joint distributions to build models

For any two variables, the chain rule allows writing:

\[
p_{X,Y}(x,y)
=
p_{X\mid Y}(x\mid y)p_Y(y)
\]

or:

\[
p_{X,Y}(x,y)
=
p_{Y\mid X}(y\mid x)p_X(x)
\]

For three variables:

\[
p_{X,Y,Z}(x,y,z)
=
p_{X\mid Y,Z}(x\mid y,z)
p_{Y\mid Z}(y\mid z)
p_Z(z)
\]

This is the general factorization rule, requiring no independence assumption.

If we add the assumption \(X\perp Y\mid Z\), we get:

\[
p_{X,Y,Z}(x,y,z)
=
p_{X\mid Z}(x\mid z)
p_{Y\mid Z}(y\mid z)
p_Z(z)
\]

Independence assumptions simplify the distribution structure and reduce the number of parameters to estimate. However, if the assumption is false, the model may misestimate probabilities and uncertainty.

### 9.1. Independent Bernoulli model

Suppose we perform \(n\) independent Bernoulli trials, each with success probability \(p\). Set:

\[
X_i=
\begin{cases}
1,&\text{trial }i\text{ succeeds}\\
0,&\text{otherwise}
\end{cases}
\]

Then:

\[
P(X_1=x_1,\ldots,X_n=x_n)
=
\prod_{i=1}^{n}p^{x_i}(1-p)^{1-x_i}
\]

The total number of successes:

\[
S_n=\sum_{i=1}^{n}X_i
\]

follows a binomial distribution:

\[
S_n\sim\operatorname{Binomial}(n,p)
\]

If the trials are not independent or the success probability changes over time, the binomial distribution may no longer be appropriate.

### 9.2. Naive Bayes and conditional independence

In Naive Bayes classification, given class \(C\) and features \(X_1,\ldots,X_d\), we assume:

\[
X_1,\ldots,X_d
\text{ are mutually independent given }C
\]

Then:

\[
P(X_1,\ldots,X_d\mid C)
=
\prod_{j=1}^{d}P(X_j\mid C)
\]

Class prediction is based on:

\[
P(C\mid X_1,\ldots,X_d)
\propto
P(C)\prod_{j=1}^{d}P(X_j\mid C)
\]

This assumption rarely holds strictly in real data. Naive Bayes can still classify well if deviations do not alter the ranking of class probabilities too much, though predicted probabilities may be poorly calibrated.

## 10. Independence assumptions in design and data

An independence assumption should be examined from the data-generating mechanism before applying statistical tests.

### 10.1. Designs that can support independence

For example, trials executed separately, independently randomized, and sharing no state can support an independence assumption among trial outcomes.

However, the same device, participant, or production batch can create group effects. In that case, observations within the same group are often correlated.

### 10.2. Common sources of dependence

- **Repeated measurements on the same subject:** measurements from the same person or device are usually related.
- **Groups or clusters:** subjects in the same classroom, hospital, server, or production batch share conditions.
- **Time series:** system load, temperature, prices, or errors at nearby times are often correlated.
- **Shared resources:** requests competing for the same CPU, memory, or bandwidth.
- **Common cause:** two variables are both influenced by a third variable.
- **Sampling without replacement:** the outcome of a previous draw affects the set of remaining outcomes.
- **Data leakage:** near-duplicate records or the same entity appearing in both training and test sets.

### 10.3. Independence is not causality

If \(X,Y\) are independent, that describes their probability distribution; it does not prove there is no causal relationship between them. Similarly, statistical dependence does not prove that \(X\) causes \(Y\).

A confounding variable can induce an observed correlation between two variables; an interventional design or causal model requires additional assumptions to analyze cause and effect.

## 11. Testing independence with contingency tables

For two categorical variables, we can construct a contingency table. Common hypotheses:

\[
H_0:X\perp Y
\]

\[
H_1:X\not\perp Y
\]

If \(X\) has \(r\) levels and \(Y\) has \(c\) levels, let \(O_{ij}\) be the observed frequency in cell \((i,j)\).

Under independence, the expected frequency is:

\[
\boxed{
E_{ij}
=
\frac{(\text{row }i\text{ total})(\text{column }j\text{ total})}{N}
}
\]

where \(N\) is the total number of observations.

### 11.1. Chi-square test of independence

Pearson statistic:

\[
\boxed{
\chi^2=
\sum_{i=1}^{r}\sum_{j=1}^{c}
\frac{(O_{ij}-E_{ij})^2}{E_{ij}}
}
\]

Under \(H_0\), when the sample size is sufficiently large and approximation conditions are met, the statistic approximately follows a Chi-square distribution with:

\[
df=(r-1)(c-1)
\]

We compute the p-value from the reference distribution. If the p-value is smaller than the preselected significance level \(\alpha\), we reject the independence hypothesis at that significance level.

### 11.2. Example of a \(2\times2\) table

Suppose we record outcomes for 100 requests across two variables:

- \(X\): whether the request comes from group A or B.
- \(Y\): whether the request succeeds or fails.

| Group | Success | Failure | Total |
|---|---:|---:|---:|
| A | 40 | 10 | 50 |
| B | 30 | 20 | 50 |
| Total | 70 | 30 | 100 |

Under independence, the expected number of successes for group A is:

\[
E_{A,S}=\frac{50\cdot70}{100}=35
\]

Expected number of failures for group A:

\[
E_{A,F}=\frac{50\cdot30}{100}=15
\]

Similarly, group B has expected counts of 35 successes and 15 failures.

Pearson statistic:

\[
\chi^2
=
\frac{(40-35)^2}{35}
+\frac{(10-15)^2}{15}
+\frac{(30-35)^2}{35}
+\frac{(20-15)^2}{15}
\]

\[
\chi^2\approx4.762
\]

With \(df=1\), the p-value is approximately 0.029. At significance level 0.05, we reject independence in this example. The conclusion is that the data provide evidence of an association between group and outcome; we cannot yet conclude that group A/B causes the difference.

### 11.3. Conditions for using Chi-square

The Chi-square approximation requires sufficiently large expected frequencies. A common practical rule is to avoid overly small expected cells; many texts use all \(E_{ij}\ge5\) as a conservative guideline, though the exact condition depends on table size and method.

If the table is sparse or the sample size is small, the approximate p-value may be unreliable. In such cases, consider exact tests or simulation methods.

## 12. Fisher exact and tests for categorical tables

### 12.1. Fisher exact test

For \(2\times2\) tables with small counts, Fisher's exact test computes the exact probability of tables with the same margins under the null hypothesis of no association.

This test is suitable when expected frequencies are low, especially with small samples. It does not rely on a large-sample Chi-square approximation, though for larger tables it can be more computationally expensive and how the two-sided test is defined must be checked according to the software used.

### 12.2. G-test

The G-test uses the likelihood-ratio statistic:

\[
G=2\sum_{i,j:O_{ij}>0}
O_{ij}\ln\frac{O_{ij}}{E_{ij}}
\]

Under large-sample approximation conditions, it is also referred to a Chi-square distribution with \((r-1)(c-1)\) degrees of freedom.

The G-test and Pearson Chi-square usually give close results when the sample size is large enough. Both require attention to expected frequencies and sampling design.

### 12.3. Multi-stratum or grouped tables

If there is a stratifying variable \(Z\), testing overall independence of \(X,Y\) can mask differences across strata. One can use the Cochran–Mantel–Haenszel test for stratified \(2\times2\) tables to assess conditional association, or an appropriate log-linear/regression model.

Strata should not be pooled automatically because the aggregate effect can differ from the effect within each stratum (Simpson's paradox).

## 13. Testing association between two numeric variables

For two numeric variables, a scatter plot is an important exploratory step. It can reveal linear trends, nonlinear patterns, clusters, outliers, or changing variance structures.

### 13.1. Pearson correlation coefficient

Correlation coefficient:

\[
\boxed{
\rho_{XY}
=
\frac{\operatorname{Cov}(X,Y)}
{\sigma_X\sigma_Y}
}
\]

when both standard deviations are finite and nonzero. The sample coefficient \(r\) estimates linear correlation from data.

Pearson correlation tests typically test:

\[
H_0:\rho_{XY}=0
\]

This is a test of no linear correlation. Aside from the distributional and sampling conditions used to derive the p-value, the result does not automatically test all forms of dependence.

If two variables are jointly Gaussian, zero correlation is equivalent to independence. Without the joint Gaussian assumption, this conclusion does not hold in general.

### 13.2. Spearman correlation

Spearman computes correlation on ranks, which is useful when the relationship is monotonic but not necessarily linear. It tests a form of rank association; a Spearman coefficient of 0 also does not prove general independence.

### 13.3. General dependence tests

If nonlinear relationships also need to be detected, one can consider:

- **Distance correlation:** equals 0 if and only if independent under appropriate moment conditions.
- **HSIC:** uses kernels to measure dependence; requires choosing an appropriate kernel and parameters.
- **Mutual information:** mutual information \(I(X;Y)\) equals 0 if and only if independent by the definition of mutual information.
- **Permutation test:** generates a reference distribution by permuting labels/values according to an appropriate design to evaluate a dependence statistic.

These methods are not assumption-free. One must consider sample size, kernel or density estimation choices, computation, and permutation scheme so that the p-value is meaningful.

## 14. Mutual information and independence

Mutual information measures how much information one variable provides about the other.

For discrete variables:

\[
\boxed{
I(X;Y)
=
\sum_{x,y}
p(x,y)\log
\frac{p(x,y)}{p_X(x)p_Y(y)}
}
\]

Cells with zero joint probability are interpreted in the limit as \(0\log0=0\).

Mutual information is non-negative:

\[
I(X;Y)\ge0
\]

and:

\[
\boxed{
I(X;Y)=0
\iff X\perp Y
}
\]

For continuous variables, replace the sum with an integral over the joint density:

\[
I(X;Y)=
\iint f_{X,Y}(x,y)
\log\frac{f_{X,Y}(x,y)}{f_X(x)f_Y(y)}
\,dx\,dy
\]

when the quantity is well defined.

Mutual information can detect nonlinear dependence that Pearson correlation misses. However, estimating mutual information from finite samples can be difficult, especially for continuous or high-dimensional variables. Estimated values must be corrected or evaluated using an appropriate test.

## 15. Testing independence in time-ordered data

In time series, consecutive observations are usually not independent. For example, server load at the current time may be related to load at earlier times.

### 15.1. Autocorrelation

For a series \(X_t\), the autocorrelation at lag \(k\) has the form:

\[
\rho(k)=
\operatorname{Corr}(X_t,X_{t-k})
\]

If lags have nonzero autocorrelation, the assumption of independence over time is called into question.

### 15.2. Ljung–Box test

The Ljung–Box test simultaneously checks a group of autocorrelations at initial lags. A commonly used statistic is:

\[
Q=N(N+2)\sum_{k=1}^{h}
\frac{\widehat\rho(k)^2}{N-k}
\]

Under certain conditions, \(Q\) is compared against a Chi-square distribution with degrees of freedom adjusted for any estimated model.

Rejecting the null hypothesis of no autocorrelation at the tested lags indicates that the series still contains linear dependence structure. Failing to reject does not prove the series is completely independent; nonlinear dependence or dependence at other lags may still exist.

### 15.3. Dataset splitting design

If data have a time ordering, randomly splitting individual rows into train/test sets can place nearby observations or the same event into both sets. Splitting by time or by group is usually more appropriate for evaluating future predictive performance.

## 16. Testing conditional independence

When evaluating \(X\perp Y\mid Z\), we must test whether an association between \(X,Y\) persists after accounting for \(Z\).

Some approaches:

- For categorical variables with clear strata, use contingency tables within each stratum or the Cochran–Mantel–Haenszel test.
- For graphical models, compare the conditional joint distribution with the product of conditional marginal distributions.
- For continuous variables, use specialized conditional independence tests, conditional modeling, or kernel methods.
- For observational data, consider both measured and unmeasured confounders.

Simple linear regression can test one form of conditional association, but statistical insignificance of regression coefficients does not prove conditional independence. The model may miss nonlinear relationships or interactions.

## 17. Interpreting test results properly

A statistical test usually begins with the null hypothesis:

\[
H_0:\text{the variables are independent}
\]

and the alternative hypothesis:

\[
H_1:\text{the variables are dependent}
\]

The p-value is the probability, under \(H_0\) and the sampling model, of observing a test statistic at least as extreme as the actual result. It is not the probability that \(H_0\) is true.

### 17.1. Rejecting the independence hypothesis

If the p-value is less than \(\alpha\), we reject \(H_0\) according to the chosen rule. The result shows that the data are inconsistent with the independence model at that significance level.

We must continue evaluating:

- How large is the strength of association?
- Is the association practically meaningful?
- Are there any outliers or design biases?
- Is the association consistent across groups or over time?

For categorical tables, one can report Cramér's V or odds ratio along with confidence intervals. For numeric variables, one can report correlation coefficients, distance correlation, or mutual information estimates along with uncertainty.

### 17.2. Failing to reject the independence hypothesis

If the p-value is greater than or equal to \(\alpha\), we **fail to reject** \(H_0\). This does not mean the two variables have been proven independent.

The sample may be too small, the test may lack statistical power, the test statistic may be insensitive to the form of dependence present, or the data may be too noisy.

To assess evidence supporting practical independence, one can pre-specify a meaningful association threshold and use confidence intervals, equivalence testing, or power analysis. Conclusions must state the detection limits of the design.

### 17.3. Statistical significance and practical significance

With a very large sample, a tiny association can yield a very small p-value. Conversely, a small sample may fail to detect a practically substantial association.

Therefore, both effect size and confidence intervals should be reported, not just the p-value.

## 18. Multiple testing and post-data selection

If independence is tested across many pairs of variables, the probability of having at least one false positive increases.

Some control methods:

- Bonferroni: use significance level \(\alpha/m\) for \(m\) tests.
- Holm: sequential adjustment, typically less conservative than Bonferroni.
- Benjamini–Hochberg: controls the false discovery rate (FDR) under appropriate conditions.

The primary family of hypotheses, handling of missing data, and adjustment rules should be specified in advance. Reporting only pairs with small p-values after testing thousands of pairs risks inflating conclusions.

## 19. Workflow for building and testing a probability model

A workflow applicable to software systems, experiments, or observational data:

1. **State the question:** do we need prediction, distribution explanation, risk assessment, or system simulation?
2. **Define the unit of observation:** user, session, request, device, timestamp, or trial.
3. **Define variables:** value domains, measurement types, encoding, and handling of missing values.
4. **Construct the probability space:** describe possible outcomes and the data-generating mechanism.
5. **Estimate marginal and joint distributions:** use frequency tables, densities, plots, and appropriate models.
6. **State independence assumptions:** specify which variables are pairwise independent, mutually independent, or conditionally independent.
7. **Inspect the mechanism:** check whether sampling is with or without replacement, and whether there are groups, repetition, time, or shared resources.
8. **Explore the data:** use contingency tables, scatter plots, autocorrelation, and descriptive statistics.
9. **Select tests:** Chi-square/Fisher for categorical; correlation or general dependence tests for numeric; conditional methods for strata.
10. **Check test conditions:** sample size, expected frequencies, independence of sampling units, distributions, and number of tests.
11. **Report results:** test statistic, degrees of freedom if applicable, p-value, effect size, confidence intervals, and limitations.
12. **Assess sensitivity:** try alternative models, stratification, bootstrap, or validation on another dataset.
13. **Decide on the assumption:** keep, relax, or replace with a dependence model; state the rationale clearly.
14. **Validate predictions:** compare predicted probabilities against new or held-out data.

### 19.1. Test selection table

| Data and question | Suggested tool | Things to watch |
|---|---|---|
| Two categorical variables, sufficiently large table | Pearson Chi-square | Expected frequencies and sampling unit |
| \(2\times2\) table, small/sparse sample | Fisher exact | How two-sided test is defined |
| Two numeric variables, linear relationship | Pearson correlation | Does not test all forms of dependence |
| Monotonic rank relationship | Spearman | Does not imply independence |
| General nonlinear dependence | Distance correlation, HSIC, mutual information | Estimation and parameter choices |
| Time series | ACF, Ljung–Box | Only tests certain forms/lags |
| Conditional independence across strata | CMH or conditional models | Must identify conditioning variables properly |
| Many variable pairs | Holm/FDR adjustment | Specify family of tests |

## 20. Common mistakes

1. **Assuming independence just because two variables look different:** different variable names say nothing about the data-generating mechanism.
2. **Confusing uncorrelated with independent:** zero covariance only rules out second-moment linear association.
3. **Checking only pairwise independence:** variables can be pairwise independent yet not mutually independent.
4. **Confusing independence with conditional independence:** the conditioning variable and distribution under consideration must be clearly stated.
5. **Treating failure to reject \(H_0\) as proof of independence:** a large p-value can result from low statistical power.
6. **Using Pearson to detect every relationship:** Pearson correlation primarily measures linear association.
7. **Ignoring groups and repeated measures:** rows from the same subject are usually not independent.
8. **Shuffling time-series data:** arbitrary permutation destroys dependence structure and creates invalid tests.
9. **Using Chi-square with overly small expected cells:** consider Fisher exact or appropriate simulation methods.
10. **Confusing p-value with the probability the null hypothesis is true:** the p-value is computed under the null hypothesis and sampling model.
11. **Reporting only p-values:** effect sizes and confidence intervals should also be included.
12. **Ignoring multiple testing:** testing many variable pairs increases false-positive risk.
13. **Interpreting dependence as causality:** independence tests do not automatically determine causal direction.
14. **Treating missing data as value 0:** missing observations need to be modeled separately.
15. **Using independence assumptions to simplify without checking:** the model may underestimate uncertainty or joint event probabilities.

## 21. Self-check exercises

**Exercise 1.** What components make up a probability space?

**Answer:**

\[
(\Omega,\mathcal F,P)
\]

Where \(\Omega\) is the sample space, \(\mathcal F\) is the collection of events, and \(P\) is the probability function.

**Exercise 2.** How is the marginal distribution \(p_X(x)\) derived from a discrete joint distribution?

**Answer:**

\[
p_X(x)=\sum_y p_{X,Y}(x,y)
\]

**Exercise 3.** State the independence condition for two events \(A,B\).

**Answer:**

\[
P(A\cap B)=P(A)P(B)
\]

**Exercise 4.** When are two discrete random variables independent?

**Answer:** When \(p_{X,Y}(x,y)=p_X(x)p_Y(y)\) for all pairs of values.

**Exercise 5.** Does independence imply zero covariance?

**Answer:** Yes, if the required moments exist. The converse does not hold in general.

**Exercise 6.** Must three pairwise independent variables be mutually independent?

**Answer:** No. For example, \(X=U,Y=V,Z=U\oplus V\) where \(U,V\) are two independent fair bits.

**Exercise 7.** What does conditional independence \(X\perp Y\mid Z\) mean?

**Answer:** Once \(Z\) is known, the conditional joint distribution of \(X,Y\) factorizes into the product of the two conditional marginal distributions.

**Exercise 8.** What expected frequencies does the Chi-square test of independence use?

**Answer:**

\[
E_{ij}=
\frac{(\text{row }i\text{ total})(\text{column }j\text{ total})}{N}
\]

**Exercise 9.** When should Fisher exact be considered instead of the Chi-square approximation?

**Answer:** When a \(2\times2\) table has small sample size or low expected frequencies, making the Chi-square approximation unreliable.

**Exercise 10.** Does a large p-value prove that two variables are independent?

**Answer:** No. It only indicates there is insufficient evidence to reject the independence hypothesis under the chosen test.

**Exercise 11.** Does a Pearson correlation of 0 prove independence?

**Answer:** Not in general. The equivalence holds only in special distribution families, such as the bivariate normal distribution.

**Exercise 12.** Why must adjustments be made when performing multiple independence tests?

**Answer:** Because increasing the number of tests increases the probability of observing at least one false positive; Holm, Bonferroni, or FDR can be used depending on the objective.

## Conclusion

Building a probability model begins with defining the sample space, the unit of observation, and the random variables. The joint distribution describes relationships among variables; marginal and conditional distributions help factorize the model and compute probabilities.

Independence is a mathematical assumption with a precise meaning: the joint distribution must equal the product of the marginal distributions. Mutual independence is stronger than pairwise independence; independence differs from uncorrelatedness; conditional independence depends on the variable being conditioned on. These distinctions determine whether a model can use the multiplication rule, the binomial distribution, or factorization in a probabilistic network.

Data can provide evidence against the independence assumption through contingency tables, Chi-square, Fisher exact, correlation, mutual information, general dependence tests, and time-series analysis. However, failing to reject the independence hypothesis does not prove the assumption is true. Sampling design, domain knowledge, effect sizes, confidence intervals, statistical power, and evaluation on new data must be combined.

A reliable model must clearly state which variables are assumed independent, under what conditions, why the assumption is reasonable, and how sensitive conclusions are if the assumption is violated.
