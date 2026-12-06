# End-to-End Testing from Metrics to Resolved Notifications

An alert rule transitioning to `firing` does not prove an on-call engineer received a notification. Likewise, a webhook returning HTTP 200 does not guarantee the message reached the right channel, rendered properly, or was acknowledged by a responder. End-to-end testing must traverse both the detection path and the notification path, then verify the resolution lifecycle once the condition recovers.

Within **DEVOPS_ALERTING_STRATEGY**, Prometheus scrapes and evaluates metrics, Alertmanager applies grouping, inhibition, silences, and routing, and receivers forward notifications to target systems. A strong testing workflow proves each stage operates properly, pinpoints where failures happen, and measures latency from metric change to notification acceptance. This lesson explains how to test both `firing` and `resolved` flows using controlled test data and auditable evidence.

## 1. Defining Criteria for a Passing End-to-End Test

An end-to-end test must verify the following:

1. Metrics accurately reflect the test state and are scraped into Prometheus.
2. Prometheus queries return expected outputs.
3. The alert rule transitions `Normal` → `Pending` → `Firing` under the expected conditions and timing.
4. The alert carries correct labels, annotations, severity, and identity.
5. Alertmanager receives the alert and applies grouping, inhibition, silences, and routing properly.
6. The intended receiver is invoked and accepts the payload.
7. The target channel records the notification or receipt to the extent observable in that system.
8. Once metrics return to normal, Prometheus transitions the alert to `Resolved`.
9. Alertmanager dispatches a resolved notification if policy configures it.
10. The receiver and target channel distinguish the resolved notice from the initial firing notice.

Never collapse everything into a single binary pass/fail result. Record evidence per stage so when a test fails, the team immediately knows whether metrics failed to reach Prometheus, the rule never fired, routing misdirected it, or the receiver failed delivery.

### Distinguishing states across stages

| Component | State | Meaning |
|---|---|---|
| Metric | Present / missing samples | Whether the exporter emits data and Prometheus scrapes it |
| Prometheus rule | Normal | Alert condition is false |
| Prometheus rule | Pending | Condition is true, but `for` duration has not elapsed |
| Prometheus rule | Firing | Condition held true for the full required duration |
| Prometheus rule | Inactive / resolved | Condition is no longer true |
| Alertmanager | Active alert | Alert is being processed per policy |
| Alertmanager | Grouped / inhibited / silenced | Notification is batched or suppressed per policy |
| Receiver | Accepted / rejected | Endpoint accepted or rejected payload |
| Notification provider | Accepted / delivered / failed | Provider may emit receipts at distinct tiers |
| On-call | Acknowledged / acted | Responder acknowledged or acted on the incident |

Success at an earlier stage never proves success at a later one. Prometheus firing does not prove Alertmanager routing works; Alertmanager sending a webhook does not prove a chat or paging provider delivered the notice.

## 2. Diagramming the Signal Path and Observation Points

Before writing tests, map out the live path in your target environment:

~~~text
Application / exporter
        |
        | metric exposition
        v
Prometheus scrape
        |
        | time series
        v
PromQL evaluation
        |
        | alert rule: Normal / Pending / Firing / Resolved
        v
Prometheus alert delivery
        |
        v
Alertmanager
        |
        | labels, grouping, inhibition, silence, routing
        v
Contact point / webhook receiver
        |
        | provider API or internal notification service
        v
Chat / email / paging / ticket system
        |
        | delivery receipt, acknowledgement or action
        v
On-call operator
        |
        | recovery changes metric
        v
Prometheus Resolved -> Alertmanager -> Resolved notification
~~~

At every stage, identify:

- Input and output data.
- Identifier correlating the same test run.
- Timestamps and clock source.
- Metrics or logs demonstrating success or failure.
- Timeouts and maximum allowed durations.
- Component owner.

Use a dedicated test run identifier, such as a bounded-cardinality label value like `test_case`. Never inject a brand-new UUID per run into long-lived production labels, which causes cardinality bloat. In test environments, temporary test IDs can be used and cleaned up afterward.

## 3. Preparing a Safe Environment and Blast-Radius Controls

End-to-end tests can trigger live pages, emails, tickets, or phone calls. Before running:

- Prefer staging or an isolated Alertmanager/test tenant.
- Use mock receivers or contact points wired strictly to test channels.
- Add dedicated routes for alerts carrying test labels.
- Never use test labels if notification policies would still route them to production on-call.
- Never place secrets, tokens, or user data into labels or annotations.
- Assign a test owner, execution window, and stop procedure.
- Include cleanup steps to remove test metrics, test alerts, and temporary resources.
- If production testing is unavoidable, use an approved canary alert with a restricted recipient list.

A test receiver can log payloads, receipt timestamps, and HTTP responses to prove Alertmanager called the endpoint. Never reuse a test receiver to notify users or on-call teams outside the defined scope.

## 4. Creating Controllable Test Metrics

Reliable tests require a signal the harness can deliberately switch from healthy to unhealthy and back. Options include:

- A gauge representing canary health.
- An error counter incremented programmatically.
- A latency histogram in a test environment.
- Synthetic check pass/fail metrics.
- Metrics from a test exporter or fixture.

Example test exporter output:

~~~text
alert_e2e_test_failure{service="checkout",test_case="delivery-path"} 0
~~~

At scenario start, the test harness sets the value to `1`; at completion, it resets it to `0`. Prometheus scrapes the metric on its configured schedule.

If using Pushgateway for batch tests, manage group lifecycles and delete metrics after completion. Never leave stale test metrics behind indefinitely, as they can re-trigger alerts or cause false positives on later runs.

### Verify scraping before testing rules

First confirm target health and series presence:

~~~promql
up{job="alert-e2e-test"}
~~~

Expect `1` for a healthy scrape. Then query the metric:

~~~promql
alert_e2e_test_failure{
  service="checkout",
  test_case="delivery-path"
}
~~~

Never start the firing timer until fresh samples appear in Prometheus. If metrics never reach the backend, rule tests yield misleading results and fail to isolate Alertmanager behavior.

## 5. Creating an Alert Rule with Explicit Conditions and Timing

Test rules should be simple, have an owner, carry test identification labels, and use a `for` duration short enough for practical testing while still demonstrating the `Pending` state.

Example:

~~~yaml
groups:
  - name: alert-e2e-test
    interval: 15s
    rules:
      - alert: AlertE2EDeliveryTest
        expr: |
          alert_e2e_test_failure{
            service="checkout",
            test_case="delivery-path"
          } == 1
        for: 30s
        labels:
          service: checkout
          owner_team: platform
          severity: warning
          test_run: alert-e2e
        annotations:
          summary: "E2E alert delivery test"
          description: "Test metric is in failure state."
          runbook_url: "https://runbooks.example.invalid/alert-e2e"
~~~

`interval` and `for` values here are illustrative. Align them with scrape interval, evaluation interval, and desired observation time. Never let test rules alter production SLOs or policies.

### Checking syntax and rule behavior

Before loading the rule:

~~~bash
promtool check rules alert-e2e-test.yml
~~~

Use Prometheus unit tests to verify expression logic and state timing. A minimal fixture:

~~~yaml
rule_files:
  - alert-e2e-test.yml

evaluation_interval: 15s

tests:
  - interval: 15s
    input_series:
      - series: 'alert_e2e_test_failure{service="checkout",test_case="delivery-path"}'
        values: '0 0 1 1 1 1 0 0'
    alert_rule_test:
      - eval_time: 45s
        alertname: AlertE2EDeliveryTest
        exp_alerts: []
      - eval_time: 75s
        alertname: AlertE2EDeliveryTest
        exp_alerts:
          - exp_labels:
              service: checkout
              owner_team: platform
              severity: warning
              test_run: alert-e2e
              test_case: delivery-path
            exp_annotations:
              summary: "E2E alert delivery test"
              description: "Test metric is in failure state."
              runbook_url: "https://runbooks.example.invalid/alert-e2e"
~~~

This is an illustrative fixture; `eval_time` must align exactly with sample series, evaluation interval, and `for` in your actual rule. Run:

~~~bash
promtool test rules alert-e2e-test-test.yml
~~~

Unit tests verify rule logic against synthetic series. They do not verify scraping, Prometheus-to-Alertmanager dispatch, routing, or notification providers.

## 6. Verifying Prometheus State Transitions

When the test harness flips the metric from `0` to `1`:

1. Exporter serves the new value.
2. Prometheus scrapes successfully.
3. Alert query returns a series with value `1`.
4. Rule enters `Pending`.
5. After `for` elapses, rule transitions to `Firing`.
6. Prometheus sends the alert to Alertmanager.

Inspect state via Prometheus's Rules UI or version-appropriate APIs. Verify:

- Alert name matches.
- Labels and annotations match.
- `ActiveAt` or pending start time matches expectations.
- Firing time is neither premature nor past objective.
- Configured Alertmanager URL points to the live endpoint.

If the rule fires yet never reaches Alertmanager, inspect alerting configuration, connectivity, DNS, TLS, network policies, and Prometheus logs. Never jump to debugging contact points before confirming Alertmanager received the alert.

## 7. Verifying Alertmanager Configuration

Alertmanager receives the alert and enforces policy. A test setup can route test alerts to a dedicated receiver:

~~~yaml
route:
  receiver: default
  group_by: [alertname, service, test_run]
  group_wait: 5s
  group_interval: 30s
  repeat_interval: 1h
  routes:
    - matchers:
        - test_run="alert-e2e"
      receiver: e2e-webhook
      group_by: [alertname, service, test_run]
      group_wait: 2s
      group_interval: 10s
      repeat_interval: 1h
      continue: false

receivers:
  - name: default
  - name: e2e-webhook
    webhook_configs:
      - url: http://alert-test-receiver:8080/alerts
        send_resolved: true
~~~

This is an illustrative snippet to integrate with existing routes and receivers per your deployment. Never overwrite your entire production configuration with this example.

### Verifying routing and grouping

Verify:

- `test_run` matcher selects the alert accurately.
- Alert routes to the test receiver.
- Group key never merges distinct test runs or distinct services.
- `group_wait` latency stays within budget.
- `group_interval` and `repeat_interval` do not drop state-change notices.
- `continue` does not leak alerts onward to production receivers unexpectedly.

Alertmanager waits `group_wait` before sending the initial notification, so alert firing timestamps and webhook receipt timestamps will not match identically.

### Verifying inhibition and silences

During testing:

- Confirm no stale silence matches the test labels.
- Confirm inhibition rules do not accidentally suppress the test alert.
- When testing inhibition explicitly, create well-labeled source and target alerts.
- Confirm suppressed alerts remain visible in Alertmanager's expected state without dispatching notifications.
- Delete test silences and alert fixtures upon completion.

Never add production silences or broad inhibition rules just to force tests to pass. Tests must prove policies work properly rather than masking broken delivery paths.

## 8. Inspecting Receivers and Notification Payloads

The test receiver should record at minimum:

- Request receipt timestamp.
- HTTP method and endpoint.
- Relevant headers with secrets stripped.
- Alert count inside the group.
- Alert name, status, labels, and annotations.
- `externalURL` or `generatorURL` if included.
- Signature verification result if required by the receiver.
- HTTP response code and handling latency.

Alertmanager webhook payloads carry a group-level `status` and an `alerts` array of individual alerts, each with its own `firing` or `resolved` status. Inspect both the group level and individual alerts rather than assuming all alerts share one status.

### Condensed example webhook payload

~~~json
{
  "receiver": "e2e-webhook",
  "status": "firing",
  "groupLabels": {
    "alertname": "AlertE2EDeliveryTest",
    "service": "checkout",
    "test_run": "alert-e2e"
  },
  "commonLabels": {
    "severity": "warning",
    "owner_team": "platform"
  },
  "alerts": [
    {
      "status": "firing",
      "labels": {
        "alertname": "AlertE2EDeliveryTest",
        "service": "checkout",
        "test_case": "delivery-path"
      },
      "annotations": {
        "summary": "E2E alert delivery test"
      }
    }
  ]
}
~~~

Actual payloads include additional fields and vary across versions. Consult official Alertmanager schemas for your deployed version.

### What does HTTP 2xx prove?

An HTTP 2xx from a webhook receiver proves only that the endpoint accepted the request at the HTTP layer. It does not prove:

- The notification provider ingested the message.
- Chat/email/paging services delivered it to the destination account.
- An on-call responder's device displayed the notification.
- A responder read or acknowledged it.

Where stage-by-stage verification is required, the receiver must emit a receipt or metric after provider acceptance, the provider must supply a delivery status, and the on-call platform must log an acknowledgement event. Track each milestone separately; never label an HTTP 200 as human delivery.

## 9. Testing the Full Firing Notification Flow

Execute the firing scenario:

1. Generate a test run ID and record the start timestamp.
2. Verify the initial metric reads `0`.
3. Verify the target is `up` and the query returns a series.
4. Flip the metric to `1`.
5. Wait for scraping and confirm the query value updates.
6. Observe the rule entering `Pending`.
7. Wait out `for` and confirm `Firing`.
8. Confirm Alertmanager receives the alert.
9. Confirm the expected route and receiver match.
10. Confirm the receiver returns a successful response.
11. Confirm provider receipt or delivery status where supported.
12. Confirm the notification includes accurate `summary`, `severity`, `service`, owner, and runbook link.
13. Save the timeline and evidence for the test run.

If any step fails, stop there and record the first failing stage. Avoid firing repeated test alerts or hammering manual retries that muddy telemetry.

## 10. Testing Resolved Notifications

Resolved notifications are essential because responders need confirmation that an outage recovered. A test verifying only `firing` skips half the lifecycle.

After recording the firing notification:

1. Reset the test metric from `1` back to `0`.
2. Confirm Prometheus scrapes `0`.
3. Confirm the alert expression no longer matches.
4. Observe the alert leaving `firing` and transitioning to `resolved`/`inactive` per rule lifecycle.
5. Confirm Prometheus sends the resolution update to Alertmanager.
6. Confirm Alertmanager receives the resolved update.
7. Confirm the receiver gets a `resolved` payload when `send_resolved` is enabled.
8. Confirm the provider or destination channel updates the corresponding thread or incident where supported.
9. Confirm no further duplicate firing notices arrive for that test run.
10. Record the recovery timestamp and final receipt.

If an Alertmanager receiver disables `send_resolved`, do not expect the webhook to receive a resolved payload. Clarify requirements for each receiver; some integrations handle resolution differently.

### Do not confuse resolved with acknowledged

`Resolved` means the evaluator confirmed the alert condition cleared. `Acknowledged` means a human responder claimed the notification. An incident can be acknowledged while still firing, or resolve automatically before anyone acknowledges it. Track both states separately.

If chat or paging tools use threading, verify that resolved notices update the existing thread or close the matching incident ID—never assume merely seeing a second message suffices.

## 11. Measuring Per-Stage Latency

Define timestamps:

- `T0`: abnormal metric exposed at exporter.
- `T1`: Prometheus scrapes abnormal sample.
- `T2`: rule enters `Pending`.
- `T3`: rule transitions to `Firing`.
- `T4`: Alertmanager receives alert.
- `T5`: Alertmanager dispatches notification.
- `T6`: receiver accepts webhook.
- `T7`: provider reports accepted or delivered.
- `T8`: on-call acknowledges, if tracked.

Intervals:

| Interval | Meaning |
|---|---|
| `T1 − T0` | Scrape/ingestion latency |
| `T2 − T1` | Evaluation-to-pending latency |
| `T3 − T2` | Actual pending duration |
| `T4 − T3` | Prometheus dispatch and Alertmanager ingestion latency |
| `T5 − T4` | Policy processing / `group_wait` latency |
| `T6 − T5` | Network and receiver latency |
| `T7 − T6` | Provider delivery latency |
| `T8 − T7` | Human response time |

Total signal-to-recipient latency is never just `for`. It spans scrape interval, evaluation interval, `group_wait`, network transit, provider latency, and end-user devices.

### Example latency budget

Suppose:

- Scrape interval: 15 seconds.
- Evaluation interval: 15 seconds.
- `for`: 30 seconds.
- `group_wait`: 5 seconds.
- Receiver handling: up to 2 seconds.
- Provider acceptance: up to 5 seconds.

Worst-case unaligned phase latency from metric change to provider acceptance can approach roughly 72 seconds before accounting for retries or outages. Treat this as a design estimate and measure actual timestamps to confirm.

If an objective demands 60-second detection, this configuration may miss it. Tune scrape/evaluation intervals, `for`, or `group_wait` based on signal stability and noise—never shrink every timer to minimum blindly.

## 12. Test Scenario Matrix

A minimal test suite should cover:

| Scenario | Expected outcome | Stages to observe |
|---|---|---|
| Healthy metric | Rule stays Normal, zero notifications | Exporter, Prometheus |
| Breach shorter than `for` | Enters Pending then returns to Normal, no page | Rule state |
| Breach lasting full `for` | Fires and delivers notice to test receiver | Prometheus, Alertmanager, receiver |
| Metric recovers | Resolved notification if configured | Prometheus, Alertmanager, receiver |
| Target scrape down | Telemetry/target alert triggers per policy | Scrape, missing series |
| Query returns No Data | Not misinterpreted as Normal | Rule evaluation |
| Data source / evaluation error | Error signal or dedicated alert triggers | Rule engine |
| Alertmanager unreachable | Prometheus retries or errors per deployment | Prometheus logs/metrics |
| Receiver returns 5xx | Delivery failure recorded and retried per policy | Alertmanager, receiver |
| Slow receiver | Timeout/latency measured without retry storms | Notification pipeline |
| Wrong route label | Test flags misrouted receiver | Alertmanager |
| Unintended silence match | Test flags suppressed notification | Alertmanager |
| Unintended inhibition match | Test flags blocked alert | Alertmanager |
| Multi-instance alert group | Group payload and labels accurate | Alertmanager, receiver |
| Firing and resolved close together | Final state accurate, does not close a new incident mistakenly | Receiver, incident system |
| Duplicate delivery | Idempotent consumer avoids duplicate incidents | Receiver/provider |

For failure scenarios, state expected behavior explicitly: retry, no retry, dead-letter, page telemetry owner, or open incident. Not every failure should page the same team.

## 13. Testing Retries, Duplicates, and Event Ordering

Notification pipelines retry on receiver timeouts or errors, meaning the same request can arrive multiple times. Target systems require idempotency to avoid creating duplicate tickets or incidents for one alert episode.

Verify:

- Repeated payloads sharing the same group fingerprint and status do not open duplicate incidents outside policy.
- Receivers enforce idempotency keys or deduplication logic.
- Retries apply backoff and caps.
- Delivery IDs or fingerprints are logged for correlation.
- Stale `resolved` events never close a newly re-fired incident with the same alert name.
- Alert generation or timestamps distinguish separate firing episodes.

If a receiver processes asynchronously, back it with a durable queue or inbox. Return HTTP 2xx only after persisting the payload safely. Workers can then retry provider calls while preventing duplicate side effects.

## 14. Configuration Checks and Tooling

Commands commonly used in the workflow:

~~~bash
# Validate rule file syntax
promtool check rules rules/*.yml

# Run rule unit tests
promtool test rules tests/alert-rules.test.yml

# Validate Alertmanager config
amtool check-config alertmanager.yml

# List active alerts in Alertmanager
amtool alert query --alertmanager.url=http://alertmanager:9093
~~~

Flags and capabilities vary by tool version. Run commands matching versions pinned in CI or deployment containers. These commands inspect configuration and live state; they never replace live receiver tests.

### Test layers

| Layer | Objective | Tooling / evidence |
|---|---|---|
| Static validation | Valid syntax and schema | `promtool`, `amtool`, config linters |
| Rule unit tests | Queries and pending/firing transitions | `promtool test rules` |
| Integration tests | Prometheus sends alerts to Alertmanager | Local/test stack, APIs, and logs |
| Routing tests | Matchers, grouping, inhibition, silences | Alertmanager test configs and receivers |
| Delivery tests | Receiver/provider accepts notices | Webhook stubs, provider sandbox receipts |
| End-to-end tests | Firing and resolved traverse full path | Synthetic metrics, test receiver, and timelines |
| Continuous canary | Periodic verification that delivery works | Test alerts and independent watchdog |

CI should run static validation and unit tests on every rule change. Integration and E2E suites can run on dedicated pipelines or schedules to avoid triggering real notifications on every commit.

## 15. Designing a Test Receiver and Evidence Format

A test receiver should expose an endpoint capable of:

- Receiving Alertmanager webhooks.
- Parsing payloads against the schema.
- Recording events to secure storage or logs.
- Returning configurable HTTP status codes to test success and failures.
- Simulating latency and timeouts.
- Issuing receipts with test run ID, fingerprint, status, and timestamp.
- Querying firing/resolved history.

Minimal receipt:

~~~json
{
  "test_run_id": "alert-e2e-2026-001",
  "alert_fingerprint": "example-fingerprint",
  "receiver": "e2e-webhook",
  "status": "accepted",
  "received_at": "2026-12-01T10:00:42Z",
  "alert_status": "firing"
}
~~~

This receipt proves the test receiver received and persisted the payload. It does not prove a human read it. Where acknowledgement verification is needed, pull events from the on-call platform correlated by incident ID or fingerprint.

Never store full payloads if they contain sensitive data. Keep only fields needed for verification and enforce short retention on test records.

## 16. Continuous Testing and Dead Man's Switch

A one-off E2E test only proves the path worked at that moment. To catch regressions later, run a periodic canary alert:

1. A test job emits a heartbeat or canary metric.
2. Prometheus scrapes it and evaluates the canary rule.
3. Alertmanager routes it to a test receiver.
4. The receiver records receipts independently of Prometheus.
5. A watchdog checks whether receipts arrive before their deadline.
6. If a receipt is missing, the watchdog alerts through an independent channel.

A Dead Man's Switch is a periodic signal the monitoring system expects to receive continuously. When that signal vanishes, its absence triggers an alert. The watchdog must never depend solely on the same Alertmanager/receiver under test; otherwise, a shared outage silences both the canary and the watchdog.

Give the canary a clear name, owner, cadence, deadline, and runbook. Keep it separate from user-facing SLIs and production availability reports.

## 17. Runbook When an End-to-End Test Fails Midway

When an E2E test fails, diagnose from the earliest failing stage:

**New metric value missing**

- Check exporter, target discovery, scrape errors, and labels.
- Check network, authentication, and scrape interval.
- Confirm queries use the exact metric name and label set.

**Metric present, rule not firing**

- Run the query directly.
- Check threshold, `for`, evaluation interval, and rule group.
- Check No Data/Error states and rule load status.
- Compare sample timestamps against test timestamps.

**Prometheus firing, Alertmanager did not receive**

- Check alerting endpoints and Prometheus config.
- Check connectivity, TLS, DNS, and alert dispatch logs.
- Check retry queues or network failures.

**Alertmanager received, receiver never called**

- Check matchers, route tree, grouping, and `continue`.
- Check silences and inhibition.
- Check `group_wait` and notification timing.
- Check contact points and receiver health.

**Receiver accepted, provider failed delivery**

- Check provider API, credentials, quotas, and responses.
- Check retries/backoff and provider delivery receipts.
- Separate accepted from delivered.

**Firing sent, resolved never arrived**

- Verify the rule actually resolved.
- Check `send_resolved` or equivalent settings.
- Check whether the receiver/provider supports resolved updates.
- Check whether grouping, inhibition, or policy withheld the resolved notice.

Never disable rules, signatures, inhibitions, or authentication controls merely to force a test green. Record evidence, owner, and failing stage before altering configurations.

## 18. Pass/Fail Criteria and Test Reporting

A test run is `PASS` only when:

- Test metrics are scraped and queries return expected values.
- Rules transition `Pending`/`Firing`/`Resolved` per contract.
- Labels, annotations, and fingerprints match.
- Alertmanager enforces grouping, routing, and suppression policies accurately.
- Receivers accept both firing and resolved payloads as required.
- Provider receipts or acknowledgements are verified to the degree supported by the integration.
- End-to-end latency fits within objectives.
- No duplicate side effects occur.
- Test fixtures are cleaned up with zero lingering firing alerts.

Use `INCONCLUSIVE` when evidence is missing from an unobservable external tier—for instance, a provider offering no delivery receipts. Never mark `PASS` based solely on a webhook HTTP 2xx.

Report template:

| Field | Value |
|---|---|
| Test run ID | Unique run identifier |
| Environment | Staging, test tenant, or approved production canary |
| Rule / Alertmanager | Versions and configuration |
| Metric source | Exporter/job and scrape interval |
| Trigger time | `T0` |
| Pending / Firing | `T2` / `T3` |
| Alertmanager receive | `T4` |
| Receiver accepted | `T6` |
| Provider delivered | `T7` or unsupported |
| Resolved received | Resolved timestamp |
| End-to-end latency | Stage intervals and total |
| Result | `PASS` / `FAIL` / `INCONCLUSIVE` |
| First failed stage | Earliest failing stage |
| Evidence | Queries, logs, receipts, and incident/test IDs |
| Cleanup | `PASS` / `FAIL` |

## 19. Operational Checklist

### Metrics and rules

- [ ] Test metric is controllable and owned.
- [ ] Target scrapes cleanly and series carry expected labels.
- [ ] Rule query verified directly.
- [ ] `promtool check rules` and `promtool test rules` pass.
- [ ] `Pending`, `Firing`, and `Resolved` observed.
- [ ] No Data, Error, and scrape failures tested separately.

### Alertmanager and receivers

- [ ] Alertmanager receives expected alerts and fingerprints.
- [ ] Routes, grouping, inhibition, and silences behave as expected.
- [ ] Test alerts cannot leak to production receivers unintentionally.
- [ ] Receivers get both firing and resolved payloads.
- [ ] HTTP acceptance is tracked separately from provider delivery.
- [ ] Retries and duplicates are tested.

### Test teardown

- [ ] Test metrics are reset or deleted.
- [ ] Test alerts are resolved.
- [ ] No temporary silences, test routes, or receivers remain active unexpectedly.
- [ ] Receipts and timelines are archived.
- [ ] Measured latency meets objectives.
- [ ] Runbooks and owners updated if gaps surfaced.
- [ ] Continuous canary or next scheduled test is established.

## 20. Self-Check Exercise

A test alert uses `for: 30s`, scrape interval `15s`, evaluation interval `15s`, and Alertmanager `group_wait: 10s`. The metric flips from `0` to `1`. Prometheus reports `Firing` after roughly 45 seconds. Alertmanager receives the alert and the webhook receiver returns HTTP 200. No receipt comes back from the paging system. Later, the metric returns to `0` and Prometheus moves to `Resolved`, yet the receiver logs no resolved notification.

**Question 1:** Can you conclude the alerting path passed because Prometheus fired and the webhook returned 200?

**Suggested answer:** Not yet. HTTP 200 only proves the webhook receiver accepted the request. You need a paging provider receipt or equivalent evidence to confirm the downstream stage.

**Question 2:** Why is firing after 45 seconds not necessarily a bug?

**Suggested answer:** Scrape and evaluation intervals add phase delay before detection, and `for` requires 30 seconds of persistence. Compare timestamps against the latency budget and per-stage timestamps.

**Question 3:** What should you check when no resolved notification arrives?

**Suggested answer:** Confirm the rule actually resolved, check `send_resolved` config, Alertmanager state, receiver/provider support, grouping, and policy. Inspect logs and receipts rather than assuming resolved notices always send automatically.

**Question 4:** What if the test receiver gets the same firing payload three times?

**Suggested answer:** Check retries, group notifications, timeouts, and idempotency. Consumers must deduplicate by fingerprint/event identity and avoid opening three incidents for one alert episode.

**Question 5:** How do you ensure the delivery path still works tomorrow?

**Suggested answer:** Run a periodic canary with receipts and an independent watchdog. If a receipt misses its deadline, the watchdog alerts via a channel separate from the path under test.

## Key Takeaways

End-to-end testing must prove metrics are scraped, rules evaluate, alerts transition `Pending`/`Firing`, Alertmanager routes cleanly, receivers accept payloads, target channels record appropriate receipts, and `Resolved` updates propagate upon recovery. Isolate stages with timestamps, test run IDs, and independent evidence. Use `promtool` for syntax and unit tests, a test stack for integration, dedicated receivers for delivery, and periodic canaries for continuous validation. HTTP 2xx does not equal human delivery or acknowledgement. Conclude `PASS` only when every committed evidence tier is verified, cleanup finishes, and latency fits objectives.
