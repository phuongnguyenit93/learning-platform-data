# Detecting Missing Probe Signals Using an Independent System

In the **Alert Pipeline Reliability** chapter of `DEVOPS_ALERTING_STRATEGY`, this lesson explains how to detect when a monitoring system stops emitting or delivering probe signals. A dashboard free of red alerts does not guarantee a healthy service: Prometheus may have stopped scraping, the rule evaluator may be stalled, Alertmanager may not be dispatching notifications, or the receiving channel itself may be broken. If every component relies on a single monitoring path, an outage along that path can erase the very signal meant to report its own failure.

Detecting this scenario requires a mechanism independent of the components under observation. That mechanism tracks heartbeats/dead-man signals, runs synthetic probes from an external failure domain, verifies destination receipts, and alerts whenever expected signals fail to arrive on time. This lesson focuses on designing genuine independence, setting missing-signal thresholds, avoiding false positives, and testing the full path.

## Learning Objectives

After completing this lesson, operators will be able to:

- Distinguish a service with no errors from a monitoring pipeline that stopped sending data.
- Model a probe signal's path from emitter to final recipient.
- Design heartbeats, dead-man switches, and synthetic transactions with an independent monitor.
- Detect missing, late, stale, or mid-pipeline-dropped data.
- Separate failure domains so the watchdog does not share hosts, networks, accounts, or providers with the monitored pipeline.
- Choose cadences, grace periods, timeouts, and SLOs matching allowable latency.
- Write alerts for no-data, stale heartbeats, probe failures, and notification delivery failures.
- Test source failures, pipeline failures, provider failures, and failures of the watchdog itself.

## 1. Why Independent Monitoring Matters

### No Alerts Does Not Mean No Incidents

Consider a typical alerting path:

```mermaid
flowchart LR
    A[Probe or heartbeat] --> B[Collector / scrape]
    B --> C[Metric store]
    C --> D[Rule evaluator]
    D --> E[Alertmanager]
    E --> F[Notification gateway]
    F --> G[Provider]
    G --> H[Responder device / inbox]
```

Each hop can fail independently:

- Probe fails to run or cannot reach its target.
- Collector stops scraping, loses network connectivity, or fails to write samples.
- Metric store runs out of capacity, rejects writes, or cannot serve queries.
- Rule evaluator stops or fails to evaluate rules on schedule.
- Alertmanager misses alerts, has broken routing, or drops notifications.
- Notification gateway errors out, stalls its queue, or has expired credentials.
- Provider throttles requests, rejects calls, or fails to forward messages.
- Receiving device goes offline, app logs out, or on-call responder never sees the notice.

If a "collector down" alert is generated and routed through that same collector, the alert disappears along with the collector. This is a monitoring blind spot. An independent system must observe the absence of signals that the primary pipeline cannot self-report.

### Three Questions to Answer

1. **What signal is expected?** For example, a heartbeat every minute, a synthetic transaction every five minutes, or a post-deploy test notification.
2. **Who confirms how far the signal traveled?** An external system checking heartbeats, an independent endpoint logging delivery, or a test device confirming receipt.
3. **When the signal disappears, which path carries the alert?** The watchdog must alert over a separate channel in a sufficiently independent failure domain so it survives primary pipeline outages.

## 2. Distinguishing Check Types

| Check Type | What It Checks | Best At Detecting | Limitations |
|---|---|---|---|
| Component health check | Whether a process, endpoint, or dependency responds | Stopped service/collector/exporter | Does not prove the end-to-end alert path works |
| Scrape/ingestion check | Whether metrics are collected and stored on time | Scrape loss, ingestion lag, no data | Does not prove rules or notifications executed |
| Rule evaluation check | Whether rules evaluate and produce expected states | Stalled evaluator, broken or slow rules | Does not prove notifications reach responders |
| Dead-man heartbeat | Whether periodic signals reach an independent monitor | Silent pipeline or missing heartbeat | Only covers hops traversed by the heartbeat |
| Synthetic notification | Whether a test notice passes through providers to a controlled target | Routing, gateway, provider, and delivery faults | Must avoid paging on-call; may not represent every alert class |
| End-to-end acknowledgement | Whether a test recipient or target system confirms receipt/ack | Device, app, inbox, or acknowledgement failures | Requires test endpoints/devices and reliable ACK workflows |

Never substitute a health endpoint for an end-to-end probe. For instance, `HTTP 200` from the Alertmanager API proves only that the API answered; it does not prove notifications went out, providers forwarded them, or responders received them.

## 3. Designing Independent Failure Domains

### Independence Means Not Failing Together

A watchdog co-located on the same VM as Alertmanager—sharing cluster DNS, network egress, cloud account, and notification provider—can go down alongside the pipeline, offering only false comfort.

Evaluate independence across these dimensions:

- **Compute:** run the watchdog in a different host, cluster, region, or platform.
- **Network:** maintain separate egress and DNS, or at least a distinct vantage point.
- **Identity:** use dedicated, least-privilege credentials with independent rotation.
- **Storage/state:** persist last-heartbeat timestamps and probe state outside the monitored metric store.
- **Provider/channel:** route watchdog alerts through a different provider or channel than the pipeline under test.
- **Administration:** isolate admin permissions, cloud accounts, and deployment paths from any single point of failure.

You do not always have to move every component onto an entirely separate cloud. The objective is identifying which failure modes you need to detect and avoiding shared dependencies that wipe out both pipeline and watchdog simultaneously. For critical paging paths, maintain at least one alert path independent across provider, credentials, and destination.

### Reference Architecture

```mermaid
flowchart TB
    subgraph Main[Primary Alert Pipeline]
        P[Probes / alert rules] --> AM[Alertmanager]
        AM --> NG[Notification gateway]
        NG --> PV[Primary provider]
        PV --> DEST[Notification destination]
    end
    P -->|Scheduled heartbeat| EXT[External watchdog]
    NG -->|Delivery receipt / test event| EXT
    DEST -->|Test acknowledgement| EXT
    EXT -->|Watchdog alert| ALT[Independent provider or channel]
    ALT --> ONCALL[On-call team / monitor]
```

The external watchdog must track signals with explicit deadlines against expected schedules. The `Watchdog alert` path must keep working when the primary provider fails. If both paths still share an account, network, or receiving app at the end, document that as residual risk.

## 4. Heartbeats and Dead-Man Switches

### Heartbeat as an Expected Periodic Signal

A heartbeat is a periodic event or sample emitted by a probe runner, synthetic job, or component confirming completion of a check cycle. Heartbeats should carry enough metadata to identify source, environment, region, and timestamp, for example:

```text
alert_pipeline_heartbeat_timestamp_seconds{
  pipeline="production-alerts",
  environment="production",
  region="ap-southeast-1",
  stage="notification-delivered"
} 1796126400
```

Metric and label names above are examples. Recording the latest success timestamp lets you measure staleness directly. If using a counter instead, distinguish a stalled counter (no events) from a counter reset during process restarts.

### Dead-Man Switch Operates on Absence

A dead-man switch fires when expected periodic signals fail to arrive before a deadline. In Prometheus, `absent_over_time` detects vanished time series:

```promql
absent_over_time(
  alert_pipeline_heartbeat_timestamp_seconds{
    pipeline="production-alerts",
    environment="production"
  }[5m]
)
```

Example rule:

```yaml
groups:
  - name: alert-pipeline-watchdog
    rules:
      - alert: AlertPipelineHeartbeatMissing
        expr: |
          absent_over_time(
            alert_pipeline_heartbeat_timestamp_seconds{
              pipeline="production-alerts",
              environment="production"
            }[5m]
          )
        for: 1m
        labels:
          severity: page
          team: sre-platform
          check_type: deadman
        annotations:
          summary: "Alert pipeline heartbeat missing"
          description: "Independent watchdog observed no heartbeat within the expected window."
          runbook_url: "https://runbooks.example.invalid/alert-pipeline/heartbeat-missing"
```

This is a Prometheus example; adapt windows, labels, and syntax to your version and architecture. This rule is only effective if evaluated by an independent system and routed out-of-band. Placing it inside the very evaluator being monitored prevents it from detecting a stopped evaluator.

### Detecting Stale Heartbeats

When a metric stores the latest success timestamp, alert once signal age exceeds threshold:

```promql
time() - max by (pipeline, region) (
  alert_pipeline_heartbeat_timestamp_seconds{
    environment="production"
  }
) > 180
```

This detects heartbeats older than 180 seconds. Pair it with a separate missing-series check because `time() - max(...)` yields nothing once samples vanish completely. Do not let a `region` or `pipeline` label disappear silently; compare against an expected-target inventory list or an independently maintained expected-target metric.

### DeadMansSwitch Alerts and External Confirmation

A common pattern defines an always-firing alert—often named `Watchdog` or `DeadMansSwitch`—sent periodically to an external endpoint. That endpoint logs the latest arrival time and fires its own alert if the deadline expires.

Example:

```yaml
groups:
  - name: watchdog
    rules:
      - alert: DeadMansSwitch
        expr: vector(1)
        labels:
          severity: none
          team: sre-platform
          check_type: heartbeat
        annotations:
          summary: "Alert pipeline liveness signal"
```

`vector(1)` keeps the alert permanently firing while the rule evaluates. Alertmanager must dispatch heartbeats per `repeat_interval` or defined cadence to the external watchdog. If the evaluator, Alertmanager, gateway, or delivery path stalls, the watchdog misses its deadline.

Keeping the rule firing is not enough by itself. Verify routes so the heartbeat alert is never accidentally silenced/inhibited or deduplicated into a non-repeating notice, and verify the external endpoint has clear receipt policies. The external watchdog must alert via an independent channel when heartbeats run late.

## 5. Synthetic Probes Across the Full Alert Path

While heartbeats confirm cadence on a path, synthetic probes execute an intentional transaction across multiple hops and validate expected outcomes.

A synthetic transaction can:

1. Have an independent coordinator mint a test event with a unique ID.
2. Send the event through the same notification gateway and provider used by production alerts, targeting a test destination.
3. Have the destination record a receipt with event ID, arrival time, and status.
4. Have the watchdog reconcile the created event against the receipt within deadline.
5. Where human-reception verification is required, confirm acknowledgement on a test device or inbox separately.

Do not stop at HTTP 2xx from the provider. An `accepted` response may only mean the provider queued the request. Distinguish these states:

| State | Meaning |
|---|---|
| `created` | Synthetic event was generated |
| `submitted` | Gateway sent the request to the provider |
| `accepted` | Provider confirmed request intake |
| `delivered` | Provider or target endpoint confirmed delivery |
| `acknowledged` | Test device or test recipient confirmed receipt/ack |
| `failed` | A stage reported an explicit error |
| `timed_out` | No confirmation arrived before deadline |

Use only states the provider genuinely exposes. Without delivery receipts, state explicitly that the SLI measures `accepted` or deploy a receiving test endpoint to measure actual delivery.

### Keeping Synthetic Tests Safe

- Mark alert names, tenants, recipients, and content clearly as TEST.
- Route to test channels or devices to avoid paging regular on-call schedules.
- Keep production-equivalent technical hops in the path: gateway, provider, credentials, and templates.
- Never include sensitive data or real customer records.
- Rate-limit probes, attach idempotency keys, and clean up test events after completion.
- If testing a live production route is required, use an announced window, designated recipients, and clear abort procedures.

## 6. Choosing Cadence, Timeouts, and Grace Periods

Suppose a heartbeat runs every minute. Do not alert on a 1-second delay because schedulers, scrape intervals, network jitter, and ingestion fluctuate. Budget time explicitly:

```text
heartbeat_interval = 60s
expected_delivery_delay = 20s
network_and_ingestion_tolerance = 30s
alert_grace = 60s
```

For example, set the stale threshold at 3 minutes rather than 60 seconds. These numbers are illustrative; derive real thresholds from observed latency distributions and maximum acceptable detection time.

Factor these variables into timeouts:

- Probe/heartbeat cadence.
- Scrape and evaluation intervals.
- p95/p99 ingest and notification delivery latency.
- Retry/backoff time across stages.
- Severity of losing alerts during that window.
- Time required for the watchdog to deliver an independent alert.

Too-short timeouts trigger false positives from minor pipeline jitter; too-long timeouts leave blind spots open too long. For urgent paging paths, thresholds are tighter than dashboard telemetry—yet still must accommodate real retry and delivery windows.

### Hysteresis and Recovery State

To prevent flapping, require multiple consecutive missed cycles before firing and several consecutive healthy heartbeats before marking recovered, without delaying resolution unduly once the pipeline stabilizes.

Record `last_seen`, `first_missing_at`, `last_failure_at`, and `recovered_at` on the watchdog. Upon resolution, update the same incident or emit a clear recovery notice so responders know the alert path is back.

## 7. Distinguishing No-Data, Zero, and Probe Errors

Missing samples do not equal zero. For example, `probe_success = 0` means the probe ran and failed; a vanished time series may mean the probe never ran, scraping broke, or the exporter stopped emitting.

| Case | Signal | Handling |
|---|---|---|
| Probe ran and target failed | `probe_success=0` or failed result | Alert on unresponsive target |
| Probe did not run | Missing heartbeat or stale `last_run` | Alert on probe scheduler/runner |
| Scrape target failed | `up=0` | Inspect collector, network, or exporter |
| Series vanished | `absent_over_time(...)` | Alert on no-data; check source and inventory |
| Valid zero metric | Sample exists with value `0` | Do not treat as missing |
| Delayed data | Old timestamps or growing ingest lag | Alert on freshness/ingestion lag |

Maintain at least two signals: probe results and probe-runner liveness. Watching only `probe_success` means a dead runner yields no samples to report target failures. Watching only runner heartbeats misses a running runner that fails to probe targets.

## 8. Monitoring Each Pipeline Stage

A good watchdog helps pinpoint where signals vanished. Emit heartbeats or synthetic events at meaningful boundaries:

| Stage | Evidence to Collect | Example Failures Caught |
|---|---|---|
| Probe execution | `probe_last_success_timestamp`, run count | Scheduler/runner stopped |
| Scrape/ingestion | `up`, scrape timestamp, ingest lag | Collector or remote write failed |
| Rule evaluation | Evaluation timestamp, rule group health | Evaluator stalled or rule errored |
| Alertmanager | Alert delivery attempt/notification metrics | Alerts missing or misrouted |
| Gateway | Queue age, submit result, retry count | Queue stalled, workers down |
| Provider | Accepted/rejected/delivered, quota status | 429, 5xx, expired credentials, provider outage |
| Destination | Receipt, synthetic inbox/device check | Device offline or endpoint unreachable |
| Acknowledgement | Ack timestamp or test response | Recipient/app failed to confirm |

Exact metric names depend on tooling. Use native metrics where available while mapping to a common taxonomy to compare across providers. Never assume every provider defines `delivered` identically or emits receipts.

### PromQL Query Examples

Probe success ratio:

```promql
sum(rate(synthetic_probe_runs_total{result="success"}[10m]))
/
clamp_min(sum(rate(synthetic_probe_runs_total[10m])), 1e-9)
```

Latest heartbeat age:

```promql
time() - max by (pipeline, region) (
  alert_pipeline_heartbeat_timestamp_seconds
)
```

Detect missing heartbeat samples over five minutes:

```promql
absent_over_time(alert_pipeline_heartbeat_timestamp_seconds[5m])
```

Age of oldest queued notification when the metric records enqueue timestamp:

```promql
time() - min(notification_queue_oldest_enqueue_timestamp_seconds)
```

Submission failure ratio by provider:

```promql
sum by (provider) (
  rate(notification_delivery_attempts_total{result="failed"}[5m])
)
/
clamp_min(
  sum by (provider) (rate(notification_delivery_attempts_total[5m])),
  1e-9
)
```

These queries are illustrative. Instrument metrics consistently, separate attempts from unique notifications, and ensure denominators include failures occurring before reaching the provider. Never put event IDs, recipients, or secrets into high-cardinality labels.

## 9. Designing Alerts for the Watchdog

### Minimum Alert Set

| Alert | Suggested Condition | Escalation Level |
|---|---|---|
| `ProbeRunnerHeartbeatMissing` | No heartbeat from runner across several cycles | Page runner owner if probe is critical |
| `SyntheticProbeFailed` | Probe ran yet endpoint/transaction failed | Per SLO and blast radius |
| `AlertPipelineHeartbeatStale` | Latest heartbeat exceeded age threshold | Page pipeline owner |
| `AlertPipelineNoData` | Expected series vanished | Page or ticket by pipeline criticality |
| `NotificationDeliveryTimedOut` | No receipt before deadline | Page if critical channel affected |
| `NotificationProviderRejected` | Reject/429/5xx rate above threshold | Route to notification/platform team |
| `WatchdogCheckFailed` | Watchdog itself cannot query sources or send alerts | Route via secondary watchdog or independent channel |

Do not page on every single probe blip if targets tolerate transient jitter without breaking SLOs. Combine multiple vantage points, duration windows, and failure rates. However, for heartbeats protecting critical alerting pipelines, sustained absence is an active incident because alerting coverage can no longer be verified.

### Keeping Watchdog Alerts Outside Standard Suppression

Watchdog alerts must never be silenced or inhibited by the same rules governing the monitored pipeline. If `AlertPipelineHeartbeatStale` gets inhibited by another pipeline alert, your blind-spot detector shuts off when needed most.

Assign dedicated routes, dedicated receivers, and stable labels such as `check_type=deadman`. Permit maintenance silences only with expirations, approvers, and alerts when silences near expiry or linger unexpectedly. Never group watchdog alerts so broadly that you lose visibility into which pipeline or region lost its heartbeat.

## 10. SLIs and SLOs for Probe Signal Reliability

Useful SLIs include:

- **Heartbeat freshness:** proportion of time the watchdog observes heartbeats within max age limits.
- **Synthetic success rate:** successful synthetic transactions divided by total valid transactions.
- **Notification delivery success:** test notifications confirmed delivered divided by valid submitted notifications.
- **Detection delay:** elapsed time from heartbeat/probe loss to watchdog detection.
- **Watchdog alert delivery:** proportion of watchdog alerts reaching the independent destination.
- **Probe coverage:** proportion of critical services/regions/channels covered by at least one active independent check.

Example SLO definitions:

```text
Over every 30-day window:
- 99.9% of production pipeline heartbeats arrive within the stale threshold.
- 99.5% of synthetic notification tests are confirmed delivered within 2 minutes.
- 99% of heartbeat loss events are detected within 3 minutes.
```

These figures illustrate how to structure targets. Tailor objectives to criticality, check cadence, provider capabilities, and acceptable blind-spot duration. Never define delivery SLOs on HTTP 2xx if that signal fails to confirm actual delivery.

## 11. Runbook When the Watchdog Reports Missing Signals

Upon receiving `AlertPipelineHeartbeatStale` or `NotificationDeliveryTimedOut`:

1. **Verify the alert came from the independent watchdog:** check timestamp, pipeline, region, heartbeat type, and external monitor status.
2. **Assess scope:** single region, single probe, single provider, or full pipeline? Cross-check other vantage points and independent channels.
3. **Inspect last heartbeat:** identify the last confirmed stage and exact time signals disappeared.
4. **Check the source:** is the runner up, job schedule delayed, credentials expired, or DNS/network broken?
5. **Check collector and rule evaluator:** are scrapes/ingestions fresh, rule groups evaluating, and config reloads clean?
6. **Check Alertmanager/gateway:** are alerts arriving, routing, submitting, and retrying? Are queue depth and oldest age climbing?
7. **Check the provider:** look for 429s, 5xxs, quotas, concurrency limits, credentials, and provider status. Compare against an independent provider/channel to isolate.
8. **Check the destination:** confirm receipts at the test inbox/device rather than stopping at provider acceptance.
9. **Mitigate:** fail over to tested backup channels, reroute, or switch providers per runbook; never disable the watchdog simply to turn dashboards green.
10. **Verify recovery:** emit a fresh synthetic transaction, confirm receipt/ack, verify heartbeats remain steady across multiple cycles, and close the incident with clear timestamps.

While primary pipeline health remains uncertain, treat alerting capability as degraded. Notify on-call teams over external channels and reconcile any alerts potentially missed during the blind window.

## 12. Testing Failure Modes and Recovery

Tests must confirm the watchdog detects faults, alerts traverse independent paths, and recovery is recorded cleanly.

| Test Case | Safe Simulation | Expected Outcome |
|---|---|---|
| Probe runner stops | Stop runner in staging | Watchdog reports missing heartbeat |
| Scrape blocked | Block test scrape target | No-data/`up=0` distinguished from probe failure |
| Rule evaluator stops | Stop staging evaluator | Dead-man heartbeat stops and watchdog alerts |
| Alertmanager stops sending | Block test route | Watchdog misses heartbeat/receipt deadline |
| Gateway queue stalls | Pause staging consumer | Queue age rises; delivery timeout detected |
| Provider returns 429 | Use test quota or mock provider | Retry/backoff behaves cleanly; watchdog catches missed deadline |
| Provider returns 5xx | Inject faults on mock endpoint | Failure rate rises; fallback verified |
| Destination unreachable | Stop test receiver | Submitted/accepted never mistaken for delivered |
| Primary watchdog stops | Stop test watchdog | Secondary watchdog or independent monitor detects outage |
| Clock skew | Inject synthetic timestamps in test | No false stale alerts from unhandled skew |
| Maintenance silence | Create short-TTL silence | Critical watchdog stays monitored or silence triggers alert |
| Recovery | Restore components | Heartbeats/receipts resume; alerts resolve cleanly |

Never break production by shutting down live Alertmanager instances or blocking live providers. Use staging, mock providers, canary recipients, or approved narrow fault injection with an observer and stop criteria.

### Measuring Detection Time

Record these timestamps:

- `t0`: when the heartbeat or synthetic event was due.
- `t1`: when the watchdog detected the missed deadline.
- `t2`: when the watchdog alert was sent.
- `t3`: when the independent channel confirmed delivery.
- `t4`: when the on-call responder acknowledged.
- `t5`: when the pipeline recovered and a synthetic test succeeded.

Compute detection delay (`t1 - t0`), external notification delay (`t3 - t1`), and acknowledgement delay (`t4 - t3`). Use synchronized UTC timestamps; if systems exhibit clock skew, record clock sources and estimated offsets.

## 13. Common Design Mistakes

- **Watchdog in the same failure domain:** one outage wipes out both pipeline and watchdog. Separate compute, network, identity, or providers according to risk.
- **Checking only health endpoints:** API answers yet notifications never reach humans. Use synthetic transactions and receipts.
- **Treating HTTP 2xx as delivered:** providers may only queue requests. Separate accepted, delivered, and acknowledged.
- **No expected heartbeat schedule:** nobody knows which signal should arrive when. Declare inventory, cadence, and deadlines.
- **Alerting only on probe failures:** a dead runner eliminates all samples. Monitor runner heartbeats and no-data independently.
- **Using `time() - metric` without missing-series checks:** empty results produce no alerts when series vanish. Pair stale checks with `absent_over_time` or inventory-driven expected targets.
- **Overly tight thresholds:** jitter and ingest delay create false positives. Size thresholds from latency distributions and grace periods.
- **Overly loose thresholds:** pipelines stay blind for too long. Set detection objectives by criticality.
- **Watchdog silenced/inhibited:** blind-spot detection gets suppressed. Use dedicated routes and strict maintenance TTLs.
- **Single watchdog alert channel:** provider outage silences the watchdog too. Use an independent alerting path.
- **Unverified recovery:** alerts resolve while queues stay stalled or destinations remain unreachable. Require a fresh passing synthetic test before closing incidents.
- **Unprotected test recipients:** synthetic alerts page live schedules or leak data. Use test recipients, TEST labels, and rate limits.

## 14. Production Readiness Checklist for Watchdogs

- [ ] Every critical pipeline defines an expected heartbeat/probe, cadence, and deadline.
- [ ] The watchdog sits outside the primary pipeline's critical failure domains.
- [ ] At least one watchdog alert path is independent across provider/receiver.
- [ ] Probe results, runner heartbeats, scrape freshness, and notification delivery are monitored separately.
- [ ] Both stale heartbeats and vanished series are detected.
- [ ] `accepted`, `delivered`, and `acknowledged` are distinguished with real evidence.
- [ ] Timeouts, grace periods, and retries reflect measured latencies.
- [ ] Standard grouping, inhibition, or silences cannot hide the watchdog.
- [ ] Synthetic tests use test recipients, unique IDs, and non-sensitive data.
- [ ] SLIs/SLOs cover freshness, delivery, detection delay, and coverage.
- [ ] Runbooks explain hop-by-hop isolation from probe to destination.
- [ ] Provider 429/5xx, queue backlog, no-data, watchdog failure, and recovery have been tested.
- [ ] Logs capture UTC timestamps, correlation IDs, and receipt/ack evidence.
- [ ] Periodic audits cover watchdogs, credentials, receivers, and test recipients.

A reliable alerting system must detect when it stops observing or sending signals itself. Heartbeats and dead-man switches expose silence; synthetic end-to-end probes confirm stages actively work; independent watchdogs ensure outage alerts still reach responders. Combining all three layers closes blind spots and makes end-to-end alerting reliability measurable.
