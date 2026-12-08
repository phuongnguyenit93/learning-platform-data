# Resources: Using Three-Point Estimation to Express Uncertainty

## 1. Why a Single Number Is Usually Not Enough

When planning testing, a team needs to estimate effort, duration, staffing, and supporting resources. A single number like "5 days" can create a false sense of certainty beyond what is actually known. Work can take longer due to hard-to-prepare data, unstable environments, emerging defects, or unavailable specialists.

**Three-point estimation** represents a task using three possibilities:

- **Optimistic (O):** duration or effort if conditions are favorable with few obstacles.
- **Most likely (M):** the most probable outcome under the stated conditions.
- **Pessimistic (P):** duration or effort if justifiable obstacles appear, yet still within assumed bounds.

The three points are not three separate commitments. They describe an uncertainty range so the team understands what might shift and plans more realistically.

In **VALIDATION_TESTING_STRATEGY**, three-point estimation is useful when planning testing activities with notable variability, such as designing tests for new requirements, preparing complex data, integrating environments, analyzing defects, performance testing, or coordinating with vendors. It also helps forecast staffing, devices, environments, and contingency time.

## 2. The Three Points: O, M, and P

### 2.1. Optimistic — O

O is a favorable yet plausible scenario based on specific conditions:

- Requirements and acceptance criteria are clear.
- Data is available or easy to generate.
- Environments operate stably.
- People with the right skills are available.
- No major issues requiring deep investigation emerge.

Do not use O as a mandatory target or an "absolute minimum time" without basis. It describes a good case achievable when favorable assumptions hold.

### 2.2. Most Likely — M

M is the outcome considered most probable under normal conditions:

- A few questions need clarification.
- Some data or environment setup is required.
- Minor defects may occur and need investigation.
- Work proceeds as the team typically experiences.

M does not necessarily equal the midpoint of O and P. If most past runs cluster around one end, M may sit closer to one side of the estimate range.

### 2.3. Pessimistic — P

P is a well-founded unfavorable scenario, for example:

- A dependency is unstable.
- Data must be regenerated or cleaned up.
- Multiple rounds of test fixes or requirement clarifications occur.
- A defect requires multi-team coordination.
- Devices, licenses, or environments are constrained.

P should not be an arbitrary number chosen to "pad heavily with buffer." State the events that could push the task to P. If a rare but massive-impact risk lies outside P, document and evaluate it separately as an additional risk or scenario.

### 2.4. Keep Consistent Units and Scope

O, M, and P must measure the same quantity over the same scope:

- All in person-hours, person-days, or calendar days.
- All consistently include or exclude review time, environment wait time, and bug fixing.
- All share the same assumptions about staffing, skills, and tools.
- All cover the same output scope and completion criteria.

Do not compare O as one engineer's person-days with P as the whole team's calendar days. If estimating both effort and elapsed time, create two separate estimate sets and explicitly note dependencies.

## 3. Three-Point Estimation Formulas

There are several ways to convert three points into an expected value. Two common approaches are weighted PERT and triangular averaging.

### 3.1. Weighted PERT

PERT (Program Evaluation and Review Technique) places higher weight on M:

\[
E = \frac{O + 4M + P}{6}
\]

Where:

- \(E\) is the expected value used for planning.
- \(O\) is the optimistic estimate.
- \(M\) is the most likely estimate.
- \(P\) is the pessimistic estimate.

Common approximate standard deviation:

\[
\sigma = \frac{P-O}{6}
\]

Approximate variance:

\[
\sigma^2 = \left(\frac{P-O}{6}\right)^2
\]

PERT fits when emphasizing the most likely scenario with a distribution skewed around M. The standard deviation formula is a PERT-model approximation; do not interpret it as an exact confidence interval without validating distribution assumptions.

### 3.2. Triangular Average

The triangular method treats the three points as parameters of a triangular distribution:

\[
E_{\text{triangular}} = \frac{O+M+P}{3}
\]

This method is simple and gives equal weight to all three points. It fits when a team only needs a straightforward expected value without PERT weighting.

### 3.3. Choose a Method and Stay Consistent

| Method | Expected Value Formula | Characteristics |
| --- | --- | --- |
| PERT | \((O+4M+P)/6\) | Emphasizes the most likely value |
| Triangular | \((O+M+P)/3\) | Simple, equal weight across all three points |

Do not pick a formula after seeing the results just to get a favorable number. The team should standardize the method by work type, historical calibration, and decision-making purpose. When comparing multiple projects or estimate revisions, use the same method or explicitly note differences.

## 4. Calculation Example for a Testing Activity

Suppose a team needs to design and run a regression pass for a scheduling service. Values are estimated in person-days:

| Work Item | O | M | P |
| --- | ---: | ---: | ---: |
| Test design and requirement review | 2 | 3 | 6 |
| Environment and data preparation | 1 | 2 | 5 |
| Test execution and evidence collection | 3 | 5 | 9 |
| Defect analysis and re-verification | 1 | 2 | 6 |

Applying PERT to each item:

| Work Item | Calculation | E (person-days) |
| --- | --- | ---: |
| Test design | \((2+4\times 3+6)/6\) | 3.33 |
| Environment and data | \((1+4\times 2+5)/6\) | 2.33 |
| Test execution | \((3+4\times 5+9)/6\) | 5.33 |
| Analysis and verification | \((1+4\times 2+6)/6\) | 2.50 |
| **Total expected** | **Sum of E values** | **13.50** |

The team can use a simple sum range from 7 person-days in the optimistic scenario to 26 person-days in the pessimistic scenario to visualize the estimate boundaries. Total PERT expected effort is 13.5 person-days.

The number 13.5 does not mean the work will surely finish in 13.5 calendar days. It is the total expected effort. Calendar duration also depends on headcount, skills, parallelization, leave calendars, environment wait times, and dependencies.

## 5. Distinguish Effort, Duration, and Resource Capacity

These three quantities are related but not interchangeable.

### 5.1. Effort

Effort is the amount of labor required to complete work, typically measured in person-hours or person-days. For example, test design needs 3 person-days of a test engineer's time.

### 5.2. Duration

Duration is calendar time from start to completion. A 6-person-day task may take 3 days if two people work in parallel on divisible tasks; it may also take longer than 6 calendar days if the assignee works part-time on it or waits on dependencies.

### 5.3. Capacity

Capacity is the time or volume of work a resource can provide within a period:

- A full-time engineer working 5 days/week has a nominal capacity of 5 person-days/week.
- If dedicating 60% of their time to the project, planned capacity is roughly 3 person-days/week before subtracting meetings, leave, and other support work.
- A staging environment reservable for only 20 hours/week is a capacity constraint distinct from engineer effort.

When planning, convert effort into duration based on actual capacity and dependency sequences. Do not divide effort mechanically by headcount if work requires specific expertise or cannot be parallelized.

### 5.4. Plan by Role and Skill

Not all person-days are fungible. For example:

- Automation engineers build frameworks and scripts.
- Domain experts confirm oracles and business rules.
- Performance engineers design workloads and analyze bottlenecks.
- Environment engineers provision clusters, networks, and credentials.
- Security testers verify permissions and configurations.

Estimate by role when skills are a constraint. If P rises because a specialist is only available during a few windows, log this as a capacity dependency rather than lumping it into technical effort.

## 6. Using Three-Point Estimates for Resource Planning

### 6.1. Identify Required Resources

Beyond staffing, testing activities may require:

- Dedicated test, staging, or performance environments.
- Mobile devices, browsers, and licenses.
- CI runners, VMs, containers, or clusters.
- Databases, message brokers, and service sandboxes.
- Datasets, accounts, secrets, and data management tools.
- Observability tools, trace storage, video, and artifacts.
- Support from product, operations, security, or vendor teams.

For each resource, estimate the appropriate metric. For example:

| Resource | Metric to Estimate | Uncertainty Factors |
| --- | --- | --- |
| Testing staff | Person-days by role | Test scope, requirement clarity, defect count |
| Staging environment | Usage hours/days | Provisioning time, schedule conflicts, readiness |
| Devices | Device count or device-days | Support matrix, device availability |
| CI runners | Runner-hours or concurrent jobs | Suite duration, retries, background load |
| Datasets | Preparation hours and size | Source quality, data relations, cleanup |
| Provider sandbox | Call count or usage windows | Quotas, maintenance schedule, rate limits |

### 6.2. Separate Execution Effort from Wait Time

A team may need 2 person-days to configure an environment, yet wait 4 calendar days for a vendor to grant permissions. Combining both into "6 person-days" distorts staffing plans.

Record separately:

- Effort to perform the work.
- Lead time or dependency wait time.
- Resource occupancy duration.
- Earliest start date and required readiness milestone.

Three-point estimation can apply to each metric, provided names and units remain accurate.

### 6.3. Check Resource Limits

Once expected values and ranges are ready, verify:

- Are enough people with the right skills available in the needed window?
- Does the environment have capacity for parallel testing?
- Are licenses or devices shared across teams?
- Does the sandbox have sufficient quota?
- Can tests be split by group or scheduled across time?
- If scenario P occurs, what extra resources must be triggered?

Do not check total headcount alone. A project can have plenty of total person-days and still slip if all tasks need the same specialist or the same environment.

## 7. Steps to Perform Three-Point Estimation

### 7.1. Step 1 — Break Down Work

Split the scope into work packages clear enough for estimators to understand inputs, outputs, and completion criteria. For example:

- Requirement and risk analysis.
- Test case design.
- Data preparation.
- Environment provisioning and verification.
- Automation authoring.
- Test execution.
- Defect analysis and triage.
- Retest and regression.
- Evidence reporting.

Do not estimate one massive item like "test the entire product" when sub-parts carry different uncertainties. Breakdown reveals what drives the O–P spread.

### 7.2. Step 2 — Define Assumptions and Exclusions

For each work package, document:

- Whether inputs are ready.
- Stability level of requirements.
- Number of flows, data variants, or platforms.
- Required people and skills.
- External dependencies.
- What work is included in the estimate.
- What work is out of scope.

If assumptions change, revisit the estimate. For example, a data-prep estimate assumes a stable schema; if the schema changes repeatedly, the original O/M/P values no longer hold.

### 7.3. Step 3 — Gather Estimation Basis

Prioritize using:

- Actual data from analogous tasks.
- Results from previous test runs.
- Scope size and complexity.
- Number of platforms, roles, and data variants.
- Experience of the direct executors.
- Past defects and obstacles encountered.

If historical data is missing, state explicitly that the estimate relies on expert judgment with limited confidence. Run a small discovery spike to reduce uncertainty before finalizing detailed plans.

### 7.4. Step 4 — Estimate Independently

When multiple people participate, ask them to estimate independently before discussing. This reduces anchoring on the first speaker or conformity pressure.

Then:

1. Compare everyone's O, M, and P values.
2. Explore reasons behind differences.
3. Examine assumptions, scope, and historical data.
4. Agree on a well-reasoned set of three points.
5. Record unresolved disagreements or risks.

Do not take a mechanical average if estimators are assuming different scopes.

### 7.5. Step 5 — Compute Expected Value and Spread

Pick PERT or triangular per agreed convention. If using PERT, calculate E and approximate standard deviation for each work package. Keep all three points in the record; do not store only the expected value.

### 7.6. Step 6 — Aggregate and Check Dependencies

For tasks that can be treated as independent, total expected effort equals the sum of individual expected values. Under PERT and independence assumptions, variances can be summed to estimate total variance:

\[
E_{\text{total}} = \sum_i E_i
\]

\[
\sigma^2_{\text{total}} = \sum_i \sigma_i^2
\quad \text{(when tasks are independent)}
\]

If tasks share a common driver like an unstable environment or changing requirements, uncertainties are correlated. Total variance then includes covariance terms:

\[
\operatorname{Var}(T)=\sum_i \operatorname{Var}(T_i)
+2\sum_{i<j}\operatorname{Cov}(T_i,T_j)
\]

Do not assume independence when multiple items depend on the same service, specialist, or decision.

### 7.7. Step 7 — Translate Into a Resource Plan

Map effort and duration onto:

- People/teams by role.
- Timing when each skill is needed.
- Environment and device usage windows.
- CI, sandbox, and license capacity.
- Milestones for preparation, execution, retest, and reporting.
- Contingency plans if the pessimistic scenario materializes.

The plan must show constraints and the critical path. Do not sum all person-days and treat that as the completion date.

### 7.8. Step 8 — Review and Update

When actuals or new information arrive:

- Compare actuals with O/M/P and E.
- Document reasons for variance.
- Update assumptions or estimates for remaining work.
- Adjust capacity and resource milestones.
- Version estimates to observe forecast quality over time.

Do not rewrite the original estimate to make the forecast look accurate. Keep the baseline and record new forecasts separately.

## 8. Interpreting and Managing Uncertainty

### 8.1. What Does the O–P Range Indicate?

The width \(P-O\) indicates the uncertainty range described by the team. A wider spread typically signals:

- Unclear scope or requirements.
- Lack of historical data.
- Uncertain external dependencies.
- High branching or conditional complexity.
- High likelihood of defects or rework loops.

A narrow range does not automatically mean an accurate estimate. If a team lacks data and sets O, M, and P too close together, uncertainty may be underestimated.

### 8.2. Standard Deviation Is Not Automatically a Confidence Interval

Under PERT, \(\sigma=(P-O)/6\) is a model-based approximate standard deviation. Do not automatically claim "E ± 1σ is 68% certain" or "P is P90" without identifying and verifying the distribution, sampling approach, and assumptions.

If a decision demands a specific probability level like P80 or P90, you need an appropriate distribution model, historical data, or a calibrated Monte Carlo simulation. Three points alone cannot guarantee an exact probability.

### 8.3. When to Use Monte Carlo Simulation

Monte Carlo can help when:

- Multiple work packages carry varying estimate ranges.
- Tasks have dependencies or can run in parallel.
- The team needs the probability of meeting a date or budget limit.
- Distributions and correlations can be reasonably modeled.

Each simulation draws a value from each task's distribution, computes the schedule or total effort following dependencies, and repeats many times. The output is a distribution of totals from which percentiles like P50, P80, or P90 can be read.

Simulation does not make bad inputs right. If O/M/P lack basis or correlation models are wrong, Monte Carlo merely produces an illusion of precision.

### 8.4. Distinguish Estimable Uncertainty from Unmodeled Risks

Three-point estimates describe foreseen scenarios. They do not cover every surprise event. For instance, a prolonged vendor outage or regulatory change may exceed the stated P.

For high-impact risks:

- Log the risk and trigger condition separately.
- Estimate probability/impact if grounded in evidence.
- Define mitigation or fallback options.
- Do not bury rare risks inside an unexplained, inflated P.

## 9. Using Results for Buffers and Decisions

### 9.1. Do Not Add Arbitrary Buffers

Buffers should be grounded in sources of uncertainty and risk levels:

- Bug-fix loop buffer based on historical data.
- Vendor wait-time buffer based on lead times.
- Environment capacity buffer for peak hours or reruns.
- Specialist buffer for mandatory review gates.

If a risk is already baked into P, do not add its full impact a second time into a separate buffer without explanation. Avoid double-counting.

### 9.2. Choose Planning Levels by Delay Consequences

Expected values suit central forecasts, while committed milestones may need a more conservative target depending on consequences:

- Internal milestones can use E to track forecasts.
- Cross-team milestones may need a calibrated percentile.
- Mandatory release dates may require fallback plans and go/no-go criteria.

Do not call a number a "90% commitment" without a supporting model and data.

### 9.3. Prioritize Reducing Uncertainty Before Adding Staff

If P is huge due to unclear requirements, adding people may not shorten timelines. More effective actions include:

- Clarifying acceptance criteria.
- Running a brief technical spike.
- Verifying sandboxes or access permissions early.
- Creating sample datasets.
- Checking tool compatibility.
- Splitting large work packages into smaller ones.

After uncertainty-reduction activities, update O/M/P for the remaining work.

## 10. Comprehensive Example: Planning a Regression Campaign

Suppose a team has one test engineer allocated at 75% time over four working weeks. Nominal capacity is:

\[
5 \text{ days/week} \times 4 \text{ weeks} \times 0.75
= 15 \text{ person-days}
\]

The campaign's PERT estimate is 13.5 person-days. Initial comparison suggests nominal capacity covers expected effort, yet schedule certainty cannot be claimed yet because:

- The engineer may face meetings, production support, or leave.
- Work may wait on environments or domain experts.
- Some tasks cannot run in parallel.
- The pessimistic scenario reaches 26 person-days based on the sum of P values.

The team should:

1. Confirm whether 15 person-days represents real capacity after subtracting other obligations.
2. Book environments and specialist reviews before starting.
3. Prioritize high-risk tests for early signals.
4. Track actuals per work package.
5. Prepare scope-reduction or capacity-addition options if P triggers emerge.

This example shows that three-point estimation does more than yield one number; it exposes gaps between expected effort, capacity, and schedule risk.

## 11. Three-Point Estimation Record Template

~~~text
Work package:
Output / completion criteria:
In scope:
Out of scope:

Estimated metric: effort / duration / resource usage
Unit:
O — Optimistic:
M — Most likely:
P — Pessimistic:
Method: PERT / Triangular
Expected value:
Standard deviation / variance (if used):

Assumptions:
Factors increasing P:
Dependencies and correlations:
Historical data source:
Estimator / reviewer:
Estimation date / version:

Required roles and capacity:
Environments / devices / licenses:
External lead time:
Contingency trigger condition:
Actual upon completion:
Variance rationale and lessons learned:
~~~

## 12. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using O as a commitment | Unrealistic plans | Treat O as a favorable case; present the full range |
| Setting P arbitrarily huge | Estimates lose meaning | Tie P to justified obstacles and scope |
| Mixing units across the three points | Calculation becomes meaningless | Standardize metric and units |
| Confusing effort with duration | Wrong schedules and staffing | Estimate effort, lead time, and capacity separately |
| Summing person-days and dividing by headcount | Ignores skills and dependencies | Schedule by role, capacity, and critical path |
| Saving only E | Loses uncertainty context | Keep O, M, P, assumptions, and method |
| Treating PERT as exact probability | Creates false confidence | State assumptions; calibrate with actuals |
| Assuming all tasks are independent | Underestimates shared risk | Record correlations and model dependencies |
| Double-counting buffer on top of priced-in risk | Contingency counted twice | Track risks and buffers separately with clear math |
| Failing to update when scope changes | Outdated forecasts | Version estimates and update remaining work |

## 13. Checklist for Using Three-Point Estimation

- [ ] Work is split into work packages with clear outputs.
- [ ] O, M, and P share the same metric, unit, and scope.
- [ ] Each point has explicit assumptions and realistic grounding.
- [ ] P reflects plausible obstacles, not arbitrary buffer.
- [ ] PERT or triangular method is applied consistently.
- [ ] Expected value is not interpreted as a guaranteed commitment.
- [ ] Effort, duration, lead time, and capacity are distinguished.
- [ ] Staffing needs are broken down by role and skill.
- [ ] Environments, devices, licenses, runners, and sandboxes are considered.
- [ ] Dependencies and task correlations are recorded.
- [ ] Risks outside the O–P range are managed separately.
- [ ] Buffers do not double-count impacts already included in P.
- [ ] Actuals are compared against estimates to improve calibration.
- [ ] Scope or assumption changes trigger estimate updates.

Three-point estimation helps a team express uncertainty transparently rather than hiding it behind a single figure. When O, M, and P are grounded, unit-consistent, and translated into plans using realistic capacity and dependencies, the team can better forecast resources, prepare for adverse scenarios, and learn from variances between forecasts and actual outcomes.
