# Building Routing, Escalation, and Fallback Channels

**Document type:** Practice Lab  
**Module:** DEVOPS_ALERTING_STRATEGY  
**Learning scope:** Designing actionable operational alerts based on service health signals, SLOs, and user impact. This lab focuses on delivering alerts to the right on-call team, escalating when unacknowledged, and preserving notification capability when the primary channel fails.

## 1. Objectives and Outcomes

In this lab, you will design and test the delivery path of a critical alert from the monitoring system to the responsible responder. Upon completion, you will be able to:

- Define labels and ownership metadata needed to route alerts by service, environment, owning team, and severity.
- Write a route tree with explicit precedence and a default route for alerts with missing or invalid metadata.
- Distinguish notification dispatch, receipt, human acknowledgement, and incident resolution.
- Design a time-based escalation policy when the primary responder has not acknowledged.
- Build a fallback channel with an independent failure domain and define how to detect primary delivery path failures.
- Test correct routing, misrouting, unacknowledged alerts, unavailable providers, and complete alert manager outages.
- Measure alert delivery and acknowledgement performance to refine on-call policies.

**Deliverables:** an alert label contract, routing table, sample Alertmanager config, escalation policy, fallback channel design, test matrix, and handling runbooks.

## 2. Practice Context

An e-commerce platform runs a checkout service. When the error rate spikes, customers cannot complete payment and checkout's availability SLO begins burning rapidly. The Payments team owns this service; the Platform team manages monitoring infrastructure and notification delivery paths.

Operations must guarantee the following behaviors:

1. Critical checkout alerts must reach the Payments on-call responder.
2. If the primary responder does not acknowledge within 5 minutes, escalate to the secondary responder.
3. If still unacknowledged 10 minutes after initial dispatch, notify the incident commander.
4. Warning alerts go to the team's chat channel for tracking without waking off-hours responders.
5. If the primary notification gateway is unavailable, an independent path must alert operations via a fallback channel.
6. If Alertmanager goes completely down, an independent monitor must still be able to signal outside Alertmanager.

The 5- and 10-minute milestones are lab assumptions. In real environments, choose them based on impact severity, target response time, recovery time, and agreed on-call policies.

## 3. Distinguishing Routing, Escalation, and Fallback

These three mechanisms answer three distinct questions:

| Mechanism | Question | Example |
|---|---|---|
| Routing | Who owns the alert and where does it go? | Checkout critical alerts go to Payments |
| Escalation | Who gets called next if no one acknowledges? | After 5 minutes unacknowledged, call secondary on-call |
| Fallback channel | How do we notify if the primary delivery path fails? | If push gateway fails, switch to independent SMS/voice provider |

Provider acceptance of a request does not mean a human saw or acknowledged it. Likewise, paging the secondary responder because the primary did not respond is escalation; switching to SMS because the push provider failed is delivery fallback. Both situations require separate timers, triggers, and logs.

In this lab, use these states to prevent ambiguity:

- **Firing:** the alert condition is currently true.
- **Routed:** the router selected a receiver based on labels.
- **Dispatched:** the system sent the request to the notification gateway.
- **Provider accepted:** the provider confirmed receipt of the request.
- **Delivered:** evidence exists that the notification reached the target device or destination, if the provider supports receipts.
- **Acknowledged:** an on-call responder confirmed ownership of the incident.
- **Resolved:** the alert condition cleared and the responder verified the incident is resolved.

Do not automatically treat HTTP 2xx as Delivered or Acknowledged. If a provider only returns accepted status, record that exact state and continue tracking human acknowledgement in the on-call system.

## 4. Standardizing Labels and Ownership Metadata

Routing is only reliable when rules emit consistent labels. For this lab, use the minimum contract below:

| Label | Example | Purpose |
|---|---|---|
| alertname | CheckoutHighErrorRate | Identifies alert type |
| team | payments | Primary owning team |
| service | checkout | Affected service |
| environment | production | Distinguishes environments |
| severity | critical, warning, info | Determines response tier |
| cluster | prod-ap-southeast-1 | Scopes deployment location |
| slo | checkout-availability | Links alert to service objective |

Labels used for routing must have a controlled value set. Never use responder names, phone numbers, request IDs, or user IDs as routing labels. Continuously changing values inflate cardinality and make route management unmanageable.

Explanatory and actionable details belong in annotations:

- **summary:** one-sentence description of symptom and impact.
- **description:** trigger condition, scope, and signals to inspect.
- **runbook_url:** link to remediation procedures.
- **dashboard_url:** dashboard for verifying status.
- **slo:** can be repeated in annotations if downstream systems display it.

A production critical alert missing a `team` label must still have a destination. Design a default critical route so alerts are never dropped; simultaneously log a metadata error so the owning team fixes the rule. Default routes are a safety net, not an excuse to tolerate ownerless alerts long-term.

### Sample Alert Rule

The snippet below illustrates a Prometheus rule for checkout error ratio. Metric and label names must be adapted to your service's actual telemetry.

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          sum(rate(checkout_requests_total{status=~"5.."}[5m]))
          /
          clamp_min(sum(rate(checkout_requests_total[5m])), 0.001)
          > 0.05
        for: 5m
        labels:
          team: payments
          service: checkout
          environment: production
          severity: critical
          slo: checkout-availability
        annotations:
          summary: "Checkout error rate exceeds 5%"
          description: "Check checkout error ratio, traffic, dependencies, and SLO burn."
          runbook_url: "https://runbooks.example.invalid/checkout/high-error-rate"
          dashboard_url: "https://grafana.example.invalid/d/checkout/overview"
~~~

This rule is only an example for the lab. The 5% threshold and 5-minute window are not defaults for every service. For SLO-based alerts, use windows and burn-rate thresholds designed for that SLO. For low-traffic services, add synthetic signals or availability checks to avoid unstable percentages.

## 5. Designing the Route Tree

Before writing configuration, establish a decision table. This table serves as a contract between developers, on-call responders, and platform owners.

| Condition | Receiver | Expected response |
|---|---|---|
| alertname is AlertDeliveryPathDown | backup-ops | Alert immediately via fallback channel |
| severity=critical and team=payments | payments-oncall | Page Payments on-call |
| severity=critical with other or missing team | platform-critical | Page default critical route for owner triage |
| severity=warning | team-chat | Send to team chat channel |
| severity=info | low-priority | Log or create ticket |
| Matches no condition | default-triage | Send to triage queue; never drop alerts |

Principles for building the route tree:

1. Place specific and special-case conditions before general ones. Delivery-path failure alerts must match before general critical routes.
2. Define a root receiver so every alert has a destination.
3. Use `team` and `service` to partition ownership; add `environment` or `cluster` when operational scope requires it.
4. Never use a warning route as the default catch-all for invalid labels.
5. Enable `continue` on sibling routes only when you genuinely want fan-out to multiple receivers. By default, a matching route stops evaluation of subsequent sibling routes.
6. Keep grouping keys narrow enough to avoid merging alerts from different teams or services. Avoid putting `instance` or `pod` into group keys if the goal is grouping multiple replicas of one incident.

### Illustrative Alertmanager Configuration

This is a sample configuration for sandbox practice. Endpoints use `example.invalid` and must be replaced with mock endpoints or authorized endpoints in your environment. This config only illustrates routing; acknowledgement and escalation policies live in the on-call system behind the receivers.

~~~yaml
global:
  resolve_timeout: 5m

route:
  receiver: default-triage
  group_by:
    - alertname
    - team
    - service
    - environment
    - cluster
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - alertname="AlertDeliveryPathDown"
      receiver: backup-ops
      group_wait: 5s
      group_interval: 1m
      repeat_interval: 5m

    - matchers:
        - severity="critical"
        - team="payments"
      receiver: payments-oncall
      group_wait: 10s
      group_interval: 2m
      repeat_interval: 30m

    - matchers:
        - severity="critical"
      receiver: platform-critical
      group_wait: 10s
      group_interval: 2m
      repeat_interval: 30m

    - matchers:
        - severity="warning"
      receiver: team-chat

    - matchers:
        - severity="info"
      receiver: low-priority

receivers:
  - name: default-triage
    webhook_configs:
      - url: https://triage.example.invalid/alertmanager
        send_resolved: true

  - name: backup-ops
    webhook_configs:
      - url: https://backup.example.invalid/alertmanager
        send_resolved: true

  - name: payments-oncall
    webhook_configs:
      - url: https://oncall.example.invalid/alertmanager/payments
        send_resolved: true

  - name: platform-critical
    webhook_configs:
      - url: https://oncall.example.invalid/alertmanager/platform
        send_resolved: true

  - name: team-chat
    webhook_configs:
      - url: https://chat.example.invalid/hooks/alerts
        send_resolved: false

  - name: low-priority
    webhook_configs:
      - url: https://tickets.example.invalid/alerts
        send_resolved: false
~~~

**How to read the configuration:**

- The root receiver is `default-triage`, ensuring alerts lacking severity or carrying unexpected labels still have a target.
- `AlertDeliveryPathDown` is evaluated first so it does not fall into ordinary critical routes.
- Payments critical alerts match the specific route before the general critical route.
- Critical alerts for other teams or missing `team` go to `platform-critical`. Platform must have a workflow to triage and assign the owner.
- Warning and info alerts go to less intrusive channels.
- `group_wait`, `group_interval`, and `repeat_interval` control notification grouping and reminder cadence. They are not human acknowledgement timers.

Route ordering is part of the logic. Placing the general critical route ahead of the Payments route causes Payments alerts to be captured early and never reach the specialized receiver. After any ordering change, rerun the entire route matrix.

## 6. Designing the Escalation Policy

Alertmanager selects receivers and sends notifications; it does not track whether an on-call responder acknowledged within a deadline. Implement escalation policies in your on-call management system or an orchestration service with incident state and timers.

Practice policy for critical alerts:

| Time from initial dispatch | Condition | Recipient/channel | Action |
|---|---|---|---|
| T+0 | Critical alert received | Primary Payments on-call | Send high-priority page |
| T+5 minutes | No valid acknowledgement | Secondary Payments on-call | Escalate while preserving the same incident |
| T+10 minutes | Still unacknowledged | Incident commander or on-call lead | Call via high-wakefulness channel |
| T+15 minutes | Still unacknowledged | Fallback voice/SMS channel and ops lead | Trigger unacknowledged-incident procedure |

This is a sample escalation schedule, not an executable config for a specific vendor. When implementing in an on-call tool, clearly define:

- Whether timers count from the first dispatch or the most recent retry.
- What counts as acknowledgement: must a responder actively accept the incident, or are automated replies accepted?
- Who has authority to acknowledge, reassign, snooze, and resolve.
- Whether escalation stops when anyone accepts or only when the accountable responder confirms.
- If the primary acknowledges without posting updates, whether an inactivity escalation policy is needed.
- Resolved incidents must cancel pending escalation steps and stop further pages.
- Every dispatch, retry, acknowledgement, reassignment, and resolution must carry a timestamp and actor for auditing.

**Crucial rule:** acknowledgement stops calling the next person; it does not close the incident. Only close an incident when the signal recovers and the responder confirms user impact has ended. If only `provider accepted` occurred without human acknowledgement, escalation timers must keep running.

Do not space escalation steps so closely that responders lack time to read and assess the alert. Nor should pages repeat endlessly. Use bounded retries, increasing backoff, and deduplication by incident/group key.

## 7. Designing Fallback Channels and Independent Failure Domains

A fallback channel is only useful if it keeps working during scenarios that break the primary channel. Map the failure domain of each component:

- Alertmanager and outbound networking.
- Notification gateway or webhook gateway.
- Push/email/SMS/voice providers.
- DNS, TLS certificates, secrets, and credentials.
- Responder's device or app.
- On-call schedule and escalation policy system.

Do not treat two endpoints as independent paths if they share the same gateway, credentials, provider, or network path. The backup channel must differ across the most critical failure domains.

### Handling Two Failure Scenarios

**Scenario A — Alertmanager is healthy, but primary gateway fails**

1. Primary gateway returns errors or fails to produce receipts within deadline.
2. Gateway or independent monitor logs a delivery failure.
3. An `AlertDeliveryPathDown` signal is sent to Alertmanager if Alertmanager remains reachable.
4. The special route directs that signal to `backup-ops`.
5. The on-call system opens an incident for the primary delivery path and uses SMS/voice or an alternate provider to notify.

**Scenario B — Alertmanager stops working**

1. A watchdog running outside Alertmanager's failure domain detects missing heartbeats or synthetic notifications.
2. The watchdog directly calls the backup service or an independent provider.
3. The fallback channel notifies Platform that Alertmanager or the alerting pipeline is unavailable.
4. On-call restores the alerting path and audits alerts generated during the outage.

The watchdog must never depend on Alertmanager itself to report that Alertmanager is down. If fallback signals still traverse the same Alertmanager instance, an Alertmanager failure destroys both primary and fallback alerts.

### Alertmanager Limitations to Understand

When a webhook receiver fails, Alertmanager retries notifications based on internal configuration and state. Routing rules do not automatically fail over to a sibling receiver simply because the first receiver's HTTP request failed. Putting two webhooks under one receiver creates fan-out to multiple integrations, not conditional failover.

Therefore, choose one intentional design:

- A gateway accepts one request, performs bounded retries, and fails over to a backup provider when the primary fails.
- An independent watchdog detects missing receipts and triggers the fallback channel.
- Simultaneous fan-out to two channels for ultra-high-impact alerts, accepting the extra cost and noise.

Do not describe fan-out as failover. Document channel-switching criteria, timeouts, retry limits, where receipts are stored, and how to prevent duplicate pages during failover from primary to backup.

### Fallback Channel Checklist

- [ ] Backup provider or gateway has a sufficiently independent failure domain.
- [ ] Fallback credentials and network paths are tested periodically.
- [ ] A synthetic alert is sent end-to-end through the fallback path with receipt verification.
- [ ] A watchdog external to Alertmanager detects Alertmanager outages.
- [ ] Bounded retries, backoff, and jitter are configured; no infinite retries.
- [ ] Idempotency key or incident key prevents opening multiple incidents for one outage.
- [ ] A runbook exists for when the fallback channel activates.
- [ ] An owner is assigned to restore the primary channel and confirm failback.
- [ ] Secrets, webhook URLs, and personal data never appear in public logs or alert content.

## 8. Running the Lab

Execute in a sandbox environment using simulated endpoints. Never intentionally break production providers or flood production responders with test pages.

### Step 1 — Declare Owners and Labels

Create a test alert with `alertname`, `team`, `service`, `environment`, `severity`, and `cluster` labels. Confirm Payments owns production checkout. Create an additional critical alert missing `team` to test the default route.

Record:

- Who owns the checkout service.
- Who are primary and secondary on-call.
- Who receives alerts when `team` is undefined.
- Which runbook and dashboard are linked in the alert.

### Step 2 — Build the Routing Table

Use the table in Section 5 as a baseline. For each row, write a specific label set and expected receiver. Verify specific routes precede general routes. Clearly state which alerts page and which only send chat or tickets.

### Step 3 — Load Config in Sandbox

Save the sample Alertmanager configuration to a test file. Replace endpoints with authorized mock receivers or test webhooks. Validate syntax before loading:

~~~bash
amtool check-config alertmanager.yml
~~~

If your `amtool` version includes a route testing subcommand, check `--help` for that exact version to confirm syntax:

~~~bash
amtool config routes test --help
~~~

Then simulate each label set and compare actual receivers against the routing table. Never treat valid syntax as proof of correct routing.

### Step 4 — Create Escalation Policy

In the sandbox on-call tool, create a schedule with simulated primary, secondary, and incident commander roles. Configure T+0, T+5, T+10, and T+15 milestones per the Section 6 table.

Run at least twice:

- Run 1: primary acknowledges before T+5. Verify subsequent escalation steps cancel.
- Run 2: nobody acknowledges. Verify secondary and incident commander receive notifications at the scheduled times.

Record actual timestamps for dispatch, provider accepted, acknowledgement, and escalation. Compare against policy targets.

### Step 5 — Simulate Primary Channel Failure

Configure the mock gateway to return HTTP 5xx or withhold receipts beyond the deadline. Confirm the system logs delivery failures, triggers the fallback channel, and does not confuse delivery failures with unacknowledged responders.

Next, simulate Alertmanager heartbeat loss. Stop or isolate the sandbox instance, then verify the independent watchdog sends an alert directly to the backup channel. If the watchdog also depends on Alertmanager, the design fails requirements.

### Step 6 — Verify Recovery

Restore the gateway and Alertmanager. Confirm synthetic notifications succeed, receipts are recorded, and delivery-path alerts resolve. Confirm incidents opened during the outage retain a complete audit trail. Switch back to the primary path only after end-to-end verification passes, not just because the endpoint returned HTTP 200.

### Step 7 — Record Results

Archive the config, routing table, escalation policy, test matrix, receipt logs, and runbook. Record pass/fail outcomes, observed latencies, and root causes of any deviations. Every defect needs an owner and remediation action.

## 9. Mandatory Test Matrix

| ID | Scenario | Expected result | Evidence to archive |
|---|---|---|---|
| R1 | critical, team=payments, service=checkout | Routes to payments-oncall | Selected receiver and receipt |
| R2 | critical, team=inventory | Routes to platform-critical or declared owner route | Receiver and triage rationale |
| R3 | critical missing team | Routes to default critical route and logs metadata error | Alert labels and route log |
| R4 | checkout warning | Routes to team-chat, no page | Chat receipt |
| R5 | unsupported severity | Routes to default-triage | Triage log |
| E1 | Primary acknowledges before T+5 | Halts further escalation | Ack timestamp and policy state |
| E2 | Unacknowledged at T+5 | Calls secondary on-call | Timestamp and recipient |
| E3 | Unacknowledged at T+10 | Calls incident commander | Timestamp and audit trail |
| E4 | Incident resolved before next escalation milestone | Cancels pending escalation steps | Incident state |
| F1 | Primary gateway returns errors | Activates backup per policy | Failure record, backup receipt |
| F2 | Provider accepts request but no acknowledgement | Escalates on schedule | Provider status and escalation log |
| F3 | Alertmanager loses heartbeat | Independent watchdog alerts via backup | Watchdog event and receipt |
| F4 | Primary gateway recovers | Synthetic test passes, primary path re-verified | Post-recovery receipt |
| G1 | Multiple instances with same alertname/service | Grouping reduces notifications while preserving scope | Alert count and group count |
| G2 | Two services with different owners fire simultaneously | Not merged into a single misowned incident | Group labels and receiver |

A test passes only with observable evidence. For example, seeing a receiver in the UI does not prove on-call received it; a receipt or audit record from the corresponding component is required.

## 10. Critical Alert Handling Runbook

When on-call receives a critical page:

1. Acknowledge in the on-call tool to stop unnecessary escalation. If unable to handle, explicitly reassign to an accountable responder.
2. Read `summary`, `description`, `service`, `environment`, `severity`, and `runbook_url`. Confirm the alert is in production and matches the service scope.
3. Open dashboards and check error rate, latency, traffic, saturation, dependencies, and SLO burn rate.
4. Scope the impact: entire service, one cluster, one region, or a subset of customers.
5. Execute mitigation steps per runbook. Log changes, actor, and timestamp.
6. Verify recovery signals over a sufficient observation window to avoid closing on brief dips.
7. Confirm the alert stopped firing, resolved notification was sent, and the incident is closed by the accountable responder.
8. Record root cause, detection time, dispatch time, acknowledgement time, mitigation time, and recovery time.

When receiving `AlertDeliveryPathDown`:

1. Inspect the primary gateway, DNS, TLS, credentials, quotas, and provider status.
2. Verify the backup channel received notifications using actual receipts.
3. Check queues and retrying notifications; determine if any expired or entered a dead-letter queue.
4. Do not silence source alerts just to reduce noise. If a silence is needed, set an expiration, reason, owner, and confirm an active alternate channel.
5. Restore the primary delivery path, run an end-to-end synthetic test, and close the incident only after obtaining a receipt.
6. Verify alerts generated during the outage were handled or safely replayed.

## 11. Measuring Routing and Escalation Quality

Track the following metrics by `service`, `team`, `environment`, and `severity` using a cardinality-controlled label set:

| Metric | Meaning | Usage |
|---|---|---|
| notification_attempts_total | Total delivery attempts | Correlate outbound notification volume |
| notification_delivery_failures_total | Failed delivery attempts | Detect provider/gateway errors |
| notification_delivery_latency_seconds | Latency from dispatch to receipt | Evaluate delivery path speed |
| oncall_ack_latency_seconds | Time from page to acknowledgement | Evaluate responder responsiveness |
| oncall_escalations_total | Escalation count | Detect understaffed schedules or misroutes |
| backup_channel_activations_total | Fallback channel activation count | Track primary channel reliability |
| alert_route_mismatch_total | Alerts not matching expected owner | Improve label contracts |

Distinguish two objective types:

- **Delivery objective:** percentage of notifications confirmed by provider or destination within target latency.
- **Human response objective:** percentage of critical incidents acknowledged by on-call within target time.

Never combine both metrics into a single ratio. A provider may function properly while responders fail to answer; conversely, responders may get paged via backup even when the primary provider is down.

When analyzing, use percentiles and segment by severity. Averages can hide extreme delays in critical pages. Track fallback counts, escalation counts, and ownerless alert ratios; the goal is not to lower these numbers by turning off alerts, but by fixing root causes.

## 12. Common Mistakes and Troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| Critical goes to default-triage | Typo in `team` or `severity` label | Inspect actual labels and matchers |
| Payments critical goes to Platform | General route precedes specific route | Reorder routes and run test R1 |
| Warning alerts wake on-call | Wrong severity mapping or overlapping routes | Inspect rules and route tree |
| One incident generates too many pages | Overly granular group key, too-short repeat interval | Inspect `group_by`, `group_wait`, and `repeat_interval` |
| Provider accepted but nobody acknowledged | Monitoring provider status only | Check device receipts and escalation policy |
| No alert when primary gateway fails | Missing watchdog or backup shares failure domain | Inspect failure domains and synthetic tests |
| Alertmanager stops without alerting | Watchdog routes through Alertmanager | Move watchdog to an independent failure domain |
| Backup triggers continuously | Receipts unconfirmed or timeout too short | Check callbacks, clocks, retries, and idempotency |
| Resolved incident keeps escalating | Timers not canceled or resolve state out of sync | Inspect state machine and resolved webhooks |
| Two services with different owners merged | Missing `team`/`service` in `group_by` | Add separating keys and check cardinality |

## 13. Acceptance Criteria

The lab meets requirements when all conditions below are proven by tests:

- [ ] Every alert has a receiver, including alerts missing metadata.
- [ ] Production checkout critical alerts reach Payments.
- [ ] Ownerless critical alerts reach the default triage route with audit trails to fix metadata.
- [ ] Warnings do not page outside policy.
- [ ] Grouping never merges services owned by different teams.
- [ ] Valid acknowledgement stops pending escalation steps.
- [ ] Provider acceptance without human acknowledgement still triggers escalation on schedule.
- [ ] Primary gateway failure activates the fallback channel as designed.
- [ ] Alertmanager outages are still detected by an external watchdog.
- [ ] The primary path is considered recovered only after a synthetic test returns a receipt.
- [ ] Runbooks, owners, schedules, and audit trails are accessible during incident response.
- [ ] Delivery, acknowledgement, escalation, and fallback metrics are recorded separately.

## 14. Reinforcement Exercises

**Exercise A — Route Classification:** Create five label sets: Payments critical, critical without `team`, Payments warning, Platform info, and `alertname=AlertDeliveryPathDown`. Predict receivers before testing, then compare with actual results. Explain any discrepancies.

**Exercise B — Escalation:** Run a simulated incident with no acknowledgement for 12 minutes. Plot the timeline of dispatch, provider accepted, T+5, T+10, and final state. Rerun with an acknowledgement at minute four and prove escalation cancels.

**Exercise C — Fallback:** Make the primary gateway return errors, then drop the sandbox Alertmanager heartbeat. Identify which component detects each failure, which component sends the backup notification, and which shared failure domains could still break both paths.

**Exercise D — Improvement:** Suppose 20% of critical alerts hit the default route due to missing `team` labels. Propose improvements to rule templates, CI/deployment validation, and tracking dashboards. Do not solve this by routing all alerts to a single on-call team.

### Self-Assessment Questions

1. Why cannot `provider accepted` replace human responder acknowledgement?
2. Why must specific critical routes precede general critical routes?
3. When is fan-out to two channels reasonable, and how does it differ from failover?
4. In which components must the watchdog be independent of Alertmanager?
5. Once an incident is acknowledged, what states must still be monitored?
6. What evidence is required to conclude the primary channel has safely recovered?

A solid design must answer three things under all circumstances: who owns the alert, who takes over if the first responder does not answer, and how operations still learns of an outage if the primary delivery path fails.
