# Writing Context-Rich Notifications and Concise Action Guides

This practice lab belongs to the **DEVOPS_ALERTING_STRATEGY** module. The module focuses on designing actionable operational alerts based on service health signals, SLOs, and user impact. In this exercise, you will turn a threshold-breaching signal into a notification that helps on-call responders quickly understand what is happening, who needs to handle it, and what the next safe step is.

A good alert must immediately answer three questions when on-call reads it: **What is happening? How are users or the service affected? What should I do next?** Notifications should be concise, evidence-backed, and link to detailed data.

## Learning Outcomes

After this lab, you will be able to:

- Distinguish measured facts, impact severity, and root-cause hypotheses.
- Write alert titles reflecting service, signal, environment, and scope of impact.
- Include threshold, current value, start time, accountable team, and handling instructions in notifications.
- Author alert rule annotations and notification templates that remain readable when multiple alerts are grouped.
- Verify content, routing, grouping, and closure conditions before promoting to operations.

## Practice Context

You are on call for the checkout flow of the `checkout-api` service in production. Monitoring detects an elevated HTTP 5xx rate in region `ap-southeast-1`.

Confirmed facts from metrics and dashboards:

| Fact | Value |
|---|---|
| Service / environment | `checkout-api` / `production` |
| Region | `ap-southeast-1` |
| Current HTTP 5xx rate | 4.2% over a 5-minute window |
| Alert threshold | Above 2% continuously for 5 minutes |
| Observed impact | 12% of checkout sessions had at least one failed request in the last 10 minutes |
| p95 latency | 1.8 seconds; service p95 target is at most 800 ms |
| Start time | 09:42, UTC+7 timezone |
| Recent change | A deployment occurred at 09:35 |
| On-call team | `commerce-oncall` |

Under the lab's simulated conventions, this situation is classified as **P2 / page**: checkout flow is noticeably degraded and users are already affected, but there is no evidence of a full service outage. In real environments, apply your organization's approved severity policy and paging rules.

The 09:35 deployment is a fact worth checking. It does not prove the deployment is the cause. Notifications must maintain a clear boundary between evidence and hypothesis so responders are not misled.

## Components of an Actionable Notification

Use the following structure when drafting notifications. Not every alert requires multiple lines for every item, but details affecting response decisions must be present.

| Component | Question to answer | How to write |
|---|---|---|
| Title | Which alert, which service, where? | State severity, environment, service, signal, and region |
| Signal | Which condition triggered? | State metric, current value, threshold, and hold duration |
| Impact | What problem are users facing? | Use rates, counts, or affected business flows |
| Timing | When did the incident start? | State time and timezone clearly |
| Recipient | Who is accountable? | State team or on-call route |
| First action | What should on-call check first? | Use action verbs, ordered steps, and safety conditions |
| References | Where to view data and procedures? | Link relevant dashboards, logs/traces, and runbooks |
| Update/close criteria | When to post progress updates or close the alert? | State measurable recovery conditions |

A notification should put critical information first. Responders should not have to read a long paragraph to find the service name, impact level, or first action.

### Write Facts First, Hypotheses Second

- **Fact:** "HTTP 5xx rate is 4.2% over 5 minutes, above the 2% threshold."
- **Impact:** "12% of checkout sessions had at least one failed request in the last 10 minutes."
- **Hypothesis to verify:** "There was a deployment at 09:35; correlate error onset with this change."

Avoid writing "the new deployment caused errors" without proof. If the cause is unknown, state that clearly and specify verification steps.

### Write Specific Enough Actions

A concise guide typically has two to four steps. Each step should name what to inspect and what to look for.

- Good: "Open the per-region dashboard, compare 5xx rates by endpoint, and identify which endpoint spiked first."
- Insufficient: "Check the dashboard."
- Good: "Correlate deployments in the last 30 minutes with the start time; if correlated, follow the rollback steps in the runbook and record the change ID."
- Unsafe: "Roll back immediately" without checking version, impact scope, and rollback criteria.

## Practice 1 — Draft a Notification from Facts

Based on the context above, write a notification to `commerce-oncall`. The reference template below shows how to organize information; replace placeholder URLs with actual system links during deployment.

~~~text
[P2][PROD] checkout-api — HTTP 5xx 4.2% (threshold 2%) — ap-southeast-1

Impact: 12% of checkout sessions had at least one failed request in the last 10 minutes.
Signal: HTTP 5xx reached 4.2% over the 5-minute window, exceeding the 2% threshold continuously for 5 minutes.
Latency: p95 is 1.8 seconds, above the 800 ms target.
Started: 09:42 UTC+7.
Owner: commerce-oncall.

First actions:
1. Open the per-region and per-endpoint dashboard to identify where 5xx rates increased.
2. Correlate the 09:35 deployment with error onset; also check payment dependency health.
3. If errors are confirmed to relate to the recent release, execute the rollback procedure in the runbook and record the change ID.

Runbook: <ACTUAL_RUNBOOK_URL>
Dashboard: <ACTUAL_DASHBOARD_URL>

Update when: impact scope grows, mitigation is applied, or ownership changes.
Close when: 5xx rate stays below 1% and p95 at or below 800 ms continuously for 10 minutes; dashboard confirms checkout flow recovery.
~~~

Verify this template before use:

- Title indicates this is a P2 alert in production, affected service, and region.
- Signal includes current value, threshold, and duration; recipients can gauge breach severity.
- Impact is expressed in checkout sessions, helping responders grasp business consequences.
- Instructions start with scoping impact, then checking changes and dependencies. Rollback is executed only with evidence and per runbook.
- Closure criteria rely on metrics and a stabilization period, not a feeling that "errors seem gone."

## Practice 2 — Put Content into the Alert Rule

The example below uses a Prometheus alert rule. Assume metric `http_requests_total` has labels `service`, `environment`, `status`, and `region`. Real systems may use different metric or label names; adapt queries to actual telemetry.

~~~yaml
groups:
  - name: checkout-user-impact
    rules:
      - alert: CheckoutHigh5xxRate
        expr: |
          (
            sum by (region) (
              rate(http_requests_total{
                service="checkout-api",
                environment="production",
                status=~"5.."
              }[5m])
            )
            /
            clamp_min(
              sum by (region) (
                rate(http_requests_total{
                  service="checkout-api",
                  environment="production"
                }[5m])
              ),
              0.001
            )
          ) > 0.02
          and
          sum by (region) (
            rate(http_requests_total{
              service="checkout-api",
              environment="production"
            }[5m])
          ) > 1
        for: 5m
        labels:
          severity: page
          team: commerce-oncall
          service: checkout-api
          environment: production
        annotations:
          summary: "checkout-api: HTTP 5xx exceeds 2% in {{ $labels.region }}"
          description: "Current 5xx rate is {{ $value | humanizePercentage }}; condition held for 5 minutes."
          impact: "12% of checkout sessions had at least one failed request in the observation window."
          action: "Check regional and endpoint dashboards; correlate recent deploys and payment dependencies; roll back per runbook only after verification."
          runbook_url: "<ACTUAL_RUNBOOK_URL>"
          dashboard_url: "<ACTUAL_DASHBOARD_URL>"
~~~

Key points to understand and verify:

1. The expression calculates the ratio of 5xx requests over total requests per region. The `> 1` request/second traffic condition avoids paging on a few failed requests in very low-traffic regions. This traffic threshold is illustrative and needs tuning against real traffic.
2. `for: 5m` requires the threshold breach to persist continuously before the alert transitions to firing. The metric window is 5 minutes; the `for` duration is the hold period. These two concepts are distinct.
3. `severity` and `team` labels support routing. Annotations carry human-actionable content. Do not put high-churn values like pod or request ID into labels if they multiply notification groups.
4. The `impact` field in the example reflects data from the scenario dashboard. In real systems, include it in annotations only if backed by a reliable, appropriately updated data source. Never hardcode a static number into an alert if it does not represent live status.
5. Sample queries assume metrics carry the listed labels. Verify units, instrumentation, low-traffic behavior, and missing-data behavior before production use.

## Practice 3 — Keep Notifications Readable When Grouping

Grouping combines multiple alerts of the same nature into a single notification. For this lab, group by `alertname`, `service`, `environment`, and `region`. Avoid grouping by `pod` or `instance` if the goal is one notification per regional incident; those labels usually create too many groups for one outage.

Sample route configuration:

~~~yaml
route:
  receiver: default
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 2h
  routes:
    - matchers:
        - team="commerce-oncall"
        - severity="page"
      receiver: commerce-pager
~~~

Timings in the example are illustrative. Choose `group_wait` long enough to gather closely spaced alerts, `group_interval` to send updates when the group changes, and `repeat_interval` for ongoing incident reminders. Balance notification speed against responder interruptions.

When a notification contains multiple alerts, render each alert individually so distinct annotations are preserved. Example Alertmanager template:

~~~gotemplate
{{ range .Alerts.Firing }}
[{{ .Labels.severity }}] {{ .Annotations.summary }}
Service: {{ .Labels.service }}
Environment: {{ .Labels.environment }}
Region: {{ .Labels.region }}
On-call team: {{ .Labels.team }}
Signal: {{ .Annotations.description }}
Impact: {{ .Annotations.impact }}
Action: {{ .Annotations.action }}
Runbook: {{ .Annotations.runbook_url }}
Dashboard: {{ .Annotations.dashboard_url }}
Started: {{ .StartsAt }}
---
{{ end }}
~~~

If using `CommonAnnotations` for the whole group, a field only renders when its value is identical across all alerts in the group. Use the `.Alerts.Firing` loop above when each alert carries unique values to retain.

### Use Inhibition Intentionally

If a higher-level alert already represents the same incident, inhibition can reduce duplicate notifications. For example, while `CheckoutServiceUnavailable` fires, `CheckoutHigh5xxRate` for the same service, environment, and region can be suppressed:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="CheckoutServiceUnavailable"
    target_matchers:
      - alertname="CheckoutHigh5xxRate"
    equal: [service, environment, region]
~~~

Add this rule only if the source alert genuinely encompasses the target alert's state. Carefully verify `equal` labels; omitting `region` could let an outage in one region accidentally hide alerts in another region. Do not use inhibition to mask independent signals just because two alerts often fire together.

## Practice 4 — Test Notifications and Routing Paths

Before releasing rules or templates, test both content and delivery behavior:

1. **Validate syntax:** run `promtool check rules` on rule files and `amtool check-config` on Alertmanager configs. Fix syntax issues before testing content.
2. **Test firing:** emit a test alert with labels representing production, `team=commerce-oncall`, `severity=page`, and a specific region. Confirm title, metric values, impact, actions, and links all render properly.
3. **Test routing:** confirm the alert reaches the Commerce On-call receiver. Test an alert with a different team to verify the default fallback route still works.
4. **Test grouping:** emit multiple alerts with the same service and region but different instances. Confirm they group as expected and the template still displays each required alert.
5. **Test inhibition:** fire both source and target alerts with matching labels; confirm the target alert is inhibited. Change the region to verify inhibition does not cross region boundaries.
6. **Test resolved:** return metrics below threshold and confirm the resolved notification gives recipients enough context to know recovery occurred.
7. **Test delivery path:** confirm the receiver receives test notifications. When sending to paging or chat, check rendering on the actual devices responders use.

If a template drops fields, check whether labels/annotations are attached in the alert rule and whether grouping stripped them from "common" fields. If alerts reach the wrong team, check route-matching labels before modifying notification copy.

## Self-Guided Exercise

Suppose the next day, dashboards show `checkout-api` 5xx ratio dropped to 0.6%, p95 dropped to 720 ms, and both values stayed stable for 10 consecutive minutes. However, another region still has a 3.1% 5xx rate over 5 minutes with 8% of checkout sessions impacted.

Complete the following tasks:

1. Write an update notification for the recovered region. Clearly state metrics, stabilization duration, and resolved status.
2. Write a separate firing notification for the still-failing region. Keep regional scope accurate across title, impact, dashboard, and actions.
3. Determine whether current grouping merges both regions into one notification. Explain which label establishes the group boundary.
4. Verify that closure criteria for the recovered region do not prematurely close the alert in the failing region.
5. Check whether inhibition could suppress the alert in the failing region; if so, adjust `equal` labels.

### Self-Assessment Rubric

Score each criterion 0, 1, or 2 points:

| Criterion | 0 points | 1 point | 2 points |
|---|---|---|---|
| Title and scope | Missing service or region | Includes service but unclear scope | Includes severity, service, environment, and region |
| Signal and impact | No metrics | Includes metrics but lacks threshold or duration | Includes value, threshold, window, and user impact |
| Actions | Vague or unsafe | Has check steps but lacks order | Specific, ordered steps with safety conditions |
| Ownership and references | Missing owner or links | Includes one of the two | Includes owner, runbook, and appropriate dashboard |
| Grouping, inhibition, resolved | Can mis-inhibit or mis-close | Partially correct | Isolates by region and handles states accurately |

Target at least **8/10 points** with zero unsafe operational instructions.

## Common Mistakes to Avoid

- **Generic titles:** "High error" fails to identify which service, environment, or region needs attention.
- **Metrics without impact:** responders see bad numbers but do not know which business flow is affected.
- **Missing threshold or duration:** makes it hard to tell a brief blip from a sustained trigger condition.
- **Asserting unverified root causes:** turning a correlation like a recent deployment into a conclusion.
- **Overly vague instructions:** "check the system" specifies no dashboard, component, or symptom to look for.
- **Unconditional state-changing instructions:** telling responders to restart or roll back without checking scope and runbook.
- **Missing recovery criteria:** alerts may continue repeating or be closed prematurely.
- **Overly granular grouping or overly broad inhibition:** produces duplicate notifications or hides independent alerts.
- **Including sensitive data in notifications:** never send tokens, credentials, PII, or payloads containing customer data. Use access-controlled links for details.

## Pre-Production Checklist

- [ ] Title states severity, service, environment, and scope of impact.
- [ ] Signal includes current value, threshold, measurement window, and hold duration.
- [ ] User impact is expressed using sourced facts.
- [ ] Receiving team and first actions are clearly stated.
- [ ] Actions are ordered, include safety conditions, and reference the runbook.
- [ ] Dashboards and runbooks link to real resources accessible to recipients.
- [ ] Grouping isolates independent incidents; inhibition is verified against identifying labels.
- [ ] Firing, resolved, routing, grouping, and notification rendering tested on real receivers.
- [ ] Notifications contain no secrets or sensitive customer data.

A complete alert notification helps responders quickly grasp the signal, impact, and next action. Keep the top section concise, offload details to dashboards and runbooks, and test notifications as part of the operational alerting pipeline.
