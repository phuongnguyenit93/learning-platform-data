# Using SLOs to Prioritize Improvements and Evaluate Changes

SLOs are useful when they help a team pick what work to do and verify whether changes protect user experience. A green number on a dashboard does not by itself prove a release was good; burning through budget does not by itself tell you which engineering task to tackle first.

This lesson belongs to the **SLOs and Error Budgets** chapter, guiding how to use Datadog data to prioritize reliability improvements and evaluate the impact of changes. Illustrative services, versions, figures, and policies are self-constructed for lab purposes. This article does not deploy code, shift traffic, edit SLOs, enforce release policies, or send real notifications.

## 1. Moving from Indicators to Decision Questions

An SLO should tie to an experience or outcome the team must protect: successful requests, acceptable latency, sufficiently fresh data, or jobs completing properly. Target and window state the agreed reliability level; they do not identify root causes on their own.

Before using an SLO for decisions, know:

| Component | Question That Must Be Answered |
|---|---|
| SLI | Measuring events, time, or which model? |
| Population | What are the service, environment, route/group, and eligible events? |
| Target/window | What level is required over what span? |
| Owner | Who is accountable for the objective and data? |
| Budget/burn | How much is consumed and are recent errors accelerating? |
| Decision | Choosing improvement work, evaluating a release, or handling an incident? |

Datadog displays the SLI and remaining error budget by SLO target and timeframe; see [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#configuration). When pulling data for discussions, keep scope and snapshot time intact so stakeholders discuss the exact same measurement.

An SLO is not by itself a pipeline command, nor is it automatically a customer SLA. Teams must agree on which evidence triggers which decision and who acts within assigned responsibilities.

## 2. Prioritizing Reliability by Impact to Reduce

SLOs connect engineering work to user experience rather than debating "this component looks unoptimized." Google SRE describes using SLOs/error budgets to allocate effort between reliability and other goals; see [Implementing SLOs](https://sre.google/workbook/implementing-slos/).

An analysis sequence might be:

1. Confirm the measurement still represents the experience to protect.
2. Identify periods or groups contributing the most bad behavior.
3. Correlate incidents, deployments, and investigation data to find evidenced causes.
4. Pick work capable of reducing impact, recurrence, or recovery time.
5. Record the hypothesis, owner, and how to verify after changing.

Do not prioritize solely by alert count. A silent bug that fires no notifications yet breaks many requests can deserve higher priority than a noisy monitor repeating for an already known incident.

Nor should you pick only the group with the largest request total. Low-traffic yet critical journeys may need separate objectives or checks. A volume-weighted overall SLO does not automatically satisfy every business requirement of small groups.

If significant data is missing, an observability improvement task may need to come first so subsequent decisions are trustworthy. Still, unobserved does not mean healthy; confirmed incidents must still be surfaced even when their telemetry is incomplete.

## 3. Breaking Down Budget by Evidence, Not Arbitrary Summation

For a metric-based SLO with non-overlapping groups, shared contract, and same snapshot W, you can inspect the bad-event contribution of group i:

```text
Full-W budget: E = (1 - target) × total_W.
Group i contribution to this budget: bad_i / E.
```

Self-constructed example: 99.9% target, total_W = 1,000,000, budget E = 1,000. If a confirmed timeout class accounts for 300 bad events in that same population, it contributes 30% of the budget at that snapshot.

This does not prove fixing one timeout ticket will eliminate exactly 300 future errors. You must know whether those errors share a root cause, whether they recur, and whether the change actually addresses that cause.

An investigation table might contain:

| Issue Class | Confirmed Bad/Impact | What to Investigate Next |
|---|---|---|
| Dependency timeout | Event set tagged by evidence | Slow dependency, mismatched timeout, or retry-induced load? |
| Release regression | Interval/version with rising errors | Controlled against traffic and concurrent changes? |
| Stale data | Job set violating freshness | Queue backlog, slow source, or inadequate measurement? |
| Telemetry loss gap | Insufficient coverage | Restore observability and verify experience via suitable source |

Do not add budget percentages of two different SLOs into a "company-wide budget" without a shared model. They can differ in targets, denominators, units, and double-count the same incident. Nor should you add overlapping groups or intervals and call that total impact.

For time-based SLOs, group aggregation has its own semantics; do not substitute the bad-request addition formula above directly. Always start from the actual SLI definition.

## 4. Choosing Improvement Work via a Testable Hypothesis

After identifying an impact group, write the work in terms of desired outcome. Example:

```text
Problem: recurring dependency timeouts in checkout lab.
Evidence: group of incidents and events verified within the same scope.
Hypothesis: changing dependency handling can cut bad requests
in this group without raising latency or corrupting business outcomes.
Evaluation: compare under the same contract, split versions/cohorts, and check guardrails.
```

There is no need to turn every option into a contrived precision score. Compare factors side by side:

| Factor | Helpful Question |
|---|---|
| Impact | How many bad experiences fall inside the objective and how severe are they? |
| Recurrence | Is this an isolated incident or a recurring error class? |
| Evidence | Has a root cause been established or only a time correlation? |
| Improvement potential | Does the change cut error probability, blast radius, or recovery time? |
| Effort/dependencies | Which teams, data, and execution time are required? |
| Side effects | Could it shift failures into latency, correctness, or other components? |
| Verifiability | By what facts can improvement and regression be recognized? |

Work that cuts detection/recovery time can be valuable even without reducing initial failure probability. Work that clarifies data can reduce uncertainty in future decisions. Specify the type of benefit rather than promising every task raises the SLI right away.

Impact estimates need uncertainty bounds and assumptions. Total bad events from a past incident are evidence of the past, not a guaranteed count of errors avoided after a fix.

## 5. Agreeing on an Error Budget Policy Before It Is Needed

An error budget policy describes how the organization reacts when reliability degrades: who reviews data, what work gets prioritized, exceptions, and criteria for returning to normal operations.

Google presents an **example** policy linking budget exhaustion to release limits and exceptions for urgent/security issues. That is one organization's illustration, not a default Datadog rule; see [Example Error Budget Policy](https://sre.google/workbook/error-budget-policy/).

A lab policy might clarify:

- Which SLOs and timeframes participate in decisions.
- What evidence resolves missing data or disputed classifications.
- Who owns investigation, decisions, and handoff.
- When reliability work takes priority or change expansion is paused.
- Needed exceptions and who holds approval authority under existing processes.
- Criteria to review, lift temporary holds, and record outcomes.

Policies support consistent decisions; they are not meant to punish a team that just suffered an incident. Without resources or control over a dependency, displaying a negative budget and telling the team to "fix it now" is not an actionable plan.

Do not adjust targets automatically just to dodge triggering a policy. If an old objective no longer fits, review user expectations and product requirements transparently, separate from evaluating a change currently in flight.

Enforcing a policy via humans or pipelines is a separate implementation choice. A status color on a dashboard does not prove releases were halted, exemptions processed, or teams aligned on interpretation.

## 6. Keeping Measurement Contracts Stable When Evaluating Changes

To tell whether a change helped or harmed, compare two datasets with equivalent meaning. Record a baseline before deploying or before retrospective analysis:

| Baseline Component | What to Watch |
|---|---|
| Good/bad definition | Do not change error classification between sides without explicit notes |
| Population/scope | Same request types, service/environment, and exclusion rules |
| Counting method | Attempt vs. transaction; how are retries/timeouts handled? |
| Source data | Instrumentation, sampling, pipeline, and coverage |
| Timeframe/group | Windows and dimensions to compare |
| Target/corrections | Do not mix results using different targets or corrections |
| Version/change | Change identifier, timestamp, scope, and concurrent changes |

If a release simultaneously modifies business logic and changes instrumentation, new ratios can differ simply because measurement changed. Isolate or document the uncertainty rather than assuming the entire delta is an experience improvement.

For instance, dropping another timeout group from total can boost the SLI without eliminating a single timeout. Changing error responses to `2xx` while the business transaction still fails is likewise not a reliability win if the SLI is meant to reflect business outcomes.

If a contract needs fixing because it measured wrongly, fixing it is valid; record the contract version and historical comparison limits. A metric keeping the same name does not guarantee it kept the same semantics.

## 7. Writing Evaluation Criteria Before Viewing Changes

Before inspecting results, write the hypothesis alongside acceptance conditions. Waiting until charts appear to pick criteria makes it easy to cherry-pick data favoring a desired conclusion.

Lab design template:

```text
Change: improve dependency handling in checkout lab.
Primary hypothesis: reduce bad requests of the identified timeout class.
Comparison: same event contract, split by version and needed request groups.
Must preserve: correctness, latency, and other error paths do not degrade beyond agreed limits.
Coverage: sufficient data representing target request paths.
Decision: continue observing, expand per process, hold for investigation,
or use the agreed rollback/recovery plan.
```

Specific thresholds must follow the test/organization's objectives. Do not assume a 99.9% SLO target means every 5-minute canary window must pass that exact threshold regardless of sample size.

Pick a small set of meaningful guardrails. Measuring only success ratio can miss requests succeeding much slower or corrupting data. Adding too many metrics without clear thresholds makes decisions harder.

Separate urgent triggers requiring immediate response from criteria proving long-term improvement. A severe-impact signal can justify holding rollout per process, whereas declaring sustained error reduction needs longer observation.

## 8. Choosing an Appropriate Comparison Design

Changes can be evaluated via before/after history or control/canary cohorts when infrastructure and workflows support them. Each approach has limits.

| Design | What It Helps With | Limits to Check |
|---|---|---|
| Before/after | Inspects behavior shifting over time | Traffic, schedules, load, and other changes may shift concurrently |
| Two versions simultaneously | Reduces part of time-based variance | Request/infrastructure distribution may be unequal |
| Canary in designed scope | Observes candidate before expansion | Must be representative; may share dependencies with control |
| Known lab test suite | Verifies semantics and error paths | Does not automatically represent full production |

Google SRE stresses that canaries need representative signals attributable to the change; before/after comparisons are easily confounded by time. See [Canarying Releases](https://sre.google/workbook/canarying-releases/).

An instance serving mostly health checks should not be compared directly against one handling heavy checkout requests. Two versions of the same service may also sit in different regions, instance types, or cache states.

The control group can also suffer indirect impact from the change via shared dependencies. When both sides degrade, investigate system-wide; when only one degrades, check population differences before concluding.

Evaluation design must stay within assigned change workflows. Having SLO data does not authorize shifting traffic or deploying a new canary; the lesson can be completed with analysis and planning if execution access is outside scope.

## 9. Long-Term SLOs Can Dilute New Regressions

Self-constructed example for a metric-based SLO window mixing older data and a slice from a new version:

| Data Slice | Total | Bad | Error Ratio |
|---|---:|---:|---:|
| Older slice | 990,000 | 99 | 0.01% |
| New version slice | 10,000 | 500 | 5% |
| Full window | 1,000,000 | 599 | 0.0599% |

The full-window SLI is 99.9401%. With a 99.9% target, budget E = 1,000 bad events; consumed = 59.9%, remaining = 40.1%. Looking at the overall result alone makes everything appear fine.

Yet the new version slice has a 5% error ratio, corresponding to a burn rate of 50 relative to the 0.1% allowed ratio in this math. Recent results require investigation even though the long-term SLO has not breached.

Therefore, use two layers of information:

- Primary SLO/window to track cumulative reliability and budget against agreed targets.
- Version/cohort data and recent windows to catch fresh impact, alongside counts and coverage.

You do not need to alter the core SLO just to spot release regressions. Break down corresponding metrics/groups or use suitable comparison views; keep clear which measure is the primary objective and which evaluates changes.

The reverse also happens: a new version reduced errors, yet the 30-day SLO still carries an old incident. Unrecovered budget does not prove the fix failed. Observe both new behavior and how the rolling window shifts.

## 10. Traffic Mix Can Make Totals Look Better While Every Group Worsens

The self-constructed example below has two non-overlapping request groups. Compare A and B, sharing the same event contract but differing in traffic mix:

| Version/Set | Group | Total | Bad | Error Ratio |
|---|---|---:|---:|---:|
| A | Light | 100,000 | 100 | 0.1% |
| A | Heavy | 900,000 | 9,000 | 1% |
| A total | Both | 1,000,000 | 9,100 | 0.91% |
| B | Light | 900,000 | 1,800 | 0.2% |
| B | Heavy | 100,000 | 2,000 | 2% |
| B total | Both | 1,000,000 | 3,800 | 0.38% |

Overall SLI A = 99.09%, B = 99.62%. Looking only at totals, B seems noticeably better. Yet both the light group and heavy group in B have double A's error ratio; B merely received far more traffic from the inherently less error-prone group.

With a hypothetical 99.5% overall target, E = 5,000 in both sets:

```text
Remaining A = (5,000 - 9,100) / 5,000 × 100% = -82%.
Remaining B = (5,000 - 3,800) / 5,000 × 100% = 24%.
```

The overall budget also looks better, yet is not evidence of the new code's effect. The source of the difference must be separated from traffic composition.

Inspect each group separately and, where appropriate, compute a standardized weighted metric with fixed weights. For example, using A's weights of 10% light, 90% heavy:

```text
Weighted error ratio A:
0.1 × 0.1% + 0.9 × 1% = 0.91%.

Weighted error ratio B under the same weights:
0.1 × 0.2% + 0.9 × 2% = 1.82%.
```

This is a standardized-weight analysis to understand data, not altering real counts or silently replacing the overall SLI Datadog displays. Weights must be explained and fit the question.

Not every traffic-mix shift is noise to remove: a product change might intentionally move users to a different flow. In that case, evaluate both final user experience and per-flow effects, stating clearly what the measurement tracks.

## 11. Using Versions and Deployment Tracking for Evidence

Datadog uses the `version` tag in Unified Service Tagging to support deployment tracking and comparing service behavior. When data aligns, Deployment Comparison shows requests, errors, and endpoint latency/errors by version. See [Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

In an evaluation record, capture at minimum:

| Field | What to Know |
|---|---|
| `service` | Exact service to protect |
| `env` | Exact environment, never mixing lab with production |
| `version` | Which version/change actually served events |
| Route/resource | Are the compared request types equivalent? |
| Region/cohort if needed | Any substantial load or infrastructure differences? |
| Timestamp | Active period and actual rollout phases |

Do not assume custom metrics automatically carry the version tag just because traces do. Check which tags actually exist on good/bad/total sources before filtering. If data lacking version is dropped from a query, report incomplete coverage.

A version tag on the SLO object does not restrict the query to that version. Data scope remains governed by the measurement's query/filter/group.

Datadog also notes that new error-type indicators on a version do not by themselves prove that version caused those errors. Not having observed an error in an earlier version differs from certainty that the bug did not exist. Use the indicator to start investigating, then gather evidence on request paths and causes.

If a new version changes multiple components at once, version data partitions results without isolating individual sub-changes. Documentation should state only the level of attribution evidence supports.

## 12. Connecting SLOs to Change Timelines and Investigation Data

Datadog Change Tracking can display service/dependency changes such as deployments, configs, feature flags, and other supported changes when configured. See [Change Tracking](https://docs.datadoghq.com/change_tracking/).

An investigation flow might look like:

1. Locate the window/group where bad behavior rose.
2. Check the timeline of related changes in the same range.
3. Split by version/cohort and identify routes or dependencies contributing to impact.
4. Use logs/traces or suitable data to test hypotheses.
5. Note alternative explanations and areas still lacking evidence.

A deployment marker lining up with rising errors is temporal correlation, not automatically causation. Traffic spikes, dependency shifts, or infra incidents may coincide. Conversely, a release bug may surface late only under specific data or load.

SLOs show how the protected outcome fared; metrics/logs/traces explain the mechanism. Do not expect an aggregate ratio to pinpoint stack traces, database queries, or code lines to fix.

Record references sufficient for others to inspect under granted permissions: service, version, route/group, time range, and investigation resources. Avoid pasting raw sensitive payloads into reports just to illustrate errors.

## 13. Comparing Counts, Ratios, and Magnitudes of Change

A report saying only "errors dropped 50%" omits the denominator and comparison method. Self-constructed example:

| Set | Total | Bad | Error Ratio |
|---|---:|---:|---:|
| A | 200,000 | 400 | 0.2% |
| B | 500,000 | 500 | 0.1% |

Bad count rose from 400 to 500—a 25% increase—while the error ratio halved. Both statements are true about different quantities. To evaluate per-request reliability, read ratios alongside volume; to gauge total user impact, also examine event counts and criticality.

The absolute difference in error ratio is 0.1 **percentage points**; the relative difference is a 50% decrease. An SLI moving from 99.8% to 99.9% likewise rises 0.1 percentage points, not a 50% increase in SLI.

When counts are small, a handful of events can swing ratios sharply. Zero bad events in a small sample proves only that the observed sample had no bad events; it does not prove a very high target will hold steadily across all future traffic.

When statistical inference is needed, select methods matching the comparison design and assumptions with someone accountable for analysis. Do not call a difference "definitely significant" simply because two percentages differ or chart lines separate.

If using remaining budget for comparison, keep target and measurement identical. 20% remaining on a 99.99% target SLO does not automatically represent the same request count or risk level as 20% remaining on a 99% target SLO.

A conclusion should state: what was observed, over which sets it was compared, what confounders remain, and how strongly impact can be attributed to the change. "Newer results look better in observed data, yet traffic mix shifted so release effect is not isolated" is valuable input for the next step.

## 14. Choosing Next Steps by Agreed Criteria

Evaluation results should lead to a concrete step in the change workflow, not merely a dashboard screenshot. You can use self-defined work statuses like the following; they are not native Datadog SLO statuses.

| Evaluation Result | Potentially Appropriate Next Step |
|---|---|
| Data supports hypothesis, guardrails hold, scope sufficient | Proceed or expand per assigned workflow |
| Insufficient traffic/representative request paths | Continue observing with clear limits and review checkpoint |
| Confirmed regression or significant impact | Hold expansion, triage, and apply suitable mitigation |
| Figures untrustworthy due to coverage/contract | Fix measurability or gather evidence before declaring pass |
| Mixed results across groups | Analyze blast radius and adjust change design |
| Objective/change no longer needed | Document rationale and manage resource lifecycle |

Rollback, disabling feature flags, or roll-forward are operational choices with their own mechanisms and permissions. Do not assume every rollback works safely on current schema/data changes; evaluation plans must reference team-agreed recovery options.

If stakeholders disagree on calculations or incident labels, preserve evidence and resolve via existing policy channels. Do not edit targets, filter out events, or tweak charts to end a debate with green indicators.

SLOs are a vital input, yet do not cover every risk class. A change breaking correctness or data integrity may demand action even while availability SLOs pass. Related guardrails and product requirements remain part of the decision.

## 15. Post-Change Monitoring and Feeding Results Back to Backlog

One lab comparison or low-load stretch does not prove lasting improvement. Pick review checkpoints around system traits: periodic traffic, batch jobs, cache warm-up, rare request paths, or dependencies that surface later.

Monitor at least three layers:

| Layer | What to Verify |
|---|---|
| User outcomes | Did bad behavior under the objective drop within the protected scope? |
| Side effects | Did latency, correctness, load, or another SLO degrade? |
| Measurement sustainability | Do queries, tags, coverage, and routing still match the contract? |

Rolling budgets can recover slowly or jump as old incidents exit the window. Post-change results must distinguish "error source no longer appears in new data" from "full-window SLI returned to target."

When an improvement meets goals, log evidence and remaining limitations so the team does not re-investigate from scratch. When it misses, preserve lessons learned: where the hypothesis failed, what data was missing, and what work follows.

Route action items to the right owners and work trackers. An item like "reduce checkout timeouts" needs verifiable criteria and clear scope; "make reliability better" is hard to complete consistently.

You do not need to collect every dimension to prove results. Pick tags/groups and telemetry sources needed for the hypothesis, monitor coverage, and manage environment usage. A right-sized, stable, explainable measurement plan is far easier to maintain than dozens of dashboards nobody understands.

## 16. Improving Measurements Transparently

SLOs should be reviewed when products, architecture, or expectations evolve. That differs from changing measurements to make a bad release look good.

Valid changes may include:

- Fixing instrumentation that double-counted or dropped an event class.
- Shifting measurement boundaries to better reflect user experience.
- Splitting a critical journey out from an overly broad aggregate SLO.
- Updating targets after assessing requirements and capability.
- Fixing scope that accidentally included non-target traffic.

For each change, record the reason, owner, effective date, and how to interpret history. Do not treat both sides of a window as the same measurement if the contract changed.

Datadog provides status corrections to exclude intervals via SLO configuration mechanisms; see [SLO status corrections](https://docs.datadoghq.com/service_level_objectives/#slo-status-corrections). When used, ensure comparisons account for identical corrections. A correction changing budget figures does not prove the underlying experience was fixed.

Teams must also accept concluding that an SLO does not yet represent the goal well enough. In that case, prioritize improving the SLI and keep known impact evidence rather than optimizing a flawed metric.

SLOs derive value from shared agreement and maintenance, not from always passing. Using data to choose reliability work must stay grounded in real users, even when findings disfavor a recent release.

## 17. Practice Exercise: Setting Priorities and an Evaluation Plan

This exercise uses self-constructed data or authorized historical read access. No deployments, traffic shifts, or real fault injection are needed to complete the record.

### Step 1: Describe the SLO and Facts

Suppose checkout lab uses a metric-based SLO with a 99.9% target. Snapshot W has one million eligible events, giving a budget of 1,000 bad events. The team verified these facts:

| Fact | Initial Meaning |
|---|---|
| 300 bad events belong to a recurring timeout class | One evidenced candidate for impact reduction |
| 200 bad events occurred in an incident with prolonged triage | May need faster detection/recovery, not just code fixes |
| Some intervals lack confirmed coverage | Population-wide conclusions remain limited |
| One change is ready for evaluation | Needs criteria before inspecting new results |

Do not sum every row if events might overlap; first check the relationship between the timeout class and the incident. Intervals lacking coverage must not be entered as 0 bad.

### Step 2: Pick Priority and Explain

If impact is ongoing, follow incident procedures first; a budget snapshot never replaces active incident response.

For the backlog, pick one item with clear scope. For example, prioritize investigating the timeout class if it recurs, carries significant impact, and has an established path to verify root cause. If facts show shortening triage avoids substantial impact via known steps, that can also beat a major code change resting on heavy assumptions.

The record must state why this item was picked, what remains unknown, and what evidence would reorder priorities. You are not forced to rank A strictly above B purely from the numbers 300 and 200.

### Step 3: Design the Evaluation

Using the hypothesis "changing dependency handling reduces timeouts", write:

```text
Preserved population/contract:
Bad event group to reduce:
Versions or cohorts to separate:
Baseline and verification source:
Load intervals/request paths that must be represented:
Latency/correctness and other side-effect guardrails:
Sufficient-data criteria, stop/hold expansion conditions:
Result reviewer and regression handling plan:
```

Pick a comparison design supported by the environment. If only before/after is possible, record traffic/timeframe confounders to control and attribution limits; do not call it a controlled experiment without an actual control.

### Step 4: Analyze a Hypothetical Result

Use the traffic mix A/B table from Section 10. Recalculate overall and per-group SLIs, then answer:

- Why is B's overall better while every individual group is worse?
- What did overall remaining budget mask in evaluating the release?
- To isolate version effect from traffic mix, what data or design is needed?
- Which conclusion has sufficient evidence: proceed, observe further, or hold for investigation per process?

Next, use the rolling example from Section 9 to explain why waiting for a 30-day SLO to breach can make change evaluation too slow.

### Step 5: Write a Properly Scoped Conclusion

A lab conclusion might read:

```text
Observed: overall SLI rose in set B.
Limitations: traffic mix shifted; both individual groups have higher error ratios.
Not concluded: code change improved reliability.
Next step: hold expansion per evaluation workflow, check equivalent
cohorts/versions, and investigate regressed groups.
```

This is an example of writing conclusions from hypothetical facts, not reporting a real deployment. Exercise output is an evidenced decision and follow-up verification plan, not a message saying "SLO is green so the release passed."

## 18. Conclusions That Easily Skew Priorities

| Misleading Conclusion | How to Re-Check |
|---|---|
| "This monitor fires the most alerts so fix it first" | Separate notification volume from user impact and bad behavior |
| "Overall SLO passes so the new version is good" | Inspect version/cohort data and recent windows |
| "Rising budget proves the fix worked" | Check expiring events, traffic, scope, and corrections |
| "Same service means two versions share equivalent traffic" | Compare routes, regions, request types, infra, and sample sizes |
| "Errors rose after deploy so the deploy caused them" | Seek causal mechanism evidence and concurrent changes/conditions |
| "Bad count rose so reliability worsened" | Read total, error ratio, and total impact together |
| "Overall improved so every group improved" | Check traffic mix and per-group ratios |
| "Lowering the target is a reliability improvement" | Separate changing goals from changing measured experience |
| "Zero errors across few requests is enough" | Check representativeness, coverage, and uncertainty |
| "Exhausted budget means Datadog auto-blocks releases" | Verify whether policies and enforcement mechanisms exist |
| "All SLO budgets sum into one shared number" | Check units, targets, populations, and overlaps |
| "SLO doesn't measure correctness bugs so they don't matter" | Inspect guardrails and product requirements beyond current measures |

If new facts change a hypothesis or priority, update the record and rationale. What must remain consistent is the evaluation method and user goal, not defending an initial conclusion at all costs.

## 19. Prioritization and Change Evaluation Record Template

You can use this short template:

```text
SLO ID / owner / service / environment:
Experience and population to protect:
SLI contract / target / timeframe / corrections:
Snapshot SLI, budget, and burn; accompanying counts/coverage:
Issue to prioritize and impact evidence:
Causal hypothesis; improvement hypothesis:
Expected benefit, uncertainty, effort, and dependencies:
Change/version/cohort and evaluation scope:
Comparison design; baseline; traffic mix; time/timezone:
Guardrails, sufficient-data rules, and decision criteria:
Overall and per-group results; counts and ratios:
Confounders and supportable level of attribution:
Decision/next steps, accountable owner:
Regression handling plan per process:
Post-change checkpoints and unverified areas:
Authorized investigation links/resources:
```

Keep required evidence without inserting tokens or sensitive data. Anyone taking over must understand what changed, the goal, verification results, and remaining limits.

SLOs help prioritize when they tie user experience to impactful work and clear verification. Using budgets for context, checking change data by appropriate population, and cross-referencing metrics, logs, and traces lets Datadog support data-driven decisions across both improvements and releases.
