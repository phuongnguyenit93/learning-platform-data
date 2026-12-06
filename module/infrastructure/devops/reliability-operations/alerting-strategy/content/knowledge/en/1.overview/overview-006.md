# Distinguishing Symptom-Based and Cause-Based Alerts

In an operational alerting strategy, a good alert must help the on-call team understand what problem a service is experiencing and what to do next. Within `DEVOPS_ALERTING_STRATEGY`, the goal is to design actionable alerts based on service health signals, SLOs, and user impact. Therefore, before picking thresholds or notification channels, distinguish two questions:

- **Symptom:** What problem are users or business flows experiencing?
- **Cause:** Which component or technical condition might be causing that problem?

These two perspectives complement each other. Symptom-based alerts indicate the level of impact and help decide whether an urgent response is required. Cause-based alerts help isolate, diagnose, and fix the source of failure. Good designs usually use both, while assigning them different roles and priority levels.

## 1. Symptom-Based Alerts

A symptom-based alert fires when the observable behavior of a service degrades. Signals usually come from the user's perspective or from Service Level Indicators (SLIs), such as:

- Failed request rates or incomplete transactions increase.
- p95 or p99 latency exceeds targets for a sustained period.
- Request success rate drops below the SLO threshold.
- A critical business flow, such as login or checkout, cannot complete.
- Error budget burn rate rises fast enough to risk an SLO breach.

This alert type answers the question **"is the service doing well at what users need?"**. It does not need to know the cause upfront. A service might return errors due to a slow database, a faulty deployment, unstable networking, or a failing external dependency. Regardless of the cause, if users are affected, the symptom still needs to be detected.

Because they tie directly to impact, symptom-based alerts are usually the best basis for waking up on-call (paging). Severity should reflect user blast radius, SLI degradation, error budget burn rate, and time remaining before impact becomes severe.

Example: the checkout service has an HTTP 5xx response rate exceeding 2% for at least 5 minutes, with high enough traffic for the ratio to be meaningful. This alert states that checkout is failing more than acceptable limits; it does not prematurely conclude whether the database or the application is at fault.

## 2. Cause-Based Alerts

A cause-based alert monitors the internal state of a service, infrastructure, or dependencies that could lead to degradation. Common signals include:

- CPU or memory on a host group approaching limits.
- Database connection pools nearing exhaustion.
- Consumer lag or queued message count rising.
- Container restarts increasing abnormally.
- Disk space running low or certificates nearing expiration.
- A critical dependency experiencing rising timeout rates.

This alert type answers the question **"which technical condition is abnormal and might explain an incident?"**. It is useful for investigation, preventive maintenance, and spotting risks before users notice impact.

However, an abnormal resource metric does not guarantee a service is broken. Short-term high CPU may be normal load; high memory usage may match how the runtime manages heap; queue lag can rise during an expected batch run. Without a concrete action attached, cause alerts easily generate noise and distract on-call.

Only page on-call for cause alerts when there is solid evidence that the condition is about to cause severe impact, there is useful time to respond, and a clear mitigation action exists. Other signals can be sent as lower-severity alerts, turned into tickets, or displayed on dashboards.

## 3. Comparing the Two Alert Types

| Criterion | Symptom-based | Cause-based |
|---|---|---|
| Core question | How are users being impacted? | Which component or condition is abnormal? |
| Signal scope | SLIs, business flows, request outcomes, latency | Resources, processes, dependencies, queues, connections |
| Detection timing | When service quality degrades or SLO is at risk of breach | When a technical factor is abnormal, possibly before or after symptoms |
| Primary role | Confirm impact and determine response level | Isolate, diagnose, and prevent |
| Typical routing | Service-owning team or on-call responsible for user impact | Team owning the relevant component, platform, or dependency |
| Priority | Usually high when user impact is significant | Depends on actionability and risk; not page by default |
| Example | Payment failure rate exceeds threshold | Database connection pool nearly exhausted |

Do not equate these two types with black-box versus white-box monitoring. Symptom alerts can be computed from internal metrics aggregated into SLIs; cause alerts can rely on external probes if the probe measures a specific technical condition. The distinction lies in **the meaning of the alert condition**: whether it describes service impact or a factor that might cause impact.

## 4. Example: Checkout Returning Errors Due to Connection Pool Exhaustion

Suppose users start hitting errors during checkout. Dashboards show HTTP 5xx rates rising; at the same time, database metrics show the connection pool nearing its limit.

Two separate alerts can be created. The Prometheus example below illustrates structure only; metric names, labels, thresholds, and durations must be adjusted to each service's instrumentation, traffic, and actual SLOs.

```yaml
groups:
  - name: checkout-symptoms
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{service="checkout"}[5m]))
          ) > 0.02
          and
          sum(rate(http_requests_total{service="checkout"}[5m])) > 1
        for: 5m
        labels:
          alert_class: symptom
          severity: page
          team: checkout
        annotations:
          summary: "Checkout error rate is high"
          description: "HTTP 5xx rate exceeded 2% while traffic was greater than 1 request/sec."
          runbook: "/runbooks/checkout/high-error-rate"

  - name: checkout-causes
    rules:
      - alert: CheckoutDatabasePoolNearlyExhausted
        expr: |
          max by (service) (
            db_pool_active_connections{service="checkout"}
            /
            db_pool_max_connections{service="checkout"}
          ) > 0.9
        for: 10m
        labels:
          alert_class: cause
          severity: warning
          team: database
        annotations:
          summary: "Checkout connection pool nearly exhausted"
          description: "Active connection ratio exceeded 90% for 10 minutes."
          runbook: "/runbooks/database/connection-pool"
```

In this example:

1. `CheckoutHighErrorRate` is a symptom alert. It reflects the outcome users receive and can be routed to the checkout on-call team.
2. `CheckoutDatabasePoolNearlyExhausted` is a potential cause alert. It helps investigators check connection limits, slow queries, connection leaks, or sudden load spikes.
3. Both alerts may fire together, but the pool-exhaustion alert does not prove it is the sole cause. Check time correlation, logs, traces, and other dependencies before drawing conclusions.

The minimum traffic condition in the example prevents error rates from swinging wildly when there are very few requests. The `1` request/sec threshold is illustrative only. For low-traffic services, you may need longer windows, absolute error counts, synthetic checks, or a more appropriate SLI. Do not let minimum traffic filters hide a critical business flow that naturally runs at low frequency.

## 5. Combining Both Types to Investigate and Respond

A practical operational pattern is letting symptom alerts confirm impact while cause alerts supply clues. When an incident happens, on-call can follow this sequence:

1. **Confirm impact:** check SLIs, SLOs, affected traffic, regions, or user segments.
2. **Determine scope:** see which services, endpoints, or business flows are degraded; identify start time.
3. **Find root-cause clues:** cross-reference resource alerts, dependencies, queues, recent deployments, logs, and traces.
4. **Take action:** use the right runbook to roll back, shed load, scale capacity, restore dependencies, or fix config.
5. **Verify recovery:** monitor symptom alerts and SLIs until service quality returns to target levels.

When configuring Alertmanager, use consistent labels like `service`, `team`, `environment`, and `cluster` to group alerts belonging to the same incident. Use inhibition to suppress lower-severity notifications when a critical impact alert for the same service is active. Inhibition rules must be scoped strictly by service or environment; if too broad, they can hide independent alerts. Alertmanager only reduces or suppresses notifications per rules; it does not replace retaining metrics, logs, traces, and alert states for investigation.

Runbooks for symptom alerts should begin with verifying impact and pointing to SLI/SLO dashboards, then guide through common investigation branches. Runbooks for cause alerts should describe how to inspect specific components, safety preconditions before making changes, and how to confirm resolution. Every alert needs a clear owner; an alert delivered to the right team without actionable steps is still not a useful alert.

## 6. Deciding Which Type a Signal Is and Whether to Page

When designing a new rule, answer these questions in order:

1. Does this condition describe service quality users receive, or the state of a component? If service quality, classify it as a symptom. If component state, classify it as a cause or risk signal.
2. Can this condition be tied to an SLI, SLO, business flow, or specific operational risk? If not, maybe it should just stay a metric on a dashboard.
3. When the alert fires, what concrete action does the recipient take? Who owns that action and where is the runbook?
4. Is there sufficient evidence of impact, persistence, and traffic to avoid paging on short fluctuations?
5. If this is a cause alert, does it warn early enough for the team to act before users are affected? If not, lower its priority or use it only as diagnostic data.
6. Will this alert duplicate notifications from another alert? Can it be grouped or inhibited by the same service and impact level?

Generally, prioritize paging for symptoms with clear impact or concerning error budget burn rates. A cause alert can page when it warns of an imminent risk with severe consequences and a well-defined urgent action, such as disk space running out on a stateful write node. Conversely, high CPU for a few minutes without degradation signs and without an urgent action fits a warning or dashboard better.

Do not combine symptom and cause conditions into a single expression requiring both to be true before firing. If the symptom already appeared while the cause metric is missing, wrong, or uninstrumented, a critical alert could be missed. Detect both signals independently, label them for correlation, and use grouping/inhibition to manage notification volume.

## 7. Common Pitfalls

- **Alerting only on resources:** rising CPU, RAM, or connections do not prove users are impacted. Add SLIs or predictive rules with clear actions.
- **Alerting only on symptoms without clues:** on-call knows the service is failing but lacks dashboards, labels, traces, or runbooks to isolate why. Link diagnostic signals and investigation guides.
- **Paging on every internal anomaly:** too many high-severity alerts reduce the ability to spot real incidents. Page only when there is significant impact or imminent risk needing immediate human intervention.
- **Using thresholds without considering duration and traffic:** a brief spike or a few failed requests at low traffic can create false alerts. Choose appropriate windows, `for`, traffic conditions, and measurement methods.
- **Equating correlation with causation:** two metrics rising together is only a clue. Verify with logs, traces, deployment events, and component checks before concluding.
- **Letting multiple alerts send separately:** grouping, inhibition, and owner-based routing give on-call one contextual group of info instead of scattered notifications.

## 8. Self-Check Before Putting Alerts into Operations

For every rule, be able to clearly explain:

- Is it a symptom alert or a cause alert?
- What do the signal and threshold represent; which SLO or risk do they tie to?
- When it fires, who receives the notification and what do they do first?
- Are the evaluation window, pending duration, and traffic condition appropriate?
- Which dashboards, logs, traces, and runbooks help verify or handle it?
- Has the alert been tested from condition firing through notification delivery to the right destination?

A reliable alerting system needs both perspectives: symptoms to prioritize by user impact, and causes to help operations teams find and fix problems. When every alert has clear meaning, an owner, sensible thresholds, and actionable guidance, on-call can respond fast without drowning in unnecessary anomalies.
