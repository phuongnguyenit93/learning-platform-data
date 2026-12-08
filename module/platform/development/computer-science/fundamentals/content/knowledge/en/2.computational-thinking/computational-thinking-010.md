# Distinguishing Correlation, Causation, and Testable Hypotheses

In data analysis, two phenomena occurring together **is not enough to conclude that one causes the other**. A system runs slowly when CPU utilization is high; one UI variant shows a higher conversion rate; an AI model predicts accurately on collected data—each observation is useful, yet we must ask: **Is this a statistical association, a causal effect, or merely an untested hypothesis?**

This lesson belongs to the **Computational Thinking** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Distinguishing these three concepts helps learners model problems, design algorithms and experiments, understand data limits, and justify engineering decisions when working with programs, operating systems, networks, databases, and AI.

## 1. Learning Objectives

After studying this lesson, readers can:

1. Define **correlation**, **causation**, and a **testable hypothesis**, pointing out how they differ.
2. Distinguish three common explanations for a correlation: direct effect, reverse causation, and **common cause**.
3. Recognize confounding variables, selection bias, coincidence, and reversal when aggregating data.
4. Write hypotheses with measurable variables, clear evaluation criteria, and outcomes capable of falsifying the hypothesis.
5. Sketch a controlled experiment, interpret results, and state conclusion limits.
6. Use data structures, algorithms, and simple statistical tools to verify observations without mistaking computation for causal proof.

## 2. Three Core Concepts

| Concept | Question It Answers | Characteristics | Example |
| --- | --- | --- | --- |
| **Correlation** | Do two quantities vary together in observed data? | Describes association; does not establish cause | As traffic rises, server response time often rises too |
| **Causation** | If we actively change **X** while appropriately controlling other factors, does **Y** change because of X? | Requires reasoning and evidence of impact | Enabling a compression mechanism reduces transmitted bytes for the same data and measurement conditions |
| **Testable hypothesis** | What do we predict, and what observation can support or refute that prediction? | A clear statement that can be measured and tested against evidence | “Enabling response compression reduces mean JSON response size by at least 10% on the defined request set” |

**Correlation is a descriptive finding; causation is a conclusion about effect; a hypothesis is a statement proposed before or during investigation to be tested further.**

A hypothesis can state an **association** (“X and Y are positively correlated”) or **causation** (“changing X increases Y”). Both must have appropriate verification methods. Testing a hypothesis does not automatically prove causation.

### 2.1. Phrasing accurately according to evidence strength

Consider metrics from a system:

- **Observation:** “Over the past week, minutes with CPU above 80% often had higher response times.”
- **Hypothesis:** “CPU saturation is one cause of slow responses.”
- **Verification plan:** “Compare latency in an experiment designed to vary CPU capacity while controlling traffic load and related configuration.”
- **Qualified conclusion:** “Under the stated test conditions, adding CPU capacity reduced measured latency.” This conclusion applies only within the tested configurations and load levels.

Do not jump straight from an observation to “high CPU **causes** latency” without knowing how the data was generated.

## 3. Understanding Correlation: What Does It Measure?

### 3.1. Positive, negative, and near-zero correlation

When comparing two numerical variables **X** and **Y**:

- **Positive correlation:** higher X tends to go with higher Y, e.g., larger file sizes typically lengthen transfer times under comparable network conditions.
- **Negative correlation:** higher X tends to go with lower Y, e.g., higher cache hit rates tend to go with fewer database queries under matching conditions.
- **Near-zero linear correlation:** no substantial **linear** relationship is observed. That **does not mean** the two variables are completely independent or lack a nonlinear relationship.

Scatter plots reveal spread, outliers, clusters, and relationship shapes before picking a metric.

### 3.2. Pearson correlation coefficient

Given paired observations \((x_i,y_i)\), the Pearson linear correlation coefficient is computed as:

\[
r=\frac{\sum_{i=1}^{n}(x_i-\bar{x})(y_i-\bar{y})}
{\sqrt{\sum_{i=1}^{n}(x_i-\bar{x})^2\sum_{i=1}^{n}(y_i-\bar{y})^2}}
\]

Where \(\bar{x}\) and \(\bar{y}\) are the sample means. When both variables have non-zero variance, \(r\) lies between **−1 and 1**:

- **+1:** Perfect positive linear relationship among observed points.
- **−1:** Perfect negative linear relationship among observed points.
- **Near 0:** Weak or unclear linear relationship in observed data.

For instance, points \((1,2),(2,4),(3,6),(4,8)\) give **r = 1** because all lie on \(y=2x\). This coefficient **does not tell** whether X causes Y, Y causes X, or both stem from a third variable or rule.

Pearson correlation captures only **linear** association and can be heavily skewed by outliers. For monotonic yet nonlinear relationships, a rank coefficient like **Spearman** may describe the pattern better. Choosing a coefficient depends on variable types and the analytical question.

### 3.3. Python example: streaming correlation calculation

Viewed through computational thinking, the problem is: “Stream over paired numbers, update statistics, and return the correlation coefficient.” The code below updates online so it never copies the whole sample into intermediate arrays.

~~~python
from math import isfinite, sqrt

def pearson_online(cac_cap):
    n = 0
    trung_binh_x = 0.0
    trung_binh_y = 0.0
    sxx = 0.0
    syy = 0.0
    sxy = 0.0

    for x, y in cac_cap:
        x, y = float(x), float(y)
        if not (isfinite(x) and isfinite(y)):
            raise ValueError("Sample must be two finite numbers")

        n += 1
        dx = x - trung_binh_x
        trung_binh_x += dx / n
        dy = y - trung_binh_y
        trung_binh_y += dy / n

        sxx += dx * (x - trung_binh_x)
        syy += dy * (y - trung_binh_y)
        sxy += dx * (y - trung_binh_y)

    if n < 2 or sxx <= 0 or syy <= 0:
        return None  # Undefined: too few samples or constant variable.

    return sxy / sqrt(sxx * syy)

mau = [(1, 2), (2, 4), (3, 6), (4, 8)]
print(round(pearson_online(mau), 6))  # 1.0
~~~

For **n** pairs, the algorithm runs in **O(n)** time and uses only **O(1)** extra memory beyond the input stream. It guards against too few samples or zero variance; such cases **cannot** be treated as correlation 0. If real data has missing or mistyped records, define a **pair-wise** cleaning policy beforehand; never drop items from X and Y independently and misalign timestamps.

The code measures **degree of linear association**; it does not run significance tests, handle time dependence, or infer causation. Sequential measurements like per-second temperatures can be autocorrelated, so never assume all samples are independent.

## 4. Why Correlation Does Not Imply Causation

A correlation can arise through several different mechanisms. Sketch the possibilities before writing conclusions.

### 4.1. Possibility 1: X affects Y

~~~mermaid
flowchart LR
    X["X: Enable compression"] --> Y["Y: Bytes sent over network"]
~~~

If enabling compression genuinely alters transmitted bytes for identical data and test conditions, this is a testable causal relationship. The arrow's direction is a **causal mechanism hypothesis**, not something inferred automatically from a correlation coefficient.

### 4.2. Possibility 2: Reverse causation

Observing that servers with large caches handle more requests, someone might guess “increasing cache increases request volume.” Yet servers with heavy traffic might have had their caches expanded **because** demand was high. Observed correlation alone cannot distinguish the two directions.

In business data, a variable can act as both cause and effect at different times. Evaluating direction requires looking at **temporal ordering** and designing experiments.

### 4.3. Possibility 3: Common cause, or confounding variable

Suppose both CPU and latency rise when incoming request volume is heavy:

~~~mermaid
flowchart TD
    Z["Z: Request traffic"] --> X["X: CPU utilization"]
    Z --> Y["Y: Response latency"]
~~~

A correlation between X and Y can arise at least partly because **Z influences both**. Z is a **confounder** when we want to estimate X's effect on Y. We need not claim CPU has no effect on latency; rather, from observational data alone we have not isolated CPU's separate effect.

Everyday example: ice cream sales and drowning incidents can rise together in hot weather. Weather and swimming volume must be considered; you cannot conclude ice cream sales cause drowning.

### 4.4. Other possibilities: chance, sampling, and measurement

- **Statistical coincidence:** When testing many variable pairs, some show high correlation purely by chance.
- **Selection bias:** Data containing only users who purchased misses behavior from users who abandoned the app beforehand.
- **Unmeasured variables:** Data lacking request complexity, client device, bandwidth, or time zone can lead to wrong conclusions.
- **Measurement error:** Unsynchronized server clocks or misaligned log aggregation can create spurious associations.
- **Outliers:** A few extreme records can dominate a correlation coefficient.
- **Time trends:** Two series rising steadily month-over-month can correlate highly without direct interaction; inspect seasonality, baseline trends, and autocorrelation.

**Practical rule:** For every interesting correlation, list at least one direct causal mechanism, one plausible confounder, one data/sampling explanation, and a test to distinguish among them.

## 5. Causation: What Happens If We Intervene?

### 5.1. Counterfactual thinking

The causal claim “X changes Y” implies a comparison:

> What would happen to the same unit, under matching circumstances, **if** we changed X versus **not** changing X?

Suppose a user sees UI A and completes a transaction. To know whether UI B would have changed **that exact user's** outcome at that exact moment, we need the counterfactual outcome had they seen B. Yet in one interaction, we only ever observe **one** of the two outcomes. That is the core challenge of causal inference.

Common notation:

- \(Y_i(1)\): Potential outcome of unit \(i\) under treatment.
- \(Y_i(0)\): Potential outcome without treatment.
- \(Y_i(1)-Y_i(0)\): Individual causal effect for unit \(i\), usually never directly observed in both terms.
- \(\mathbb{E}[Y(1)-Y(0)]\): Average treatment effect across the target population (**ATE**).

We cannot simply compare two users who already differ in intent, device, and experience and call the difference the effect of the UI.

### 5.2. Why randomized experiments help

A **randomized controlled experiment** assigns eligible units to treatment or control via an appropriate random mechanism. Done well, this makes the two groups comparable **in expectation** across pre-treatment factors, including unobserved ones.

Execution conditions still matter greatly:

1. Both groups must be **defined and assigned** properly, avoiding group switching driven by user behavior.
2. Vary only the studied intervention as far as controllable; do not alter multiple factors at once and attribute the whole difference to one.
3. Collect outcomes under **the same rules**, measurement window, and eligible population.
4. Sample size must suffice for acceptable estimation precision; randomization **does not** guarantee perfectly balanced groups in small trials.
5. Track non-compliance, crossover, attrition, or interference between units.
6. Report applicability scope: an effect in an experiment on user group A does not automatically generalize everywhere or forever.

A well-designed experiment typically provides stronger causal evidence than raw observational correlation, yet **not every experiment is valid**, and not every question can or should be tested experimentally.

### 5.3. When randomized experiments are impossible

With observational data, researchers may use stratification, confounder adjustment, matching, interrupted time series, difference-in-differences, or other causal inference methods. Each method carries **assumptions**.

For example, comparing error rates before and after an OS upgrade might show improvement from the upgrade—or from lower traffic, changed input data, or resolved network outages. A **before/after** comparison alone cannot assign cause.

Difference-in-differences compares change in the treated group against change in a control group, usually requiring a **parallel trends** assumption absent treatment. Without justifying that assumption, results remain estimates built on strong hypotheses.

## 6. Simpson's Paradox: Aggregated Data Can Reverse Conclusions

Simpson's paradox occurs when a trend seen within **subgroups** differs from—or even reverses—the trend after **combining groups**. This is a classic case of ignoring sample composition.

Suppose we compare success rates of two algorithms **A** and **B** across two problem difficulties:

| Problem Difficulty | Algorithm A | Rate A | Algorithm B | Rate B |
| --- | --- | ---: | --- | ---: |
| **Easy** | 18 solved / 20 | **90%** | 80 solved / 100 | 80% |
| **Hard** | 30 solved / 100 | **30%** | 4 solved / 20 | 20% |
| **Combined total** | 48 solved / 120 | **40%** | 84 solved / 120 | **70%** |

Notice:

- In the **easy** group, A beats B by **10 percentage points**.
- In the **hard** group, A also beats B by **10 percentage points**.
- Yet **combined**, B achieves **70%**, far ahead of A's **40%**.

**Why?** Algorithm A received mostly hard problems (100/120), whereas B received mostly easy problems (100/120). The overall rate is a **weighted average**, and group weights differ sharply between A and B.

Written mathematically:

\[
p_{\text{overall}}=\frac{\sum_g s_g}{\sum_g n_g}
=\sum_g\left(\frac{n_g}{\sum_h n_h}\right)p_g
\]

Where \(s_g\) is successes, \(n_g\) is attempts, and \(p_g=s_g/n_g\) in group \(g\). Because proportions of easy/hard problems differ, overall rates can flip order.

This example **does not prove** A causes better results than B in every scenario. It only shows you must inspect sample allocation and background variables before comparing. Even after stratifying by difficulty, other variables may still influence results.

### 6.1. Data structure thinking

For large datasets, store a hash table keyed by **(algorithm, difficulty)**; each entry holds two counters: successes and attempts. Scan each record once, update counters, and compute per-group rates.

With **n** records and **k** observed key pairs, hash-table aggregation typically takes **O(n)** average time and **O(k)** extra memory. The computation is easy; choosing the **right grouping keys** decides whether the comparison makes sense.

In SQL, per-group rates can be expressed as:

~~~sql
SELECT
    algorithm,
    difficulty,
    COUNT(*) AS attempts,
    SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) AS successes,
    AVG(CASE WHEN success = 1 THEN 1.0 ELSE 0.0 END) AS success_rate
FROM attempts
GROUP BY algorithm, difficulty;
~~~

The query assumes each row is one attempt, **success** is 0 or 1, and there are no missing values. If data contains duplicate rows for a single attempt, resolve that before computing. Indexes, query execution plans, and table size affect real-world performance.

**Lesson:** Do not jump to decisions from a single aggregate metric when groups have different characteristics and weights.

## 7. What Is a Testable Hypothesis?

### 7.1. A good hypothesis must be falsifiable

A hypothesis is neither a hunch “probably true” nor a confirmed conclusion. It is a concrete statement about data or mechanisms allowing evidence collection that can **support, fail to support, or refute** it under the proposed design.

Examples:

| Statement | Problem | How to Write as a Testable Hypothesis |
| --- | --- | --- |
| “The new app is faster.” | “Fast” lacks metric, target, and conditions | “On a fixed set of 10,000 API requests, version B reduces p95 latency by at least 15% vs. A on identical server hardware.” |
| “More practice yields better learning.” | Dosage, outcome, and duration undefined | “Over 4 weeks, the group doing 3 practice sets/day has a different mean final exam score than the 1 set/day group.” |
| “AI beats manual rules.” | “Better” has multiple meanings | “On an independent test set, the AI model achieves at least 5 percentage points higher recall than threshold rules at >= 90% precision.” |
| “Cache reduces database load.” | Load and metric unclear | “In a test with identical access patterns, enabling cache cuts DB queries per request by at least 20%.” |

A hypothesis using words like “fast,” “effective,” or “significant” must define **how to measure** rather than leaving interpretation up to readers.

### 7.2. Framework for writing clear hypotheses

Use this template:

> **Target/conditions:** Who or which system, under what circumstances?  
> **X:** Which intervention or explanatory variable is compared?  
> **Y:** What exact measured outcome, with what unit or metric?  
> **Effect size:** What difference is large enough to matter practically?  
> **Duration and criteria:** Measured how long, and what rule decides conclusions?  
> **Factors to control:** Which variables could bias the comparison?

Complete example:

> “Among eligible new users in a two-week test, UI B increases 24-hour registration completion rate from first impression by at least **2 percentage points** compared to A, when randomized by user and measured with the same event definition.”

This hypothesis defines the event, data, randomization unit, and conclusion scope. If B's rate is lower than A's, that outcome **conflicts** with predicting at least a 2-point increase; also inspect uncertainty to assess how strongly the evidence refutes the hypothesis.

### 7.3. Scientific hypothesis vs. statistical hypothesis

In a simple conversion-rate test:

- **Null hypothesis (H₀):** No difference in conversion rate between A and B in the studied population, written \(p_B-p_A=0\).
- **Alternative hypothesis (H₁):** A difference exists, e.g. \(p_B-p_A\ne0\).

If the question is “Does B improve?”, a **one-sided** test can be pre-specified before peeking at results; choosing one-sided vs. two-sided must match the actual goal. The claim “B increases by at least 2 percentage points” is a **practical effect threshold**, needing inference methods suited to evaluating that 2-point threshold rather than merely testing H₀: difference equals 0.

**Distinction:** A scientific hypothesis describes the expected mechanism or impact; H₀/H₁ are formal statistical models used in a test. Test outcomes always depend on sampling and data-structure assumptions.

## 8. From Hypothesis to Verification Plan

### 8.1. Eight-step workflow

~~~mermaid
flowchart TD
    A["1. State real-world problem"] --> B["2. Map plausible explanations"]
    B --> C["3. Formulate falsifiable hypothesis"]
    C --> D["4. Define variables, metrics, population"]
    D --> E["5. Choose verification design"]
    E --> F["6. Collect and check data quality"]
    F --> G["7. Estimate effect and uncertainty"]
    G --> H["8. Conclude within scope and iterate if needed"]
~~~

1. **Define the problem:** e.g., 5xx error rate rose after deployment.
2. **List explanations:** app change, traffic shift, data change, OS, network, or database.
3. **State hypothesis:** “The new release increases 5xx error rate under the same load.”
4. **Define measurement:** error rate = 5xx requests / total valid requests over a set time window. Agree whether retries are counted.
5. **Design comparison:** e.g., canary deploy to an equivalent server pool and compare against un-upgraded servers; note whether users/requests are routed non-randomly.
6. **Check data:** ensure complete logs, synchronized timestamps, no mixed versions.
7. **Analyze and test:** estimate rate difference with uncertainty bounds; inspect background variables.
8. **Write conclusion:** state scope, assumptions, effect magnitude, certainty, and uneliminated possibilities.

### 8.2. Identifying variable roles

In evaluating enabling a cache:

| Role | Variable | Notes |
| --- | --- | --- |
| **Intervention X** | Cache enabled/disabled | Must define cache version and policy |
| **Outcome Y** | p95 latency, DB queries/request | Measure on appropriate request set |
| **Potential confounders** | Traffic, endpoint type, payload size | Can affect both cache activation and latency if assignment is non-random |
| **Mediator** | Cache hit rate, DB access count | Lies on the causal path from cache to latency |
| **Secondary outcomes** | Stale data errors, RAM usage, ops cost | Evaluate deployment trade-offs |

If measuring the **total effect** of caching on latency, “controlling for” a mediator like cache hit rate can inadvertently remove part of the very effect being measured. Therefore never blindly throw **every** data column into a model and call the output causal. A variable's role depends on **the research question and mechanistic assumptions**.

### 8.3. Document data and decision criteria upfront

Before collecting data, specify at minimum:

- **Unit of analysis:** User, session, API request, device, or day? If one user sends many requests, requests are not automatically independent observations.
- **Sampling and assignment:** Can we randomize? If not, how will confounders be handled?
- **Start and end boundaries:** Measurement window, intervention exposure point, and late-arriving data.
- **Primary and guardrail metrics:** Target metric alongside bounds on errors, cost, latency, privacy.
- **Practical significance threshold:** Minimum difference large enough to change an engineering decision.
- **Inference method:** Estimator, confidence intervals, stopping criteria, multiple-testing handling, missing data.

Defining these upfront reduces the risk of “looking at results and picking a flattering explanation.”

## 9. A/B Testing Example: From Observation to Impact Evaluation

A team wants to know whether a new signup UI **B** improves registration completion rate over current UI **A**.

### 9.1. Design

Suppose eligible new users are randomly assigned and kept in their assigned group. Each user counts **once** among participating users; the outcome is “completes registration within 24 hours of first impression.”

Under these assumptions, illustrative data:

| Group | Users | Completed Registrations | Rate |
| --- | ---: | ---: | ---: |
| A | 1,000 | 120 | 12% |
| B | 1,000 | 150 | 15% |

- **Absolute difference:** \(15\%-12\%=\mathbf{3}\) **percentage points**.
- **Relative difference:** \((15\%-12\%)/12\%=\mathbf{25\%}\) relative to A's rate.

These two phrasings **are not equivalent**: “up 3%” is ambiguous between 3% relative and 3 percentage points. Reports should state this explicitly.

### 9.2. Uncertainty and practical significance

Under simple assumptions of independent users, valid assignment, and rates estimated from two binomial samples, the approximate standard error for the difference in proportions is:

\[
SE(\hat p_B-\hat p_A)
\approx\sqrt{\frac{\hat p_A(1-\hat p_A)}{n_A}
+\frac{\hat p_B(1-\hat p_B)}{n_B}}
\]

Substituting \(\hat p_A=0.12\), \(\hat p_B=0.15\), \(n_A=n_B=1000\):

\[
SE\approx\sqrt{\frac{0.12(0.88)}{1000}
+\frac{0.15(0.85)}{1000}}
\approx 0.0153.
\]

An approximate **95% Wald confidence interval** for the difference is:

\[
0.03\pm1.96(0.0153)
\approx[0.0001,\ 0.0599],
\]

or roughly **0.01 to 5.99 percentage points** (subject to rounding). This is purely an **illustrative calculation** under simple statistical assumptions; real problems require checking randomization, sample dependence, continuous monitoring, and suitable confidence interval methods. The interval also shows the data is **not yet certain enough** to confirm an increase of **at least 2 percentage points**, even though the observed point difference is 3 points.

**A 95% confidence interval does not mean that for this specific computed interval, the probability of containing the true parameter is 95% under frequentist interpretation.** The standard interpretation is that repeating the interval-construction procedure under the same assumptions would cover the true parameter roughly 95% of the time.

### 9.3. Common design pitfalls

- **Randomizing by pageview while analyzing by user:** One user sees both A and B, contaminating groups.
- **Not logging actual exposure:** Users who never saw the page get counted as exposed, diluting results.
- **Changing UI and ad campaign together:** Impossible to tell which change drove the result.
- **Stopping as soon as a favorable gap appears:** Repeatedly peeking at p-values and stopping early inflates false positives unless sequential testing methods are used.
- **Testing many subgroups/metrics and reporting only wins:** Increases chance discoveries.
- **Ignoring guardrail metrics:** Completion rises while error rates, load times, or support tickets rise too.

### 9.4. Technical group assignment

In-app assignment must be **sticky** so the same user does not flip between A and B across visits. Illustrative code using deterministic hashing:

~~~python
import hashlib

def nhom_thu_nghiem(user_id, experiment_id):
    key = f"{experiment_id}:{user_id}".encode("utf-8")
    byte_dau = hashlib.sha256(key).digest()[0]
    return "A" if byte_dau < 128 else "B"

print(nhom_thu_nghiem("user-42", "signup-2026"))
~~~

For unchanged inputs, assignment stays unchanged. A roughly 50/50 split assumes hash values distribute uniformly over the user IDs tested. This only **illustrates assignment**, not a full A/B testing platform: real systems need eligibility checks, exposure logging, reassignment handling, deduplication, sample-ratio mismatch checks, and user privacy protections.

Hashing only **implements group assignment**. Validity of causal inference still depends on the entire experimental design, data collection, and analysis.

## 10. Reading Test Results Without Overstating Evidence

### 10.1. What a p-value does and does not mean

In hypothesis testing, the **p-value** is the probability—**assuming H₀ and all test assumptions hold**—of obtaining a test statistic at least as extreme as the observed value in the specified direction.

It is **not**:

- The probability that H₀ is true.
- The probability that our causal conclusion is wrong.
- The probability that results repeat in the next run.
- The magnitude or practical importance of the effect.

A low p-value can serve as evidence against H₀ within the chosen model; it **cannot** rescue a badly biased experiment. Conversely, a high p-value **does not prove** two variants are equivalent; the study may simply lack sample size to detect a small effect.

### 10.2. Distinguishing three questions

1. **Is there statistical evidence of a difference?** Examine design, estimates, uncertainty intervals, and tests.
2. **How large is the difference?** Examine effect size, units, and plausible range.
3. **Does the difference matter in practice?** Weigh against cost, risk, user goals, and system requirements.

For instance, reducing mean latency by **0.2 ms** might register clearly on a massive sample yet never improve user experience. Conversely, reducing by **100 ms** on a small sample may matter greatly yet warrant further testing to confirm.

### 10.3. Statistics do not replace systems understanding

In computer science, measurements can be affected by:

- **Operating systems:** process scheduling, garbage collection, page cache, background jobs.
- **Networks:** latency, packet loss, route shifts, CDN cache.
- **Databases:** indexes, locks, cache warm-up, query plans, competing load.
- **Input data:** ratio of easy/hard requests, payload sizes, sampling times.
- **Code and experimentation:** random number generators, seeds, software versions, reproducibility.

Technical measurements typically combine **logs, system metrics, causal models, and verification plans**. Running more statistical tests on flawed data never fixes a broken experiment design.

## 11. Practical Analysis Pattern in Software Engineering

Suppose a service starts throwing errors after a deployment while CPU usage rises. Three questions map to three approaches:

| Level | Question | Action Needed |
| --- | --- | --- |
| **Descriptive / correlational** | Did CPU and errors rise together? | Align logs by time window and version, chart metrics, compute summary stats |
| **Explanatory / causal** | Which change drove errors up? | Identify changed variables, trace request paths, check confounders, run controlled checks |
| **Hypothesis** | Is “The new release increases errors on endpoint X above N concurrent requests” true? | Build repeatable benchmark, define N, error metric, and falsification criterion |

Computational thinking shows up through four moves:

1. **Decomposition:** split into network, application, database, and OS to localize the fault.
2. **Pattern recognition:** compare time series, endpoint groups, versions, and load.
3. **Abstraction:** sketch a causal diagram of key variables instead of stuffing every detail into one model.
4. **Algorithm design & verification:** write metric collectors, group data, run repeatable tests, and check processing complexity.

A monitoring tool can spot co-moving metrics and suggest hypotheses. However, **an automated alert does not prove root cause**. Conclusions still need architectural understanding and collected data.

## 12. Common Reasoning Fallacies

| Fallacy | Example | Remedy |
| --- | --- | --- |
| **Co-occurrence equals causation** | Users and errors rose together, so “users cause errors” | Normalize per request, inspect error rate per request and load factors |
| **Confusing temporal order with cause** | Errors started after deploy, so deploy caused them | Compare configs, timing, control groups, and concurrent changes |
| **Ignoring confounders** | B has higher success rate while receiving easier problems | Stratify, balance groups, use proper assignment design |
| **Treating r = 0 as independence** | r near 0 means X is unrelated to Y | Plot data, check nonlinear relations and subgroups |
| **Picking metrics after seeing results** | Reporting only one pretty metric out of dozens tested | Pre-specify primary metrics; report unfavorable metrics too |
| **Confusing predictive correlation with intervention cause** | A symptom predicts disease well, so fixing it cures disease | Separate prediction from causal inference; study mechanism and intervention |
| **Confusing lack of evidence with evidence of no effect** | High p-value means two versions perform identically | Inspect uncertainty bounds, statistical power, and equivalence testing |
| **Forgetting sample independence** | Treating 100,000 requests from 100 users as 100,000 independent users | Analyze at the proper clustering unit and account for dependence |
| **Ignoring external validity** | Benchmarking on a workstation and claiming results hold on embedded devices | Test target hardware, loads, and operating conditions |

## 13. Practice Exercises

### Exercise 1 — Classify statements

Given three sentences:

A. “On days with high traffic, average CPU is higher.”  
B. “Increasing CPU cores from 2 to 4 in the same benchmark will cut p95 latency by at least 20%.”  
C. “Increasing CPU cores in a controlled experiment reduced p95 latency on the tested request set.”

Identify which is a **correlational observation**, a **testable causal hypothesis**, and a **qualified causal conclusion**, and state what extra evidence is needed to accept C.

### Exercise 2 — Spot the confounder

A school notices students who spend more hours on an online learning app earn higher grades. Propose at least three distinct explanations, including a confounder. Then design a study to test whether the app improves test scores.

### Exercise 3 — Compute correlation

Given pairs (concurrent requests, latency in ms):

\[
(1,10),(2,20),(3,30),(4,40)
\]

a) What is the Pearson coefficient?  
b) From this data, can we conclude increasing concurrent requests causes higher latency?  
c) If one extreme outlier appears, what must be checked before recomputing correlation?

### Exercise 4 — Simpson's paradox

Using the algorithm A/B table in Section 6:

a) Recalculate overall rates for A and B.  
b) Explain why choosing an algorithm based solely on overall rate can be wrong.  
c) Propose an experimental design that compares the two algorithms more fairly.

### Exercise 5 — Design a verification

Evaluate the hypothesis:

> “Caching reduces database queries without raising stale-data response rate above the allowed threshold.”

Identify the intervention variable, at least two outcome metrics, one confounder, how you would assign the test, and what signal would make you reject deployment.

## 14. Answer Hints

**Exercise 1:** A describes a correlation. B is a hypothesis with an intervention variable, p95 metric, and predicted threshold, though it should also specify target workload, benchmark, and duration. C is a qualified causal conclusion if backed by a credible experiment; we need to know load assignment, repetitions, uncertainty, configuration, and any concurrently changed factors.

**Exercise 2:** Maybe the app helps students learn better; conscientious students study harder so they both use the app more and score higher; supportive families provide both app access and academic help; or high-scoring students were encouraged to use the app. You could design a trial randomly assigning eligible students, standardizing curriculum, measuring baseline and final scores on the same rubric, while protecting student welfare.

**Exercise 3:** a) **r = 1**. b) **Not yet**, because perfect correlation across four points still does not establish causation. c) Check whether the outlier is a logging bug, unit mismatch, or genuine event; plot the data and check how heavily conclusions depend on one point.

**Exercise 4:** a) A = 48/120 = **40%**, B = 84/120 = **70%**. b) B received many easy problems while A received many hard problems, so overall rates are skewed by sample mix. c) Run both algorithms on the same problem set under equivalent conditions, or randomize and balance difficulty; analyze both per-group and overall results.

**Exercise 5:** Intervention X is cache policy on/off; outcomes can be DB queries per request and stale-response rate. Confounders include endpoint type, traffic volume, or temporal request distribution. Assign eligible units/requests stably, noting shared caches can cause interference between groups. Reject deployment if stale-data risk exceeds the defined threshold or guardrail metrics degrade seriously despite fewer DB queries.

## 15. Knowledge Summary

**Correlation** is a prompt to ask questions; **causation** is a conclusion about what changes when we intervene; a **testable hypothesis** turns an idea into a prediction that can be tested and refuted. Distinguishing them prevents confusing **data description**, **outcome prediction**, and **decisions to change a system**.

In computer science, a program can compute correlation rapidly, SQL can aggregate millions of rows, and an AI model can predict accurately. Yet **a correct algorithm does not guarantee a right interpretation**: we still need to understand how data was generated, how the system works, experiment design, measurement error, and conclusion limits. That is the value of computational thinking when moving from numbers to well-founded engineering decisions.
