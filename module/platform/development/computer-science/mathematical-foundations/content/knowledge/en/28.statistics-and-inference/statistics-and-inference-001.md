# Populations, samples, and data collection mechanisms

In the **Statistics and Inference** chapter, this lesson builds the foundation for identifying which data is being observed and who or what that data represents. We distinguish the target population, sampling frame, sampling unit, observed sample, and the parameters to be estimated. Next, the lesson compares a census with a sample survey, probability and non-probability sampling methods, and the biases that can arise during collection. A statistical conclusion is only reliable when the data-generating mechanism matches the question being answered.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it develops the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. In computer science, data can come from system logs, performance measurements, user experiments, surveys, or simulations. Understanding populations, samples, and collection mechanisms helps avoid generalizing from an unrepresentative dataset.

After this lesson, learners can:

- Distinguish the target population, accessible population, sampling frame, and actual sample.
- Identify the unit of analysis, sampling unit, observation, variable, and target parameter.
- Distinguish a census from a sample survey.
- Explain probability and non-probability sampling, along with the inference limits of each type.
- Choose among simple random, stratified, cluster, multistage, and systematic sampling.
- Explain selection probability, sample weights, and finite population correction.
- Identify coverage bias, selection bias, nonresponse, measurement, and data processing errors.
- Distinguish random sampling from random assignment in experiments.
- Evaluate the impact of timing, channel, and collection procedures on data.
- Design a collection process that is auditable, reproducible, and appropriate for the research question.

## 1. Why must we understand how data is generated?

Statistics describes what has been observed; statistical inference uses information from data to draw conclusions about a broader scope. This generalization step requires a model of how units are selected and how values are recorded.

For example, a development team wants to know the proportion of users who encounter an error when uploading a file. The team could obtain data from:

- Error logs of all file upload requests during one week.
- A sample of users randomly selected from the account list.
- People who voluntarily fill out a form after uploading a file.
- A group of users participating in a supervised experiment.

These datasets do not necessarily represent the same population. Logs only cover actions recorded by the system; voluntary forms may attract more people who experienced problems; an experiment group may be recruited under specific criteria. Even with a large number of rows, conclusions can still be wrong if the collection mechanism excludes or favors certain groups.

Therefore, before computing a mean, proportion, or confidence interval, one must ask:

1. Which group of subjects is the question talking about?
2. Which subjects have a chance of appearing in the data?
3. Does one observation correspond to a person, an event, a session, or a device?
4. Do selecting subjects and recording values depend on the characteristic being measured?
5. To which group, and over what time period, will the results be generalized?

## 2. Population, target population, and accessible population

A **population** is the set of units that a study aims to describe or make inferences about. A population can be finite, such as all requests sent to a server in a day, or modeled as a broader process, such as requests that may arise in future days.

In study design, two scopes must be distinguished:

- **Target population**: the group about which the research question aims to draw conclusions.
- **Accessible population**: the group that can actually be recruited or observed using the available procedure.

For example, the target might be all active users in a country this month, but the research team only has a list of accounts that logged in during the last 30 days. These two groups differ: users who only browse anonymously or do not log in may be missed.

If the accessible population does not fully cover the target population, one must clearly state the limits of generalization or design a way to supplement it to reduce the shortfall.

### Finite population and conceptual population

A **finite population** has a definite number of units `N`. Example: 2,000 records of a locked data batch.

A **conceptual population** (*superpopulation*) describes the mechanism generating the observations, for example future transactions assumed to arise from the same probabilistic process. In this case, the observed sample is part of the data from a broader process that we want to model.

Both perspectives can appear together. We may care about the error rate in a set of completed sessions, while also wanting to use those sessions to forecast the error rate of future sessions.

## 3. Sampling frame and study units

A **sampling frame** is the list or mechanism enumerating the units that can be selected into the sample. Examples:

- A list of account IDs eligible for a survey.
- A list of devices that sent telemetry data during the study period.
- A list of requests recorded by the system over a time interval.
- A list of schools, followed by lists of classes and students within each school.

The sampling frame should be close to the target population. A frame that misses units, has duplicate records, or contains out-of-scope units will create bias or alter selection probabilities.

Units in the design need to be named accurately:

- **Unit of analysis**: the entity that the statistical conclusion speaks about, such as a user, device, organization, or session.
- **Sampling unit**: the entity selected at a stage of the sampling process, such as a household, server, or school cluster.
- **Observation unit**: the entity that directly provides the recorded value.
- **Record**: a row or data storage structure; one unit can generate multiple records.

For example, a user behavior study might select accounts as sampling units, record each session as an observation unit, and use the user as the unit of analysis. If 50 sessions from one person are treated as 50 independent people, the sample size will be inflated and uncertainty will be underestimated.

## 4. Sample and quantities to estimate

A **sample** is a subset of units selected or observed from a population according to a defined procedure. Let the finite population have `N` units and the sample have `n` units:

\[
U=\{1,2,\ldots,N\},\qquad
s\subseteq U,\qquad |s|=n.
\]

Some population quantities of common interest:

- Population mean `μ`.
- Population proportion `p`.
- Population total `T`.
- Population variance `σ²`.
- Quantiles, event probabilities, or relationships between variables.

Fixed quantities of the population are called **parameters**. They are usually unknown and are the targets to be estimated.

From the sample, we compute **sample statistics**, for example:

\[
\bar X=\frac1n\sum_{i=1}^nX_i,
\]

\[
\hat p=\frac1n\sum_{i=1}^n I_i,
\]

where `Iᵢ=1` if the `i`-th unit has the characteristic of interest and 0 otherwise.

A sample statistic varies across different samples. The population parameter is held fixed in the inference model; the variation of the sample statistic is the source of sampling error.

## 5. Census and sample survey

### Census

A **census** collects data from every unit in a defined finite population.

Advantages:

- No sampling error for the population that is fully covered and accurately measured.
- Can describe small subgroups for which a randomly selected sample might not have enough observations.
- Useful when the population size is small or data is recorded automatically at low cost.

Limitations:

- Time-consuming, costly, and resource-intensive if the population is large.
- Can still have measurement errors, omissions, duplicates, nonresponse, or processing errors.
- A continuously changing population can make it impossible to complete full collection at the same point in time.

A census does not equate to perfect data. If system logs do not record requests dropped before the collection point, "all logs" are still not all actual events.

### Sample survey

A **sample survey** (or **sample study**) collects data from a part of the population. If the sampling and measurement design is appropriate, parameters can be estimated at lower cost.

Advantages:

- Reduces cost and time.
- Allows deeper measurement on each unit.
- Suitable when measurement is expensive or destructive.

Limitations:

- Has sampling error.
- Results depend on the design and selection mechanism.
- Small or unrepresentative samples may miss important groups.

Sampling does not automatically produce representativeness. Representativeness depends on the selection method, coverage, response rate, measurement method, and inference goal.

## 6. Probability sampling and selection probability

In **probability sampling**, each unit in the population belonging to the frame is assigned a known and positive selection probability by design.

For unit `i`, denote the first-order inclusion probability:

\[
\pi_i=P(i\in s).
\]

The condition `πᵢ>0` ensures the unit has a chance of being included in the sample. Knowing selection probabilities allows constructing estimators and evaluating sampling error under the design.

If all units have the same selection probability, the design is *self-weighting* at the unit level. If probabilities differ, weights must be considered to reflect the design.

A probability design does not guarantee that the realized sample always matches the population in every characteristic. It allows describing the selection mechanism and quantifying variation due to sampling within the assumptions of the design.

## 7. Simple random sampling

In **simple random sampling** (SRS), every sample of the same size `n` has an equal probability of being selected.

With sampling without replacement from a population of `N` units:

\[
P(s)=\frac1{\binom Nn}
\]

for each subset `s` of `n` elements. The inclusion probability of each unit is:

\[
\pi_i=\frac nN.
\]

### Example

A team has 1,000 eligible accounts and wants to select 100 accounts for a survey. Number the accounts from 1 to 1,000, then use a random number generator to select 100 distinct numbers. Each account has selection probability `100/1000=0,1`.

The advantage of SRS is that it is simple, easy to explain, and provides the foundation for many estimation formulas. A limitation is that a complete sampling frame is needed; small subgroups may have too few representatives by chance.

### With replacement and without replacement

- **With replacement:** after selecting a unit, that unit is returned to the frame before the next selection. A unit can be selected multiple times.
- **Without replacement:** a selected unit is not selected again in the same sample.

Surveys of people or accounts usually sample without replacement to avoid duplicate recording. Some theoretical models use sampling with replacement for analytical convenience.

## 8. Stratified sampling

In **stratified sampling**, the population is divided into disjoint strata covering the entire population. Then samples are drawn separately within each stratum.

For example, users can be divided by region, service plan, or device group. We select a number of accounts from each stratum to ensure small groups still have representation.

If stratum `h` has `N_h` units and `n_h` units are drawn by SRS without replacement within that stratum, the selection probability of a unit in the stratum is:

\[
\pi_{hi}=\frac{n_h}{N_h}.
\]

The population mean can be estimated by a weighted average according to stratum size:

\[
\hat\mu_{st}=\sum_{h=1}^{H}
\frac{N_h}{N}\bar X_h,
\qquad N=\sum_{h=1}^{H}N_h.
\]

### When should we stratify?

- Strata differ substantially on the characteristic being measured.
- Within each stratum, units are relatively homogeneous.
- Enough observations need to be ensured for small subgroups.
- Separate results need to be reported by subgroup.

Stratification can increase precision if strata are chosen sensibly and proper weights are used. If the same number of units is drawn from strata of very different sizes, one must not take a simple average of the strata to represent the population; appropriate weights must be computed.

## 9. Cluster sampling

In **cluster sampling**, the population is divided into natural clusters, and then a number of clusters are selected. All units in the selected clusters can be observed, or further sampling can be done inside the clusters.

Examples:

- Randomly select a number of schools and survey students in those schools.
- Select a number of servers and collect requests processed on those servers.
- Select a number of operating days and analyze all sessions on those days.

Unlike stratification, stratification samples from every stratum, whereas cluster sampling usually selects only a subset of clusters. Ideally in a simple cluster design, clusters should reflect the diversity of the population; units within the same cluster can be correlated with one another.

If observations in the same cluster are similar, the effective sample size is usually smaller than the total number of data rows. Ignoring intracluster correlation can cause standard errors to be underestimated.

## 10. Multistage sampling and probability proportional to size

In **multistage sampling**, selection occurs across multiple levels. Example:

1. Select provinces or regions.
2. Select schools within regions.
3. Select classes within schools.
4. Select students within classes.

The probability that a final unit is selected equals the product of the conditional probabilities at the stages (when the design has the corresponding sequential selection structure). Probabilities at each level must be saved to compute final weights.

In some designs, larger clusters are selected with higher probability. This approach is called **probability proportional to size** (PPS). If probabilities are not adjusted at subsequent stages, some final units may end up with different inclusion probabilities.

Multistage designs reduce cost when the population is dispersed, but the analysis must properly reflect the sampling levels.

## 11. Systematic sampling

In **systematic sampling**, we arrange the frame in an order, randomly pick a starting point, and then take every `k`-th unit.

If there are `N` units and approximately `n` units are needed, the selection interval is roughly:

\[
k\approx\frac Nn.
\]

For example, with 1,200 records and needing to select 120 records, randomly pick a starting point from 1 to 10, then take positions spaced by 10.

Advantages are ease of implementation and even distribution of the sample across the list. However, if the list order has a periodicity matching the selection interval, the sample can be biased. For example, a list alternating work shifts on a 10-row cycle; taking every 10th row might select only one type of shift.

Therefore, one must check the frame ordering and periodicity before using systematic sampling.

## 12. Non-probability sampling

In **non-probability sampling**, the probability that a unit is included in the sample is not fully known by design. Common approaches include:

- **Convenience:** selecting people or records that are easy to reach.
- **Voluntary response:** participants decide for themselves whether to respond.
- **Quota:** recruiting until target counts in predefined groups are met, without random selection within each group.
- **Snowball:** participants refer other people.
- **Purposive:** the researcher selects cases meeting specific criteria.

These methods can be useful for exploratory research, questionnaire testing, finding rare groups, or when no sampling frame exists yet. However, one cannot automatically use SRS sampling error formulas to make inferences for a non-probability sample.

For example, an in-app popup survey only collects answers from users who see the invitation and choose to respond. Users with very good or very bad experiences may have different motivation to respond than the rest. Increasing the number of responses does not automatically eliminate this self-selection mechanism.

## 13. Sample weights and adjusting selection probabilities

In a probability design, if unit `i` has inclusion probability `πᵢ`, the basic design weight is:

\[
w_i=\frac1{\pi_i}.
\]

A unit with a lower selection probability represents more units in the population. A Horvitz–Thompson estimator of the total is:

\[
\hat T_{HT}=\sum_{i\in s}\frac{y_i}{\pi_i}.
\]

If selection probabilities are equal, weights are equal and the ordinary sample mean matches an SRS design. If probabilities differ, ignoring weights can bias the estimator under the design.

In practice, weights may be further adjusted to compensate for nonresponse or calibrated to known group totals. Adjustment requires assumptions: for example, within each adjustment class, respondents and nonrespondents behave sufficiently similarly with respect to the quantity being estimated.

Weighting is not an automatic fix for every bias. If a group has zero chance of appearing in the data, one cannot simply multiply the weights of remaining groups to recover never-observed information without additional assumptions.

## 14. Sampling error and non-sampling error

**Sampling error** arises because only a sample is observed instead of the whole population. If a probability design and an appropriate model are used, this variation can be estimated.

**Non-sampling error** arises from other causes, for example:

- Missing units in the sampling frame.
- Nonresponse or refusal to participate.
- Misleading questions or inaccurate measurement instruments.
- Duplicate records, bad formatting, or lost data.
- Errors in coding, data entry, table joins, or processing.
- Participants changing behavior because they know they are being observed.

Non-sampling error can occur even in a census. A very large sample can have small sampling error yet still yield wrong conclusions if affected by measurement or selection bias.

They can be distinguished as follows:

| Aspect | Sampling error | Non-sampling error |
|---|---|---|
| Origin | Selecting a subset of the population | Coverage, response, measurement, processing, or model |
| Can it be reduced by increasing sample size? | Usually yes, if design stays the same | Not necessarily; sometimes larger samples increase total error |
| Can it be estimated from the design? | Yes with an appropriate probability design | Often hard to quantify completely |
| Present in a census? | No for a fully covered finite population | Yes |

## 15. Types of bias in data collection

### 15.1. Coverage bias

**Coverage bias** occurs when the sampling frame omits some groups or includes units outside the target population. For example, a survey conducted only through a mobile app will miss users who access exclusively via the web interface if that group is not in the frame.

### 15.2. Selection bias

**Selection bias** occurs when the mechanism bringing units into the sample is related to the characteristic being studied in an unhandled way. For example, analyzing only successful login sessions to estimate the login failure rate excludes the very sessions that failed.

### 15.3. Nonresponse bias

**Nonresponse bias** occurs when nonrespondents differ from respondents on the quantity of interest. A low response rate is a signal to check, but a low rate by itself does not prove bias; what matters is the difference between the two groups.

### 15.4. Measurement and response bias

Measurement bias occurs when the recorded value differs from the true value to be measured. Causes can be skewed system clocks, counters dropping events, ambiguous questions, inappropriate scales, or respondents misremembering.

In surveys, leading questions, question order, language, response channel, and how concepts are explained can alter answers.

### 15.5. Survivorship bias and conditioning bias

**Survivorship bias** appears when analyzing only units that still survive or remain present at the end of a period. For example, evaluating stability only on servers that were never removed from a cluster omits servers that failed and were replaced.

A related bias appears when keeping only cases that satisfy a condition influenced by multiple variables. Conditioning in this way can create a spurious association between variables that are unrelated in the population.

### 15.6. Temporal bias

Data collected in one interval does not represent all times if behavior or the system changes by season, hour of day, software version, or external events. One must define the time window and check stability before pooling data.

## 16. Nonresponse and missing data

Not every selected unit provides complete data. One must distinguish:

- Unit nonresponse: a selected unit provides no observations.
- Item nonresponse (partial missingness): a unit participates, but some variables are not recorded.
- Attrition (loss to follow-up): a unit participates initially but disappears in subsequent measurements.

In statistics, three missing-data mechanisms are commonly described:

- **MCAR** (*Missing Completely At Random*): the probability of missingness is unrelated to observed or unobserved data.
- **MAR** (*Missing At Random*): after conditioning on observed variables, the probability of missingness no longer depends on the missing value.
- **MNAR** (*Missing Not At Random*): the probability of missingness still depends on the unobserved value or a specific missingness mechanism.

These labels describe statistical assumptions and cannot be concluded merely by looking at the proportion of empty cells. One must understand the collection process, compare respondents and nonrespondents, and perform sensitivity analyses when assumptions are hard to verify.

One should not by default replace every missing value with 0. The value 0 can be a valid observation, distinct from not knowing the value.

## 17. Random sampling differs from random assignment

Two operations are often confused:

- **Random sampling**: selecting units from a population to form a sample. Its main goal is to support generalizing from the sample to the population.
- **Random assignment**: allocating participating units into treatment or control groups. Its main goal is to balance expected confounding factors across groups to estimate causal effects.

A study can use one operation, both, or neither. For example, an A/B test on active users may randomly assign accounts to interface A or B, but the set of active users is not a random sample of everyone who might use the product.

Random assignment supports reasoning about the effect of an intervention within the participating group, but does not automatically guarantee generalizability to all users. Generalizability also depends on recruitment and the experimental context.

## 18. Timing design and collection procedure

### Cross-sectional study

Collects data at one point in time or within a short window to describe the state of a population. For example, measuring memory usage of processes at the moment of sampling.

### Longitudinal study

Collects repeated measurements on the same units or the same sample structure over multiple time points. For example, tracking the latency of the same group of servers every day for three months.

Longitudinal studies can detect changes over time, but must handle attrition, changing sample composition, and dependence across repeated measurements on the same unit.

### Time-based sampling

If data is collected over time intervals, one must define:

- Measurement window length.
- Time zone and rules for handling day boundaries.
- How system downtime or connection loss is handled.
- Which events count as one occurrence.
- Whether sampling is regular in time or triggered only when events occur.

For example, taking a snapshot of the number of open connections every minute differs from recording every connection open/close event. The two procedures produce two different types of data and cannot substitute directly for one another.

## 19. Example: collecting server performance data

A team wants to estimate the median latency of all API requests in one week.

**Step 1 — Define the target population:** all valid API requests during the week, including both successful and failed requests if the research question covers both.

**Step 2 — Define the unit:** one API request is the unit of analysis. Each record needs a timestamp, route code, status, and latency if measurable.

**Step 3 — Build the frame:** logs must cover all server clusters, deployment regions, and request types. Requests dropped before logging must be checked.

**Step 4 — Choose the design:** if all logs can be collected and stored, a census of recorded events may be suitable. If the data is too large, probability sampling by API route or by time frame can be used, with selection probabilities saved.

**Step 5 — Check for bias:** failed requests may lack a latency field; slow requests may time out before logging completes; some regions may drop logs under overload. Computing the median only from records that have latency can underestimate the problem if missing records are concentrated among slow requests.

**Step 6 — Report the scope:** clearly state that results apply to recorded requests, which API routes are covered, and which periods have missing data.

This example shows that having millions of log lines does not automatically guarantee the data covers the target population properly.

## 20. Example: designing a user survey

A team wants to estimate the proportion of users who encounter difficulty completing a task.

1. Define "user" as an account, individual, or organization; avoid counting one person as multiple units if they have multiple accounts.
2. Define the target time window, such as users active in the last 30 days.
3. Build a frame of eligible accounts and remove duplicate records according to a defined rule.
4. Stratify by device type or service plan if needed to ensure small groups have enough observations.
5. Randomly sample within each stratum and save selection probabilities.
6. Send invitations using a uniform procedure; record counts of invitations, responses, refusals, and unreachable units.
7. Ask neutral questions, clearly defining "difficulty" and the recall window.
8. Compare known characteristics of respondents and nonrespondents; consider weight adjustment if assumptions hold.
9. Report sample size, response rate, selection method, weights, and generalization limits.

One should not interpret the proportion among voluntary respondents as the proportion for all users if the self-selection mechanism has not been addressed.

## 21. Sample size and precision

Sample size affects estimator variability, but does not replace good design.

In simple random sampling without replacement from a finite population, define the population variance under the finite-sample convention as:

\[
S_U^2=\frac1{N-1}\sum_{i=1}^{N}(X_i-\mu)^2.
\]

The standard error of the sample mean is:

\[
SE(\bar X)=\frac{S_U}{\sqrt n}
\sqrt{1-\frac nN},
\]


For estimating a proportion in an independent binomial model, the approximate standard error is:

\[
SE(\hat p)=\sqrt{\frac{p(1-p)}n}.
\]

To plan sample size for a proportion with margin of error `e` and normal multiplier `z`, a commonly used approximation formula is:

\[
n\approx\frac{z^2p(1-p)}{e^2}.
\]

When `p` is unknown, choosing `p=0,5` yields the largest conservative sample size in this formula. The formula relies on simple probability sampling and normal approximation; stratification, clustering, weights, response rates, and analytical goals can change the required sample size.

### Design effect

The **design effect** (`DEFF`) compares the variance of a complex design with the variance of SRS of the same sample size:

\[
DEFF=\frac{Var_{design}(\hat\theta)}
{Var_{SRS}(\hat\theta)}.
\]

If `DEFF>1`, the design has larger variance than the corresponding SRS; this often occurs in cluster sampling with positive intracluster correlation. A large nominal sample size can have a smaller effective sample size due to dependence structures and unequal weights.

Increasing sample size helps reduce random error when assumptions hold, but does not automatically fix coverage, nonresponse, or measurement biases.

## 22. Data quality and reproducibility

A reliable collection process needs to record how the data was generated, not just store the final values.

Information that should be managed alongside the data includes:

- Definition of the target population and eligibility criteria.
- Sampling frame version and frame creation timestamp.
- Selection method, random seed if using a reproducible selection algorithm, and selection probabilities.
- Collection time, time zone, application version, and measurement configuration.
- Variable definitions, units of measurement, rounding rules, and missing-value coding.
- Counts of units invited, selected, responded, excluded, and reasons for exclusion.
- Data cleaning, joining, deduplication, and transformation steps.

Basic quality checks:

1. Check record counts and duplicate identifier keys.
2. Check value ranges, units of measurement, and data types.
3. Check impossible timestamps, event ordering, and time zones.
4. Check missingness rates by group, time, and device type.
5. Reconcile total event counts against an independent counter if available.
6. Version the data and transformation pipeline for reproducibility.

In system data, one must distinguish "no event occurred", "event was not recorded", and "value unknown". These three states should not all be coded together as the number 0.

## 23. Common mistakes

| Mistake | Why is it wrong or insufficient? | How to fix |
|---|---|---|
| Calling any collected data a representative sample | Self-selection or lack of coverage can make the sample differ from the population | Describe target population, frame, and selection method |
| Confusing target population with sampling frame | The frame may omit units or add out-of-scope units | Compare the two sets and state uncovered parts |
| Treating each data row as an independent unit | One person or device can generate multiple dependent records | Identify the unit of analysis and repeated structure |
| Thinking a census has no error | Data can still be lost, duplicated, or mismeasured | Check non-sampling error and recording quality |
| Using SRS formulas for a convenience sample | Selection probabilities are not defined under SRS | Use a model matching the design or limit inference |
| Confusing stratification with cluster sampling | Stratification samples from every stratum; clustering usually selects some clusters | Identify which level is selected and which level is observed |
| Ignoring unequal selection probabilities | Groups with higher probability may carry excessive weight | Use design weights and corresponding analysis methods |
| Thinking larger sample sizes always remove bias | Systematic bias can persist even with a huge sample | Fix the frame, recruitment process, and measurement tool |
| Confusing random sampling with random assignment | One supports generalization, the other supports causal inference | State the purpose of each operation clearly |
| Treating missing values as 0 | Unobserved differs from an observed 0 | Code separately and model the missingness mechanism |
| Analyzing only surviving units | Can create survivorship bias | Track dropped units and reasons for leaving the sample |
| Not recording timestamps and procedure versions | Hard to explain changes or reproduce results | Store collection metadata and data versions |

## 24. Procedure for designing a data collection mechanism

When starting a study or data pipeline, carry out the following:

1. **Write the research question:** identify the quantities and conclusions to be made.
2. **Define the target population:** state units, scope, time period, and eligibility criteria.
3. **Identify units:** distinguish units of analysis, sampling, observation, and records.
4. **Evaluate the sampling frame:** check coverage, duplicate records, and out-of-scope units.
5. **Choose the method:** census, SRS, stratified, cluster, multistage, systematic, or non-probability.
6. **Record selection probabilities:** save `πᵢ` and weights when the design requires them.
7. **Standardize measurement:** define variables, units, tools, time windows, and processing rules.
8. **Plan for nonresponse:** track response, attrition, and missing data by group.
9. **Check quality:** check duplicates, value ranges, timestamps, missingness, and source reconciliation.
10. **Determine inference method:** choose estimators and standard errors appropriate for the actual design.
11. **Report limitations:** state clearly which groups are covered, which groups might be missed, and how far conclusions may be generalized.

Before analyzing, ask yourself:

- Is the target population defined clearly enough?
- Does the sampling frame cover that population?
- Can one unit generate multiple records?
- Are selection probabilities known and positive for target units?
- Is there dependence from stratification, clustering, time, or repeated measurement?
- Could nonresponse and missing values be related to the outcome being measured?
- Do the error and weight formulas match the design actually used?

## 25. Key takeaways

- The target population is the group to infer about; the sampling frame is the practical mechanism used to select units; the sample is the part selected or observed.
- Unit of analysis, sampling unit, observation unit, and record can differ.
- Parameters describe the population; sample statistics are computed from data and vary across samples.
- A census has no sampling error for a fully covered population, but still has non-sampling error.
- Probability sampling has known and positive inclusion probabilities; non-probability sampling does not automatically support SRS design-based inference.
- SRS samples with equal probability; stratification samples within every stratum; cluster sampling selects some clusters; multistage selects across multiple levels; systematic sampling selects at fixed intervals after a random start.
- The basic design weight is `1/πᵢ`; weights cannot automatically fix groups that are completely omitted.
- Coverage, selection, nonresponse, measurement, survivorship, and temporal biases can skew conclusions even with large sample sizes.
- Random sampling supports generalization; random assignment supports evaluating intervention effects.
- Sample size affects precision, but the quality of the frame, measurement, and collection mechanism determines whether conclusions are trustworthy.
