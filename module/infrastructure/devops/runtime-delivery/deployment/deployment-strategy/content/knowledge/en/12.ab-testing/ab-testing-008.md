# Combining A/B Testing with Canary or Feature Flags in Their Proper Roles

## 1. Two Distinct Goals That Need Coordination

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn how to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; and practice traffic shifting, health checks, release observability, data compatibility, and rollback on Kubernetes or in the cloud. A/B testing, Canary, and feature flags can all control which users experience new behavior, yet they answer different questions.

- **Canary** limits risk when introducing a new release into production. Teams gradually increase traffic to the new version while monitoring errors, latency, resources, data integrity, and business safety indicators.
- **A/B testing** measures the impact of a product change by comparing variants across controlled, allocated groups. Its goal is estimating the causal impact on a defined metric.
- **Feature flag** is a mechanism to toggle or select behavior by environment, user, tenant, or cohort. It can support Canary and A/B assignment, but a flag alone does not create a statistically valid experiment.

Confusing their roles can lead a team to declare a product variant superior simply because the new version was routed to a different user group, or to expose an unstable release to too many users because an A/B dashboard shows higher conversion. Keep the decision **is the release safe?** separate from **is the product change effective?**.

After this lesson, you can choose how to combine A/B testing with Canary and feature flags, pick randomization units, design cohorts, define guardrails and target metrics, avoid confounding, interpret results properly, and plan expansion or rollback.

## 2. Distinguishing the Roles of Canary, A/B Testing, and Feature Flags

| Mechanism | Primary question | Common control unit | Outcomes to observe |
| --- | --- | --- | --- |
| Canary | Is the new release safe and stable under real traffic? | Request, user, tenant, region, or traffic percentage | 5xx, latency, crashes, saturation, business errors, dependency impact |
| A/B testing | Does variant A or B produce better product outcomes? | User, account, tenant, household, or chosen randomization unit | Conversion, retention, revenue, completion time, guardrails |
| Feature flag | Who gets which behavior, in which environment, and when? | User, tenant, cohort, environment, rule | Assignment, exposure, toggle state, audit, and fallback |

A feature flag can assign users to A or B. However, for A/B results to be valid, you need stable assignment, randomization on the right unit, accurate exposure events, pre-defined metrics, and appropriate statistical analysis.

Canary typically uses operational metrics to decide traffic expansion. A/B testing uses product metrics to compare variants. Both metric sets can coexist, but should never be collapsed into a single score where strong conversion hides safety bugs.

## 3. Recommended Coordination Model

An operationally straightforward path is checking release safety first, then evaluating product impact:

```mermaid
flowchart TD
    A[Build and test v2] --> B[Deploy v2, flag default OFF]
    B --> C[Smoke test / shadow if appropriate]
    C --> D[Canary release: small cohort runs v2 code]
    D --> E{Release guardrails pass?}
    E -->|No| F[Pause or roll back release]
    E -->|Yes| G[Expand Canary as planned]
    G --> H[Stabilize v2 release]
    H --> I[A/B test behavior A and B on same code version]
    I --> J{Sufficient sample, guardrails, valid data?}
    J -->|No| K[Hold, continue measuring, or end inconclusive]
    J -->|Yes| L[Select variant per registered criteria]
    L --> M[Roll out winning variant and clean up flag]
```

In this model, Canary validates the release while A/B testing measures behavioral impact. Both can use feature flags to control exposure, but require separate objectives and separate criteria.

You do not always have to wait for Canary to reach 100% before starting A/B. An experiment can run on a subset of v2 traffic if the design supports it, provided you control whether code version and product variant are confounded. When data is insufficient to separate factors, run the two activities sequentially.

## 4. Combination Pattern 1: Canary Validates Release, A/B Runs After Code Stabilizes

This model fits when technical changes and product changes can be decoupled.

For example, checkout v42 adds a new API while keeping fee calculation identical to v41. The team deploys v42 with feature flag `checkout.new-pricing` defaulted to OFF. A small share of requests is Canary-routed to v42 to verify startup, errors, latency, database, cache, and compatibility. Once v42 stabilizes, the team starts A/B testing old vs. new pricing algorithms on the same v42 release.

Advantages:

- Easy to tell whether a bug stems from the release or from the product variant.
- A/B control and treatment run on the same underlying binary/config, minimizing unintended technical differences.
- Release rollback remains independent of variant selection decisions.
- Experiment results are easier to interpret because the changing factor is isolated.

The trade-off is extra time: the release must clear Canary before the experiment begins. Under tight product deadlines, teams may design concurrent tests, provided sample size is sufficient and factors remain separable.

## 5. Combination Pattern 2: A/B Testing Inside a Canary

This model applies when a new version bundles both platform changes and product variants, or when testing early on a small group. For instance, 10% of users are routed to Canary release v42; within that group, half receive variant A and half receive variant B.

```mermaid
flowchart TD
    U[All users] --> R[Release router]
    R -->|90%| V1[Stable v41]
    R -->|10%| V2[Canary v42]
    V2 --> F[Experiment assignment]
    F -->|50%| A[Variant A]
    F -->|50%| B[Variant B]
```

Here, groups A and B make up only a slice of all users. If 10% of traffic routes to v42 and is split evenly between A and B, each variant gets roughly 5% of total traffic, assuming request shares reflect user shares and users generate comparable volume. Never mistake 50/50 inside a Canary for 50/50 system-wide.

This model provides quick early signals, but carries limitations:

- A/B sample size is capped by Canary user volume; statistical power may be insufficient.
- Users routed to v42 may differ from the rest if routing is non-random or prioritizes specific tenants.
- Technical bugs in v42 contaminate A/B product outcomes.
- When both A/B and release flags vary by user, assignment and exposure must be logged at both layers.
- If treatment exists only on v42 while control runs on v41, results conflate release impact with feature impact.

Use this approach only when the team can prove randomization within an eligible population, measure exposure accurately, and separate release metrics from experiment metrics.

## 6. Combination Pattern 3: Feature Flags as the A/B Assignment Mechanism

A feature flag can stably assign users or tenants to a variant. Example:

```yaml
key: checkout.pricing-experiment
type: experiment
owner: checkout-service-team
default_value: control
allocation:
  unit: user_id
  variants:
    control: 50
    treatment: 50
eligibility:
  environments: [production]
  exclude_internal_users: true
start_at: "2026-12-01T00:00:00Z"
review_at: "2026-12-08T00:00:00Z"
expires_at: "2026-12-22T00:00:00Z"
```

This is illustrative metadata, not a universal schema across flag providers. In practice, assignment may be generated by an experiment platform, SDK, or dedicated service; the flag simply receives the assignment and enables the corresponding variant.

Key principles:

- **Stable assignment:** the same user/account must retain the same variant throughout the experiment unless the protocol permits switching.
- **Randomization:** assignment must be randomized within the eligible population, never selected based on post-treatment behavior.
- **Consistent unit:** pick user, account, tenant, or device matching where impact occurs; avoid splitting by request when outcomes accumulate per user.
- **Exposure event:** log when the user actually sees or uses treatment, not merely when the flag is evaluated.
- **Audit:** record experiment ID, variant, assignment time, flag version, and applied rules.
- **Explicit default:** when the flag provider fails, fallback behavior must fit risk; never accidentally assign all users to treatment.

## 7. Choosing the Randomization Unit and Avoiding Contamination

The randomization unit governs grouping and result interpretation. Choosing the wrong unit can expose one user to both A and B or allow groups to influence each other.

| Unit | When appropriate | Risks to control |
| --- | --- | --- |
| User ID | Impact tied to individual behavior and stable login | Users switching devices/accounts or logging out |
| Account/tenant | Multiple people in one org share data or workflows | Small tenant counts, uneven tenant sizes |
| Device ID | Product is primarily tied to a device | One person having multiple devices or resetting IDs |
| Session | Short-lived impact within an independent session | One person seeing both A and B across sessions |
| Request | Stateless technical checks without user-accumulated outcomes | One user receives multiple variants; state gets mixed |
| Region/cluster | Testing regional infrastructure changes | Regional, load, and population differences causing confounding |

For checkout, usually randomize by user or account so users see consistent pricing and flows. For B2B, tenant may fit if members share workflows. Randomizing solely by request could show a user shipping fee A on the cart page and B on the payment page.

When units interact—such as users sharing inventory or participating in a marketplace—user-level randomization can cause interference. Consider cluster randomization by tenant/region or an alternative design, accounting for cluster count and intracluster correlation.

## 8. Separating Release Assignment from Experiment Assignment

When running Canary and A/B simultaneously, store at least two independent attributes:

- `release_version`: the code version serving the request/user, e.g., v41 or v42.
- `experiment_variant`: the product variant, e.g., control or treatment.

Never use a single flag to both route to v2 and toggle A/B treatment if that makes the two factors indistinguishable in analysis.

Example four-group design:

| Group | Release | Product variant | Purpose |
| --- | --- | --- | --- |
| G1 | v1 | A/control | Current baseline |
| G2 | v1 | B/treatment | Measures feature if v1 supports it |
| G3 | v2 | A/control | Measures new release impact with feature off |
| G4 | v2 | B/treatment | Measures feature on the new release |

This is a 2×2 factorial design. It separates release impact, feature impact, and their interaction, though it requires a larger population and sample size. If v1 cannot support B, or v2 cannot run A, a four-group design is infeasible. In that case, stabilize the release first and then run A/B on the same version.

Having only G1 and G4 means any difference could come from the code release, the feature, or both. You cannot attribute the entire difference to the A/B treatment.

## 9. Defining Metrics, Guardrails, and Hypotheses Before the Experiment

Before starting, write a concrete hypothesis and specify the primary metric. Avoid picking a winning metric after seeing results.

Example:

- **Hypothesis:** displaying shipping fees earlier increases checkout completion rate.
- **Population:** eligible production users, excluding employees and automated traffic.
- **Control:** current experience.
- **Treatment:** show shipping fees before the confirmation step.
- **Primary metric:** checkout completion rate among grouped users per registered definition.
- **Guardrails:** payment failure rate, cancellation/refund rate, amount discrepancies, p95/p99 latency, API errors, and support tickets.
- **Duration:** long enough to cover purchase cycles and outcome lag.
- **Stopping rules:** stop immediately on severe data or payment errors; other guardrails follow defined thresholds.

| Metric category | Example | Role |
| --- | --- | --- |
| Primary outcome | Checkout conversion | Main basis for comparing A/B |
| Secondary outcome | Average order value, time to checkout | Adds context; manage multiple comparisons |
| Safety guardrail | Payment failures, duplicate charges, refunds, complaints | Protects users and business |
| Release guardrail | 5xx, latency, crashes, DB/cache/queue saturation | Determines whether v2 is stable |
| Data quality | Assignment counts, exposure events, missing events, SRM | Validates measurement reliability |

A variant cannot be declared a winner solely on primary metric gains if critical guardrails fail. Conversely, a stable release does not prove the product variant improves the product.

## 10. Sample Size, Duration, and Statistical Analysis

A/B testing needs enough samples to detect a meaningful effect size. Before launch, define baseline, minimum detectable effect (MDE), significance level, desired power, allocation ratio, and analytical method. Sample size depends on these factors and metric type; never use a single fixed number for every experiment.

Key points to remember:

- **MDE:** smallest change the organization wants to detect. An overly small MDE sharply increases sample size and duration.
- **Power:** probability of detecting a true effect of the specified size if it exists.
- **Significance level:** controls false-positive probability per chosen method.
- **Allocation ratio:** share of users assigned to A/B; often 50/50 for optimal statistical efficiency under equal costs, though adjustable when treatment risk is high.
- **Experiment duration:** covers daily/weekly cycles, weekend behavior, seasonality, and outcome lag.
- **Multiple comparisons:** multiple metrics or variants increase false-discovery risk; define a primary metric and appropriate adjustment methods.

Do not repeatedly peek at p-values and stop immediately upon crossing a threshold if using fixed-sample testing. If sequential testing or always-valid inference is needed, use methods explicitly designed for continuous monitoring.

### 10.1. Checking Sample Ratio Mismatch (SRM)

If 50/50 was configured but assigned user counts are 70/30, there may be bugs in assignment, event tracking, eligibility, or data loss. This is Sample Ratio Mismatch (SRM). Do not interpret uplift until the root cause is understood.

Check:

- Are randomization unit IDs duplicated or mutating?
- Do flag rules favor one user/tenant group?
- Are exposure events missing in one variant?
- Are user exclusion filters applied uniformly?
- Are assignments changing across sessions or devices?

### 10.2. Analyzing by Initial Assignment

Usually, primary analysis should follow initial assignment (intention-to-treat) to avoid bias from analyzing only users who actively interacted with treatment. Exposure/compliance analysis can be added to understand mechanisms, but must be clearly distinguished because "being exposed" often correlates with user behavior.

## 11. Coordination Workflow in a Real Release

A reference workflow for a checkout change:

1. **Separate goals:** document what code release v42 changes and what behavior the experiment changes.
2. **Create separate flags:** a release flag controls new code paths; an experiment flag/assignment controls control/treatment.
3. **Pre-production testing:** unit, integration, contract, migration, load, security, and assignment-stability tests.
4. **Deploy v42 with feature OFF:** ensure new code does not auto-enable treatment for all users.
5. **Canary release:** route a small cohort to v42; watch release guardrails, dependencies, and data integrity.
6. **Expand release:** increase traffic only when errors, latency, resources, and data integrity pass criteria.
7. **Start A/B:** within the eligible population, randomly allocate A/B on the chosen unit; log assignment and exposure events.
8. **Monitor two layers:** release dashboard by version and experiment dashboard by variant; never mix the two metric sets.
9. **Conclude experiment:** once sample size/duration is met with no guardrail violations, analyze per registered protocol.
10. **Select and roll out:** choose control, treatment, or inconclusive; roll out treatment gradually if it wins.
11. **Cleanup:** delete experiment assignment, release flag, and temporary code branches after the rollback window; retain operational kill switches if needed.

## 12. Assignment and Event Configuration Example

Illustrative pseudocode for a simple flow. Real implementation depends on the flag/experiment SDK.

```typescript
type Variant = "control" | "treatment";

async function getCheckoutBehavior(userId: string, release: string) {
  // Release routing is controlled separately by Gateway/deployment policy.
  const eligible = await isEligibleForCheckoutExperiment(userId);

  const variant: Variant = eligible
    ? await experimentAssignment("checkout-shipping-v1", userId)
    : "control";

  await recordExposure({
    experimentId: "checkout-shipping-v1",
    userId,
    variant,
    releaseVersion: release,
    timestamp: new Date().toISOString(),
  });

  return variant === "treatment"
    ? showEarlyShippingPrice()
    : showCurrentShippingPrice();
}
```

This example highlights that release version and experiment variant are two separate attributes. In production code, avoid emitting duplicate exposure events on every re-render if exposure is defined as the first time a user sees treatment. Prevent duplicate events, respect consent/privacy, and avoid logging direct personal identifiers in analytics when policy requires pseudonymous IDs.

### 12.1. Fields to Record in Events

| Field | Meaning |
| --- | --- |
| `experiment_id` | Experiment identifier |
| `variant` | Control or treatment |
| `randomization_unit` | Chosen user/account/tenant/device |
| `assignment_id` | Stable assignment record |
| `exposure_timestamp` | Actual exposure timestamp |
| `release_version` | Serving code version |
| `flag_config_version` | Applied rule/targeting version |
| `environment` | Production/staging; primary analysis typically uses only the designated population |
| `eligibility` | Eligibility status and exclusion reason if applicable |

## 13. Handling Bad Canary with Positive A/B Uplift

This situation requires keeping the two decision layers distinct. Suppose treatment lifts conversion by 3%, yet v42 has p99 breaching SLO, rising 5xx rates, or database connection waits exceeding thresholds.

Actions:

1. Stop increasing v42 traffic or roll back the release per registered guardrails.
2. Preserve experiment data and mark results as impacted by a release incident.
3. Never declare treatment the winner if technical bugs altered the measured population or experience.
4. Fix the release, re-run Canary, and confirm stability.
5. If needed, rerun the experiment on the stabilized release under a new protocol or follow an agreed analysis plan.

Product uplift never compensates for safety bugs, data loss, or SLO breaches. An experiment can show positive statistical numbers yet remain unshippable while the platform is unstable.

## 14. Handling Healthy Canary with Inconclusive A/B

If v42 is stable while A/B lacks sufficient sample size, has wide confidence intervals, or lacks practical significance, keep release v42 without rolling out treatment. The two decisions are independent:

- Keep v42 code if release guardrails pass and code poses no risk.
- Keep treatment at control or close the experiment as inconclusive if product evidence is insufficient.

Never enable treatment at 100% simply because Canary succeeded. Canary confirms operational stability; it does not prove the product variant is better.

## 15. Rollback and Experiment Conclusion

Release rollback and experiment closure must be handled separately:

| Scenario | Release action | Experiment/flag action |
| --- | --- | --- |
| v2 technical failure | Shift traffic back to v1 or roll back workload | Stop new exposures; keep assignments/events for incident analysis |
| Treatment causes business harm | May keep v2 if code is stable | Revert treatment to control; record timestamp and affected cohort |
| Experiment inconclusive | Keep release if safe | Do not auto-promote; close or extend per protocol and owner |
| Treatment wins, guardrails pass | Keep release stable | Roll out treatment gradually, monitor post-experiment |
| Flag provider outage | Use release's designed fallback | Do not assign new random variants; use stable assignment or control per policy |

Before cleanup:

- Finalize experiment decision and archive results, hypothesis, metrics, sample size, confidence intervals, and limitations.
- Confirm assignments are no longer needed for active users.
- Make the winning behavior default or retain control.
- Remove unused treatment/control code branches, temporary events, and targeting rules.
- Retain required operational metrics and audits; do not delete experiment data in violation of retention policies.
- Ensure release rollback remains independent of experiment flag cleanup.

## 16. Practice: Canary Release Combined with Checkout A/B

A checkout service is preparing release v42. v42 updates the request-handling framework and adds early shipping-fee display. The team wants to test whether early display lifts conversion. The gateway supports weighted routing; the feature flag provider supports stable assignment by user ID. v41 and v42 share the same database.

Create a plan covering:

1. Separating the release flag and experiment flag; state the purpose and owner of each.
2. Choosing the Canary cohort and traffic share to validate v42 stability.
3. Defining when A/B starts and the eligible population.
4. Picking the randomization unit; explain why request-level assignment is unsuitable.
5. Defining primary metric, secondary metrics, release guardrails, and business guardrails.
6. Designing assignment/exposure events with `experiment_id`, `variant`, and `release_version`.
7. Specifying sample size, MDE, power, duration, and SRM detection.
8. Handling v42 bugs when treatment shows uplift, and stable v42 when A/B is inconclusive.
9. Planning winning-treatment rollout and flag cleanup.

### Reference Solution Approach

First deploy v42 with the release flag or new behavior OFF. Canary a small cohort to v42, monitoring 5xx, p95/p99, crashes, DB connections, checkout errors, and data compatibility. If v42 is unstable, halt the release; do not start A/B because platform failures will confound results.

Once v42 passes guardrails, start A/B on eligible users. Stably assign 50/50 by user ID between control (current fee display) and treatment (early fee display). Log assignment once and exposure when users actually see the content. Track checkout conversion as the primary metric; payment failures, refunds, amount mismatches, latency, and support contacts serve as guardrails. Specify MDE and sample size upfront; check SRM and event loss.

If v42 hits release bugs, roll back v42 even if treatment shows uplift; preserve experiment data and re-evaluate after fixing. If v42 is stable but A/B lacks samples, keep the release without enabling treatment broadly. When treatment wins per protocol and guardrails pass, gradually roll out treatment, monitor post-expansion, and remove the experiment flag and control branch after the rollback window.

## 17. Checklist Before Combining Canary, A/B, and Feature Flags

- [ ] Release goal and experiment goal are documented separately.
- [ ] Release flag and experiment flag have separate names, owners, defaults, and expirations.
- [ ] Canary routing is measured by version; A/B assignment is measured by variant.
- [ ] Randomization unit matches how users share state.
- [ ] Assignment is stable and exposure events are logged accurately.
- [ ] Control and treatment differ only in the registered factor; other factors remain equivalent.
- [ ] Release guardrails and business guardrails are defined upfront.
- [ ] Primary metric, MDE, power, sample size, duration, and analysis method are pre-registered.
- [ ] Checks cover SRM, missing events, eligibility, and contamination.
- [ ] Databases, caches, queues, and dependencies are compatible across versions during overlap.
- [ ] Release rollback works independently of disabling treatment.
- [ ] Plans exist for rolling out winners, concluding the experiment, and cleaning up flags.

Canary answers whether a release is safe to expand. A/B testing answers which product variant yields better outcomes. Feature flags provide exposure and assignment control, but must be paired with proper randomization, telemetry, statistics, and lifecycle management. Keeping these three roles distinct allows teams to protect systems during releases and measure product impact without mistaking technical bugs for feature performance.
