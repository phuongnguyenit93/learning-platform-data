# Evaluating Alerts Using Known Incident Data

An alert can pass syntax checks, evaluate cleanly in Prometheus, and deliver notifications, yet still fail in real operations. It might miss an incident that actually happened, fire only after users have suffered prolonged impact, or page repeatedly during normal operations. Evaluating alerts against known incident data catches these flaws before deploying rules to production or after tuning thresholds.

With `DEVOPS_ALERTING_STRATEGY`, the goal is determining whether an alert detects the right issue, at the right time, reaches the right team, and leads to useful action. Known incident data provides evidence of past service degradations; normal operating data measures noise levels. Both must be combined, preserving exact timestamps and context, and evaluated at the incident level rather than merely counting threshold crossings.

## 1. Why Evaluate Against Historical Incidents?

Testing with a handful of synthetic metric series is great for checking syntax, `pending`/`firing` states, labels, and `for` durations. However, synthetic data is usually simpler than reality. It rarely captures:

- Traffic surges by hour, day, or campaign.
- Symptoms appearing before, during, or after an incident is formally declared.
- Multiple services degrading together from a shared dependency.
- Missing metrics, slow scrapes, shifting cardinality, or incomplete telemetry.
- Brief outages, prolonged outages, or faults impacting only one region or user cohort.
- Legitimate deployments, maintenance, and batch jobs producing anomaly-like signals.
- Alerts that detect accurately yet flood pages or reach the wrong team.

Incident history shows which situations the system encountered and when operators confirmed them. Replaying those scenarios answers:

1. Does the rule detect the incidents it was designed to catch?
2. Does the alert fire early enough for on-call engineers to mitigate impact?
3. Do firings unattached to incidents actually require action?
4. Does a single incident generate excessive alerts or duplicate notifications?
5. Does the alert carry enough context to identify owner, scope, and runbook?

Historical evaluation does not guarantee a rule will catch every future incident. It shows how the rule behaves on observed scenarios given current data quality and incident labels. Results should be combined with synthetic testing, staging, and post-deployment monitoring.

## 2. Building a Reliable Incident Dataset

### Gathering Data Sources

Relevant sources may include:

- Incident records in an incident management system: incident ID, severity, service owner, status, and timeline.
- Postmortems or incident reviews: symptoms, root cause, impact, detection time, and mitigation time.
- Alert history from Prometheus, Alertmanager, or paging platforms: alertname, labels, state, firing/resolved timestamps, and receivers.
- Historical metrics from Prometheus, remote write, or time-series stores: error rate, latency, traffic, saturation, queue age, and related signals.
- Logs, traces, deployment events, config changes, and maintenance events: evidence establishing what occurred.
- On-call schedules and acknowledgement logs: who acknowledged, time to acknowledge, and escalations.

Never assume a single source holds the complete truth. Tickets may be opened long after user impact began; alerts may resolve before user errors stop; postmortems may cite estimated times. Retain the source and confidence level for every timestamp.

### Describing an Incident with Distinct Milestones

An incident record should distinguish at least the following timestamps:

| Field | Meaning |
| --- | --- |
| `impact_start_at` | Confirmed or estimated start of user or SLO impact |
| `first_symptom_at` | Timestamp of the first evidenced technical symptom |
| `detected_at` | When humans or systems first detected the incident in practice |
| `declared_at` | When the incident was declared in the management tool |
| `mitigated_at` | When mitigation substantially reduced impact |
| `resolved_at` | When impact ended per agreed criteria |

Do not use `declared_at` as the incident start time if the incident was opened after users were already affected. When measuring detection latency, the appropriate anchor is usually `impact_start_at` or `first_symptom_at`, depending on SLI goals and evidence quality. Document which anchor is chosen to avoid inconsistent rule comparisons.

Example minimal record:

```yaml
incident_id: INC-2026-041
service: checkout
environment: production
region: ap-southeast-1
severity: SEV2
impact_start_at: "2026-04-18T09:12:00Z"
first_symptom_at: "2026-04-18T09:10:30Z"
detected_at: "2026-04-18T09:16:00Z"
declared_at: "2026-04-18T09:20:00Z"
mitigated_at: "2026-04-18T09:38:00Z"
resolved_at: "2026-04-18T09:51:00Z"
symptoms:
  - elevated_5xx
  - payment_timeout
root_cause: database_connection_exhaustion
evidence_confidence: confirmed
```

This is illustrative data, not a real incident. Timestamps use UTC and ISO 8601 to prevent timezone ambiguity. If a timestamp is only an estimate, store a range or an `estimated` flag; do not fabricate precision by inventing an exact second.

### Labeling Confidence Levels

Not every incident has a complete timeline. Classify them as:

- **Confirmed:** timestamps and symptoms backed by verified metrics, logs, traces, or postmortems.
- **Probable:** indirect evidence exists, though some milestones remain uncertain.
- **Unknown / incomplete:** missing data or conflicting sources.

Use the `confirmed` set for primary metrics. You can run sensitivity checks including `probable` to see how results shift. Never automatically treat a record with missing timestamps as negative; it might be a missed incident inside the incident tracker.

## 3. Normalizing Data Before Replay

Before comparing alerts to incidents, normalize:

- **Time:** convert to UTC, recording timestamp source and precision.
- **Service:** map old names, new names, and service aliases to a unified identifier.
- **Environment:** separate production, staging, development, and test environments.
- **Region/cluster:** use identical region, cluster, and dependency codes across incidents, metrics, and alerts.
- **Severity:** record initial severity and any updates, not just the final value.
- **Symptoms:** use a consistent taxonomy such as elevated error rate, latency, saturation, queue backlog, or dependency unavailable.
- **Root cause:** separate root cause from symptoms. An alert can detect a symptom even without identifying the root cause.

For example, the incident lists `checkout-api`, metrics use `service="checkout"`, and alerts use `app="payments-gateway"`. Maintain a reviewed mapping table before computing coverage. Do not match by fuzzy string similarity or free-text guesses without explicit documented rules.

### Defining Matching Scope

An alert counts as associated with an incident when defined conditions match together, such as:

1. Same service or within a documented dependency relationship.
2. Same environment and region, unless the incident is multi-region.
3. `alertname` or symptom belongs to a category capable of detecting that problem.
4. Firing time falls inside the incident window, or within an accepted early-warning window.
5. Severity and route match the intended action tier.

Do not match every alert occurring on the same day to an incident. An overly wide window artificially inflates precision by attributing any random page to an ongoing outage. An overly narrow window misses valid early warnings or declaration delays. Document matching criteria and run sensitivity checks over a few reasonable windows.

## 4. Creating Incident and Non-Incident Time Windows

To measure both detection capability and noise, include two window types:

- **Positive windows:** intervals containing confirmed incidents, including pre-impact intervals if evaluating early warnings, the impact interval, and recovery.
- **Negative/control windows:** normal operating intervals or legitimate non-incident events, such as scheduled traffic peaks, batch runs, successful deployments, and planned maintenance.

Select control windows carefully. Picking only quiet days makes any rule look accurate yet fail during peak hours. Choose windows comparable in service, traffic, time of day, and activity type. Some windows may not be fully audited; mark them `unreviewed` rather than assuming they are definite negatives.

### Sampling Control Windows

Candidates include:

- Days before and after incidents confirmed to have normal service operation.
- Incident-free peak hours.
- Legitimate batch runs or campaigns.
- Deployments with metric fluctuations but zero user impact.
- Maintenance windows with alerts silenced per policy.

For each control window, record the selection reason and confirming evidence. When sampling randomly from full history, preserve representative ratios of normal vs. incident time; if the dataset is too large, stratify by service, region, traffic, and time-of-day brackets.

## 5. Replaying Alerts Against Historical Data

Replay exists at multiple levels. Choose the level suited to your question.

### Level 1: Testing Rules with Controlled Data Series

`promtool test rules` tests alert rules with sample series at fixed timestamps. It works well for verifying:

- PromQL expressions return expected values in defined cases.
- `for` transitions alerts from pending to firing at expected times.
- Labels and annotations render properly.
- Short spikes do not fire before meeting the hold duration.
- Recovery or cleared conditions resolve alerts as designed.

Example rule file:

```yaml
groups:
  - name: checkout-alerts
    interval: 1m
    rules:
      - alert: CheckoutHighErrorRatio
        expr: checkout_error_ratio > 0.05
        for: 2m
        labels:
          service: checkout
          severity: page
        annotations:
          summary: "Checkout error ratio is high"
```

Example test:

```yaml
rule_files:
  - checkout-alerts.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'checkout_error_ratio{region="ap-southeast-1"}'
        values: '0 0.08 0.08 0.08 0'
    alert_rule_test:
      - eval_time: 3m
        alertname: CheckoutHighErrorRatio
        exp_alerts:
          - exp_labels:
              region: ap-southeast-1
              service: checkout
              severity: page
            exp_annotations:
              summary: "Checkout error ratio is high"
```

The sample values and `eval_time` here illustrate a condition held for two minutes under a one-minute evaluation interval. Run `promtool test rules` with the matching Prometheus version, check actual results, and adjust test timestamps if version semantics or rule group configs differ. Rule unit tests do not recreate full production history.

### Level 2: Evaluating Expressions Against Historical Metric Stores

If historical metrics retain sufficient resolution, you can evaluate expressions across past timestamps. `query_range` is useful for inspecting expression values across a specified `start`, `end`, and `step`, revealing intervals exceeding thresholds to compare against incident windows.

However, a raw range query usually does not reproduce full alert state. Evaluating `for` requires simulating continuous pending state across evaluation ticks, along with reset behavior when series disappear or labels change. Do not conclude an alert would have fired identically in Prometheus just by inspecting points where the query returned true.

### Level 3: Replaying in an Isolated Prometheus Instance

For production-like fidelity, ingest historical metric data into an isolated test Prometheus using matching:

- Prometheus version and PromQL semantics.
- Scrape/evaluation intervals or equivalent evaluation cadence.
- Version-matched rule files, recording rules, labels, and external labels.
- `for`, `keep_firing_for`, and dependent rules.
- Sufficient data lead-in before and during the incident for query windows to work accurately.

Never point a test replay at production Alertmanager or paging receivers. Use an isolated Alertmanager and test receivers to check grouping, inhibition, routing, and notifications. Tag replay data with test labels so it cannot be mistaken for production alerts.

### Level 4: Replaying the Delivery Path to Recipients

After confirming the rule fires, verify separately:

1. Prometheus sends alerts to the intended Alertmanager endpoint.
2. Alertmanager picks the right route and receiver.
3. Grouping/dedup/inhibition produce expected notifications.
4. Notification templates carry service, severity, symptom, and runbook info.
5. Test receiver captures the notification.
6. Paging system records acknowledgements or escalations as configured.

Replaying historical metrics does not prove notifications were delivered or received. These are two separate test layers whose outcomes must be combined for end-to-end assessment.

## 6. Determining Whether an Alert Accurately Detected an Incident

Before computing precision or recall, define the unit of evaluation. For alerting systems, track both levels:

- **Alert-instance level:** an alert identity firing over an interval. This level helps validate rules and labels.
- **Incident level:** an outage detected by at least one relevant, actionable alert. This level reflects operational value.

One incident can spawn dozens of alert instances across pods or dependencies. Counting only alert instances lets one huge outage skew all results and create an illusion of high recall. Always report incident-level metrics alongside alert and notification counts.

### Outcome Matrix

At the incident level, define:

| Outcome | Definition |
| --- | --- |
| True positive (TP) | Known incident with at least one relevant alert, right owner/severity, firing before detection deadline |
| False negative (FN) | Qualifying incident with no suitable alert before deadline |
| False positive (FP) | Actionable page matching no incident or accepted valid event |
| True negative (TN) | Audited control window generating no unnecessary page |

For continuous monitoring systems, TN is hard to define because non-incident intervals are unbounded. Do not fabricate specificity numbers by counting every normal minute as a true negative. Instead, report false-positive pages per service-day, non-actionable pages per shift, or the percentage of control windows without pages.

A warning not meant to wake responders is not automatically a false positive. If a warning is designed to open a ticket or track trends and actually proves useful, evaluate it against its own purpose. Do not lump warnings, tickets, and pages into one bucket.

## 7. Key Evaluation Metrics

### Precision and Recall

Using the same evaluation unit and matching rules:

\[
Precision = \frac{TP}{TP + FP}
\]

Precision shows what share of alerts deemed actionable correspond to real incidents or confirmed conditions.

\[
Recall = \frac{TP}{TP + FN}
\]

Recall shows what share of qualifying incidents were alerted on time.

For example, suppose there are 20 confirmed incidents. The rule catches 17 on time and misses 3, giving 85% recall. Over the same period, the rule fires 22 pages: 17 tied to incidents and 5 non-actionable, giving roughly 77.3% precision if mapped one-to-one with incidents. If one incident creates multiple pages, deduplicate per incident before calculating incident-level precision and report page burden separately.

### F1 and Operational Cost

F1 is the harmonic mean of precision and recall:

\[
F1 = 2 \times \frac{Precision \times Recall}{Precision + Recall}
\]

F1 helps compare configurations, though it obscures incident severity and the human cost of waking responders. A rule missing SEV1s while catching every SEV4 can still score high overall recall. Report broken down by severity, service, and symptom; weigh impact when picking thresholds while keeping raw counts visible.

### Detection Latency

For timely detected incidents:

\[
Detection\ latency = T_{first\ actionable\ alert} - T_{impact\ start}
\]

If an early warning arrives before impact begins, latency can be negative; report lead time separately and count it as early detection only when the alert clearly relates to the incident rather than a coincidence. Track median, p90/p95, and distribution by severity. Averages can hide a few very late detections.

### Additional Metrics

| Metric | Interpretation | Why Needed |
| --- | --- | --- |
| Page burden | Pages per service-day or shift | Measures responder load |
| Duplicate page rate | Repeat pages per incident adding no new info/action | Measures grouping and dedup quality |
| Actionability rate | Share of pages leading to appropriate investigation or action | Evaluates practical utility |
| Incident coverage by severity | Share of incidents detected, split by severity | Prevents hiding missed severe outages inside totals |
| Detection latency p50/p95 | Percentiles from impact start to actionable alert | Verifies timeliness targets |
| Alert-to-incident ratio | Alert instances or pages per incident | Spots alert storms and poor grouping configs |
| Route correctness | Share of alerts reaching the right owner/receiver | Checks post-detection actionability |
| SLO detection coverage | Share of SLO breaches alerted within detection budget | Links alert quality to service commitments |

## 8. Distinguishing Accurate Detection from Actionable Pages

An alert firing inside an incident window is not necessarily a true positive for paging. For example, a high-CPU alert on a pod might fire during a payment outage without helping the checkout team resolve it. Check:

- Does the alert indicate a symptom or cause tied to the incident?
- Does severity match impact level?
- Does the alert route to the service owner or an actionable team?
- Is there a concrete runbook or investigation step?
- Does the notification arrive before the action deadline?
- Does the alert provide a needed new page or merely repeat facts already inside the same incident?

For warnings or tickets, usefulness criteria differ from pages. A slowly rising backlog alert can make a great ticket before any user is affected. Document the intended action type in rule metadata so it is evaluated against its purpose.

Classify outcomes into:

- **Actionable detection:** accurate, timely, right owner, and actionable.
- **Useful early warning:** alerts before impact, enabling incident prevention or severity reduction.
- **Correct but late:** accurate detection occurring past the deadline or after prolonged user impact.
- **Redundant:** already covered by another page or incident group, adding no new action.
- **False positive:** no incident or accepted condition explains the page.
- **Missed detection:** qualifying incident lacked a suitable alert.

This taxonomy points to the right fix. "Correct but late" may call for shorter `for` or better query windows; "redundant" calls for grouping; "false positive" calls for tuning signals or thresholds; "missed detection" calls for new metrics or rules.

## 9. Avoiding Future Data Leakage

Backtests easily produce artificially good results if they use information known only after an incident occurs. Examples:

- Using the final updated severity set after an incident progressed to decide when an alert should have fired.
- Feeding a `root_cause` label identified during a postmortem as a rule input earlier in time.
- Using future `resolved_at` timestamps or future ticket states as features for past decisions.
- Repeatedly tuning thresholds against the full dataset and reporting scores on that exact same dataset.
- Using metrics repaired, backfilled, or downsampled post-incident without preserving the version available at runtime.

The rule is that every evaluation step may use only information observable at that timestamp. `impact_start_at` and `resolved_at` serve as ground truth for post-replay scoring, never as inputs to alert expressions or predictive features unavailable during live operations.

### Splitting Data Temporally

Do not randomly split individual metric timestamps into train and test. Adjacent metric points are highly correlated; putting half an incident in train and half in test leaks samples from the same outage.

Split by time or by incident family:

1. **Development:** use older incidents to build rules and verify logic.
2. **Validation:** use a subsequent period to tune thresholds, `for`, query windows, and routes.
3. **Holdout/test:** reserve newer incidents or unseen cause families unused during tuning; open only after freezing configuration.

When incident counts are small, use rolling-origin evaluation: build/tune on the past, evaluate on the next period, then advance the cutoff step by step. Keep incidents sharing a root cause or rollout in the same fold if strongly correlated.

Never pick a rule merely because it maximizes F1 on holdout. Changing a rule after inspecting holdout results turns that set into validation; a fresh unseen period is then required for independent evaluation.

## 10. Handling Edge Cases in Incident Data

### Overlapping Incidents

Two incidents can overlap on the same service. One page may relate to both or just one. Do not force one-to-one matching when evidence indicates a shared dependency. Record many-to-many links or parent/child incidents to avoid double counting. Report independent incidents separately from child incidents caused by a single root outage.

### Incidents Without Historical Alerts

This might be a true false negative, or it might reflect expired alert retention, incomplete receiver logs, or alerts dispatched via another tool. Verify data sources before concluding. If indeterminable, mark `unscorable` rather than definitively counting it as an FN.

### Silenced or Inhibited Alerts

A rule may fire while notifications are withheld by silences, inhibitions, or routing policies. Distinguish:

- Rule failed to detect: no firing alert instance.
- Alert inhibited: target fired, but inhibition suppressed notification.
- Alert silenced: matched an active silence.
- Alert unrouted: no matching receiver or broken route config.
- Notification failed: receiver/provider failed to accept delivery.

For detection evaluation, a firing alert can count as detection. For end-to-end operational evaluation, verify whether notifications reached the right person. Do not lump these distinct failures into one generic false negative because each requires a different fix.

### Missing or Downsampled Data

If historical metrics lack samples, have scrape gaps, or retain only downsampled points, replay may fail to reproduce `rate()`, histogram quantiles, or short windows. Record data coverage and resolution. Do not silently interpolate gaps and treat the output as ground truth.

### Incidents Detected by Humans or Vendors

Some incidents surface via vendor tickets, user reports, or manual checks. They still fall within alerting scope if metrics can observe the symptoms. However, if relevant telemetry is absent, document the observability gap instead of blaming rule thresholds.

## 11. Example Analysis of a Rule's Results

Suppose a team tests `CheckoutHighErrorRatio` across 12 confirmed incidents and 30 days of control windows. Results:

| Outcome | Count |
| --- | ---: |
| Incidents detected on time | 10 |
| Incidents without timely suitable page | 2 |
| Pages tied to incidents with right owner | 10 |
| Pages with no incident or valid action | 4 |
| Repeat pages for the same incident adding no new info | 6 |
| Median detection latency | 1 min 40 sec |
| p95 detection latency | 4 min 20 sec |

Incident-level recall is \(10/12 = 83.3\%\). After collapsing six repeat notifications into their originating groups, there are 14 independent page groups: 10 tied to incidents and 4 false, yielding group-level precision of \(10/14 = 71.4\%\). The six repeat notifications must still be reported in page burden and duplicate rate; they are not six new incidents, nor should they be erased from actual notification statistics.

These numbers point to two distinct actions: investigate the two missed incidents for missing metrics or expressions, and tune grouping/dedup to eliminate the six duplicate pages. Classify the four false pages by context: legitimate traffic peaks, test faults, or overly sensitive thresholds. Do not immediately raise `for` if poor grouping caused the extra noise.

If the two missed incidents were both SEV1, prioritize fixing high-severity recall before optimizing total page count. If p95 detection latency exceeds the detection budget, inspect scrape/evaluation intervals, query windows, `for`, and receiver latency step by step.

## 12. Repeatable Backtesting Workflow

An evaluation workflow can be standardized as follows:

```mermaid
flowchart TD
    A[Select rule and config version] --> B[Collect incident and control windows]
    B --> C[Normalize timeline, service, region, and symptom]
    C --> D[Verify historical metric coverage and quality]
    D --> E[Replay Prometheus rule over time]
    E --> F[Match alerts to incidents by defined criteria]
    F --> G[Evaluate notifications, routing, and owner]
    G --> H[Compute precision, recall, latency, and page burden]
    H --> I[Analyze FP/FN and check for data leakage]
    I --> J[Tune rule on validation]
    J --> K[Evaluate holdout and staging]
```

Step-by-step details:

1. **Freeze rule version:** save PromQL, labels, annotations, `for`, evaluation interval, recording rules, and Prometheus version.
2. **Select incident cohort:** pick incidents by service, severity, symptom, and timeframes with sufficient data.
3. **Select control cohort:** include confirmed normal, peak, batch, deployment, and maintenance intervals.
4. **Verify coverage:** confirm required metrics exist, note scrape gaps, and verify retention covers query windows.
5. **Replay:** run rules in isolation with matching semantics and evaluation cadence.
6. **Build alert event ledger:** record alert identity, labels, first pending, firing, resolved, and notification status.
7. **Match to incidents:** apply published service/region/symptom/time-window rules.
8. **Evaluate routing:** verify receivers, severity, ownership, silences, inhibitions, and acknowledgements.
9. **Compute metrics:** report incident-level and alert/page-level separately.
10. **Analyze discrepancies:** inspect every FP, FN, late detection, and duplicate to pinpoint causes.
11. **Controlled tuning:** modify only on development/validation; reserve holdout for final assessment.
12. **Record results:** store configs, datasets, assumptions, tool versions, metrics, and acceptance decisions.

Every run needs a run ID or evaluation version tag, run timestamp, rule commit, and dataset reference. This allows comparing two versions without guessing which config produced which outcome.

## 13. Taxonomy of False Positives and False Negatives

Do not stop at counting errors. Every case needs a root cause and remediation path:

| Category | Example | Typical Improvement |
| --- | --- | --- |
| False positive from legitimate traffic | Error ratio fluctuates on just a few requests | Add volume floor, synthetic checks, or appropriate sample minimums |
| False positive from short burst | CPU spikes during brief batch without SLO impact | Adjust window, `for`, or downgrade to warning |
| False positive from faulty metric | Counter reset, bad label mapping, or broken exporter | Fix instrumentation, recording rules, and data checks |
| False positive from threshold | Threshold sits below normal variance | Calibrate threshold using SLOs and verified baselines |
| False negative from missing metric | No SLI for a critical user journey | Add instrumentation or synthetic monitoring |
| False negative from query | Aggregation hides a single region or partition | Split by region/partition and check vector matching |
| False negative from overly long `for` | Incident ends or misses deadline before firing | Shorten pending duration or add a fast-burn rule |
| False negative from scrape gap | Metric unsampled during the outage | Add telemetry alerts, improve scraping, check missing data |
| Late detection from query window | Long window delays signal emergence | Choose suitable windows, multi-window, or different SLIs |
| Notification failure | Alert fires yet receiver misses it | Inspect Alertmanager, routes, webhooks, and paging provider |

A firing alert with no matching incident in the dataset may be a false positive, or it may be an unlogged incident. Before concluding, check logs, deployments, user feedback, and related tickets. Likewise, an incident without an alert may stem from missing telemetry or retention limits rather than a bad threshold.

## 14. Comparing Multiple Configurations Without Overfitting

When tuning thresholds, `for`, query windows, or volume floors, compare a small set of well-reasoned configurations:

- Current configuration (baseline).
- More sensitive configuration to see how recall and detection latency improve.
- Less noisy configuration to see how page burden and false positives drop.
- Configuration adding an SLI or synthetic signal if current metrics fall short.

Build a comparison table over the same cohort:

| Version | Incident Recall | Page Precision | p95 Detection Latency | False Pages/Service-Day | SEV1 Missed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 83% | 71% | 4m 20s | 0.13 | 0 |
| More sensitive threshold | 92% | 58% | 2m 50s | 0.31 | 0 |
| Longer `for` | 75% | 82% | 6m 10s | 0.07 | 1 |

Numbers illustrate formatting only. A longer `for` may cut false pages yet miss or delay a severe incident. Never select a configuration on precision or F1 alone. Set guardrails—for example, zero missed SEV1s in holdout, p95 detection latency within budget, and page burden within on-call capacity.

Do not sweep hundreds of thresholds on one small dataset and pick the prettiest result. That overfits known incidents. Prefer a small set of hypothesis-driven configs, reserving final evaluation for a period unused during tuning.

## 15. Combining Rule Evaluation with Alertmanager

Prometheus backtesting shows whether a rule fires, while what responders receive also depends on Alertmanager:

- **Grouping:** are multiple alerts from one incident bundled into appropriate notifications?
- **Deduplication:** is the same alert or group sent redundantly?
- **Inhibition:** are suppressed targets genuinely dependent symptoms, or are independent alerts being hidden?
- **Routing:** do receivers match service owners, teams, and severities?
- **Silences:** were valid silences active during the evaluation window, and did they expire on time?
- **Notification delivery:** did webhooks/providers succeed or return errors?
- **Acknowledgement:** did an on-call responder receive and acknowledge on time?

Produce two separate evaluation results:

1. **Detection quality:** did the rule detect incidents on time?
2. **Operational delivery quality:** did notifications reach the right person and trigger acknowledgement/action?

If a rule fires accurately yet routes wrongly, tweaking Prometheus thresholds fixes nothing. If targets suffer overly broad inhibition, adjust source-target rules and labels. If notification providers fail, check integrations and backup paths.

## 16. Pre-Deployment Verification

Before promoting tuned rules to production, run these checks:

| Item | Check | Pass Criteria |
| --- | --- | --- |
| Rule syntax | `promtool check rules` | Zero syntax or structural errors |
| Rule behavior | `promtool test rules` | Pending/firing/resolved and labels match defined samples |
| Historical replay | Replay incident cohort and control windows | Produces TP/FP/FN and latency metrics with clear coverage |
| Data quality | Check scrape gaps, metric retention, label mapping | No unexplained gaps skewing results |
| Alertmanager config | `amtool check-config` matching version in use | Valid configuration |
| Routing/grouping | Inject sample alerts into isolated Alertmanager | Right receiver, group key, and notification payload |
| Inhibition/silence | Test source-target, label mismatches, and expiry | Only intended alerts are suppressed or silenced |
| Delivery | Use test receiver | Notification reaches target endpoint; errors logged |
| Acknowledgement | Drill unacknowledged and timely acknowledged cases | Escalation follows policy and halts upon acknowledgement |
| Rollback | Restore prior rule version | Can revert to stable config if page burden climbs or detection drops |

Run checks in matching environments and tool versions. Valid syntax does not prove alert logic works; strong backtests do not guarantee receivers work. Keep verification layers independent and synthesize their results.

### Shadow Mode and Canary

Where possible, run new rules in observation mode or route to a test receiver for a period. Compare new alerts against existing rules without allowing both to page on-call for the same action. Once guardrails pass, canary roll out to one service/region or receiver group before expanding.

Monitor:

- New pages by service and severity.
- Incident coverage and detection latency.
- Rate of non-actionable pages.
- Duplicate notifications and group counts.
- Route, receiver, and acknowledgement errors.

Define rollback triggers before canarying: for instance, page burden exceeding caps, false pages rising sharply, or a severe incident missing its detection deadline. Anchor triggers to explicit metrics and a decision maker.

## 17. Reporting Results for Operational Decisions

A backtest report should include:

1. **Scope:** service, environment, region, rule version, and timeframe.
2. **Dataset:** incident count by severity, control windows, sources, and share of records with confirmed timelines.
3. **Assumptions:** incident start anchor, alert-matching window, detection deadline, and overlapping-incident handling.
4. **Coverage:** percentage of metrics with complete data, scrape gaps, and retention limits.
5. **Results:** precision, recall, F1 if helpful, p50/p95 detection latency, page burden, duplicate rate, and route correctness.
6. **Discrepancy list:** specific FPs, FNs, late detections, and notification failures with concrete examples.
7. **Comparison:** baseline vs. new config across identical validation and holdout sets.
8. **Decision:** keep, modify, shadow mode, canary, or reject; include owner and next steps.

Do not report only a single aggregate score. On-call teams must inspect missed incidents and non-actionable pages to weigh risk. Attach reproducible timelines and query snapshots while enforcing proper access controls on logs/traces containing sensitive data.

## 18. End-to-End Example: Evaluating a Payment Error Alert

The Commerce team owns `CheckoutHighErrorRatio` to catch payment errors. They gather 12 confirmed incidents and 30 days of control windows including peak hours and legitimate batch runs. Metrics have a 15-second scrape interval; the rule uses a 5-minute rate window and `for: 2m`.

Workflow:

1. Normalize incidents to `service=checkout`, environment, and region. Confirm `impact_start_at` from transaction metrics and postmortems.
2. Verify metrics have sufficient samples across query windows before, during, and after each incident. Exclude data-gap intervals from primary scoring and report coverage.
3. Replay rules in an isolated Prometheus with identical queries, labels, evaluation intervals, and `for`.
4. Record pending, firing, and resolved timestamps. Match alerts to incidents by service, region, symptom, and deadline.
5. Discover 10/12 incidents were caught on time, while two were missed due to low traffic and an overly high volume floor.
6. Four pages fired in control windows during legitimate batches. Checking batch schedules and metrics showed transient error spikes with zero SLO impact.
7. Six duplicate pages fired during one outage because alert identities differed by pod; grouping by service/region merges them while preserving pod details.
8. Build a candidate rule incorporating synthetic transactions and tuned volume floors; re-evaluate on validation, then test on the untouched holdout set.
9. Test Alertmanager routing to Commerce on-call in staging, verifying acknowledgements and escalation.
10. Run shadow mode, then canary once recall, latency, and page burden satisfy guardrails.

Final reporting must explain how both missed incidents were addressed via new metrics or conditions, how the four false pages were reduced, and how the six repeat notifications were grouped. Reporting only higher precision after grouping leaves the team blind to detection speed; reporting only recall leaves them blind to duplicate page overload.

## 19. Checklist for Evaluating Alerts Against Known Incidents

- [ ] Incident records include `impact_start_at`, `detected_at`, `resolved_at`, service, region, severity, and symptoms.
- [ ] Timelines cite evidence sources and confidence levels; estimated times are marked clearly.
- [ ] Control windows represent peak hours, batches, deployments, and normal operations.
- [ ] Services, environments, regions, and symptoms are normalized using auditable rules.
- [ ] Alert-matching windows and detection deadlines are defined before inspecting results.
- [ ] Metric coverage, scrape gaps, retention, and data resolution are checked.
- [ ] Replay reproduces PromQL, labels, evaluation intervals, `for`, and equivalent recording rules.
- [ ] No future data or postmortem fields leak into past decision inputs.
- [ ] Train/validation/holdout splits follow time or incident families to avoid leakage.
- [ ] Precision, recall, and latency use proper units; incident-level and page-level are reported separately.
- [ ] False positives, false negatives, late detections, duplicates, and unscorable cases are classified.
- [ ] Alertmanager grouping, inhibition, silences, routing, delivery, and acknowledgements are evaluated.
- [ ] Guardrails are set by severity, SLO, p95 detection latency, and page burden.
- [ ] Shadow/canary plans, rollback criteria, owners, and reproducible reports are in place.

Evaluating alerts with known incident data turns operational history into evidence for improving reliability. When incident timelines are normalized, replays preserve rule semantics, control windows are representative, and outcomes are measured at both incident and notification levels, teams know which alerts catch faults accurately, which fire too late, what generates noise, and where telemetry needs reinforcement. That workflow anchors alert changes in evidence and lowers the risk of pushing unverified configurations into on-call rotations.
