# Running Shadow/Observe Mode Before Enabling Paging for New Rules

A new alert rule can be syntactically valid and still unsuitable for paging on-call engineers. Overly sensitive thresholds generate false pages; overly loose thresholds miss incidents; wrong labels route notifications to the wrong team; missing-data conditions can prevent alerts from ever firing. If you enable paging immediately upon deployment, operations teams will end up tuning the rule while dealing with live notification pressure.

Running in observation mode (*observe mode* or *shadow run*) is a phase where the rule is evaluated against live data without triggering pages to on-call responders. During this phase, the team measures firing frequency, duration, repetition, precision, incident detection capability, and routing quality. Only once sufficient evidence exists is the rule gradually promoted to ticketing or paging according to impact severity.

This lesson falls within **DEVOPS_ALERTING_STRATEGY**: designing alerts grounded in service health, SLOs, and user impact; reducing noise through grouping and inhibition; routing to the right on-call team; building runbooks; and testing the entire pipeline. The goal is to turn enabling paging into a criteria-driven, verifiable decision.

After this lesson, learners will be able to:

- Distinguish a rule being evaluated from a rule authorized to page on-call.
- Design an observe phase to gather evidence without generating unintended pages.
- Measure false positives, false negatives, flapping, notification volume, and lead time.
- Verify labels, annotations, grouping, inhibition, and routing under realistic conditions.
- Define promotion criteria from observe to ticket/page.
- Run canary rollouts, monitor post-promotion, and roll back safely if a rule causes noise.

## 1. What Problem Does Observe Mode Solve?

An alert rule typically passes through the following steps:

1. Prometheus scrapes metrics or receives metrics from an observability source.
2. Prometheus evaluates the PromQL expression on a schedule.
3. Alert instances transition through pending and firing per the `for` condition.
4. Prometheus sends firing/resolved alerts to Alertmanager.
5. Alertmanager performs grouping, deduplication, inhibition, routing, and notification dispatch.
6. On-call responders receive, verify, and execute the runbook.

Failures can occur at any step. Observe mode lets you evaluate most of this path before notifications are allowed to wake up on-call engineers.

For example, a `HighErrorRatio` rule might fire whenever the error ratio exceeds 5%. Passing syntax checks does not tell you whether this ratio routinely crosses 5% during peak hours, whether low traffic causes unstable ratios, or whether errors occur only inside a test tenant. An observe run reveals the frequency and context of the condition before the team decides whether it should page.

### Questions to Answer

- Does the rule detect the exact situation it was designed to catch?
- When does the rule fire, how long does it stay firing, and does it repeat cyclically?
- Does every firing correspond to an incident or an actionable task?
- Did any known incident occur that the rule failed to detect?
- Are labels sufficient to identify service, environment, region, and owner?
- Does Alertmanager group properly, avoid unintended inhibition, and route to the right receiver?
- Does the runbook contain enough information for responders to verify and act?

Observe mode does not prove a rule is perfect. It builds evidence to reduce risk before enabling paging and highlights gaps that still need testing.

## 2. Distinguishing Observe, Ticket, and Page

Do not use a single state for all stages. Each mode has a different purpose and response channel.

| Mode | Purpose | Appropriate Channel | Expectation for Recipients |
|---|---|---|---|
| Observe | Measure rule behavior, verify signal quality and routing | Dashboard, event collector, test webhook, or non-paging observation channel | Monitor, analyze, record outcomes |
| Ticket | Put actionable issues into a backlog with an owner and SLA | Ticketing system or team notification | Triage during business hours or per ticket SLA |
| Page | Wake on-call responders because immediate action is needed | On-call paging/escalation | Acknowledge, triage, and mitigate per runbook |

A rule may progress through observe, ticket, and then page, though not every rule needs all three stages. Informational alerts may stay on dashboards; verified alerts for data-loss risks or severe outages may need immediate paging under emergency policy.

### Observe Does Not Mean Disabling the Rule

During the observe phase, Prometheus still evaluates the rule and generates alert instances. The team must observe pending/firing/resolved states, labels, timestamps, and fingerprints. Only notification delivery is routed to a non-paging receiver.

Do not delete the rule, set the expression to always false, or turn off metrics to avoid paging. Those approaches produce no data on real rule behavior. Likewise, do not use long-lived silences as a default shadow mechanism: silences can mask other alerts if matchers are too broad, fail to clearly express the trial stage, and easily expire unnoticed.

## 3. Designing the Observe Path in Prometheus and Alertmanager

### Labeling the Observation Stage

A clean approach is attaching a stable label such as `alert_phase: observe` or `notification_stage: observe` to new rules. This label distinguishes rules under trial when routing through Alertmanager.

Example rule:

~~~yaml
groups:
  - name: checkout-observe
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service, region) (
              rate(http_requests_total{service="checkout",status=~"5.."}[5m])
            )
            /
            sum by (service, region) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.05
          and on (service, region)
          (
            sum by (service, region) (
              rate(http_requests_total{service="checkout"}[5m])
            ) > 1
          )
        for: 5m
        labels:
          alert_phase: observe
          severity: observe
          team: payments
          service: checkout
        annotations:
          summary: "Checkout error ratio exceeded observation threshold"
          description: "Check error ratio by region, traffic, and SLO before enabling paging."
          runbook_url: "https://runbooks.example/checkout-errors"
~~~

The 5% error threshold, 1 req/s traffic floor, 5-minute window, and `for: 5m` are examples only. Replace them with SLO targets, baselines, and service traffic characteristics. A traffic floor prevents evaluating ratios on tiny samples, though it may not suit low-volume flows or event-based SLOs. This example assumes metrics carry `service`, `region`, and `status` labels; verify actual metric names and labels before use.

### Routing Observe Alerts to a Non-Paging Receiver

Alertmanager can route alerts carrying the observe label to a dedicated receiver. This receiver should store events or post to an observation channel with no paging or escalation.

~~~yaml
route:
  receiver: default-notifications
  group_by: [alertname, service, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - alert_phase="observe"
      receiver: observe-event-collector
      continue: false

receivers:
  - name: observe-event-collector
    webhook_configs:
      - url: "https://events.example/alert-observe"
        send_resolved: true

  - name: default-notifications
    # Declare real receiver per organization configuration.
~~~

This configuration is illustrative; do not copy verbatim into production. The URL must point to an approved event collector endpoint, and the default receiver must be fully defined per the running Alertmanager version. Verify route order, matchers, and behavior when `alert_phase` is missing. Observe alerts must never fall through to a paging route due to misconfigured fallbacks.

An observe receiver should:

- Persist fingerprint, labels, annotations, state, start/end times, and notification count.
- Never trigger phone calls, SMS, or unintended escalations.
- Restrict access and retention according to data policies.
- Provide a dashboard or query view to compare alerts against real incidents.
- Alert on collector failures so a lack of events is not mistaken for a rule never firing.

### Avoid Creating a New Label Per Trial

Labels like `alert_phase` or `rule_channel` have finite, stable values. Never put timestamps, request IDs, user IDs, or query strings into labels. Every label combination can create a new alert instance, inflating cardinality and breaking deduplication.

### Keeping Existing Production Rules Safe

When a new rule replaces an old one, explicitly define which rule is allowed to page. Do not let both old and new rules route to the pager during shadow testing if the goal is only to observe the new rule. You can keep the old rule protecting the service while the new rule routes to the observe receiver.

If the new rule covers a previously undetected risk, evaluate its urgency and temporary policy separately. Do not delay a necessary safeguard solely for routine observe processes; exceptions require an owner, deadline, and control plan.

## 4. Preparing Before Starting Observe Mode

### Define Objective and Scope

Before deploying, document:

- Rule name and related service/workload.
- Incident or condition the rule must detect.
- Affected SLI/SLO or SLA.
- Intended severity after promotion.
- Owning team and reviewers.
- Applicable environments, regions, and tenants.
- Planned observe duration and exit criteria.
- Data sources used to confirm true/false outcomes.

Do not start a shadow run with a vague goal like "see if the rule looks okay." State a testable hypothesis, such as: "The rule detects checkout error ratios exceeding the SLO threshold for at least 5 minutes while avoiding pages when traffic is too low."

### Validate Rules Before Observing

Run static checks and unit tests in development:

~~~bash
promtool check rules /etc/prometheus/rules/checkout.yml
promtool test rules /etc/prometheus/tests/checkout-test.yml
~~~

Verify:

- PromQL syntax is valid and returns the expected label set.
- Counters use `rate()` or `increase()` properly.
- Zero denominators and no-data cases are handled intentionally.
- `for`, evaluation interval, and rate windows are appropriate.
- Labels/annotations suffice for routing and triage.
- Tests cover firing, non-firing, counter resets, and low traffic.
- Expressions do not cause excessive cardinality or query cost.

Unit tests do not replace observing live data. They verify modeled scenarios; shadow runs uncover traffic patterns and operational conditions that were not anticipated.

### Check Runbooks and Ownership

Before entering observe mode, a minimal runbook must cover:

- How to confirm the signal via dashboards, metrics, or synthetic checks.
- Potentially impacted users/workloads.
- Dependencies and common hypotheses.
- Safe mitigation steps, stop conditions, and rollback steps.
- Owning team, escalation paths, and support contacts.
- Recovery verification criteria.

An incomplete runbook blocks promotion to paging, even when the rule fires accurately.

## 5. Choosing an Appropriate Observe Duration

No fixed number of days fits every rule. The duration must be long enough to observe meaningful workload variations.

Consider:

- Day/night and weekday/weekend load cycles.
- Scheduled batch, billing, backup, or reconciliation jobs.
- Peak hours and sudden traffic bursts.
- Regions or tenants with differing patterns.
- Deployment cycles and configuration changes.
- Historical incident frequency; rules for rare events may need synthetic tests or historical replay to verify detection capability.

An interactive API rule may be observed across multiple peak cycles over several days. A weekly batch rule requires at least one representative run or suitable data replay. For very rare events, simply waiting does not prove recall; build controlled tests or replay known incidents.

### Documenting Evidence Limitations

If an observe run encounters no relevant incidents, you cannot conclude the rule has zero false negatives. Record:

- Number of hours/days observed.
- How many load cycles or job runs occurred.
- How many times the alert fired.
- How many incidents or test cases were cross-checked.
- Which failure modes were never triggered or lacked data.

Longer duration does not automatically produce stronger evidence if traffic is unrepresentative or telemetry is incomplete.

## 6. Collecting and Evaluating Signal Quality

### Metrics to Track

| Metric | Meaning |
|---|---|
| Alert instance count | Number of alert instances created during observe |
| Firing episodes | Number of times the condition transitioned to firing, distinct from notification count |
| Firing duration | Duration each episode remained firing |
| Repeat/notification count | Notifications sent to the observe receiver after grouping/repeat intervals |
| Flapping rate | Frequency of rapid firing/resolved cycling in short intervals |
| False positive rate | Percentage of episodes with no corresponding condition or impact upon review |
| False negative/missed incident | Known incidents the rule missed or detected too late |
| Detection lead time | Time from impact start until the rule fires |
| Routing correctness | Percentage of alerts carrying accurate service/team/region and receiver |
| Actionability | Percentage of alerts with adequate dashboards, runbooks, and verification steps |

Do not confuse alert instances, firing episodes, and notifications. One alert may fire continuously for an hour while Alertmanager sends only one notification and a few repeats. Conversely, one incident can generate multiple alert instances across regions or services. Choose the counting unit that matches the question.

### Evaluating False Positives

A firing alert is not automatically a false positive just because users have not reported errors yet. It could be an early warning, a risk that has not yet escalated into user impact, or a self-recovered condition. During review, classify as:

- **True positive:** rule accurately detected an actionable condition.
- **Useful early warning:** no direct impact yet, but gives the team lead time to prevent it.
- **Expected behavior:** legitimate scheduled or workload condition requiring no response.
- **False positive:** firing does not represent the risk the rule claims to detect.
- **Insufficient evidence:** not enough data to determine.

Do not delete an alert solely because it has not caused an incident yet. Clarify whether the rule's goal is detecting active impact, early warning, or protecting a resource ceiling.

### Evaluating False Negatives

False negatives are harder to measure because the rule stays silent. Cross-reference against:

- Incidents confirmed by users or on-call responders.
- SLI/SLO breaches where the rule did not fire.
- Synthetic tests or controlled fault injection drills.
- Replayed or simulated timelines of past incidents.
- Other alerts detecting the same failure mode earlier.

Zero firings during an incident-free period does not prove a rule works. You need at least a representative set of positive cases to test detection capability.

### Monitoring Flapping

Flapping occurs when a condition repeatedly crosses and drops below the threshold, causing frequent state transitions. Causes include:

- Threshold set too close to baseline.
- Rate window too short.
- Missing `for` or unsuitable hold duration.
- Low-traffic metrics or sparse samples.
- Lack of hysteresis or clear recovery condition.
- Naturally periodic workload oscillations.

You can adjust the window, `for`, threshold, or aggregation method. If using a separate recovery threshold, ensure the expression and resolution behavior are tested. `keep_firing_for` can reduce flapping notifications in some Prometheus versions, though verify support and understand its effect on resolution timing.

## 7. Comparing Observe Data Against Real Incidents

To decide on promotion, align alert events with actual events.

### Building a Timeline

For each incident during the observe period, record:

1. Impact start time according to SLIs, synthetic checks, or reliable reports.
2. Time input metrics changed.
3. Time the alert entered pending and firing.
4. Time the event reached the observe receiver.
5. Time operators detected the issue via another source.
6. Mitigation and recovery times.

The timeline shows whether the rule detects early or late, whether it fires before impact begins, and whether the notification pipeline has unusual latency.

### Evaluation Example

A checkout error ratio rule aims to page when errors exceed the threshold for 5 minutes:

| Event | Timestamp |
|---|---|
| Transaction success rate begins dropping | 10:02 |
| Prometheus metric crosses threshold | 10:03 |
| Alert enters pending | 10:03 |
| Alert transitions to firing after `for` | 10:08 |
| Observe receiver receives event | 10:08:04 |
| Operations team spots it on another dashboard | 10:06 |

The rule detected accurately but 2 minutes later than the dashboard. Assess whether response targets tolerate that delay, whether `for` is too long, and whether multi-window SLO burn rules can detect faster without adding noise. Do not shorten `for` purely for speed if doing so substantially increases false pages.

## 8. Checking Labels, Annotations, and Alertmanager Routing

A rule may detect accurately yet lack operational value if it misses an owner or routes wrongly.

### Checking Labels

- `service`: actually impacted service or workload.
- `team`: accountable team.
- `environment`: production, staging, or relevant environment.
- `region`/`cluster`: failure domain for scoping.
- `severity` or `priority`: intended response tier post-promotion.
- `alert_phase`: `observe`, `canary`, or `active` per convention.

Labels must have stable values consistent with routing. Avoid dynamic labels like request ID, user ID, pod UID, or timestamp unless strictly needed for alert identity.

### Checking Annotations

Notifications should include summary, description, dashboard, and runbook links. Content must answer:

- What is happening?
- Which service and scope are impacted?
- How does the current metric compare to the threshold?
- Which dashboard or runbook should the recipient inspect?
- Are any checks needed before mitigation?

During observe runs, annotations must be just as complete as when paging. Filling in annotations only after promotion prevents the team from verifying information quality during trials.

### Checking Grouping and Inhibition

Verify:

- Are alerts from the same incident grouped properly by service/region/dependency?
- Are alerts from two independent incidents mistakenly merged?
- Does inhibition unexpectedly suppress observe alerts or essential user-impact alerts?
- When a source alert resolves, are target alerts re-notified per policy?
- Is label equality sufficient and accurate across every failure domain?

Do not use observe routes to hide routing misconfigurations. If the goal is testing paging routes, use staging or a controlled canary with a test receiver. Never send live pages during observe mode merely to prove routing works.

## 9. Criteria for Promoting from Observe to Paging

Promotion must rest on evidence, not merely on how many days the rule has run.

A promotion checklist may include:

| Criterion | Required Evidence |
|---|---|
| On target | Rule detects the defined failure mode or risk accurately |
| Accuracy | False positives reviewed and within acceptable bounds |
| Coverage | Representative positive tests exist; known critical incidents detected |
| Detection speed | Lead time meets the service's response objectives |
| Stability | No abnormal flapping; pending/resolved behavior is explainable |
| Context | Labels, annotations, dashboards, and runbooks are complete |
| Routing | Owning team, receiver, grouping, and inhibition are tested |
| Actionability | Accountable responder exists and runbook steps are executable |
| Operational load | Notification volume and page load fit on-call capacity |
| Rollback | Prior route/threshold can be restored if page noise rises |

Do not apply one blanket false-positive ratio to every rule. A resource warning may tolerate occasional extra alerts; critical incident pages demand higher reliability and must link clearly to impact or risk.

### Deciding Not to Promote

If a rule fails criteria, keep it in observe, refine the expression or add telemetry, and re-evaluate. Document why promotion was deferred, the owner, and the next review date. Never leave rules in observe indefinitely with no owner; unpromoted alerts still consume evaluation resources and generate noisy records.

## 10. Canary Promotion

Once a rule passes observe criteria, you do not have to enable paging simultaneously for every region or service.

A canary path:

1. Select a representative service, region, or workload group with a ready owner.
2. Switch alerts to the paging receiver for that narrow scope.
3. Keep remaining scopes in observe mode.
4. Monitor page volume, acknowledgements, actionability, false positives, and SLOs.
5. Expand gradually once the canary proves stable.
6. If false pages or misrouting occur, revert to observe and fix the rule.

Canaries must be designed for quick toggling or rollback. Do not pick an ultra-low-traffic region if your goal is validating peak traffic behavior; conversely, do not pick every critical region before gathering evidence.

### Example Canary Labels

~~~yaml
labels:
  alert_phase: canary
  severity: page
  team: payments
  service: checkout
  region: region-a
~~~

Alertmanager routes `alert_phase="canary"` to a verified test/canary on-call receiver while `alert_phase="observe"` continues going to the event collector. Only use a test receiver if it does not page people outside the agreed canary participants.

## 11. Practical Example: New Latency Alert Rule

A team wants to add a rule detecting checkout API p99 latency breaching its SLO. Previously, dashboards showed latency without automated paging.

**Preparation:** the team defines the SLO, histogram source, quantile window, traffic floor, owner, and runbook. PromQL is tested via `promtool`; the rule gets `alert_phase: observe` and routes to the event collector.

**Observation:** after one week covering peak hours and the weekend, the rule logs several firing episodes. Review reveals most episodes came from internal batch tests that did not affect user traffic. One real latency spike in `region-a` was detected, though later than synthetic checks because `for` was too long.

**Tuning:** the team excludes test workloads from the SLI using verified labels, adjusts `for` based on the SLO, and keeps an appropriate traffic floor. Unit tests add peak traffic, low traffic, and single-region fault cases.

**Promotion:** the rule runs in observe for another representative cycle. Once lead time and false positives meet targets, the team enables canary paging for `region-a`. Other regions stay in observe. After canary stability is confirmed, they expand and monitor page load.

This example shows observe mode goes beyond counting firings. It validates metric representativeness, detection latency, traffic filtering, and runbook quality.

## 12. Practical Example: Database Connection Pool Alert

A new rule detects pool utilization above 90%. During the observe run, the alert fires frequently early in the morning as workers start up simultaneously, yet there are zero acquisition waits or timeouts. Paging immediately would flood on-call with non-actionable notifications.

The team adds waiter count, acquisition latency, and timeout rate. The updated rule requires sustained high utilization accompanied by waiters, or rising timeouts. They cross-check against active database sessions and critical job SLOs.

Subsequent observe results show firing counts drop sharply while an actual pool leak is still caught. The runbook guides responders on identifying connection holders, transaction ages, and safely reducing concurrency. After verifying routing and canary promotion, the rule enables paging.

## 13. Monitoring After Enabling Paging

Promotion does not end the rule owner's responsibility. Early after enabling paging, closely monitor:

- Pages per service/team and per on-call shift.
- Percentage of pages acknowledged within target.
- Time from firing to acknowledgement and mitigation.
- Percentage of pages resulting in no useful action.
- Missed incidents or incidents caught via other channels.
- Flapping, repeat notifications, and grouping behavior.
- SLO burn rate and actual user impact.

Schedule a post-promotion review—for example, after a representative operating cycle or the first few incidents. If page noise exceeds thresholds, revert to observe or adjust severity through the change process. Never leave on-call burdened by a poor-quality rule just because it is marked active.

### Versioning and Rollback

All rule changes should live in version control with reviews and promotion history. Record:

- Rule version and promotion timestamp.
- Approver and owning team.
- Canary scope and remaining observe scope.
- Modified thresholds, `for`, labels, and routes.
- Monitored metrics and rollback triggers.

Rollback can mean reverting the phase label to observe, routing to a non-paging receiver, or restoring the previous rule version. Choose the method fitting your deployment mechanism; verify Prometheus reloaded the change and Alertmanager applied it. If temporary coverage is still required, do not accidentally disable the old rule before the new one stabilizes.

## 14. End-to-End Testing for Observe and Promotion

Testing must cover both rule states and the notification pipeline.

| Scenario | Expected Outcome |
|---|---|
| Observe rule enters pending then firing | Alert exists in Prometheus with `alert_phase=observe` |
| Observe alert sent to Alertmanager | Event reaches observation receiver, not the pager |
| Observe alert resolves | Receiver gets resolved state if configured and collector records end time |
| Phase label missing | Alert hits defined fallback; does not accidentally page on-call |
| Canary alert fires | Only canary receiver gets paged within approved scope |
| Active alert fires post-promotion | Routes to right on-call team with escalation |
| Same incident fires from multiple instances | Grouping/deduplication reduces repeat notifications |
| Cause alert fires | Inhibition does not hide essential user-impact or data-integrity alerts |
| Observe collector stops receiving events | Dedicated alert fires for the observe collection path |
| Rule rolled back to observe | Paging stops along new route; rule continues evaluating and storing state |

### Validating with `promtool` and Staging

~~~bash
promtool check rules /etc/prometheus/rules/new-alerts.yml
promtool test rules /etc/prometheus/tests/new-alerts-test.yml
~~~

Then deploy to staging or a test environment to confirm:

- Prometheus loads the right files and evaluates rules.
- Alert labels and annotations contain real values.
- Alertmanager matches observe/canary/active routes properly.
- Observe receiver persists both firing and resolved states.
- Test paging receiver gets the right alert during canary.
- Silences/inhibitions cause no unintended side effects.
- Rollback switches routing back to a safe state.

Never use real pages for testing without consent and a clear canary plan. Use test receivers or staging environments with equivalent configurations.

## 15. Common Pitfalls

- **Treating observe as disabling the alert:** if a rule does not run, there is no evidence of frequency, latency, or flapping.
- **Using broad silences as shadow mode:** silences can hide other alerts, are hard to audit, and expire at awkward times.
- **Counting notifications instead of firing episodes:** grouping and repeat intervals make notification counts differ from how often a condition occurred.
- **Waiting a set number of days without reviewing incidents:** elapsed time does not replace positive tests and real incident correlation.
- **Measuring only false positives:** ignoring false negatives leaves quiet rules that miss outages.
- **Failing to observe peak traffic or batch cycles:** rules can look fine off-peak yet fail under real load.
- **Letting observe alerts fall into the default paging route:** one missing label or bad matcher can wake up on-call unexpectedly.
- **Not monitoring the collector:** zero events might mean a broken collector rather than a silent rule.
- **Promoting globally all at once:** threshold or routing bugs affect all teams and regions simultaneously.
- **Having no rollback:** on-call keeps suffering noise even after rule flaws become obvious.
- **Missing runbooks or owners:** accurate alerts where nobody knows what to do.
- **Skipping post-promotion reviews:** page load and accuracy shift as traffic or architecture evolves.

## 16. Checklist for Rule Owners

### Before Observe

- [ ] Rule objective and failure mode are clearly described.
- [ ] SLI/SLO, threshold, window, and `for` are justified.
- [ ] PromQL, labels, and annotations are reviewed.
- [ ] Unit tests cover firing, non-firing, no data, and low traffic.
- [ ] Alert carries observe phase and routes to a non-paging receiver.
- [ ] Collector, dashboard, owner, and runbook are ready.
- [ ] Observe duration and promotion criteria are agreed upon.

### During Observe

- [ ] Data spans representative load cycles and workloads.
- [ ] Firing episodes are reviewed, classified, and matched against incidents.
- [ ] False positives, false negatives, and flapping are recorded.
- [ ] Lead time and notification volume are measured in proper units.
- [ ] Labels, annotations, grouping, inhibition, and routing are verified.
- [ ] Telemetry or collector errors have dedicated alerts.
- [ ] Evidence limitations are clearly documented.

### Before Promotion

- [ ] Rule meets precision and coverage criteria.
- [ ] Detection lead time satisfies response needs.
- [ ] Owning team and approver are confirmed.
- [ ] Runbook has been rehearsed.
- [ ] Canary scope, receiver, and escalation are tested.
- [ ] Rollback conditions and prior version are ready.

### After Promotion

- [ ] Page volume and acknowledgements are monitored.
- [ ] No recurring false pages or misrouting occur.
- [ ] SLIs/SLOs and real incidents align with alerts.
- [ ] Reviewed after a representative operating cycle.
- [ ] Rule is updated or reverted to observe if criteria fail.

## 17. Self-Check

**Scenario A:** A rule fired 40 times during an observe run, yet Alertmanager sent only 5 notifications due to grouping and repeat intervals. Can we conclude the condition occurred only 5 times?

Expected answer: No. Distinguish alert instances, firing episodes, and notifications. Use rule states or the event collector to count episodes; notification counts reflect dispatch behavior only.

**Scenario B:** A rule did not fire during seven days of observe mode. Is that sufficient evidence to enable paging?

Expected answer: Not yet. Verify representative workloads, run positive tests or incident replays, confirm telemetry completeness, and prove detection of the target failure mode.

**Scenario C:** An observe alert lacked the `alert_phase` label and fell through to the default paging route. What should be done?

Expected answer: Fix routing/fallbacks and test missing-label behavior before redeploying. Never rely on assuming every alert always carries the label.

**Scenario D:** A rule met observe criteria, yet page volume surged when expanding from one region to the entire system. What does this indicate?

Expected answer: Review by traffic and failure domain; the small canary did not represent the whole system. Grouping, thresholds, scope, or routing may need adjustment before further expansion.

## Conclusion

Running in observe mode before enabling paging shows teams how a rule behaves against real workloads and real notification paths. Keep Prometheus evaluating the rule, route alerts to a non-paging receiver, measure firing episodes against incidents, and validate labels, routing, grouping, inhibition, and runbooks. Promote only with evidence of precision, coverage, lead time, and actionability; expand via canary and keep rollback ready. The goal is for every page reaching on-call to carry a trustworthy signal and a clear task.
