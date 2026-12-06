# Distinguishing Observed Facts from Cause Hypotheses

An alert notification must help the on-call engineer understand what has been observed and what should be checked next. When a notification states “database failed” while available data only shows rising request timeouts, recipients may pursue the wrong investigation path and overlook another cause. A good notification separates **evidence-backed facts** from **hypotheses requiring verification**. This keeps incident response accurate, transparent, and easy to coordinate across teams.

In **DEVOPS_ALERTING_STRATEGY**, notification content is part of actionable alerting based on service health signals, SLOs, and user impact levels. Notifications need to state the symptom, scope, start time, measurement window, observed value, threshold, and first action. If there is a plausible cause, mark it clearly as a hypothesis, state the supporting evidence, and give the verification method. Never turn speculation into a conclusion just to make a notification sound definitive.

## Learning Objectives

After this lesson, you can:

1. Distinguish observed facts, impact interpretations, cause hypotheses, and confirmed causes.
2. Write alert content grounded in metrics, SLI/SLOs, logs, traces, and synthetic checks.
3. Explicitly state scope, timestamps, evaluation windows, current values, and evidence sources.
4. Present hypotheses conditionally, accompanied by executable verification steps.
5. Avoid asserting causes or impacts beyond what current data supports.
6. Test notification templates to ensure information is accurate, useful, and not misleading.

## 1. Four Layers of Information in a Notification

When reading an alert, the on-call engineer needs to distinguish four layers of information:

| Information layer | Meaning | Example |
|---|---|---|
| **Observed fact** | Value or event directly recorded by telemetry or a check | HTTP 5xx ratio is 4.2% over a 5-minute window; synthetic checkout from region A failed 3 consecutive times |
| **Interpretation/impact** | Meaning inferred from facts and service definitions | Error ratio exceeds the SLO threshold; users sending checkout requests through region A may encounter errors |
| **Cause hypothesis** | A plausible explanation that has not yet been verified | A recent change in the payment adapter may be related to increased timeouts |
| **Confirmed cause** | A conclusion backed by strong investigation evidence and confirmed by responders | Traces and logs show failing requests timing out at the payment adapter after a specific release |

Not every alert needs to include a hypothesis. Facts and impact are usually enough for the on-call engineer to begin. If you include a hypothesis, label it clearly as “possibility to verify”, “initial hypothesis”, or “unconfirmed”. Only use the phrase “confirmed cause” after investigation yields supporting evidence.

## 2. Observed Facts Must Be Verifiable

A good fact states what was measured, where it was measured, and over what time range. For example, “high latency” is too vague. A verifiable statement is:

> p95 of `checkout_submit` in production/region-a is 820 ms over the 5-minute window ending at 10:42 UTC; the SLO target is 300 ms.

This sentence tells you:

- Indicator: p95 latency.
- Operation: `checkout_submit`.
- Environment and scope: production, region-a.
- Window: 5 minutes.
- End time: 10:42 UTC.
- Value and threshold: 820 ms compared against 300 ms.

Recipients can open the right dashboard and verify the number. If using slow request ratio or burn rate, state the corresponding definition, e.g., “2.4% of requests exceed 300 ms; SLO allowed bad ratio is 1%; 5-minute burn rate is 2.4x”.

### Recommended Components of an Observed Fact

| Component | Question to answer |
|---|---|
| Signal name | Which metric, SLI, or event is being measured? |
| Value | What is the current value and unit? |
| Comparison condition | Which threshold, baseline, or target was breached? |
| Scope | Which service, environment, region, operation, or version? |
| Window | Over how long was the data aggregated? |
| Timestamp | When did the condition start or when was it last observed? |
| Source | Which dashboard, query, synthetic check, log, or trace verifies it? |

Not every field has to appear in the title. However, the description or links must provide enough information for the on-call engineer to verify without guessing.

## 3. Separating Facts from Impact Interpretations

Technical facts do not always directly prove user impact. For example, 95% CPU is a resource fact. It can be a risk signal, but it is not enough to conclude users are experiencing errors. Conversely, failed transaction rate is closer to user experience if the SLI properly defines valid transactions.

Use phrasing proportional to the evidence:

| Fact | Appropriate interpretation | Conclusion beyond evidence |
|---|---|---|
| One pod's CPU is at 95% for 3 minutes | Pod CPU usage is high; check throttling and related latency | “All users cannot use the service” |
| HTTP 5xx rate increased from 0.2% to 4.2% | A portion of requests is failing more than baseline | “Database is down” |
| p95 latency increased to 820 ms, SLO is 300 ms | Latency for the measured request group exceeds target | “Payment provider is the cause” |
| Synthetic check failed from region A | The tested journey did not complete from the region A probe | “All customers in region A are affected” |
| Queue age exceeds 10 minutes | Jobs are waiting longer than target for processing | “Workers have stopped” without checking worker status |

When an SLI represents a user journey, describe impact strictly within that SLI's scope. If only infrastructure telemetry is available, state the risk or symptom and clearly note that user impact is not yet confirmed.

## 4. Do Not Turn Correlation into Causation

Multiple signals can change at the same time without a causal relationship. Database latency rising at the same time as API error rate does not by itself prove the database caused the API errors. A deployment right before an incident is a useful investigation lead, but chronological order is not enough to conclude the release caused the outage.

The following statements show different levels of certainty:

- **Fact:** “Error rate rose to 4.2% after 10:35 UTC.”
- **Correlation observation:** “Error rate rose during the same timeframe as the version 2.8.1 deployment.”
- **Hypothesis:** “Deployment 2.8.1 may be related; compare error rate by version and inspect traces.”
- **Confirmed conclusion:** “After rolling back 2.8.1, error rate returned to baseline; traces and logs from this version showed a config parsing error. The checkout team confirmed this as the root cause.”

Initial alert notifications usually contain only facts and one or two investigation leads. Cause conclusions belong to the investigation process and incident updates, not as a prerequisite to fire an alert.

## 5. Presenting Hypotheses Helpfully

A hypothesis is only useful if it helps the on-call engineer choose the next verification step. Avoid long lists of possible causes with no supporting evidence or priority order.

A hypothesis should have three parts:

1. **Possibility:** what might explain the symptom?
2. **Supporting evidence:** which data makes this possibility worth checking?
3. **Verification step:** which query, dashboard, log, trace, or check can confirm or refute it?

Example:

> Hypothesis to verify: timeouts may be related to the payment adapter. In the same window, timeout rate on this dependency rose from 0.3% to 6.1%. Inspect traces of failed requests and the dependency dashboard before deciding to rollback or escalate.

This is far better than “Payment adapter is broken”. It explains why it should be checked without asserting something unproven.

If no evidence suggests a cause yet, write “Cause not yet identified; start with the runbook to inspect SLI, recent deployments, and dependencies”. An honest notification about unknowns can still be very helpful if it clearly points to the next step.

## 6. Actionable Notification Structure

A page notification should help the on-call engineer quickly answer: what is happening, where, since when, how severe, with what evidence, and where to start.

You can use the following structure:

| Field | Content |
|---|---|
| `summary` | Primary symptom, service, and brief scope |
| `severity` | Response level determined by rule/policy |
| `observed` | Measured value, threshold, and unit |
| `window` | Evaluation window and end timestamp |
| `scope` | Affected environment, region, operation, version, or group |
| `impact` | Confirmed impact or potential risk, clearly noting certainty level |
| `hypothesis` | Initial hypothesis, if any, with evidence and verification method |
| `next_action` | First step the on-call engineer should take |
| `links` | Dashboard, query, runbook, and incident if one exists |

Do not cram every field into a long title. Place a concise summary at the top, and put details into the description or expanded section of the notification. The most critical information must display clearly on mobile devices and in on-call channels.

## 7. Poor Notifications vs. Improved Versions

### Example 1: Asserting cause prematurely

**Poor**

> Database failed causing checkout to go down. Restart the database immediately.

Problem: initial data may only show rising timeout rates. This statement concludes the cause and recommends a risky operation without verification.

**Better**

> **Checkout: request timeout rate elevated.** In production/region-a, 4.2% of checkout requests timed out in the last 5 minutes, compared to a 0.3% baseline. Impact on transactions is under verification. Hypothesis to verify: database connection wait may have increased. Open the connection pool dashboard and traces of failed requests per the runbook before making system changes.

### Example 2: Stating only a number without scope

**Poor**

> High latency: 2.1.

Problem: missing unit, percentile, service, window, and comparison target.

**Better**

> **Checkout API p95 exceeds target.** p95 is 2.1 seconds over the 5-minute window ending at 10:42 UTC; `checkout_submit` SLO is 300 ms. Scope: production, region-b. Open the latency dashboard and slow sample traces; check dependencies and recent deployment changes.

### Example 3: Interpreting impact too broadly

**Poor**

> All customers cannot pay.

Problem: the rule only measures synthetic checks from one region, so it cannot conclude all customers are affected.

**Better**

> **Synthetic checkout failing from region-a.** Three consecutive checks failed to complete the payment journey over the last 2 minutes. Actual customer impact scope is not yet confirmed. Check checkout SLI by region and compare with synthetic checks from region-b.

## 8. Prometheus Example: Annotations Record Facts, Not Unverified Causes

Prometheus alert rules can inject observed values into annotations via templates. Labels hold identity and routing attributes; annotations describe the condition that occurred.

```yaml
groups:
  - name: checkout-notifications
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum by (service, environment, region) (
            rate(http_server_requests_total{
              service="checkout",
              environment="production",
              outcome="bad"
            }[5m])
          )
          /
          sum by (service, environment, region) (
            rate(http_server_requests_total{
              service="checkout",
              environment="production"
            }[5m])
          ) > 0.02
        for: 3m
        labels:
          team: commerce-platform
          service: checkout
          environment: production
          severity: page
        annotations:
          summary: "Checkout error request ratio exceeds 2% in {{ $labels.region }}"
          description: >-
            Observed fact: error ratio is {{ $value | humanizePercentage }}
            over a 5-minute window; the condition has persisted for at least 3 minutes.
            Scope: service={{ $labels.service }},
            environment={{ $labels.environment }}, region={{ $labels.region }}.
            Cause is not yet confirmed. Inspect the SLI dashboard,
            failed request traces, and dependencies per the runbook.
          runbook_url: "<checkout-error-runbook>"
          dashboard_url: "<checkout-sli-dashboard>"
```

In this example, the expression determines the error request ratio. The annotation states the value computed by the rule and the scope from labels. The text clearly notes that the cause is unconfirmed and points to investigation steps. Do not add labels like `suspected_cause="database"` if that is only speculation; such information belongs in the description and requires evidence.

This is an illustrative configuration. Ensure the `outcome` metric classifies requests accurately, aggregations preserve the expected labels, the route to `commerce-platform` exists, and runbook/dashboard links are replaced with real resources.

## 9. Facts Change Over Time and Notifications Repeat

Metric values in annotations can change across evaluation cycles. For instance, the error ratio may climb from 2.1% to 4.8% while the alert stays firing. This is a factual update on the same condition, not proof that the root cause changed.

When using Alertmanager, understand grouping and notification timing. A notification group can contain multiple related alerts; template content should clearly show which alerts are firing, which service/region is affected, and which value belongs to each alert. Do not merge multiple values into one sentence such that recipients cannot tell which instance a number belongs to.

Practical principles:

- Use stable labels to identify service, environment, team, and severity.
- Use annotations for observed values, timestamps, descriptions, and links.
- When sending a group of multiple alerts, iterate over each alert and display that specific alert's labels/annotations.
- Do not treat alerts appearing in the same group as proof that they share a root cause.
- When updates arrive, distinguish new facts from new hypotheses; do not promote a hypothesis to a conclusion automatically.

## 10. Writing Impact Proportional to Evidence

Impact should be expressed across three tiers:

| Level | How to phrase | Example |
|---|---|---|
| Confirmed via SLI or user checks | Use affirmative statements within the measured scope | “1.8% of valid checkout requests failed in 5 minutes” |
| Indirect indications | Use “may”, “at risk of”, “under verification” | “Rising queue age may delay order confirmation” |
| No evidence of user experience impact yet | State technical symptom and what is unknown | “Worker CPU reached 95%; SLI impact not yet confirmed” |

Avoid absolute words like “all”, “complete outage”, or “data loss” if data does not prove that scope. If a check runs from only one location, state that location. If a dashboard only has service-wide figures, do not conclude a specific user group is affected.

## 11. Managing Hypotheses During Investigation

Initial hypotheses can change as more evidence emerges. Record status and verification sources in the incident timeline or incident management system.

A simple tracking table:

| Hypothesis | Current evidence | Evidence to look for | Status |
|---|---|---|---|
| Payment adapter timeouts | Per-dependency timeouts rose simultaneously with API errors | Trace spans and provider dashboard by region | Unverified |
| New deployment causing errors | Errors began after a version was deployed | Compare error ratio by version; test rollback per procedure | Investigating |
| Database connection pool exhausted | Connection wait rose in the same window | Pool saturation, rejected connections, and query traces | Unverified |

Move to “confirmed” only when evidence is strong enough—such as reproducible behavior, isolating the faulty component, or a controlled remediation eliminating the symptom backed by independent data. A single correlation or a rollback coinciding with recovery is not necessarily enough to conclude root cause.

Alert notifications do not need to carry the entire hypothesis table. Mention only the top-priority hypothesis and link to the incident timeline where teams update evidence.

## 12. Content Differences by Alert Level

Urgency determines required length and detail, but does not change the requirement to separate facts from hypotheses.

| Notification type | Priority content |
|---|---|
| **Page** | Symptom, scope, value/threshold, timestamp, known impact, first action, and runbook |
| **Ticket** | Trend, duration, baseline, risk if ongoing, owner, and due date |
| **Dashboard/event** | Detailed data, segmentation, sources, and context for analysis |
| **Incident update** | New facts, verified impact, hypotheses under investigation, decisions, and next steps |

Pages must be short so the on-call engineer can act quickly. Tickets can include longer trends and prioritization rationale. Incident updates must clearly show what changed since the previous update.

## 13. Common Content Mistakes

| Mistake | Why it hurts | How to improve |
|---|---|---|
| Calling a hypothesis the root cause | Misleads investigation and erodes trust | Label hypotheses, state evidence and verification step |
| Writing only “metric breached threshold” | On-call lacks value, window, and scope | Display current value, threshold, unit, and time window |
| Claiming all users are affected from one synthetic check | Exaggerates incident scope | State check location and verify with segmented SLIs |
| Turning high CPU into a service outage conclusion | Infrastructure metrics do not prove user impact | State the risk and check SLI/latency/errors |
| Listing multiple unsubstantiated causes | Creates noise and slows the first step | State only evidence-backed hypotheses, or state none |
| Missing first action | Recipients must figure out how to start | Attach runbook and a clear verification step |
| Using timestamps without timezones | Hard to align logs and timelines across systems | Use UTC or explicitly state the timezone |
| Grouping alerts into one message and assuming one cause | Grouping is presentation, not proof of causation | Preserve per-alert context and verify relationships via telemetry |

## 14. Testing Notification Content

Testing a rule only confirms the trigger condition; you must also test the content delivered to the on-call engineer. For each alert type, verify:

1. Values at threshold, above threshold, and changing while the alert remains firing.
2. Whether labels have required service, environment, team, severity, and scope.
3. Whether annotations display `$value`, units, windows, and timestamps accurately.
4. That summary does not assert a cause when only symptoms exist.
5. That hypotheses, if present, are clearly marked unconfirmed and include a check step.
6. That impact does not overstate the scope of the SLI or check.
7. That dashboards and runbooks open properly for the right service and environment.
8. That grouped notifications with multiple alerts still display each alert's facts accurately.
9. That templates do not leak tokens, personal data, or sensitive data into notification channels.
10. That an on-call engineer can identify the first step without asking the rule author.

You can use test data or rule tests to trigger representative values. Then inspect the actual rendered notification in a test channel, email, or Alertmanager UI. Do not check only the YAML template; inspect the final output after system rendering.

## 15. Pre-Release Notification Checklist

- [ ] Summary describes observed symptoms without asserting unverified causes.
- [ ] Value, unit, threshold, window, and timestamp are verifiable.
- [ ] Service, environment, region/operation, and scope are clearly stated.
- [ ] Impact is phrased proportionally to the evidence.
- [ ] Hypotheses are clearly marked, with supporting evidence and verification steps.
- [ ] If cause is unknown, notification explicitly states unknown and points to the first investigation step.
- [ ] Appropriate owner, route, dashboard, and runbook are included.
- [ ] Grouped notifications do not mix up facts across multiple alerts.
- [ ] Templates are tested with realistic values and do not leak sensitive data.
- [ ] On-call engineers can start handling using the information in the notification.

## Conclusion

Alert notifications must distinguish what telemetry has proven from what operations teams are speculating. Observed facts require values, units, scope, windows, timestamps, and verifiable sources. Impact interpretations must stay within the scope of the SLI or check. Cause hypotheses must be labeled as unconfirmed, paired with evidence and a verification step. When content is honest, contextualized, and points to a clear first action, alerts help on-call engineers investigate rapidly without being misled by unsubstantiated conclusions.
