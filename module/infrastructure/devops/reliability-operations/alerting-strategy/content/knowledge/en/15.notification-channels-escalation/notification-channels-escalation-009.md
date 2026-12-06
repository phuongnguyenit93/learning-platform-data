# Testing the Delivery Path from Input Signal to Recipient

An alert rule can evaluate properly in Prometheus while the on-call engineer still fails to receive a page. Metrics might be missing, rule groups might lag, Alertmanager might pick the wrong route, receivers might reject webhooks, paging providers might fail to forward, or on-call schedules might have no active responder. Therefore, testing PromQL expressions alone or verifying a single webhook return code is not enough to prove the alerting system works.

Under `DEVOPS_ALERTING_STRATEGY`, you must test the entire path from service health signals to the responsible human and the acknowledgement step. This lesson covers splitting the path into observable hops, constructing safe test alerts, testing individual components, and running controlled fault-injection drills. The goal is to prove alerts match conditions accurately, route to the right owner, reach target devices/channels, and escalate when unacknowledged.

## 1. Full Path of an Alert

A typical delivery path with Prometheus and Alertmanager looks like this:

```mermaid
flowchart LR
    A[Application and exporter] --> B[Prometheus scrape]
    B --> C[Rule evaluation]
    C --> D[Alert pending / firing]
    D --> E[Alertmanager]
    E --> F[Grouping / dedup / inhibition / silence]
    F --> G[Routing policy]
    G --> H[Receiver integration]
    H --> I[Email / chat / paging provider]
    I --> J[Responder device or app]
    J --> K[Acknowledge]
    K --> L[Incident / action]
    I --> M[Timeout / escalation]
    M --> N[Next on-call or backup team]
```

Each hop must be clearly defined:

1. **Signal generation:** Applications, exporters, or synthetic probes emit metrics reflecting errors, latency, saturation, SLOs, or dependencies.
2. **Data collection:** Prometheus scrapes targets; data carries accurate timestamps, labels, and resolution.
3. **Rule evaluation:** Prometheus runs PromQL on the evaluation interval, managing `pending`, `firing`, and `resolved` states.
4. **Alert dispatch:** Prometheus sends alert instances to one or more Alertmanager endpoints.
5. **Notification processing:** Alertmanager applies grouping, deduplication, inhibition, silences, and notification timing.
6. **Routing:** Routes pick receivers by severity, service, environment, team, and relevant labels.
7. **Target handoff:** Webhook, email, chat, or paging provider receives the payload and processes it per protocol.
8. **Responder notification:** Provider forwards the page to the active on-call person or group per schedule and policy.
9. **Confirmation and action:** Responder acknowledges, opens/claims the incident, investigates, and follows the runbook.
10. **Escalation:** If unclaimed within the deadline, the paging provider or on-call process escalates to the next person/team.

Every hop needs an independent test outcome. When a test fails, you must pinpoint where the alert stopped, the last successful timestamp, and which component owns the fix.

## 2. Distinguish Detection, Notification Delivery, and Responder Acknowledgement

Three states are frequently confused:

| State | Evidence | What Cannot Be Concluded Yet |
| --- | --- | --- |
| Alert firing | Prometheus shows alert instance in firing state | That Alertmanager received it or a responder was notified |
| Notification delivered/accepted | Alertmanager logs send success or receiver returns protocol success | That the responder's app displayed the page or a human read it |
| Acknowledged | Paging provider records recipient confirmation | That the incident was investigated or mitigated |

HTTP `2xx` from a webhook receiver only proves the endpoint accepted the request under its contract. It does not prove the notification popped up on a phone, the responder read it, or someone took ownership. Similarly, an email server accepting a message does not mean it reached the right inbox or anyone read it.

Separate these timestamps:

- `signal_at`: When the anomalous signal appeared in the data source.
- `observed_at`: When Prometheus scraped or queried the signal.
- `firing_at`: When the alert transitioned to firing.
- `alertmanager_received_at`: When Alertmanager received the alert.
- `notification_sent_at`: When Alertmanager began sending the notification.
- `receiver_accepted_at`: When the receiver accepted the payload.
- `provider_delivered_at`: When the provider confirmed transfer to endpoint/device per its observability.
- `acknowledged_at`: When the responder confirmed receipt.
- `first_action_at`: When the first investigation or mitigation action occurred.

Not every provider supplies all timestamps. Document each timestamp's source and reliability, and never infer `acknowledged_at` from an HTTP response.

## 3. Define the Test Contract Before Running

Every test case should specify inputs, trigger conditions, expected outcomes, and observable evidence. Avoid ad-hoc "fire a test and see if it lands" checks with no baseline expectations.

A minimal test case includes:

| Field | Content |
| --- | --- |
| Test ID | Unique scenario identifier |
| Objective | Hop or behavior to prove |
| Environment | Staging, test tenant, or isolated environment |
| Alert labels | `alertname`, `service`, `team`, `severity`, `environment`, and routing labels |
| Trigger | Metric/sample or alert payload used to create the signal |
| Expected route | Target receiver, on-call group, or destination channel |
| Expected behavior | Expected notification, grouping, resolved, retry, or escalation behavior |
| Deadline | Max allowed time per hop and end-to-end |
| Evidence | Logs, timestamps, event IDs, screenshots, or provider delivery records |
| Cleanup | How to resolve the alert, cancel test notifications, and purge test data |

Set deadlines from service operational targets. For example, a production-critical page might need to reach Alertmanager within tens of seconds and the provider within one minute. These are illustrative targets; measure baselines and align with SLOs and on-call teams.

### End-to-End Pass Criteria

A test passes ONLY when every mandatory condition is proved:

- Input signal is observable with accurate labels.
- Rule transitions to firing at the expected time.
- Alertmanager receives the alert without accidental silences/inhibition.
- Route picks the right receiver by service/team/severity/environment.
- Receiver handles the payload cleanly and returns a correlation ID.
- Paging provider selects the right test schedule and responder.
- Recipient successfully confirms on the test channel.
- If unacknowledged, escalation reaches the right target within the configured deadline.
- Alert resolution triggers proper end-state handling and test artifacts are cleaned up.

If any hop lacks evidence, mark it `INCONCLUSIVE` or `BLOCKED`—never assume PASS.

## 4. Design a Safe Testing Environment

Prefer a staging environment or test tenant with simulated receivers and test schedules. Never let test alerts accidentally wake production teams or spawn fake incidents.

Required safeguards:

- Use `environment="staging"` or a dedicated label like `test_run_id` to isolate test alerts.
- Create dedicated routes to test receivers, test chat rooms, or paging sandboxes.
- Use organization-controlled test phone numbers/emails/endpoints; avoid real user identities when unnecessary.
- Ensure production route matchers cannot capture test alerts.
- Keep test durations short and clean up silences, alerts, tickets, and mock incidents afterward.
- Disable automatic production incident creation in test environments.
- Restrict permissions and secrets on test receivers; never copy production tokens into logs or fixtures.
- Coordinate ahead of time with on-call staff if a drill might dispatch real pages.

If testing a production component is unavoidable, use a tightly scoped test alert, a test receiver, or a designated schedule with advance notice. Never emit a `severity="page"` alert to the default route purely for testing.

### Identifying Test Alert Labels

Example label set:

```yaml
labels:
  alertname: NotificationPathTest
  service: alerting-platform
  team: sre
  environment: staging
  severity: warning
  test_run_id: pathcheck-2026-12-01-001
```

`test_run_id` correlates events across Prometheus, Alertmanager, receivers, and test logs. Never put high-cardinality IDs onto long-lived metrics or production metric labels; restrict them to short-lived test alerts cleaned up after the run. If the platform forbids custom labels, pass a correlation ID in annotations or payloads.

## 5. Verify Input Signals and Scraping

Before checking notifications, confirm the input telemetry exists and is accurate.

### Check Instrumentation

- Metrics emit from the intended service or exporter.
- Counters, gauges, and histograms have valid semantics and consistent units.
- Labels `service`, `environment`, `region`, `team`, and `severity` are standardized.
- Timestamps are fresh, not stale or lagging past thresholds.
- Metrics have enough samples for queries like `rate()` or histogram quantiles to work.
- No cardinality explosions from request IDs, user IDs, or volatile labels.

### Check Scraping

In Prometheus, inspect target status and query signals like `up` alongside target metrics. Confirm:

1. Targets appear in service discovery.
2. Scrapes succeed with fresh sample timestamps.
3. Post-relabeling labels match alert rule selectors.
4. Scrape interval/timeout aligns with detection latency goals.
5. Disconnected targets are caught by appropriate absence/health rules.

A frequent failure mode is an alert query returning empty series due to label mismatches. The rule stays silent even though underlying metrics exist. Run the PromQL query directly against the same Prometheus instance at evaluation time.

### Check Missing Data

Never treat "no series" as healthy. If a test drops a metric, verify `absent()`/`absent_over_time()` alerts or target inventory checks catch it. Distinguish failed target scrapes from targets removed from service discovery; the two produce different telemetry signatures.

## 6. Verify Prometheus Rule Evaluation

Rule tests must prove expressions and alert state transitions behave as designed.

Verify:

- PromQL returns expected vectors and labels for test samples.
- `for` moves alerts through `pending` and `firing` on schedule.
- Clearing the condition before `for` expires resets `pending`.
- Label identity stays stable without spawning unintended new alert instances.
- Annotations include valid summary, description, dashboard, and runbook links.
- Severity and team labels attach accurately.
- `keep_firing_for` (if configured) holds firing across brief dips as expected.
- Rule groups evaluate cleanly without lagging or errors.

Example test rule:

```yaml
groups:
  - name: notification-path-test
    interval: 15s
    rules:
      - alert: NotificationPathTest
        expr: notification_path_test_signal == 1
        for: 15s
        labels:
          service: alerting-platform
          team: sre
          environment: staging
          severity: warning
        annotations:
          summary: "Testing alert delivery path"
          description: "Test run {{ $labels.test_run_id }} triggered."
```

This is an illustrative rule; the `notification_path_test_signal` metric must be generated specifically in staging. If using `test_run_id` in labels, bound creation counts and purge data post-test. For automated rule tests, use fixture samples instead of keeping continuous test metrics running.

### Using promtool

`promtool check rules` validates rule file syntax. `promtool test rules` evaluates expressions and alert states against time-ordered sample fixtures. Both validate rules, yet neither proves Alertmanager or responders receive notifications.

Example test workflow:

```bash
promtool check rules notification-path-test.yml
promtool test rules notification-path-test.test.yml
```

Run a `promtool` version matching your deployed Prometheus. Store test fixtures alongside rules in the repository, run them in CI, and require checks whenever thresholds, labels, `for` durations, recording rules, or alert expressions change.

## 7. Verify Prometheus-to-Alertmanager Dispatch

Once an alert fires, confirm Prometheus sends it to the configured Alertmanager endpoints.

Verify:

- Alertmanager URLs match the target environment and never point to production by mistake.
- Network paths, DNS, TLS certificates, and authentication work.
- Prometheus reaches every required Alertmanager endpoint.
- No timeouts, TLS handshake errors, HTTP 4xx/5xx responses, or prolonged retries occur.
- Alertmanager receives accurate labels, annotations, `startsAt`, `endsAt`, and generator URLs.
- External labels do not distort routing or identity.

For HA setups, test Prometheus and Alertmanager replicas matching production topology. Confirm one alert does not emit duplicate pages simply because multiple replicas send the same data. Check cluster/peer health and behavior when one replica disconnects.

Do not rely solely on Prometheus's "alerts sent" metric. Cross-check Prometheus and Alertmanager logs, alert state API/UI, timestamps, and fingerprints. If Prometheus logs send failures while Alertmanager still receives from a peer replica, record that as degraded HA behavior—not full endpoint health.

## 8. Verify Alertmanager Notification Processing

Alertmanager can receive an alert yet suppress notifications due to policy rules. Verify each mechanism.

### Grouping and Deduplication

- Alerts sharing a group key aggregate per `group_by` as expected.
- Alerts across different services/regions/clusters stay separate when independent action is needed.
- First notification sends after `group_wait`.
- Group updates follow `group_interval`.
- Persistently firing alerts remind per `repeat_interval`.
- Alert refreshes do not generate unnecessary duplicate notifications.

### Inhibition and Silences

- Test alerts are not accidentally captured by production or stale silences.
- Source/target inhibition applies only within the intended dependency scope.
- Inhibited targets remain inspectable in alert state.
- When the source resolves, targets re-evaluate and dispatch notifications if still firing per policy.
- Test silences use narrow matchers, explicit expirations, and post-test cleanup.

### Timing and Resolved Notifications

- `group_wait`, `group_interval`, and `repeat_interval` match delivery targets.
- Receivers configure `send_resolved` as required; verify whether resolved notices actually send.
- Notifications are not excessively delayed by group waits or route mute timings.
- Dispatch latency is measured separately from responder acknowledgement time.

Illustrative configuration example:

```yaml
route:
  receiver: default-test
  group_by: [environment, service, team]
  group_wait: 10s
  group_interval: 1m
  repeat_interval: 30m
  routes:
    - matchers:
        - environment="staging"
        - test_run_id!=""
      receiver: notification-test
      group_wait: 5s

receivers:
  - name: default-test
    webhook_configs:
      - url: "https://receiver.example.invalid/default"
        send_resolved: true
  - name: notification-test
    webhook_configs:
      - url: "https://receiver.example.invalid/test"
        send_resolved: true
```

The `.example.invalid` URLs are placeholders. Production configs must use organization-managed test endpoints with proper auth and TLS. Ensure test routes sit in the right position in the route tree with exact matchers so no earlier production route captures test alerts. Validate syntax using the config-check tool for your running Alertmanager version.

## 9. Verify Receiver and Webhook Contracts

The receiver bridges Alertmanager and downstream destinations. A reliable receiver parses payloads accurately, responds per protocol, logs enough for debugging, and prevents duplicate actions when Alertmanager retries.

### Validate Payloads

For Alertmanager webhooks, check common fields:

- `receiver`, `status`, `groupKey`, and `externalURL`.
- `groupLabels`, `commonLabels`, `commonAnnotations`.
- `alerts` array containing labels, annotations, `startsAt`, `endsAt`, generator URL, fingerprint, and status.
- Notification `status` and individual alert statuses.
- Gateway-injected internal fields like correlation IDs or test run IDs.

Never assume all alerts in a group share annotations or status. Templates must handle single alerts, multiple alerts, firing, and resolved cases.

### Responses and Timeouts

- Receivers return contract status codes; errors are logged and retried per policy.
- Timeouts are short enough not to stall Alertmanager while allowing receiver work to complete.
- Receivers never block HTTP responses waiting for human acknowledgement.
- Callers are authenticated; endpoints do not accept arbitrary public internet webhooks.
- Secrets reside in secret managers or secure stores and are never logged.
- Oversized bodies, missing fields, and Unicode characters are handled gracefully.

### Idempotency and Retries

Webhooks may resend on timeouts or network errors. Receivers must be idempotent: the same notification/event ID or group/status key must not spawn duplicate tickets, incidents, or chat messages. Never use volatile timestamps as idempotency keys.

Test these cases:

- Receiver returns `2xx` promptly.
- Receiver returns transient `5xx` then recovers.
- Receiver times out after processing the payload before Alertmanager gets the response.
- Receiver returns `4xx` on invalid payloads or auth failure.
- Receiver gets duplicate payloads.
- Receiver goes down and comes back after a delay.

Log retry counts, deduplicated event counts, recovery duration, and final outcomes. Avoid infinite retries or massive concurrent retry storms that crush receivers during alert bursts.

## 10. Verify Paging Provider and On-Call Schedules

A successful webhook only hands off to the provider. Next, verify recipient logic:

- Receiver maps `service`, `team`, `severity`, and escalation policy accurately.
- Active on-call schedule has valid recipients.
- Time zones and holiday calendars apply cleanly.
- On-call responders have working devices/channels and page permissions.
- Fallback recipients or backup teams are configured.
- Quiet hours or user notification preferences do not suppress urgent pages against policy.
- Provider logs delivery attempts, delivery results, and acknowledgements.
- If primary fails to receive or acknowledge, escalation reaches the right next responder.

Use test schedules or sandbox users. When testing against production schedules is necessary, notify stakeholders beforehand and use isolated test labels, receivers, or policies to avoid fake incidents.

### Acknowledgement and Escalation

Set an explicit deadline from when the provider confirms page dispatch until responder acknowledgement. For instance, a SEV1 page might require acknowledgement within 5 minutes before escalating; exact limits follow organizational on-call policy.

Test both branches:

1. **Acknowledged:** Primary receives page, acknowledges on time, and escalation stops or marks handled per policy.
2. **Unacknowledged:** Primary does not confirm, provider escalates to backup/Incident Commander, and the escalation event is logged.

Never confuse Alertmanager `repeat_interval` with acknowledgement timeouts. Alertmanager repeats notifications while alerts stay firing; paging providers manage acknowledgements and schedule-based escalation. If both nag simultaneously, responders get flooded with duplicate pages; coordinate both layers to avoid duplication.

## 11. Verify Email, Chat, and Secondary Integrations

Each channel confirms delivery differently:

| Channel | What to Verify | Minimum Evidence |
| --- | --- | --- |
| Email | SMTP/API acceptance, recipient addresses, spam/quarantine, templates, and links | Message ID, provider delivery status, test mailbox receipt |
| Chat | Bot/token, channel ID, post permissions, rate limits, formatting, and links | Message ID, message visible in test channel, API logs |
| Webhook | TLS, authentication, schema, response, timeout, retries | Request ID, status code, receiver logs, idempotency records |
| Mobile/paging app | Device registration, push tokens, app permissions, provider delivery | Delivery status, test device receives push and acknowledges |
| SMS/voice | Test numbers, country/format, carrier, quiet hours, retries, and fallback | Provider message/call ID, delivery status or test device confirmation |

Never treat a secondary channel as sole proof for critical pages. If policy requires multiple channels, verify ordering, parallelism, or fallback matching configuration. Test rate limits and send caps so alert storms do not lock out or delay delivery.

## 12. Fault Injection: Proving Delivery Under Failure

Happy-path testing is necessary but insufficient. Simulate realistic faults to prove the system detects, retries, falls back, or escalates properly.

| Scenario | Safe Simulation Method | Expected Result |
| --- | --- | --- |
| Missing metrics | Stop test exporter or drop staging samples | Missing-telemetry alert or test failure detected |
| Scrape timeout | Throttle test target network/response | Prometheus logs scrape error; test alert fires per policy |
| Rule evaluation error | Run broken rule fixture in CI/staging | Validation fails; broken rule is blocked from deploy |
| Prometheus cannot reach Alertmanager | Temporarily block test endpoint | Send error logged; retries or HA peer works per design |
| One Alertmanager replica down | Stop staging replica | Remaining replica ingests and notifies per HA design |
| Accidental silence | Create test silence matching test alert | Watchdog flags suppression; test confirms alert state persists |
| Misconfigured inhibition | Test source/target with matching vs. mismatching labels | Only scoped target gets suppressed |
| Route with no receiver | Send test labels matching no route | Fallback or route validation catches it without silent drop |
| Receiver returns 500 | Configure test receiver for transient failure | Retry/backoff and recovery recorded |
| Receiver timeout | Delay test receiver past timeout | Timeout observed; retries spawn zero duplicate actions |
| Provider fails push | Use sandbox device unable to receive push | Provider logs failure or triggers fallback channel |
| Responder fails to acknowledge | Withhold ack in paging sandbox | Escalation hits backup on schedule |
| Empty on-call schedule | Create test schedule lacking primary | Fallback/on-call manager notified or config error alerted |
| Alert resolved | Return test condition to normal | Resolved notice sends if `send_resolved` enabled |

Fault injections require time limits, owners, rollbacks, and cleanup. Execute only in staging/sandboxes or tightly scoped approved production windows. Never deliberately break production Alertmanager, receivers, or schedules during live hours just to test.

## 13. Measure Hop-by-Hop and End-to-End Latency

A test notification might arrive yet miss its deadline. Measure every interval:

\[
T_{end-to-end} = T_{acknowledged} - T_{signal}
\]

And decompose it:

\[
T_{end-to-end} = D_{scrape} + D_{evaluation} + D_{for} + D_{prometheus\rightarrow AM} + D_{group} + D_{receiver} + D_{provider} + D_{human}
\]

Where:

- `D_scrape`: Signal appearance until Prometheus collects the sample.
- `D_evaluation`: Wait for first rule evaluation seeing the condition.
- `D_for`: Configured pending duration.
- `D_prometheus→AM`: Time to dispatch alert to Alertmanager.
- `D_group`: Grouping/mute delay before notification dispatch.
- `D_receiver`: Receiver processing and response time.
- `D_provider`: Provider delivery time to recipient.
- `D_human`: Time from recipient visibility until acknowledgement.

This is a budget breakdown; not all components expose direct timestamps or add linearly in every architecture. With parallel multi-channel dispatch, recipient arrival time may match the fastest branch. Document measurement definitions and link events via correlation IDs.

Track p50, p90/p95, and deadline breach rates. Averages mask long-tail webhook or provider stalls. Slice by severity, service, receiver, and channel to locate slow hops.

### Example Latency Budget

Suppose the test target requires sandbox responder acknowledgement within 90 seconds of signal onset:

| Hop | Illustrative Budget |
| --- | ---: |
| Scrape | 15 seconds |
| Evaluation and `for` | 20 seconds |
| Prometheus to Alertmanager | 5 seconds |
| Group wait | 5 seconds |
| Receiver/provider | 15 seconds |
| Responder acknowledgement | 30 seconds |
| **Total** | **90 seconds** |

If actual receiver/provider p95 is 35 seconds, investigate the bottleneck or reallocate budgets. Never shrink `for` to compensate for provider lag, nor raise repeat intervals to hide slow webhooks.

## 14. Observability and Logs Needed for Investigation

Every hop should emit linkable traces. Minimum evidence set:

| Component | Evidence |
| --- | --- |
| Exporter/target | Metric sample, scrape status, scrape duration, target labels |
| Prometheus | Rule evaluation status, alert state, fingerprint, `startsAt`, send errors |
| Alertmanager | Alert received, group key, route/receiver, silence/inhibition matches, send attempts |
| Receiver | Request ID, schema validation, response status, processing duration |
| Provider | Delivery ID, target schedule/user, delivery status, retries, acknowledgement, and escalation |
| On-call workflow | Incident ID, actor, ack timestamp, first action, and outcome |

Pass a consistent `test_run_id` or correlation ID end-to-end where supported. Where one ID cannot cross every system, maintain mappings linking fingerprint, group key, notification ID, and provider delivery ID.

Never log tokens, webhook secrets, passwords, sensitive message bodies, or unnecessary personal data. Log receiver names, credential IDs, HTTP statuses, latencies, and event IDs for debugging without leaking secrets.

### Self-Monitoring the Alerting System

The alerting pipeline needs dedicated health checks:

- Prometheus target health and rule evaluation errors.
- Alertmanager availability, cluster peer status, and notification failures.
- Receiver webhook queues or processing backlogs.
- Provider API error rates, delivery failures, and rate limits.
- Age of last event reaching each test/health-check receiver.
- Schedule health, primary/backup coverage, and escalation checks.
- Audit log health and independent pipeline telemetry.

Never let an alerting system monitor itself exclusively through one single receiver. Maintain at least one health signal or watchdog outside the path under test.

## 15. Testing Configuration Changes and Regressions

Any edit to alert rules, routes, or receivers can break a previously working path. Integrate appropriate tests into CI/CD.

### On Prometheus Rule Changes

- Run `promtool check rules`.
- Run `promtool test rules` covering spikes, sustained outages, resolution, and missing data.
- Compare labels, annotations, severity, `for`, and runbook links.
- Verify upstream metrics and recording rules.

### On Alertmanager Changes

- Validate config with the tool matching your running version.
- Verify the route tree and chosen receivers against sample label sets.
- Check group keys, group timings, repeats, and `send_resolved`.
- Test silences/inhibitions and missing/mismatched labels.
- Test receiver payloads, timeouts, retries, and idempotency.

### On Paging Provider Changes

- Test schedules, primary, backup, time zones, and holidays.
- Test push/email/SMS/voice per policy.
- Test acknowledgement, timeouts, and escalation.
- Test provider outages and fallback channels.

### Layered Test Contract

A CI pipeline can separate stages into:

1. PromQL and alert state unit tests.
2. Alertmanager configuration tests.
3. Prometheus → Alertmanager integration tests.
4. Alertmanager → receiver contract tests.
5. Receiver → provider sandbox integration tests.
6. End-to-end exercises to test users and escalation schedules.

You do not need live phone drills on every commit. Run unit/config/contract tests continuously; run sandbox end-to-end tests on schedule, ahead of major releases, or after receiver, credential, and on-call policy updates.

## 16. Full-Path Test Matrix

The matrix below provides baseline scenarios to tailor to your architecture.

| ID | Input | Focus Hop | Expected Outcome |
| --- | --- | --- | --- |
| TP-01 | Metric exceeds threshold for `for` | Exporter → Prometheus → Alertmanager | Alert fires with right labels and route |
| TP-02 | Spike shorter than `for` | Rule evaluation | No page; pending resets cleanly |
| TP-03 | Metric disappears | Scrape/absence detection | Missing telemetry detected per policy |
| TP-04 | Alert carries test label | Route | Only sandbox receiver receives it |
| TP-05 | Two alerts share group | Grouping | One notification group containing all alerts |
| TP-06 | Alert refreshes with same identity | Dedup | No duplicate pages outside policy |
| TP-07 | Source and target inhibition | Inhibition | Target notification suppressed within scope |
| TP-08 | Silence expires | Silence lifecycle | Notification resumes post-expiry |
| TP-09 | Receiver returns 500 then recovers | Retry | Retried per policy without duplicate actions |
| TP-10 | Receiver returns 2xx | Webhook contract | Alertmanager logs accepted; receiver saves event ID |
| TP-11 | Provider sandbox dispatches page | Provider delivery | Test user receives notification |
| TP-12 | Test user acknowledges | Ack | Provider logs timestamp and halts escalation |
| TP-13 | No acknowledgement | Escalation | Backup receives page on time |
| TP-14 | Alert resolves | Resolved delivery | Receiver gets resolved if enabled |
| TP-15 | One Alertmanager replica down | HA | Peer replica keeps serving per design |
| TP-16 | Receiver times out post-processing | Idempotency | Retries create no duplicate tickets/incidents |
| TP-17 | Unmatched route | Default route | Proper fallback or config check catches error |
| TP-18 | Empty on-call schedule | On-call schedule | Fallback/manager notified |
| TP-19 | Expired credential | Authentication | Error observed and alerted over independent path |
| TP-20 | Audit pipeline drops heartbeat | Independent monitoring | Watchdog detects lost trail |

Each test case must record `test_run_id`, config versions, timestamps, outcomes, and evidence. When tests involve humans, use sandbox schedules or pre-consented participants.

## 17. Full-Path Drill Walkthrough

Suppose the SRE team needs to validate `checkout` API error alerting from metrics to sandbox on-call.

### Preparation

- Staging Prometheus holds `notification_path_test_signal`.
- Alert rule `NotificationPathTest` sets `for: 15s`.
- Staging Alertmanager routes `environment=staging` and `test_run_id`.
- Test webhook receiver logs request IDs and responds per contract.
- Paging sandbox defines `oncall-test-primary` and backup `oncall-test-backup`.
- Test schedule enforces a 30-second acknowledgement timeout before escalating.

### Execution

1. Generate a unique test run ID and set the test metric to 1.
2. Confirm Prometheus scrapes the sample and the rule enters pending.
3. After `for`, verify the alert fires with accurate `service`, `team`, `severity`, `environment`, and `test_run_id`.
4. Verify Alertmanager ingests the alert, picks route `notification-test`, and forms the group.
5. Test receiver logs the payload, returns `2xx`, and saves the correlation ID.
6. Provider sandbox pages primary.
7. In branch one, primary acknowledges; verify escalation stops.
8. In branch two, withhold acknowledgement; verify backup receives the page after 30 seconds.
9. Reset the metric to 0; confirm alert resolves and resolved notification completes.
10. Purge test events, mock tickets/incidents, and test data per retention.

### Evaluation

Audit hop-by-hop timelines, verify deadlines, and confirm zero notifications leaked to production receivers. If the provider received the webhook yet the test user received no page, the fault lies downstream of the receiver—do not tweak PromQL. If Alertmanager picked the wrong receiver, inspect labels and routes before debugging the provider.

## 18. Troubleshooting by Last Successful Hop

When a test fails, locate the last hop with confirmed success and inspect the very next hop.

| Last Confirmed Evidence | Likely Failing Hop | Investigation Focus |
| --- | --- | --- |
| Metric sample present | Rule did not emit alert | PromQL, label matchers, evaluation, `for`, rule errors |
| Alert firing in Prometheus | Alertmanager missing alert | Endpoint, DNS, TLS, network, send errors, HA config |
| Alertmanager received alert | No notification sent | Silences, inhibition, routes, group wait, mute timings |
| Notification attempt created | Receiver did not receive | URL, TLS, auth, timeouts, DNS, firewall |
| Receiver returned 2xx | Provider did not dispatch | Receiver mapping, provider API, credentials, rate limits |
| Provider logged delivered | Device did not display | Push tokens, app permissions, device state, carrier/provider status |
| Recipient saw page without ack | Broken ack workflow or unclear instructions | Provider actions, links, app permissions, escalation policy |
| Primary unacked yet backup got nothing | Escalation failure | Schedules, timeouts, time zones, fallback recipients |

Never jump straight to editing thresholds when the fault lies in routing or providers. Nor blame "on-call missed the page" without proof the provider actually delivered to the target device/channel.

## 19. Delivery Path Security and Reliability

Notification payloads can expose service names, environments, errors, dashboard URLs, and operational context. Protect both transport and endpoints:

- Enforce TLS on webhooks and APIs; authenticate callers using organization-approved schemes.
- Scope tokens per receiver and environment; rotate credentials per policy.
- Never log secrets, tokens, or sensitive payloads.
- Validate payloads, bound payload sizes, and rate-limit endpoints.
- Block replay or forged requests if receivers are externally reachable.
- Isolate test and production credentials, endpoints, and channels.
- Implement retries/backoff without sparking retry storms.
- Protect audit events and track receiver/route change history.
- Verify runbook/dashboard permissions so responders can open them during incidents.

If notifications touch user data or security details, send only the minimum needed for triage and link to access-controlled systems for details. Never place request bodies, tokens, or personal data inside routing labels.

## 20. Testing Cadence and Operational Metrics

Never test the delivery path only at initial setup. Expiring credentials, schedule changes, endpoint migrations, expired certificates, or revoked bot permissions can break paths months later.

Reference schedule:

| Frequency | Activity |
| --- | --- |
| Every rule commit | PromQL/rule unit tests and config linting |
| Every route/receiver change | Config tests, contract tests, and routing integration tests |
| Daily | Endpoint health checks, queues, provider APIs, and audit heartbeats |
| Weekly | Synthetic alerts to sandbox receivers verifying delivery |
| Monthly | Acknowledgement/escalation drills against test schedules |
| Before major releases | Full end-to-end tests and fault injection in staging |
| After credential, on-call policy, or provider changes | Immediate testing of affected channels and escalations |

Operational metrics should include:

- Periodic end-to-end test PASS rate.
- p50/p95 latency from firing to receiver acceptance and provider delivery.
- p50/p95 time to acknowledgement.
- Accurate receiver routing rate.
- Receiver/provider error rates and recovery times.
- Successful escalation rate when unacknowledged.
- Proper resolved-alert handling rate.
- Accidental test dispatches to production receivers (target: 0).

Set thresholds by severity and service commitments. Passing a staging test does not guarantee production shares identical DNS, credentials, rate limits, or on-call schedules; maintain non-paging production health checks and controlled procedural drills.

## 21. Pre-Sign-Off Checklist for Delivery Path Readiness

- [ ] Every hop from metrics to acknowledgement and escalation is mapped.
- [ ] Tests specify IDs, environment, labels, deadlines, expected receivers, and cleanup plans.
- [ ] Test alerts are isolated from default production routes.
- [ ] Metrics and scrapes provide fresh data with accurate labels.
- [ ] Prometheus rules transition pending/firing/resolved accurately under test.
- [ ] Prometheus dispatches alerts to required Alertmanager endpoints.
- [ ] Alertmanager grouping, dedup, inhibition, silences, and routes match policy.
- [ ] Receivers validate payloads, responses, timeouts, retries, and idempotency.
- [ ] Providers select the right schedules, primaries, backups, and target channels.
- [ ] Both acknowledged and unacknowledged branches have been verified.
- [ ] Escalations reach the right recipients within deadlines.
- [ ] Resolved notifications process accurately where required by receivers.
- [ ] Timestamps, correlation IDs, and evidence exist for every hop.
- [ ] At least one receiver/provider fault drill ran in sandbox.
- [ ] Test data, silences, mock tickets, and mock incidents are cleaned up post-run.
- [ ] Independent health checks detect failures in the delivery path itself.

Testing the delivery path from input signal to recipient proves your alerting system can genuinely support responders when incidents hit. By separating hops, measuring latencies, verifying integration contracts, and drilling fault branches, operations confirms alerts are detected, dispatched, routed, delivered, and escalated accurately. A path is production-ready only with verified evidence from input through acknowledgement, paired with independent monitoring to catch outages in the notification path itself.
