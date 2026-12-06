# Clearly State What Is Failing and Who Is Affected

In **DEVOPS_ALERTING_STRATEGY**, a good alert notification helps the recipient quickly understand what is happening, which part of the service is affected, and which users are experiencing issues. The on-call engineer needs enough context to decide the urgency level, select the appropriate dashboard or runbook, and start taking action without having to guess what a metric means.

An actionable notification must describe the **observed symptom**, the **evidence-backed impact scope**, and the **next step for the recipient**. Do not turn a cause hypothesis into fact, do not speculate on the number of affected users without data, and do not include personal information in page content.

## 1. Four Questions a Notification Must Answer

When receiving an alert, the on-call engineer should be able to answer the following four questions just by reading the title and description:

1. **What is failing?** State the concrete symptom, such as increased 5xx request rate, payment timeouts, p99 latency exceeding the SLO, or increasing age of the oldest message in a queue.
2. **Who or which flow is affected?** State the service, feature, region, endpoint, tenant, or user group with evidence of impact.
3. **What is the severity and scale?** State the severity, rate, count, duration, trend, and measurement window so the on-call engineer understands the urgency.
4. **What should the recipient do next?** State the owner, dashboard, runbook, related incident, or first verification action.

A notification does not need to contain every investigation detail. It needs to provide enough data to guide the response and point to deeper sources of information.

## 2. Describe Symptoms, Do Not Assert Unverified Causes

Alerts are usually triggered by a signal: increased error rate, high latency, large queue backlog, pod restarts, or an SLO burn rate exceeding a threshold. That signal is what the system has observed; the root cause may not yet be clear.

Write according to this structure:

**[Symptom] + [service/target] + [scope] + [current value and threshold] + [time window].**

Good example:

> The HTTP 5xx request rate for production checkout in ap-southeast increased to 8.2% over the last 5 minutes, exceeding the 5% alert threshold.

Inaccurate example:

> Database failure caused checkout to go down.

The second example asserts the database as the cause when the alert may only measure the 5xx rate. Without evidence, describe the symptom and mention the dependency under inspection as a hypothesis:

> Checkout is returning 5xx at 8.2%. Database latency increased simultaneously; verify whether this dependency is related.

Distinguish three types of content:

- **Observed:** metric values, endpoint status, failed transaction counts, timestamps, and recorded regions.
- **Verified:** a cause or dependency confirmed through logs, traces, deployment changes, or reproduction tests.
- **Hypothesis:** a possibility requiring further investigation, which must be explicitly marked as unconfirmed.

Do not write “entire system down” if only one endpoint or one region is failing. Use precise scope terms such as “partial”, “region X”, “endpoint Y”, or “scope not yet determined”.

## 3. Identify Who Is Affected

“Who is affected” can refer to users, customer segments, business flows, or operations teams. Describe it at the level of detail that the data supports.

| Impact dimension | Information to include | Example |
|---|---|---|
| Service/feature | Service, API, endpoint, business capability | Checkout API, login, search |
| Deployment scope | Region, zone, cluster, or site | ap-southeast-1, cluster `prod-a` |
| User group | Measured tenant, account tier, channel, or segment | Enterprise tenants, mobile users |
| Traffic scope | Request ratio, transaction count, or session count | 8.2% of checkout requests returning 5xx |
| Business flow | Which step in the journey cannot complete | Users can create orders but cannot pay |
| Owning team | Group responsible for handling | Commerce On-call, Platform On-call |

Prefer expressing impact in terms of user behavior. “Queue depth increased to 50,000” is a technical signal; “payment events are queued for processing, oldest job delayed by 12 minutes against a 2-minute target” explains the business consequence much more clearly.

### Quantifying Impact Scope

When data is available, provide both the ratio and the absolute count:

- 8.2% out of 120,000 requests in 5 minutes, corresponding to roughly 9,840 failed requests if the ratio and denominator share the same scope.
- 37 tenants had at least one failed transaction in the affected region.
- 3 out of 5 regions are reporting errors; the remaining two regions are serving normally.

The numbers above are illustrative examples. In actual calculations, you must use the same filters, counting units, and time windows. Do not multiply a ratio from one metric set by the traffic from a different set. If there is no reliable data to determine the number of users, state clearly “affected user count not yet determined” and provide the available signals.

Do not include emails, phone numbers, access tokens, session IDs, or personally identifiable data in a page. Use aggregated figures, approved internal tenant IDs, or links to access-controlled systems.

## 4. Describe Severity Using Impact and Response Timeframes

Severity should help recipients understand how quickly they must react. Do not assign severity based solely on a metric name or CPU level.

| Reference level | Impact description | Expected response |
|---|---|---|
| P1 – Critical | Core functionality down broadly, data at risk of loss/corruption, or many users unable to complete critical transactions | Page immediately, acknowledge, and begin incident response procedures |
| P2 – High | A significant subset of users or one region is notably impacted, scope is growing, or a business deadline is about to be breached | On-call team evaluates and mitigates within the shift |
| P3 – Normal | Limited degradation, a workaround exists, and off-hours intervention is not yet needed | Create a ticket or notify during business hours |
| P4 – Informational | Operational event or signal for tracking with no clear impact yet | Dashboard/log or informational channel |

P1–P4 levels are only examples. Organizations need to use agreed-upon severity definitions and ACK timeframes. If the impact scope is not yet known, state that in the description and direct the on-call engineer to the verification step, rather than automatically raising or lowering severity based on guesswork.

## 5. Recommended Notification Structure

A page notification should contain the following fields:

| Field | Content | Purpose |
|---|---|---|
| Title/summary | Symptom + service + primary scope | Immediately identify the incident type |
| Severity | P1/P2/P3 or equivalent label | Decide response level |
| Service/environment | Service, production/staging, and region | Locate scope |
| Impact | Affected users, tenants, transactions, or flows | Understand consequences |
| Evidence | Current value, threshold, denominator, window, and trend | Assess confidence level |
| Started/observed at | Start time or first detected time, with timezone | Build timeline |
| Owner/route | Owning team or on-call schedule | Clarify responsibility |
| Action | First verification or mitigation step | Begin handling |
| Links | Dashboard, logs/traces, runbook, incident | Expand investigation |

The title should be short, readable on a phone screen, and not dependent on a long annotation. The description can contain additional scope, metrics, and instructions. Use stable labels for routing/grouping; use annotations for variable content such as metric values, timestamps, or interpretations.

## 6. Complete Notification Content Examples

### Example A: Checkout error rate increase

```text
[P1] Checkout: 5xx request rate elevated in ap-southeast-1

Service: checkout
Environment: production
Severity: P1 - page
Started: 2026-12-01 10:03 UTC

What is failing:
HTTP 5xx request rate reached 8.2% over the last 5 minutes,
exceeding the 5% threshold while the alert condition has persisted for 3 minutes.

Who is affected:
Checkout requests in ap-southeast-1. Approximately 9,840/120,000
requests in the measurement window returned 5xx. Unique user count
is not yet determined.

Next action:
Check error distribution by endpoint and release; verify payment
capability with a test transaction per the runbook.

Owner: Commerce On-call
Dashboard: <dashboard-link>
Runbook: <runbook-link>
Incident: <incident-link>
```

### Example B: Transaction processing queue delayed

```text
[P2] Payment worker: oldest message age exceeds target

Service: payment-worker
Environment: production
Severity: P2 - high
Observed: 2026-12-01 10:15 UTC

What is failing:
The oldest message in the payment-processing queue has waited 12 minutes,
exceeding the 2-minute processing target for 10 consecutive minutes.

Who is affected:
Asynchronous payment transactions awaiting processing. There are 3,200 messages
in the backlog; 420 messages have waited more than 5 minutes.

Next action:
Check consumer throughput, dependency errors, and backlog growth rate.

Owner: Payments On-call
Dashboard: <dashboard-link>
Runbook: <runbook-link>
```

### Example C: Affected users not yet determined

```text
[P2] Search API: p99 latency exceeds SLO in one region

What is failing:
p99 latency reached 1.8 s, exceeding the 800 ms SLO for 15 minutes.

Who is affected:
Search API in eu-west. There is not yet reliable enough telemetry to determine
the number of affected users or tenants.

Next action:
Verify request volume, latency distribution by endpoint, and dependency
health before concluding the impact scope.
```

Example C is still useful even without user counts. It clearly states what is known, the data limitations, and the next step to determine impact.

## 7. Writing Summary and Description in Prometheus Alert Rules

In Prometheus, labels are typically used for routing, grouping, and alert identification. Annotations are used for human-readable content. For example:

```yaml
groups:
- name: checkout-alerts
  rules:
  - alert: CheckoutHigh5xxRate
    expr: |
      (
        sum by (region) (rate(http_requests_total{
          service="checkout",
          environment="production",
          status=~"5.."
        }[5m]))
        /
        sum by (region) (rate(http_requests_total{
          service="checkout",
          environment="production"
        }[5m]))
      ) > 0.05
    for: 3m
    labels:
      severity: page
      service: checkout
      team: commerce
    annotations:
      summary: "Checkout 5xx rate high in {{ $labels.region }}"
      description: >-
        Current 5xx request rate is {{ $value | humanizePercentage }}
        over a 5-minute window, exceeding the 5% threshold. Verify checkout
        endpoints and transactions in this region.
      runbook_url: "https://runbooks.example.invalid/checkout-5xx"
```

The expression above illustrates keeping the `region` label so the notification indicates the affected region. Verify that the metric has the labels `service`, `environment`, `status`, and `region` as in the example; replace with actual metric names. If the denominator is 0 or the metric has no data, handle no-data separately instead of letting the annotation give the impression that a rate was measured.

Do not put continuously changing values such as request ID, timestamp, or metric value into labels. They can create a new fingerprint on every evaluation, increasing alert volume and breaking grouping. Put those values into annotations when they need to be displayed.

## 8. Choosing Appropriate Detail for the Recipient

A notification may be sent to multiple roles: primary on-call, incident commander, platform team, service manager, or an informational channel. Not everyone needs the same level of detail.

- **Primary on-call:** needs symptom, scope, severity, first investigation step, and runbook.
- **Incident commander:** needs overall impact, trend, participating teams, decisions, and blockers.
- **Dependent teams:** need the relevant endpoint/API or dependency, timestamp, evidence, and coordination actions.
- **Broad informational channels:** need a summary of verified impact, current status, and next update time; no detailed technical logs required.

If the same alert is routed to multiple groups, you can use a shared template with a clear summary/impact/action section, then add receiver-specific details. Do not send raw logs, long stack traces, or the entire label set in the initial page; include links to detailed investigation views.

## 9. Avoiding Ambiguous and Noisy Content

Common content mistakes:

| Poor content | Problem | Better wording |
|---|---|---|
| `CPUHigh` | Does not state service, scope, or impact | `Checkout CPU 95% in prod-a; request latency has not breached SLO` |
| `Service down` | Does not state which service or where | `Login API unresponsive in ap-southeast-1 for 3 minutes` |
| `Database caused checkout outage` | Asserts an unverified cause | `Checkout 5xx increasing; database latency simultaneously high, verifying` |
| `Many users affected` | No specific metrics or scope | `12/40 tenants have failed transactions; unique user count has no data yet` |
| `Please investigate` | No guidance on first step | `Check error breakdown by release and dependency in the dashboard` |
| Repeating entire logs or stack traces | Hard to read on paging devices | State the primary error and attach filtered log/trace links |

Do not use notifications to blame individuals or teams. Describe system behavior, evidence, and impact; determining root cause must rely on investigation.

## 10. When Exactly Who Is Affected Is Not Yet Known

Not every service has user or tenant telemetry. In that case, the notification must still be honest and useful:

1. State the observable scope: service, endpoint, region, cluster, or technical flow.
2. State the limitation: no unique user count yet, no tenant breakdown, or insufficient traffic sample.
3. State substitute signals: failed request rate, transaction count, synthetic checks, or queue age.
4. Assign a verification step: check the gateway, sanitized access logs, tracing, or business dashboards.
5. Update the notification/incident once more reliable numbers are available.

Avoid turning “no user data” into “no users affected”. Lack of evidence does not mean lack of impact.

## 11. Pre-Page Content Verification

Before putting an alert onto an on-call schedule, confirm:

- [ ] Summary clearly states the symptom and the related service or feature.
- [ ] Environment and region/endpoint/tenant scope are specified when data exists.
- [ ] Impact describes who or which flow is affected; unknowns are explicitly stated.
- [ ] Count, ratio, denominator, threshold, and time window share the same measurement scope.
- [ ] Severity reflects impact level and response timeframe.
- [ ] Content distinguishes observed facts from cause hypotheses.
- [ ] There is a first action step suited to the recipient.
- [ ] Accessible owner, dashboard, and runbook are included.
- [ ] Labels are stable for routing/grouping; variable data resides in annotations.
- [ ] No personal data, secrets, tokens, or sensitive logs are included.
- [ ] Content is easy to read on a phone and does not rely on color.

## 12. Measuring Notification Content Quality

After deployment, review notification quality based on operational outcomes:

- **Time to understand:** how long it takes the on-call engineer to identify the symptom and scope.
- **Time to acknowledge:** time from page to ACK; must be read alongside alert accuracy and usefulness.
- **Time to first action:** time from page to the first investigation or mitigation action.
- **Misrouting rate:** percentage of alerts sent to the wrong team due to missing or incorrect owner/service labels.
- **Unclear-impact rate:** percentage of incidents where scope could not be determined at the start due to missing context in the notification.
- **Actionability feedback:** on-call feedback on whether summary, impact, links, and next action are helpful enough.

If on-call engineers frequently have to open multiple dashboards just to know which service is affected, add service/region/operation to the summary or description. If a notification lists many details yet still fails to aid decision-making, prioritize impact signals, remove less relevant data, and improve the runbook.

A good notification does not need to predict the root cause ahead of time. It needs to accurately state what the system is observing, define the impact scope within data limits, clearly note what is unknown, and guide the on-call engineer to the right action. That way, operational alerting helps teams respond quickly and protect user experience.
