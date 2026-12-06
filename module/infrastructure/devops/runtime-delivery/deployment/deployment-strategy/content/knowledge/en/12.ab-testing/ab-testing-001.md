# Distinguishing Product Experimentation Goals from Deployment Risk Reduction

**A/B testing** and **Canary deployment** can both split users or requests into groups, but they answer two different questions. A/B testing investigates which product variant produces a better outcome according to a defined hypothesis and metric. Canary deployment checks whether a new software version operates safely in production before expanding the release. Confusing these two goals can lead a team to conclude a release is safe simply because a product metric looks good, or declare a product design superior simply because the new version caused no errors.

This lesson belongs to the **A/B Testing** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, a module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. The content helps learners distinguish the goals, grouping units, measurement methods, and decision criteria of product experimentation from those of a safe release process; it also explains when A/B testing, Canary, and feature flags can be combined on Kubernetes or in the cloud.

## 1. Two Different Questions

Start with the question the team wants to answer.

- **A/B testing:** "Which UI or behavior variant helps users complete the goal better?" For example, does placing the "Checkout" button at position A or B increase the order completion rate?
- **Canary deployment:** "Does the new software version operate stably and behave correctly in terms of business logic when serving production traffic?" For example, does `checkout-api:v2` increase 5xx errors, latency, or fee-calculation errors compared to `v1`?

```text
                       New version / variant available
                                      |
                        +-------------+-------------+
                        |                           |
                        v                           v
                  Product goal               Operational goal
                        |                           |
                        v                           v
                  A/B Testing                Canary Deployment
                        |                           |
                        v                           v
              Measure impact on outcome    Limit release blast radius
              and test hypothesis          and monitor health/SLO
                        |                           |
                        v                           v
              Select better variant        Promote, pause, or rollback
```

Both methods may use the same router or feature flag to split groups, but the measurements and final decisions remain different. A/B testing does not replace release health checks; Canary does not automatically prove a product variant increases conversion.

## 2. Direct Comparison Between A/B Testing and Canary Deployment

| Aspect | A/B testing | Canary deployment |
| --- | --- | --- |
| Goal | Measure the impact of product or experience variants | Reduce risk when introducing a new version to production |
| Question | Which variant produces a better outcome? | Is the new release safe enough to expand? |
| Hypothesis | Hypothesis about user behavior or outcomes | Hypothesis/criteria regarding stability, performance, and correctness |
| Groups | Control and treatment/variant assigned randomly or by design | Stable and candidate/Canary receiving traffic by percentage or cohort |
| Grouping unit | User, account, tenant, session, or appropriate cluster to avoid cross-contamination | Request, connection, user/tenant cohort, or route depending on architecture |
| Primary metrics | Conversion, completion, retention, revenue/user, or product outcomes | Error rate, latency, availability, saturation, business errors, and SLOs |
| Duration | Long enough to measure outcomes and delayed effects | Enough samples and time to evaluate operational risk at each stage |
| Decision | Choose variant, keep control, or design follow-up experiment | Promote, hold percentage, pause, or rollback release |
| Primary risks | Poor design, cross-contamination, invalid statistical conclusions, or degraded experience | Release bugs, incompatible data, insufficient capacity, or unsafe rollback |

An important point: A/B testing typically needs to keep control and treatment running long enough to compare outcomes. Canary typically increases the candidate traffic share in stages and ends once the release is promoted or rolled back. Therefore, you should not automatically end an A/B test as soon as a Canary reaches 100%; the product experiment may need to continue monitoring outcomes according to plan.

## 3. Example: Changing the Checkout Button vs. Changing the Checkout Service

Suppose a team is making two different changes:

**UI change:** The team wants to know whether a green or orange checkout button helps more people complete their orders. Both variants use the same API, the same payment workflow, and the same backend logic. This is an A/B testing question. The team needs to split users into control and treatment, measure the order completion rate, and monitor guardrails such as payment errors and cancellation rates.

**Backend change:** The team releases `checkout-api:v2` with connection pool changes and a new fee-calculation algorithm. This is a Canary question. The team needs to send a portion of traffic to `v2` and monitor 5xx errors, p95/p99 latency, CPU, fee-calculation errors, and data reconciliation. If thresholds are met, the team increases traffic; if errors occur, they pause or roll back.

Both changes can be combined: use Canary to route a portion of traffic to backend `v2` while running the UI A/B test on eligible users. When doing so, track the two factors separately so backend effects are not confused with UI effects.

## 4. Designing Goal-Driven A/B Testing

An A/B test can be implemented using feature flags or an experiment platform, but it must first have a clear experimental design.

### 4.1. Defining the Hypothesis

A hypothesis should describe the change, target audience, and expected outcome. For example:

> For mobile shoppers, moving the checkout button closer to the order total will increase the checkout completion rate without increasing payment error or refund rates.

A good hypothesis helps define the treatment, control, primary metric, guardrails, and experiment duration. Avoid vague hypotheses like "the new UI is better" because it is impossible to determine what "better" means by any specific criterion.

### 4.2. Defining Control and Treatment

- **Control:** the current experience or baseline option used for comparison.
- **Treatment:** the new variant being tested.
- **Eligibility:** criteria determining who qualifies to participate.
- **Assignment:** how a unit is assigned to control or treatment.

For example, only logged-in users on the mobile app who start checkout are eligible. The team can assign 50% to control and 50% to treatment if capacity and risk allow. A 50/50 split is not mandatory; the split should fit the design, cost, and potential impact of the change.

### 4.3. Choosing the Randomization Unit

The grouping unit must match how users experience the product and how data is analyzed.

| Unit | When appropriate | Risk if chosen poorly |
| --- | --- | --- |
| User ID | Logged-in users with journeys spanning multiple sessions | Unauthenticated users or account switches may change groups |
| Browser/device ID | Experience primarily tied to a single browser/device | One user with multiple devices may enter both groups |
| Session ID | Short, independent journeys within a single session | The same user may receive different variants across sessions |
| Tenant/account ID | B2B or cases where data/policies are shared across an organization | Few tenants or uneven tenant sizes reduce statistical power |
| Cluster/team/store | Changes affecting groups whose members interact with one another | Requires many clusters and cluster-aware correlation analysis |

If a user sees multiple variants within the same journey, the experience can become cross-contaminated. For example, seeing the cart page in control and the checkout page in treatment makes results hard to interpret. Using stable assignment by user or session is more appropriate when steps must remain consistent.

## 5. Choosing Primary Metrics and Guardrails

An experiment should have one pre-defined primary metric, along with secondary metrics and guardrails. Choosing too many primary metrics and reporting only the best-performing one increases the risk of false conclusions.

Example for the checkout button test:

| Metric type | Example | Role |
| --- | --- | --- |
| Primary metric | Checkout completion rate among eligible users | Evaluates the main hypothesis |
| Secondary metric | Time to complete, step count, button click rate | Helps understand the mechanism of impact |
| Guardrail | Payment error rate, order cancellation, refunds, complaints | Detects whether the variant worsens other outcomes |
| Diagnostic | JavaScript errors, API latency, crashes by device | Helps identify root causes |

A metric needs a precise definition: numerator, denominator, measurement window, how bots/test accounts are excluded, and how incomplete journeys are handled. For example, "conversion rate" could be successful paid orders divided by users starting checkout, or divided by sessions viewing the payment page; the two calculations are not identical.

Do not use operational metrics in place of product outcomes. A low 5xx rate demonstrates one aspect of stability, not that the new UI makes users buy more. Conversely, higher conversion is not enough if payment errors or refunds exceed guardrail thresholds.

## 6. Grouping, Assignment, and Consistency

Reliable assignment must remain stable throughout the experiment and be reproducible for analysis. You can use random assignment persisted in an experiment service or a stable hash of an identifier combined with an experiment seed.

Simple logic example:

```text
key = authenticated_user_id
bucket = stable_hash(key, experiment_seed) modulo 100

if bucket < 50:
    variant = "treatment"
else:
    variant = "control"
```

This is an illustrative example. In a real system, you must define how to handle users without an ID, users switching tenants, pre-existing assignments, and seed management. Never let the client choose a variant via a query parameter if the results are used as official experiment data.

Record the assignment along with the experiment ID, variant, timestamp, rule version, and required eligibility attributes. When analyzing, follow the **intention-to-treat** principle: analyze according to the originally assigned group, even if some users do not actually use the feature, unless the design specifies otherwise. Analyzing only users who clicked or completed an action introduces bias because that behavior occurs after assignment.

### Checking for Sample Ratio Mismatch (SRM)

If the design specifies a 50/50 split but logs show 70/30, this is a sign that requires investigation before interpreting results. SRM can be caused by:

- One branch failing or not logging events completely.
- Eligibility or assignment being applied differently across clients.
- Users being reassigned when switching devices or sessions.
- Data filters or analytics pipelines dropping events in one group.
- A variant changing the ability to record outcomes.

Do not simply adjust numbers to force a 50/50 split. Find the root cause of the skewed distribution, verify the data, and decide whether the experiment can continue or must be restarted.

## 7. Sample Size, Duration, and Statistical Significance

A/B testing results can fluctuate randomly. Teams must determine the minimum sample size and duration in advance rather than stopping the experiment as soon as a dashboard shows one variant leading.

Basic concepts:

- **Baseline rate:** current rate of the primary metric, e.g., 20% checkout completion.
- **Minimum Detectable Effect (MDE):** the smallest change the team wants to be able to detect, e.g., a 5% relative increase or a 1 percentage point absolute increase; the expression format must be stated explicitly.
- **Significance level (alpha):** probability of accepting a false positive by design, typically chosen upfront.
- **Power:** probability of detecting an effect of size MDE if the effect truly exists.
- **Sample size:** number of units needed per group, depending on baseline, MDE, alpha, power, and grouping method.

For example, a 20% baseline and an absolute MDE of 1 percentage point mean the team wants to detect an increase from 20% to 21%. This is a 5% relative change, not an increase of 5 percentage points. Distinguishing these two expressions prevents misinterpreting effect magnitude.

An exact sample size cannot be determined from traffic percentage alone. You must use a sample-size calculation method suited to the metric (proportion, mean, count), data distribution, number of groups, randomization unit, and design. For tenant/cluster experiments, intracluster correlation must be accounted for, and more units are generally required compared to independent user-level randomization.

### Avoiding Peeking and Arbitrary Stopping

If a team repeatedly checks the p-value and stops as soon as statistical significance appears, the false positive probability can increase. Choose one of these approaches upfront:

- Fixed-horizon design: stop when the pre-defined sample size and duration are reached.
- Sequential design: use sequential testing methods with pre-defined stopping rules.
- Bayesian decision framework: specify priors, likelihood, and decision thresholds before inspecting results.

Do not mix rules after seeing the results. If there is a safety reason to stop early, such as severe payment failures, stop based on guardrails; that is a user-protection decision, not a statistical conclusion that the variant lost.

## 8. Factors That Bias an A/B Test

Experiment results are meaningful only when groups and data are collected properly.

| Issue | Symptom | Mitigation |
| --- | --- | --- |
| Selection bias | The two groups differ before the experiment even starts | Randomize on the proper unit and check pre-experiment attribute balance |
| Sample Ratio Mismatch | Group counts deviate from the expected split ratio | Verify assignment, eligibility, and event pipelines |
| Novelty effect | Users react strongly at first because the feature is new | Choose a long enough observation window and examine effects over time |
| Seasonality | Behavior changes by day, hour, payday, or campaign | Run across appropriate cycles and compare control/treatment concurrently |
| Interference | Users in the two groups influence one another | Randomize by tenant/cluster or use an appropriate design |
| Metric instrumentation | Events are missing or definitions differ across groups | Test events, schema versions, and pipelines before starting |
| Multiple comparisons | Testing many metrics/segments and reporting only favorable ones | Pre-define a primary metric and apply adjustments when needed |
| Peeking | Stopping an experiment based on temporary fluctuations | Use pre-defined fixed-horizon or sequential stopping rules |
| Attrition | One group loses more users or events than the other | Monitor data loss rates and analyze by initial assignment |

Segment analysis can be useful for understanding differing impacts across mobile/desktop or customer tiers, but pre-registered segments should be distinguished from segments discovered after viewing the data. Post-hoc findings generally require confirmation in an independent experiment.

## 9. Canary Uses Different Metrics Than A/B Testing

Canary typically requires metrics reflecting release safety and serving capacity. A criteria table may include:

| Category | Canary metric | Supported decision |
| --- | --- | --- |
| Reliability | 5xx, timeouts, crashes, restarts | Stop or continue scaling |
| Latency | p95/p99, end-to-end duration | Assess technical experience and SLOs |
| Saturation | CPU, RAM, throttling, queue lag, connection pools | Verify load capacity |
| Data correctness | Constraint errors, duplicate/missing records, reconciliation | Determine whether the release corrupts data |
| Business guardrail | Payment errors, failed orders, refunds | Prevent technical bugs from causing business harm |
| Coverage | Requests, endpoints, cohorts, and sample counts per release | Determine whether enough scope has been observed |

Canary can also monitor conversion or revenue as guardrails, but its primary goal remains deciding whether the release is safe to expand. A Canary does not need to prove the candidate increases conversion over control to be promoted if the change is not intended to improve conversion; it needs to prove the version meets the defined operational and business criteria.

## 10. Combining A/B Testing and Canary Without Conflating Conclusions

When both product changes and code changes exist, separate two decision layers:

1. **Release safety gate:** use Canary to verify whether the candidate has errors, latency, resource, or data anomalies.
2. **Product experiment:** use A/B testing to measure the variant's outcome against control according to the hypothesis.

An illustrative architecture:

```text
User / Request
      |
      v
Release router (stable v1 / candidate v2)
      |
      v
Feature / experiment assignment
      |
      +-----------------------------+
      |                             |
      v                             v
Control experience              Treatment experience
      |                             |
      +--------------+--------------+
                     |
                     v
              Product outcome events

Canary gate monitors separately:
release, 5xx, latency, saturation, data correctness
```

In practice, the order of the router and experiment assignment depends on the goal. If you only want to evaluate a UI change, both control and treatment should run on the same stable backend version to avoid confounding. If you are Canary-testing a new backend, you can limit the A/B test to the cohort where both variants are supported and analyze separately by release.

Example two-phase design:

- Phase 1: Canary backend `v2` with the same product experience, checking SLOs and data; no UI changes.
- Phase 2: once backend `v2` is stable, run the A/B test of the two checkout layouts on the same `v2` release.

This separation lets the team know whether the backend change is safe and whether the UI change improves outcomes. If both changes are enabled simultaneously without an appropriate analytical design, it is very difficult to determine what caused a change in conversion or errors.

### When Is a Factorial or Multi-Factor Experiment Needed?

If the actual goal is to measure both factors—such as backend v1/v2 and UI A/B—a factorial experiment with combined groups can be designed. However, this requires sufficient sample size, proper randomization, and analysis of interactions between factors. Do not create four groups simply because you can; there must be a hypothesis and analytical capacity for each effect.

## 11. Using Feature Flags for A/B Testing

Feature flags can assign variants to users, but a simple boolean flag does not by itself provide a complete experimentation platform. The system must support stable assignment, exposure events, experiment metadata, and outcome analysis.

Illustrative logic example:

```javascript
const assignment = await experiments.assign("checkout_button_test", {
  userKey: authenticatedUser.id,
  fallback: "control"
});

if (assignment.variant === "treatment") {
  renderCheckoutButton("primary-top");
} else {
  renderCheckoutButton("primary-bottom");
}

trackExposure({
  experimentId: "checkout_button_test",
  variant: assignment.variant
});
```

This is pseudo-code, not the standard API of a specific SDK. `trackExposure` should record the moment the user actually has the opportunity to see the variant as defined by the experiment; logging assignment on the server alone may be insufficient if the UI has not yet rendered. The event needs an experiment ID, variant, pseudonymous unit key, and appropriate schema version.

Do not use a user-editable query parameter as official assignment. Derive the user/tenant from an authenticated identity, keep assignment stable, and avoid logging raw personal information in analytics events.

## 12. Data, Privacy, and User Impact

A/B testing processes data about user behavior and outcomes. Before running an experiment, define what data is collected, its purpose, retention period, access permissions, and how privacy requests are handled.

- Collect the minimum events and attributes needed for the hypothesis.
- Use pseudonymous IDs for analysis whenever possible; do not put emails, phone numbers, or tokens in metric labels.
- Restrict access to experiment data and audit access.
- Avoid experiments that reduce accessibility, cause confusion, or create unreasonable harm for a user group.
- Define guardrails for payments, security, data errors, complaints, and user-protection indicators.
- Record the changes, experiment timeframe, eligible audience, and how users were assigned to groups.

Never keep a harmful variant running solely to reach sample size or wait for statistical significance. Safety guardrails have the authority to stop an experiment under agreed rules.

## 13. Operating Workflow for an A/B Test

A complete workflow may include:

1. **Frame the question:** define the product problem and a testable hypothesis.
2. **Design:** select control/treatment, eligibility, randomization unit, primary metric, guardrails, MDE, alpha, power, and stopping rules.
3. **Verify tracking:** validate assignment, exposure, outcome events, bot exclusion, and analytics pipelines.
4. **QA variants:** test both branches across relevant devices, browsers, and business flows.
5. **Launch:** enable the experiment at the planned allocation, verify distribution, and check for SRM.
6. **Monitor:** track guardrails, data quality, and potentially harmful errors; do not interpret interim results as final conclusions.
7. **Analyze:** apply the pre-defined method, reporting effect size, confidence intervals/uncertainty, sample size, and limitations.
8. **Decide:** choose treatment, keep control, re-test, or do not deploy based on results and guardrails.
9. **Conclude:** turn off the experiment, lock in the default variant, remove temporary flags, and archive the report.

If a variant wins on the primary metric but violates a guardrail, it should not be deployed based solely on the primary metric. If results lack statistical significance, that does not automatically prove the two variants are equivalent; the experiment may have lacked sample size or the effect may be smaller than the MDE.

## 14. Practice: Distinguishing A/B Testing from Canary in Checkout

**Context:** the Checkout team is preparing two changes:

- Backend `checkout-api:v2` optimizes queries and changes fee calculation logic.
- A new UI moves the checkout button closer to the order total.

The team wants to reduce backend release risk and measure whether the new UI improves the checkout completion rate.

### Part A — Designing the Canary for the Backend

1. Keep UI logic identical across all users.
2. Route a small percentage of requests to `checkout-api:v2` via the router/gateway.
3. Monitor 5xx errors, timeouts, p95/p99 latency, CPU/RAM, fee-calculation errors, and order reconciliation.
4. Set stop thresholds and promotion criteria before increasing traffic share.
5. If criteria are met, increase traffic in stages; if not, return traffic to stable and inspect the data.

### Part B — Designing the A/B Test for the UI

1. Write a hypothesis about button placement and checkout completion rate.
2. Select logged-in users who start checkout as the eligible population.
3. Randomize stably by user ID; split control and treatment according to the planned allocation.
4. Set the primary metric to checkout completion rate; guardrails include payment failures, order cancellations, and refunds.
5. Calculate sample size from baseline and MDE; set a duration covering appropriate usage cycles.
6. Verify exposure events, outcome events, and SRM before interpreting results.

### Part C — Combining and Analyzing Separately

1. Start the A/B test only after the backend candidate passes the release safety gate, or design the analysis to separate backend and UI effects.
2. Record both release ID and experiment variant in telemetry.
3. Compare SLOs by release; compare product outcomes by variant.
4. Check for any imbalance between variants and releases.
5. Report the backend promotion decision and the UI selection decision separately.

### Result Summary Sheet

| Item | Backend Canary | UI A/B Test |
| --- | --- | --- |
| Question | Does `v2` operate safely? | Which button position improves checkout completion? |
| Groups | Stable `v1` and candidate `v2` | Control UI and treatment UI |
| Grouping unit | Request/cohort per routing policy | Authenticated user ID |
| Primary metrics | Error rate, latency, data correctness by release | Checkout completion among eligible users |
| Guardrails | SLOs, CPU/RAM, queues, fee-calculation errors | Payment failures, order cancellations, refunds |
| End condition | Promote/pause/rollback per release gate | Sufficient sample size/duration and statistical rules |
| Decision | Expand or roll back backend | Select variant or conclude inconclusive |

## 15. Practice Completion Criteria

Learners complete this lesson when they can:

1. State the different questions solved by A/B testing and Canary deployment.
2. Compare the goals, groups, grouping units, metrics, and decision criteria of the two techniques.
3. Design control/treatment, eligibility, and a randomization unit appropriate for the user journey.
4. Choose primary metrics, secondary metrics, and guardrails with clear numerator/denominator definitions.
5. Explain baseline, MDE, alpha, power, sample size, SRM, and the risk of peeking.
6. Use Canary to verify release safety through SLOs, telemetry, and data correctness.
7. Combine feature flags, Canary, and A/B testing without conflating product impact with backend release impact.
8. Report results along with limitations, data quality checks, and pre-defined stopping rules.

A/B testing helps teams learn what produces better product outcomes; Canary helps teams release new versions with controlled risk exposure. Routing infrastructure and feature flags can be shared, but the hypotheses, metrics, analyses, and decisions of each process must remain separate.
