# Displaying Impact Scope, Start Time, and Urgency

Alert recipients often have to make decisions in seconds: who is the incident affecting, when did it start, how severe is it, and what needs to be done immediately. A notification containing only the alert name and a line saying “exceeded threshold” does not provide enough information to make a decision. Good content must show the impact scope, start time and progression, urgency level, and first action; diagnostic details are placed in dashboards and runbooks for the on-call engineer to open when needed.

In DEVOPS_ALERTING_STRATEGY, notifications are the intersection between service health signals, SLOs, and the people responsible for responding. Therefore, content must express user impact in clear language, keep timestamps accurate, and distinguish severity from how fast a response is needed. The goal is for the recipient to understand the situation and start taking action without having to guess the meaning of metrics or technical labels.

## 1. Four Questions a Notification Must Answer

An actionable alert needs to answer four questions in priority order:

1. **What is happening?** State the symptom or degraded business journey, for example “payment success rate dropped”.
2. **Who and what scope are affected?** State the service, environment, region, platform, tenant tier, or user group with evidence of impact; include scale if available.
3. **When did it start and how long has it lasted?** State the start time of the alert/impact by definition, the most recent update time, and the incident age if calculable.
4. **What level of response is needed and what to do next?** State severity, urgency/response target, owning team, first action, and runbook.

The top of the notification should be short enough to read on a phone or paging screen. Detailed information can sit in additional fields, dashboard links, queries, and runbooks. Do not put a long descriptive paragraph at the top that forces the on-call engineer to hunt for severity and impact scope among many lines of text.

## 2. Describing Impact Scope in Business Language

Impact scope describes the subject or capability being affected. It can be expressed across multiple dimensions:

- **Service and journey:** checkout, login, search, sync, or job processing.
- **Environment:** production, staging, or a test cluster; user paging usually applies only to production unless otherwise required.
- **Region or deployment cluster:** country, region, availability zone, cluster, or cell.
- **Channel and platform:** web, Android, iOS, API, batch, or a client version.
- **User group:** all users, a cohort, a service tier, or a tenant group with specific commitments.
- **Dependency:** a payment provider, identity provider, database shard, or network path.

Not every notification needs every dimension. Display only dimensions that have been measured or confirmed. If the affected group is not yet known, write “scope not yet determined” and specify which data is missing; do not extrapolate that all users are affected.

### Stating Impact Scale When Reliable Data Exists

Numbers help the on-call engineer estimate the blast radius:

- Number of failed requests or transactions in the window.
- Total eligible requests in the same window.
- Error rate or failed transaction ratio.
- Number of affected users or tenants if the measurement source is reliable enough and privacy controls are in place.
- Traffic share of the affected cohort.
- Number of regions, cells, or instances showing symptoms.

Always attach a window and unit to every number. “120 errors” does not tell whether that is 120 errors in one minute or in one day. “20% of users” should only be used if the denominator is actually users, not requests. If only requests are measured, write “20% of requests in the last 10 minutes failed”.

Do not sum user counts across potentially overlapping groups; do not treat the number of failing pods as the number of affected users. For estimated data, explicitly mark “estimated” and cite the source. If reliable figures are unavailable, describe the scope qualitatively instead of fabricating false precision.

## 3. Distinguishing Confirmed Scope from Suspected Scope

In the early stages of an incident, scope may be unclear. A regional alert does not prove every user in the region is affected. An error from a payment gateway does not prove all payment transactions are failing.

Use phrasing matched to the level of evidence:

| Evidence level | Appropriate phrasing | Avoid |
|---|---|---|
| Confirmed from SLI or probe | “Payments in region A have a 12% failure rate” | “Payments might be failing” |
| Signs exist but verification needed | “Errors are concentrated in version 2.8.1; verifying user scope” | “All users on version 2.8.1 are failing” |
| Missing segmentation data | “Cohort not yet determined; platform telemetry is missing” | “No users are affected” |
| Only cause signal available | “Database connection pool reached limit; user impact not yet confirmed” | “Checkout is down” |

Distinguish symptoms from causes. The notification title should state the observed impact. Suspected causes can go in the context section and must be labeled as hypotheses until proven.

## 4. Displaying Start Time Accurately

“Started at” can carry multiple meanings. An alerting system needs to distinguish at least:

| Timestamp | Meaning | What to use it for |
|---|---|---|
| `impact_started_at` | Time user impact is determined to have started, if reliable measurement exists | Building the incident timeline and estimating impact duration |
| `condition_started_at` | Time the measurement condition began meeting the threshold | Explaining the alert rule lifecycle |
| `alert_fired_at` | Time the alert transitioned to firing after conditions like `for` | Measuring time from firing to notification |
| `notification_sent_at` | Time the notification was sent to the receiver | Measuring delivery latency |
| `last_updated_at` | Time the notification or alert was last updated | Knowing whether information is fresh |
| `resolved_at` | Time the alert condition was determined to have cleared | Determining whether the alert has recovered per the rule |

Not every system provides all timestamps. If only `alert_fired_at` is available, write “Alert firing since” instead of asserting “Incident started at”. A condition may only be detected after the evaluation window fills or after the `for` duration; impact may have started earlier.

### Time Formatting and Timezones

Store and transmit timestamps in UTC with an explicit offset, for example `2026-12-01T10:02:15Z`. When displaying to on-call engineers, you may convert to local time but must include the timezone label or configure it consistently per recipient. Do not display local time without a timezone because on-call engineers across regions may misread it.

If timestamps come from multiple machines, clocks must be synchronized and the system must know clock skew limits. If a source timestamp lies in the future or is unreliable, show a time-quality warning or omit incident age until valid data is available. Do not compute “lasted 12 minutes” from a potentially skewed timestamp.

### Calculating Incident Age

Incident age can be calculated from the chosen start time to the current time. The notification must specify which milestone the age is calculated from:

```text
Impact started: 10:00 UTC
Alert firing:   10:03 UTC
Notification:   10:03:20 UTC
Updated at:     10:08 UTC
Impact age:     8 minutes (from impact_started_at)
Alert age:      5 minutes (from alert_fired_at)
```

If impact start is not yet determined, write `Impact start: unknown` and `Alert firing: 10:03 UTC`. Do not substitute an unknown milestone with the time the notification was sent.

## 5. Distinguishing Severity, Urgency, and Priority

These three concepts are often collapsed into a single label, yet they answer different questions:

- **Severity:** how large is the impact of the condition on users, the business, or the service?
- **Urgency:** how quickly must a response begin before consequences escalate?
- **Priority:** where does this work rank relative to other tasks, considering severity, urgency, commitments, and resources?

For example, a bug affecting a single high-value payment transaction may have high severity even if it occurred once; it still requires immediate handling because the business consequence is irreversible. A slow memory growth alert may have lower severity but need a prompt ticket to prevent an outage in the coming hours. A telemetry loss alert may not yet prove user impact, yet its urgency is high because the on-call team has lost observability.

If the organization uses P1/P2/P3, define the mapping between priority and severity/urgency. Do not use the same word “Critical” with different meanings across dashboards, pages, and tickets.

### Example Severity Scale

| Level | Typical impact | Typical response |
|---|---|---|
| Critical / SEV1 | Essential journey down broadly, data loss, or severe consequences ongoing | Page immediately, incident commander/owning team responds immediately |
| High / SEV2 | A major region or cohort severely degraded, SLO burning budget rapidly | Page owning team or escalate per policy |
| Medium / SEV3 | Limited degradation, workaround available, no need to wake on-call yet | Priority ticket or handle during business hours |
| Low / SEV4 | Early signal or risk with no confirmed impact yet | Monitor, backlog, or non-waking alert |

These are examples, not a universal standard. Organizations must agree on criteria based on scope, ratio and number of affected users, journey criticality, degradation speed, error budget, contractual obligations, and workaround availability.

## 6. Urgency Must Lead to Action and Response Time

A `severity=critical` label is not enough if the recipient does not know what to do. Each urgency level should be tied to:

- Target recipient: owning service team, primary on-call, secondary on-call, or incident commander.
- Channel: page, phone call, push, ticket, or notification channel.
- Target response time: for example, acknowledge within 5 minutes per internal policy.
- First action: verify impact, inspect dashboard, halt rollout, reroute traffic, or trigger runbook.
- Escalation condition: unacknowledged, no assignee, or expanding impact.

Do not write arbitrary response SLAs in notifications. Use organization-approved targets synchronized with on-call schedules. If no specific target exists, state the action and owner clearly without inventing a deadline.

## 7. Structuring Notifications by Priority

A practical structure can be divided into three layers:

**Title line:** impact name, primary scope, and severity. The on-call engineer can scan it on a lock screen.

**Summary section:** start time, incident age, key metrics, impact scale, confirmation status, and owning team.

**Action/context section:** first step, dashboard, runbook, logs/traces queries, recent changes, and update details.

Example text notification:

```text
[PAGE][HIGH] Checkout: payment failures in ap-southeast

Impact: 12% of eligible transactions failed in the last 10 minutes.
Scope: production / ap-southeast / payment-provider-A.
Scale: 240 errors out of 2,000 transactions; scope confirmed via SLI.
Impact started: 10:00 UTC (estimated from first event breaching threshold).
Alert firing: 10:03 UTC | Alert age: 5 minutes.
Response level: Page checkout-oncall immediately.

First action: check provider status and payment dashboard.
Runbook: https://runbooks.example/checkout-payment
Dashboard: https://grafana.example/d/checkout
```

This example only illustrates presentation. In production, URLs must be real, verified links, timestamps and numbers must come from telemetry sources, and the “estimated” phrasing must accurately reflect the algorithm used to determine impact start.

## 8. Structured Payload Example

A notification should have machine-readable data so multiple receivers can render the same meaning:

```json
{
  "title": "Checkout: payment failure rate elevated",
  "severity": "high",
  "urgency": "immediate",
  "priority": "P1",
  "service": "checkout",
  "environment": "production",
  "impact": {
    "summary": "Payment transactions in ap-southeast are failing",
    "scope": {
      "region": "ap-southeast",
      "provider": "payment-provider-A"
    },
    "status": "confirmed",
    "bad_events": 240,
    "eligible_events": 2000,
    "error_ratio": 0.12,
    "window": "10m"
  },
  "timing": {
    "impact_started_at": "2026-12-01T10:00:00Z",
    "condition_started_at": "2026-12-01T10:01:00Z",
    "alert_fired_at": "2026-12-01T10:03:00Z",
    "notification_sent_at": "2026-12-01T10:03:20Z",
    "last_updated_at": "2026-12-01T10:08:00Z"
  },
  "owner": "checkout-oncall",
  "action": "Check provider status and payment dashboard",
  "runbook_url": "https://runbooks.example/checkout-payment",
  "dashboard_url": "https://grafana.example/d/checkout"
}
```

Fields in the payload need a stable schema and data types. `impact.status` can be `confirmed`, `suspected`, or `unknown`; when unknown, it must not be displayed as confirmed. `impact_started_at` may be null if no reliable measurement exists. `severity`, `urgency`, and `priority` must be mapped according to agreed conventions.

Not every receiver supports the full payload. Keep core data in structured fields; each channel's renderer may shorten or reorder fields, but must not alter their meaning.

## 9. Using Annotations and Templates in Alertmanager

Prometheus alert rules typically carry labels for categorization and annotations to provide descriptive content, for example:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutPaymentErrorRatioHigh
        expr: checkout:payment_error_ratio:rate10m > 0.05
        for: 2m
        labels:
          severity: high
          urgency: immediate
          service: checkout
          environment: production
          team: checkout-oncall
        annotations:
          summary: "Payments failing in {{ $labels.region }}"
          description: >-
            Error ratio {{ $value | humanizePercentage }} over a 10-minute window.
            Check dashboard and runbook before shifting traffic.
          runbook_url: "https://runbooks.example/checkout-payment"
```

This is an illustrative example; the `region` label must exist in the expression's output series. `summary` and `description` should be stable, avoiding stuffing highly variable data into labels. Start time information is usually available in the alert object or notification payload sent by Prometheus/Alertmanager; templates must read the exact fields matching the version and integration in use.

An Alertmanager notification template can display alert fields as follows:

```gotemplate
{{ range .Alerts }}
Alert: {{ .Labels.alertname }}
Service: {{ .Labels.service }} / {{ .Labels.environment }}
Severity: {{ .Labels.severity }}
Started: {{ .StartsAt }}
Status: {{ .Status }}
Summary: {{ .Annotations.summary }}
Description: {{ .Annotations.description }}
Runbook: {{ .Annotations.runbook_url }}
{{ end }}
```

In a notification group, there may be multiple alerts with different start times. Do not take a single `StartsAt` to represent the entire group if the alerts did not start at the same time. Render timestamps per alert or explicitly compute `earliest_start`/`latest_start` with explanatory labels. For an updated group, clearly state that it is an update and show the latest timestamp of each alert.

## 10. Content Changes Across Firing, Update, and Resolved States

**Firing:** focus on current impact, scope, start time, urgency, and first action.

**Update:** state what changed since the previous notification: expanded scope, error count increasing/decreasing, severity changed, new owner, or actions taken. Do not resend the entire unchanged body if the channel supports short updates.

**Resolved:** state when the alert condition cleared, impact duration if known, current SLI, and remaining follow-up work. Distinguish alert resolved from incident closed; the on-call engineer may still need to verify backlogged transactions or complete a post-incident review.

Examples:

```text
[UPDATE][HIGH] Checkout: error scope expanded to ap-northeast
Since 10:08 UTC, errors also appeared in ap-northeast.
Error ratio: ap-southeast 12%; ap-northeast 7% (10-minute window).
checkout-oncall is checking the payment provider dependency.
```

```text
[RESOLVED][HIGH] Checkout: error rate returned within threshold
Alert condition resolved at 10:24 UTC.
Latest error ratio: 0.3% over 10 minutes.
Estimated impact duration: 24 minutes, from 10:00 UTC.
Verify remaining failed transactions before closing the incident.
```

Do not send a resolved notification simply because a metric disappeared or scraping failed. Missing data states must be represented separately with a corresponding telemetry alert.

## 11. Grouping and Aggregated Notification Content

Grouping combines related alerts into a single notification. When there are multiple instances, summarize the overall scope without losing important differentiating details.

Example group with three alerts:

- checkout in `ap-southeast` started 10:00 UTC.
- checkout in `ap-northeast` started 10:05 UTC.
- payment-worker in `ap-southeast` started 10:07 UTC.

An aggregated notification might state “3 alerts firing across 2 regions” and list each alert with its `StartsAt`, severity, and symptom. Do not write “incident started 10:00” as if every alert started simultaneously. If the alerts belong to the same confirmed incident, you can state “incident first detected at 10:00 UTC” while distinguishing it from each individual alert's start time.

Choose `group_by` along stable and actionable dimensions, such as `alertname`, `service`, `environment`, `region`, or `severity`. If grouping is too broad, independent incidents get mixed together and notifications become hard to understand. If grouping is too granular, on-call receives too many fragmented messages. Content structure must accurately reflect the grouping rules.

Inhibition can suppress secondary notifications while a higher-level source alert is firing. If an alert is inhibited, do not render it as resolved; if it needs to appear in a dashboard or summary notification, explicitly mark its status as suppressed/inhibited and state the reason based on available data.

## 12. Common Content Mistakes

- **Stating only the metric name:** “CPU > 90%” does not explain how users or services are affected.
- **Overstating scope:** a single failing pod or cohort is described as the entire service being down.
- **Missing units and windows:** displaying “15% errors” without saying 15% of which requests, over how long.
- **Confusing timestamps:** using the notification delivery time as the incident start time.
- **Collapsing multiple timestamps:** a group contains multiple alerts with different start times yet displays only one unexplained shared time.
- **Conflating severity with urgency:** every Critical alert pages immediately, even when impact and response timeframes differ.
- **Missing action:** notification includes numbers but does not name the owner or first step.
- **Displaying false precision:** reporting affected user counts or impact start when data is only an estimate.
- **Including excessive detail:** long logs, stack traces, or large payloads make notifications hard to read and can expose sensitive data.
- **Missing recovery context:** firing is informative, but resolved does not state which condition cleared or what work remains.

## 13. Testing Notifications with Real Recipients

Before enabling routing to on-call engineers, test content on the exact channels that will be used:

1. **Service-wide scope:** simulate all regions affected; verify title and scale do not omit scope.
2. **Small-cohort scope:** simulate errors in one region, platform, or tenant tier; verify notification does not exaggerate it as system-wide.
3. **Unknown scope:** drop a segmentation attribute; verify content clearly states unknown or undetermined.
4. **Multiple start times:** group multiple alerts starting at different times; verify each alert retains its accurate `StartsAt`.
5. **Invalid or missing timestamps:** inject null, future, or timezone-less timestamps; verify incident age is not miscalculated.
6. **Severity and urgency:** test different levels; verify correct channel, owner, response target, and action.
7. **Notification update:** expand scope or change severity; verify the notification states what changed since the last one.
8. **Resolved:** recover the metric and test telemetry loss; verify only genuine recovery is presented as resolved.
9. **Grouping and inhibition:** verify aggregated notifications do not hide independent alerts and suppressed states are not mistaken for resolved.
10. **Readability:** view on phone, email, chat, and paging; check title, line wrapping, length, links, and scannability.
11. **Data safety:** verify no tokens, personal data, or sensitive payloads appear in the notification.
12. **Actionability:** ask an on-call engineer who did not write the rule to read the notification and perform the first step using the runbook; note where guesswork remains.

After testing, monitor the rate of pages requiring clarification, time from notification to acknowledge, escalation count, “insufficient information” feedback, and ignored notifications. Improve content whenever recipients have to open multiple dashboards just to know which service and user group are affected.

## 14. Notification Content Specification Template

The template below helps service owners and on-call teams align on data before writing alert templates:

```text
Alert name and symptom description:
Service / journey / environment:
Confirmed impact scope:
Suspected or unknown scope:
Unit and impact scale:
SLI, current value, threshold, and window:
Error count / total samples / error ratio:
Impact started at (source and confidence):
Condition started at:
Alert fired at:
Notification sent/updated at:
Severity:
Urgency and target response time:
Priority and mapping rule:
Owning team and recipients:
First action:
Dashboard / query / runbook:
Grouping, update, and resolved rules:
Missing data and unreliable timestamp handling:
Sensitive data fields to strip:
Test scenarios per channel:
Approver and review date:
```

Before promoting a notification to production, verify that recipients can quickly answer: what is happening, who is affected, when did it start, what level of response is needed, and what to do next. Scope must have evidence and units, timing must distinguish impact from alert firing and delivery, and severity/urgency must lead to a concrete action and owner. When this information is clear, notifications become a decision-support tool during incidents rather than just a line saying a metric crossed a threshold.
