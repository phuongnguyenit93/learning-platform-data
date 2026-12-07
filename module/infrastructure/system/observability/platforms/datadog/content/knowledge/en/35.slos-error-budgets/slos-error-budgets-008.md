# Multi-Window Burn-Rate Alerts

An SLO can still meet its 30-day objective while a new incident is causing continuous user errors. Conversely, an SLO may not yet have recovered from a past incident even though the system is currently working normally. Looking solely at full-window SLO status is insufficient to decide whether to wake an on-call engineer right now.

Burn-rate alerts evaluate recent bad levels relative to the bad ratio permitted by the SLO target. Pairing a long window with a short window identifies both severity and whether the incident is still ongoing. Datadog supports this evaluation in SLO burn-rate alerts. [Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/)

This lesson focuses on understanding, calculating, and configuring multi-window conditions in Datadog. Thresholds, numbers, and service names in examples serve to teach design; adjust them to fit the SLI, traffic, and response capability of real systems.

## 1. Burn Rate Is a Multiplier Relative to Allowed Bad Ratio

Let S be the SLO target as a number from 0 to 1. With a 99.9% SLO, S equals 0.999 and the allowed bad ratio is:

```text
b = 1 - S = 0.001 = 0.1%
```

In an evaluation window w, let e(w) be the observed bad ratio. That window's burn rate is:

```text
BR(w) = e(w) / b
```

For a request-based SLI:

```text
e(w) = bad requests in w / eligible total requests in w
```

For a time-based SLI, numerator and denominator carry time units per the SLO definition, such as bad time divided by total counted time. Do not take a request error ratio from another source to substitute for a time-based SLO's burn rate.

Burn rate is dimensionless. Datadog explains it as the ratio between the observed error rate and the error budget as a rate; speaking of "budget requests" or "budget minutes" requires the corresponding denominator. [Burn rate is a better error rate](https://www.datadoghq.com/blog/burn-rate-is-better-error-rate/)

With the same 99.9% target:

| Bad Ratio in Window | Burn Rate | Interpretation |
|---|---:|---|
| 0% | 0 | No bad portion observed in counted data |
| 0.05% | 0.5 | Half the allowed bad ratio |
| 0.1% | 1 | Equal to the allowed bad ratio |
| 0.6% | 6 | Six times the allowed bad ratio |
| 1.44% | 14.4 | 14.4 times the allowed bad ratio |
| 100% | 1,000 | Entire counted population is bad |

A burn rate of 14.4 does not mean 14.4% of requests failed. Under a 99.9% target, it corresponds to 1.44% bad. Nor does it mean exactly 14.4% of the period budget has been spent.

### Current Burn Rate and Remaining Budget Answer Two Different Questions

- Burn rate asks: how many times higher than the allowed rate is the bad level in the recent window?
- Remaining budget asks: across the full SLO window under review, how much of the budget has been consumed?

A new incident can create a high burn rate while plenty of budget remains. After mitigation, recent burn rate can drop low while remaining budget stays negative because the past incident has not aged out of the SLO window.

Datadog error-budget alerts evaluate the percentage of budget consumed; burn-rate alerts evaluate recent relative speed. Both can be used for different decisions. [Error Budget Alerts](https://docs.datadoghq.com/service_level_objectives/error_budget/)

## 2. Two Windows of One Condition Must Combine with AND

Given a threshold R, the conceptual expression is:

```text
Alert when:
    BR(long window) exceeds R
    AND
    BR(short window) exceeds R
```

The long window accumulates enough evidence so a very brief spike does not dominate decisions on its own. The short window verifies whether recent bad behavior remains elevated. When the system recovers, new good data pulls the short window down before old errors leave the long window.

Combining two windows improves alert reset time compared to watching only the long window. Renaming an error-rate alert to burn-rate alert while keeping a single window does not deliver this benefit. [Burn rate is a better error rate](https://www.datadoghq.com/blog/burn-rate-is-better-error-rate/)

Suppose threshold R is 14.4:

| Long Burn Rate | Short Burn Rate | Window-Pair Condition | Possible Meaning |
|---:|---:|---|---|
| 20 | 25 | Alert condition met | Significant degradation still occurring recently |
| 20 | 2 | AND not met | Old errors linger in long window, now subsided |
| 2 | 40 | AND not met | Recent spike lacks sufficient evidence in long window |
| 2 | 2 | AND not met | Both below threshold |

The table describes arithmetic conditions only. Actual notification status is also influenced by data availability, evaluation cadence, and monitor configuration.

Using OR within one pair triggers an alert when either window is high. Brief spikes slip through the short window; ended incidents keep triggering through the long window. That loses both benefits of pairing.

### Evaluation Windows Are Not Fixed Wait Times

"One-hour long window" means computing over the past hour of data, not always waiting a full hour into an incident before evaluating. The more severe the incident, the sooner it pulls the long window's average ratio past the threshold.

Nor does it mean "the condition must hold continuously for one hour." Requiring a threshold to hold continuously for a duration differs from comparing ratios across two windows. Google SRE analyzes how multiple windows combine to detect ongoing budget consumption rather than merely adding delay to an alert. [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)

## 3. Multiple Window Pairs to Catch Both Fast and Slow Degradation

A pair with a high threshold and short windows detects severe degradation well. However, if bad levels stay just below that high threshold, they can persist long enough to burn significant budget without triggering that pair.

Additional pairs with lower thresholds and longer windows can be designed:

```text
Fast branch   = 1-hour long and 5-minute short both exceed R_fast
Medium branch = 6-hour long and 30-minute short both exceed R_medium
Slow branch   = 24-hour long and 2-hour short both exceed R_slow

Respond if fast branch OR medium branch OR slow branch meets its condition.
```

**AND sits inside each pair; OR sits between branches that need independent detection.** Do not require all three branches to fire together, as the slow branch would delay response to a severe newly started incident.

```mermaid
flowchart LR
    A[BR 1h high] --> C[AND fast branch]
    B[BR 5m high] --> C
    D[BR 6h high] --> F[AND medium branch]
    E[BR 30m high] --> F
    G[BR 24h high] --> I[AND slow branch]
    H[BR 2h high] --> I
    C --> J[At least one branch met]
    F --> J
    I --> J
    J --> K[Route by required response level]
```

Google SRE presents using multiple burn rates and pairing long/short windows to balance detection speed, precision, and alert reset time. A short window equal to 1/12 of the long window is a starting point, not a rigid law for every service. [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)

### Choosing Thresholds from the Theoretical Budget Share to Detect

Let W be the SLO target window length, L the alert's long window, and R the burn-rate threshold. A helpful design relationship is:

```text
F_theoretical = R × L / W
R = F_theoretical × W / L
```

F is the budget fraction in decimal: 2% corresponds to 0.02. L and W must use the same unit. For a 30-day target window, W equals 720 hours:

| Illustrative Branch | Long Window | Short Window | Theoretical Budget Share to Detect | Derived Burn Rate |
|---|---|---|---:|---:|
| Fast | 1 hour | 5 minutes | 2% | `0.02 × 720 / 1 = 14.4` |
| Medium | 6 hours | 30 minutes | 5% | `0.05 × 720 / 6 = 6` |
| Slow | 24 hours | 2 hours | 10% | `0.10 × 720 / 24 = 3` |

These 30-day pairs also appear in Datadog's burn-rate configuration examples. [Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/)

The table explains what thresholds mean. It does not by itself decide which branch pages on-call versus creating business-hours follow-up work. That decision also depends on user consequences, remediation time, and team response capacity.

### Changing the Target Window Requires Recalculating Thresholds

If you still want to detect 2% of theoretical budget in one hour while switching from a 30-day SLO to a 7-day SLO:

```text
R = 0.02 × (7 × 24) / 1 = 3.36
```

Keeping the 14.4 threshold on a 7-day SLO corresponds to:

```text
F_theoretical = 14.4 × 1 / 168 ≈ 8.57%
```

Therefore, copying a threshold set verbatim from another target window changes the budget share the team intends to detect. Also check SLOs with multiple targets: which 7-, 30-, or 90-day target the alert relies on must be clear in configuration and description.

### Checking Whether Thresholds Are Achievable

Because the bad ratio cannot exceed 100%, the highest possible burn rate by calculation is:

```text
BR_max = 1 / (1 - S)
```

| SLO Target | Maximum Burn Rate by Calculation |
|---|---:|
| 99.9% | 1,000 |
| 99% | 100 |
| 95% | 20 |
| 90% | 10 |

With a 90% target, a threshold of 14.4 is unreachable even if every outcome is bad. Thresholds sensible for a high-target service become impossible conditions on another service. A 100% target is likewise incompatible with burn-rate math because the denominator is zero; Datadog requires targets below 100% to benefit from error budgets and SLO alerts. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/)

## 4. Full Two-Window Calculation Example

Suppose a production API availability SLO has a 99.9% target over 30 days. Bad events are requests failing the SLI contract; total requests cover the exact eligible population, same environment and service.

Data at one evaluation point:

| Scope | Total Requests | Bad Requests | Bad Ratio | Burn Rate |
|---|---:|---:|---:|---:|
| Past 1 hour | 100,000 | 2,000 | 2% | 20 |
| Past 5 minutes | 10,000 | 250 | 2.5% | 25 |

Calculate each window separately:

```text
b = 1 - 0.999 = 0.001
BR_1h = (2,000 / 100,000) / 0.001 = 20
BR_5m = (250 / 10,000) / 0.001 = 25

With R = 14.4:
    20 > 14.4 AND 25 > 14.4
    → window pair meets alert condition.
```

The five minutes sit inside the one hour, so do not add 2,000 and 250 to get that hour's error count. The short window's 250 bad requests already belong to the 2,000 bad requests in the long window.

### After Mitigation

At a later evaluation, suppose the long window still has burn rate 18 from lingering older errors. In the past five minutes there are only 10 bad requests out of 10,000:

```text
BR_5m = (10 / 10,000) / 0.001 = 1

18 > 14.4 but 1 does not exceed 14.4
→ fast branch's AND condition is no longer met.
```

The fast branch can clear its condition before all old errors leave the past hour. This is not proof that the budget has recovered. Also check other branches and other user-journey metrics, especially if only a partial root cause was addressed.

### Detection Time Is a Function of the Data

To see why a one-hour window does not mean waiting one hour, consider a simple model: steady traffic, completely good data before the incident, and 20% bad requests once the incident starts. Over the first d minutes, the one-hour window's bad ratio is roughly:

```text
e_1h ≈ 0.20 × d / 60
```

A 14.4 threshold on a 99.9% target corresponds to 1.44% bad. Set both sides equal:

```text
0.20 × d / 60 = 0.0144
→ d = 4.32 minutes
```

In this model, the long window can cross the threshold after roughly four minutes and nineteen seconds; the short window must also satisfy its condition before the branch triggers. This is an estimate under the stated assumptions, not a Datadog notification SLA. Telemetry lag, evaluation intervals, actual traffic volume, and routing time all affect when responders receive the alert.

## 5. Theoretical Budget Consumption Differs from Actual Consumed Share

For a time-based SLO, one hour always occupies a fixed share of a full time window. For an event-based SLO, a peak hour can contain far more requests than a nighttime hour. Thus, `R × L / W` does not automatically tell you how much of the event budget was actually spent. Datadog states clearly that this conversion relies on extrapolating the long window's traffic. [Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/)

Direct calculation reveals the difference. Suppose the 30-day SLO window has 10,000,000 requests and a 99.9% target:

```text
Allowed bad requests on current set:
    10,000,000 × 0.001 = 10,000
```

If the past hour had 100,000 requests and 2,000 bad requests as in the example above:

```text
Share of current set's budget contributed by this hour's errors:
    2,000 / 10,000 = 20%

Theoretical share by time length:
    20 × 1 / 720 ≈ 2.78%
```

The two values differ because this hour held 1% of the full window's requests, whereas one hour is only about 0.139% of 30 days. When population and rules match, the event calculation can be written:

```text
F_actual_of_L = errors_in_L / ((1 - S) × total_requests_in_W)
              = BR(L) × total_requests_in_L / total_requests_in_W
```

Window W is the current window, not a forecast of total future traffic. As the rolling window shifts, this denominator can change as well.

Therefore, notifications should say "high burn rate over one hour and five minutes", whereas claiming "used 2% of monthly budget" requires an actual budget calculation to back it up. Likewise, W/BR is the theoretical time to consume one full budget at an assumed constant speed; it is not automatically an exact countdown for remaining budget right now.

## 6. Configuring Window Pairs in Datadog

SLO alerts are created from **Monitors → New Monitor → SLO**, or from an SLO's alert setup flow. Select the right SLO before setting conditions. This alert type supports metric-based SLOs, Time Slice SLOs, and monitor-based SLOs built from eligible Metric Monitor types. Do not assume an SLO backed by Synthetics or Service Checks automatically supports burn-rate alerts simply because it reports uptime. [SLO Alerts](https://docs.datadoghq.com/monitors/types/slo/)

A configuration sequence for the 30-day example:

1. Identify the production SLO and 30-day target to protect. Check the SLI numerator/denominator before tuning alert thresholds.
2. Select **Burn Rate** in alert conditions.
3. Configure the fast branch with threshold 14.4 and a one-hour long window; check the short window computed by the UI.
4. Choose the response level, investigation info, and owner appropriate for this branch.
5. Add monitors for the six-hour and 24-hour branches if protection against those degradation patterns is needed.
6. Name and tag them to distinguish branches while linking back to the same SLO.

Per current documentation, native burn-rate alerts support long windows from 1 to 48 hours. The UI sets the short window to 1/12 of the long window; the short window can be customized via API or Terraform, and must be shorter than the long window. [Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/)

Check the 48-hour limit when adapting designs from external methodology docs. For instance, a three-day long window in an SRE strategy cannot be copied directly as `long_window("3d")` in this native alert. To observe longer degradations, design within supported capabilities or use supplementary signals rather than assuming every reference window pair is valid Datadog syntax.

### Queries Expressing Both Windows

SLO burn-rate alert query syntax includes the SLO ID, target window, long window, short window, and threshold. The examples below use `<SLO_ID>` as a placeholder; replace it with a real SLO ID and choose an existing target in that SLO. [Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/)

Fast branch:

```text
burn_rate("<SLO_ID>").over("30d").long_window("1h").short_window("5m") > 14.4
```

Medium branch:

```text
burn_rate("<SLO_ID>").over("30d").long_window("6h").short_window("30m") > 6
```

Slow branch:

```text
burn_rate("<SLO_ID>").over("30d").long_window("24h").short_window("120m") > 3
```

Each line describes a separate monitor in this design. One query already contains the long/short pair; you do not split it into two single-window monitors and manually AND them together to get basic native burn-rate alert behavior. Nor should you combine the three lines into an arbitrary OR string assuming that forms a valid native query.

Illustrative queries use `>` as in documentation examples. When checking points exactly equal to the threshold, verify the operator and unrounded values in the live config rather than inferring status from a rounded display number.

### Distinguishing SLO Scope from Alert Organization Labels

In this design, all three monitors evaluate the overall scope of one SLO. Tags `service`, `env`, `team`, and `alert_branch` on the monitor help with search, ownership, and routing; they do not alter the referenced SLO's data filters.

To protect a specific region, select the right SLO scope or group supported by the alerting feature. Overall burn rate can be dominated by a high-traffic region. Do not assume all regions are healthy merely because overall is low; maintain dashboards showing key groups and identify which groups need dedicated protection.

## 7. Tuning Windows Based on Operational Behavior

Lengthening the short window dampens recent fluctuations, yet also keeps bad data affecting status longer after mitigation. Shortening the short window reflects new changes faster, yet a window with few events can become overly sensitive to single errors.

Do not adjust a parameter without knowing what problem you are solving:

| Symptom | What to Check First | Design Evaluation Direction |
|---|---|---|
| Fast branch fires on a brief error burst that already ended | Are both windows still breaching, is data arriving late? | Review short window, ingestion lag, and incident evidence |
| Prolonged degradation with no alert | Was burn rate staying below configured thresholds? | Add a lower-threshold/longer-window branch if impact warrants action |
| Alert recovers slowly | Does the short window still hold many bad events? | Review short window length and how the SLO source records recovery |
| Alerts too frequently under low traffic | How many events fall in each window? | Reassess SLI unit, target, and response level |
| All branches trigger simultaneously | Did the incident satisfy all three pairs? | Check routing and notification context grouping |

The fast branch is not automatically highest priority in every product. A wrong-content bug can be critical even on few requests; a slow branch on a vital journey may need immediate action. Burn rate ties bad behavior to the SLO target; severity and actions still require context.

### Multiple Branches Can Detect the Same Incident

If burn rate stays at 30 long enough across all example windows, all three branches can meet their conditions. When each monitor has separate recipients, one incident can generate multiple notifications.

Include the same SLO identifier and service in messages so responders recognize these as views of the same subject. Specify which branch pages on-call and which files follow-up tasks; if the incident management tool supports alert grouping, configure and test that grouping behavior. Do not assume every integration auto-merges into a single incident solely because they share an SLO ID.

## 8. Low Traffic, Missing Data, and SLO Units

### One Error Can Create a Very High Burn Rate

With a 99.9% target, suppose a window has only 50 requests and one bad request:

```text
e = 1/50 = 2%
BR = 0.02/0.001 = 20
```

The number 20 is exact by definition, yet must be read alongside 50 requests and one error. Adding a short window does not eliminate small-sample issues; it may contain even fewer events.

Design directions to consider include picking an SLI that reflects user outcomes, revisiting the target, adding synthetic checks, and choosing matching response levels. If adding a minimum sample size condition via another mechanism, evaluate which valid errors get ignored below the sample threshold. Do not slap on an arbitrary count gate and assume every low-traffic incident can be ignored.

With zero requests, 0/0 is not proof of success. Distinguish an expected idle service from a broken ingress path or stopped telemetry. External probes or heartbeats can supply supplementary evidence, but need their own measurement contract and owner.

### Data Loss Can Make Signals Look Better Than Reality

How an SLO handles missing data directly impacts input burn rates. Metric-based SLOs skip missing data in calculations per product rules; monitor-based depends on the source monitor; Time Slice counts missing data as uptime. [SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/)

With Time Slice, missing stretches still render gray on the timeline even while counted as uptime. [Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/)

Therefore, a burn rate dropping when an Agent or metric emitter disconnects does not prove the service recovered. Monitor telemetry lag, expected reporting source counts, and unusual denominator drops. When investigating, check both pipeline health and user outcomes.

### With Time Slice, Time Resolution Still Matters

If an SLO classifies by slice, the bad portion comes from intervals evaluated as failing. One failed request does not automatically equal one downtime unit; one bad five-minute slice does not prove every request in those five minutes failed.

Thus, two SLOs with identical burn-rate thresholds yet different SLI types can fire at different times. Know whether the source SLO's bad behavior is requests, attempts, or time. Do not infer the unit from an "availability" label while ignoring the actual SLI definition.

## 9. Notifications Must Clarify Both Windows and Required Actions

A message saying "SLO is red" is insufficient to understand current status. For burn-rate alerts, minimum information should include:

- SLO name, environment, evaluated scope, and target in use.
- Burn-rate threshold, long window, and short window.
- Observed burn rate in both windows.
- Dashboard showing traffic, bad portion, affected groups, and telemetry health.
- Runbook, owner, and how to verify recovery.

Datadog supports the template variables `{{long_window_burn_rate}}` and `{{short_window_burn_rate}}` for burn-rate alerts, and `{{timeframe}}` for the SLO window. [SLO Alerts](https://docs.datadoghq.com/monitors/types/slo/)

Illustrative message template—replace URLs and ownership info with the organization's real values:

```text
Checkout production — fast burn branch

Target window: {{timeframe}}
Condition: 1h and 5m burn rates both exceed 14.4.
Long-window burn rate: {{long_window_burn_rate}}
Short-window burn rate: {{short_window_burn_rate}}

Check immediately:
1. Did traffic or bad event counts spike or drop unusually?
2. Which group is affected, and is the telemetry path intact?
3. Were there deployments or config changes near the start time?

Dashboard: <DASHBOARD_URL>
Runbook: <RUNBOOK_URL>
Owner: <CHECKOUT_OWNING_TEAM>
```

Do not word that template as "used 2% of budget" solely from the 14.4 threshold and one-hour window. Separate the theoretical design meaning from the actual budget displayed on the SLO.

### Investigation Sequence When Receiving an Alert

**Verify target and data.** Open the exact SLO, target window, and monitor branch. Check both burn rates, denominators, bad counts, and latest metric timestamps. A single snapshot number is not enough to conclude root cause.

**Determine impact.** Break down by region, API route, version, or journey using available data. Separate real user errors from artifacts caused by tag changes, lost emitters, or instrumentation changes.

**Follow causal evidence.** From the affected time and group, inspect corresponding error logs and slow traces. Check changes across relevant dependencies and deployments. An SLO detecting impact does not by itself point to which database, network, or code is at fault.

**Apply appropriate mitigation.** Pick actions per the runbook and the team's actual operational permissions. Record action timestamps to compare against shifts in both windows.

**Confirm recovery with evidence.** Inspect user signals and ingestion data, then watch the short window drop and remaining branches clear. Keep full-period budget evaluation separate from an alert branch no longer meeting its trigger condition.

## 10. Reconciling Behavior Before Using for Paging

Use the scenarios below to walk the team through how a fast branch behaves with a 99.9% target, R = 14.4, one-hour long window, and five-minute short window. All numbers are illustrative, and each window uses its own eligible total requests.

| Scenario | 1h Data: bad/total | 1h BR | 5m Data: bad/total | 5m BR | Fast Branch AND Result |
|---|---:|---:|---:|---:|---|
| Operating below allowance | 50/100,000 | 0.5 | 2/10,000 | 0.2 | Not met |
| Recent spike, insufficient in long window | 200/100,000 | 2 | 100/5,000 | 20 | Not met |
| Ongoing degradation | 2,000/100,000 | 20 | 250/10,000 | 25 | Met |
| Many old errors, now subsided | 1,800/100,000 | 18 | 10/10,000 | 1 | Not met |
| One error on very low traffic | 1/50 | 20 | 1/5 | 200 | Met |

The last row prompts the team to discuss whether the objective and response fit. It is not an arithmetic error to be "fixed" by lowering displayed values. Both windows genuinely crossed the threshold on the chosen population.

Beyond condition checks, observe several behaviors during real rollout:

- Is a sufficiently large new incident detected within acceptable latency?
- Once errors stop, how long does the fast branch stay triggered due to short-window data?
- Is sustained degradation below the fast threshold caught by medium or slow branches?
- Is lost telemetry caught by supplementary signals, or mistaken for recovery?
- When multiple branches trigger together, do notifications reach the right people without fragmented context?

These are questions about measurement and response. Seeing data in a preview or receiving one test message in a channel does not prove the entire SLO logic, windows, and handling process are sound.

## 11. Document the Contract so Others Can Maintain It

For the illustrative monitor set, a design description could read:

```yaml
slo: checkout_availability_prod
sli_unit: eligible_request
slo_target_percent: 99.9
slo_target_window: 30d
scope: overall_of_same_slo
branches:
  fast:
    long_window: 1h
    short_window: 5m
    burn_rate_threshold: 14.4
    response: urgent_handling_if_impact_ongoing
  medium:
    long_window: 6h
    short_window: 30m
    burn_rate_threshold: 6
    response: assess_impact_and_prioritize_fix
  slow:
    long_window: 24h
    short_window: 120m
    burn_rate_threshold: 3
    response: create_tracking_work_per_team_policy
within_branch_logic: long_AND_short
across_branches: each_branch_can_detect_independently
owner: checkout_team
```

This block is a design document, not an API payload or directly applicable Datadog config file. Response levels must be agreed upon with on-call responders before real use.

When changing targets, bad-event definitions, tag scopes, or SLO types, review alert thresholds and message meanings. Changing the target changes the burn-rate normalization factor; changing the denominator changes the protected population. Record dates and reasons for changes so historical comparisons do not mistake measurement changes for service quality changes.

Someone taking over needs to find the right SLO, understand each pair's AND logic, know which branch demands which action, and have a path from alert to investigation data. A threshold has operational value only when the team can explain why it fires, what evidence proves impact is ongoing, and what action restores the user experience.
