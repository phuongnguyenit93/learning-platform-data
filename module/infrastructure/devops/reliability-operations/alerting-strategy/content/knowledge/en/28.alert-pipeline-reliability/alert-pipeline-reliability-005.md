# Using Continuous Synthetic Probes Across the Entire Alert Path

An alerting system can look healthy on dashboards yet still fail to wake the on-call engineer during an incident. Prometheus may evaluate rules and Alertmanager may receive alerts, yet webhooks to the paging system can fail; the integration might return HTTP 200 without creating an incident; or notifications might go to an unmonitored channel. Checking individual processes or counting firing alerts alone does not tell operations teams whether the full path works end to end.

In the `DEVOPS_ALERTING_STRATEGY` module, continuous synthetic signals verify the alert path using controlled test events. The signal travels through the telemetry source, Prometheus scrape and rule evaluation, Alertmanager, routing, notification integrations, receiving systems, and final acknowledgement. An independent monitor checks whether the signal arrives on time, catching even cases where the pipeline stops sending completely.

This lesson covers designing canary alerts, heartbeats, and dead man's switches; distinguishing hop-by-hop checks from end-to-end checks; measuring latency and delivery rates; avoiding circular self-monitoring; and operating continuous testing without paging production on-call schedules falsely.

## 1. The Alert Path Consists of Multiple Independent Hops

An alert typically traverses several components before turning into human action:

~~~text
Synthetic source / probe scheduler
            |
            v
Exporter or metric endpoint
            |
            v
Prometheus scrape / remote ingestion
            |
            v
Rule evaluation and alert state
            |
            v
Alertmanager receives alert
            |
            v
Route / grouping / inhibition / silence
            |
            v
Notification queue and integration
            |
            v
Webhook / paging / ticket / chat provider
            |
            v
Destination receives and records receipt
            |
            v
Independent watchdog verifies heartbeat
~~~

Each hop can fail differently:

- Probe scheduler stops running or fails to emit signals.
- Exporter stops responding, loses permissions, or returns stale metrics.
- Prometheus fails to scrape, fails to ingest data, or encounters rule evaluation errors.
- Alertmanager fails to receive alerts, suffers cluster instability, or has not reloaded config.
- Routing picks the wrong receiver, grouping delays notifications, or silences/inhibitions block alerts unexpectedly.
- Integration queue stalls, retries too long, or hits provider rate limits.
- Webhook returns errors, tokens expire, or the target endpoint fails to process payloads.
- Provider accepts the request yet the message never appears in the channel or no incident is created.
- No independent system detects that the heartbeat vanished.

A health endpoint only proves a component answers HTTP. It does not prove the entire alert path works. Pair per-stage health checks with synthetic transactions traversing the pipeline and a watchdog observing outcomes from outside.

## 2. Distinguishing Health Checks, Canary Alerts, and End-to-End Probes

These check types complement one another:

| Check Type | Scope | What It Proves |
|---|---|---|
| Component health check | A single process/API/cluster | Component responds and passes basic health checks |
| Telemetry heartbeat | Exporter or metric source to Prometheus | Fresh data is generated and collected |
| Rule canary | Prometheus rule engine | Rules evaluate and fire alerts on test conditions |
| Alertmanager canary | Prometheus to Alertmanager | Alerts are accepted and present in alert state |
| Notification canary | Alertmanager to integration | Notifications are generated and sent via connector |
| Destination receipt | Final receiving system | Target endpoint received and processed the event |
| End-to-end synthetic probe | Test source to final receipt | Alert path operates across the tested scope |

Do not call an HTTP GET to Alertmanager an end-to-end test; that checks only an API or process. Do not call a direct test webhook a full-pipeline check if it bypasses Prometheus and Alertmanager.

A solid design has at least three layers: component checks for fault isolation, synthetic alerts to exercise the path, and an independent watchdog to detect missing signals.

## 3. Defining What Needs Continuous Testing

Before deploying probes, establish operational goals:

- Are critical alerts created once test conditions appear?
- Does Prometheus scrape the probe source and evaluate rules properly?
- Does Alertmanager receive alerts within expected latency?
- Do labels traverse the pipeline intact to hit the right route branch?
- Do notifications reach integrations and destinations?
- Do destinations record receipts, tickets, or test events?
- Are firing and resolved states handled per policy?
- When any stage halts, does the watchdog detect it within the time budget?

Not every alert class needs identical synthetic coverage. Prioritize critical paging routes, integrations tied to on-call schedules, and failure domains where silent alert loss carries severe risk. For ticketing or digest channels, longer intervals may suffice.

## 4. Designing a Synthetic Signal with Stable Identity

A synthetic alert must be easy to distinguish from real alerts, have an owner, and remain traceable across stages. Use a bounded label set:

~~~yaml
labels:
  pipeline_probe: "true"
  probe_name: "prometheus-to-receiver"
  service: "alerting"
  team: "observability"
  environment: "production"
  severity: "info"
~~~

These labels are examples; align them with your environment's vocabulary and schema. Never put timestamps, UUIDs, request IDs, or per-run values into labels, as they churn alert fingerprints and explode cardinality.

Each run can carry its own correlation ID, placed in annotations or probe payloads/logs rather than identifying labels. For example:

~~~yaml
annotations:
  summary: "Synthetic alert pipeline heartbeat"
  probe_run_id: "run-20261201T120000Z"
  expected_destination: "observability-test-inbox"
~~~

In production systems, `probe_run_id` must be generated per run and preserved consistently from scheduler to receipt. Dynamic annotations do not alter alert fingerprints the way labels do, though you should confirm receivers/templates retain the field in payloads.

## 5. Choosing a Check Pattern: Heartbeat, Pulse, or Transaction

Three common emission models exist:

**Continuous heartbeat:** a dedicated alert remains perpetually firing while Alertmanager resends on a repeat interval. An external watchdog expects periodic notifications. This is simple and well-suited to detecting a stopped delivery path.

**Periodic pulse:** the probe toggles a metric or state briefly, transitioning the alert from firing to resolved. This tests both state transitions, though it must account for scrape intervals, evaluation intervals, `for`, `group_wait`, and `group_interval` so pulses are never missed.

**Per-run transaction:** a scheduler initiates a test carrying a correlation ID, tracks the event to final receipt, and measures latency. This produces the richest evidence, though it requires receivers/observers capable of recording receipts and correlating run IDs.

You can pair heartbeats for continuous liveness checks with periodic transactions to verify payloads, routing, receivers, and acknowledgements. Avoid duplicating overlapping probes unless each catches a distinct failure mode.

## 6. Using DeadMansSwitch to Test the Notification Path

A dead man's switch alert stays permanently firing. Alertmanager dispatches repeat notifications per `repeat_interval`, while an external system expects heartbeats within a defined window.

Example Prometheus rule:

~~~yaml
groups:
  - name: alert-pipeline-canary
    interval: 30s
    rules:
      - alert: AlertPipelineDeadMansSwitch
        expr: vector(1)
        labels:
          pipeline_probe: "true"
          probe_name: "alertmanager-delivery"
          service: "alerting"
          team: "observability"
          environment: "production"
          severity: "info"
        annotations:
          summary: "Synthetic heartbeat from alert pipeline"
          description: "This alert must be sent periodically to the test receiver."
~~~

The expression `vector(1)` produces an always-firing alert whenever the rule evaluates. Routing can target a test receiver with a short `repeat_interval`, such as a few minutes. The watchdog records the latest notification timestamp and alerts when the heartbeat goes overdue.

Understand the limitation: Alertmanager can keep an already-firing alert alive briefly even after Prometheus stops updating it. Therefore, the watchdog's timeout must exceed the expected send cadence plus alert timeout/resolve delay, while staying short enough to catch pipeline loss promptly. Verify actual expiry behavior against your running version and config.

`DeadMansSwitch` by itself does not prove metric ingestion or individual business rules work. It primarily exercises rule heartbeats, the Alertmanager path, and the notification destination. Maintain separate probes for scraping/telemetry and rule tests.

## 7. Tracking Probe Source Freshness

A probe source can emit a metric recording its latest successful timestamp:

~~~text
alert_pipeline_probe_last_success_timestamp_seconds{
  probe="metrics-source",
  environment="production"
} 1796126400
~~~

Prometheus can alert when the metric becomes stale:

~~~yaml
groups:
  - name: alert-pipeline-source-health
    rules:
      - alert: AlertPipelineProbeStale
        expr: |
          time() -
          alert_pipeline_probe_last_success_timestamp_seconds{
            probe="metrics-source"
          } > 180
        for: 1m
        labels:
          severity: warning
          team: observability
          service: alerting
        annotations:
          summary: "Synthetic probe source stopped updating"
          description: "Heartbeat for metrics-source is older than 3 minutes."
~~~

Metric names and the 180-second threshold are examples. Pick thresholds based on probe cadence, scrape interval, evaluation interval, and tolerable lag.

If the series disappears entirely, timestamp subtraction returns no results. Add a separate rule:

~~~yaml
- alert: AlertPipelineProbeMetricMissing
  expr: absent(alert_pipeline_probe_last_success_timestamp_seconds{probe="metrics-source"})
  for: 1m
  labels:
    severity: warning
    team: observability
    service: alerting
  annotations:
    summary: "Synthetic probe metric not found"
~~~

Check how static labels attach to `absent()` results and ensure this rule does not duplicate target-scrape-down alerts. Another rule can watch `up{job="alert-pipeline-probe"} == 0`; if the target drops out of service discovery, cover missing `up` series as well.

## 8. Checking from Metric Source to Rule Evaluation

To verify the front half of the pipeline, monitor:

- Whether the probe scheduler runs on cadence.
- Whether the exporter endpoint responds and serves fresh samples.
- Whether Prometheus scrape targets report `up`.
- Whether sample timestamps are fresher than the allowed threshold.
- Whether rule groups load and evaluate without errors.
- Whether alert instances enter Pending/Firing states as expected.

Common Prometheus signals include target `up`, rule group status, evaluation failures, and duration. Internal metric names vary across versions; inspect `/metrics` and version-specific docs rather than hardcoding unverified names.

A probe metric may scrape cleanly yet fail to trigger rules due to mismatched selectors or altered label mappings. Check both ingested Prometheus data and resulting alert states. If probe metrics flow via `remote_write` or cloud integrations, add checks verifying ingest lag and arrival at the target backend.

## 9. Checking Prometheus to Alertmanager

At this hop, verify:

- Prometheus points to the right Alertmanager endpoints.
- Network connectivity, DNS, and TLS work properly.
- Alerts arrive with expected labels and annotations.
- Alertmanager ingests alerts and shows them in API/UI.
- External labels do not unexpectedly alter route identity.
- On Prometheus restart or Alertmanager failover, alerts resend per supported mechanics.

Do not inspect endpoint config alone. Use a canary alert with stable labels and verify it appears in Alertmanager. Track alert-send logs, connection errors, and received alert counts. In HA setups, test across replicas and verify receivers do not get out-of-policy duplicate incidents.

## 10. Testing Routing, Grouping, Inhibition, and Silences

Synthetic alerts should be tailored to exercise the intended routing logic. Verify:

- Do labels match expected parent and child routes?
- Is the final receiver right?
- Does `group_by` coalesce alerts as designed?
- Do `group_wait` and `group_interval` delay notifications beyond thresholds?
- Do any inhibition rules accidentally suppress the probe?
- Do broad silences match the probe?
- Does `continue` fan alerts out to unexpected receivers?

A dedicated probe route can dispatch to a test receiver:

~~~yaml
route:
  receiver: default
  routes:
    - matchers:
        - 'pipeline_probe="true"'
      receiver: alert-pipeline-probe
      group_by: ["alertname", "probe_name"]
      group_wait: 0s
      group_interval: 1m
      repeat_interval: 5m

receivers:
  - name: alert-pipeline-probe
    webhook_configs:
      - url: "https://probe-receiver.example/alertmanager"
        send_resolved: true
~~~

The endpoint URL is illustrative; live environments must use test endpoints with proper secret management. Place probe routes intentionally in the route tree. Never make probe matchers broader than necessary or let them intercept real alerts.

A dedicated probe route proves delivery to the probe receiver; it does not automatically prove every production team's route branch works. Run `amtool config routes test` with representative labels for each service/team/environment to validate production matchers, and use per-receiver canaries or controlled drills to verify actual delivery.

## 11. Keeping Synthetic Tests from Waking On-Call Responders

The goal is continuous verification without unplanned disruption. Choose appropriate testing tiers:

| Tier | Approach | What It Verifies |
|---|---|---|
| Unit/route test | `amtool` and test fixtures | Matchers, receiver selection, and route structure |
| Receiver sandbox | Send via integration to a test inbox | Connectivity, payload format, and receiver processing |
| Team canary | One probe per route/receiver targeting a test schedule or test queue | Team mappings and connectors |
| Controlled production drill | Send test page to live schedule during announced window | Full real-world on-call experience |

Never tag continuous probes with production paging severities that wake responders. Use clear probe labels and owned test receivers. When testing real paging is needed, schedule a drill, notify impacted teams, assign a coordinator, and set stop criteria.

Conversely, never build a totally isolated probe route and claim it validates all production routing. Document clearly what route tests, receiver sandboxes, and live drills cover.

## 12. Verifying Destination Receipts, Not Just HTTP Responses

A webhook returning HTTP 2xx may only confirm the gateway accepted the request. It does not necessarily prove a message rendered in chat, created a ticket, or paged the right on-call schedule.

Distinguish these milestones:

1. Alertmanager creates the notification.
2. Integration sends the request.
3. Receiving endpoint returns a response.
4. Provider records the message/event.
5. Destination displays the message or creates an incident.
6. Receiving system emits a correlatable receipt or acknowledgement.

If the target API returns a message ID or incident ID, store it alongside `probe_run_id`. If the destination lacks a receipt API, use a test bot/app polling the inbox or an observer confirming event arrival. Avoid treating "HTTP 200" logs as final proof.

A probe receiver can record:

~~~json
{
  "probe_name": "alertmanager-delivery",
  "probe_run_id": "run-20261201T120000Z",
  "received_at": "2026-12-01T12:00:18Z",
  "destination": "observability-test-inbox",
  "provider_message_id": "msg-test-123",
  "status": "accepted"
}
~~~

This payload is illustrative. Real receipts should record timestamp, correlation ID, destination, provider response, and final status. Never store access tokens, webhook secrets, or unnecessary user content.

## 13. Designing an Independent Watchdog and Dead-Man Alert

The watchdog must observe heartbeats from a failure domain independent of the tested pipeline. If the watchdog relies on the same Prometheus, Alertmanager, receiver, and network path, it can lose the ability to alert precisely when the pipeline fails.

A practical architecture includes:

- Alertmanager sends heartbeats to the probe receiver.
- The probe receiver logs receipts and latest timestamps.
- An external watchdog checks whether the latest receipt is fresher than the allowed window.
- When overdue, the watchdog alerts through an independent channel—such as a separate cloud monitor, status monitor, alternate SMS/paging provider, or approved escalation mechanism.

Never route watchdog alerts back through the suspect Alertmanager. Where total isolation is unavailable, ensure at least a different network, credential, or provider path. Document any remaining shared failure domains so test limits remain clear.

The watchdog itself also requires monitoring. A silent dead watchdog can leave dashboards looking "error-free." Monitor the watchdog via its own heartbeat or an external service check.

## 14. Measuring Latency and Delivery SLIs

A synthetic run should capture timestamps:

- `scheduled_at`: when the probe was scheduled to run.
- `emitted_at`: when the source generated the signal.
- `scraped_at` or `observed_at`: when the backend ingested the sample.
- `alert_fired_at`: when the rule entered Firing.
- `notification_sent_at`: when the integration sent the notification.
- `destination_received_at`: when the destination received it.
- `acknowledged_at`: when the receipt/ack was recorded.

You can compute:

`pipeline_e2e_latency = acknowledged_at - scheduled_at`

`notification_latency = destination_received_at - alert_fired_at`

`source_lag = scraped_at - emitted_at`

A delivery SLI can track the ratio of probes confirmed by the destination within deadline:

`delivery_success_ratio = timely_acknowledged_probes / expected_probes`

The denominator must come from the expected probe schedule, not just sent probes. If the scheduler dies and emits nothing, a denominator based on observed probes drops to zero and hides the outage. The watchdog or an independent scheduler must know how many runs should have occurred.

Illustrative example target: 99% of synthetic alerts receive destination receipts within 60 seconds over a 30-day window. Real targets should reflect alert criticality, integration latency, and response requirements. Never apply one deadline across pages, tickets, and digests.

## 15. Metrics for Probe Receivers and Watchdogs

Probe receivers can emit standardized metrics:

~~~text
alert_pipeline_probe_expected_total{probe="full-path"}
alert_pipeline_probe_received_total{probe="full-path"}
alert_pipeline_probe_ack_total{probe="full-path",destination="test-inbox"}
alert_pipeline_probe_last_ack_timestamp_seconds{probe="full-path"}
alert_pipeline_probe_delivery_duration_seconds_bucket{probe="full-path",le="..."}
alert_pipeline_probe_failures_total{probe="full-path",stage="destination"}
~~~

Metric names and labels are organization-defined example schemas. Keep labels low-cardinality: `probe`, `stage`, `destination` class, and `environment`. Never put `probe_run_id`, message ID, or timestamps into labels; keep them in logs, traces, or receipts.

Alertmanager metrics on notification counts, failures, and latencies add helpful visibility. Verify exact metric names and labels on your running version's `/metrics` endpoint before writing rules. Never infer destination receipts solely from integration send-success metrics.

## 16. Alerting on Missing Heartbeats or Degraded Delivery

A watchdog can alert when receipts go stale:

~~~yaml
groups:
  - name: alert-pipeline-watchdog
    rules:
      - alert: AlertPipelineHeartbeatMissing
        expr: |
          time() -
          alert_pipeline_probe_last_ack_timestamp_seconds{
            probe="full-path"
          } > 600
        for: 1m
        labels:
          severity: page
          service: alerting
          team: observability
        annotations:
          summary: "No heartbeat received from alert pipeline"
          description: "No end-to-end receipt received for more than 10 minutes."
~~~

This example assumes `last_ack` is scraped by an independent observability system and 600 seconds matches the probe cadence. If the series vanishes completely, add an `absent` check or track expected schedules in watchdog state. If this rule evaluates inside the same Alertmanager under test, it can fail silently during pipeline outages; ensure an out-of-band alerting path exists.

Integration failure rates can also be watched:

~~~promql
sum by (integration) (
  rate(alertmanager_notifications_failed_total[5m])
)
~~~

Verify metric names/labels against your Alertmanager version. Normalize failure counts against total notifications and per receiver; raw failures can climb simply from higher traffic. Distinguish transient retryable blips from sustained delivery failures.

## 17. Choosing Probe Cadence, Timeouts, and Retries

Overly frequent probes create noise and cost; infrequent probes widen detection blind spots. Align cadence with detection goals and acceptable delay.

| Route Type | Reference Cadence | Reference Watchdog Deadline |
|---|---|---|
| Page-critical route | 1–5 minutes | 2–3 cycles plus processing timeout |
| Ticket integration | 5–15 minutes | Per ticket creation SLA |
| Chat notification | 5–10 minutes | Per provider rate limits |
| Digest/email | Per send schedule | Per expected digest delivery time |

These figures are starting baselines. Account for total delay across scheduler, scrape, evaluation, `for`, `group_wait`, `group_interval`, queue, retries, and provider. Watchdog deadlines must exceed normal jitter yet stay under maximum tolerable outage duration.

Probe retries should apply backoff and jitter to avoid post-outage bursts. Never infinitely retry a permanently broken payload; record the failure, classify the error, and let the next scheduled cadence issue a fresh run. Receivers should support idempotency so retries do not create duplicate test incidents.

## 18. Testing Firing, Resolved, and Group Updates

Alert paths do more than fire—many systems depend on resolved notifications to update incidents or close tickets. Synthetic tests should confirm:

- Firing notifications arrive within deadline.
- Alertmanager sends resolved when the rule clears and the receiver sets `send_resolved`.
- The destination correlates resolved events to the right test event.
- Group updates when new alert members join do not drop existing members.
- Repeat notifications do not open duplicate incidents for the same heartbeat.
- Grouping and `repeat_interval` do not fool the watchdog into treating repeat sends as fresh probe runs.

Using an always-firing alert with `repeat_interval` measures notification heartbeats, not the firing/resolved rule cycle. When both states need verification, run a sufficiently wide pulse and confirm `group_wait`/evaluation do not swallow transitions. Separate both metrics on dashboards.

## 19. Testing Controlled Failure Modes

A solid test confirms both that the watchdog detects faults and that operators can isolate the broken hop. Run in staging or receiver sandboxes:

| Failure Injection | Expected Outcome |
|---|---|
| Stop probe exporter | Scrape/heartbeat stale alert fires |
| Block scrape target | Prometheus spots target down or missing series |
| Break test rule match | Expected canary stops firing; watchdog catches missing receipt |
| Block Prometheus to Alertmanager | Alert send fails and last heartbeat expires |
| Shut down one Alertmanager replica | Surviving replica continues per HA design |
| Break route matcher | Route test fails or probe hits fallback; receipt shows wrong receiver |
| Create silence matching probe | Test catches suppression; policy reviewed |
| Make webhook receiver return 5xx | Notification failures/retries rise; watchdog catches missing receipt |
| Simulate provider rate limit | Backoff engages without a retry storm |
| Return HTTP 2xx without creating destination event | Destination receipt check fails |
| Stop watchdog | Independent monitor catches missing watchdog heartbeat |
| Drop resolved notifications | Lifecycle test catches unclosed test events |

Never break production solely to test the watchdog. Use staging with matching topology or approved fault injection with defined start/end times and owners. After every test, confirm configs, routes, and receivers return to normal.

## 20. Protecting Synthetic Routes from Accidental Silences and Inhibitions

Probes can be suppressed by the very mechanisms built to reduce noise. That can be helpful intentionally, yet dangerous if heartbeats stay silenced indefinitely.

Principles:

- Use a clear, bounded `pipeline_probe` label.
- Route probes to a dedicated, owned test receiver.
- Audit inhibition rules so broad target matchers never block probes.
- Never create long-lived silences matching all alerts for `service="alerting"`.
- Run automated checks detecting active silences matching probes.
- Record suppressed states in the observer if supported by the API.
- Run route tests after every label or route-tree change.

A silenced canary alert can still show up in Alertmanager without sending notifications, causing the watchdog to observe missing receipts. That is expected during intentional maintenance, provided maintenance exceptions carry an owner, expiry, and alternate alerting path.

## 21. Managing Probe Credentials and Data Safely

Probes often require webhook URLs, API tokens, or permissions to create test events. Treat these credentials as production secrets:

- Provision dedicated credentials for synthetic receivers.
- Grant least privilege: only create test events or write to test destinations.
- Store secrets in an approved secret manager or platform store.
- Never place tokens, secret webhook URLs, or signatures in labels, annotations, logs, or dashboards.
- Rotate credentials regularly and re-verify probes after rotation.
- Protect probe receiver endpoints with network policies, authentication, and rate limits.
- Never put PII or live incident data into test payloads.
- Maintain audit trails for probe receiver and permission changes.

When testing live production integrations is necessary, use vendor-supported test modes and test credentials where available. Never reuse a responder's personal credentials for continuous probes.

## 22. Dashboards for Alert Pipeline Health

Dashboards should summarize per-stage health at a glance:

| Panel | Metric or Data | Question |
|---|---|---|
| Last successful probe | Latest receipt timestamp | Does the alert path have a fresh heartbeat? |
| End-to-end latency | `scheduled_at` to `acknowledged_at` | Are notifications arriving within deadline? |
| Delivery success ratio | Timely acks / expected runs | What percentage of probes succeed? |
| Stage latency | Source, scrape, evaluation, send, destination | Which hop is slowing down? |
| Notification failures | Failed/total by integration | Which provider or connector is failing? |
| Probe state | Firing, resolved, suppressed | Do alerts traverse the lifecycle cleanly? |
| Route result | Expected receiver vs. actual receiver | Do alerts take the intended branch? |
| Watchdog health | Latest watchdog heartbeat | Is the independent monitor alive? |
| Silence/inhibition | Suppressed probes | Is a policy blocking the canary? |

Display timestamps in UTC while allowing local-time views during coordination. Annotate maintenance windows, credential rotations, provider incidents, and alerting config releases. Document metric source, units, time windows, and measurement caveats on every panel.

## 23. Operating Continuous Probes

A practical operational workflow:

1. Select critical routes to monitor and define delivery objectives.
2. Specify sources, cadences, stable labels, and correlation IDs.
3. Build receivers/observers capable of recording final receipts.
4. Configure Prometheus rules or suitable synthetic transactions.
5. Add probe routes with owners, test receivers, and clear suppression policies.
6. Run `amtool` route tests for production branches needing verification.
7. Connect an independent watchdog outside the primary pipeline.
8. Test firing/resolved flows and measure latency in staging.
9. Set expected intervals, timeouts, retries, and escalations.
10. Roll out in phases while watching receipts and failures.
11. Run periodic failure-injection exercises.
12. Review probes whenever labels, routes, receivers, credentials, or providers change.

Every probe needs an owner, runbook, maintenance schedule, and success criteria. Without an owner to act on probe failures, a probe only adds another dashboard without improving reliability.

## 24. Common Misconceptions

| Misconception | Why It Is Wrong | Proper Verification |
|---|---|---|
| Healthy processes mean a healthy alert pipeline | Does not test routing or destinations | Synthetic end-to-end probe |
| HTTP 200 means on-call got paged | Gateway may only have accepted the request | Destination receipt/acknowledgement |
| `DeadMansSwitch` proves every rule works | Only tests one generic alert path | Rule tests and per-route canaries |
| Dedicated probe route proves production routing | May bypass production routes | `amtool` route tests and controlled drills |
| Zero notification failures mean zero lost alerts | Probes or alerts may never have fired | Expected schedule and independent watchdog |
| A watchdog inside the same Alertmanager is independent | Alertmanager failure blocks the watchdog too | Out-of-band monitoring channel |
| Each probe run needs a UUID label | Explodes cardinality and fingerprints | Put run IDs in annotations/logs |
| Infinite retries guarantee delivery | Triggers retry storms and duplicates | Bounded retries, backoff, idempotency |
| Silencing a probe is harmless | Watchdog sees missing receipts or loses blind-spot detection | Managed maintenance and alternate checks |

## 25. Pre-Production Review Checklist for Probes

**Design and scope**

- Does the probe exercise the exact stages needing verification?
- Are component checks, route tests, and end-to-end transactions distinguished?
- Are labels stable, low-cardinality, and owned?
- Do correlation IDs propagate across the pipeline without becoming labels?
- Are firing and resolved states tested if required by the lifecycle?

**Delivery and watchdog**

- Are receipts verified at the final destination?
- Is the watchdog independent of the tested alert path?
- Does the watchdog have its own heartbeat?
- Is the expected schedule independent of observed probe counts?
- Do timeouts account for scrape, evaluation, group wait, queue, and provider latency?
- Does an alternate alert path exist if Alertmanager or the primary receiver fails?

**Safety and operations**

- Do probes target test receivers or announced drill windows?
- Is there protection against accidentally waking production on-call schedules?
- Are probes protected from unintended silences/inhibitions?
- Are credentials managed securely and rotatable?
- Are owner, runbook, and maintenance procedures documented?
- Has failure injection been run in an appropriate environment?
- Do dashboards distinguish notification sends, provider receipts, and human acknowledgements?

Continuous synthetic signals turn the alert path into an observable, measurable system. When synthetic alerts traverse defined stages, receipts are confirmed at destinations, watchdogs operate independently, and failure modes are exercised under control, operations teams spot alerting blind spots early. Always document clearly what the probe proves, what remains untested, and who responds when a heartbeat goes missing.
