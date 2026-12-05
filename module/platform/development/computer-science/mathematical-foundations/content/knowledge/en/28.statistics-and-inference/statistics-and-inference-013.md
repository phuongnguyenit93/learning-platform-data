# Correlation, regression, and limits of causal inference

When observing data, we often see two quantities varying together. Response time may increase as server load increases; study hours may accompany higher test scores; bug count may rise as system complexity increases. **Correlation** describes how strongly two quantities vary together, whereas **regression** models the relationship to explain or predict one quantity from others.

However, a statistical association does not automatically tell us what will happen if we actively intervene on a variable. A third variable may affect both, the direction of effect may be opposite to what we think, or data selection may create a spurious association. **Causal inference** requires a study design and additional assumptions to answer the question "does X cause a change in Y?".

This lesson builds the concepts of covariance, Pearson correlation coefficient, and linear regression; explains how to read coefficients, residuals, and goodness of fit; analyzes confounding factors, reverse causality, and Simpson's paradox; and then presents principles and limits when interpreting causal relationships.

## 1. Data, variables, and research questions

Suppose we collect \(n\) observations. For each observation \(i\), we record:

\[
(x_i,y_i),\quad i=1,\ldots,n
\]

Where:

- \(X\) is the explanatory or predictor variable.
- \(Y\) is the outcome variable to describe or predict.
- \(x_i,y_i\) are the values observed in the \(i\)-th sample unit.

Examples in computer science:

- \(X\): concurrent requests; \(Y\): response latency.
- \(X\): input size; \(Y\): algorithm running time.
- \(X\): cache hit rate; \(Y\): system throughput.
- \(X\): deployments per day; \(Y\): bugs detected.

Before calculating, clearly define the question:

1. Do we want to describe whether two variables are linearly associated?
2. Do we want to predict \(Y\) from \(X\)?
3. Do we want to estimate the effect of intervening on \(X\) upon \(Y\)?

These three questions are related but not identical. Correlation answers the descriptive question; regression can support description and prediction; causal inference demands stronger conditions.

## 2. Covariance

**Covariance** measures the tendency of two variables to deviate from their means in the same direction or opposite directions.

For two random variables with finite expectations and suitable product expectation:

\[
\boxed{
\operatorname{Cov}(X,Y)
=E[(X-E[X])(Y-E[Y])]
}
\]

Denote \(\mu_X=E[X]\), \(\mu_Y=E[Y]\). We also have:

\[
\operatorname{Cov}(X,Y)=E[XY]-E[X]E[Y]
\]

For sample data, sample covariance is usually computed as:

\[
\boxed{
s_{XY}=\frac{1}{n-1}
\sum_{i=1}^{n}(x_i-\bar x)(y_i-\bar y)
}
\]

where:

\[
\bar x=\frac1n\sum_{i=1}^{n}x_i,\qquad
\bar y=\frac1n\sum_{i=1}^{n}y_i
\]

### Interpreting the sign

- Positive covariance: values of \(X\) larger than the mean tend to appear with values of \(Y\) larger than the mean.
- Negative covariance: values of \(X\) larger than the mean tend to appear with values of \(Y\) smaller than the mean.
- Covariance near 0: no clear linear co-variation trend is seen under this measure.

Covariance depends on units of measurement. Changing \(X\) from seconds to milliseconds scales covariance by a factor of 1,000. Thus, covariance magnitudes are hard to compare across pairs of variables with different units.

## 3. Pearson correlation coefficient

To standardize covariance, we divide by the standard deviation of each variable. The Pearson population correlation coefficient is:

\[
\boxed{
\rho_{XY}=
\frac{\operatorname{Cov}(X,Y)}{\sigma_X\sigma_Y}
}
\]

with \(\sigma_X,\sigma_Y\) being the standard deviations of \(X,Y\), both required to be nonzero.

Pearson sample correlation coefficient:

\[
\boxed{
r=
\frac{\sum_{i=1}^{n}(x_i-\bar x)(y_i-\bar y)}
{\sqrt{\sum_{i=1}^{n}(x_i-\bar x)^2
\sum_{i=1}^{n}(y_i-\bar y)^2}}
}
\]

The coefficient \(r\) always lies in the interval:

\[
-1\le r\le1
\]

### Interpreting values

| Correlation value | Interpretation of linear relationship |
|---|---|
| \(r=1\) | Perfect positive linear correlation |
| \(0<r<1\) | Positive linear trend |
| \(r=0\) | No linear correlation in the sample |
| \(-1<r<0\) | Negative linear trend |
| \(r=-1\) | Perfect negative linear correlation |

There is no universal threshold for calling a coefficient "weak", "moderate", or "strong". Interpretation depends on domain, noise level, data range, and study goal.

### Correlation does not measure every form of relationship

Pearson measures **linear** association. Two variables can have a very clear nonlinear relationship yet have \(r\) near 0.

For example, if \(Y=X^2\) and \(X\) is distributed symmetrically around 0, the relationship is deterministic yet Pearson correlation can equal 0. Therefore one must inspect scatter plots, not just a single number.

### Correlation is sensitive to outliers

A few extreme data points can alter the Pearson coefficient substantially. Inspect plots, outlier sources, and their influence before interpreting.

## 4. Correlation calculation example

Suppose we record practice hours and test scores of four people:

| Person | Practice hours \(x_i\) | Score \(y_i\) |
|---|---:|---:|
| A | 1 | 52 |
| B | 2 | 57 |
| C | 3 | 66 |
| D | 4 | 65 |

Means:

\[
\bar x=\frac{1+2+3+4}{4}=2.5
\]

\[
\bar y=\frac{52+57+66+65}{4}=60
\]

Sum of cross-products of deviations:

\[
\begin{aligned}
S_{XY}
&=\sum_i(x_i-\bar x)(y_i-\bar y)\\
&=(-1.5)(-8)+(-0.5)(-3)\\
&\quad +(0.5)(6)+(1.5)(5)\\
&=12+1.5+3+7.5\\
&=24
\end{aligned}
\]

Sums of squared deviations:

\[
S_{XX}=(-1.5)^2+(-0.5)^2+(0.5)^2+(1.5)^2=5
\]

\[
S_{YY}=(-8)^2+(-3)^2+6^2+5^2=134
\]

Hence:

\[
r=\frac{24}{\sqrt{5\cdot134}}
\approx\boxed{0.927}
\]

In this small sample, practice hours and scores have a fairly high positive linear correlation. The result only describes the observations; it does not prove that increasing practice hours certainly causes a corresponding score increase.

## 5. Some limits of the correlation coefficient

When interpreting Pearson correlation, remember:

- **No causal direction:** \(r\) does not tell whether \(X\) causes \(Y\), \(Y\) causes \(X\), or another variable affects both.
- **Does not fully detect nonlinearity:** \(r=0\) does not mean two variables are independent.
- **Depends on data range:** restricting a sample to a narrow interval can weaken or alter correlation.
- **Sensitive to outliers:** a few observations can dominate the coefficient.
- **Does not describe conditional relationships:** pooled correlation can differ from correlation within each subgroup.
- **Does not measure unit-level rate of change:** the standardized coefficient does not directly tell how many units \(Y\) changes when \(X\) increases by one unit.

If data is ordinal or the relationship is nonlinear or has outliers, Spearman rank correlation may be more suitable. Spearman computes correlation on the ranks of values, measuring monotonic trends rather than solely linear ones.

## 6. Simple linear regression

**Linear regression** models the conditional mean of \(Y\) given \(X\). The simple linear model is usually written:

\[
\boxed{Y_i=\beta_0+\beta_1X_i+\varepsilon_i}
\]

Where:

- \(\beta_0\): intercept.
- \(\beta_1\): slope.
- \(\varepsilon_i\): error or variation not explained by the model.

The model yields predicted values:

\[
\widehat y_i=\widehat\beta_0+\widehat\beta_1x_i
\]

The coefficient \(\widehat\beta_1\) gives the predicted change in \(Y\) when \(X\) increases by one unit, along the fitted regression line.

### Ordinary least squares estimation

The ordinary least squares (OLS) method chooses the line minimizing the sum of squared residuals:

\[
\operatorname{SSE}(\beta_0,\beta_1)
=\sum_{i=1}^{n}
(y_i-\beta_0-\beta_1x_i)^2
\]

OLS solution:

\[
\boxed{
\widehat\beta_1=
\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sum_i(x_i-\bar x)^2}
=\frac{S_{XY}}{S_{XX}}
}
\]

\[
\boxed{\widehat\beta_0=\bar y-\widehat\beta_1\bar x}
\]

The OLS regression line with an intercept passes through the point \((\bar x,\bar y)\).

### Relationship between correlation and slope

The slope can be written:

\[
\widehat\beta_1=r\frac{s_Y}{s_X}
\]

Thus the sign of the slope matches the sign of Pearson correlation in simple regression with an intercept, if both variables have positive standard deviations.

However, \(r\) does not equal the slope in general. \(r\) is unitless, whereas \(\widehat\beta_1\) has units of "units of \(Y\) per unit of \(X\)".

## 7. Regression line fitting example

Using the practice hours and score data from section 4:

\[
\bar x=2.5,\quad \bar y=60,\quad
S_{XY}=24,\quad S_{XX}=5
\]

Slope:

\[
\widehat\beta_1=\frac{24}{5}=4.8
\]

Intercept:

\[
\widehat\beta_0=60-4.8(2.5)=48
\]

The regression line is:

\[
\boxed{\widehat y=48+4.8x}
\]

Interpretation within the data range: the model predicts an average score increase of 4.8 points for each additional hour of practice. This is a description of the regression line, not yet a causal conclusion.

For example, at \(x=3.5\) hours:

\[
\widehat y=48+4.8(3.5)=64.8
\]

The prediction 64.8 is the conditional mean under the model, not a promise of an individual's exact score.

## 8. Residuals and model diagnostics

The residual of observation \(i\) is:

\[
\boxed{e_i=y_i-\widehat y_i}
\]

The residual shows how much higher or lower the actual observation is than the model's predicted value.

We need to inspect residuals to check whether a straight line reasonably describes the data.

### Common diagnostic plots

1. **Residuals vs. predicted values:** look for curvature, funnel shapes, or structured clusters.
2. **Residuals vs. \(X\):** check for remaining nonlinear relationships.
3. **Q–Q plot:** assess approximate normality of residuals when small-sample inference under a normal model is needed.
4. **Residuals vs. time order:** detect autocorrelation or changes over time.
5. **Influential points:** identify observations that can strongly alter regression coefficients.

### Some key assumptions

- **Appropriate functional form:** conditional expectation \(E[Y\mid X]\) is adequately modeled by the linear form used.
- **Exogeneity:** \(E[\varepsilon\mid X]=0\) is an important condition for OLS to have an unbiased interpretation under the model.
- **Independence or modeled dependence structure:** required for many standard error formulas and routine tests.
- **Constant conditional variance:** \(\operatorname{Var}(\varepsilon\mid X)=\sigma^2\) supports classical standard error formulas.
- **No perfect multicollinearity:** in multiple regression, explanatory variables must not be exact linear combinations of one another.

Normal residuals are not required for OLS to compute coefficients. Normality is typically used to justify exact small-sample inferences; with large samples, many results can rely on asymptotic approximations if other conditions fit.

## 9. Goodness of fit and coefficient of determination \(R^2\)

For regression with an intercept, sum of squared errors:

\[
SSE=\sum_i(y_i-\widehat y_i)^2
\]

Total sum of squares:

\[
SST=\sum_i(y_i-\bar y)^2
\]

Coefficient of determination:

\[
\boxed{R^2=1-\frac{SSE}{SST}}
\]

In simple linear regression with an intercept:

\[
\boxed{R^2=r^2}
\]

\(R^2\) describes the proportion of variation of \(Y\) around the mean explained by the model in the sample under this sum-of-squares decomposition.

The example in section 4 has \(r\approx0.927\), so:

\[
R^2\approx0.927^2\approx0.859
\]

About 85.9% of score variation in the sample is described by the simple linear model. That does not mean 85.9% of the score is "caused" by practice hours.

### Limits of \(R^2\)

- High \(R^2\) does not prove the model is right or causal.
- Low \(R^2\) does not necessarily make a model useless; a small relationship can still matter.
- Adding explanatory variables generally does not decrease \(R^2\), even when new variables have no substantive value.
- In-sample \(R^2\) does not guarantee good prediction on new data.
- Comparing \(R^2\) between models with different outcome variables or datasets is usually not directly meaningful.

Combine \(R^2\) with residual analysis, out-of-sample prediction error, and study objectives.

## 10. Multiple regression

When multiple factors relate to \(Y\), we can use multiple linear regression:

\[
\boxed{
Y_i=\beta_0+\beta_1X_{i1}
+\beta_2X_{i2}+\cdots+\beta_pX_{ip}
+\varepsilon_i
}
\]

The coefficient \(\beta_j\) describes the change in predicted \(Y\) when \(X_j\) increases by one unit while holding the remaining explanatory variables fixed.

For example, when analyzing server latency, we may include:

- \(X_1\): concurrent requests.
- \(X_2\): payload size.
- \(X_3\): cache hit rate.
- \(X_4\): allocated CPU cores.

Multiple regression can help adjust for some observed differences. However, "holding other variables fixed" is a model interpretation; it only carries causal meaning if appropriate causal identification assumptions are satisfied.

### Multicollinearity

Multicollinearity occurs when explanatory variables have strong linear relationships. Consequences can include:

- Large standard errors for coefficients.
- Coefficients changing sharply when adding or removing a variable.
- Difficulty separating individual contributions of each variable.

Multicollinearity does not necessarily make the model lose predictive ability, but makes interpreting individual coefficients harder.

### Adjusting for the wrong variables

Putting more variables into a regression does not always reduce bias. If you adjust for a mediator or a collider according to the causal structure, you can introduce new bias. Variable selection should be based on the question and causal model, not solely on correlation with \(Y\).

## 11. Correlation does not imply causation

If \(X\) and \(Y\) are correlated, there are several explanations:

1. \(X\) causes a change in \(Y\).
2. \(Y\) causes a change in \(X\).
3. A third variable \(Z\) affects both \(X\) and \(Y\).
4. The association arises from sample selection, measurement error, or chance.
5. The true relationship is nonlinear or varies across subgroups, making the pooled correlation misleading.

Therefore, saying "\(X\) correlates with \(Y\)" is only a statement about an association in data, not a causal explanation.

### Example: server load and latency

Suppose data shows that as concurrent requests \(X\) rise, latency \(Y\) also rises. One might think increasing request count causes higher latency. Yet it could also be that:

- A campaign wave increases both request count and query complexity.
- A background job raises CPU load and simultaneously causes latency.
- The server autoscales resources as load increases, changing the observed relationship.

To conclude the effect of request count on latency, a measurement design or analysis capable of controlling related factors and identifying the causal mechanism is needed.

## 12. Confounding factors

A variable \(Z\) is a **confounding factor** if it is associated with the explanatory variable \(X\), affects the outcome \(Y\), and does not lie on the causal pathway we aim to measure according to how the causal question is defined.

Simple diagram:

~~~text
       Z
      / \
     v   v
     X -> Y
~~~

If \(Z\) is ignored, the association between \(X\) and \(Y\) can mix the effect of \(X\) with the influence of \(Z\).

### Example

We observe study hours \(X\) and exam score \(Y\). Baseline ability \(Z\) may:

- Affect how many hours a person needs to study.
- Affect the exam result.

If \(Z\) is not measured or handled, the coefficient between study hours and score may fail to reflect the true effect of increasing study time.

### Adjusting for confounding

If confounders are adequately measured and the model fits, we can stratify or adjust via regression. Yet adjustment is only valid under assumptions such as no unmeasured confounding after conditioning on the selected variables.

One cannot assert "we put several variables in the regression so we eliminated all confounding." Unmeasured, mismeasured, or misspecified variables can still cause bias.

## 13. Reverse causality and selection bias

### Reverse causality

Reverse causality occurs when we interpret \(X\) as causing \(Y\), whereas the direction of influence may be reversed or bidirectional.

For example, a team with many bugs may increase deployment frequency to fix bugs faster; data may then show high deployment frequency coinciding with high bug counts. One cannot conclude frequent deployments increase bugs without establishing time ordering and mechanism.

### Selection bias

Selection bias occurs when the way observations enter the data makes the sample unrepresentative of the population or creates an association that does not exist in the population.

For example, analyzing only servers active during peak hours can omit servers dropped from the cluster due to overload. The relationship between configuration and latency in the remaining sample may differ from the relationship across the whole system.

### Missing data

If the probability of missingness depends on the outcome variable or related factors, analyzing only complete rows can introduce bias. One must investigate the missingness mechanism and choose an appropriate handling method.

## 14. Simpson's paradox

**Simpson's paradox** occurs when a trend appears within each subgroup of data yet disappears or reverses when subgroups are pooled, typically due to differing subgroup weights.

For example, one processing method may be faster than another in every individual task category, yet have a slower overall average time when pooled because that method is used more often for inherently hard and slow tasks.

This is not an arithmetic error. The overall average is a weighted average by subgroup shares; if shares shift, the pooled trend can reverse direction.

### How to detect

1. Identify subgroups meaningful in mechanism or design.
2. Compute the relationship within each subgroup.
3. Compare against the relationship on pooled data.
4. Check the proportion of each subgroup at each level of \(X\).
5. Explain whether that subgroup is a confounder, mediator, or merely a descriptive stratifying variable.

Not every stratification should be adjusted for. The causal role of the grouping variable must be determined before interpreting results.

## 15. Causal inference via potential outcomes

One way to formalize a causal question is the **potential outcomes** framework.

For each unit \(i\), define:

- \(Y_i(1)\): outcome if the unit receives the treatment.
- \(Y_i(0)\): outcome if the unit does not receive the treatment.

Individual causal effect:

\[
\tau_i=Y_i(1)-Y_i(0)
\]

Average treatment effect in the population:

\[
\boxed{
\operatorname{ATE}=E[Y(1)-Y(0)]
}
\]

The fundamental problem is that for the same unit at the same time, we only observe one of the two potential outcomes. The other outcome is counterfactual.

Because both states cannot be observed simultaneously for the same unit, causal inference requires comparison groups and assumptions to estimate counterfactual outcomes.

### Observed association vs. treatment effect

The difference:

\[
E[Y\mid X=1]-E[Y\mid X=0]
\]

does not automatically equal:

\[
E[Y(1)-Y(0)]
\]

The two expressions coincide only under suitable identification conditions. If the treated group differs from the untreated group on factors affecting the outcome, the observed difference can be confounded.

## 16. Randomized controlled experiments

A randomized controlled experiment allocates units to treatment and control groups using a random mechanism.

If assignment is properly executed, receiving treatment is independent of potential outcomes by design. Then, the mean difference between the two groups can estimate the average causal effect, subject to additional conditions on compliance, attrition, and outcome measurement.

### A/B testing example

A website wants to test whether a new interface increases signup completion rate:

1. Identify the unit of randomization, such as the user.
2. Randomly assign users to interface A or B.
3. Prespecify the outcome, such as whether signup is completed during the session.
4. Run the test long enough to observe an appropriate behavioral cycle.
5. Compare outcome rates between both groups and quantify uncertainty.

If assignment, measurement, and analysis are performed properly, differences between the two groups have a stronger causal basis than ordinary observational correlation.

### Risks in experiments

- Users appearing in both groups due to unstable splitting.
- Users in one group influencing the behavior of users in the other group.
- One group experiencing more data loss.
- Stopping an experiment early after seeing favorable results.
- Selecting many metrics yet reporting only significant ones.
- Other system changes occurring concurrently with the experiment.

Randomization does not automatically fix measurement errors, protocol violations, or problems extrapolating to another population.

## 17. Observational studies and identification assumptions

In many situations, we cannot randomly assign interventions. Observational data can then be analyzed using regression, stratification, matching, or quasi-experimental designs.

A key assumption is **conditional exchangeability**: after conditioning on the set of confounders \(Z\), receiving the intervention is no longer associated with potential outcomes:

\[
Y(1),Y(0)\ \perp\ X\mid Z
\]

To make causal interpretations from observational data, one usually also needs:

- **Consistency:** the observed outcome corresponds to the potential outcome of the treatment actually received.
- **Positivity:** within every relevant \(Z\) stratum, each treatment level needs a positive probability of occurring.
- **No unmeasured confounding:** the set \(Z\) must suffice to control key common causes of treatment and outcome.
- **Appropriate measurement and model:** variables are measured accurately enough, and the analytical model reflects the necessary structure.

These assumptions cannot be proved merely by a regression model having nice coefficients or small \(p\)-values. They require domain knowledge, data collection design, and sensitivity analysis.

## 18. Some quasi-experimental designs

When randomization is impossible, some designs seek to create more credible comparison groups.

### Instrumental variables

An instrumental variable \(Z\) influences receiving treatment \(X\), yet does not directly affect outcome \(Y\) and is unrelated to confounders under the design conditions. If relevance, independence, and exclusion assumptions are satisfied, an instrumental variable can help identify a causal effect for a specific subpopulation.

Finding a variable correlated with \(X\) is not enough; exclusion and independence conditions are often hard to verify directly.

### Regression discontinuity

If receiving treatment is decided by a threshold of a running variable \(R\), we can compare units right on either side of the threshold. When other factors vary continuously around the threshold and are not manipulated, the jump in outcome at the threshold can estimate a local effect.

Results usually hold near the threshold and do not necessarily represent all units.

### Difference-in-differences

This design compares changes over time in the treated group with changes in the control group:

\[
\widehat\tau_{\text{DiD}}
=(\bar Y_{T,\text{after}}-\bar Y_{T,\text{before}})
-(\bar Y_{C,\text{after}}-\bar Y_{C,\text{before}})
\]

The core assumption is typically parallel trends: absent intervention, average outcomes of both groups would have changed along similar trends. One must check intervention timing, concurrent shocks, and changes in group composition.

Each design carries its own assumptions. No method automatically turns observational data into causal proof if design assumptions are violated.

## 19. P-values, confidence intervals, and practical significance

In regression and correlation analysis, we often see \(p\)-values, confidence intervals, and hypothesis tests.

### The p-value

The \(p\)-value is the probability, assuming the null hypothesis and testing model are true, of obtaining a test statistic at least as extreme as the observed value.

The \(p\)-value is not:

- The probability the null hypothesis is true.
- The probability the result is due to chance in the casual sense.
- The magnitude of the effect.
- Automatic proof of a causal relationship.

### Confidence intervals

A confidence interval represents a set of values compatible with the data under the chosen inference procedure. A narrow interval usually indicates a more precise estimate within the model framework; a wide interval indicates substantial remaining uncertainty.

A confidence interval for a regression coefficient has a causal interpretation only if the model and design support that interpretation. Otherwise, it is an uncertainty interval for a statistical association parameter.

### Statistical significance and practical significance

With very large samples, a small effect can have a very low \(p\)-value yet little operational importance. Conversely, a practically meaningful effect may not yet cross a statistical threshold when the sample is small.

Report:

- Effect or coefficient estimate.
- Confidence interval.
- Sample size and sampling method.
- Units of measurement and practically meaningful change level.
- Assumptions, limitations, and sensitivity analysis.

## 20. Prediction differs from causal explanation

A model can predict \(Y\) very well from \(X\) without telling how intervening on \(X\) will change \(Y\).

For example, a failure-risk prediction system might use temperature, noise, and maintenance history. These variables are useful for prediction, yet not every predictor variable is an actionable cause.

Conversely, a variable with a causal effect might not help prediction much if its variation is small or noisily measured.

Hence:

- **Prediction:** does the model forecast accurately on new data?
- **Associational explanation:** which variables co-occur with the outcome?
- **Causality:** what changes if we actively intervene?

The three goals require different evaluation criteria and designs.

## 21. Procedure for correlation, regression, and causal analysis

A practical workflow can include:

1. **State the question:** description, prediction, or causal effect estimation?
2. **Define variables:** specify units, measurement timing, and target population.
3. **Explore data:** inspect distributions, missing data, outliers, and scatter plots.
4. **Compute association:** use covariance, Pearson, or Spearman depending on relationship structure.
5. **Fit regression:** choose explanatory variables, functional form, and estimation method.
6. **Diagnose:** inspect residuals, heteroscedasticity, dependence, influential points, and out-of-sample predictive ability.
7. **Build causal model:** identify confounders, mediators, colliders, and temporal ordering.
8. **Choose design:** prefer randomization when feasible; if using observational data, state identification assumptions clearly.
9. **Assess uncertainty:** report coefficients, confidence intervals, \(p\)-values in proper context, and effect sizes.
10. **Check sensitivity:** examine how conclusions change under altered specifications, adjustment sets, or data handling.
11. **Bound conclusions:** separate what data shows from what holds only under assumptions.

## 22. Common mistakes

- **Equating correlation with causation:** two variables changing together does not prove one causes the other.
- **Interpreting \(r=0\) as no relationship:** a nonlinear relationship may still exist.
- **Using correlation coefficient in place of regression slope:** the two quantities have different scales and meanings.
- **Interpreting regression coefficients outside the data range:** extrapolating far beyond the observed domain can be invalid.
- **Treating high \(R^2\) as a good causal model:** in-sample fit does not prove mechanism.
- **Ignoring confounders:** a coefficient may reflect the influence of a third variable.
- **Ignoring reverse causality:** the outcome may affect the explanatory variable in reverse.
- **Analyzing only selected data:** the selection mechanism can create spurious associations.
- **Adjusting for every available variable:** adjusting for mediators or colliders can introduce bias.
- **Treating \(p\)-value as probability a hypothesis is true:** \(p\)-values are computed under the chosen hypothesis and model.
- **Ignoring units of measurement:** slope depends on how \(X,Y\) are measured, whereas Pearson correlation is invariant to positive linear unit rescaling.
- **Looking only at pooled results:** subgroup trends can differ from the overall trend due to Simpson's paradox.
- **Claiming all confounding was removed after regression:** unmeasured variables can still cause bias.

## 23. Self-check

**Exercise 1.** What does Pearson correlation coefficient \(r=-0.8\) indicate?

In the sample there is a fairly strong negative linear relationship: larger \(X\) tends to accompany smaller \(Y\). It does not by itself prove \(X\) causes \(Y\) to decrease.

**Exercise 2.** If \(r=0\), are the two variables necessarily independent?

No. \(r=0\) only says there is no linear correlation. They may have a nonlinear relationship; only in special distribution families, such as bivariate normal distributions, does zero correlation imply independence.

**Exercise 3.** In simple regression, how is the OLS slope computed?

\[
\widehat\beta_1=
\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sum_i(x_i-\bar x)^2}
\]

It represents the predicted change in \(Y\) when \(X\) increases by one unit.

**Exercise 4.** Does \(R^2=0.9\) mean 90% of the outcome is caused by \(X\)?

No. In regression with an intercept, \(R^2\) describes the proportion of sample variation in \(Y\) explained by the model under sum-of-squares decomposition. It does not measure causal share.

**Exercise 5.** A variable \(Z\) affects both \(X\) and \(Y\). If \(Z\) is omitted, what problem can the association coefficient between \(X,Y\) encounter?

It can be confounded because the effect of \(Z\) gets mixed into the observed relationship between \(X\) and \(Y\).

**Exercise 6.** Why does a randomized A/B test have a stronger causal basis than comparing people who self-select two versions?

Randomization makes version assignment independent of potential outcomes by design, making the two groups more comparable. Self-selecting users may differ beforehand on many confounding factors.

**Exercise 7.** Does a model that predicts latency very well prove that changing an input variable will change latency accordingly?

No. Predictive ability is insufficient to identify intervention effects; causal design and assumptions are required.

**Exercise 8.** What does Simpson's paradox remind us to check?

Compare relationships within meaningful subgroups against the pooled relationship, while checking subgroup shares and the causal role of the stratifying variable.

Correlation and regression are important tools for describing, predicting, and quantifying relationships in data. However, causal inference requires clearly identifying the intervention, comparison group, confounders, and identification assumptions. A good conclusion separates what is observed, what is modeled, and what can only be claimed when the study design supports causal assumptions.
