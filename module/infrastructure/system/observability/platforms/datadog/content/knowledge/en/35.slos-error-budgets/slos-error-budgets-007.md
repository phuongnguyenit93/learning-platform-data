# Calculating Error Budgets and Burn Rate

An SLO still meeting its objective can nevertheless be threatened by errors spiking over the past few minutes. Conversely, a window with little remaining error budget is not necessarily experiencing a new incident. You must read both cumulative errors and recent error speed to choose the right response.

This lesson belongs to the **SLOs and Error Budgets** chapter, guiding how to calculate error budgets, consumed/remaining portions, and burn rates in Datadog. The numbers, targets, queries, and scenarios below are constructed for lab use. This content does not itself execute queries/APIs, create SLO monitors, alter policies, or send real notifications.

## 1. Lock in Target, Unit, and Window Before Calculating

Let the target as a fraction be `p`, with `0 < p < 1`. The allowed failure fraction under the target is:

```text
e = 1 - p
```

Example:

| Target | p | e | Corresponding Bad Ratio |
|---|---:|---:|---:|
| 99% | 0.99 | 0.01 | 1% |
| 99.9% | 0.999 | 0.001 | 0.1% |
| 99.95% | 0.9995 | 0.0005 | 0.05% |

`e` is an allowed ratio, not yet a request count or minute count. To know the budget quantity, identify the SLI unit and population within window W.

| Measurement Model | Total Could Be | Bad Could Be |
|---|---|---|
| Event-based | Valid requests/transactions/jobs | Events failing the good condition |
| Time-based | Counted minutes or time slices | Portions of time/slices classified as bad |

Do not convert an event budget into a fixed number of minutes without an appropriate traffic model. An error during peak hours can affect far more requests than the same duration during low traffic.

Datadog defines error budget from the complement of the target and displays status/budget by target and timeframe; see [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#key-terminology). When reading dashboards, always state which SLO, group, and window are under inspection.

## 2. Calculating Event-Based Budgets

In a set of eligible events over window W:

```text
N = total events.
G = good events.
B = bad events = N - G, if good/bad partition the population.
SLI = G / N, when N > 0.

E = e × N                 : allowed bad count for this set.
H = E - B                 : remaining headroom in event units.
Consumed = B / E          : fraction of budget used.
Remaining = (E - B) / E   : fraction of budget remaining.
```

Multiply Consumed/Remaining by 100 to express percentages. Self-constructed example for a 99.9% target:

| Quantity | Value |
|---|---:|
| Total N | 2,000,000 |
| Bad B | 1,600 |
| Good G | 1,998,400 |
| SLI | 99.92% |
| Budget E = 0.001 × N | 2,000 |
| Headroom H | 400 events |
| Consumed | 80% budget |
| Remaining | 20% budget |

99.92% is the good fraction across all events. 20% is the remaining error budget relative to allowed bad events. The two percentages use different denominators.

If the metric comes from a sampled source or rate conversion, understand what the count represents and its limits. Naming a variable "request" does not guarantee all user requests were observed.

A key condition is that G and B share the same population, scope, and timestamping. If numerator and denominator diverge in service/environment, the budget math still yields a number, yet no longer matches the objective to protect.

## 3. Calculating Time-Based Budgets

For time models, use consistent units instead of event counts. Lab example assuming all 30 days are eligible to count, with no missing data or exclusions:

```text
W = 30 × 24 × 60 = 43,200 minutes.
Target = 99.95% → e = 0.0005.
Budget E = 43,200 × 0.0005 = 21.6 bad minutes.

If 12 bad minutes have occurred:
Consumed = 12 / 21.6 × 100% ≈ 55.56%.
Remaining = (21.6 - 12) / 21.6 × 100% ≈ 44.44%.
```

This is a manual calculation model under the stated assumptions, not a claim that Datadog always measures to arbitrary fractions of a minute. SLO type, resolution, groups, missing data, and corrections can all alter how counted time is determined.

For event-based SLOs, the same 99.95% target does not mean 21.6 bad minutes are always allowed. For example, a service processing most requests in one specific hour can spend most of its event budget in a single bad minute during that hour.

When handing off results, write "bad events", "bad minutes", or the exact defined unit. Reusing the word "error" for both requests and minutes leads to invalid conversions.

## 4. Consumed and Remaining Can Exceed Familiar Bounds

Using a 99.9% target and one million eligible events, the budget is 1,000 bad events. Then:

| Bad Events | SLI | Consumed | Remaining |
|---:|---:|---:|---:|
| 0 | 100% | 0% | 100% |
| 500 | 99.95% | 50% | 50% |
| 1,000 | 99.9% | 100% | 0% |
| 1,500 | 99.85% | 150% | -50% |
| 2,000 | 99.8% | 200% | -100% |

150% consumed does not mean 150% of requests failed. It means bad volume equals 1.5 times the allowed budget for that set and target. Negative remaining describes the overrun; do not clamp it to 0 and lose information.

From percentage SLI `s` and percentage target `t`:

```text
Remaining (%) = 100 × (s - t) / (100 - t).
Consumed (%) = 100 × (100 - s) / (100 - t).
```

Verify Datadog's remaining formula at [Service Level Objectives — Configuration](https://docs.datadoghq.com/service_level_objectives/#configuration).

Calculating manually from rounded UI numbers can diverge slightly from unrounded counts/values. An SLI displayed very close to target does not tell you exactly how much budget remains; inspect appropriate precision and source values.

A 100% target sets `e = 0`, leaving no non-zero budget denominator for these formulas. Datadog requires targets below 100% to leverage error budgets and budget alerts properly; do not treat the burn rate of a 100% target as a finite number.

## 5. Burn Rate Is a Ratio, Not Percentage Consumed

Pick a recent window w with valid total and bad counts. Let:

```text
q_w = B_w / N_w           : observed error ratio in w.
r_w = q_w / e             : burn rate of w.
```

`r_w` is dimensionless. It compares the current bad ratio against the allowed bad ratio under the target. This normalized definition is presented in [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/).

Self-constructed example, 99.9% target giving `e = 0.001`; in one hour with 20,000 eligible requests and 300 bad:

```text
q_1h = 300 / 20,000 = 0.015 = 1.5%.
r_1h = 0.015 / 0.001 = 15.
```

A burn rate of 15 means that hour's error ratio is 15 times the allowed ratio. It does not mean 15% of the budget was used, nor 15 failed requests per second.

You can simultaneously have 20% remaining over 30 days and a burn rate of 15 over one hour. One quantity looks at cumulative consumption across the SLO window; the other looks at relative speed in a recent window.

If computing burn rate over the entire set W at the same snapshot:

```text
r_W = (B_W / N_W) / e = B_W / E_W.
```

It equals consumed expressed as a fraction for that exact set W. For example, 80% consumed gives `r_W = 0.8`, while `r_1h` could be 15. Label the window on every burn rate number so these two values are never confused.

## 6. Reading Burn Rate in the Target's Context

With a 99.9% target, self-constructed error ratios mean:

| Error Ratio q in Measured Window | Burn Rate r | Interpretation |
|---:|---:|---|
| 0% | 0 | No bad events in observed set |
| 0.05% | 0.5 | Error ratio is half the allowed rate |
| 0.1% | 1 | Error ratio equals the allowed rate per target |
| 0.5% | 5 | Error ratio is 5× the allowed rate |
| 1% | 10 | Error ratio is 10× the allowed rate |

`r < 1` does not mean an incident is unimportant, and `r = 0` does not guarantee zero future errors. It only describes the dataset, scope, and time measured.

The same 0.5% error ratio yields different results by target:

| Target | e | r when q = 0.5% |
|---|---:|---:|
| 99% | 0.01 | 0.5 |
| 99.5% | 0.005 | 1 |
| 99.9% | 0.001 | 5 |

Therefore, do not compare raw burn rates across different SLOs to infer directly which service has more failed requests or larger impact. You need the target, volume, population, and criticality of the affected journey.

## 7. Checking Feasible Burn Rate Bounds

If bad is a valid subset of total, the error ratio cannot exceed 1. From `r = q/e` it follows:

```text
r_max = 1 / e = 1 / (1 - p).
```

Manual calculation examples:

| Target | Maximum Burn Rate When All Events Are Bad |
|---|---:|
| 90% | 10 |
| 99% | 100 |
| 99.9% | 1,000 |
| 99.95% | 2,000 |

A threshold of 14.4 is impossible for a 90% target because it exceeds the bound of 10. Datadog blocks thresholds exceeding the maximum allowed by the target; see [Burn Rate Alerts — Maximum burn rate values](https://docs.datadoghq.com/service_level_objectives/burn_rate/#maximum-burn-rate-values).

This also shows you cannot copy a threshold set from one SLO to another without checking the target. When configuring, verify the operator, boundary value, and saved query; calculating r_max establishes the valid domain of burn rates.

If manual calculations yield q greater than 1, the issue lies in semantics/counts/scope or data, not that the service had over 100% failed requests in the same population. Investigate before feeding that value into budgets or alerts.

## 8. Estimating Time to Exhaustion and Its Assumptions

A common relationship used to gauge severity is:

```text
Time to consume one full standard budget ≈ W / r.
```

In an idealized model, W = 30 days and steady r = 10 yield 3 days. This target-normalized rate model is explained in [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/).

It is not by itself an exact countdown timer for the remaining budget. In a cumulative model on a fixed budget amount, if only fraction f remains and the normalized rate holds steady, one can estimate:

```text
Estimated time remaining ≈ f × W / r.
```

For instance, f = 0.2, W = 30 days, r = 10 gives `0.2 × 30 / 10 = 0.6 days`, or 14.4 hours. Use such numbers only alongside the model's assumptions.

Factors making reality diverge from the forecast include:

- Future traffic differing from the volume used to normalize speed.
- Older events, including bad events, aging out of the rolling window.
- Errors getting mitigated or changing intensity soon.
- Scope, groups, contract, or corrections changing.
- Recent data missing or arriving late.

For metric-based SLOs, both the denominator and allowed bad count shift with event counts. For rolling SLOs, both incoming and outgoing window elements affect results. Therefore, never announce "definitely exhausted in 14.4 hours" solely from remaining percentage and one burn rate value.

If the budget is already negative, do not interpret that formula as negative time until a future event. The set has already exceeded target; assess current errors and how the window recovers.

## 9. From Burn Rate to a Window's Budget Share

To choose thresholds, a theoretical consumption model is commonly used:

```text
c_theory = r × w / W
r = c_theory × W / w
```

Where c is the budget fraction; w and W must share the same unit. Manual example: W = 30 days = 720 hours, w = 1 hour, c = 0.02:

```text
r = 0.02 × 720 / 1 = 14.4.
```

That explains the idea of "2% of theoretical budget in one hour." Datadog emphasizes that for metric-based SLOs this extrapolates recent window volume across the full period; varying traffic means actual consumption need not match the theoretical figure. See [Burn Rate Alerts — Theoretical error budget consumption](https://docs.datadoghq.com/service_level_objectives/burn_rate/#approach-2-theoretical-error-budget-consumption).

You can derive the exact event-count relationship at the same snapshot, provided w lies inside W and the contract is consistent:

```text
C_w = B_w / (e × N_W)
    = r_w × N_w / N_W.
```

`C_w` is the contribution of bad events in w relative to the full-W budget under review. It is not automatically the delta in consumed percentage from an earlier time, because the denominator and expiring events may have shifted.

Keep r = 14.4 while varying traffic share in self-constructed examples:

| Traffic Share N_w / N_W | Event-Based C_w |
|---:|---:|
| 1/720 | 2% budget |
| 0.1% | 1.44% budget |
| 1% | 14.4% budget |

The same one-hour span and same burn rate can correspond to vastly different budget shares when that hour carries different traffic proportions. Time proportions match event counts only when volume share matches time share in the model.

Do not add the consumption of a 5-minute window and a one-hour window when they overlap as if they were two independent amounts. Bad events in the 5 minutes are already counted in the one-hour total.

## 10. Changing Denominators Change Headroom

Reusing the lab snapshot with N = 2,000,000, B = 1,600, 99.9% target. Budget E = 2,000 and headroom H = 400 events.

To see denominator impact, compare this set against a larger set by adding 10,000 events—100 of them bad—without dropping old events in this self-constructed math:

```text
New N = 2,010,000.
New B = 1,700.
New E = 0.001 × 2,010,000 = 2,010.
New H = 2,010 - 1,700 = 310.
New Consumed = 1,700 / 2,010 × 100% ≈ 84.58%.
New Remaining ≈ 15.42%.
```

Headroom drops by 90, not 100, because the added events also raise E by 10. This compares two count sets; it is not a prediction that every rolling window evolves identically.

Another rolling example using a 99% target:

| Snapshot | Total | Bad | Budget | Remaining |
|---|---:|---:|---:|---:|
| Initial | 1,000 | 10 | 10 | 0% |
| After 100 old events with 5 bad leave, 100 new good events enter | 1,000 | 5 | 10 | 50% |

Remaining budget rises because window composition changed. You cannot look only at a rising budget line and conclude the error source was fixed or on-call resolved it.

If using fixed calendar periods in separate reports, specify which model applies and how actual/estimated totals are determined. Do not mix calendar-period counters with current rolling-window remaining without explanation.

## 11. Long Window and Short Window Answer Two Questions

A long window shows whether errors are significant enough over a longer span; a short window checks whether recent error levels remain elevated. Multiwindow models typically combine two conditions with AND, as discussed in [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/).

Lab example using a 1-hour long window, 5-minute short window, and condition greater than 14.4:

```text
r_1h > 14.4 AND r_5m > 14.4.
```

| r_1h | r_5m | Two Conditions in Above Model |
|---:|---:|---|
| 16 | 18 | Both true |
| 16 | 2 | Long still high, short already low; AND is false |
| 2 | 18 | Recent spike not yet breaching long; AND is false |
| 0 | 0 | Neither exceeded on valid data considered |

This illustrates logic with meaningful numbers, not how every monitor type handles empty queries. When a window lacks sufficient data, inspect the monitor's actual status/behavior rather than substituting r = 0.

A one-hour long window does not mean every minute in that hour must exceed the threshold, or that you must wait a full hour from when errors start. It is the calculation window for the observed ratio. Detection time depends on error severity, traffic, data, and evaluation cadence.

Adding conditions or windows is a trade-off: it can reduce flapping alerts, yet can miss brief events or delay detection. Evaluate against actionable cases, not just parameters that minimize alert counts.

## 12. Reading Two SLO Alert Types in Datadog

Datadog distinguishes error budget alerts based on consumed budget from burn-rate alerts based on recent speed. Supported SLO types have specific conditions, including metric-based, time slice, and monitor-based SLOs built from eligible Metric Monitor types; see [SLO Alerts](https://docs.datadoghq.com/monitors/types/slo/).

Illustrative query examples, unexecuted:

```text
error_budget("SLO_ID_LAB").over("30d") > 75
```

This checks **budget consumed**, not remaining. 75% consumed corresponds to 25% remaining in the same calculation, not 75% failed requests. See [Error Budget Alerts](https://docs.datadoghq.com/service_level_objectives/error_budget/).

Burn rate example:

```text
burn_rate("SLO_ID_LAB").over("30d").long_window("1h").short_window("5m") > 14.4
```

Verify syntax at [Burn Rate Alerts — API and Terraform](https://docs.datadoghq.com/service_level_objectives/burn_rate/#api-and-terraform). `SLO_ID_LAB` is a placeholder to replace with a real ID; `.over("30d")` selects the SLO timeframe/target, distinct from the 1h and 5m observation windows.

A query alone is not a complete monitor configuration. Select a valid SLO, threshold, message body, and recipients per environment. Do not send test notifications just to check manual arithmetic.

For groups, do not infer alert capabilities merely because a group row renders. Current documentation allows metric-based burn-rate alerts per group or overall, whereas metric-based SLO error budget alerts evaluate overall; check the exact alert type in use.

An SLO can still pass over 30 days while a burn-rate alert fires because recent errors jumped. Conversely, consumed can remain high from an old incident while recent burn rate is low. The two alert types provide complementary information, not two names for the same condition.

## 13. Reading Charts with the Right Measure and Time

A "burn rate" chart on a dashboard does not necessarily use the same observation span as a burn-rate monitor. Likewise, an SLO status timeseries point is not automatically the 30-day rolling SLI under all configurations.

Datadog's SLO data source states timeseries points follow the widget's rollup, not the SLO's rolling period by default. Inspect the measure, target/timeframe, and group displayed; see [Graph historical SLO data on Dashboards](https://docs.datadoghq.com/dashboards/guide/slo_data_source/).

Before comparing two figures, check:

| Component | Question |
|---|---|
| SLO/target | Same ID and target under review? |
| SLO window | Reading 7d, 30d, or another timeframe? |
| Burn observation span | One chart bucket, one hour, 5 minutes, or full range? |
| Group/filter | Whole service or a specific group/request path? |
| Measure | SLI, remaining budget, consumed, or burn rate? |
| Correction | Do the results apply the same corrections? |
| Data cutoff | Late-arriving data, refresh timing, or rounding differences? |

If a chart shows r = 20 in a recent bucket while overall SLO has r_W = 0.6, both can be right for two different windows. Do not rush to edit formulas just because numbers are unequal.

For quick reader clarity, label plainly: "Remaining — 99.9% target, 30d" and "Burn rate — observed 1h." Labels do not alter query settings, yet cut unit confusion during incidents.

A useful dashboard pairs counts/coverage with authorized metrics, logs, and traces investigation links. Do not show only budget/burn numbers without service, environment, and timestamp context.

## 14. Low Traffic Causes Burn Rate to Jump per Event

With a 99.9% target, one bad event means something very different depending on the window's denominator. Self-constructed example:

| Total N_w | Bad B_w | Error Ratio | Burn Rate |
|---:|---:|---:|---:|
| 1 | 1 | 100% | 1,000 |
| 10 | 1 | 10% | 100 |
| 10,000 | 1 | 0.01% | 0.1 |

All calculations are exact on the counted set. A high burn rate caused by few requests does not make that case a false positive. If that single request was a critical transaction, its failure may still require action.

On the other hand, a ratio from one or a few requests fluctuates wildly and may not represent the whole service going forward. Present sample size, request type, and response goals rather than ranking severity solely by r.

Options like lengthening windows or adding volume conditions carry trade-offs. Longer windows stabilize signals yet delay detection; volume gates can silence genuine alerts on low-traffic paths. If used, document the limited objective scope and audit important excluded cases.

When `N_w = 0`, `B_w/N_w` is undefined. Do not set r = 0 just to show green. Distinguish confirmed zero traffic, missing telemetry, and misfiltered queries; then check actual monitor/SLO behavior in the environment in use.

## 15. Data Coverage Is a Prerequisite for Every Calculation

Budget and burn rate use counts or durations observed by the system. If data is missing in a biased way, division remains arithmetically valid yet wrong about the experience being measured.

Self-constructed example: in a window with 10,000 real requests, 200 are bad. If only 20 bad reach the metric source while all good arrive:

```text
Under hypothetical true set:
Bad ratio = 200 / 10,000 = 2%.
With 99.9% target → burn rate = 20.

Under incomplete observed set:
Good = 9,800; Bad = 20; Total = 9,820.
Bad ratio ≈ 0.2037%.
Observed burn rate ≈ 2.037.
```

Collection loss made burn look mild. Raising thresholds cannot fix missing data.

Verify at minimum:

- Good, bad, and total belong to the same service/environment/population.
- Metric type, units, and count summation fit the contract.
- Sampling, duplicates, and error paths such as timeouts are explicitly handled.
- Groups/tags do not unintentionally drop a source from the denominator.
- Freshness and late-arriving data are accounted for in evaluation context.
- Intervals lacking sufficient observation are surfaced in reports.

SLO status corrections can also alter the counted set. For metric-based SLOs, good/bad events inside a correction interval are excluded per product mechanics; see [SLO status corrections](https://docs.datadoghq.com/service_level_objectives/#slo-status-corrections). When comparing budgets before/after or across charts, note active corrections.

Do not use corrections to hide incidents outside agreed conventions or treat improved budget figures as proof the error source is gone. A measurement change and a reliability improvement are two distinct changes requiring corresponding evidence.

## 16. Using Budget and Burn Rate to Pick What to Investigate

Together these two quantities provide direction, though actions still depend on impact, coverage, and team processes. The table below offers lab analysis prompts, not automatic Datadog policies:

| Remaining Budget | Recent Burn | Priority Question |
|---|---|---|
| High | High | Is a new incident accelerating rapidly even though the long window still passes? |
| Low or negative | Low | Has current impact subsided or is data missing; should we watch recovery and address the older root cause? |
| Low or negative | High | Is bad behavior continuing; who owns response and what is the evidence of impact? |
| High | Low | Do numbers have solid coverage and does the objective still fit? |

"High", "low", and "little" must be defined relative to target, window, criticality, and team response SLAs. Do not assume a single lab threshold set is standard for all production services.

Notifications should tell responders which SLO, which population, which target/timeframe, and over which window burn was measured. If 20% budget remains while r_1h = 15, state both units clearly; avoid vague wording like "SLO 15% failing."

From there, open dashboards/logs/traces to verify endpoints, regions, or related system changes. Budget ratios do not identify root cause on their own; many different failures can raise bad events.

An error budget is a reliability tool, not telemetry ingestion spend and not a license to break customer experiences. Rollout policies, prioritization, or work freezes must be agreed upon by the team in business context, not deduced from one formula.

Once a situation is acknowledged, keep monitoring data and error reduction. Closing a page/incident or monitor recovery has its own semantics; do not call that "budget recovered" if window measurements remain negative or shift merely because old events aged out.

## 17. Misconceptions to Avoid When Reporting

| Misleading Statement | More Accurate Reading |
|---|---|
| "99.9% target so e = 0.1" | As a fraction e = 0.001; 0.1% is percentage form |
| "80% consumed means 80% of requests failed" | Denominator is allowed budget, not total requests |
| "Burn rate 10 means 10% of budget used" | r is error ratio / allowed error ratio in the measured window |
| "Negative remaining means invalid data" | It can reflect bad volume exceeding the budget |
| "r < 1 refunds old bad events" | A low recent rate does not erase history; window/total still govern the result |
| "W/r is guaranteed remaining time" | Assumes full budget, steady traffic/rate, and fixed window mechanics |
| "14.4 over one hour always equals 2% of real budget" | For metric-based SLOs, event share determines actual contribution |
| "No requests means r = 0" | Zero denominator must be separated from valid data with zero bad |
| "SLO still passes so burn-rate alerts aren't needed" | Recent errors can spike fast before breaching the full-window target |
| "Burn-rate ALERT must wait a full long window from error start" | Long window is a calculation span, not a fixed wait timer |
| "Two windows breaching means adding two budgets" | They can overlap on the same bad events |
| "Rising budget chart proves a bug is fixed" | May stem from traffic, expiring events, filters, or corrections |

In divisions, keep fractional vs. percentage forms consistent. For example, `1% / 0.1% = 10` is valid, as is `0.01 / 0.001 = 10`; dividing `1 / 0.001` mixes two different representations.

## 18. Practice Exercise: Calculating Budget and Two Burn Windows

Use solely the following self-constructed data:

```text
SLO target: 99.9%.
SLO window W: 30 days.
Total across W: 1,000,000 eligible requests.
Bad across W: 600.

Long window wL: 1 hour, inside W.
Total long: 10,000; Bad long: 200.

Short window wS: 5 minutes, inside long.
Total short: 2,000; Bad short: 60.
```

### Calculate Full-Window Results

```text
e = 1 - 0.999 = 0.001.
E_W = 0.001 × 1,000,000 = 1,000 bad events.
SLI_W = (1,000,000 - 600) / 1,000,000 × 100% = 99.94%.
Consumed_W = 600 / 1,000 × 100% = 60%.
Remaining_W = 40%.
r_W = (600 / 1,000,000) / 0.001 = 0.6.
```

### Calculate Recent Burn

```text
q_L = 200 / 10,000 = 0.02 → r_L = 20.
q_S = 60 / 2,000 = 0.03 → r_S = 30.
```

If the lab model uses `r_L > 14.4 AND r_S > 14.4`, both conditions hold. Full-W SLI passing at 99.94% does not contradict high burn signals in recent data.

### Compare Theoretical Consumption with Event Contribution

```text
By theoretical model's time proportion:
c_theory = 20 × 1 / 720 ≈ 0.02778 = 2.78% budget.

Long-window bad contribution by snapshot counts:
C_L = 200 / 1,000 = 20% budget.
Or C_L = 20 × (10,000 / 1,000,000) = 0.2 = 20%.
```

The difference comes from traffic share: the recent hour holds 1% of the window's requests, larger than the 1/720 time share. Both calculations have their place, yet only the count-based calculation answers how much the 200 bad events contributed to the budget under review.

Do not add the short window's 60 bad events onto the long window's 200 bad events: short sits inside long per the problem statement. Adding them double-counts those events.

### Vary Conditions to Test Understanding

- If short has valid traffic but zero bad events, recalculate r_S and the AND condition.
- If short has no data at all for unknown reasons, state what cannot be computed rather than setting r_S = 0.
- If old bad events leave W, describe why remaining can change even while r_L/r_S stay unchanged.
- If the target changes to 99%, recalculate e, r_L/r_S, and the r_max bound; do not keep the old interpretation.

Exercise outputs are the numerical table and unit/window explanations, plus assumptions required for forecasts. No real alerts or incidents are needed to verify these calculations.

## 19. Budget and Burn Rate Handoff Template

You can use this template when coordinating with operations:

```text
SLO ID / service / environment / group / owner:
SLI type and unit: events, minutes, or corresponding definition:
Target p; allowed error ratio e:
SLO window W and snapshot timestamp/timezone:
Total/good/bad in W; contract and coverage:
SLI; budget E; headroom H:
Consumed (%) and remaining (%):
Long/short windows and eligible counts/time per window:
Error ratio q and burn rate r per window:
Threshold/operator and alert logic if any:
Theoretical consumption vs. actual contribution by counts:
Traffic/window assumptions if estimating time to exhaustion:
Relevant filters, groups, corrections, or contract changes:
Impact evidence and authorized investigation links:
Action/assignee; unverified portions:
```

Do not put tokens or sensitive telemetry into documentation just to prove calculations. Keep counts, definitions, and references sufficient for recipients to reproduce understanding under proper permissions.

Error budgets describe failures relative to an objective over a set/window, while burn rate describes recent failure rates relative to the allowed rate. Reading them alongside units, volume, and coverage lets Datadog support proactive response to reliability degradation without turning an extrapolation into a guaranteed forecast.
