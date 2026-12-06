# Identifying Seasonality, Concurrent Changes, and Cross-Group Interference

**Chapter: A/B Testing**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module. A/B testing compares outcomes between a group receiving a change (Treatment) and a group keeping current behavior (Control). During delivery, teams can use experiments to evaluate changes to UI, algorithms, pricing, checkout flows, or runtime configuration before scaling up.

A difference between two groups is not necessarily caused by the tested change. Results can be skewed by seasonality, day of week, marketing campaigns, concurrent product changes, or users in one group influencing users in the other. To reach reliable conclusions, grouping and analysis must be designed to detect those external influences before expanding a release.

## 1. Basic Model of an A/B Test

An A/B test consists of the following components:

- **Randomization unit:** the entity assigned to Control or Treatment, such as user, tenant, store, region, or session.
- **Control:** the group receiving the current experience.
- **Treatment:** the group receiving the change under evaluation.
- **Exposure:** the moment and condition under which a unit actually has the opportunity to experience the treatment.
- **Outcome metric:** results such as conversion rate, revenue, completion time, or error rate.
- **Guardrail metric:** protective metrics such as crash rate, latency, refund rate, complaints, or system load.

Basic flow:

~~~mermaid
flowchart TD
    A["Eligible to enter experiment"] --> B["Randomize by chosen unit"]
    B --> C["Control"]
    B --> D["Treatment"]
    C --> E["Collect outcomes and guardrails"]
    D --> E
    E --> F["Check grouping and data quality"]
    F --> G["Analyze difference and uncertainty"]
    G --> H["Decide to continue, stop, or expand"]
~~~

When randomizing by user, a user should stay in the same group across visits throughout the experiment. Re-assigning per request lets the same person see two experiences, causing contamination and biasing outcomes.

During analysis, specify the estimand (the target effect to measure) upfront. A common choice is **Intention-to-Treat (ITT)**: analyze according to the initially assigned group, even if some users never actually see the feature due to loading failures or not returning. ITT preserves the benefits of randomization; analyzing only exposed users risks selection bias if exposure depends on post-assignment behavior.

## 2. Seasonality and Time-Based Shifts Can Bias Conclusions

User behavior typically varies over time. Common sources include:

- Weekdays vs. weekends.
- Peak hours, off-peak hours, or time zones.
- Paydays, start/end of month.
- Holidays, vacations, back-to-school, or shopping seasons.
- Ad campaigns, promotions, announcements, or media events.
- Billing cycles, subscription renewals, or batch schedules.
- Weather, local events, or seasonal demand shifts.
- Natural organic growth or decline of the product over time.

For example, Treatment launches during a discount campaign week while Control was measured the week prior. If Treatment shows higher conversion, you cannot attribute the entire difference to the new feature; the discount campaign may be responsible.

### 2.1. Avoid Comparing Two Different Time Periods

Weak design:

~~~text
Week 1: all users receive Control
Week 2: all users receive Treatment

Difference = Treatment - Control
~~~

This mixes treatment impact with time trends. If week 2 has a holiday, campaign, or different traffic mix, the comparison cannot separate those factors.

A better design is concurrent grouping:

~~~text
Same day, same time window:
  Randomized users -> Control
  Randomized users -> Treatment

Compare outcomes within the same time window
~~~

When Control and Treatment run concurrently over comparable time periods, both groups experience largely the same seasonal effects. This reduces confounding from calendar time.

### 2.2. Block Randomization and Stratification

If outcomes vary strongly by region, platform, or customer type, stratify before randomizing.

Example:

| Stratum | Control | Treatment |
|---|---|---|
| Weekday, mobile | Randomize within group | Randomize within group |
| Weekday, web | Randomize within group | Randomize within group |
| Weekend, mobile | Randomize within group | Randomize within group |
| Weekend, web | Randomize within group | Randomize within group |

Within each stratum, split units into Control/Treatment at the pre-defined ratio. During analysis, compare within strata or include stratum variables in the model to improve precision.

You can block by:

- Region or timezone.
- Platform (web, iOS, Android).
- Customer tier or plan.
- Pre-experiment activity level.
- Day of week or time slot when time-based grouping is part of the design.

Avoid creating too many tiny strata that leave very few samples per cell. Pick stratification variables upfront that are relevant to the outcome or design.

### 2.3. Covering Business Cycles

Experiment duration must be long enough to cover meaningful cycles. A subscription app may need to span renewal dates; a retail product may need both weekdays and weekends; a B2B system may see traffic mostly during business hours.

There is no universal rule that every A/B test must run exactly 7, 14, or 28 days. Determine the cycle from historical data and outcome goals. At the same time, avoid extending an experiment indefinitely just to wait for a favorable result.

## 3. Concurrent Changes

In practice, many things in a product can change simultaneously:

- A new app version is released.
- Prices or shipping fees change.
- Marketing launches a new campaign.
- Ranking or recommendation algorithms are updated.
- Databases, caches, or API dependencies are upgraded.
- Another experiment alters the same page or flow.
- Copy, notifications, or product policies are adjusted.

If a change affects only Treatment, its effect can be mistaken for the main treatment effect. If both groups experience the change equally, it generally does not bias the difference in a concurrent randomized test, though it can alter the baseline, effect magnitude, or generalizability of results.

### 3.1. Change Log for Each Experiment

Each experiment should maintain a change log with:

| Field | Content |
|---|---|
| Change ID | Change identifier |
| Start / end time | Start and end timestamps |
| Scope | Service, route, user cohort, region, or platform |
| Affected group | Control, Treatment, or both |
| Owner | Accountable person or team |
| Related release | Release ID, commit, or image digest |
| Expected impact | Metrics likely affected |
| Experiment overlap | Other experiments running concurrently |

A change log helps analysts verify whether an event coincided with a metric shift. It does not replace randomization, but serves as essential evidence during investigations.

### 3.2. Separating Experiments from Release Rollouts

A deployment can update code while a feature flag remains off. An A/B test can evaluate new behavior via a flag within the same code version.

Clearly separate:

- **Release version:** running binary/container version.
- **Feature flag state:** which behavior is enabled.
- **Experiment assignment:** whether user/tenant belongs to Control or Treatment.
- **Exposure event:** whether the user actually saw or used the feature.

If Treatment always runs on the new binary while Control always runs on the old binary, differences can stem from both the code release and the feature treatment. To isolate the feature, usually deploy compatible code to both groups and enable the new behavior solely via experiment assignment.

If the two groups must run on different releases, define the estimand as the combined effect of the entire release, or add extra arms to separate version effects from feature effects.

## 4. Multiple Concurrent Experiments

Two independently configured experiments can still interact if they affect the same user, route, or metric.

Example:

- Experiment A changes product ordering.
- Experiment B changes displayed pricing.
- Both affect conversion.
- Users assigned to both Treatments may react differently than users receiving only one change.

Comparing A without accounting for B can make A's results hard to interpret, especially if assignments are not independent or an interaction exists.

### 4.1. Experiment Namespaces and Mutual Exclusion

Namespaces or layers can coordinate experiments:

- **Mutually exclusive layer:** allows only one experiment in a group modifying the same product area.
- **Independent layer:** allows multiple concurrent experiments when there is reason to believe they do not conflict.
- **Holdout group:** a group withheld from multiple changes to measure cumulative impact.
- **Factorial experiment:** intentionally designed to measure both main effects and interactions across treatments.

Mutual exclusion avoids overlap at the cost of reducing parallel experiment velocity. Independent layers accelerate testing but require checking for interactions and assignment independence.

### 4.2. Factorial Design When Measuring Interactions

With two changes A and B, a 2×2 design can be constructed:

| Group | Treatment A | Treatment B |
|---|---|---|
| 00 | Off | Off |
| 10 | On | Off |
| 01 | Off | On |
| 11 | On | On |

This design estimates:

- Main effect of A.
- Main effect of B.
- Interaction effect A×B: whether the combined impact differs from the sum of the two individual effects.

Illustrative model:

~~~text
Outcome = β0 + βA*A + βB*B + βAB*(A×B) + ε
~~~

If `βAB` differs meaningfully from 0 both statistically and practically, A's effectiveness depends on whether B is enabled.

Estimating interactions requires enough samples in all four cells. Interaction effects are typically harder to detect than main effects, so required sample sizes can be substantially larger. Do not add interaction terms after inspecting data without clearly labeling them exploratory.

### 4.3. Checking Assignment Independence

If two experiments are randomized independently, verify:

- Each experiment uses its own namespace/assignment key.
- Allocation ratios hold within each experiment.
- No targeting rule forces Treatment of experiment A to only receive Treatment of B.
- Users retain stable assignments.
- Exclusion rules and priorities between experiments are documented.

If experiment B runs only inside A's Treatment, the two effects cannot be interpreted like two standard independent experiments.

## 5. Cross-Group Influence (Interference and Spillover)

A common A/B testing assumption is that one unit's outcome is unaffected by the treatment assigned to another unit. This is known as the no-interference assumption.

In real products, this assumption can be violated:

- Users share content or invitations with users in the other group.
- Buyers and sellers participate in the same marketplace.
- One group receives a promotion that changes inventory or pricing for the other group.
- A ranking algorithm allocates shared resources.
- A user in Treatment creates content viewed by Control users.
- A tenant shares quotas or capacity with another tenant.
- Users in the same household, organization, or social network interact.

In such cases, Treatment can indirectly affect Control. Observed differences may shrink, inflate, or even flip sign.

### 5.1. Marketplace Example

Suppose an experiment tests an algorithm increasing product visibility for certain sellers. If Treatment sellers gain extra impressions and sell more items, inventory drops. Control buyers may then see out-of-stock items. Thus, Control's outcome has been affected by Treatment in another group.

User-level randomization may be unsuitable when the true unit of impact is the market, seller, or region.

### 5.2. Choosing the Randomization Unit by Interaction Scope

| Interaction level | Unit to consider |
|---|---|
| Individual user experience | User or account |
| Multiple users in same tenant sharing data/config | Tenant or organization |
| Buyers and sellers affected together | Marketplace, market, or region |
| Stores sharing inventory and staff | Store or store cluster |
| Geographic impact | Geo cluster |
| System-wide impact over time | Time block in switchback design |

The randomization unit should enclose most interaction channels capable of causing spillover. Cluster randomization reduces cross-group contamination, but the number of independent clusters can be small; sample size and standard errors must be computed at the cluster level.

### 5.3. Cluster Randomization

Instead of assigning individual users, assign entire interacting groups to the same variant.

Example:

- Group stores into clusters.
- Randomize clusters into Control or Treatment.
- All users and transactions within a cluster receive the same policy.
- Analyze outcomes at the cluster level or use models adjusting for intracluster correlation.

Points to watch:

- Varying cluster sizes can allow large clusters to dominate results.
- Users within the same cluster typically have correlated outcomes.
- Standard user-level standard errors can be too small if clustering is ignored.
- Sufficient clusters are needed in both arms; many users inside a few clusters cannot substitute for many independent clusters.

A common metric is intraclass correlation (ICC), measuring outcome correlation among units in the same cluster. Approximate design effect for clusters of average size m:

~~~text
Design effect ≈ 1 + (m - 1) × ICC

Effective sample size ≈ Total observations / Design effect
~~~

Example with m = 20 and ICC = 0.05:

~~~text
Design effect = 1 + 19 × 0.05 = 1.95
~~~

With 1,950 observations across clusters, the approximate effective sample size is only around 1,000 independent observations. This is an approximation; actual designs must consider cluster count, unequal sizes, and analytical methods.

## 6. Switchback Testing for Systems with Global Effects

When users/tenants cannot be split into independent groups because treatment affects the entire system, consider a switchback design: alternating Control and Treatment across pre-defined time intervals.

Example for a delivery dispatch system with shared capacity:

~~~text
Block 1: Control
Block 2: Treatment
Block 3: Treatment
Block 4: Control
Block 5: Control
Block 6: Treatment
~~~

Block order should be randomized or balanced across schedules—never place Treatment only during off-peak hours.

Switchback fits when:

- Treatment affects a shared market or global system.
- Spillover between concurrent users is unavoidable.
- System state can return to baseline between blocks.
- Hourly/daily trends can be controlled.

Risks:

- Intraday seasonality or time trends can cause confounding.
- Treatment can leave carryover effects into the next block.
- Adjacent blocks may not be independent.
- A washout period may be needed if prior state does not clear immediately.
- The number of independent blocks, not requests, may determine sample size.

Do not use switchback if treatment causes irreversible changes within each block without a way to reset or model carryover.

## 7. Contamination, Crossover, and Carryover Effects

Distinguish these three phenomena:

- **Contamination:** a Control unit is exposed to part of Treatment, e.g., via shared links or content from Treatment users.
- **Crossover:** a unit switches from its initially assigned arm to the other due to unstable assignment or rule changes.
- **Carryover:** effects of an earlier treatment persist after a unit transitions back to another state.

Example: a user uses a new search feature in week 1 and is later switched back to Control. Their behavior and personalization state remain influenced by week 1, so week 2 is no longer a "clean" Control.

Mitigations:

- Keep assignments stable per user/tenant for the entire experiment.
- Do not change targeting rules mid-experiment without an analysis plan.
- Log exposure and crossover events.
- Choose washout periods based on how long effects persist.
- Use cluster randomization when members share resources.
- Run ITT analysis by initial assignment and report contamination as a limitation.

Never drop users from analysis simply because they did not adhere to assignment after randomization without specifying the method. Actual-exposure analysis can supplement results, but is prone to selection bias.

## 8. Sample Ratio Mismatch and Grouping Quality Checks

Sample Ratio Mismatch (SRM) occurs when observed arm counts deviate significantly from the expected allocation ratio.

For example, a planned 50/50 split yields 55,000 Control and 45,000 Treatment. Possible causes:

- Bugs in randomization or targeting.
- One group omitted from event logging.
- Unstable assignment keys.
- Uneven filtering of bots or internal traffic.
- One group failing before logging exposure.
- Data joins dropping one group.
- Rollout configuration modified while the experiment is running.

For two arms, a chi-square goodness-of-fit test can be used:

~~~text
χ² = Σ (Observed - Expected)² / Expected
~~~

With 2 arms and no extra estimated parameters, degrees of freedom is typically 1. Pre-define alert thresholds and check data quality before interpreting outcomes. SRM is not just a statistical quirk; it usually signals a bug in the grouping system or data pipeline.

Check SRM on the randomization unit, not necessarily on request count. One user generating multiple requests must not be counted as multiple independent assignment units.

## 9. Analyzing Outcomes Under Seasonality or Concurrent Variables

Some analytical techniques help, though none can rescue a broken randomization design.

### 9.1. Concurrent Comparison and Covariate Adjustment

With proper randomization and both arms running concurrently, the difference in means between Treatment and Control is the basic estimator:

~~~text
Treatment effect = Mean(Treatment) - Mean(Control)
~~~

Pre-defined baseline covariates can be included in a model to increase precision:

~~~text
Outcome = β0 + β1*Treatment + β2*Platform
          + β3*Region + β4*PrePeriodMetric + ε
~~~

`β1` is the Treatment effect here. Adjustment covariates should be measured pre-treatment or be baseline attributes unaffected by treatment. Adjusting for post-treatment variables can introduce bias.

### 9.2. Difference-in-Differences

If pre- and post-period data exist for both groups, difference-in-differences (DiD) may be considered:

~~~text
DiD = (Treatment_after - Treatment_before)
      - (Control_after - Control_before)
~~~

DiD is useful in certain quasi-experimental settings or when adjusting for common trends. However, causal interpretation depends on assumptions—especially parallel trends: absent treatment, both groups would follow parallel trajectories. Verify pre-treatment trends and check for concurrent changes affecting the two groups differently.

When proper A/B randomization already exists, concurrent ITT analysis is typically the primary foundation; there is no need to replace it with DiD merely because data fluctuates over time.

### 9.3. Time-Series Breakdown

Effects can be plotted by day/week to detect whether:

- Treatment only helps on weekends.
- A marketing campaign coincided with enabling treatment.
- Bugs only appear after multi-day feature usage.
- Initial novelty effects decay over time.
- Metrics were impacted by an infrastructure incident.

Time-window breakdowns should be pre-specified or clearly marked exploratory. Slicing data into many windows and reporting only favorable ones inflates false-conclusion risk from multiple comparisons.

## 10. Novelty, Learning, and Adaptation Time

A UI change may attract attention for a few days before the effect fades. A recommendation algorithm may need time to learn from new behavior. A pricing change may affect purchases in the next billing cycle.

Distinguish:

- **Novelty effect:** users react to newness, and the effect does not persist.
- **Learning effect:** users or systems need time to adapt, so the effect grows or shifts over time.
- **Carryover effect:** impact of an earlier experience persists after switching states.
- **Delayed outcome:** results materialize only after a cycle, such as renewals or refunds.

Experiment design should specify minimum exposure duration and appropriate outcome windows. Do not stop too early when primary metrics take time to materialize, and do not extend arbitrarily once the analysis plan is fulfilled.

## 11. Multiple Testing and Post-Hoc Metric Selection

When running many experiments, metrics, and subgroups, the probability of finding a "significant" difference purely by chance rises.

For example, testing 20 independent metrics at alpha = 5% creates a higher than 5% chance of at least one false positive. Real metrics may be correlated, yet the multiple-comparisons problem still requires management.

Mitigations:

- Define one primary metric upfront.
- Specify guardrail metrics and stop levels.
- Separate confirmatory analysis from exploratory analysis.
- Use multiple-testing adjustments like Holm or Benjamini-Hochberg when appropriate for the goal.
- Never discover a subgroup after seeing data and present it as a pre-registered hypothesis.
- Log all experiments and metrics running on the same population.

If multiple experiments interact, consider factorial design or mutual exclusion. Running separate tests and adding up effects without testing interactions can mislead decisions.

## 12. Controlled A/B Test Design Runbook

**Step 1 – Define question and outcome**

- Write a concrete hypothesis and treatment description.
- Select primary metric, guardrails, and measurement window.
- Define MDE and target sample size.
- Choose randomization unit matching impact scope.

**Step 2 – Map timeline and changes**

- Document weekdays, peak hours, seasonality, and key events.
- List releases, campaigns, pricing changes, outages, and other experiments.
- Identify which changes affect Control, Treatment, or both.
- Avoid schedules that isolate one arm to a separate time period.

**Step 3 – Choose grouping design**

- Randomize concurrently whenever possible.
- Use blocking/stratification for key baseline variables.
- Pick mutual exclusion or factorial design for overlapping experiments.
- Use cluster randomization or switchback when interference exists.

**Step 4 – Verify instrumentation**

- Log assignment, exposure, timestamp, and variant.
- Verify assignment stability.
- Check SRM before analyzing outcomes.
- Tag logs/metrics/traces with release ID and experiment ID.
- Filter bots, internal, synthetic, and shadow traffic per chosen definitions.

**Step 5 – Monitor and analyze**

- Monitor primary metric and guardrails.
- Check effects across pre-defined time windows.
- Check for spillover, contamination, crossover, and carryover.
- Use cluster-aware analysis when randomizing by cluster.
- Report effect size, confidence interval, and design limitations.

**Step 6 – Release decision**

- Expand if effect has practical significance, guardrails pass, and data is valid.
- Hold or extend if planned sample size is not yet reached.
- Stop if severe errors, unexplained SRM, or spillover render the design uninterpretable.
- Record decision, approver, and release/flag state.
- Maintain rollback capability to stable behavior.

## 13. Practice: Identifying Seasonality and Cross-Group Interference

Perform this in a lab or staging environment using simulated or authorized data. Use a product-sorting algorithm as an example change.

**Step 1 – Generate baseline data**

- Generate data across days, hours, regions, and platforms.
- Simulate differing conversion rates between weekdays and weekends.
- Record primary metric and guardrails.

**Step 2 – Design concurrent randomization**

- Stably assign users to Control/Treatment.
- Ensure both groups operate within identical time windows.
- Stratify by region or platform if needed.
- Check SRM by assigned user count.

**Step 3 – Simulate a concurrent change**

- Introduce a campaign running during one period.
- Apply the campaign to both arms or just one arm for comparison.
- Use a change log to pinpoint timing.
- Observe how differences become confounded when allocation is imbalanced over time.

**Step 4 – Simulate interference**

- Have Treatment users deplete shared inventory.
- Observe Control users' outcomes shifting as well.
- Compare user-level randomization against store/region cluster randomization.
- Calculate design effect using an assumed ICC.

**Step 5 – Test concurrent experiments**

- Create two treatments A and B.
- Run a 2×2 factorial or mutual exclusion setup.
- Estimate main effects and the A×B interaction.
- Record cell sample counts and uncertainty.

**Step 6 – Analyze and decide**

- Compare ITT outcomes between Control and Treatment.
- Analyze across the pre-defined time window.
- Check SRM, contamination, and carryover.
- Document assumptions and limitations.
- Make a Pass, Fail, or Inconclusive decision.

### Recording Sheet

| Item | Information to record |
|---|---|
| Hypothesis | Change and expected effect |
| Randomization unit | User, tenant, store, region, or time block |
| Primary / guardrails | Metrics and definitions |
| Seasonality | Days, hours, events, and cycles covered |
| Concurrent changes | Releases, campaigns, pricing, and other experiments |
| Assignment | Expected ratio, actual ratio, and SRM |
| Interference | Spillover channels, contamination, and clusters |
| Carryover | Persistence duration and washout |
| Analysis | ITT, stratification, interaction, or cluster-aware |
| Effect | Effect size, confidence interval, and MDE |
| Decision | Pass / Fail / Inconclusive and rationale |

## 14. Completion Criteria

An A/B test can isolate treatment effects from external factors when the team demonstrates that:

- The randomization unit matches how users or systems interact.
- Control and Treatment are measured concurrently across comparable time windows.
- Seasonality, campaigns, releases, and concurrent changes are logged.
- Assignment is stable and SRM is verified.
- Overlapping experiments are managed via mutual exclusion, independent layers, or appropriate factorial designs.
- Spillover and interference are identified; cluster randomization or switchback is considered when needed.
- Contamination, crossover, carryover, and novelty are accounted for.
- Analysis follows ITT and uses methods suited to the randomization unit.
- Primary metric, guardrails, sample size, and multiple-testing rules are pre-defined.
- Conclusions report effect size, uncertainty, limitations, and sufficient evidence for release decisions.

Reliable A/B results require more than splitting traffic into two groups. The team must ensure the two arms are comparable, understand concurrent changes, and pick a grouping unit matching system interactions. Only when seasonality, concurrent changes, and spillover are controlled can observed differences be attributed to the treatment.
