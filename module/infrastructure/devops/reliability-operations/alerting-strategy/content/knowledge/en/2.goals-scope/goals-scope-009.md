# Setting Acceptance Criteria for a New Alert

A new alert should only go into production when its owning team can clearly explain what problem it detects, which reliable signals back it up, who must respond, and what recipients will do next. Having a rule that compiles or delivers one test message does not prove the alert is useful. Acceptance criteria must verify both operational meaning and the end-to-end pipeline from signal to action.

In **DEVOPS_ALERTING_STRATEGY**, alerts are designed around service health, SLOs, and user impact. Accordingly, acceptance criteria must link detection conditions to real-world impact while confirming grouping, inhibition, routing, runbooks, and tests all work properly. This lesson helps define scope boundaries and a set of criteria for deciding whether an alert is ready or needs revision.

## 1. Purpose of Acceptance Criteria

Acceptance criteria are observable or testable conditions ensuring the owning team, on-call responders, and reviewers share the same standard for an adequate alert. Criteria should specify desired outcomes, verification methods, and evidence to retain. Vague phrases like "fast alert," "low noise," or "accurate routing" must be turned into measurable behavior.

After applying this lesson, designers can:

- Specify the service problem or user experience degradation the alert must detect.
- Select signals, evaluation windows, and trigger conditions matching SLIs/SLOs or operational limits.
- Set severity based on impact and required response speed.
- Define labels, grouping, deduplication, and inhibition without hiding critical alerts.
- Identify owning team, receiver, notification channel, acknowledgment flow, and escalation.
- Provide dashboards, runbooks, and recovery verification criteria.
- Test the full pipeline and capture evidence for sign-off.

An accepted alert must enable the recipient to take a concrete action or decision. Without an owner, viable action, or recovery definition, an alert fails operational goals even if its query expression is valid.

## 2. Defining the Scope of a New Alert

Before writing a rule, state the alert's boundary in one sentence: "This alert detects [symptom or risk] on [service/scope] so [owning team] can perform [action or decision] within [appropriate response time]." This prevents one alert from taking on too many goals or emitting unowned signals.

Scope should clarify the following elements:

| Element | What to Specify | Illustrative Example |
|---|---|---|
| Service | Protected component or business journey | Checkout payment API |
| Environment | Where the alert applies | Production |
| Symptom | What is occurring, without asserting root cause | HTTP 5xx request rate increasing |
| Impact | Which users or SLIs are affected | Customers cannot complete payments |
| Owner | Team accountable for responding | Checkout team |
| Expected action | First decision the on-call responder must make | Verify scope, check dependencies, and mitigate errors |
| Out of scope | What the alert is not responsible for detecting | Failures in an unrelated service outside the payment flow |

A sufficiently narrow scope keeps conditions, severity, and routing meaningful. If one alert demands two different teams perform two distinct actions, consider splitting it into focused alerts or designating a coordinating owner with collaboration rules. Avoid letting one alert name represent unrelated symptoms and workflows.

### Scope Inside the Alerting Problem

For a new alert, the work typically encompasses:

- Choosing signals and verifying required data quality.
- Writing detection conditions, evaluation windows, sustain durations, and recovery logic.
- Attaching severity, ownership labels, and service context.
- Configuring or verifying related grouping, deduplication, inhibition, and routing.
- Preparing notification content, dashboards, and runbooks.
- Testing rules, receivers, notifications, acknowledgments, resolution, and pipeline failure cases.

A single alert does not replace the broader observability platform, incident management workflow, on-call staffing, or postmortem process. Those systems and processes may be dependencies for the alert to work, and should be tracked as separate deliverables if missing. Drawing this boundary keeps acceptance criteria focused on what the alert must do and what dependencies must be verified.

## 3. Signal and Impact Criteria

A solid alert condition starts from a signal reflecting an issue worth acting on. Favor signals tied to user experience or SLOs—such as request success ratio, latency, transaction completion, or synthetic check results. Infrastructure metrics like CPU, memory, disk capacity, and queue depth can warn of capacity risks, but severity must account for how soon impact would occur and what responders can do.

When evaluating signals, check:

1. **Meaningful semantics:** metric name, unit, labels, and calculation reflect what needs measuring.
2. **Sufficient freshness:** data updates within a cadence matching the required detection speed.
3. **Sufficient sample size:** rates or percentiles are not skewed by a handful of requests during low traffic.
4. **Proper scoping:** service, environment, and affected region can be distinguished as needed.
5. **Investigability:** dashboards, logs, or traces let responders dig deeper.
6. **Missing-data handling:** lost telemetry is never treated as healthy.

If an alert relies on counter metrics, `rate` calculations should use windows suited to scrape frequency and traffic volume. If using histograms for latency, pick buckets or quantile functions compatible with how the metric is emitted. Under low traffic, add minimum request counts or longer windows so a few failed samples do not trigger misleading pages.

### Connection to SLIs, SLOs, and Error Budgets

Where SLOs exist, acceptance criteria should state which SLI the alert protects and what degradation pattern it catches. For instance, a burn-rate alert detects rapid error budget consumption; a latency alert catches a journey exceeding time limits; a synthetic check alert detects users failing to complete transactions even when internal metrics show no obvious errors.

Not every alert must map directly to an SLO. Alerts for lost heartbeats, full disks, or telemetry pipeline failures protect platform operability. Still, clearly state why the signal merits notification and its matching response tier. Avoid labeling a metric as an SLO merely because it lives in the same metrics system.

## 4. Condition, Timing, and State Criteria

Conditions must be precise enough to separate actionable anomalies from normal noise. An alert specification should document expressions or logic, evaluation windows, `for` duration, recovery conditions, and missing-data behavior.

| Element | Acceptance Question | Evidence to Review |
|---|---|---|
| Expression | Does the condition measure the right symptom? | Query or rule and sample data |
| Window | Does the timeframe match signal characteristics? | Window rationale, historical data check |
| Confirmation duration | How long must the condition persist before alerting? | `for` value and pending/firing test |
| Recovery | What condition transitions the alert to resolved? | Tests for both firing and resolved paths |
| Missing data | How does the system separate no-data from normal values? | Dropped metric or scrape target test scenario |
| Low traffic | Do small denominators distort rates? | Low-request or zero-request test scenario |

Overly short confirmation durations invite false positives; overly long ones delay detection. Trigger and recovery thresholds can use hysteresis to prevent flapping, provided `firing` does not linger long after impact ends.

### Example of a Testable Condition

Suppose the payment service has a request success SLO. An illustrative alert might fire when HTTP 5xx exceeds 5% over a 5-minute window sustained continuously for 5 minutes. These are hypothetical figures demonstrating how to write criteria; real thresholds must derive from the service's SLO, traffic, baseline, and response policy.

For that example, criteria should not stop at "error rate exceeds 5%." Also verify:

- The rate calculates over the exact target requests and service.
- Very low traffic is gated to avoid unstable ratios.
- The alert enters `pending` then `firing` at the expected times under sustained breach.
- The alert returns to `resolved` once conditions recover per defined logic.
- When input data stops updating, a dedicated telemetry alert catches the outage.

## 5. Severity and Actionability Criteria

Severity expresses priority and response mode, not merely the magnitude of a number. To approve severity, designers must describe the impact, urgency, and how long the on-call team can wait before acting.

A common convention might include:

| Level | Operational Condition | Channel and Response |
|---|---|---|
| `page` | Active user impact or severe risk needing immediate reaction | Pager/on-call; active acknowledgment and escalation |
| `ticket` | Issue needing work without waking on-call immediately | Ticket to owning team with deadline or priority |
| `info` | Operational information or event needing no immediate action | Tracking channel or appropriate log |

This is one example classification; organizations must standardize tier names and response policies. What matters is that identical severities consistently map to identical expectations for recipients, response times, and escalation across connected systems.

An actionable alert must answer:

- What symptom is occurring and in what scope?
- What impact is observed or at risk?
- Who is accountable for picking it up?
- What is the first verification or mitigation step?
- When should other teams be engaged or severity escalated?
- What signal confirms recovery?

If an alert only says "High CPU" without naming the host or service, stating impact, or linking troubleshooting steps, responders struggle to act properly. Either enrich the context or downgrade the notification tier.

## 6. Label, Grouping, and Inhibition Criteria

Alert labels distinguish events and drive routing and grouping. A baseline label set may include:

| Label | Purpose | Requirement |
|---|---|---|
| `alertname` | Identifies alert type | Stable, symptom-descriptive |
| `service` | Identifies service | Matches service name used by owning team |
| `team` | Identifies accountable team | Has matching receiver or forwarding rule |
| `environment` | Separates production, staging, and other tiers | Never missing or misassigned |
| `severity` | Selects response policy | Within agreed value set |
| `cluster` or `region` | Isolates infrastructure scope | Include only when helpful for handling or routing |

Never place request IDs, user IDs, or dynamic URLs in alert labels. High-cardinality labels multiply time series and can spawn a separate alert per request. Put granular details in logs, traces, or controlled annotations.

### Grouping and Deduplication

Grouping acceptance criteria must prove alerts from one incident consolidate into a helpful notification. Groups should be broad enough to cut duplicates yet narrow enough not to mix unrelated services or environments.

Minimum checks:

- Alerts sharing service, environment, and scope group as designed.
- Alerts from other services or environments never merge into the group erroneously.
- Resending the same alert does not generate duplicate notifications outside policy.
- Grouped notifications still expose member alerts and impacted scope to responders.
- `group_wait`, `group_interval`, and `repeat_interval` neither delay pages nor repeat too aggressively.

### Inhibition and Silences

Inhibition is acceptable only after source, target, and label matchers are tested. For example, `ServiceDown` may inhibit `HighLatency` for the same `service`, `environment`, and `cluster`. Verify that `ServiceDown` in cluster A does not suppress alerts in cluster B, and that source alerts never suppress critical alerts outside intended scope.

Silences need narrow matchers, a reason, creator, and expiration timestamp. An open-ended or overly broad silence can hide real incidents. Acceptance criteria must confirm silences apply only within the intended window and scope, and alerts resume once the silence expires.

## 7. Routing, Receiver, and Runbook Criteria

An alert that fires without reaching an accountable human has failed its job. Consequently, acceptance criteria must verify actual routing with real alert labels, target receivers, delivery channels, and unacknowledged behavior.

Points to confirm:

1. `team`, `service`, `environment`, and `severity` hold valid values.
2. Routes deliver alerts to the right team and channel per severity.
3. A default receiver or missing-label handler exists; production alerts never fall into an unstaffed branch.
4. Receivers accept notifications, and delivery errors are logged and monitored.
5. Pages have scheduled on-call coverage, acknowledgment support, and escalation on timeout.
6. Resolved notifications process cleanly so responders know events ended.

Notifications must show alert name, symptom, service, environment, severity, start time, dashboard, and runbook. Content should let responders start investigating without guessing which component is meant.

Linked runbooks must be accessible and match the symptom. At minimum, runbooks need incident verification steps, diagnostic steps, permitted mitigations, recovery criteria, and escalation paths. If a full runbook does not yet exist, the alert needs owner-approved interim instructions and a tracked action item to complete it by an agreed date.

## 8. Testing and Acceptance Evidence Criteria

Testing must cover both when the alert should trigger and when it should stay silent. Checking rule syntax alone does not verify receivers, grouping, inhibition, or on-call schedules.

| Scenario | Expected Outcome | Evidence |
|---|---|---|
| Condition below threshold | Alert does not fire | Rule evaluation result or test data |
| Condition above threshold, under `for` | Alert stays pending | State and timestamp |
| Condition sustained long enough | Alert fires | Alert instance and labels |
| Recovery condition met | Alert resolves per defined logic | Resolved event and timestamp |
| Missing or stale data | Caught per telemetry policy | Pipeline check alert or test result |
| Multiple alerts in one incident | Grouping and dedup work properly | Grouped notification and delivery history |
| Source and target alerts in same scope | Inhibition applies only to matching pairs | Test results for both matching and non-matching cases |
| Different severities or teams | Routing hits correct receivers | Payload and receiver confirmation |
| Unacknowledged by on-call | Escalation triggers per policy | Escalation log or drill result |
| Runbook opened and followed | Responder finds steps and verifies recovery | Drill record or completed checklist |

Evidence can include rule test outputs, dashboard screenshots or links, test notification payloads, receiver logs, acknowledgment history, drill outcomes, and runbook versions. Record test timestamp, environment, executor, and configuration version for traceability as alerts evolve.

Never inject real load or faults into production solely to pass acceptance tests without a plan, blast-radius limits, and an accountable owner. Synthetic data, staging environments, or test receivers can validate most of the pipeline. If a production-only dependency must be checked, use an operations-approved method with an immediate abort plan.

## 9. Given / When / Then Acceptance Criteria Template

Given / When / Then templates make criteria clear and easy to automate. Each criterion should verify one primary behavior.

```text
Given:
  The checkout-api service is monitored in production.
  Error rate metrics have fresh data and valid service/environment labels.
When:
  Error rate stays above the approved threshold continuously for the confirmation window.
Then:
  The alert transitions to firing with the right service, team, environment, and severity.
  Notification is delivered to the checkout team's receiver.
  Notification includes valid dashboard and runbook links.
```

Additional criteria can be written as:

```text
Given: Source alert ServiceDown is firing for checkout-api in cluster-a.
When: Alert HighLatency for checkout-api in cluster-a fires.
Then: HighLatency notification is inhibited per the defined rule.
And: HighLatency for checkout-api in cluster-b continues to process normally.
```

```text
Given: The alert condition has returned to normal.
When: The rule evaluates and recovery state is confirmed.
Then: The alert transitions to resolved and the state propagates to the receiver.
And: The on-call responder can confirm the event has ended.
```

Examples must substitute service names, thresholds, durations, labels, and receivers approved by the owning team. Never copy illustrative numbers into production without grounding in SLOs and load behavior.

## 10. Acceptance Decision and Failure Conditions

After testing, reviewers evaluate criteria by risk impact. Three straightforward outcomes can be used:

- **Accepted:** all mandatory criteria pass; owner, severity, routing, runbook, and end-to-end tests are verified.
- **Conditionally accepted:** only minor follow-ups remain that do not compromise safe detection or handling; each item has an owner and clear due date. Never use this outcome to wave through broken routes, missing on-call coverage, or wrong inhibition.
- **Changes requested:** defects remain that could cause false detection, misrouting, suppression, unowned alerts, or unactionable pages.

Common reasons an alert fails acceptance:

- Fails to prove the signal relates to service impact or operational risk.
- Lacks an owner or clear accountability for response.
- Severity does not align with on-call policy and response times.
- Missing data could be mistaken for a healthy service.
- Grouping or inhibition could merge or suppress critical alerts mistakenly.
- Routes lack valid receivers or delivery remains untested.
- Notifications lack context, runbooks are unreachable, or recovery criteria are missing.
- Firing, resolved, and critical edge cases remain untested.

Sign-off must record the approver, decision date, environment scope, and any remaining conditions. Whenever expressions, labels, severities, routes, inhibition, or runbooks change, re-evaluate affected criteria; even a minor matcher tweak can alter which alerts get sent.

## 11. Maintaining Quality After Acceptance

Acceptance is a checkpoint, not a permanent guarantee as services evolve. Owning teams should review alerts after incidents, after SLO or architecture changes, and during periodic audits.

Signs an alert needs re-evaluation:

- The alert fires often without leading to action.
- On-call responders receive repeated alerts or frequently silence the alert.
- Real incidents occur without firing the alert, or fire too late.
- Alerts reach the wrong team, go unacknowledged, or fail to escalate.
- Runbooks, dashboards, or service labels are outdated.
- Inhibition hides necessary signals or grouping obscures affected scope.

Track actionable alert ratio, false positive rate, delivery success rate, time from firing to acknowledgment, and time to detect. Define these consistently and read them in incident context; reducing page volume alone proves nothing if real incidents slip through.

When an alert loses usefulness, the owning team should adjust thresholds, durations, labels, grouping, routes, or runbooks; if the detection goal is no longer needed, retire it via controlled change management. Re-test relevant stages after any significant modification.

## 12. Pre-Production Acceptance Checklist

The checklist below can guide review sessions. Mark an item passed only with explicit evidence or owner sign-off.

- [ ] Alert goal describes symptom, service, impact, and expected action.
- [ ] Clear owner and environment scope exist.
- [ ] Signal is semantically accurate, fresh, sufficiently sampled, and handles missing data.
- [ ] Condition, threshold, window, `for`, and recovery logic are justified.
- [ ] Relationship to SLIs/SLOs or operational risk is stated.
- [ ] Severity matches impact and response policy.
- [ ] Required labels are present, consistent, and free of unnecessary high cardinality.
- [ ] Grouping and dedup tested across same-group and cross-group alerts.
- [ ] Inhibition and silences tested for both matching and non-matching cases.
- [ ] Routing, receivers, fallbacks, acknowledgments, and escalation verified.
- [ ] Notifications include accessible dashboards, context, and runbooks.
- [ ] Pending, firing, resolved, no-data, and relevant edge cases tested.
- [ ] Evidence, approver, decision date, and review plan documented.

If a mandatory item fails, document the issue, impact, and owner to fix it before promoting the alert into operational scope. An alert is truly ready only when it detects what matters, reaches the right person, preserves other critical signals, and guides responders to the next step.
