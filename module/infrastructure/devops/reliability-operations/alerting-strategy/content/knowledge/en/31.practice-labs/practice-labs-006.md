# Practicing the Pending, Firing, Acknowledgement, and Recovery Lifecycle

## Lab Objectives

Within the **DEVOPS_ALERTING_STRATEGY** module, this lab walks an alert from when a signal first turns abnormal through the pending period, firing, delivery to on-call, acknowledgement, and closure upon service recovery. You will configure thresholds and hold durations, group notifications, suppress secondary alerts via inhibition, validate routing, and rehearse scenarios before promoting to production.

After this lab, you will be able to:

- Distinguish alert rule states from acknowledgement states in an on-call system.
- Explain which conditions place an alert in pending, firing, and resolved states.
- Select thresholds, evaluation windows, and hold durations aligned with user impact.
- Test grouping, deduplication, inhibition, and alert routing paths.
- Perform acknowledgement, escalation, recovery verification, and test evidence archival.

Reference duration: 75–100 minutes. Execute in a lab or staging environment where data can be controlled.

## Context and Assumptions

You are on call for the **checkout-api** service of an e-commerce platform. The service exposes the following metrics in Prometheus:

| Metric | Assumed labels | Meaning |
|---|---|---|
| http_requests_total | service, environment, status | Request counter by HTTP status code |
| up | job, environment, instance | Scrape status of each target |

Prometheus evaluates rules every 30 seconds. The `status` label holds HTTP codes like 200, 404, 500; `environment` is `production`. The owning team has label `team=commerce` and receives pages via receiver `commerce-oncall`.

Lab thresholds are chosen for ease of observation:

- 5xx ratio above 5% for at least 5 minutes, alongside traffic above 1 request/second: `warning` alert.
- `checkout-api` target unscrapeable continuously for 1 minute: `critical` alert.
- The on-call system requires acknowledgement within 5 minutes. If unacknowledged, escalate to the secondary responder; after 10 minutes, escalate further per on-call schedule.

These are simulated exercise thresholds. In real deployments, calibrate them against SLOs, baseline traffic, detection latency, and the cost of waking an on-call engineer.

## Understanding Lifecycle Milestones

An alert has two related but distinct state machines:

1. **Prometheus alert rule flow:** inactive → pending → firing. When the expression is no longer true, the rule returns to inactive; Prometheus sends a resolved update to Alertmanager for alerts that had fired.
2. **On-call/incident handling flow:** notification sent → unacknowledged → acknowledged/in progress → closed after verifying recovery. The acknowledged state belongs to the on-call or incident management system; it does not stop the PromQL expression from firing.

**for: 5m** is the duration the condition must continuously remain true before the rule transitions from pending to firing. It acts as a hold period to filter brief fluctuations. The 5-minute ack timeout starts after the notification reaches on-call; it is the human deadline to acknowledge ownership. These two timers serve different purposes.

~~~mermaid
flowchart TD
    A["Normal metric"] --> B["inactive"]
    B -->|"Threshold breached"| C["pending: start counting 'for'"]
    C -->|"Condition clears before expiry"| B
    C -->|"Condition holds for full 'for'"| D["firing"]
    D --> E["Alertmanager: group, dedup, inhibit, route"]
    E --> F["Notify on-call system"]
    F --> G{"Acked within SLA?"}
    G -->|"No"| H["Escalate per on-call schedule"]
    G -->|"Yes"| I["In progress"]
    H --> I
    I -->|"Metric returns to normal"| J["Resolved notification"]
    J --> K["Verify recovery and close incident"]
~~~

If the signal clears before `for` expires, the rule leaves pending without creating a page. When an alert recovers after firing, Alertmanager can send a resolved notification if `send_resolved` is enabled on the receiver. Ack does not auto-close an alert; silence is also a separate mechanism to temporarily mute notifications under specified conditions and durations.

## Step 1 — Prepare Environment and Signal Path

1. Select a staging namespace or project with Prometheus, Alertmanager, and a test webhook endpoint.
2. Confirm Prometheus scrapes both metrics. Run this query in the Prometheus UI:

   ~~~promql
   sum(rate(http_requests_total{
     service="checkout-api",
     environment="production"
   }[5m]))
   ~~~

   The result should be a positive time series when requests arrive. If actual metrics use different names or labels, adjust the expressions in subsequent steps to match your data.
3. Confirm the test webhook endpoint logs payloads, fingerprints, receivers, and resolved states.
4. Set up a simulated on-call schedule with a primary and secondary responder. Configure a 5-minute ack timeout and a subsequent escalation at minute 10 in the on-call tool.
5. Record the running versions of Prometheus and Alertmanager; use matching binaries when validating configurations.

Do not intentionally break production to complete this lab. Use metric fixtures, controlled load tests, or a staging environment.

## Step 2 — Create Alert Rules with Hold Durations

Create `alert-rules.yml` with the two rules below. The first detects sustained elevated error rates; the second detects lost target connectivity and acts as a higher-severity source alert.

~~~yaml
groups:
  - name: checkout-api-lifecycle
    interval: 30s
    rules:
      - alert: HighErrorRate
        expr: |
          (
            sum(rate(http_requests_total{
              service="checkout-api",
              environment="production",
              status=~"5.."
            }[5m]))
            /
            clamp_min(sum(rate(http_requests_total{
              service="checkout-api",
              environment="production"
            }[5m])), 1)
          ) > 0.05
          and
          sum(rate(http_requests_total{
            service="checkout-api",
            environment="production"
          }[5m])) > 1
        for: 5m
        labels:
          severity: warning
          team: commerce
          service: checkout-api
          environment: production
        annotations:
          summary: "Checkout API has high 5xx error rate"
          description: "5xx rate exceeded 5% continuously for at least 5 minutes."
          runbook: "docs/runbooks/checkout-api-high-error-rate.md"

      - alert: CheckoutApiDown
        expr: up{job="checkout-api", environment="production"} == 0
        for: 1m
        labels:
          severity: critical
          team: commerce
          service: checkout-api
          environment: production
        annotations:
          summary: "Checkout API cannot be scraped"
          description: "Target checkout-api has been down for at least 1 minute."
          runbook: "docs/runbooks/checkout-api-down.md"
~~~

Review each component before loading the rules:

- The error ratio expression divides 5xx requests by total requests over the same 5-minute window. The `> 1` request/second condition avoids paging on small denominators.
- `for: 5m` requires the condition to remain continuously true across evaluations. An error spike shorter than 5 minutes will not transition to firing.
- `team`, `service`, and `environment` labels are kept consistent so grouping, routing, and inhibition can match properly.
- The `runbook` annotation points to operational instructions. In real systems, ensure the path exists and on-call responders have access.

Validate syntax and load the rules:

~~~bash
promtool check rules alert-rules.yml
~~~

Reload Prometheus only after validation passes. Open the Rules page to confirm both rules are loaded and initially in `inactive` state.

## Step 3 — Grouping, Routing, and Inhibition

Create `alertmanager.yml`. The example below groups alerts by team, service, and environment; all alerts in the same group are delivered in a single notification. Webhook addresses are sample lab network endpoints and must be replaced with your running test gateway.

~~~yaml
route:
  receiver: default-oncall
  group_by: [team, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - 'team="commerce"'
      receiver: commerce-oncall

receivers:
  - name: default-oncall
    webhook_configs:
      - url: "http://oncall-gateway:8080/alerts"
        send_resolved: true

  - name: commerce-oncall
    webhook_configs:
      - url: "http://oncall-gateway:8080/commerce"
        send_resolved: true

inhibit_rules:
  - source_matchers:
      - 'alertname="CheckoutApiDown"'
      - 'severity="critical"'
    target_matchers:
      - 'alertname="HighErrorRate"'
    equal: [service, environment]
~~~

Configuration breakdown:

- `group_by` groups alerts sharing the same team, service, and environment. Because `alertname` is omitted from the group key, `CheckoutApiDown` and `HighErrorRate` can appear in the same notification group.
- `group_wait` gives Alertmanager a short window to collect related alerts before the first notification. `group_interval` controls time between updates to an existing group; `repeat_interval` controls reminders while an alert keeps firing.
- The route with `team=commerce` sends groups to `commerce-oncall`. The default route serves as a fallback when no child route matches.
- Inhibition suppresses `HighErrorRate` while a `critical` `CheckoutApiDown` for the same `service` and `environment` is firing. The critical source alert is still sent.
- `send_resolved: true` instructs webhooks to receive recovery updates.

Grouping combines multiple alerts into one notification; deduplication prevents sending duplicates of the same alert fingerprint; inhibition suppresses secondary notifications when a stronger source alert is firing. Silence is an intentional temporary muting action. Ack records that a human is handling it. Do not conflate these concepts.

Validate configuration and test routing:

~~~bash
amtool check-config alertmanager.yml
amtool config routes test --config.file=alertmanager.yml team=commerce service=checkout-api environment=production
~~~

The route test must select `commerce-oncall`. If your Alertmanager version requires different matcher syntax, adjust for that version and rerun both checks.

## Step 4 — Verify Rules with Controlled Data

Create `alert-rules.test.yml` next to the rule file to test sustained above-threshold error rates. Every 30-second interval, the HTTP 200 counter increases by 60 and HTTP 500 increases by 10; the 5xx ratio is roughly 14.3% with total traffic above 1 request/second.

~~~yaml
rule_files:
  - alert-rules.yml

evaluation_interval: 30s

tests:
  - interval: 30s
    input_series:
      - series: 'http_requests_total{service="checkout-api",environment="production",status="200"}'
        values: '0+60x20'
      - series: 'http_requests_total{service="checkout-api",environment="production",status="500"}'
        values: '0+10x20'
    alert_rule_test:
      - eval_time: 10m
        alertname: HighErrorRate
        exp_alerts:
          - exp_labels:
              severity: warning
              team: commerce
              service: checkout-api
              environment: production
            exp_annotations:
              summary: "Checkout API has high 5xx error rate"
              description: "5xx rate exceeded 5% continuously for at least 5 minutes."
              runbook: "docs/runbooks/checkout-api-high-error-rate.md"
~~~

Run:

~~~bash
promtool test rules alert-rules.test.yml
~~~

At minute 10, `HighErrorRate` must have one firing alert with the exact declared labels and annotations. If tests fail, review metric labels, sufficient data points for `rate[5m]`, pending start time, and `for` duration.

## Step 5 — Rehearse End-to-End Lifecycle

Execute each scenario in staging. Record anomaly start time, pending time, firing time, notification sent time, ack, escalation, and resolved time. Record the fingerprint for each run to verify deduplication.

| Scenario | Action | Expected observation |
|---|---|---|
| A. Short spike | Raise 5xx ratio to 8% for 3 minutes then return to normal | Rule enters pending, then returns to inactive; no page since `for: 5m` was not reached |
| B. Sustained error | Hold 5xx ratio at 12% for at least 7 minutes | Rule fires after hold duration; notification is grouped and routed to `commerce-oncall` |
| C. Unacknowledged | Leave notification unacknowledged | On-call system escalates to secondary responder after 5 minutes and continues per minute-10 policy |
| D. Acknowledged | Repeat B, responder acks within SLA | Incident moves to acknowledged/in-progress and stops unnecessary escalation; alert rule remains firing while condition holds |
| E. Service unreachable | Set `up{job="checkout-api",environment="production"}` to 0 continuously for at least 1 minute while keeping 5xx errors | Critical `CheckoutApiDown` fires; `HighErrorRate` for same service/environment is inhibited; critical source alert reaches on-call |
| F. Recovery | Restore target and bring 5xx ratio below threshold | Rule stops firing; Alertmanager sends `resolved` via webhook; responder verifies metrics and runs functional check before closing incident |

In scenarios C and D, verify the escalation policy in the on-call system. Alertmanager's `repeat_interval: 4h` is its cadence for re-sending notifications while an alert keeps firing; it is not the 5-minute ack timeout. The gateway should update the same incident by fingerprint so repeated notifications do not open multiple independent incidents or pages. Explicitly verify how the on-call tool handles repeated notifications after acknowledgement.

In scenario F, do not close the incident solely because a `resolved` webhook arrived. Verify error ratio, traffic, target status, and a test checkout transaction over an observation window of at least 10 minutes. If errors return, document the recurrence and reopen or create an incident per team policy.

## Step 6 — Practice Following the Runbook

For `HighErrorRate`, the on-call responder executes in order:

1. Open the `checkout-api` dashboard, confirm environment, start time, and current 5xx ratio. Check traffic volume to rule out tiny sample sizes.
2. Inspect logs by request ID and 5xx code; look for changes near the alert start time such as deployments, configuration updates, or feature flags.
3. Check checkout dependencies such as database, payment gateway, and queues. Determine whether errors are concentrated in one dependency or across the entire service.
4. Select an approved mitigation per procedure, such as rolling back the recent release or disabling the relevant feature flag. Record actor and timestamp.
5. Monitor error ratio, latency, traffic, and synthetic checkout again. Confirm recovery only when signals stabilize and test transactions succeed.
6. Update the incident: identified root cause, mitigation applied, recovery evidence, alert fingerprint, and post-incident follow-ups.

Runbooks must specify dashboards, queries, logs, dependencies, owners, and escalation steps. If an annotation points to a nonexistent file or on-call responders lack permissions, treat it as an alerting pipeline defect and fix it before deploying the rule to production.

## Step 7 — Evaluate Results and Archive Evidence

Complete the acceptance table after running all scenarios:

| Item | Evidence to retain | Pass criteria |
|---|---|---|
| Thresholds and hold duration | Screenshots/exports of rule states, `promtool` output | Short spikes do not page; sustained failures fire on time |
| Grouping and dedup | Notification payloads, group key, and fingerprint | Related alerts are grouped; identical fingerprints do not create duplicate incidents |
| Inhibition | Payloads when both alerts fire | Critical alert sent; target warning alert suppressed |
| Routing | `amtool` output and webhook logs | `team=commerce` routes to `commerce-oncall` |
| Ack and escalation | On-call system timeline | Unacked escalates per SLA; ack logs responder and halts escalation per policy |
| Recovery | Resolved payload, dashboards, and synthetic checkout result | Resolved notification received with evidence of stable service operation |
| Runbook | URL/path and access permissions | On-call responder can open the document and follow steps |

A rehearsal only passes when you can trace the entire chain **metric → rule → Alertmanager → receiver → on-call → ack/escalation → resolved → verification**. If notifications fail to arrive, pinpoint the break in the chain using timestamps and fingerprints rather than simply raising severity.

## Self-Check Questions

1. What happens when the error ratio exceeds 5% for 3 minutes and then returns to normal? Why is there no page?
2. Which component owns `pending` versus `acknowledged`, and which timer governs each state?
3. When `CheckoutApiDown` and `HighErrorRate` fire simultaneously, what does the `equal` clause in inhibition guarantee?
4. Why cannot `repeat_interval` replace the on-call system's ack timeout?
5. What evidence is required before closing an incident after a `resolved` notification?

You complete this lab when you can answer all five questions using observations from the test environment and have archived complete evidence in the acceptance table.
