# Maximum likelihood estimation and Bayesian inference

## 1. From data to model parameters

In statistics, we often observe data and want to infer unknown characteristics of the data-generating process. For example:

- From the number of times a service fails, estimate the failure probability of a request.
- From the number of events occurring in a time interval, estimate the average occurrence rate.
- From system response times, estimate the mean and dispersion of latency.

We describe the data-generating process with a probabilistic model having an unknown parameter. Denote the parameter by \(\theta\), the parameter space by \(\Theta\), and the observed data by \(x\).

Two common inference approaches are:

- **Maximum likelihood estimation** (MLE): choosing the parameter that maximizes the likelihood of the observed data.
- **Bayesian inference**: combining the data model with a prior distribution of the parameter to obtain a posterior distribution after observing data.

Both approaches use probability models, yet their interpretation of probability and how prior information enters the problem differ.

## 2. Likelihood function and maximum likelihood estimation

Suppose data \(x\) is described by a probability mass function or density \(p(x\mid\theta)\). When holding the data fixed and viewing the expression as a function of the parameter, we call it the **likelihood function**:

\[
\boxed{L(\theta\mid x)=p(x\mid\theta).}
\]

For an independent and identically distributed sample \(x_1,\ldots,x_n\), the likelihood function takes the form

\[
L(\theta\mid x_1,\ldots,x_n)
=\prod_{i=1}^{n}p(x_i\mid\theta).
\]

The maximum likelihood estimate is the parameter value that maximizes the likelihood function over the parameter space:

\[
\boxed{
\hat\theta_{\mathrm{MLE}}
=\underset{\theta\in\Theta}{\operatorname{arg\,max}}\,
L(\theta\mid x).
}
\]

If there are multiple parameters, \(\theta\) can be a vector. If the maximum is not attained within \(\Theta\), the MLE may not exist; if multiple points achieve the maximum, the MLE may not be unique.

One must distinguish the likelihood function from the probability of a parameter. In the frequentist model, \(\theta\) is treated as an unknown fixed value; \(L(\theta\mid x)\) measures how compatible each value of \(\theta\) is with the data. The likelihood function is not a probability distribution over \(\theta\), and generally does not sum or integrate to 1 over \(\theta\).

### 2.1. Using log-likelihood

Because the likelihood of an independent sample is a product of many numbers, direct calculation can cause numerical overflow or underflow. We usually use the log-likelihood:

\[
\ell(\theta\mid x)=\log L(\theta\mid x)
=\sum_{i=1}^{n}\log p(x_i\mid\theta).
\]

The logarithm is strictly increasing, so a parameter maximizing \(L\) also maximizes \(\ell\):

\[
\hat\theta_{\mathrm{MLE}}
=\underset{\theta\in\Theta}{\operatorname{arg\,max}}\,
\ell(\theta\mid x).
\]

If the solution lies in the interior of the parameter domain and the function is sufficiently differentiable, we usually solve the stationary-point equation:

\[
\frac{\partial\ell(\theta\mid x)}{\partial\theta}=0.
\]

Afterward, one must check whether the solution is truly a global maximum, as well as inspect the boundaries of the parameter space. Solving the zero-derivative equation alone is not enough to prove the MLE has been found.

## 3. Example 1: Estimating success probability of a Bernoulli trial

Suppose \(n\) independent trials are performed. Each trial has two outcomes: success with probability \(p\), failure with probability \(1-p\). We observe \(x_i\in\{0,1\}\), where 1 indicates success.

Let \(s=\sum_{i=1}^{n}x_i\) be the total number of successes. The likelihood function is

\[
\begin{aligned}
L(p\mid x_1,\ldots,x_n)
&=\prod_{i=1}^{n}p^{x_i}(1-p)^{1-x_i}\\
&=p^s(1-p)^{n-s},
\end{aligned}
\]

with \(0\le p\le1\).

Log-likelihood:

\[
\ell(p)=s\log p+(n-s)\log(1-p).
\]

When \(0<s<n\), the derivative is

\[
\ell'(p)=\frac{s}{p}-\frac{n-s}{1-p}.
\]

Solving \(\ell'(p)=0\):

\[
\begin{aligned}
s(1-p)&=(n-s)p,\\
s&=np,\\
\hat p_{\mathrm{MLE}}&=\frac{s}{n}.
\end{aligned}
\]

The second derivative

\[
\ell''(p)=-\frac{s}{p^2}-\frac{n-s}{(1-p)^2}<0
\]

shows that the log-likelihood is strictly concave on \(0<p<1\), so the solution found is the unique maximum when \(0<s<n\).

If \(s=0\), the MLE lies at the boundary \(p=0\). If \(s=n\), the MLE lies at the boundary \(p=1\). Therefore, the formula \(\hat p=s/n\) remains valid across all cases.

**Example.** A service receives 20 independent requests and records 3 failed requests. If each request is modeled by a Bernoulli variable with failure probability \(p\), we have

\[
\hat p_{\mathrm{MLE}}=\frac3{20}=0{,}15.
\]

The maximum likelihood estimate of the failure probability is 15%. This is a sample estimate; it does not assert that the true system probability is certainly 0.15.

## 4. Example 2: Estimating the rate of a Poisson distribution

Suppose the number of events occurring in each independent observation interval follows a Poisson distribution with parameter \(\lambda>0\):

\[
P(X_i=x_i\mid\lambda)
=\frac{e^{-\lambda}\lambda^{x_i}}{x_i!},
\qquad x_i=0,1,2,\ldots
\]

For sample \(x_1,\ldots,x_n\), the likelihood function is

\[
L(\lambda\mid x)
=\prod_{i=1}^{n}
\frac{e^{-\lambda}\lambda^{x_i}}{x_i!}.
\]

Dropping factors independent of \(\lambda\), the log-likelihood is

\[
\ell(\lambda)
=-n\lambda+
\left(\sum_{i=1}^{n}x_i\right)\log\lambda
-\sum_{i=1}^{n}\log(x_i!).
\]

Derivative:

\[
\ell'(\lambda)
=-n+\frac{\sum_i x_i}{\lambda}.
\]

If the total event count is positive, the maximizing solution is

\[
\boxed{
\hat\lambda_{\mathrm{MLE}}
=\frac1n\sum_{i=1}^{n}x_i
=\bar x.
}
\]

If all observations equal 0, the log-likelihood increases toward its maximum as \(\lambda\) approaches 0; if the parameter space requires \(\lambda>0\), the maximum is not attained within this domain. If \(\lambda=0\) is allowed, the MLE is 0.

The result shows that in the Poisson model, the MLE of the event rate equals the average number of events per observation interval.

## 5. Properties and limits of MLE

MLE has many useful properties, yet it does not always perform well in every sample or every model.

### 5.1. Consistency

Under appropriate regularity conditions, as sample size grows, the MLE usually converges to the true parameter:

\[
\hat\theta_{\mathrm{MLE}}
\xrightarrow{P}\theta_0.
\]

This property is called **consistency**. Regularity conditions may include a correctly specified model, identifiable parameters, data with an appropriate sampling structure, and required smoothness conditions. Consistency cannot be claimed for every model merely from the definition of MLE.

### 5.2. Asymptotic distribution

In many regular models, the MLE has an approximately normal distribution when sample size is large:

\[
\sqrt n(\hat\theta_{\mathrm{MLE}}-\theta_0)
\xrightarrow{d}
N\left(0,I(\theta_0)^{-1}\right),
\]

where \(I(\theta_0)\) is the Fisher information per observation (for a scalar parameter, this is a positive number; for a vector parameter, this is the Fisher information matrix and the limiting normal expression is a multivariate normal distribution).

This result forms the basis for constructing standard errors and asymptotic confidence intervals. It is a limiting result as sample size grows, and does not necessarily describe the exact distribution of the MLE in small samples.

### 5.3. MLE can be biased or unstable

An estimator is biased if its expectation differs from the parameter being estimated. MLE is not always unbiased in finite samples. Moreover, with small samples or rare data, the MLE can lie on a boundary, have large variance, or fail to be finite in some models.

For example, in logistic regression with complete separation, the maximum likelihood estimate of some coefficients can diverge to infinity rather than reaching a finite value. In such cases one must consider regularization, alternative models, or Bayesian inference with an appropriate prior.

## 6. Idea of Bayesian inference

In Bayesian inference, the unknown parameter \(\theta\) is modeled as a random variable. Before observing data, we represent initial information via a **prior distribution**:

\[
\pi(\theta).
\]

After observing data \(x\), we update the prior using the likelihood function \(p(x\mid\theta)\). By Bayes' theorem, the posterior distribution is

\[
\boxed{
\pi(\theta\mid x)
=\frac{p(x\mid\theta)\pi(\theta)}
{p(x)}
}
\]

where

\[
p(x)=\int_{\Theta}p(x\mid\theta)\pi(\theta)\,d\theta
\]

is the **marginal likelihood** in the continuous parameter case. If the parameter is discrete, the integral is replaced by a sum.

We often write the proportional form:

\[
\boxed{
\pi(\theta\mid x)\propto
p(x\mid\theta)\pi(\theta).
}
\]

Meaning:

- Prior describes information about the parameter before the current data.
- Likelihood describes how well the data matches each parameter value.
- Posterior combines both sources of information and is normalized into a probability distribution.

Unlike MLE interpretation, in Bayesian inference we can speak of the posterior probability that the parameter lies in an interval, because the parameter is modeled by a probability distribution.

## 7. Bayesian example: Beta prior and Bernoulli data

Revisit the Bernoulli model with success probability \(p\). We observe \(n\) independent trials, with \(s\) successes.

Choose a Beta prior:

\[
p\sim\operatorname{Beta}(\alpha,\beta),
\qquad \alpha,\beta>0.
\]

The prior density has the form

\[
\pi(p)
=\frac{1}{B(\alpha,\beta)}
p^{\alpha-1}(1-p)^{\beta-1},
\quad 0<p<1,
\]

where \(B(\alpha,\beta)\) is the Beta function used to normalize the density.

Likelihood of the data:

\[
L(p\mid x)\propto p^s(1-p)^{n-s}.
\]

Multiplying prior and likelihood:

\[
\begin{aligned}
\pi(p\mid x)
&\propto p^s(1-p)^{n-s}
p^{\alpha-1}(1-p)^{\beta-1}\\
&\propto p^{\alpha+s-1}
(1-p)^{\beta+n-s-1}.
\end{aligned}
\]

Therefore, the posterior also belongs to the Beta family:

\[
\boxed{
p\mid x\sim
\operatorname{Beta}(\alpha+s,\beta+n-s).
}
\]

The Beta prior is a conjugate prior for the Bernoulli/Binomial model: after updating with data, the posterior remains in the same distribution family.

### 7.1. Posterior mean and prediction

If \(p\mid x\sim\operatorname{Beta}(a,b)\), the posterior mean is

\[
E[p\mid x]=\frac{a}{a+b}.
\]

Hence, in the example above:

\[
\boxed{
E[p\mid x]
=\frac{\alpha+s}{\alpha+\beta+n}.
}
\]

The predictive probability that the next trial succeeds, after observing the data, also equals the posterior mean:

\[
P(X_{\mathrm{new}}=1\mid x)
=E[p\mid x]
=\frac{\alpha+s}{\alpha+\beta+n}.
\]

This predictive result averages over all remaining uncertainty in the parameter \(p\), instead of plugging in a single value for \(p\).

### 7.2. Numerical example

Suppose \(n=10\) requests are observed, of which \(s=7\) succeed. Choose prior \(\operatorname{Beta}(2,2)\), whose density is symmetric around 0.5.

The MLE is

\[
\hat p_{\mathrm{MLE}}=\frac7{10}=0{,}7.
\]

Posterior:

\[
p\mid x\sim\operatorname{Beta}(2+7,2+3)
=\operatorname{Beta}(9,5).
\]

Posterior mean:

\[
E[p\mid x]=\frac9{14}\approx0{,}643.
\]

The predictive probability of the next trial succeeding is also about 0.643.

With posterior \(\operatorname{Beta}(9,5)\), the mode (peak of density) is

\[
\frac{9-1}{9+5-2}=\frac8{12}\approx0{,}667.
\]

This example gives three different values:

- MLE: \(0{,}7\).
- Posterior mode (MAP): about \(0{,}667\).
- Posterior mean: about \(0{,}643\).

They answer different questions and depend on the choice of prior in Bayesian inference.

## 8. MAP, MLE, and posterior mean

One way to summarize a posterior into a single value is to choose the **maximum a posteriori** (MAP) estimate:

\[
\boxed{
\hat\theta_{\mathrm{MAP}}
=\underset{\theta\in\Theta}{\operatorname{arg\,max}}\,
\pi(\theta\mid x).
}
\]

Because the marginal likelihood \(p(x)\) does not depend on \(\theta\), we have

\[
\hat\theta_{\mathrm{MAP}}
=\underset{\theta\in\Theta}{\operatorname{arg\,max}}\,
L(\theta\mid x)\pi(\theta).
\]

Comparison:

| Method | How value is chosen | Relies on prior? |
|---|---|---|
| MLE | Maximizes likelihood | No |
| MAP | Maximizes posterior | Yes |
| Posterior mean | Takes expectation under posterior | Yes |

If the prior is constant over the parameter domain and the posterior has an interior mode, MAP coincides with MLE. However, a uniform prior depends on parameterization and may not be a valid probability distribution on an unbounded domain. Therefore, MLE and MAP should not be viewed as always identical.

The posterior mean minimizes expected squared error under the posterior; MAP chooses the point with highest posterior density. Because the two optimization criteria differ, results can differ.

## 9. Confidence interval and credible interval

Both inference approaches can provide uncertainty intervals for a parameter, yet their interpretations differ.

A **frequentist confidence interval** is a rule for constructing an interval from data such that, across repeated samples under the model, the proportion of intervals containing the true parameter reaches the nominal level. For example, a 95% confidence interval procedure has 95% coverage when the model and method assumptions are met.

Once data has been observed and a specific interval has been computed, under the classical frequentist interpretation, the parameter is fixed; one does not interpret that the probability of the true parameter lying in the computed interval is 95%.

A **Bayesian credible interval** is an interval \(C\) satisfying

\[
P(\theta\in C\mid x)=0{,}95.
\]

This is a direct statement about the posterior probability of the parameter, depending on the chosen likelihood and prior.

| Aspect | Confidence interval | Credible interval |
|---|---|---|
| Foundation | Sampling distribution with fixed parameter | Posterior distribution of parameter |
| Interpretation of 95% | Procedure produces intervals covering true parameter in 95% of repetitions | Posterior probability parameter lies in interval is 95% |
| Prior | No Bayesian prior needed | Requires prior |
| Model dependence | Yes | Yes, and also depends on prior |

One should not conclude that one type of interval is always wider or better than the other. Comparison must consider the model, prior, sample size, and inference goal.

## 10. Marginal likelihood and model comparison

In Bayesian inference, the denominator

\[
p(x)=\int_\Theta p(x\mid\theta)\pi(\theta)\,d\theta
\]

is called the marginal likelihood. It is the marginal probability mass or density of the data after averaging over the parameter's prior, depending on whether data is discrete or continuous.

When comparing two models \(M_1,M_2\), the ratio

\[
\frac{p(x\mid M_1)}{p(x\mid M_2)}
\]

is called the **Bayes factor**. It compares how well the two models predict the observed data before seeing the data, taking into account the parameter prior inside each model.

The Bayes factor differs from merely comparing maximum likelihood values. MLE looks only at the single best-fitting parameter point; marginal likelihood integrates likelihood across the entire parameter space weighted by the prior. Therefore, the prior and spread of predictions influence Bayesian model comparison.

## 11. Selecting and checking the inference model

Both MLE and Bayesian inference rely on a data model. A numerical result can be calculated accurately by formula yet still be misleading if the model does not fit the data.

When building an analysis, check:

1. **Sampling mechanism:** is data independent and identically distributed, or dependent across time, groups, or users?
2. **Parameter space:** what bounds does the parameter have, and could it lie on a boundary?
3. **Identifiability:** do different parameter values produce distinguishable observation distributions?
4. **Model fit:** are assumptions about distribution and data-generating mechanism plausible?
5. **Prior sensitivity:** in Bayesian inference, how does the posterior change under different reasonable priors?
6. **Estimation uncertainty:** beyond a point estimate, report standard error, confidence interval, or credible interval appropriately.
7. **Predictive goal:** if the goal is predicting new data, evaluate predictive distributions and performance on data not used to fit the model.

In software problems, such as estimating a service's error rate, MLE provides a simple point estimate from observed failure rates. Bayesian analysis can incorporate historical failure-rate information into a prior and provide a posterior distribution to represent uncertainty. Whichever approach is used, determine whether data represents deployment traffic and whether requests are independent.

## 12. Procedure for solving an MLE or Bayesian problem

A practical procedure can include these steps:

1. Identify the quantity to estimate and parameter symbol \(\theta\).
2. Choose a probability model \(p(x\mid\theta)\) matching the data-generating mechanism.
3. Write the likelihood of all data; if observations are independent, use the product of probabilities or densities.
4. For MLE, take log-likelihood, maximize over the proper parameter domain, and check boundary points.
5. For Bayes, specify prior \(\pi(\theta)\), multiply by likelihood, and normalize to obtain the posterior.
6. Choose an appropriate result summary: MLE, MAP, posterior mean, confidence interval, credible interval, or predictive distribution.
7. Interpret results according to the method's proper meaning and state key assumptions.

One should not choose a prior or model just to produce a desired result. Every choice needs justification from domain knowledge, historical data, or analytical requirements.

## 13. Common confusions

- **Treating likelihood as parameter probability:** likelihood is a function of the parameter when data is fixed; it is not automatically a probability distribution.
- **Confusing \(P(x\mid\theta)\) with \(P(\theta\mid x)\):** the first describes data given parameter; the second is the posterior after updating the prior.
- **Assuming MLE always exists and is unique:** the maximum may lie outside the domain, be approached only in a limit, or have multiple solutions.
- **Assuming MLE is always unbiased:** MLE can be biased in finite samples.
- **Confusing MAP with posterior mean:** mode and expectation are two different posterior summaries.
- **Thinking prior is just an arbitrary factor:** the prior affects the posterior, especially when data is scarce or likelihood is weak.
- **Interpreting a confidence interval like a credible interval:** the two intervals have different interpretations of probability.
- **Skipping model checks:** an optimal estimator under a wrong model can still fail to reflect the real process.

## 14. Self-check exercises

**Exercise 1.** There are \(n=12\) independent Bernoulli trials, and \(s=9\) successes are observed. Find the MLE of success probability \(p\).

**Exercise 2.** Given an independent and identically distributed Poisson sample \(x_1,\ldots,x_n\) with parameter \(\lambda\). Use log-likelihood to prove \(\hat\lambda_{\mathrm{MLE}}=\bar x\) when the sum of observations is positive.

**Exercise 3.** With a Bernoulli model and prior \(p\sim\operatorname{Beta}(2,2)\), 7 successes are observed in 10 trials. Find the posterior and posterior mean.

**Exercise 4.** Distinguish MLE and MAP. Under what conditions can the two estimates coincide?

**Exercise 5.** Explain the difference between the statements of a 95% confidence interval and a 95% Bayesian credible interval.

**Exercise 6.** A model has a likelihood function whose supremum is approached as the parameter goes to infinity, yet does not attain a maximum at any finite parameter. Does the MLE exist in that finite parameter space?

**Check answers:**

- Exercise 1:

\[
\hat p_{\mathrm{MLE}}=\frac{s}{n}=\frac9{12}=0{,}75.
\]

- Exercise 2:

\[
\ell(\lambda)
=-n\lambda+\left(\sum_i x_i\right)\log\lambda
-\sum_i\log(x_i!).
\]

\[
\ell'(\lambda)
=-n+\frac{\sum_i x_i}{\lambda}=0
\quad\Longrightarrow\quad
\hat\lambda_{\mathrm{MLE}}=\frac1n\sum_i x_i=\bar x.
\]

- Exercise 3:

\[
p\mid x\sim\operatorname{Beta}(2+7,2+3)
=\operatorname{Beta}(9,5),
\]

\[
E[p\mid x]=\frac9{9+5}=\frac9{14}\approx0{,}643.
\]

- Exercise 4: MLE maximizes likelihood; MAP maximizes posterior, i.e., likelihood times prior. They coincide if the prior is constant over the parameter domain and the posterior maximum lies inside that domain, under conditions making the prior valid.
- Exercise 5: A 95% confidence interval describes the coverage rate of a repeated sampling procedure. A 95% credible interval states that the posterior probability of the parameter lying in the specific interval equals 95%.
- Exercise 6: No. If the supremum is approached only in the infinite limit and no finite parameter attains that value, the likelihood function has no maximum point in the given parameter space.

MLE selects the parameter that maximizes the likelihood of observed data; Bayesian inference updates a prior with likelihood to produce a posterior. Understanding both approaches, model conditions, and uncertainty interpretation helps choose suitable methods when analyzing data, assessing reliability, and forecasting system behavior.
