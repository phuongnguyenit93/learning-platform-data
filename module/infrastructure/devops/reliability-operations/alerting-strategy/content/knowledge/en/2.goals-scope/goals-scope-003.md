# Determining Conditions That Require Immediate On-Call Paging

In **DEVOPS_ALERTING_STRATEGY**, the goal of operational alerting is to help teams recognize incidents early enough to reduce user impact. An alert that wakes up the on-call engineer (a page) creates an intentional interruption: the recipient may be off-hours, resting, or handling other work. Therefore, you should only page when a situation requires an accountable person to respond immediately and that response can change the outcome.

Paging decisions must be grounded in service health, actual or imminent impact, and Service Level Objectives (SLOs). High CPU, a pod restart, or a single failed check can be useful investigation signals, but by themselves they do not prove that a human needs to be woken up.

## 1. Distinguishing a Page from a Standard Alert

A monitoring signal indicates something unusual is happening in the system. A paging alert must answer three additional questions:

1. **Is there significant impact on users or business operations?** For example: users cannot log in, payments are failing, a critical API exceeds latency targets, or data is not processed on time.
2. **Is human action required right now?** If you wait until the next business hours, will the scope of impact or damage grow significantly?
3. **Can the on-call responder do something to improve the situation?** Are there mitigations, traffic shifts, component recoveries, change rollbacks, or response procedures to invoke?

Normally, only page when all three answers are "yes." A severe, well-substantiated risk of imminent major impact may also warrant a page before users begin reporting errors; you do not have to wait for an incident to spread before acting. Conversely, if no urgent action can be taken, the signal should be recorded for scheduled investigation or follow-up.

| Notification Type | When to Use | Expectation for Recipient |
|---|---|---|
| Page | Severe or imminent impact requiring immediate human response | Acknowledge receipt and begin handling within on-call SLA |
| Ticket or business-hours notification | Issue needing remediation without requiring immediate intervention | Investigate and resolve according to agreed priority |
| Dashboard or log | Trend observation, diagnosis, or evidence retention | Proactively consult during investigations or reviews |

Do not turn every alert into a page. If every minor fluctuation wakes the on-call engineer, teams gradually tune out alerts, respond more slowly to real incidents, and struggle to sustain a healthy on-call rotation.

## 2. Measuring User Impact

Start from the behavior users need to perform, then select signals that directly reflect that behavior. For a web service or API, useful signals typically include:

- **Availability:** proportion of valid requests handled successfully; ability to log in, search, pay, or complete a critical business flow.
- **Latency:** request response time, especially high percentiles like p95 or p99 where latency affecting a subset of users can be masked by averages.
- **Accuracy and integrity:** incorrect returned results, duplicate recorded transactions, lost data, or inconsistent state.
- **Timeliness:** age of the oldest queued job, event processing delay, or risk of missing a business deadline.
- **Capacity and resilience:** signs of resource exhaustion or loss of redundancy indicating the service is about to lose the ability to handle load.

Evaluate impact across multiple dimensions rather than looking at a single percentage:

- **Scope:** a single user, a tenant, a geographic region, or the entire service.
- **Severity:** operations are slow, failing intermittently, or completely unavailable.
- **Duration:** how long impact has lasted and whether it is accelerating.
- **Criticality:** whether the business flow is core, time-sensitive, or has cascading effects.

Combine rates with absolute counts. For instance, a 50% error rate across two requests may simply be too small a sample; conversely, a 1% error rate across millions of requests can affect a great many people. For low-traffic services, use minimum error counts, synthetic checks, or business-flow signals to avoid drawing conclusions from an insufficiently large sample.

## 3. Using SLOs and Error Budgets to Determine Urgency

An SLO describes the reliability level a service commits to achieve over a time period. An SLI is the measurement used to evaluate the SLO, such as the ratio of successful requests or requests completing under a latency threshold. The portion of errors permitted by the SLO within the period is called the **error budget**.

The error budget burn rate helps compare the current situation against the permitted error level:

\[
\text{burn rate} = \frac{\text{observed error ratio}}{\text{SLO-allowed error ratio}}
\]

For example, a service with a 99.9% SLO over 30 days allows an error ratio of 0.1%. If the observed error ratio is 1.44%, the burn rate is 14.4x. If that rate persists for one hour, the service consumes roughly 2% of the 30-day cycle's error budget:

\[
14.4 \times \frac{1\text{ hour}}{30 \times 24\text{ hours}} = 2\%
\]

A high burn rate over a short interval can signal an incident rapidly exhausting the error budget. A lower but sustained burn rate can indicate persistent service quality degradation. Therefore, SLO alerting commonly combines a **short window** to detect rapid changes and a **long window** to confirm meaningful impact. Commonly referenced starting points for a 30-day SLO include a 14.4x burn rate on a 5-minute/1-hour window pair, or 6x on a 30-minute/6-hour pair. These are design starting points, not thresholds to apply mechanically to every service.

When selecting thresholds, clearly define:

1. Which SLI represents user experience and which requests count in the denominator.
2. Which service, business flow, or user group the SLO applies to.
3. What error budget burn rate is fast enough to require immediate response.
4. Which short and long windows filter transient noise while still catching incidents in time.

Do not page merely because a metric briefly crosses an SLO over a small sample. Confirm sufficient traffic volume, use appropriate measurement windows, and check whether the signal reflects real impact. For catastrophic failures such as complete loss of payment capability or data corruption, faster direct detection thresholds may be needed instead of waiting for burn rate to accumulate.

## 4. Mapping Severity to Required Action

Severity levels should describe impact and response deadlines, not simply the technical name of a failing component. A reference classification:

| Level | Typical Conditions | Handling |
|---|---|---|
| P1 – Critical | Core service down or broadly degraded; data at risk of loss/corruption; many users unable to complete critical flows | Page the accountable team immediately; coordinate incident response per procedure |
| P2 – High | Limited impact that is growing, no suitable workaround, or approaching a business deadline | Page on-call if action is required during the current shift; assess scope and trend |
| P3 – Normal | Minor, stable anomaly or degradation; off-hours intervention not yet needed | Create a ticket or business-hours notification; monitor on dashboard |
| P4 – Informational | Operational event, state change, or diagnostic signal | Log or display on dashboard |

Level names and acknowledgment deadlines must match your organization's on-call policy. Do not assign P1 simply because an important host turns red; check whether the service has redundancy, whether users are affected, and whether urgent action is needed.

## 5. Setting Thresholds for Reliable Alerting

A good paging condition specifies the signal, scope, evaluation window, and confirmation criteria. When designing, consider the following principles:

- **Prioritize user-facing symptoms:** failed transaction rates or API latency are usually more directly meaningful than CPU, memory, or restart counts. Only page on infrastructure causes when they indicate current or imminent impact.
- **Use appropriate windows and sustain durations:** an error spike lasting a few seconds may self-recover; sustained or accelerating errors must be caught. For severe incidents, avoid long wait times that delay response.
- **Check sample volume:** set minimum request counts or an independent confirmation signal to avoid paging on very low traffic.
- **Avoid masking affected segments:** slice by region, tenant, version, or business flow when aggregate metrics can dilute localized incidents.
- **Include hysteresis:** use separate recovery thresholds or stabilization intervals so alerts do not flap around the boundary.
- **Attach context:** alerts should specify the service, environment, affected region, severity, relevant SLI/SLO, owner, and runbook link.

Illustrative logic for a critical transaction service:

```text
PAGE when:
  burn_rate_5m_window >= 14.4
  AND burn_rate_1h_window >= 14.4
  AND valid_request_count >= minimum_sample_threshold
  AND service_environment == production

Severity: P1 or P2 depending on impact scope
Recipient: service-owning team on the on-call schedule
Context: violated SLI, affected region/flow, dashboard and runbook links
```

The numbers in the example only illustrate how multiple conditions combine. Tune them based on the SLO, traffic, criticality, and response time the service actually requires.

## 6. Examples of Page vs. No-Page Decisions

| Situation | Decision | Reason |
|---|---|---|
| Payment failure rate surges across multiple regions and SLO burn rate crosses threshold rapidly | Page | Core business flow is impacted; immediate mitigation can limit damage |
| One replica restarts while remaining replicas are healthy; latency and success rates remain normal | Do not page | An observable event occurred, but there is no evidence of user impact or need for immediate intervention |
| CPU briefly hits 95% while the service retains capacity and SLIs remain healthy | Do not page on CPU alone | Resource signal; track trends or pair with capacity exhaustion and service degradation indicators |
| Age of oldest job in queue increases steadily and is about to breach committed processing SLA | Page if immediate intervention is needed | Queue delay reflects risk of missing a business deadline; job count alone may be inconclusive |
| One synthetic check fails at a single probe while other probes and live traffic remain normal | Verify or low-severity alert | May be a probe-specific issue; require repeated checks or independent signals before waking on-call |

These examples show that the same metric can lead to different decisions depending on redundancy, impact scope, duration, and actionability. The goal is to detect user-meaningful incidents, not to keep every chart permanently green.

## 7. Validating a Paging Condition Before On-Call Rollout

Before enabling paging for a new alert, confirm the following:

- [ ] The threatened user experience or service objective is clearly described.
- [ ] Measurable thresholds, evaluation windows, and confirmation criteria fit the traffic profile.
- [ ] There is a clear reason immediate response is needed; waiting until next business hours would increase risk or impact.
- [ ] Recipients have authority and capability to execute mitigation steps.
- [ ] An owning team, severity level, and suitable runbook are in place.
- [ ] Real incidents can be distinguished from measurement errors, maintenance, or redundant-component failovers.
- [ ] Recovery criteria exist so the page closes once the service stabilizes.

After rollout, track off-hours page count, non-actionable page ratio, acknowledgment time, and time to mitigate. If on-call engineers frequently receive pages without clear actions, revisit thresholds, SLIs, scope, or severity. If user-facing incidents occur without paging, identify which signal missed the impact and refine detection conditions.

A solid strategy wakes the right people at the right time with enough information to begin acting. The core criteria are always user impact, how rapidly risk is escalating, and the value of human intervention at that exact moment.
