# Lab: Testing Delivery Path Loss with Independent Canary Signals

## 1. Practice Objectives

An alert can evaluate successfully yet fail to reach on-call due to misrouting, notifier failure, provider timeouts, expired credentials, or unreachable recipient devices. If all pipeline health-check alerts travel through that same pipeline, a delivery outage can leave the system completely silent. This lab builds a canary signal traversing the primary alerting path and a watchdog residing outside that failure domain to detect when receipts fail to arrive on time.

After this lab, learners will be able to:

- Map and identify failure domains along the alert delivery path.
- Create a scheduled canary flowing through collection, evaluation, routing, and delivery.
- Record receipts at the destination and verify ACKs against an explicit deadline.
- Use an independent watchdog to detect missing canary receipts.
- Distinguish canary source failures, pipeline failures, and independent alert channel failures.
- Simulate delivery path loss in a test environment, gather evidence, and recover safely.

**Suggested duration:** 90–150 minutes. **Environment:** staging or sandbox with a dedicated test receiver. Do not intentionally block production providers, revoke real credentials, or disrupt production paging channels in this exercise.

## 2. Lab Context and Architecture

Assume service `checkout` uses Prometheus for metric collection, a rule evaluator for alerts, Alertmanager for routing, and a paging provider to notify on-call. We add a dedicated canary for the alerting pipeline:

```mermaid
flowchart LR
    subgraph Main["Primary alerting path under test"]
      A[Canary exporter] --> B[Prometheus scrape]
      B --> C[TSDB]
      C --> D[Rule evaluator]
      D --> E[Alertmanager route]
      E --> F[Notifier]
      F --> G[Test receiver / paging provider]
      G --> H[Receipt endpoint]
    end
    subgraph Independent["Independent verification path"]
      I[Canary source heartbeat] --> J[External watchdog]
      H --> J
      J --> K[Out-of-band alert channel]
      K --> L[Secondary responder]
    end
```

The canary exporter emits heartbeats on a schedule and is collected through the pipeline under test. An alert rule fires the canary alert while the heartbeat stays fresh; Alertmanager sends it periodically to the test receiver. The receiver durably records a receipt and updates the watchdog. The watchdog checks two independent conditions: the canary source is alive and receipts from the primary alerting path remain fresh. When the source is alive but receipts vanish, the watchdog concludes the primary path is likely disrupted and alerts via an out-of-band channel.

The watchdog must not run on the same Prometheus, evaluator, Alertmanager, notifier, or provider being tested. If it uses those same components to report failures, a shared failure can erase both the test signal and the failure alert.

## 3. Distinguishing Three Probe Types

The lab uses three checks with distinct scopes:

| Probe | Path | What is tested |
|---|---|---|
| End-to-end canary | Exporter → scrape → storage → evaluation → routing → notifier → receiver | Entire primary path from collection to destination |
| Direct delivery probe | Synthetic sender → notifier/contact point → receiver | Isolates routing/delivery leg, bypassing collection and rule evaluation |
| Independent watchdog | Canary source + receipt → external system → out-of-band channel | Detects missing canary or receipt and alerts across a different failure domain |

A direct delivery probe does not replace an end-to-end canary. If the direct probe succeeds while the end-to-end receipt is missing, focus on collection, storage, query, evaluator, or routing. If both fail, suspect the notifier, provider, receiver, or a shared dependency. The watchdog is a detection mechanism; by itself, it does not pinpoint the exact broken hop.

## 4. Safety Preconditions Before Starting

Before injecting controlled faults, confirm:

- A dedicated staging/sandbox and test receiver exist; test messages must never accidentally page production on-call.
- A lab owner, an observer, and someone with abort authority are assigned.
- Endpoints, accounts, namespaces, routes, and credentials dedicated strictly to testing are identified.
- A healthy baseline of the canary and watchdog has run for at least 5–10 minutes.
- An out-of-band communication channel exists to halt the lab if unexpected impact occurs.
- Procedures exist to restore configs, rules, routes, network policies, and test credentials.
- No customer data, real secrets, or payloads containing tokens are used.
- Relevant teams are notified if testing may generate notifications or event logs.

**Stop condition:** abort immediately if test notifications reach unplanned production recipients, user traffic shows signs of impact, backlogs exceed lab limits, real credentials are modified, or the watchdog fails to alert via the independent channel.

## 5. Preparing Components and Data

Provision the following components in the test environment:

| Component | Minimum configuration | Lab owner |
|---|---|---|
| Canary exporter | Emits heartbeat timestamp/sequence every 30 seconds | Observability lab owner |
| Prometheus | Scrapes exporter every 15 seconds; stores canary metric | Metrics owner |
| Alert rule | Evaluates heartbeat freshness | Rule/evaluation owner |
| Alertmanager | Routes canary alert to test receiver with suitable repeat interval | Routing owner |
| Test receiver | Receives firing notifications, logs timestamped receipts | Delivery test owner |
| Independent watchdog | Tracks source heartbeat and receipt age | Monitoring owner |
| Out-of-band channel | Independent channel reporting lost receipts | Secondary responder |

Assign a stable `pipeline_id` such as `primary-staging`. Do not put per-run values into metric labels to avoid high cardinality; a unique `run_id` can live in payloads, annotations, or receipts. Synchronize clocks across components using NTP or a time-sync service and record UTC timestamps.

## 6. Designing Heartbeats and Receipts

The canary exporter can expose two metrics:

```text
alert_pipeline_canary_heartbeat 1
alert_pipeline_canary_last_emit_timestamp_seconds 1796126400
```

Labels should be stable and low-cardinality, such as `pipeline`, `environment`, and `service`. Timestamps must be Unix epoch seconds. Never use tokens, personal emails, request IDs, or secrets as labels.

Each time the receiver gets a `firing` notification, it writes a receipt containing:

```json
{
  "pipeline_id": "primary-staging",
  "alert_name": "AlertPipelineCanary",
  "state": "firing",
  "received_at": "2026-12-01T10:00:30Z",
  "provider_message_id": "test-message-reference",
  "run_id": "lab-run-20261201-01"
}
```

The example above is an illustrative payload; never log credentials or user data. The receiver confirms a receipt only after durable persistence. HTTP 2xx from an adapter only proves the receiver accepted the request per contract; a persisted and independently observed receipt confirms delivery to the lab endpoint.

Do not count `resolved` notifications as successful heartbeats. When the exporter vanishes or metrics go stale, the alert may resolve; `resolved` receipts should be logged for debugging but must never refresh the `firing` receipt timestamp.

## 7. Configuring the Canary Alert Rule

Sample Prometheus rule firing when the heartbeat is newer than 90 seconds:

```yaml
groups:
  - name: alert-pipeline-canary
    interval: 30s
    rules:
      - alert: AlertPipelineCanary
        expr: |
          time() - alert_pipeline_canary_last_emit_timestamp_seconds < 90
        for: 0m
        labels:
          severity: info
          signal_type: canary
          pipeline: primary-staging
          environment: staging
          team: observability
        annotations:
          summary: "Staging alerting pipeline canary"
          description: "Latest heartbeat at Unix timestamp {{ $value }}; confirm receipt at test receiver."
          runbook_url: "https://runbooks.example/alert-pipeline-canary"
```

Metric names, labels, and rule groups must match your actual exporter. This expression only checks whether the heartbeat is fresh at query time. If the series disappears completely, the comparison returns no series; add a separate rule for missing series or inventory checks. You may use `absent()` for an expected series, but verify behavior when target discovery changes.

For the receiver to receive periodic receipts while the alert stays firing, configure a dedicated test route with a suitable `repeat_interval`, such as 1 minute in the lab. Verify group timing semantics for your running Alertmanager version. Never modify production route repeat intervals just to run a practice lab.

## 8. Configuring Route and Test Receiver

Create a route matching only `pipeline="primary-staging"` or an equivalent canary label. This route uses the same Alertmanager/notifier and routing logic under test, while targeting an observable test receiver endpoint. Keep `group_by` stable so the canary alert does not spawn a new group every cycle.

Verify:

- Does the alert match the intended test route or fall through to the default receiver?
- Do `group_wait`, `group_interval`, and `repeat_interval` allow receipts to arrive within the deadline?
- Do inhibitions or silences accidentally suppress the canary?
- Does the receiver distinguish `firing` from `resolved`?
- Does the receiver persist `received_at`, state, and message ID before returning success?
- Are rate limits and TTLs enforced on receipts so stale receipts are not reused?

Do not create broad silences to reduce noise during the lab. If you need to keep the canary out of operational channels, route it to a dedicated test receiver rather than silencing the alerting pipeline.

## 9. Setting Up the Independent Watchdog

The watchdog runs on a platform outside the primary path, such as a scheduled worker in a separate account/region or an independent synthetic monitoring service. It inspects:

1. `source_last_seen`: latest timestamp the watchdog received a heartbeat directly from the canary source over an independent path.
2. `receipt_last_seen`: latest timestamp the test receiver recorded a `firing` notification from the primary path.
3. `watchdog_last_run`: timestamp of the watchdog's most recent check.
4. `out_of_band_delivery`: delivery outcome of watchdog alerts sent to the secondary destination.

Sample policy:

| Condition | Conclusion | Action |
|---|---|---|
| Source heartbeat fresh, receipt fresh | Primary path healthy | Do not emit failure alert |
| Source heartbeat fresh, receipt overdue | Primary path likely lost | Page via out-of-band channel |
| Source heartbeat overdue | Canary source/independent path failed | Notify monitoring owner; test status inconclusive |
| Watchdog fails to run or cannot send | Independent verification broken | Use secondary watchdog or scheduled manual check |
| Receipt fresh but direct probe fails | Primary still carries canary, part of delivery path may be broken | Investigate scoped to probe and endpoint |

The watchdog must rely on receipt timestamps recorded by the receiver, not sender-reported timestamps as proof of delivery. Restrict write access to receipts and authenticate sources so another system cannot spoof heartbeats.

## 10. Setting Deadlines and Detection Thresholds

Choose canary cadence, repeat interval, and timeouts based on detection goals. Lab example:

| Parameter | Illustrative value | Meaning |
|---|---:|---|
| Canary exporter interval | 30 seconds | Emits fresh heartbeat |
| Prometheus scrape interval | 15 seconds | Collects heartbeat |
| Alert evaluation interval | 30 seconds | Evaluates freshness |
| Alertmanager repeat interval | 1 minute | Re-sends receipt while canary fires |
| Watchdog poll interval | 15 seconds | Checks source and receipt |
| Receipt timeout | 150 seconds | Marks receipt overdue |
| Out-of-band escalation | Within 30 seconds after timeout | Signals likely delivery loss |

Numbers are staging examples. Real deadlines must account for scrape/evaluation delay, `group_wait`, `repeat_interval`, provider latency, and jitter. Never set a timeout shorter than a valid delivery cycle, or the watchdog will false-alarm. For a 3-minute detection goal, you might start with a receipt timeout of 2–3 cycles and measure actual p95/p99 before finalizing.

## 11. Baseline: Verifying Healthy Path Before Fault Injection

Run the canary for at least 5–10 minutes with no fault injection. Record:

- Number of source heartbeats emitted and observed by the watchdog.
- Number of successful alert evaluations.
- Alert firing timestamps and receiver receipt timestamps.
- Latency from emit to receipt: p50, p95, and max.
- Retry counts, duplicate notifications, and provider errors.
- Watchdog poll duration and out-of-band channel health.
- Number of `resolved` receipts and how they were classified.

Baseline passes only if receipts arrive steadily, latency meets deadlines, no abnormal duplicates occur, and the watchdog stays quiet. If the primary path is unstable under normal conditions, do not proceed to fault injection.

## 12. Test A — Collector or Scrape Loss

**Objective:** verify the watchdog detects that the canary source still emits heartbeats while primary collection fails to forward data to the evaluator.

**Execute in staging:**

1. Record baseline source heartbeats and receipts.
2. Within the test namespace, pause scraping of the canary target or apply a network rule scoped strictly to the test endpoint.
3. Never stop production Prometheus or shared collectors.
4. Observe metric freshness, rule state, and receipt age.
5. Confirm the watchdog emits an out-of-band alert when the receipt exceeds timeout.
6. Restore scraping and confirm fresh receipts resume and the watchdog resolves per policy.

**Expected:** source heartbeat stays fresh; Prometheus stops receiving new samples; the canary alert may resolve or stop updating; firing receipts stop; watchdog reports primary path loss. If source heartbeat also disappears, the test does not prove collector failure.

## 13. Test B — Query/Evaluation Failure

**Objective:** verify cases where telemetry is collected, yet rules fail to evaluate or the evaluator malfunctions.

**Execute in staging:**

1. Confirm source heartbeat and TSDB metrics continue updating.
2. Use a dedicated test rule group; simulate a query timeout or temporarily disable only the test rule group.
3. Do not edit rule groups containing production alerts.
4. Monitor evaluation errors, last evaluation timestamps, and receipt age.
5. Confirm the watchdog alerts when no receipt arrives by deadline.
6. Remove fault injection, reload valid rules, and verify consecutive evaluation cycles.

**Expected:** source and TSDB stay healthy, yet the canary alert produces no new receipts. Test E's direct delivery probe should still pass, isolating the fault to query/evaluation or routing upstream of the notifier.

## 14. Test C — Route or Notification Policy Loss

**Objective:** verify an alert fires yet fails to reach the test receiver due to route mismatch, silence, or inhibition.

**Execute in staging:**

1. Confirm alert state is firing with a fresh evaluation timestamp.
2. Alter the test route matcher so the canary no longer matches, or create a tightly scoped silence matching the exact fingerprint with a short TTL.
3. Record route matches, silence/inhibition state, and change timestamp.
4. Confirm receipts stop arriving and the watchdog fires an external alert.
5. Restore matchers/policies, delete the test silence, and verify receipts resume.

**Expected:** queries and evaluator work normally; the firing alert exists, yet no receipt reaches the receiver. Never create silences without expiration or matchers broad enough to affect production alerts.

## 15. Test D — Notifier/Provider/Destination Loss

**Objective:** verify delivery path loss after routing has selected a receiver.

**Execute in staging:**

1. Keep rules, evaluator, and test route intact.
2. Point the test receiver to a sandbox blackhole endpoint or apply a fault proxy scoped solely to the test destination.
3. Simulate one failure mode at a time: timeout, HTTP 5xx, or HTTP 429 rate limit.
4. Monitor notification attempts, queue depth, retries, response codes, and receipt age.
5. Confirm the watchdog sends an out-of-band alert via an independent provider/channel.
6. Restore the endpoint, inspect queue drain, and verify dedup prevents a flood of duplicate pages.

**Expected:** alert state and routing remain intact; notifier logs attempt/failure evidence; receiver writes no receipts; watchdog reports delivery path loss. HTTP 2xx only proves contract-level provider/endpoint acceptance, never replacing receipts or human ACK.

## 16. Test E — Direct Delivery Probe for Isolation

Build a separate synthetic sender that pushes a test notification to the same notifier/contact point and test receiver, bypassing metric collection and rule evaluation. Include `probe_type=direct-delivery` in the test payload without introducing high-cardinality metric labels.

Interpret combined results:

| End-to-end canary | Direct delivery probe | Initial diagnosis |
|---|---|---|
| Pass | Pass | Both primary path and delivery leg are healthy |
| Fail | Pass | Suspect collection, storage, query, evaluator, or routing |
| Fail | Fail | Suspect notifier, provider, receiver, or shared dependency; inspect logs/metrics |
| Pass | Fail | Direct probe may be misconfigured or a specific delivery branch failed; do not conclude full pipeline outage |

Direct probes must target test contact points and enforce rate limits. They only isolate legs; never send directly to real phone numbers or emails without authorization.

## 17. Test F — Breaking Watchdog Channel to Verify Independence

This is a separate test executed only if a secondary watchdog channel or manual monitor exists.

1. Confirm the primary watchdog receives both source heartbeats and receipts.
2. In the sandbox, make the primary watchdog's test endpoint unreachable.
3. Confirm the secondary watchdog or manual monitoring workflow detects the missing watchdog heartbeat.
4. Verify this alert traverses a different failure domain from the primary path.
5. Restore the endpoint and confirm the primary watchdog resumes operating.

Without a secondary watchdog, do not intentionally break the sole watchdog. Log this as a single point of failure and create a follow-up to design independent watchdog monitoring.

## 18. Result Table to Record per Test Run

| Field | Value to record |
|---|---|
| `test_id` | Unique identifier for the run |
| `fault_injected_at` | Fault injection timestamp in UTC |
| `fault_domain` | Collector, storage, evaluator, router, notifier, provider, or receiver |
| `source_last_seen` | Latest source heartbeat seen by watchdog |
| `last_evaluation_at` | Most recent evaluation timestamp |
| `alert_state` | Normal, Pending, Firing, Resolved, Error, or No Data |
| `last_receipt_at` | Latest `firing` receipt at receiver |
| `watchdog_fired_at` | Timestamp when watchdog detected missing receipt |
| `out_of_band_received_at` | Timestamp when external channel received alert |
| `restored_at` | Primary path restoration timestamp |
| `first_receipt_after_restore` | First receipt after recovery |
| `duplicate_count` | Count of duplicate notifications/receipts |
| `result` | PASS, FAIL, or INCONCLUSIVE |

Never use the fault generator's local clock as `received_at`. Read timestamps from the watchdog/receiver and record clock sources for reliable latency calculations.

## 19. PASS/FAIL Criteria

**PASS** when all conditions relevant to the test hold:

- Healthy canary produces receipts within the published deadline.
- Watchdog distinguishes live source heartbeats from missing receipts.
- When the primary path breaks, watchdog alerts over the out-of-band channel within target thresholds.
- Watchdog alert identifies pipeline, last receipt time, source heartbeat, and suspected failure domain.
- Direct delivery probe and end-to-end canary yield enough data to isolate the leg.
- After recovery, receipts resume and the watchdog resolves properly without infinite loops.
- No production receivers or real users are affected outside scope.

**FAIL** if receipts vanish without watchdog alerting; watchdog shares the tested delivery path; source heartbeat loss is misdiagnosed as notifier failure; watchdog false-alarms while healthy; or external alerts fail to reach the secondary destination.

**INCONCLUSIVE** if canary source, clocks, watchdog, or independent channel are too unhealthy to verify the primary fault. Never record INCONCLUSIVE as PASS.

## 20. Measuring Detection and Recovery Times

Minimum metrics:

\[
\text{Receipt latency} = t_{receipt} - t_{canary\_emit}
\]

\[
\text{Loss detection time} = t_{watchdog\_fired} - t_{last\_valid\_receipt}
\]

\[
\text{Recovery time} = t_{first\_receipt\_after\_restore} - t_{restore}
\]

Measure p50/p95/max receipt latency at baseline, receipt-loss detection time, out-of-band delivery time, and recovery time. Compare against defined operational targets. A fast-detecting watchdog that fails to deliver external alerts does not meet requirements.

## 21. Recovery and Lab Closure

After each fault injection:

1. Remove modified network rules, proxy faults, silences, or test routes.
2. Re-enable scrape targets, rule groups, and receiver endpoints.
3. Confirm query/evaluation succeeds across consecutive cycles.
4. Confirm the canary alert fires, routes to the test receiver, and stores fresh receipts.
5. Verify queues/retries/DLQs drained or are handled per policy; avoid replaying old messages that cause duplicate pages.
6. Confirm the watchdog cleared its alert and stale receipts are not treated as fresh.
7. Revoke temporary test credentials or tokens if used.
8. Purge test data/receiver logs per retention policy and retain required evidence.
9. Restore baseline configuration and record reviewer sign-off.

Do not close the lab simply because an endpoint returns 200. Confirm fresh receipts from the end-to-end canary and verify the watchdog channel remains independent and functional.

## 22. Runbook for Watchdog Missing Receipt Alerts

When receiving `AlertPipelineCanaryReceiptMissing`:

1. Inspect `pipeline_id`, `source_last_seen`, `last_receipt_at`, and `watchdog_fired_at`.
2. If source heartbeat is stale, inspect the canary emitter and independent heartbeat path first.
3. If source is fresh, inspect scrape/ingest freshness.
4. Check query/evaluation state, last evaluation, and error/no-data signals.
5. If the alert is firing, inspect route matching, group timing, inhibition, and silences.
6. Check notifier attempts, queues, retries, credentials, DNS/TLS, and provider responses.
7. Check receiver logs and durable receipt store.
8. Run a direct delivery probe to determine whether the delivery leg works.
9. Maintain out-of-band alerting until fresh valid receipts resume.
10. Post-recovery, verify new receipts, ACKs, duplicates, and root cause; record the incident timeline.

Never auto-close a watchdog alert after a single late receipt. Verify stability across the required number of consecutive cycles.

## 23. Practice Result Report

```text
Lab ID / executor / observer:
Environment / pipeline_id:
Diagram of primary path and watchdog:
Shared failure domains eliminated:
Canary interval / scrape interval / evaluation interval:
Repeat interval / receipt timeout / escalation deadline:
Out-of-band channel and secondary owner:
Baseline duration / receipt latency p50-p95-max:
Test case / fault domain:
Fault injected at / restored at:
Source heartbeat last seen:
Last valid receipt:
Watchdog fired at:
Out-of-band received at:
First receipt after restore:
Direct delivery probe result:
Duplicate/retry/queue observations:
PASS / FAIL / INCONCLUSIVE:
Evidence links / logs / timestamps:
Unexpected impact / stop condition:
Follow-up owner / due date:
Reviewer / sign-off:
```

## 24. Post-Lab Self-Assessment

1. If the canary source still emits heartbeats while receipts stop arriving, which failure domains should be checked first?
2. Why is a heartbeat generated by the evaluator itself not independent enough to detect evaluator failure?
3. What does HTTP 2xx from a provider prove, and what does it not prove?
4. How do you distinguish a downed canary source from a downed primary delivery path?
5. Why must `resolved` receipts never refresh the `firing` delivery heartbeat?
6. A passing direct delivery probe paired with a failing end-to-end canary points to faults in which group of components?
7. Which dependencies could cause both the primary and out-of-band channels to fail together?
8. Which conditions require recording INCONCLUSIVE instead of PASS?

**Expected outcome:** learners demonstrate that the primary delivery path can be verified end-to-end, missing receipts are caught by an independent watchdog, and delivery-loss alerts arrive on an alternate channel within deadline. An independent signal is valuable only when its source, observation path, receipt store, and error-reporting channel do not share dependencies with the components under test.
