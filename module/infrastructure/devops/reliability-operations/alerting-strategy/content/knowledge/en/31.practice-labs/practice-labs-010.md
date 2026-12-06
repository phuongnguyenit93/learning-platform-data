# Simulating an Alert Storm and Evaluating Noise Reduction

This lab puts you in the role of operating the checkout service during an incident where many signals fire simultaneously. The goal is to transform a dense flood of alerts into a small set of notifications with clear owners and actionable guidance. You will generate simulated incident data, distinguish root signals from symptoms, configure grouping and inhibition, route by on-call team, attach runbooks, and test both successful noise reduction and scenarios risking suppression of user impact.

Within DEVOPS_ALERTING_STRATEGY, evaluate alert quality based on service health, SLOs, and user impact. A system that reduces notification counts while dropping critical SLO alerts is still a poor alerting system.

## 1. Objectives and Completion Criteria

After this lab, you will be able to:

- Distinguish an alert instance, a notification group, and a delivered notification.
- Identify direct user-impact signals, root-cause signals, and symptom signals.
- Choose stable grouping labels to combine replicas of one incident while preserving boundaries across services, on-call teams, and severities.
- Write conditional inhibition rules that suppress symptoms only when covered by an appropriate cause alert.
- Route alerts to service-owning teams and escalate critical alerts to incident response channels.
- Test the pipeline from alert firing to notification delivery, verifying recipients, timing, and runbook links.
- Quantify notification reduction, inhibited alert counts, and retained user-impact alerts.

You are complete when you have testable configs, before/after result tables, a concise runbook, and evidence for key test cases. Never use reduced notification count as the sole criterion.

## 2. Incident Scenario

You operate an e-commerce platform's checkout service. The request-based availability SLO is 99.9%. For a time-based SLO over a 30-day window, the error budget equals roughly 43.2 minutes of outage; for a request-based SLO, calculate the budget against total valid requests. Here, a 5% error rate against a 0.1% error budget corresponds to roughly a 50x burn rate in the measured window.

A payment provider starts timing out. Retries amplify load, several checkout pods become unavailable, and the order processing queue backs up. Simultaneously, a node triggers a disk pressure alert. Signals arrive close together, yet not all share the same root cause or impact severity.

Simulation includes 16 alert instances:

| Alert | Instance count | Key labels | Meaning |
|---|---:|---|---|
| CheckoutSLOBurnCritical | 1 | service=checkout, team=payments, severity=critical | Checkout error ratio exceeds threshold, impacting users |
| CheckoutPodUnavailable | 12 | service=checkout, team=payments, severity=warning | Multiple checkout pods unavailable; instances differ by pod/instance |
| CheckoutQueueBacklogHigh | 1 | service=checkout, team=payments, severity=warning | Pending orders backlog growing |
| PaymentProviderTimeoutHigh | 1 | service=payment-provider, team=payments, severity=warning | Payment dependency timing out |
| NodeDiskPressure | 1 | service=platform, team=platform, severity=warning | Infrastructure signal needing platform team inspection |
| **Total** | **16** | | |

All alerts in the example share `cluster=prod-a`. `pod` and `instance` labels appear only on the 12 `CheckoutPodUnavailable` alerts. Assume Prometheus or a test event emitter sends alerts to a dedicated lab Alertmanager instance.

Primary event sequence:

1. T+0: `PaymentProviderTimeoutHigh` begins firing.
2. T+2 minutes: `CheckoutSLOBurnCritical` fires after the error ratio persists long enough.
3. T+3 minutes: 12 `CheckoutPodUnavailable` instances fire.
4. T+4 minutes: `CheckoutQueueBacklogHigh` fires.
5. T+5 minutes: `NodeDiskPressure` fires.

This ordering ensures the SLO alert already exists when pod alerts arrive, allowing clear verification of inhibition. In testing, you will invert this order to observe what happens when the source alert arrives late.

## 3. Preparing Data and Baseline

Execute in a dedicated sandbox namespace, cluster, or Alertmanager instance. Never send test alerts to production Alertmanager and never use real webhooks or phone numbers in the lab.

Prepare:

- A dataset or event emitter capable of generating alerts with specific labels and timestamps.
- A Prometheus rule file to validate expression syntax and alert labels.
- An Alertmanager configuration file to test grouping, inhibition, and routing.
- A local webhook sink or notification logger to inspect invoked receivers. Without a sink, validate configs and routes via CLI tools and clearly note that live delivery was not verified.
- Dashboards or queries displaying error ratio, request volume, latency, pod health, and queue backlog.

Record the baseline prior to noise reduction. If every alert instance produced a separate notification, the scenario generates 16 notifications. This is a hypothetical baseline; production setups may already have default grouping.

Verify mandatory labels exist on every alert:

| Label | Purpose |
|---|---|
| cluster | Separates incidents across clusters |
| team | Selects the accountable receiving team |
| service | Identifies affected service and inhibition scope |
| alertname | Identifies signal type |
| severity | Selects priority and delivery policy |

Labels like `pod`, `instance`, `namespace`, or `region` can be included for troubleshooting. Do not put every volatile label into `group_by`, or each pod/instance may form a separate group and defeat grouping.

## 4. Verifying SLO Signals and Symptoms

Before configuring Alertmanager, confirm the SLO alert reflects real user impact. The sample Prometheus rule below assumes `http_requests_total` carries `service` and `code` labels:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutSLOBurnCritical
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1e-9)
          ) > 0.05
        for: 2m
        labels:
          cluster: prod-a
          team: payments
          service: checkout
          severity: critical
        annotations:
          summary: "Checkout error rate exceeds 5%"
          description: "Check error ratio, request volume, and payment dependency."
          runbook_url: "https://runbooks.example/checkout"

      - alert: CheckoutPodUnavailable
        expr: |
          kube_deployment_status_replicas_available{namespace="prod", deployment="checkout"}
          <
          kube_deployment_spec_replicas{namespace="prod", deployment="checkout"}
        for: 3m
        labels:
          cluster: prod-a
          team: payments
          service: checkout
          severity: warning
        annotations:
          summary: "Checkout available replicas below desired count"
          description: "Check pods, nodes, rollouts, and checkout dependencies."
          runbook_url: "https://runbooks.example/checkout"
~~~

These expressions are illustrative and must match your real metric names, labels, and SLI definitions. Error ratios are meaningful only with sufficient requests; add minimum traffic guards or synthetic/blackbox signals to catch zero-traffic outages. Never infer service health simply because error ratio is low when traffic is zero.

For each alert, answer three questions:

1. Does this alert prove user impact, identify a likely root cause, or merely reflect an operational symptom?
2. What must the recipient do in the first 5 minutes after receiving the alert?
3. If this alert is inhibited, which signal guarantees the outage is still detected and handled?

`CheckoutSLOBurnCritical` is the user-impact signal and must always notify. `CheckoutPodUnavailable` is a symptom that can be inhibited while the corresponding SLO alert fires. Queue backlog and payment provider timeout alerts should stay visible because they provide diagnostic context and may persist after pods recover. `NodeDiskPressure` belongs to the platform team and must not be merged into the checkout incident merely because it fired around the same time.

## 5. Configuring Grouping

In Alertmanager, configure `group_by` on `cluster`, `team`, `service`, `alertname`, and `severity`. This groups the 12 `CheckoutPodUnavailable` instances into one notification group while keeping SLO, queue, payment provider, and node alerts separate.

~~~yaml
route:
  receiver: default-oncall
  group_by:
    - cluster
    - team
    - service
    - alertname
    - severity
  group_wait: 20s
  group_interval: 5m
  repeat_interval: 4h
~~~

Timing meanings:

- `group_wait`: waits briefly before the first notification to batch alerts arriving close together. Too long delays response; too short fires multiple notifications before related signals appear.
- `group_interval`: wait period before sending updates for a previously notified group when the group changes.
- `repeat_interval`: interval before re-notifying a group that remains firing. Align this with acknowledgement and escalation policies; never use a long `repeat_interval` to hide an unacknowledged critical alert.

Across the scenario's 16 alert instances, grouping yields 5 notification groups:

| Notification group | Alert instance count |
|---|---:|
| CheckoutSLOBurnCritical | 1 |
| CheckoutPodUnavailable | 12 |
| CheckoutQueueBacklogHigh | 1 |
| PaymentProviderTimeoutHigh | 1 |
| NodeDiskPressure | 1 |
| **Total** | **16 instances / 5 groups** |

The grouping factor is 16 / 5 = 3.2 alert instances per group. Compared to a one-notification-per-instance baseline, notification groups drop from 16 to 5, a 68.75% reduction. This reduces delivery count; alert instances still exist and remain visible in the monitoring UI.

Do not add `pod`, `instance`, or request ID to `group_by` when aiming to combine copies of one alert. Conversely, do not omit `cluster`, `team`, or `service` if doing so could merge independent incidents or misroute alerts to the wrong team.

## 6. Configuring Inhibition

Inhibition is appropriate only when a firing source alert strongly explains a specific target alert. Here, `CheckoutSLOBurnCritical` can inhibit `CheckoutPodUnavailable` sharing the same `cluster`, `service`, and `team`. It must not inhibit the SLO alert itself, queue backlog, provider timeouts, or node alerts.

Add the following rule under Alertmanager's `inhibit_rules`:

~~~yaml
inhibit_rules:
  - source_matchers:
      - 'alertname = "CheckoutSLOBurnCritical"'
      - 'severity = "critical"'
    target_matchers:
      - 'alertname = "CheckoutPodUnavailable"'
    equal:
      - cluster
      - service
      - team
~~~

Reading the rule in order:

- Source must be `CheckoutSLOBurnCritical` with `critical` severity.
- Target is strictly `CheckoutPodUnavailable`.
- Both alerts must share `cluster`, `service`, and `team`.
- The source alert is never inhibited by this rule; user-impact alerts continue to be delivered.

Avoid broad catch-all rules like "critical inhibits all warnings in the same cluster." Overly broad rules can mask queue backlogs, dependency errors, or other services' symptoms. Never create circular inhibition pairs. Every rule needs an operational justification, strict label scoping, and test cases proving which alerts are allowed to be suppressed.

Note: in Alertmanager, labels used in `equal` must be standardized and consistently present. Missing label values on both source and target can match as identical empty strings, widening scope unexpectedly. Verify required labels before enabling the rule.

Under the primary event sequence, the SLO alert is already firing before the 12 pod alerts arrive. Inhibition removes the pod alerts from notifications; `CheckoutSLOBurnCritical`, `CheckoutQueueBacklogHigh`, `PaymentProviderTimeoutHigh`, and `NodeDiskPressure` remain active. That leaves 4 notification groups containing 4 actionable alert instances. Compared to the 16 individual notifications baseline, groups drop to 4—a 75% reduction.

## 7. Routing to On-Call Teams

Route by `team` label so service owners receive their alerts. Critical alerts also forward to a shared incident channel. Set `continue: true` on team routes so critical alerts continue matching the severity route and deliver to both destinations.

~~~yaml
route:
  receiver: default-oncall
  group_by:
    - cluster
    - team
    - service
    - alertname
    - severity
  group_wait: 20s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - 'team = "payments"'
      receiver: payments-oncall
      continue: true
    - matchers:
        - 'team = "platform"'
      receiver: platform-oncall
      continue: true
    - matchers:
        - 'severity = "critical"'
      receiver: incident-pager

receivers:
  - name: default-oncall
    webhook_configs:
      - url: "http://127.0.0.1:9080/default"
        send_resolved: true
  - name: payments-oncall
    webhook_configs:
      - url: "http://127.0.0.1:9080/payments"
        send_resolved: true
  - name: platform-oncall
    webhook_configs:
      - url: "http://127.0.0.1:9080/platform"
        send_resolved: true
  - name: incident-pager
    webhook_configs:
      - url: "http://127.0.0.1:9080/incidents"
        send_resolved: true
~~~

These URLs are illustrative local webhook sink addresses. Replace them with sandbox mock receivers during delivery testing; never include tokens, passwords, or production endpoints in lab documents or configs.

Expected routing results:

| Alert | Expected receiver | Rationale |
|---|---|---|
| CheckoutSLOBurnCritical | payments-oncall and incident-pager | Owning team handles service while critical incident flow triggers |
| CheckoutQueueBacklogHigh | payments-oncall | Checkout signal requiring investigation |
| PaymentProviderTimeoutHigh | payments-oncall | Payment dependency falls under payments team |
| NodeDiskPressure | platform-oncall | Infrastructure owned by platform team |
| CheckoutPodUnavailable while critical SLO fires | No separate notification | Inhibited; impact context remains in the SLO alert |

Test the default route as well. Alerts missing `team` or carrying an undeclared team must reach the default receiver and be flagged as label quality defects to fix. Never leave alerts with no receiver.

## 8. Runbook for Notifications

Every alert capable of waking an on-call responder must link to a runbook concise enough to initiate response. The checkout runbook can follow this structure:

### Runbook: Checkout error budget burn

**Trigger signal:** `CheckoutSLOBurnCritical` firing, error ratio exceeds 5% over a 5-minute window and holds for 2 minutes.

**Impact to confirm:** checkout failure rate, affected request volume, impacted regions/clusters, latency, and payment status. Check SLO dashboards and synthetic checkout before concluding impact scope.

**First 5-minute actions:**

1. Confirm the alert is still firing and correlate start time with the error ratio dashboard.
2. Check `PaymentProviderTimeoutHigh`, per-dependency timeout rates, and recent service changes.
3. Check pods, rollouts, queue backlog, and error distribution by cluster/region.
4. If correlated with a recent release, evaluate rollback per the team's release procedure.
5. If payment dependency is the culprit, apply fallback options or retry limits approved in the service runbook.
6. Log coordinator, impact scope, attempted mitigations, and next update time.

**Escalation criteria:** no acknowledgement within the on-call SLA; impact spreads to another cluster; error ratio keeps climbing; or error budget burn outpaces team mitigation capacity. Escalate via `incident-pager` and page dependency owners per the active on-call directory.

**Closure criteria:** error ratio returns within thresholds, synthetic checkout passes continuously over the team's verification window, queue backlog drains steadily, alert is resolved, and SLO dashboard shows no abnormal burn. Record root cause, impact duration, and post-incident follow-ups.

**Link:** place the real runbook URL in the alert's `runbook_url` annotation. Verify the URL opens from on-call environments and requires no permissions responders lack.

## 9. Testing the Alerting Pipeline

Run syntax checks before sending alerts. Example with Prometheus and Alertmanager:

~~~sh
promtool check rules checkout-alerts.yml
amtool check-config alertmanager.yml
~~~

If your tool versions support route testing, test routes with label sets representing payments critical, payments warning, platform warning, and alerts missing `team`. Then send the simulated alert set to the sandbox Alertmanager or use a mock webhook sink to record receiver, group key, timestamps, and alert lists per notification.

Execute the test matrix:

| Test case | Input data | Required result |
|---|---|---|
| T1 – Pod storm with SLO | 1 `CheckoutSLOBurnCritical` and 12 `CheckoutPodUnavailable` sharing cluster/service/team | Critical SLO alert delivered; 12 pod alerts inhibited |
| T2 – Pod anomaly without SLO | 12 `CheckoutPodUnavailable`, no `CheckoutSLOBurnCritical` | One pod group sent to `payments-oncall`; not inhibited |
| T3 – Independent queue | `CheckoutSLOBurnCritical` and `CheckoutQueueBacklogHigh` | Queue alert still delivered; inhibition does not hide queue |
| T4 – Dependency | `PaymentProviderTimeoutHigh` | Delivered to `payments-oncall` |
| T5 – Infrastructure | `NodeDiskPressure` with `team=platform` | Delivered to `platform-oncall` |
| T6 – Critical routing | `CheckoutSLOBurnCritical` with `team=payments` | Delivered to both `payments-oncall` and `incident-pager` |
| T7 – Missing label | Alert lacking `team` or `service` | Hits default receiver or flagged as invalid metadata; never silently dropped |
| T8 – Late source | Pod alerts sent first; SLO critical fires later | First pod notification may already send; inhibition applies only while source fires and does not retract sent notifications |
| T9 – Recovery | Source alert resolves while pod alerts keep firing | Pod alerts are uninhibited and routed normally |
| T10 – Repeat | One critical alert stays firing across `repeat_interval` | Repeats per policy with proper escalation/acknowledgement |

In T8, watch `group_wait`. If pod alerts ship after 20 seconds while the SLO alert only appears after 2 minutes, the initial pod notification reaches on-call before inhibition activates. You can tune `group_wait` or source alert conditions, but never arbitrarily lengthen wait times just to get fewer alerts. Balance detection time, delivery speed, and noise.

In T9, verify still-firing pod alerts notify again. This prevents inhibition from hiding lingering symptoms after the cause clears while the service has not fully recovered.

For each run, record:

- Alert firing timestamp, notification dispatch time, and receiver receipt time.
- Group key and labels used for grouping.
- Which alerts were inhibited, which source alert triggered inhibition, and matched `equal` labels.
- Actual receiver, delivery count, resolved state, and delivery errors if any.
- Runbook link and action expected of recipients.

## 10. Evaluating Noise Reduction

Compute metrics from simulation logs:

| Metric | Expected scenario result | Interpretation |
|---|---:|---|
| Input alert instances | 16 | Total firing signals before grouping/inhibition |
| Notification groups after grouping | 5 | 12 pod alerts combined into one group |
| Inhibited pod alerts | 12 | Symptom covered by critical SLO alert |
| Remaining notification groups | 4 | SLO, queue, dependency, and node remain visible |
| Group reduction vs. 16 separate notifications baseline | 75% | Valid only under the one-notification-per-instance baseline |
| Lost user-impact alerts | 0 | `CheckoutSLOBurnCritical` still delivered |

Also assess operational quality:

- **Coverage:** every critical SLO signal and every independent actionable signal produces a notification or has a defined handling path.
- **Inhibition accuracy:** only the 12 `CheckoutPodUnavailable` instances are suppressed in T1; queue, dependency, and node are unmasked.
- **Latency:** critical notifications ship within agreed limits, including `group_wait` and receiver latency.
- **Routing:** actual receivers match owning teams; critical goes to both service owners and incident response.
- **Actionability:** notifications include summaries, impact descriptions, investigative labels, and accessible runbooks.
- **Resilience on recovery:** when an inhibition source resolves, persisting symptoms re-notify; when alerts resolve, receivers get resolved status if configured.

Never treat an inhibited alert as resolved. Inhibition only alters notification delivery; alert states and investigative data must stay visible in the system. If notification volume drops at the expense of slower detection, lost SLO alerts, or responders unsure how to act, treat the configuration as failing.

## 11. Deliverables and Cleanup

Complete a lab record containing:

1. Syntax-validated rule and Alertmanager configuration files.
2. Table showing 16 input alert instances, 5 groups after grouping, and 4 groups after inhibition.
3. Logs proving `CheckoutSLOBurnCritical` still delivered and 12 pod alerts were accurately scoped and inhibited.
4. T1–T10 results, including late-arriving source and resolved-source scenarios.
5. Runbook, target receivers, and actual notification timings.
6. Labels or rules needing standardization before production rollout.

After archiving evidence, clear test alerts from the sandbox, stop the webhook sink, and restore the lab configuration to baseline. Never alter production alerts during cleanup.

## 12. Self-Assessment Questions

1. Why can 12 pod alerts be grouped into one notification group while still retaining `pod` labels in the payload for troubleshooting?
2. If you remove `service` from the `equal` list in inhibition, which alerts could be mistakenly inhibited?
3. Why should `CheckoutSLOBurnCritical` never be inhibited when `CheckoutPodUnavailable` fires?
4. If pod notifications already shipped before SLO critical fired, what can inhibition do and what can it not do?
5. When is a 20-second `group_wait` too long for an alert reflecting direct user impact?
6. What must be checked when an alert lacks `team` yet carries `severity="critical"`?
7. How do you prove grouping reduced responder wakeups without degrading incident detection?

A compliant design must explain where every alert goes, why it is sent or inhibited, who owns remediation, and what evidence proves users remain protected by SLO alerts.
