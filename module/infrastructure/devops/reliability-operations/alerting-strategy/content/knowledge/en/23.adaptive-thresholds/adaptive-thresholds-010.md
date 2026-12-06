# Identifying When Simple Rules Beat Complex Models

In alert design, a complex model does not automatically produce a better signal. A clear threshold rule can detect incidents faster, remain explainable, and be easier to operate than a machine learning or forecasting model. Conversely, a fixed threshold can create excessive false alarms when load shifts by hour of day, day of week, or season. Choose methods based on service characteristics, observed data, the cost of missed incidents, and the cost of false alarms.

In `DEVOPS_ALERTING_STRATEGY`, the objective is creating actionable alerts grounded in service health, SLOs, and user impact. Thus, the question is not which method is more sophisticated, but which method reliably detects conditions needing action with acceptable latency, noise, and maintenance cost. Simple rules fit when the monitored behavior is well defined, variability is bounded, and thresholds carry clear operational meaning. Increase complexity only when data proves simple rules no longer suffice.

After this lesson, learners will be able to:

- Recognize signal traits suited to fixed thresholds, SLO-based thresholds, or simple baselines.
- Identify when seasonal baselines, forecasts, or anomaly detection models are warranted.
- Weigh false-positive costs, false-negative costs, detection delay, and maintenance overhead.
- Design resilient simple rules with appropriate evaluation windows, persistence, volume guards, and hysteresis.
- Evaluate complex models using live data, shadow mode, and operational criteria.
- Pick the minimum complexity level that still meets incident-detection requirements.

## 1. Start from the Action to Trigger

Before choosing an algorithm, define who the alert helps and what they must do. An alert has value only when its firing condition maps to a concrete action or decision. Examples:

- The on-call team must intervene immediately when a service's error budget burns too fast.
- The platform team must expand capacity when filesystem usage approaches limits before writes fail.
- The application team must investigate when transaction failure rates cross acceptable limits.
- Capacity owners need to review upward load trends for planning, even before paging is necessary.

These goals carry different urgency. A page for an active customer-facing outage prioritizes reliability and low detection delay. A capacity-forecast alert can tolerate higher error because it files a ticket or report for human review. Never apply identical evaluation criteria to all alerts.

Write down four items before selecting a method:

1. **Quantity to monitor:** which metric, SLI, event, or business outcome reflects risk?
2. **Expected action:** page, file a ticket, trigger automated load shedding, or merely graph trends?
3. **Response timeframe:** must it be caught in minutes, within an SLO window, or hours before capacity exhaustion?
4. **Cost of mistakes:** what happens if an incident is missed, and how much on-call time does one false alarm waste?

If these four questions remain unanswered, adding forecasting or anomaly detection usually makes an unclear goal even harder to validate.

## 2. When Simple Rules Are the Better Choice

Fixed thresholds or straightforward logical rules work well when one or more of these hold:

- **Clear technical limits:** such as nearly full disks, max worker limits, exhausted connection pools, or expiring certificates.
- **Well-defined service objectives:** SLOs specify maximum error rates or latency, enabling error budget burn-rate alerts.
- **Relatively stable behavior:** metrics lack strong seasonality or fluctuate within known normal bands.
- **Small yet reliable data:** history is too short to train models, whereas rules grounded in operational limits work immediately.
- **Directly explainable signals:** on-call engineers must see why an alert fired and what to do without decoding an opaque anomaly score.
- **Low false-alarm cost or confirmation gates:** alerts only create tickets, or require an independent corroborating condition before paging.
- **Need for predictable, testable behavior:** threshold edits can be reviewed, version-controlled, and tested prior to rollout.

For instance, alerting above 90% filesystem usage can work well if volume size and growth stay fairly steady. If a filesystem grows rapidly during batch runs, 90% may arrive too late; a simple linear time-to-full calculation can help without dragging in machine learning.

Nor does a simple rule mean comparing a single sample to one static number. You can combine thresholds, time windows, minimum traffic floors, service state, and SLO conditions while keeping logic clean and readable.

## 3. Pick the Right Rule Tier Before Adding Complexity

Multiple tiers sit between static thresholds and complex models. Try the simplest level matching your data first.

| Method | Suitable When | Example | Main Limitation |
|---|---|---|---|
| Static threshold | Clear limits or targets exist with low time variation | Disk usage > 90%, cert < 14 days left | Fails when load or baselines shift sharply |
| Threshold + persistence | Want to filter brief spikes and act only on sustained breaches | CPU > 85% for 10 minutes | Can slow detection if persistence is too long |
| Multi-condition logic | Need volume guards or pairing symptoms with impact | High error ratio AND sufficient request volume | Long expressions become harder to maintain |
| Hysteresis | Metric oscillates near threshold causing firing/resolved flapping | Fire when queue > 1,000; clear only when < 700 | Needs engine support for dual thresholds or explicit state |
| Simple statistical baseline | Cyclical or shifting baseline describable by mean/median and dispersion | Latency above same-hour median from recent weeks | Baselines drift or contaminate during incidents |
| Simple forecast | Need to know when a resource will hit a limit | Projected filesystem full within 6 hours | Assumes recent trend continues; fails on sudden load jumps |
| Anomaly detection or multivariate model | Many interacting factors, complex seasonality, or no single business threshold | Detect latency anomalies by hour, region, request type, and dependency load | Requires data pipelines, drift monitoring, explainability, and model ops |

Do not leap straight from static thresholds to complex models. If CPU fires brief noisy alerts, adding `for` or a request-volume condition may solve it. If a metric follows hourly cycles, a same-hour weekly baseline may suffice. Adopt complex models only when measurable evidence shows simpler steps still miss incidents or generate noise.

## 4. Use SLOs as Thresholds When Service Targets Are Clear

When SLOs exist, alerting on error budget burn rate usually carries more meaning than arbitrary metric thresholds. Burn rate measures how fast error budget is consumed relative to the SLO pace, answering: at the current error rate, how quickly will the service exhaust its budget?

Illustrative example: a service has a 99.9% availability SLO over 30 days, leaving a 0.1% error budget across eligible requests. A burn rate of 1 consumes budget exactly at the SLO pace; rates above 1 consume budget faster than planned. Paging thresholds should reflect how much budget you can afford to lose within your response window, not a magic number copied across every service.

A multi-window strategy pairs a short window for acute outages with a longer window to confirm sustained impact. This is typically simpler and far easier to explain than training a custom model just to detect obvious SLO burn.

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutAvailabilityBurnFast
        expr: checkout_slo_burn_rate{service="checkout"} > 14.4
          and checkout_slo_burn_rate_1h{service="checkout"} > 14.4
        for: 2m
        labels:
          severity: page
          owner_team: team-checkout
        annotations:
          summary: Checkout is burning error budget very rapidly
          runbook_url: https://runbooks.example/checkout/slo-burn
```

This is an illustrative example; metric names, windows, and burn cutoffs must be derived from actual SLOs, response times, and error budget policies. Never copy `14.4` blindly without establishing your windows and tolerable budget consumption. For low-request services, enforce minimum sample counts or synthetic signals so ratios are not skewed by a few requests.

## 5. Designing Simple Rules That Stay Resilient

Simple rules still must handle noise, low volume, and flapping states. A solid alert rule includes:

1. **Condition:** metric and threshold with explicit units.
2. **Evaluation window:** span used to compute rates, quantiles, or utilization.
3. **Persistence (`for`):** fire only when the condition persists long enough.
4. **Volume guard:** ensure enough samples so ratios remain meaningful.
5. **Scope:** specific service, environment, region, or dependency.
6. **Severity and owner:** clear action and recipient.
7. **Runbook and dashboard:** for on-call verification and remediation.

Example simple Prometheus rule for HTTP 5xx ratio with a minimum request-volume guard:

```yaml
groups:
  - name: checkout-availability
    rules:
      - alert: CheckoutHighHttp5xxRatio
        expr: |
          (
            sum by (service, region) (
              rate(http_requests_total{service="checkout", code=~"5.."}[5m])
            )
            /
            sum by (service, region) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.05
          and
          sum by (service, region) (
            rate(http_requests_total{service="checkout"}[5m])
          ) > 1
        for: 10m
        labels:
          severity: page
          owner_team: team-checkout
        annotations:
          summary: Checkout HTTP 5xx ratio exceeded 5% for 10 minutes
          runbook_url: https://runbooks.example/checkout/http-errors
```

This example assumes metrics carry `service`, `region`, and `code` labels, counters increase monotonically, and series exist for both successful and failed requests. In production, verify metric names, labels, empty-sample handling, and status-code formatting. When traffic falls below the volume guard, this rule will not fire; maintain synthetic checks or separate signals to catch complete traffic blackouts.

Never set `for` excessively long just to suppress alert counts. Persistence trims brief spikes while increasing detection delay. Tune it to your SLO detection budget. For critical conditions like total endpoint unavailability, keep a separate rule with tighter thresholds and shorter windows.

### Hysteresis and Anti-Chattering

If a metric hovers around one threshold, alerts flap between `firing` and `resolved`. Hysteresis uses two distinct bounds: an alert-opening threshold higher than the clearing threshold. For instance, fire when queue depth exceeds 1,000 messages and clear only below 700. This buffer prevents notification spam near boundaries.

Not every alerting engine supports dual firing/clear thresholds directly inside a single rule. If a system evaluates only PromQL expressions for firing, implement state or clear logic at the appropriate supporting layer; do not describe dual thresholds as if Prometheus natively stores arbitrary clear hysteresis state. You can use `for`, `keep_firing_for` where supported by your version and semantics, or an orchestration state machine. Test behavior during missing samples and alert evaluator restarts.

## 6. When Baselines, Forecasts, or Complex Models Are Justified

Complex models are worth considering when evidence shows readable rules cannot adequately represent normal behavior or catch key anomalies. Common indicators:

- **Multi-cycle seasonality:** load varies by hour, day of week, holiday, and campaign; static thresholds trigger false peak alerts or miss off-peak anomalies.
- **Nonlinear interactions:** latency spikes only when multiple dependencies approach saturation together while each metric individually stays under limits.
- **High-dimensional context:** normal states depend on region, request class, version, load, and dependency health.
- **No single business threshold:** metric distributions vary by cohort or operating mode, yet large deviations from matching baselines must still be caught.
- **Forecasting needed:** teams need lead time to predict capacity exhaustion or SLO breach risk before impact occurs.
- **Measurable net gain:** the model improves detection or cuts false pages enough to justify data, deployment, and maintenance overhead.

Never treat "complex model" as a single bucket. Match the tool to the need:

| Need | Suitable Approaches |
|---|---|
| Compare metric against normal behavior for the same hour/day | Seasonal baseline or decomposition |
| Estimate time until resource exhaustion | Trend forecast paired with data-quality checks |
| Detect simultaneous anomalies across multiple metrics | Multivariate models or service-state detectors |
| Classify events as likely impactful or benign | Classification models if reliable labeled history and evaluation pipelines exist |
| Detect shifts in distributions over time | Change-point detection or drift detection |

A same-hour median baseline across recent weeks solves most seasonality without deep learning. A linear forecast suffices for filling disks if recent growth is steady. Turn to multivariate models only when cross-signal relationships provide insight simple baselines miss.

## 7. Verify Data Before Trusting Any Model

A model is only as trustworthy as its input data. Before training or enabling anomaly alerts, check:

- **Completeness:** missing samples, scrape failures, metric resets, and telemetry outages.
- **Consistency:** stable units, labels, sampling intervals, timezones, and metric definitions.
- **History length:** enough coverage of daily, weekly, and seasonal cycles to model.
- **Event tags:** timestamps for incidents, deployments, maintenance, failovers, and major campaigns.
- **Data leakage:** features inadvertently containing post-prediction outcomes or signals available only after an incident began.
- **Architectural shifts:** whether models update when services, traffic mixes, regions, or dependencies change.

Never train normal baselines on prolonged incident intervals and normalize broken performance. Conversely, never strip every peak automatically: legitimate peak-season load belongs in seasonal learning. Document exclusion and labeling policies for auditability.

Missing telemetry requires dedicated alerts. If a detector receives no data, "no anomalies detected" does not mean the service is healthy. Separate metric-pipeline, freshness, and missing-sample alerts from service anomaly outputs.

## 8. Comparing Methods Using Operational Criteria

Never pick a model solely on overall accuracy over a dataset. Evaluate against what on-call teams experience:

| Criterion | Question to Answer |
|---|---|
| Alert precision | Of all alerts fired, how many genuinely required action? |
| Incident recall | How many impactful incidents were caught? |
| Detection delay | How long from impact onset until the owner receives the notification? |
| False pages | How many false pages occur per service/week or per shift? |
| Suppression/missed impact | Did the model or rule drop a signal that should have paged? |
| Explainability | Can the on-call engineer see why it fired and what to check first? |
| Stability | Do thresholds or scores swing wildly on small input shifts? |
| Maintenance cost | How much effort is required to maintain rules, data, models, dependencies, and runbooks? |
| Operational failure mode | What happens if the detector lags, loses data, crashes, or emits invalid outputs? |

For paging alerts, a false negative often hurts more than a false positive. For long-term capacity alerts, occasional false positives are tolerable if tickets are reviewed before acting. Evaluation weights must reflect severity and delivery channel. Never lump pages, tickets, and dashboard warnings into one blended error metric.

Run candidate models alongside current rules in shadow mode across a representative timeframe. Compare known incidents, normal load, deployments, failovers, and peak hours. Log where the model catches issues earlier, misfires, misses incidents, or resists explanation. Switch to live notifications only with clear evidence of improvement and a rollback path to proven rules.

## 9. Decision Workflow for Complexity Level

Apply this workflow to every new alert or noisy existing alert:

```mermaid
flowchart TD
    A[Define action and impact to detect] --> B{Clear limit or SLO exists?}
    B -->|Yes| C[Try static threshold or SLO burn rate]
    B -->|No| D{Stable baseline and sufficient data?}
    D -->|Yes| E[Try simple baseline or forecast]
    D -->|No| F[Collect data and use safe fallback signals]
    C --> G[Measure false pages, recall, and detection delay]
    E --> G
    F --> G
    G --> H{Does the rule meet requirements?}
    H -->|Yes| I[Keep simple approach and operate]
    H -->|No| J[Analyze root cause of failure]
    J --> K{Will added complexity solve the issue?}
    K -->|Yes| L[Test model in shadow mode]
    K -->|Unclear| M[Fix data quality or alert definition]
    L --> N[Compare, review, and define rollback]
    M --> G
    N --> G
```

This process avoids upgrading detectors before diagnosing why an alert underperforms. Many problems stem from messy labels, wrong evaluation windows, missing volume guards, mismatched scrape intervals, or vague runbooks—swapping detectors cannot fix those.

## 10. Examples: Simple API Thresholds vs. Seasonal Load Models

### Case A: API with a Clear SLO

The checkout API has a 99.9% availability SLO, ample traffic, and reliable request metrics. The team wants pages when error budget burns too fast. A multi-window burn-rate rule with a short `for`, clear owner, and runbook is sufficient. An anomaly model across dozens of metrics adds little value when the SLO already defines exactly when to respond.

The team tests the rule under normal traffic, brief error bursts, prolonged outages, and low-volume periods. If alerts fire accurately and meet detection-delay goals, keep that rule. Revisit when SLOs, traffic mix, or architecture change.

### Case B: Seasonally Varying Capacity

A batch-processing system sees load vary by weekday and end-of-month campaigns. Fixed CPU thresholds spam warnings during valid batches while sometimes missing anomalies when weekday load jumps unexpectedly. The team has clean historical metrics and known batch schedules.

First, test a same-hour/day-of-week baseline comparing medians and dispersion. If history reveals interacting seasonalities or multi-factor dependencies, test a seasonal/anomaly model in shadow mode. Anomaly outputs should start as investigative alerts or tickets; promote to paging only after proving they predict SLO impact risk with acceptable false pages.

### Case C: Forecasting Filesystem Exhaustion

A filesystem fills steadily from logs. A `predict_linear` rule or time-to-threshold calculation provides early warnings without a custom model. Filter ephemeral filesystems and irrelevant mounts, handle metric resets, and alert only with sufficient samples. If batch workloads alter fill rates abruptly, treat forecasts as early check-ins rather than exact exhaustion guarantees.

These three cases show that the right method depends on the goal: catching SLO breaches, modeling seasonality, or predicting time to limits. No single detector excels across every signal type.

## 11. Operating Complex Models Under Controls

When evidence justifies a complex model, roll it out step by step:

1. **Keep current rules as benchmarks.** Record false pages, missed incidents, and detection delay.
2. **Scope the model.** Specify metrics, services, regions, prediction cadence, outputs, and permitted actions.
3. **Verify data and versions.** Monitor freshness, missing data, feature versions, model versions, and input quality.
4. **Run shadow mode.** Compute scores without paging; compare against real incidents and existing rules.
5. **Set meaningful score cutoffs.** Define which scores create warnings, tickets, or pages; apply persistence or multi-signal confirmation where appropriate.
6. **Monitor the detector itself.** Alert when data pipelines lag, models error, scores go stale, or input distributions drift.
7. **Maintain fallbacks and rollbacks.** If models lack data or emit invalid outputs, revert to proven safe rules or raise clear telemetry errors.
8. **Review periodically.** Re-evaluate after shifts in traffic, deployments, dependencies, regions, seasonality, and SLOs.

Never let a model trigger destructive actions or large capacity changes automatically from an unverified score. Automation requires guardrails, safety checks, and rollback paths proportional to risk.

## 12. Method Selection Checklist for an Alert

- [ ] Action, owner, and impact to detect are clearly defined.
- [ ] Checked for clear technical limits or SLOs enabling simple thresholds.
- [ ] Considered `for`, volume guards, evaluation windows, and hysteresis before adding models.
- [ ] If baselines/forecasts are needed, data is sufficiently long, consistent, and representative.
- [ ] If using complex models, stated the specific limitation simple rules failed to address.
- [ ] Compared precision, recall, false pages, detection delay, and maintenance cost.
- [ ] Shadow mode, fallbacks, data-quality monitoring, and rollbacks are in place.
- [ ] Alert defines severity, owner, dashboard, runbook, and clear resolution criteria.
- [ ] Tested against normal load, incidents, deployments, failovers, low volume, and telemetry loss.

## 13. Completion Criteria

A method-selection decision meets standards when:

- Clear rationale explains why thresholds, baselines, forecasts, or models were chosen.
- Complexity matches data availability, signal stability, and mistake costs.
- Thresholds and firing/resolved logic are explainable, testable, and reviewable.
- Quality is measured by on-call impact and incident detection, not just offline scores.
- Complex models include data monitoring, drift tracking, fallbacks, and rollbacks.
- Alerts stay anchored to SLOs, owners, and concrete operational actions.

Simple rules are the right choice whenever they detect what matters reliably and remain easy to operate. Complex models earn their keep only when they overcome an observed limitation whose benefit outweighs data and maintenance costs. Picking the minimum complexity that meets requirements keeps alerting understandable, verifiable, and dependable during real incidents.
