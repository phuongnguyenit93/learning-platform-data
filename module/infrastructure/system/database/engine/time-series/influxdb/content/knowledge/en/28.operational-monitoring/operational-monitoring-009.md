# Defining SLIs, SLOs, and Impact-Based Alerting

> **Chapter:** Operational Monitoring. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson guides you through designing Service Level Indicators (SLIs), Service Level Objectives (SLOs), error budgets, and user-impact-based alerts when using InfluxDB as the monitoring data platform. The focus is on selecting the right signals, computing accurate ratios, detecting error-budget burn rates, and routing alerts to the right on-call responder.

A system at 95% CPU does not necessarily cause user errors; a system at 20% CPU can still return widespread 500 errors. SLIs and SLOs help operations teams measure what users actually experience, set verifiable targets, and decide when to page an on-call engineer. InfluxDB stores and processes time series to compute these indicators; how checks, rules, and notifications are configured depends on the running InfluxDB generation.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish SLI, SLO, SLA, and error budget.
2. Select appropriate SLIs for availability, latency, throughput, freshness, and correctness.
3. Define the denominator, numerator, time window, and exclusions for each SLI.
4. Calculate SLOs, error budgets, and burn rates using numeric examples.
5. Distinguish user-symptom alerts from infrastructure-cause alerts.
6. Tier alerts by blast radius, budget burn rate, and required action.
7. Design metrics/tags/fields in InfluxDB to calculate SLIs accurately.
8. Use threshold checks, deadman checks, Flux `monitor.check()`, and notification rules in InfluxDB 2.x.
9. Use Kapacitor/TICKscript for alerting in InfluxDB 1.x environments.
10. Use the Processing Engine, threshold/deadman plugins, and notifier plugin in InfluxDB 3 Core/Enterprise.
11. Combat alert fatigue with grouping, deduplication, state-change notifications, cooldowns, and runbooks.
12. Test alerts, monitor the alerting pipeline itself, and organize drills.

## 2. SLIs, SLOs, SLAs, and Error Budgets

### 2.1. SLI — Service Level Indicator

An SLI is a quantitative metric expressing an aspect of service quality that users care about. An SLI must have a clear definition, measurable data, and consistent math.

| Dimension | Example SLI | Expression |
| --- | --- | --- |
| Availability | Proportion of valid requests served successfully | Successful eligible requests / total eligible requests |
| Latency | Proportion of requests completing below a time threshold | Requests under 300 ms / eligible requests |
| Throughput | Proportion of valid load processed at expected rate | Processed events / expected events, or requests/s |
| Freshness | Proportion of data arriving within a lateness limit | Events arriving within 60 seconds / expected events |
| Correctness | Proportion of results matching business criteria | Correct results / checked results |
| Durability | Proportion of acknowledged writes still readable later | Verified retained records / acknowledged records |

Good SLIs track user experience. CPU, RAM, disk IOPS, queue depth, and connection counts are valuable diagnostic signals, but they are typically cause/infrastructure indicators rather than SLIs on their own.

### 2.2. SLO — Service Level Objective

An SLO is a target for an SLI over a defined time window.

Examples:
- 99.9% of eligible checkout API requests succeed over a rolling 30-day window.
- 99% of eligible requests complete in under 300 ms over a rolling 7-day window.
- 99.5% of telemetry events reach the data store within 60 seconds each month.

A complete SLO specifies:
1. Service and endpoint/workload scope.
2. SLI and numerator/denominator formulas.
3. Target, e.g., 99.9%.
4. Evaluation window, e.g., rolling 30 days or calendar month.
5. Measurement source and how missing data is handled.
6. Exclusions, such as internal health probes or client-aborted requests before reaching the service.
7. Owner and actions triggered when the budget is exhausted.

Avoid vague goals like "the API must be fast" or "the database must be stable."

### 2.3. SLA — Service Level Agreement

An SLA is a service commitment between provider and customer, typically accompanied by contractual terms, scope, measurement rules, and remedies if missed. An SLO is an internal or published operational objective; an SLI is the measurement used to evaluate that objective. Do not assume every SLO is a contractual commitment.

### 2.4. Error Budget

The error budget is the permissible margin of failure within an SLO window:

\[
ErrorBudget = 1 - SLO
\]

For a 99.9% availability SLO:

\[
ErrorBudget = 1 - 0.999 = 0.001 = 0.1\%
\]

If the SLO is request-based with 10,000,000 eligible requests in the period, permitted failing requests are roughly:

\[
10{,}000{,}000 \times 0.001 = 10{,}000
\]

If the SLO is time-based availability over 30 days, a 0.1% budget equals:

\[
30 \times 24 \times 60 \times 0.001 = 43.2\text{ minutes}
\]

The two methods have different denominators. Never convert 10,000 failed requests into 43.2 minutes of downtime without proving equivalent workloads and measurement rules.

Error budgets govern release risk tolerance. When ample budget remains, teams can proceed with planned changes within process guardrails; when the budget is exhausted or burning too fast, prioritize reliability remediation and consider pausing risky changes.

## 3. Selecting SLIs Aligned with User Behavior

### 3.1. Request-Based Availability

Definition:

\[
AvailabilitySLI =
\frac{SuccessfulEligibleRequests}
{TotalEligibleRequests}
\]

A request is considered successful when, for example:
- The service returns a valid result per the API contract.
- It does not return server-side errors classified as service failures.
- It completes within the time limit if latency is part of the success definition.

Explicitly decide which HTTP codes count as success. For instance, 2xx is success; 5xx is failure; 4xx may reflect client input errors and is often excluded from the denominator, though certain 4xx errors caused by service-side auth/config bugs degrade user experience. Definitions must follow the API contract—never cherry-pick status codes just to make an SLI look better.

### 3.2. Latency as Proportion of Requests Meeting a Threshold

Do not rely on mean latency alone. Averages can conceal a subset of very slow requests.

Example SLO: 99% of eligible requests finish in under 300 ms:

\[
LatencySLI =
\frac{RequestsWithLatency < 300ms}
{EligibleRequests}
\]

Histogram buckets can compute the fraction of requests below a threshold. If storing only p95/p99, understand the percentile algorithm and its accuracy; never average per-host p99s to estimate fleet-wide p99.

### 3.3. Freshness for Pipelines and Telemetry

With sensor data, a pipeline may keep writing steadily while data is stale due to backlogs. A freshness SLI might be:

\[
FreshnessSLI =
\frac{EventsArrivingWithin60s}
{ExpectedEvents}
\]

Measure elapsed time from event/source timestamp until data is queryable. Do not measure only when InfluxDB receives the write if business requirements care about data age from the originating device.

### 3.4. Correctness and Durability

For critical data, successful write requests are not enough. You can measure the fraction of confirmed writes that read back accurately, or the fraction of reconciliation checks passing without discrepancy.

Do not run heavy read-back checks across all production data solely to compute an SLI. Use sampling, canary records, or bounded-cost batch reconciliations.

### 3.5. Separating Workloads and Denominators

If interactive APIs and bulk ingestion have different expectations, maintain separate SLOs. A 20-minute batch job should not skew the latency SLI of an interactive API. Similarly, internal health-check requests should not dominate public availability SLIs if users do not depend on them.

## 4. Modeling SLI Data in InfluxDB

### 4.1. Emitting Pre-Defined Metrics into Line Protocol

Applications or telemetry pipelines should emit consistently structured metrics. For example, writing one aggregated point per minute for checkout:

~~~text
http_sli,service=checkout,route=/orders,region=ap-southeast-1 good_requests=998i,total_requests=1000i,availability_ratio=0.998 1735689600000000000
~~~

Meaning:
- Measurement `http_sli`.
- Tags `service`, `route`, `region` for grouping/routing.
- Fields `good_requests`, `total_requests` as window counts.
- Field `availability_ratio` as the computed ratio for that window.
- Timestamp as the measurement bucket time.

When windows carry unequal traffic, compute ratios from summed numerators divided by summed denominators. Never take an unweighted average of per-minute ratios when request counts vary across minutes.

Latency SLI example:

~~~text
http_latency_sli,service=checkout,route=/orders le_300ms=992i,eligible_requests=1000i,latency_good_ratio=0.992 1735689600000000000
~~~

Freshness example:

~~~text
telemetry_freshness,source=plant-01 seconds_since_last_event=12.4,events_within_60s=98i,expected_events=100i 1735689600000000000
~~~

### 4.2. Choosing Tags and Fields

Appropriate tags:
- `service`, `environment`, `region`, `route_template`, `team`, `status_class`.
- Bounded label sets genuinely used for filtering, grouping, or alert routing.

Appropriate fields:
- Counters, ratios, latencies, durations, error counts, queue lags.
- Continuously varying measurements.

Never put `request_id`, `trace_id`, email addresses, or full URLs with dynamic IDs into tags. Those values cause rapid series cardinality growth. For routes, use route templates such as `/orders/{id}` rather than `/orders/849202`.

### 4.3. Do Not Mix Cumulative Counters with Deltas

If an application emits cumulative counters since process startup, restarts can reset counters. Handle resets properly before calculating rates. A simple approach is emitting per-interval delta counts; another is using counter semantics with appropriate derivative/rate functions.

Never sum cumulative counter values across multiple timestamps as if each point were new requests; doing so double-counts traffic.

### 4.4. Attaching Service Ownership

Every SLI metric should carry stable identifiers for service, environment, and workload. Add a `team` or `owner` tag governed by a bounded catalog. Notification rules can use tags to route to the owning team; runbooks should map to the same service ID.

## 5. Calculating SLOs and Burn Rates

### 5.1. Example: 99.9% Availability over 30 Days

Suppose a rolling 30-day window sees 10,000,000 eligible requests, of which 9,985,000 succeed:

\[
AvailabilitySLI = 9{,}985{,}000 / 10{,}000{,}000 = 99.85\%
\]

A 99.9% SLO permits at most 0.1% errors, or 10,000 failed requests out of 10,000,000. There were actually 15,000 errors, exceeding the budget by 5,000 requests. The error budget is exhausted.

### 5.2. Burn Rate

Burn rate measures how many times faster than the sustainable rate the error budget is being consumed:

\[
BurnRate =
\frac{ObservedErrorRatio}
{AllowedErrorRatio}
\]

With a 99.9% SLO, the allowed error ratio is 0.001. If the observed error ratio is 1%:

\[
BurnRate = 0.01 / 0.001 = 10
\]

A burn rate of 1 means that if the error rate persists for the entire window, the budget runs out right at the end of the period. A burn rate of 10 consumes the budget 10 times faster than allowed.

### 5.3. Budget Consumption by Window

Share of budget consumed in a window:

\[
BudgetConsumed =
BurnRate \times
\frac{WindowDuration}{SLOPeriod}
\]

For example, on a 30-day SLO with a burn rate of 14.4 over one hour:

\[
14.4 \times (1/720) = 0.02 = 2\%
\]

In just one hour, the service consumed 2% of its 30-day error budget.

### 5.4. Multi-Window, Multi-Burn-Rate

A common approach triggers a page only when both a long window and a short window exceed thresholds. The long window confirms significant budget burn; the short window confirms the incident is still active.

Starting point for a 99.9% / 30-day SLO:

| Action Level | Long Window | Short Window | Burn Rate | Approx. Budget Consumed |
| --- | --- | --- | ---: | ---: |
| Page | 1 hour | 5 minutes | 14.4x | 2% |
| Page | 6 hours | 30 minutes | 6x | 5% |
| Ticket | 3 days | 6 hours | 1x | 10% |

These are reference starting points, not universal thresholds for all services. Adjust for traffic volume, criticality, on-call rotation, noise levels, and time to mitigate.

### 5.5. Separating Availability and Latency Budgets

If a request returns 200 after 8 seconds, availability may pass while user experience suffers. Track a latency SLI separately, or define a "good request" to require both status and latency.

If combining both into one availability SLI, document the exact rule: `good = response_success AND latency < threshold`. Never arbitrarily add two error ratios together because a single request can be both failed and slow.

## 6. Designing Impact-Based Alerting

### 6.1. Symptom Alerts vs. Cause Alerts

Symptom alerts indicate users are currently impacted:
- Availability SLI dropping.
- Latency SLI missing target.
- Rapid error budget burn.
- Freshness exceeding limits.
- Rising rejected or unreadable data ratios.

Cause alerts help localize issues:
- CPU/RAM/disk saturation.
- Queue lag, exhausted connection pools.
- Slow WAL/compaction.
- Database write/query errors.
- Rising Telegraf buffers or dropped metrics.

Prioritize paging on symptoms and user impact. Infrastructure causes usually generate tickets or supporting alerts; page directly on a cause only when clear evidence shows it is about to cause or is actively causing severe impact.

### 6.2. Severity Matrix

| Level | Typical Conditions | Channel and Action |
| --- | --- | --- |
| SEV1 / Critical | Core service unusable, broad customer impact, very high burn rate, or critical data loss | Page on-call immediately; incident commander/runbook |
| SEV2 / High | Critical flow or region significantly degraded, budget draining fast | Page owning team; investigate within shift |
| SEV3 / Warning | SLI approaching threshold, slow budget burn, limited impact | Ticket or team channel; handle per internal SLA |
| Info | Abnormal trend without impact yet or maintenance notice | Dashboard, logs, or periodic report |

Severity labels should map cleanly to your organization's real incident process. Do not page simply because a CPU metric crosses 90% for a few seconds while users see normal service and no imminent risk exists.

### 6.3. Framing Conditions Around Impact

A good alert answers:
- Which service/workload is impacted?
- Which users or tenants are impacted?
- Is the scope one host, one region, or global?
- Which SLI is breaching?
- What are the burn rate and remaining budget?
- Should this page, ticket, or merely log?

Alerts should include service, environment, region, severity, owner, and a runbook link. Avoid generic alerts reading "threshold exceeded."

### 6.4. Hysteresis and Flapping Prevention

A single sample crossing a threshold does not automatically justify opening an incident. You can:
- Aggregate over appropriate windows.
- Require multiple consecutive breaches.
- Use a recovery threshold distinct from the trigger threshold (hysteresis).
- Notify only on state changes.
- Add cooldowns for repeating alerts.
- Maintain a single active alert per service/region/condition instead of firing one alert per host when the impact is shared.

Do not apply long wait timers mechanically. A brief outage can burn substantial error budget; multi-window burn rates reflect impact better than fixed duration counters.

## 7. Alerting Layers Required for InfluxDB-Backed Services

### 7.1. Service SLIs

Monitor:
- Availability request success ratio.
- Latency good-request ratio or p95/p99.
- Ingest freshness and missing events.
- Correctness/reconciliation where data is critical.
- SLO burn rates across multiple windows.

### 7.2. InfluxDB Server

Monitor:
- `/health` and actual query/write functionality.
- Write request success/rejection rates.
- Query errors/timeouts and latency.
- Disk free, WAL/cache, compaction, and storage I/O.
- Memory/RSS, CPU, restarts/OOMs.
- Series/table growth and metadata queries.
- Backup/restore verification.

In InfluxDB 1.x, self-monitoring data can come from `_internal`, `SHOW STATS`, `SHOW DIAGNOSTICS`, and `/metrics`. InfluxDB 1.x creates `_internal` automatically when system monitoring is enabled; its default retention is 7 days. Never rely solely on `_internal` to monitor the very server writing that data.

### 7.3. Telegraf and the Ingest Pipeline

Monitor:
- Agent heartbeats and time since last metric.
- Buffer usage, dropped metrics, retries, and flush duration.
- Input/output error rates.
- Expected event counts vs. actual event counts.
- Lag between source timestamp and queryable timestamp.

A deadman alert for disconnected agents must account for hosts in maintenance or sensors operating on intermittent schedules.

### 7.4. Watcher of Watchers

Alerting pipelines can break too. Maintain independent monitoring for:
- Whether checks/tasks/triggers run on schedule.
- Whether notification endpoints deliver successfully.
- Whether alert history updates cleanly.
- Whether tokens/webhooks expired or were revoked.
- Whether alert receivers respond and acknowledge.

Never depend solely on InfluxDB to alert you when InfluxDB itself goes down. Use external process health checks, synthetic probes, or an independent monitoring system to detect simultaneous server and alert-pipeline outages.

## 8. InfluxDB 2.x: Checks, Notification Rules, and Endpoints

### 8.1. Alert Processing Flow

In InfluxDB OSS 2.x, the monitoring/alerting flow consists of three components:

1. **Check:** queries data and assigns status `crit`, `warn`, `info`, or `ok`.
2. **Notification rule:** reads statuses, filters by status/tags, and decides when to dispatch.
3. **Notification endpoint:** connects to Slack, PagerDuty, or an HTTP webhook.

Checks write results into the `statuses` measurement in the `_monitoring` system bucket; notifications are logged into the `notifications` measurement in `_monitoring`. This pipeline is separate from dashboard threshold charts. https://docs.influxdata.com/influxdb/v2/monitor-alert/

### 8.2. Threshold Checks and Deadman Checks

- **Threshold check:** evaluates whether values are above/below/inside/outside thresholds.
- **Deadman check:** sets status when a series or group stops reporting for a specified period.

Thresholds fit disk usage, SLI ratios, queue lag, or error rates. Deadman checks fit heartbeats, sensors, and pipelines expecting continuous data.

### 8.3. Creating a Threshold Check in the UI

1. Open **Alerts > Alerts**.
2. Click **Create** and select **Threshold Check**.
3. Choose the bucket, measurement, field, and tag set to monitor.
4. Optionally select an aggregate function and interval.
5. Click **Submit** to preview results.
6. Under Configure Check, set Schedule Every, Offset, tags, and status message.
7. Configure CRIT, WARN, INFO, and OK thresholds.
8. Save the check.

Offset delays execution to wait for late-arriving data; offset must be shorter than the check interval. Add custom tags so notification rules can filter by service, team, environment, or region.

### 8.4. Creating Notification Endpoints and Rules

Create an endpoint:
1. Open **Alerts > Alerts > Notification Endpoints**.
2. Choose HTTP, Slack, or PagerDuty.
3. Enter the URL/webhook, credentials, or integration key per endpoint type.
4. Save and verify endpoint history.

Create a notification rule:
1. Open **Notification Rules**.
2. Click **Create**.
3. Provide a name and description.
4. Set Schedule Every and Offset.
5. Select statuses, e.g., `crit`, and tag filters such as `service=checkout`.
6. Choose the endpoint.
7. Create the rule and verify notification history.

Rules evaluate statuses written by checks; checks and notification rules are separate configurations. If a check records `crit` but no matching rule exists or the endpoint fails, responders will not be notified.

### 8.5. Flux Custom Checks with `monitor.check()`

When custom conditions or pre-check SLI normalization are needed, create a Flux task using `monitor.check()`.

Example assuming a precomputed `service_sli` metric with field `availability_ratio`:

~~~flux
import "influxdata/influxdb/monitor"

from(bucket: "service_metrics")
    |> range(start: -5m)
    |> filter(fn: (r) =>
        r._measurement == "service_sli" and
        r._field == "availability_ratio" and
        r.service == "checkout"
    )
    |> last()
    |> monitor.check(
        crit: (r) => r._value < 0.99,
        warn: (r) => r._value < 0.999,
        ok: (r) => r._value >= 0.999,
        messageFn: (r) =>
            "checkout availability ratio is " + string(v: r._value),
        data: {
            _check_id: "checkout-availability",
            _check_name: "Checkout availability SLI",
            _type: "threshold",
            tags: {service: "checkout"},
        },
    )
~~~

These thresholds are illustrative. The SLI is computed earlier in the pipeline; `monitor.check()` assigns `_level` and `_message`, then writes statuses into `_monitoring`. A separate notification rule selects the statuses and endpoint. For real SLOs, evaluate burn rates over defined windows rather than reducing an entire SLO to a single `last()` value.

### 8.6. Watch Out for Missing Data

If a query returns zero rows, a threshold check may emit no new status; never assume "no data" means OK. Create a dedicated deadman check to catch missing metrics. For workloads with time-of-day traffic schedules, adjust deadman durations to real emission patterns.

## 9. InfluxDB 1.x: Kapacitor and the TICK Stack

### 9.1. Role of Each Component

In the TICK stack:
- Telegraf: collects and forwards metrics.
- InfluxDB: stores and queries time-series data.
- Chronograf: dashboards and admin/exploration UI.
- Kapacitor: stream/batch processing, condition detection, and alert dispatch.

InfluxDB 1.x OSS provides self-monitoring via `_internal`, while alert logic is typically implemented with Kapacitor/TICKscript. Do not take InfluxDB 2.x Checks/Notification Rules UI workflows and expect them to apply verbatim to InfluxDB 1.x.

### 9.2. TICKscript Threshold Alert

Illustrative example for `http_sli`:

~~~text
var data = stream
    |from()
        .measurement('http_sli')
        .where(lambda: "service" == 'checkout')
    |window()
        .period(1m)
        .every(1m)

data
    |alert()
        .warn(lambda: "availability_ratio" < 0.999)
        .crit(lambda: "availability_ratio" < 0.99)
        .stateChangesOnly()
        .message('Checkout availability SLI is below target')
        .slack()
~~~

The TICKscript above is an illustrative threshold template. Configure the Slack handler in `kapacitor.conf` or substitute an appropriate handler. `stateChangesOnly()` restricts notifications to state transitions, including recovery, preventing repetitive alerts every interval throughout an incident.

For SLO burn rates, compute the relevant windows and conditions in batch/query tasks before feeding states to an alert node rather than comparing a single point against a long-term target.

### 9.3. Deadman in Kapacitor

Deadman detects when throughput drops below a threshold within an interval. Example:

~~~text
var data = stream
    |from()
        .measurement('telegraf')
    |where(lambda: "host" == 'sensor-gateway-01')

data
    |deadman(100.0, 10s)
    |slack()
~~~

This example assumes the gateway normally emits at least 100 points every 10 seconds. Choose thresholds from each workload's baseline; never apply the same point threshold across all sensors or hosts. If idle/maintenance hours exist, add schedule conditions or filters to prevent false deadman alerts.

### 9.4. Alert Handlers and State Changes

Kapacitor supports event handlers such as Slack, email, PagerDuty, and HTTP depending on config/version. Handler files can be organized by topic for centralized routing. Use `changed()` or `stateChangesOnly()` to dispatch only on state transitions; test recovery notifications so responders know when an incident ends.

## 10. InfluxDB 3 Core/Enterprise: Processing Engine and Plugins

### 10.1. Model Differs from InfluxDB 2.x

InfluxDB 3 Core/Enterprise includes the Processing Engine and a Python plugin system. Alerting can be built with triggers and plugins; do not assume an identical Checks/Notification Rules/`_monitoring` pipeline from InfluxDB 2.x exists.

Two core example plugins:
- **Threshold Deadman Checks:** evaluates thresholds and missing data, supporting scheduled triggers and data-write triggers.
- **Notifier:** receives notification requests and sends to Slack, Discord, HTTP webhooks, SMS, or WhatsApp via Twilio.

### 10.2. Deployment Prerequisites

The Processing Engine must be enabled when starting InfluxDB 3 Core, e.g., with `--plugin-dir`. The threshold/deadman plugin requires Python packages per plugin docs, including `influxdata-plugin-utils` and `requests`; the notifier requires `httpx`, plus `twilio` for SMS/WhatsApp.

Startup example:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --plugin-dir ~/.plugins
~~~

Plugin paths, package installation, and object-store settings depend on deployment. Check your running Core/Enterprise version and corresponding plugin docs.

### 10.3. Scheduled Threshold/Deadman Trigger

Example trigger running every 10 minutes, checking the `cpu` measurement, averaging `temp` over a window, while also detecting missing data:

~~~bash
influxdb3 create trigger \
  --database mydb \
  --path "gh:influxdata/threshold_deadman_checks/threshold_deadman_checks_plugin.py" \
  --trigger-spec "every:10m" \
  --trigger-arguments "measurement=cpu,senders=slack,field_aggregation_values=temp:avg@>=30-ERROR,window=10min,trigger_count=3,deadman_check=true,slack_webhook_url=$SLACK_WEBHOOK_URL" \
  threshold_scheduler

influxdb3 enable trigger --database mydb threshold_scheduler
~~~

`trigger_count=3` requires consecutive breaches per plugin logic before alerting. For deadman checks, counts reflect scheduled runs without data. Align `window`, `interval`, schedule, and `trigger_count` with ingest cadence; checks running faster than sensor emission rates will trigger false positives.

### 10.4. Data-Write Trigger

If fields must be evaluated immediately on write, the plugin supports an `all_tables` trigger:

~~~bash
influxdb3 create trigger \
  --database mydb \
  --path "gh:influxdata/threshold_deadman_checks/threshold_deadman_checks_plugin.py" \
  --trigger-spec "all_tables" \
  --trigger-arguments "measurement=cpu,field_conditions=temp>30-WARN:status==ok-INFO,senders=slack,trigger_count=2,slack_webhook_url=$SLACK_WEBHOOK_URL" \
  threshold_datawrite

influxdb3 enable trigger --database mydb threshold_datawrite
~~~

Data-write triggers fit near-real-time thresholds. For rolling-window SLOs, aggregate/compute burn rates over time; a single row crossing a threshold does not substitute for error budget math.

### 10.5. Notifier Plugin

Notifier is a separate HTTP trigger. Example registering the endpoint:

~~~bash
influxdb3 create trigger \
  --database mydb \
  --path "gh:influxdata/notifier/notifier_plugin.py" \
  --trigger-spec "request:notify" \
  notification_trigger

influxdb3 enable trigger --database mydb notification_trigger
~~~

Once enabled, the plugin exposes `/api/v3/engine/notify` on the processing engine port. Example Slack dispatch:

~~~bash
curl -X POST http://localhost:8181/api/v3/engine/notify \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "notification_text": "[SEV1] Checkout availability SLO is burning rapidly",
    "senders_config": {
      "slack": {
        "slack_webhook_url": "'"$SLACK_WEBHOOK_URL"'"
      }
    }
  }'
~~~

Keep tokens and webhooks in secret stores/environment variables; never write credentials into TICKscripts, committed config files, or logs. The notifier retries with exponential backoff, yet you should still monitor logs and confirm endpoints receive messages.

### 10.6. Trigger Logs and Operations

Inspect Processing Engine logs in the database's system table per current schema/version, e.g.:

~~~sql
SELECT *
FROM system.processing_engine_logs
WHERE trigger_name = 'threshold_scheduler'
ORDER BY event_time DESC
LIMIT 50;
~~~

If column names differ in your release, inspect the system table schema via query before building dashboards or log alerts. Never assume enabling a trigger guarantees operation; verify that it actually executes, reads data, and sends notifications successfully.

## 11. Routing, Grouping, and Reducing Alert Fatigue

### 11.1. One Incident, One Contextual Alert

If 200 hosts fail due to one database endpoint, firing 200 separate pages overwhelms responders and hides the shared cause. Group alerts by:
- Service and environment.
- Region/cluster.
- SLI or symptom.
- Incident/correlation key.
- Owner/team.

Include the list of affected hosts/tenants inside the payload or drill-down dashboard, while paging once for a representative incident when remediation is shared.

### 11.2. Deduplication and Suppression

- Use a stable fingerprint by service/condition/region.
- Deduplicate overlapping alerts within a window.
- Suppress dependent alerts when a higher-level alert is already active.
- Avoid re-notifying on every evaluation when state has not changed.
- Emit recovery events once conditions return to normal.
- Configure cooldowns while still re-notifying if an issue recurs after sufficient quiet time.

Do not suppress independent alerts with different impacts merely because they coincide with a large incident.

### 11.3. Page or Ticket?

Page when:
- Users are experiencing significant impact.
- Burn rate indicates the budget will exhaust rapidly.
- Urgent action is available for the on-call engineer.

Ticket when:
- Budget burn is slow yet persistent.
- A capacity risk needs attention during business hours.
- Infrastructure metrics are abnormal without degrading SLIs yet.

Dashboard/info when:
- Metrics fluctuate within acceptable bounds.
- A maintenance event is scheduled.
- No human action is needed yet.

### 11.4. Required Alert Contents

A good alert includes:
- Service name, environment, region, and severity.
- Affected SLI/SLO.
- Current value, target, and evaluation window.
- Burn rate and consumed/remaining budget if available.
- Start time and latest update time.
- Dashboard and runbook links.
- Owner and first diagnostic step.

## 12. Runbooks and Impact-Based Response

### 12.1. SEV1

1. Confirm synthetic checks and SLIs corroborate an outage.
2. Determine blast radius: entire service, region, tenant, or single route.
3. Check most recent deployments/config changes.
4. Check dependencies and database health.
5. Roll back, fail over, disable a feature, or shed load per runbook.
6. Update incident channels and customer status per policy.
7. After recovery, verify SLIs and error budgets stabilize.

### 12.2. SEV2

1. Isolate the specific workload/region.
2. Inspect latency, error rates, and traffic volume.
3. Compare hosts/zones and dependencies.
4. Adjust capacity or traffic routing per procedure.
5. Open follow-up tickets if the root cause cannot be resolved immediately.

### 12.3. SEV3

1. Track daily SLI/budget trends.
2. Check cardinality, disk growth, queue lag, or agent buffers.
3. Plan capacity/schema/config changes.
4. Monitor after rollout and close the ticket once metrics stabilize.

### 12.4. Post-Incident

- Record time to detect, acknowledge, mitigate, and recover.
- Reconcile actual error budget consumed.
- Identify missing, duplicate, or overly noisy alerts.
- Add tests reproducing the symptom.
- Update runbooks, owners, and dashboards.
- Modify SLIs/SLOs only through formal review; never lower targets to mask a recent incident.

## 13. Practice Lab: Checkout API Availability SLO

### 13.1. Requirements

The checkout API has:
- 10,000,000 eligible requests in a rolling 30-day window.
- 99.9% availability SLO.
- Latency SLI: 99% of requests under 300 ms.
- Page on fast error budget burn; ticket on slow, sustained burn.
- Telegraf/application writes per-minute aggregated metrics into the `service_metrics` bucket.

### 13.2. Standardizing Metrics

The application emits points every minute:

~~~text
http_sli,service=checkout,route=/orders,region=ap-southeast-1 good_requests=998i,total_requests=1000i,availability_ratio=0.998 1735689600000000000
http_latency_sli,service=checkout,route=/orders le_300ms=992i,eligible_requests=1000i,latency_good_ratio=0.992 1735689600000000000
~~~

Checks:
- `good_requests` never exceeds `total_requests`.
- `availability_ratio = good_requests / total_requests`.
- `le_300ms` never exceeds `eligible_requests`.
- Metrics carry aligned bucket timestamps without duplicate delta writes.
- `service`, `route`, and `region` are bounded-cardinality tags.

### 13.3. Computing the Budget

Availability budget:
- Allowed error ratio: 0.001.
- Out of 10 million requests, 10,000 failed requests are permitted.
- If 15,000 errors occur, the budget is exceeded by 5,000 requests.

If the current error ratio is 1%:
- Burn rate = 0.01 / 0.001 = 10x.
- Over 6 hours, theoretical budget consumption = 10 × 6/720 = 8.33%.

### 13.4. Creating Alerts in InfluxDB 2.x

1. Create a threshold/custom check on `availability_ratio`.
2. Create a second check for `latency_good_ratio`.
3. Create a deadman check for `http_sli` if the API should emit metrics continuously.
4. Create Slack/PagerDuty/HTTP notification endpoints.
5. Create a `crit` notification rule filtered by `service=checkout`.
6. Create a `warn` rule routed to tickets or a team channel.
7. Use a custom task to compute rolling burn rates across `1h`, `5m`, `6h`, `30m`, `3d`, and `6h` pairs.
8. Page only when both long and short windows breach their burn thresholds.
9. Verify status/notification history.

### 13.5. Scenario Testing

- Normal: 99.99% availability, no pages.
- Minor degradation: 99.85% availability briefly, triggers warning per policy.
- Major degradation: 1.44% error ratio sustained across `1h` and `5m` windows, satisfying 14.4x burn for a 99.9% SLO; pages.
- Missing metrics: deadman check fires pipeline/telemetry alert.
- Recovery: SLI returns within threshold, alert transitions back to OK, and recovery notification fires.

Do not use these sample values as production thresholds if a service has low traffic or different request patterns. At very low request volume, a single error causes wide ratio swings; enforce minimum sample counts or pair with synthetic probes.

### 13.6. Acceptance Criteria

- [ ] SLIs specify numerator, denominator, units, and exclusions.
- [ ] SLOs specify clear targets and evaluation windows.
- [ ] Error budgets calculated accurately.
- [ ] Burn rate computed as observed error ratio divided by allowed error ratio.
- [ ] Alerts enforce both long and short windows when using multi-window logic.
- [ ] Pages/tickets route to the right owner.
- [ ] Alerts include runbook and dashboard links.
- [ ] Deadman checks separately detect missing telemetry.
- [ ] Tested threshold breaches, recovery, no-data, and endpoint failures.
- [ ] Independent watcher monitors the alerting pipeline.

## 14. Common Issues and Fixes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| High CPU without user impact | Alerting on cause rather than SLI | Use CPU as diagnostics; page only on symptom/budget impact |
| Availability SLI stays 100% during API errors | Wrong denominator or status classification | Fix request denominator and status mapping |
| SLI spikes wildly at low traffic | Sample size too small | Minimum request count, rolling windows, or synthetic probes |
| Average latency looks good while users complain | Tail latency hidden | Use histogram/good-request ratio or appropriate percentiles |
| No alert when Telegraf stops sending | Missing deadman check | Add dedicated heartbeat/missing-data alert |
| Notification rule fails to dispatch | No matching status, wrong tag filter, or broken endpoint | Inspect status history, rule schedule, and endpoint history |
| Alert fires every minute | Missing deduplication or state-change notifications | Group by fingerprint, use state-change/cooldown |
| Single outage triggers hundreds of pages | Missing grouping by service/region/incident | Group alerts and keep host details in payload |
| Alerts arrive too late | Long check interval/offset or wrong query range | Measure end-to-end detection latency; align cadence with ingest |
| False deadman when sensors idle | Emission schedule or maintenance ignored | Schedule maintenance windows, filter, and tune duration to cadence |
| Wrong burn rate | Averaging ratios instead of summing good/total | Sum numerators and denominators before dividing |
| No alert when InfluxDB stops | Alert pipeline depends on the same InfluxDB | Use an independent watcher/synthetic probe |
| InfluxDB 3 trigger does not run | Processing Engine/plugin/dependencies not enabled | Check `plugin-dir`, packages, trigger enabled state, and processing logs |
| InfluxDB 3 notification fails | Notifier not enabled or wrong secret/webhook | Check request endpoint, token, sender config, and logs |

## 15. Production Rollout Checklist for SLO Alerting

- [ ] SLIs measure user behavior, not just infrastructure metrics.
- [ ] SLOs agreed upon with product/service owners.
- [ ] Eligible requests and exclusions clearly defined.
- [ ] Ratios computed from summed numerators/denominators.
- [ ] Latency/freshness/correctness SLIs included if needed by business.
- [ ] Rolling windows and error budgets published.
- [ ] Burn-rate alerts configured for both fast and slow burn.
- [ ] Severity reflects user impact and budget burn speed.
- [ ] Pages sent only when on-call intervention is required.
- [ ] Tickets created for persistent issues not needing wake-up pages.
- [ ] Alerts grouped/deduplicated with recovery notifications.
- [ ] Endpoints/tokens/webhooks secured and tested.
- [ ] Runbooks, owners, dashboards, and incident links included.
- [ ] Deadman alerts detect missing telemetry.
- [ ] Independent watcher monitors InfluxDB and the notification pipeline.
- [ ] Drills run for alert firing, endpoint failure, and service outages.
- [ ] SLOs/budgets reviewed periodically and after incidents.

## 16. Self-Check Exercises

### Exercise 1 — Distinguishing SLI/SLO

Is "99.9% of eligible requests succeed over a rolling 30-day window" an SLI or an SLO?

**Answer:** That is an SLO; the SLI is the measured ratio of successful requests from actual data.

### Exercise 2 — Error Budget

What is the error budget for a 99.9% SLO?

**Answer:** 0.1% errors within the SLO window.

### Exercise 3 — Request Budget

There are 2,000,000 eligible requests in a period with a 99.9% SLO. How many failing requests are permitted?

**Answer:** 2,000,000 × 0.001 = 2,000 requests.

### Exercise 4 — Burn Rate

With a 99.9% SLO and an observed error ratio of 0.5%, what is the burn rate?

**Answer:** 0.005 / 0.001 = 5x.

### Exercise 5 — Weighted Ratio Calculation

Bucket A has 10 requests at 100% good; Bucket B has 1,000 requests at 99% good. Why not average 100% and 99%?

**Answer:** The two buckets have different denominators. You must sum good requests and sum total requests before dividing to obtain a properly weighted ratio.

### Exercise 6 — Threshold vs. Deadman

How does a threshold check differ from a deadman check?

**Answer:** Threshold checks evaluate values crossing or matching thresholds; deadman checks detect when a series/group stops reporting data for a defined duration.

### Exercise 7 — InfluxDB 2.x Pipeline

What are the three main components of InfluxDB 2.x's alerting pipeline?

**Answer:** Checks, notification rules, and notification endpoints.

### Exercise 8 — InfluxDB 1.x

Which TICK stack component typically executes alerting logic for InfluxDB 1.x?

**Answer:** Kapacitor, via TICKscripts/AlertNodes and event handlers.

### Exercise 9 — InfluxDB 3 Core

Which component must be enabled for InfluxDB 3's threshold/deadman plugin?

**Answer:** The Processing Engine along with required plugin runtime/dependencies.

### Exercise 10 — Page or Ticket

A low burn rate persists over time without requiring action within minutes. Should this trigger a page or a ticket?

**Answer:** Typically a ticket per policy; pages are reserved for ongoing impact needing urgent responder action.

### Exercise 11 — CPU Alert

CPU is at 95% while availability, latency, and freshness all meet SLOs. Should it automatically page?

**Answer:** Not necessarily. Track CPU as a cause/capacity signal; page when user impact or clear imminent risk exists per policy.

### Exercise 12 — Watcher of Watchers

Why monitor the alerting pipeline from outside InfluxDB?

**Answer:** If InfluxDB or the notification pipeline goes down, that same system may fail to send alerts. An independent watcher is required.

## 17. Key Takeaways

- An SLI measures quality; an SLO sets a target on that SLI over a defined window; an SLA is a customer commitment.
- Error budget equals `1 - SLO`; burn rate equals observed error ratio divided by allowed error ratio.
- Compute availability/latency over eligible requests with explicit denominators.
- Sum numerators and denominators before dividing; never average unweighted ratios.
- Alerts should prioritize symptoms and error-budget burn; CPU/RAM are diagnostic signals.
- Multi-window, multi-burn-rate rules detect issues quickly while quieting down once an incident ends.
- InfluxDB 2.x uses checks, notification rules, and endpoints; statuses are stored in `_monitoring`.
- InfluxDB 1.x typically uses Kapacitor/TICKscript for alerting.
- InfluxDB 3 Core/Enterprise use Processing Engine triggers/plugins; threshold/deadman and notifier are separate plugins.
- Deadman checks catch missing telemetry; threshold checks evaluate values.
- Grouping, deduplication, state-change handling, recovery, runbooks, and independent watchers are essential operational components.

## Official References

1. [InfluxDB OSS v2 — Monitor data and send alerts](https://docs.influxdata.com/influxdb/v2/monitor-alert/)
2. [InfluxDB OSS v2 — Create checks: threshold, deadman, schedule, and status](https://docs.influxdata.com/influxdb/v2/monitor-alert/checks/create/)
3. [InfluxDB OSS v2 — Create notification rules](https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-rules/create/)
4. [InfluxDB OSS v2 — Notification endpoints](https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-endpoints/)
5. [Flux — monitor.check(): custom status and _monitoring](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/check/)
6. [Flux — monitor.deadman(): detect groups that stop reporting](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/monitor/deadman/)
7. [InfluxDB 1 OSS — Monitor InfluxDB and the TICK stack](https://docs.influxdata.com/influxdb/v1/administration/monitor/)
8. [Kapacitor — AlertNode, stateChangesOnly and deadman](https://docs.influxdata.com/kapacitor/v1/nodes/alert_node/)
9. [Kapacitor — Slack event handler](https://docs.influxdata.com/kapacitor/v1/reference/event_handlers/slack/)
10. [InfluxDB 3 Core — Threshold Deadman Checks plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/threshold-deadman-checks/)
11. [InfluxDB 3 Core — Notifier plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/notifier/)
12. [InfluxDB 3 Core — Processing Engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/)
13. [Google SRE Workbook — Alerting on SLOs and multi-window burn rates](https://sre.google/workbook/alerting-on-slos/)
14. [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/)

*The UI/check steps and Flux `monitor.check()` examples in this lesson apply to InfluxDB OSS 2.x/Cloud TSM per their respective docs. InfluxDB 1.x uses the Kapacitor/TICK stack; InfluxDB 3 Core/Enterprise use Processing Engine plugins/triggers with different configuration. Burn-rate windows are reference values from the Google SRE Workbook and must be tuned to each service's traffic, SLO period, and on-call policy. This lesson has not yet undergone the STEP 6 NEW specialist Content QA review.*
