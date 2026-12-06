# Verifying Alert Resolution After Fault Remediation

An alert firing on time proves only half of its lifecycle. Once a fault is remediated, the system must recognize recovery, return the alert to a normal state, send a resolved notification if supported by the channel, and close the corresponding incident. If you only test when an alert starts, operations teams may receive pages without knowing when it is safe to wrap up handling; incidents can linger open indefinitely or close prematurely while faults persist.

This lesson belongs to the **Testing and Deployment** chapter of the `DEVOPS_ALERTING_STRATEGY` module—designing actionable operational alerts grounded in service health signals, SLOs, and user impact. The focus is testing the complete lifecycle from condition breach, through pending and firing, to recovery, resolved notifications, and verifying proper incident closure.

After this lesson, you will be able to:

- Distinguish alert rule states from notification and incident states.
- Verify that recovery conditions truly hold once a fault is fixed.
- Use `for` and `keep_firing_for` to dampen flapping without masking prolonged outages.
- Detect when missing metrics or No Data are mistaken for a healthy service.
- Test resolved notifications and incident closure at contact points/receivers.
- Build test cases covering both firing and recovery paths prior to deployment.

## 1. Testing the Full Alert Lifecycle

The basic lifecycle of an alert can be represented as follows:

```mermaid
stateDiagram-v2
  [*] --> Normal
  Normal --> Pending: Condition starts holding
  Pending --> Normal: Condition clears before for duration
  Pending --> Firing: Condition persists for full duration
  Firing --> Recovering: Condition begins recovering
  Recovering --> Firing: Fault condition reappears
  Recovering --> Normal: Hold-firing duration expires
  Firing --> Normal: Resolves immediately if hold-firing unconfigured
  Normal --> [*]
```

Displayed state names may vary across Prometheus, Grafana-managed alert rules, and Grafana versions. In Prometheus, states are typically inactive, pending, and firing; Grafana may display an additional recovering state when a keep-firing duration is configured. Check the state model of your deployed version. What must be verified are the actual transitions and behavior rather than relying on a single UI label.

A complete test must answer:

1. Which condition causes the alert to enter pending?
2. Does the condition persist for the full `for` duration to transition to firing?
3. When metrics return to normal, does the alert begin recovering?
4. How long does the alert remain firing per recovery hold settings?
5. If the fault reappears during the recovery period, does the alert stay firing without spawning an unintended new incident cycle?
6. When the alert truly resolves, does the contact point send a resolved notification?
7. Does the incident system receive the closure event for the exact open incident?

Do not conflate these three things:

| Item | Meaning | How to Verify |
|---|---|---|
| Alert resolved | Alert condition no longer holds and state returns to normal | Alert instances, state history, Prometheus `ALERTS` |
| Resolved notification | System sends notification that the alert ended | Notification logs, integration tests, mock receiver |
| Incident closed | Incident platform closes the open incident | Incident timeline, incident status, and dedup key |

An alert can resolve without sending a resolved notification if the integration disables end notifications. Conversely, a notification sent to a webhook does not prove the incident closed in the target system.

## 2. Defining Recovery Conditions

Firing conditions must describe a meaningful fault; clearing conditions must reflect the service genuinely returning to an acceptable state. For an error-ratio metric, a simple rule might be:

```promql
api_error_ratio{service="checkout"} > 0.05
```

When the ratio drops to or below 5%, the expression stops returning that alert instance. Before treating this as recovery, verify the metric uses the right denominator, has enough traffic, and reflects user outcomes. If request counts drop to 0 or the metric vanishes, the ratio may disappear even though the service is completely unhealthy.

A sound recovery condition typically exhibits:

- Built from the same SLI and same service/route scope as the firing condition.
- Sufficient traffic or synthetic signals to conclude serving capability.
- Fresh data, not a stale retained value or bad cache.
- Observed continuously across the chosen recovery window.
- Not artificially cleared by exporters, collectors, or datasources stopping data delivery.

### Never Treat Missing Metrics as Recovery

If a query stops returning series, Prometheus may stop generating alert instances from that expression. This can make alerts vanish even though the cause is lost telemetry. For Grafana-managed rules, behavior when queries return No Data or execution errors also depends on the rule's No Data/Error handling configuration.

Therefore:

- Never default No Data handling to Normal for critical alerts.
- Consider Keep Last State or No Data/Alerting states according to Grafana semantics and version; test this configuration explicitly.
- Maintain dedicated alerts for datasources, scrape targets, exporters, and metric freshness.
- For metrics that can disappear, use absence checks like `absent()` or `absent_over_time()` where appropriate.
- Check `up`, heartbeats, and synthetic probes to distinguish a healthy service from a monitoring system lacking data.

Example detecting an error-ratio metric that stopped appearing:

```promql
absent_over_time(
  api_error_ratio{service="checkout"}[5m]
)
```

This is a missing-telemetry signal, not proof that the service recovered. Route it to the metric pipeline owner or platform team for separate investigation.

## 3. Using `for` and `keep_firing_for` Properly

Two durations are frequently confused:

- **`for`:** the condition must remain continuously true for this duration before the alert transitions from pending to firing. It filters short spikes.
- **`keep_firing_for`:** after the condition ceases to be true, the alert stays firing for this duration before resolving. It reduces rapid open/close cycling when metrics flap or data briefly drops.

Example Prometheus rule:

```yaml
groups:
  - name: checkout-health
    rules:
      - alert: ApiErrorRatioHigh
        expr: api_error_ratio{service="checkout"} > 0.05
        for: 2m
        keep_firing_for: 3m
        labels:
          severity: page
          team: payments
        annotations:
          summary: "Checkout error ratio exceeded threshold"
          description: "Error ratio exceeded 5% during evaluation period."
```

In this example, the condition must hold for 2 minutes before firing. Once the error ratio returns to normal, the alert stays firing for up to 3 additional minutes before resolving if the condition does not recur. `for` and `keep_firing_for` are two separate stages; never add them together into a single detection threshold.

`keep_firing_for` does not prove the service was healthy throughout that period; it merely delays ending the alert. Nor does it replace SLI checks or synthetic transactions. Some faults should resolve immediately upon restoration so downstream consumers know the service is ready; for oscillating faults, a hold-firing window prevents rapid open/close notification churn. Choose based on impact and validate against real data.

Support and configuration syntax for `keep_firing_for` depend on Prometheus or Grafana versions. Check your rule evaluator version before using it. Grafana-managed rules may expose a Keep firing for field in UI or provisioning; do not assume Prometheus YAML syntax applies identically to every Grafana rule format.

### Distinguishing Recovery Hold from Notification Intervals

`group_wait`, `group_interval`, and `repeat_interval` belong to Notification Policies/Alertmanager. They control when notifications and repeats are sent, without changing when the alert rule transitions to firing or resolved.

For example:

- `for: 2m`: fault condition must persist 2 minutes before firing.
- `keep_firing_for: 3m`: after condition clears, stay firing up to 3 minutes more.
- `group_wait: 30s`: wait to batch alerts before the first notification.
- `group_interval: 5m`: minimum interval between update notifications in a group.
- `repeat_interval: 4h`: repeat cadence while a group still has unresolved alerts.

Never lengthen `group_interval` to substitute for a recovery hold. A rule may already have resolved while its resolved notification waits for the group cycle; verify actual delivery timing to receivers.

## 4. Testing with Data Containing Both Faults and Recovery

A test with only continuously rising fault data never proves an alert can resolve. Datasets must traverse at least three phases: normal, fault above threshold long enough to fire, then recovery staying normal long enough to resolve.

Example Prometheus rule and test:

```yaml
# rules.yml
groups:
  - name: checkout-health
    rules:
      - alert: ApiErrorRatioHigh
        expr: api_error_ratio{service="checkout"} > 0.05
        for: 2m
        keep_firing_for: 3m
        labels:
          severity: page
          team: payments
        annotations:
          summary: "Checkout error ratio exceeded threshold"
```

```yaml
# rules_test.yml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: alert fires and resolves after recovery hold
    interval: 1m
    input_series:
      - series: 'api_error_ratio{service="checkout"}'
        values: '0 0.08 0.08 0.08 0.01 0.01 0.01 0.01 0.01'

    alert_rule_test:
      - eval_time: 0m
        alertname: ApiErrorRatioHigh
        exp_alerts: []

      - eval_time: 3m
        alertname: ApiErrorRatioHigh
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: page
              team: payments
            exp_annotations:
              summary: "Checkout error ratio exceeded threshold"

      - eval_time: 6m
        alertname: ApiErrorRatioHigh
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: page
              team: payments
            exp_annotations:
              summary: "Checkout error ratio exceeded threshold"

      - eval_time: 8m
        alertname: ApiErrorRatioHigh
        exp_alerts: []
```

The sample series shows: minute 0 normal; minutes 1 through 3 exceeding threshold; from minute 4 returning to 1%. At minute 3, the alert has met `for: 2m` and must be firing. At minute 6, the alert remains within `keep_firing_for: 3m`; by minute 8, it must be resolved. Timestamps are chosen away from exact boundary ticks that could differ between rule evaluation logic and evaluation schedules.

Run tests with:

```bash
promtool check rules rules.yml
promtool test rules rules_test.yml
```

Run examples with a `promtool` version compatible with your deployed Prometheus. If your version does not yet support `keep_firing_for`, tests will report a parse error; do not ignore that error—determine a version-appropriate recovery design or perform a controlled upgrade.

## 5. Adding Key Recovery Edge Cases

A single test case cannot cover fluctuating metrics or disappearing telemetry. Include the following scenarios:

| Scenario | Data Progression | Expected Outcome |
|---|---|---|
| Fault shorter than `for` | Breaches threshold then recovers before pending period expires | Does not fire, sends no page |
| Sustained fault | Breaches threshold continuously for `for` | Fires exactly one alert instance |
| Stable recovery | Condition clears and remains clear past `keep_firing_for` | Alert resolves |
| Flap during recovery | Condition clears then reappears before hold-firing expires | Alert continues firing; does not resolve then reopen unexpectedly |
| Metric disappears | Series goes stale or query returns No Data | Not treated as healthy; telemetry alert or No Data policy handles it |
| Metric returns still failing | Series reappears with values still breaching threshold | Alert continues or transitions to firing per configured state model |
| One route recovers, another still fails | One alert instance normal, another still firing | Only the recovered instance resolves |
| Label change | `service`, `region`, or routing label changes between evaluations | Old instance resolves and new instance starts; not mistaken for recovery of the same alert |
| Datasource error | Query execution errors or times out | Error state handled separately, never assumed Normal |
| Deployment rollback | New rule version rolled back after firing | Old rule runs and state transitions cleanly |

### Verifying the Same Alert Instance

Grafana/Prometheus identifies an alert instance by alert name and label set. If labels change, the system may treat it as the old instance ending and a new instance starting. For example, putting `pod` or `build_id` in labels can spawn fresh instances during workload rollouts. In recovery tests, keep label sets stable to confirm the exact same instance transitions from firing to resolved.

Where labels must reflect environment or region, keep them stable throughout an alert's lifecycle. Avoid timestamps, request IDs, or volatile values as routing labels.

## 6. Verifying Resolved Notifications at Contact Points

A resolved rule does not automatically guarantee recipients receive an end notification. Depending on integration type, Grafana Contact points offer an option to disable resolved messages; Alertmanager receivers have `send_resolved`. Verify this setting for every integration in use.

Example Alertmanager webhook receiver:

```yaml
receivers:
  - name: payments-oncall
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/payments-webhook-url
        send_resolved: true
```

For Grafana-managed Contact points, check the resolved-message option on the integration in your version. If an integration does not support resolved notifications, document that behavior and define how incidents close in the target system.

During testing, inspect both firing and resolved payloads:

- Both payloads share the same alert identity or matching dedup key.
- Resolved payload carries an ended status and accurate timestamp.
- `service`, `team`, `environment`, `severity`, and routing labels stay consistent.
- Summary/description do not continue claiming the outage is ongoing after recovery.
- Receiver actually receives the resolved notification, not just firing notifications.

Some notification policies group multiple alerts together. When one alert instance resolves while others stay firing, notifications may be group updates containing both active and ended statuses. Only once every alert in the group resolves may the system send a group-resolved notification per integration settings. Test both single-instance resolution and full-group resolution.

## 7. Verifying Proper Incident Closure

Incident platforms typically correlate firing and resolved events using alert fingerprint, dedup key, or incident key. If the two events do not share the same identifier, the platform may open a brand-new incident instead of updating the old one, leaving the original incident dangling.

Verify:

1. Firing notification opens one incident or updates an existing one per dedup rules.
2. Resolved notification carries the exact dedup key or identity expected by the integration.
3. Incident transitions to resolved/closed per target platform configuration.
4. Ack (acknowledged receipt) is not confused with resolved (fault cleared).
5. If the alert re-fires during recovery, the incident continues or reopens per policy.
6. Timeline captures start, acknowledgement, recovery, and closure timestamps.

Never close an incident simply because an engineer acknowledged it. Acknowledgement only confirms ownership; the fault may still be active. Likewise, never use manual resolve actions as proof that a rule self-recovers. If manual closure workflows exist, test them separately while preserving the technical state's source of truth.

## 8. Testing in Grafana Before Deployment

For Grafana-managed alert rules, use Preview/Run queries to verify query outputs and alert conditions against sample data. Next, inspect state history or Alert instances to verify pending, firing, recovering, and normal transitions per version.

Staging test procedure:

1. Create an alert rule matching production, pointed at a test datasource and test receiver.
2. Feed normal data and verify Normal state.
3. Push metrics over threshold; verify Pending and transition to Alerting/Firing after the pending period.
4. Restore metrics; verify hold-firing duration and transition to Normal/Resolved.
5. Flap metrics back over the fault threshold during the recovery period; verify the alert does not emit an early resolved message.
6. Drop datasource data cleanly; verify No Data/Error is handled separately.
7. Inspect notification logs and test receiver to confirm both firing and resolved deliveries.
8. Confirm the target incident closed without spawning duplicate incidents.

Grafana may provide Test rule, Preview, state history, notification history, or equivalent views depending on version and rule type. Where the UI cannot simulate full timings or states, use timestamped test data, Prometheus rule unit tests, and integration tests with a mock receiver.

Never use production contact points to test synthetic resolved notifications. Use a controllable test channel while preserving identical label structures, policies, and integration behavior to production so results stay meaningful.

## 9. Testing the End-to-End Notification Pipeline

Rule testing verifies only alert states. Contact point testing verifies only integration connectivity. To prove the lifecycle works, chain the steps into a single scenario:

```mermaid
sequenceDiagram
  participant M as Metric / Datasource
  participant R as Rule evaluator
  participant P as Notification policy
  participant C as Contact point
  participant I as Incident platform
  M->>R: Metric breaches threshold
  R->>R: Pending then Firing
  R->>P: Alert firing + labels
  P->>C: Select receiver
  C->>I: Trigger incident
  M->>R: Metric recovers stably
  R->>R: Recovery hold then Resolved
  R->>P: Resolved notification
  P->>C: Send closure update
  C->>I: Resolve same incident
```

In integration tests, the mock receiver should record payloads, receipt times, statuses, and dedup keys. Tests must prove:

- One firing event reaches the right receiver.
- No resolved event is sent before the recovery hold expires.
- One resolved event arrives after stable recovery.
- The resolved event updates the exact open incident.
- If the fault recurs, reopen/retrigger behavior follows policy.
- If the receiver is temporarily unavailable, retries or delivery-failure alerts work as designed.

If the notification provider processes asynchronously, wait on event conditions rather than fixed sleeps in tests. Set explicit maximum timeouts and save logs when tests time out.

## 10. Deploying Recovery Changes Safely

Changing `for`, `keep_firing_for`, No Data behavior, or resolved notifications directly impacts when on-call teams receive and close incidents. Prior to production rollout:

1. State the change goal clearly: reduce flapping, shorten paging time, or prevent false resolution.
2. Replay historical data to compare firing and resolved timestamps before vs. after.
3. Run unit tests covering firing, recovery, flapping, and lost telemetry.
4. Verify the contact point sends resolved updates and the incident provider handles dedup keys cleanly.
5. Deploy to staging with a test receiver and observe at least one full lifecycle.
6. Roll out to production in waves if possible, monitoring elapsed time from metric recovery to alert resolved and incident closed.
7. If alerts resolve too early or linger too long, roll back to a known-good rule/config and record tuning evidence.

Monitor post-deployment operational metrics such as alerts reopening shortly after closure, time from recovery to resolved, failed resolved-notification rates, incidents staying open after alert resolution, and alerts resolving due to missing data. These signals reveal whether recovery policies fit reality.

## 11. Common Testing Mistakes

- **Testing only firing:** fails to catch stuck alerts or missing resolved notifications. Always include a recovery phase in tests.
- **Treating empty queries as healthy:** missing metrics make alerts vanish. Create dedicated No Data and telemetry checks.
- **Confusing `for` with recovery hold:** `for` delays firing; `keep_firing_for` delays resolution. Test both phases independently.
- **Using `group_wait` to extend firing:** `group_wait` affects only the initial notification, not rule state.
- **Disabling resolved in integrations:** rule state turns normal while incidents stay open. Enable and test resolved messages.
- **Dedup key changing between firing and resolved:** old incidents never close. Keep identity stable.
- **Labels shifting during rollout:** old instances end and new instances spawn, easily mistaken for an alert recovering. Check fingerprints and label sets.
- **Closing incidents upon acknowledgement:** confirming receipt does not mean the fault cleared. Resolve only on recovery evidence or controlled manual procedures.
- **Skipping multi-alert group tests:** one instance resolves while others stay firing in the group. Test both partial and full group resolution.
- **Testing against production receivers:** triggers false pages and distracts on-call. Use staging/test receivers with equivalent routing.

## 12. Checklist for Verifying Alert Resolution

- [ ] Tests cover Normal → Pending → Firing and the recovery path back to Normal/Resolved.
- [ ] `for` and `keep_firing_for` are tested independently using timestamped data.
- [ ] Recovery conditions use the right SLI, scope, and valid data volume.
- [ ] Missing metrics, No Data, and datasource Errors are not treated as healthy.
- [ ] Tests cover fault recurrence during the recovery period.
- [ ] Labels and fingerprints remain stable across an alert instance's lifecycle.
- [ ] Contact point/integration has resolved notifications enabled.
- [ ] Resolved notifications reach the right receiver with the same identity/dedup key.
- [ ] Incidents close cleanly; acknowledgements are not treated as resolution.
- [ ] Tests cover both partial group resolution and full group resolution.
- [ ] Notification delivery failures and retries are observed.
- [ ] At least one full lifecycle ran on staging before production deployment.
- [ ] Post-deployment metrics track recovery, resolution, and incident-closure timings.

Alert resolution is verified only when the entire chain works: metrics reflect true recovery, rules transition state on time, resolved notifications reach the right contact point, and target incidents close under matching identities. Testing both opening and closing paths gives on-call teams confidence that alerts not only flag outages reliably, but also clear cleanly when services genuinely recover.
