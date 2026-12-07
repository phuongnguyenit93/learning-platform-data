# Evaluating False Positives, False Negatives, and Sparse Data

A monitor sending few notifications does not automatically detect well. It might be filtering noise accurately, yet it could equally be missing critical events because thresholds, scope, or data lack coverage to evaluate. Improving Datadog alerts requires looking at false alarms, misses, and data coverage together.

This lesson belongs to the **Advanced Alerting** chapter, guiding how to evaluate false positives/false negatives against operational goals and analyze sparse-data effects. Metrics, scenario labels, figures, and comparison results are all self-constructed for lab purposes. This article does not read real account data, run queries, create/edit monitors, induce failures, or send test notifications.

## 1. Define "Alert-Worthy" Before Counting Right vs. Wrong

An alert can only be called right or wrong against a concrete goal. "CPU above 85%" is a technical condition; "on-call needs to investigate sustained checkout CPU" is an actionable goal requiring scope, timing, and context.

Record at minimum:

```text
Scenario to detect:
Target/service/group:
Impact level or required action:
Timeframe within which detection is needed:
Expected scenarios not requiring the same action:
Evidence source confirming the scenario:
```

If a monitor is designed to warn of risk ahead of impact, an alert firing before user errors occur is not automatically a false positive. If the team has no action for a known valid spike, that alert signals a need to redesign toward the goal, even if the threshold check was technically true.

Separate two evaluation layers:

| Layer | Question |
|---|---|
| Logical configuration accuracy | Do query and status follow the chosen design? |
| Goal usefulness | Does the design catch actionable scenarios with acceptable noise and latency? |

A monitor can be logically spotless yet unhelpful because it watches the wrong target or threshold. Or the design can be sound while ingestion/routing breaks the end-to-end goal.

## 2. TP, FP, FN, and TN Must Share the Same Evaluation Unit

| Reality per independent label | Monitor detected appropriately | Monitor did not detect appropriately |
|---|---|---|
| Actionable scenario occurred | True positive — TP | False negative — FN |
| No actionable scenario occurred | False positive — FP | True negative — TN |

"Appropriately" must be defined: right scope, within allowed detection latency, and right signal type. An alert on a different service does not automatically count as catching the incident under review.

Choose the unit first:

- **Episode/scenario:** one actionable event counted once per grouping convention.
- **Evaluation window:** each fixed time interval and concrete scope counts as one sample.
- **Group:** scenarios tracked by host/region or remediating ownership unit.

Do not mix one incident-level FN against hundreds of per-evaluation TPs from the same incident. When comparing candidates, keep episode-grouping and alert-to-incident matching rules consistent.

One episode can emit multiple group alerts and renotifications. Notification count is a separate operational-load measure, not the count of correctly detected incidents.

## 3. Ground-Truth Labels Must Be Independent of the Monitor

Label sources can be incident timelines, investigation logs, independent symptom checks, business metrics, or verified system changes within authorized scope. Do not use "the monitor fired" as the sole definition of "an actionable event happened."

For each label:

```text
Scenario reference:
Start/end timestamps and time zone:
Related service/group:
Actionable condition and evidence:
Acceptable detection window:
Confidence level:
Related maintenance, mutes, or config edits:
```

Keep an **uncertain** label when evidence is missing. Also distinguish an unconfirmed scenario from a confirmed incident where telemetry was lost.

If an incident is independently confirmed and the monitor missed it due to missing data, that remains an end-to-end monitoring failure within committed scope. You can categorize its cause as "data coverage," yet must not silently drop it from totals just to make recall look high.

If you also evaluate logic strictly over windows with sufficient data, report that subset separately and disclose excluded cases. Readers need to see both logic performance when data exists and system visibility gaps.

Do not copy raw logs or private details into broad reports just to justify labels. Use access-controlled references and concise technical summaries.

## 4. Precision and Recall Capture Two Different Failure Modes

Self-constructed example with 15 actionable scenarios. Candidate A catches 12, misses 3, and produces 8 alert episodes matching no target scenario:

```text
TP = 12
FP = 8
FN = 3

Precision = TP / (TP + FP) = 12 / 20 = 60%
Recall    = TP / (TP + FN) = 12 / 15 = 80%
```

Precision answers: among episodes counted as detections, what share matched target labels? Recall answers: among actionable scenarios, what share was appropriately caught?

When a denominator is 0, mark it undefined under that metric. Zero alerts is not enough to claim 100% precision; zero labeled scenarios is not enough to claim 100% recall.

Neither ratio reveals whether alerts arrived early or late, reached the right owner, or relied on shaky labels. Always pair raw counts, scope, latency, and uncertain cases.

Never chase "lower FP" in isolation. You can drive FP down simply by making a monitor barely fire, sending FN soaring.

## 5. Accuracy Misleads When Incidents Are Rare

Another example uses **10,000 fixed windows**, only 10 of which are labeled actionable. A monitor detecting nothing at all produces:

```text
TP = 0, FP = 0, FN = 10, TN = 9,990
Accuracy = (TP + TN) / 10000 = 99.9%
Recall = 0 / 10 = 0%
```

Accuracy looks impressive while the monitor missed every single incident in the example. This is why you inspect recall, high-impact cases, and coverage instead of picking one headline percentage.

This window example uses a different unit than Section 4's episode example; never add numbers across the two. To use TN or false-positive rate, explicitly define the "non-incident" set and how windows are sampled.

In operations, adding more normal windows shifts accuracy without changing how the monitor detects incidents. Document data selection so large percentages do not mislead readers.

A dataset with only a handful of incidents also cannot promise future performance. Inspect individual cases, confidence, and unseen workloads rather than printing excessive decimal places to feign precision.

## 6. Sparse Data Is Either a Source Trait or an Investigation Target

Datadog provides guidance in [Monitoring Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitoring-sparse-metrics/). Infrequent reporting can make queries/evaluations behave unexpectedly, even when line charts look continuous.

| Sparsity type | Self-constructed example | Meaning to clarify |
|---|---|---|
| Sparse by contract | Job runs every few hours | Absence of points between runs can be normal |
| Sparse from low activity | Endpoint rarely gets requests | Percentiles/ratios rest on few observations |
| Sparse from event-only emission | Metric emits only on errors | Silence alone does not separate zero errors from lost collection |
| Unexpectedly sparse | Gauge meant to emit steadily breaks | Investigate telemetry/source |
| Cross-source time skew | Numerator and denominator arrive at different times | Arithmetic can miss paired data |
| Late/backfilled | Old timestamps arrive afterward | Evaluated window may have lacked points |

Use bar/point views and hover tooltips to check actual cadence per source docs. A straight line connecting two distant points does not prove measurements existed in between.

Do not label sparse data "no incident" immediately. First record expected cadence, timestamps, filters/groups, and what the source genuinely emits during idle periods.

A solid data contract for FP/FN review clearly separates true zero values, absent observations, and data that arrived too late.

## 7. A Skipped Evaluation Is Not a Fresh Negative Measurement

Datadog distinguishes evaluation outcomes from monitor status retained per group. With sparse data, evaluations can skip while prior status stays unchanged under that mechanism. See [Troubleshooting Monitor Alerts](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/).

Accordingly, separate when scoring alert quality:

| Observation | What is known | Conclusion not to invent |
|---|---|---|
| Evaluation had enough data and did not trigger | Query yielded a result per config | Issues outside scope do not exist either |
| Evaluation skipped, prior status OK | No status update from that evaluation | System was freshly measured healthy |
| Evaluation skipped, prior status ALERT | Prior alert state remains held | A fresh threshold breach just happened |
| No notification received | No delivery observed where checked | Query definitely did not detect |
| Group vanished from status | Group no longer retained under current lifecycle | Group recovered via data |

In reports, tally sufficient-data windows, insufficient windows, and labeled episodes separately. If a monitor looks quiet because it skips evaluating many windows, apparent FP drops may merely reflect lost coverage.

Confirmed incidents occurring during skipped stretches still belong in end-to-end scoring. Conditional recall over data-present cases can aid analysis, provided it sits beside un-evaluable rates and total missed incidents.

## 8. Arithmetic on Sparse Sources Can Alter Evaluated Data

A ratio may require two simultaneous sources. If numerator and denominator are not present together, division does not automatically mean what it does when both are complete.

Self-constructed raw observation table prior to query transforms:

| Interval | Errors | Requests | What can be computed directly from seen pairs |
|---|---:|---:|---|
| T1 | 4 | 100 | 4% |
| T2 | No point yet | 100 | Insufficient raw pair to conclude ratio |
| T3 | 4 | No point yet | Insufficient raw pair to conclude ratio |

Actual monitor outcomes also depend on metric types, modifiers, alignment, and evaluation path. Do not take T1 as representative of all three intervals without checking those transformations.

Datadog notes zero/sparse denominators and multiple null buckets can cause skipped evaluations in [Monitor Arithmetic and Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/).

For hypothetical interval-count COUNT metrics, a reference ratio query can follow the `as_count()` path:

```text
sum(last_5m):sum:lab.checkout.errors{env:lab,service:checkout}.as_count() / sum:lab.checkout.requests{env:lab,service:checkout}.as_count() > 0.05
```

`0.05` represents a 5% fraction here. This query is unexecuted; metric contract, matching scope, and idle-reporting behavior must be verified where used.

`as_count()` changes arithmetic and time-aggregation order in monitors; see [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/). Do not add modifiers just to produce numbers before deciding whether whole-window ratios or aggregated per-bucket ratios are the goal.

If real denominators equal 0 or lack valid data, swapping them to 1 invents a different metric. That reduces display gaps yet does not fix coverage or label quality.

## 9. Filling Gaps with Zero or Last Value Shifts Both FP and FN

Datadog provides `fill()` and `default_zero()` with behavior depending on type/query; see [Interpolation](https://docs.datadoghq.com/dashboards/functions/interpolation/). Choosing a fill injects an assumption about unmeasured intervals rather than creating real source evidence.

Self-constructed arithmetic example:

```text
CPU gauge: 80, missing, 80

Average of the two existing measurements:   80
If missing interval is assumed 0:          (80 + 0 + 80)/3 ≈ 53.33
If holding last value 80:                   80
```

If watching high levels around a lab threshold of 70, zero-filling lowers the computed figure and raises miss risk under that goal. If alerting on low values, zeros can trigger unwanted alarms. This arithmetic table illustrates concepts rather than claiming every Datadog query executes these exact three patterns identically.

Holding last value keeps graphs continuous after a source stops. It can fit slow-changing states yet should never be mistaken for fresh source measurements.

For error rates using `as_count()`, `default_zero()` docs advise specifically against adding it as a generic ratio fix. COUNT/RATE queries with matching modifiers also align differently than gauges.

Document before changing:

```text
What does missing data represent and why?
Which metric/query types apply?
Could zero satisfy a bad condition or prematurely resolve one?
How will lost collection paths be caught?
```

Verify missing intervals inside live series, completely empty windows, vanished groups, and never-seen groups. Fixing one single gap does not prove all missing-data modes behave safely.

## 10. Window, Full-Window, and Delay Represent Different Trade-Offs

Windows too short risk missing points or asynchronous numerator/denominator arrivals. Longer windows dampen brief spikes yet can delay detection or dilute short critical outages.

`Require full window` controls data completeness needed for evaluation; on sparse data it can skip evaluations. `Evaluation delay` shifts the window backward to wait for arriving points. Datadog guides these options in [Monitoring Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitoring-sparse-metrics/).

Lab example at 12:00:

| Design | Illustrative timestamps | Consequence to review |
|---|---|---|
| 5-minute window, no delay | 11:55–12:00 | Latest edge may lack complete data |
| 5-minute window, 3-minute delay | 11:52–11:57 | Waits for older data yet reacts slower |
| 10-minute window, no delay | 11:50–12:00 | Larger set yet still touches present edge |

These delay figures merely illustrate time shifts. Base delays on verified source latency rather than picking one global number to quiet monitors.

Not requiring a full window does not mean data is complete; it lets evaluation run on visible data under existing mechanics. If half the sources stop reporting while queries still return values, results may no longer represent expected scope.

To debug timing, record timestamps alongside data-availability times. A backfilled point visible on a chart later does not prove the monitor saw it before an earlier alert cycle.

## 11. Low Traffic Makes Ratios and Percentiles Volatile Without Making Alerts Wrong

One failed request out of one is 100%; one failed request out of 1,000 is 0.1%. The same single error yields vastly different stability and meaning as a ratio.

If an endpoint is rare yet critical, a single failure may require action. Thus, never mark an alert FP merely because the denominator is small. Return to defined goals and impact.

A minimum-volume gate cuts alerts from low-sample windows, yet creates a blind zone under that condition. Note these questions:

- Does the volume condition use the exact same source/scope/group/window as the ratio?
- During low traffic, are there still incidents that must be caught?
- How will blocked true incidents count in end-to-end scoring?
- Is a presence signal or active check more suitable for this scope?

For tail percentiles, a few observations can push `p99` right to an extreme value per calculation rules. Inspect `count` alongside percentiles and historical context; do not expect rare-group `p99` to match the stability of tens of thousands of requests.

When adding supplementary gates, verify supported mechanics and group matching. Never use service-wide volume to validate a per-endpoint percentile holding only a handful of requests.

## 12. Missing-Data Policies Can Mask or Manufacture Signals by Threshold Direction

Where supported by the monitor type, empty queries can evaluate as zero, hold prior status, trigger NO DATA, or resolve OK. Cross-check [Configure Monitors — No data](https://docs.datadoghq.com/monitors/configuration/#no-data) for the active type.

| Behavior | Evaluation risk without context |
|---|---|
| Evaluate as zero | Zeros can erase high-value alerts or create low-value alerts |
| Keep last known status | Old OK does not prove fresh health; old ALERT is not a new breach |
| NO DATA | Demands data-quality triage, not automatically a service outage |
| Show OK/resolve by policy | Status alone does not prove measured signal recovery |

In log monitors, counts and measures carry different defaults; see [Log Monitor — No data and below alerts](https://docs.datadoghq.com/monitors/types/log/#no-data-and-below-alerts). Do not use "zero error logs" as sole proof of error-free requests without verifying log ingestion.

A group never yet seen in queries also differs from a known group going silent. Maintain an expected-entities inventory and onboarding check rather than relying on silence meaning healthy.

When reporting FP/FN, flag cases shaped by missing-data policies. If monitoring failed to observe a confirmed incident, preserve the miss in end-to-end scoring and analyze the telemetry failure separately.

## 13. Compare Options Against the Exact Same Scenario Set

Suppose an independently labeled lab set has 15 actionable incidents. Both candidates share identical scope, episode-grouping rules, and detection-latency limits:

| Result | Option A | Option B |
|---|---:|---:|
| TP | 12 | 11 |
| FP | 8 | 2 |
| FN | 3 | 4 |
| Total alert episodes | 20 | 13 |
| Precision | 12 / 20 = 60% | 11 / 13 ≈ 84.6% |
| Recall | 12 / 15 = 80% | 11 / 15 ≈ 73.3% |

B cuts FP and lifts precision, yet misses one more incident. Fewer notifications alone are not enough to pick B. Check what that extra missed incident was, its impact, whether fewer FPs sped up response, and how TP detection latency shifted.

Break results down by severity, service, or operating hours when data allows. Always retain raw counts; polished percentages over tiny samples fluctuate wildly. If a critical tier holds only one incident, catching or missing it swings recall dramatically; report sample size instead of implying certainty from percentages.

For meaningful comparisons:

1. Lock labels, data scope, and alert-to-incident matching rules.
2. Record exact query, filter, group, threshold, window, delay, and missing-data policy versions per option.
3. Change one explainable hypothesis at a time; if bundling changes, mark them as an unseparated bundle.
4. Validate on a holdout period not used to tune parameters, if suitable data exists.
5. Disclose unreproducible or evidence-lacking periods rather than inventing placeholder outcomes.

Reusing one historical dataset repeatedly to tune thresholds overfits candidates to known cases. It does not prove resilience on future incidents or after architecture, traffic, and metric cadence change.

## 14. Separate Detection Causes from Alert-Delivery Causes

A missed incident must be traced down the signal chain. Calling every miss "threshold too high" leads to tweaking the wrong knob.

| Layer to check | Example hypothesis | Evidence to gather |
|---|---|---|
| Data source | Agent/check stopped or app omitted error path | Source timestamps/status; idle vs. active contract |
| Identity and scope | Wrong `service`, `env`, or grouping excluded entity | Actual tags, filters, and expected entities |
| Measurement and query | Unit, population, aggregation, or denominator mix-up | Inputs, metric types, formula, and window alignment |
| Evaluation condition | Incomplete window, late data, or invalid arithmetic | Evaluation schedule, evaluated span, and gap logs |
| Decision logic | Threshold or volume gate misaligned with goal | Computed values and active monitor version |
| Status and notification | Monitor went ALERT yet responders never got paged | Transitions, downtimes/mutes, routing, and authorized delivery logs |

Define clearly what output is being scored. Evaluating **monitor detection**, a timely ALERT transition can score TP despite broken routing. Evaluating **responder notification**, that same incident is a delivery failure. Report both layers when needed, sharing one incident ID so one incident is not double-counted as multiple FNs in one metric.

Similarly, a monitor detecting right yet repeating notifications does not multiply incident TPs. Renotifications, state flips, and responder hours spent per episode are separate operational-load measures.

Root-cause classification never erases FNs from end-to-end scoring. It directs remediation: fix ingestion, fix tags/queries, adjust evaluation, or fix delivery. Lowering thresholds cannot restore uncollected metrics; raising delays cannot fix a filter dropping production.

## 15. Build a Re-Explainable Evaluation Record

A crisp record lets someone else answer: what goal was evaluated, on which data, under which settings, and why each case received its label.

### Scope and Labels

Record service, environment, grouping, timeframe, and time zone. Define incident start/end marks, acceptable detection deadline, episode grouping, and rules linking multiple monitors to one incident. Mark insufficient-evidence cases distinctly.

Separate deliberately out-of-scope cases from accidentally excluded ones. For instance, an endpoint declared outside lab scope may stay outside the sample; a critical production endpoint mis-tagged remains a gap to surface. Never redefine scope post-hoc just to polish recall.

### Point-in-Time Configuration

Track settings active during the evaluated window. Today's query does not explain monitor states prior to a filter or threshold edit. Rebuilt charts today may also show late-arriving data absent during original evaluations.

Explanatory data needs helpful granularity and timestamps. Long-range charts hide brief gaps. On sparse data, distinguish observed source points from interpolated or query-aligned values.

### Side-by-Side Metrics

- TP/FP/FN counts, precision, and recall in the chosen unit.
- Detection latency for caught cases, with explicit start and alert marks.
- Data coverage, eligible intervals/groups, and un-evaluable intervals.
- If scoring data-sufficient subsets separately, report that denominator and result distinctly.
- Confirmed incidents missing telemetry remain visible in end-to-end scores.
- Notification load and delivery errors when responder receipt is part of the goal.

You can divide valid-data intervals by expected intervals to express one coverage metric. Define "valid" and "expected" per contract; coverage never replaces recall. Do not pool groups with differing cadences or criticality and claim one number guarantees full visibility.

## 16. Example: Investigating a Sparse Ratio Before Touching Thresholds

Suppose lab `checkout` emits request and error counts per interval. A simulated responder spots an independently confirmed incident, yet the error-ratio monitor raised no fresh alert then.

A sound investigation sequence:

1. **Confirm the target case.** Did the incident belong to `env:lab,service:checkout`, exact group, and test timeframe? What evidence confirms failed requests?
2. **Verify the contract.** When zero errors occur, does the source emit `0` or emit nothing? With zero requests, how does the denominator emit? Do both share cadence and population?
3. **Inspect raw points and arrival time.** If request counts arrived late, the ratio query may have lacked required inputs at that evaluation cycle. Later-visible points do not prove the monitor saw them back then.
4. **Inspect settings and evaluation.** Did full-window checks, invalid division, delays, new groups, or missing-data policies intervene?
5. **Pick a small fix hypothesis.** For example, adjust delay if evidence shows steady ingestion lag; or align emission contracts if branches describe mismatched intervals. Then re-score TP, FP, FN, and detection latency together.

This is a hypothetical scenario without pre-judging real causes. If error counts genuinely emit only upon errors, gaps can follow contract. If error counts ought to emit a steady heartbeat yet went silent, the identical gap shape signals lost visibility. Ratio lines alone cannot distinguish those two safely.

Zero-filling every gap makes charts look solid while masking collection failures. Pushing delays too far stabilizes history yet breaks operational reaction deadlines. Test changes across labeled negative, positive, and missing-data cases.

If telemetry continuity requires monitoring, consider a dedicated freshness/heartbeat signal per contract. It answers "is the pipeline alive?" while the ratio monitor tracks request quality. Both complement each other, yet a healthy heartbeat does not prove business requests succeed.

## 17. Lab Exercise with a Hypothetical Scenario Matrix

This exercise works with self-constructed data and timelines without breaking systems or paging anyone. If using real history, stay within read permissions and retain only minimal explanatory evidence.

First choose a concrete goal, e.g.: "detect actionable checkout error episodes within the agreed deadline." Document contracts for request/error counts, ratio units, grouping, and episode conventions. Then complete the matrix:

| Case | Independent reality label to decide | What to observe on the monitor |
|---|---|---|
| High requests, sustained errors | Actionable incident | Alerts in right scope and on time? |
| Known brief spike needing no action | Non-actionable per goal | Causes FP, and how long does episode last? |
| Low traffic yet critical request fails | Potentially real incident per agreed criteria | Does a volume gate suppress it? |
| True zero points with active source | Depends on high/low goal | How are zeros computed under query and threshold? |
| Only one ratio branch missing | Insufficient to assume no incident | Yields result, skips, or holds state? |
| Entire window lacks observations | Needs separate data-quality verdict | Missing-data policy and visibility state |
| Data arrives after evaluation | Incident labeled from independent proof | How did point-in-time outcome differ from rebuilt history? |
| Expected group never observed yet | Onboarding gap to flag | Which source defines expected groups? |
| Known group disappears | Valid shutdown or lost data | Schedule, scope, and silence evidence |
| Scheduled off-hours batch emits data | Do not automatically call source failure | Is expected schedule reflected in scoring? |

For each case, add four columns: confirmed real outcome, observed monitor outcome, TP/FP/FN or unscorable label, and suspected cause to verify. Do not mark every telemetry-missing incident "unscored" if it sat inside goal scope: keep the end-to-end miss and separate the data cause.

Next compare two candidates. Say A is baseline and B adjusts one window or late-data rule. Recompute precision/recall from episode counts, explaining which cases flipped labels and why. If B drops one FP yet also drops one key TP, report both effects explicitly.

The exercise deliverable is a labeled table, reasoning, and an unverified-items list. Never call a candidate "better" simply because graphs look smoother or total notifications fell.

## 18. Interpretations That Often Lead to Bad Decisions

| Claim | More accurate assessment |
|---|---|
| "Nobody reported an outage so FN is zero" | Requires independent verification; unknown incidents differ from verified zero |
| "Monitor is OK so data is healthy" | Separate fresh evaluations from retained/policy-set states |
| "Exclude missing data from all denominators" | Split coverage from conditional evaluation; keep confirmed misses end-to-end |
| "Low-traffic error alerts are always FPs" | Labels depend on actionability, criticality, and actual evidence |
| "Higher precision means better candidate" | Inspect recall, FN severity, detection latency, coverage, and responder load |
| "Longer windows always improve monitors" | Check noise reduction against how short outages get diluted or delayed |
| "Zero-fill only changes chart visuals" | It alters math inputs, ratio meanings, and threshold crossings |
| "One incident, ten renotifies equal ten TPs" | Group episodes by rule; measure alert load separately |
| "Today's history shows points so past evaluation had them" | Account for ingestion lag and config active at that time |

## 19. Results Log and Next-Step Template

Use this short template in evaluation records. Fill in confirmed facts; keep unknowns explicit instead of turning hypotheses into conclusions:

```text
Target to detect and deadline:
Scope, grouping, timeframe, time zone:
Emission contract, zero/missing semantics:
Independent label source and uncertain cases:
Evaluation unit, episode rules, and incident matching:
Option A/B versions, point-in-time active settings:
TP / FP / FN; TN if valid negative units exist:
Precision / recall and counts behind each ratio:
Detection latency; notification load; delivery failures:
Data coverage, skips/gaps, and missing-data behavior:
Data-sufficient subset results, if any, with separate denominator:
End-to-end missed incidents and causal layer to fix:
Initially out-of-scope cases and rationale:
Proposed change, expected effect, and missing evidence:
Re-evaluation plan and rollback criteria:
```

Good decisions connect findings straight to action. If FPs come mostly from confirmed non-actionable spikes, test condition adjustments and check effects on brief real incidents. If FNs stem from silent telemetry, prioritize restoring collection and silence detection. If the monitor detected properly yet responders missed pages, fix delivery and re-measure at that layer.

Evaluation creates value when operators understand accurate alerts, noisy alerts, and unmonitored blind spots alike. Precision/recall, detection latency, and data coverage together guide adjustments aligned with Datadog operational goals.
