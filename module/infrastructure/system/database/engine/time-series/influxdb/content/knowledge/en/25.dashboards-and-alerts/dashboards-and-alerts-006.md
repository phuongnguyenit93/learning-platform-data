# Checks, Notification Rules, and Endpoints in InfluxDB 2.x

> **Chapter: Dashboards and Alerts.** This lesson belongs to the DATABASE_ENGINE_TIME_SERIES_INFLUXDB module, focusing on organizing and querying time-series data for metrics, sensors, and events. It covers the monitoring and alerting system of InfluxDB OSS 2.x through three independent components: checks evaluate data and produce statuses; notification rules filter statuses, tags, and schedules to decide when to send; notification endpoints store connection details to alert-receiving services. The goal is to build a testable, traceable, operable alerting pipeline without confusing metric status with sent notifications.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the flow `check → statuses → notification rule → endpoint → notifications` in InfluxDB 2.x.
2. Distinguish threshold checks, deadman checks, and custom checks built with Flux Tasks.
3. Choose appropriate buckets, measurements, fields, tag sets, aggregate functions, and evaluation intervals.
4. Understand the `crit`, `warn`, `info`, and `ok` status levels.
5. Read `_level`, `_message`, `_check_id`, and custom tags in status data.
6. Create notification rules based on status, tags, Schedule Every, and Offset.
7. Create HTTP, Slack Incoming Webhook, or PagerDuty endpoints.
8. Inspect status history and notification delivery history.
9. Use `monitor.check()`, `monitor.from()`, `monitor.logs()`, and state-change functions in Flux.
10. Design alert conditions to reduce false positives, repeated notifications, and missed alerts when data stops arriving.
11. Manage monitoring resources via HTTP API v2.
12. Distinguish InfluxDB 2.x mechanisms from InfluxDB 3.x alerting systems.

## 2. InfluxDB 2.x Monitoring and Alerting Architecture

In InfluxDB 2.x, a check and a notification are not the same object. A check produces statuses from time-series data. A notification rule reads those statuses and decides whether to send a notification. An endpoint describes where to send it and the required credentials.

```mermaid
flowchart TD
    A["Telegraf / application writes metrics"] --> B["Data bucket"]
    B --> C["Check: query + conditions"]
    C --> D["statuses in _monitoring"]
    D --> E["Notification rule: status + tags + schedule"]
    E --> F["Notification endpoint"]
    F --> G["HTTP / Slack / PagerDuty"]
    E --> H["notifications in _monitoring"]
    H --> I["Notification history"]
    D --> J["Check status history"]
```

The flow has five steps:

1. **Collection:** Telegraf or an application writes metrics to a bucket, e.g., measurement `disk` with field `used_percent` and tag `host`.
2. **Evaluation:** the check runs a query on schedule, applies thresholds or checks whether data has stopped appearing.
3. **Status storage:** InfluxDB writes results to the `statuses` measurement in the `_monitoring` system bucket.
4. **Notification selection:** the notification rule filters statuses by `_level` and tags, then evaluates on its own schedule.
5. **Delivery and logging:** the endpoint forwards notifications to external systems; InfluxDB stores notification events in the `notifications` measurement of `_monitoring`.

These two system measurements separate "what state is the condition currently in" from "what notifications were generated." A `crit` status can exist even if no matching notification rule exists or if the endpoint fails to deliver.

### 2.1. Roles of the Three Objects

| Object | Question It Answers | Key Contents |
|---|---|---|
| Check | Is current data anomalous? | Query, conditions, evaluation schedule, status, and message |
| Notification rule | Which statuses need sending, and when? | Status levels, tag filters, Schedule Every, Offset, and endpoint |
| Notification endpoint | Where to send and how to authenticate? | Destination type, URL/webhook, credentials, or routing key |

Example: a disk usage check emits `warn` or `crit` statuses per host. A rule selects only `crit` statuses with tags `environment=prod` and `team=platform`. A Slack endpoint sends alerts to the on-call channel. If the host returns to `ok`, the check continues writing `ok` statuses; the rule only sends when the rule's status condition matches.

### 2.2. Version Scope

This lesson uses **InfluxDB OSS 2.x and the Flux monitoring package** as its primary scope. The concepts of checks, notification rules, notification endpoints, the `_monitoring` system bucket, and `/api/v2` HTTP APIs belong to the InfluxDB 2.x model.

- Threshold and deadman checks are created in the Alerts UI.
- Custom checks can be implemented with Flux Tasks and `monitor.check()`.
- The Flux `monitor` package provides `monitor.check()`, `monitor.deadman()`, `monitor.from()`, `monitor.notify()`, `monitor.logs()`, `monitor.stateChanges()`, and `monitor.stateChangesOnly()`.
- InfluxDB 2.x API manages these objects via `/api/v2/checks`, `/api/v2/notificationRules`, and `/api/v2/notificationEndpoints`.

Do not apply InfluxDB 2.x UI configurations, Flux Tasks, and the `_monitoring` system bucket verbatim to InfluxDB 3.x. InfluxDB 3 has its own query architecture, tooling, and alerting models; when migrating generations, redesign alerting according to the target product's documentation.

## 3. What Is a Check?

A check is a query paired with condition settings. The query identifies the data to monitor; the check configuration assigns a status level to each matching data row.

A check typically includes:

- **Query:** bucket, measurement, field, and tag set to monitor.
- **Schedule:** execution frequency.
- **Offset:** delay before evaluation to wait for late-arriving data.
- **Conditions:** criteria for assigning `crit`, `warn`, `info`, or `ok`.
- **Status message:** text explaining why the row received that status.
- **Tags:** additional metadata to categorize checks and filter notification rules.

Results are written to the `statuses` measurement in the `_monitoring` system bucket. Common fields include:

| Field | Meaning |
|---|---|
| `_level` | Status level: `crit`, `warn`, `info`, or `ok` |
| `_message` | Status description message |
| `_check_id` | Check identifier |
| `_check_name` | Check name |
| `_type` | Check type: `threshold`, `deadman`, or `custom` |
| `_source_measurement` | Source measurement evaluated |
| `_time` | Timestamp of the status record |
| Custom tags | Team, environment, service, region, or owner |

A single check can produce multiple status rows, e.g., one row per host or per host/path pair. Thus, preserving group keys and tags in the query directly impacts alert granularity.

## 4. Four Status Levels

InfluxDB 2.x uses four standard levels:

| `_level` | Meaning | Typical Usage |
|---|---|---|
| `crit` | Critical situation | Requires immediate action or paging |
| `warn` | Signs of anomaly | Investigate soon |
| `info` | Informational notice | Monitor, no paging needed yet |
| `ok` | Normal condition | Records recovery or healthy state |

Do not treat `info`, `warn`, and `crit` merely as three threshold numbers. They are states that notification rules can filter independently. For example, a rule sends `crit` to PagerDuty, `warn` to the operations team's Slack, while `info` is only kept in history.

If conditions are not clearly defined, some values may fall into no predicate. When designing checks, cover the full value domain and define how gaps between thresholds are handled. In custom Flux, `monitor.check()` defaults the `ok` predicate to true if no `ok` function is passed; declare `ok` explicitly when logic requires it.

## 5. Threshold Check: Alerting When Values Cross Thresholds

Threshold checks fit scenarios where values can be compared against limits, such as:

- CPU usage or memory usage.
- Disk `used_percent`.
- Sensor temperature.
- Request latency.
- Error count over an interval.
- Active connection count.

In the UI, threshold checks can assign statuses when values are above, below, inside, or outside a threshold or range.

### 5.1. Selecting the Right Input Data

Example where Telegraf writes the `disk` measurement:

```text
disk,host=edge-01,path=/ used_percent=93.5
disk,host=edge-02,path=/ used_percent=76.2
```

In this schema:

- Measurement is `disk`.
- Field to evaluate is `used_percent`.
- Tag `host` identifies the host machine.
- Tag `path` identifies the filesystem or mount point.

When creating a check, select the bucket containing Telegraf data, measurement `disk`, field `used_percent`, and appropriate tag sets. If alerting only on the root filesystem, filter `path=/`; if monitoring all filesystems, keep `path` as a grouping dimension.

Do not filter out `host` or `path` tags if you need to know exactly which machine or filesystem crossed the threshold. Conversely, do not retain excessively high-cardinality tags if they do not help distinguish alert targets.

### 5.2. Aggregating Before Threshold Comparison

Metrics are often written multiple times within a check interval. Comparing each raw sample can let a brief spike trigger `crit` even when average usage is safe. Aggregating lets the check evaluate a representative value for the interval.

For example, choosing mean every 5 minutes:

- Check interval: 5 minutes.
- Aggregate interval: 5 minutes.
- Aggregate function: mean.
- Each host/path gets one representative value for the 5-minute window.

Choose the aggregate function by metric meaning:

| Metric | Suggested Aggregate | Rationale |
|---|---|---|
| CPU usage | `mean` or `max` | Mean reflects sustained load; max catches spikes |
| Disk `used_percent` | `last` or `max` | Capacity should not ignore high end-of-window usage |
| Temperature | `mean` or `max` | Mean tracks baseline heat; max catches thermal peaks |
| Request latency | `percentile` if supported by query | Averages can hide tail latency |
| Error count | `sum` | Counts total errors within the window |

Do not use `mean` for every metric. For instance, disk usage is a rising gauge; `max` or `last` may be more suitable than `mean` when the goal is detecting near-full capacity.

### 5.3. Defining Non-Overlapping Thresholds

Suppose `disk used_percent` has these levels:

| Value | Status |
|---|---|
| Above 90% | `crit` |
| Above 80% to 90% | `warn` |
| Above 70% to 80% | `info` |
| 0% to 70% | `ok` |

Ranges are clearly defined so no value simultaneously falls into two levels. In the UI check, configure conditions for each level using above/below/inside/outside options. Inspect preview data to confirm boundary values classify as intended.

If a metric oscillates continuously around 80%, statuses can flip back and forth between `info` and `warn`. That is not necessarily an InfluxDB bug; the threshold may simply sit too close to normal data noise. Consider a longer aggregate window, SLO-aligned thresholds, or stateful logic in custom Flux.

## 6. Deadman Check: Detecting When Data Stops Arriving

Threshold checks only evaluate values returned by queries. If Telegraf stops sending data, the query may have no rows to compare. Deadman checks handle this by detecting series or groups that stop reporting within a specified timeframe.

Example:

- A host must send CPU metrics every 10 seconds.
- If the host sends no data for 5 minutes, mark `crit`.
- If the host resumes sending data, status returns to normal once the check sees new data.
- You can set a time to stop checking after a specified duration if devices are expected to shut down or undergo maintenance.

### 6.1. Configuring a Deadman Check in the UI

In Alerts > Alerts:

1. Click Create and choose deadman.
2. Select bucket, measurement, field, and tag sets identifying the group to monitor.
3. Under Schedule Every, choose how often the check runs.
4. In the `for` field, enter the no-data duration considered dead, e.g., `5m`.
5. Choose the status applied to dead series, e.g., `crit`.
6. If needed, enter `And stop checking after` to stop monitoring after a set period.
7. Set a status message so recipients know which host or group stopped reporting.
8. Save the check.

### 6.2. Deadman Is Not a Zero Value

These two scenarios are different:

- Device sends `temperature=0`: data exists and its value is zero.
- Device sends no `temperature`: no new record arrived.

Do not use a `value==0` threshold as a substitute for deadman. If a sensor can legitimately measure 0°C, a zero condition triggers false alerts. Deadman checks for the absence of data over a specified period.

### 6.3. Choosing Group Keys for Deadman

To know which individual host lost its heartbeat, the query must keep `host` as a grouping dimension. Merging all hosts into a single table causes the check to reflect the aggregate group, losing visibility into individual hosts.

Another caveat: deadman can only evaluate groups present in the query input. If a host vanishes completely from the time window the query reads, there is no table for that host left to compare. For systems needing to detect devices that have never reported or have been silent too long, maintaining an expected device inventory/registry and reconciling inventory against heartbeats is more reliable.

## 7. Creating Checks in the InfluxDB UI

Common path in InfluxDB OSS 2.x:

1. Open Alerts > Alerts.
2. Click Create.
3. Choose threshold or deadman.
4. Enter a recognizable check name.
5. Configure the query.
6. Run preview to inspect raw data and aggregated values.
7. Switch to Configure Check.
8. Configure Schedule Every and Offset.
9. Add custom tags if needed.
10. Write the Status Message Template.
11. Configure conditions for each status level.
12. Save the check.

### 7.1. Schedule Every

Schedule Every is how often the check executes. For threshold checks with an aggregate interval, the check schedule should match the aggregate interval. For example, if aggregating every 5 minutes, schedule the check to run every 5 minutes to avoid misaligned windows.

If a check runs faster than data arrives, multiple evaluations may reuse the same window. If a check runs slower, incident detection latency increases.

### 7.2. Offset to Wait for Late-Arriving Data

Offset delays check execution to allow late data to be written before evaluation.

Example:

- Schedule Every: 5m.
- Offset: 1m.
- The check waits an extra 1 minute before evaluating the data window.
- Offset must be shorter than the check interval.

For checks, offset delays execution time without automatically altering the query's time range. Thus, the query must still select the right time range for the data to evaluate.

Too short an offset may cause late data to be missed. Too long an offset increases alert latency. Pick a value based on actual latency of Telegraf, network, and the ingest pipeline.

### 7.3. Custom Tags

Custom tags attach metadata to every status row. Examples:

| Tag | Value | Purpose |
|---|---|---|
| `environment` | `prod` | Distinguish production from staging |
| `team` | `platform` | Route to the owning team |
| `service` | `telemetry` | Identify the service |
| `region` | `ap-southeast` | Group by region |

These tags can be used in notification rules to send alerts only to a specific team or environment. Keep tag names consistent across checks. Do not create tags whose values vary per event ID unnecessarily, as this inflates group counts and complicates rule management.

### 7.4. Status Message Template

Status messages should help on-call responders understand what happened without immediately opening a query.

A good message should contain:

- Check name.
- Host or device.
- Metric and current value.
- Status level.
- Violated threshold.
- Evaluation timestamp or window.
- Link to runbook or dashboard if organizational conventions exist.

Example text:

```text
Disk usage is critical on edge-01 at mount /.
Current used_percent: 93.5%.
Critical threshold: greater than 90%.
Environment: prod. Team: platform.
```

The status message is stored in the `_message` column of the `statuses` measurement. Notification rules can use this message as the outgoing alert body.

## 8. Custom Checks with Flux Tasks

The two UI check types—threshold and deadman—cover many common scenarios. When complex data transformations, multi-field combinations, custom logic, or specialized state conditions are needed, you can write a Flux Task using `monitor.check()`.

Custom checks still record statuses following the InfluxDB 2.x monitoring model. However, creating a custom check does not automatically send emails or Slack messages. You still need a matching notification rule and endpoint to deliver alerts for the generated statuses.

### 8.1. Custom Disk Threshold Check Example

The example below evaluates the mean of disk `used_percent` in each 5-minute window.

```flux
import "influxdata/influxdb/monitor"

option task = {
    name: "Disk used percent check",
    every: 5m,
    offset: 1m,
}

from(bucket: "telegraf")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "disk" and
        r._field == "used_percent"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
    |> monitor.check(
        crit: (r) => r._value > 90.0,
        warn: (r) => r._value > 80.0 and r._value <= 90.0,
        info: (r) => r._value > 70.0 and r._value <= 80.0,
        ok: (r) => r._value <= 70.0,
        messageFn: (r) =>
            "Disk on " + r.host +
            " is " + string(v: r._value) +
            "% with level " + r._level,
        data: {
            _check_id: "diskusedpercent1",
            _check_name: "Disk used percentage",
            _type: "threshold",
            tags: {
                environment: "prod",
                team: "platform",
            },
        },
    )
```

Key points to note:

- `option task` declares the name, cadence, and offset.
- `range(start: -task.every)` reads data over the most recent window matching task cadence.
- `filter` selects the exact measurement and field.
- `aggregateWindow` aggregates data prior to threshold comparison.
- `monitor.check()` assigns `_level` and builds `_message`.
- `data` holds check ID, name, type, and extra tags.
- `host` stays in the group key so statuses pinpoint specific hosts.

The check ID in a custom check must follow the format required by InfluxDB documentation; use a stable ID that does not change across runs. Names and IDs must be unique within the organization's monitoring scope.

### 8.2. `monitor.check()` and `statuses` Data

`monitor.check()` accepts `crit`, `warn`, `info`, and `ok` predicates. It returns a stream containing status columns, including `_level` and `_message`, while writing statuses to the `statuses` measurement in the `_monitoring` bucket via the InfluxDB 2.x `monitor` package.

If you want to inspect the Flux query generated for a UI check, call `GET /api/v2/checks/{checkID}/query`. This is a helpful way to learn how UI-built check queries are structured and adapt them for custom tasks.

### 8.3. Custom Deadman

With a custom task, `monitor.deadman()` can mark groups with no new data since timestamp `t`. The function keeps the latest record of each input table and adds a `dead` column.

When writing your own deadman task:

- The query must have a wide enough time range to still retain the groups being checked.
- Group by device-identifying tags, such as `host` or `device_id`.
- Choose time threshold `t` based on emission cadence and allowable latency.
- Use `monitor.check()` to translate `dead` into `crit`/`ok` and generate messages.
- If you also need to catch devices that have zero records within the query window, compare against an expected device inventory.

Do not use a range equal to just the deadman duration. If a host has zero rows inside that range, no table exists for `monitor.deadman()` to evaluate.

## 9. Notification Rules: Deciding When to Send Alerts

Notification rules read `statuses` and decide which statuses should be sent to endpoints. Rules can filter by:

- Status level `_level`.
- One or more tag key-value pairs.
- Execution schedule `Schedule Every`.
- `Offset`.
- Destination endpoint.

For example, a rule sends only when:

- status equals `crit`.
- `environment` equals `prod`.
- `team` equals `platform`.
- Rule runs every minute.
- Offset is 15 seconds to wait for newly written statuses.

One check can generate statuses for many hosts, while rules use tags to route to the right team needing the alert.

### 9.1. Creating a Notification Rule in the UI

1. Open Alerts > Alerts.
2. Select Notification Rules.
3. Click Create.
4. Enter a clear Name and description.
5. Select Schedule Every.
6. Set Offset if waiting for late-arriving statuses is needed.
7. Under Conditions, choose statuses to watch, e.g., `crit`.
8. Add tag conditions, e.g., `environment=prod` and `team=platform`.
9. Under Message, select the endpoint to receive notifications.
10. Create the notification rule.

Notification rules have their own schedule. They do not have to run at the exact same cadence as checks, but timing must align so new statuses are neither missed nor unduly delayed.

### 9.2. Rule Schedule Every and Offset

Schedule Every is how often the rule checks `statuses`. Offset delays rule execution. For notification rules, the task time range is calculated relative to the offset-shifted execution time.

Example:

| Setting | Value |
|---|---|
| Check Every | 5m |
| Check Offset | 1m |
| Rule Every | 1m |
| Rule Offset | 15s |
| Rule condition | `_level = crit`, `environment = prod` |

The check writes statuses after evaluating data. The rule runs afterward and looks up matching statuses. Choose delays so the rule does not evaluate prematurely before statuses are written.

### 9.3. Tag Filters Enable Routing

Suppose the system has these tags:

| Tag | Value |
|---|---|
| `environment` | `prod` |
| `team` | `platform` |
| `service` | `telemetry` |
| `region` | `ap-southeast` |

Separate rules can be created:

- `crit` + `environment=prod` + `team=platform` → PagerDuty endpoint.
- `warn` + `environment=prod` + `team=platform` → Slack endpoint.
- `crit` + `environment=staging` → test Slack endpoint.

Tag-based routing lets checks be reused across environments. Still, keep tag keys stable and avoid creating excessive rules with near-identical conditions.

### 9.4. Rules Do Not Replace Checks

If a check produces no status, the notification rule has nothing to match. If the check produces `crit` while the rule only filters `warn`, no notification fires. If the rule matches but the endpoint is misconfigured or unreachable, statuses still exist while recipients never receive alerts.

When investigating, inspect each layer in order: source data, check query, `statuses`, rule conditions, endpoint, and notification history.

## 10. Notification Endpoints: Alert Destinations

Notification endpoints store connection details to external services. InfluxDB OSS 2.x documents three built-in endpoint types:

| Endpoint | Connection Method | Key Configuration Fields |
|---|---|---|
| HTTP | POST notification to URL | URL, auth method, credentials/token |
| Slack | Incoming Webhook | Webhook URL |
| PagerDuty | Integration event | Routing key and Client URL |

### 10.1. HTTP Endpoint

HTTP endpoints fit organizations with a custom alert gateway or webhook receiver service.

Configurable options:

- Destination notification URL.
- `None` if the endpoint requires no authentication.
- `Basic` with username/password.
- `Bearer` with an API token.

In production, prefer HTTPS and authentication. Unauthenticated endpoints are suitable only on controlled internal networks with explicit security policies.

### 10.2. Slack Endpoint

To create a Slack endpoint:

1. Create an Incoming Webhook in your Slack workspace.
2. Go to Alerts > Alerts > Notification Endpoints.
3. Click Create.
4. Select Slack.
5. Enter a name and description.
6. Paste the Incoming Webhook URL.
7. Save the endpoint.

A webhook URL is a secret. Anyone possessing the URL can post messages to the configured destination. Never place URLs in Git, public documentation, or logs.

### 10.3. PagerDuty Endpoint

To create a PagerDuty endpoint:

1. Create a service in PagerDuty.
2. Add an appropriate integration to the service.
3. Copy the integration key.
4. In InfluxDB, go to Alerts > Alerts > Notification Endpoints > Create.
5. Select PagerDuty.
6. Enter the Routing Key.
7. Configure Client URL so responders have an investigation link.
8. Save the endpoint.

The Client URL is sent in the trigger event as `client_url`. It can point to Monitoring & Alerting History or your organization's runbook/dashboard if appropriate.

### 10.4. Managing Credentials

- Use HTTPS for HTTP endpoints.
- Use dedicated tokens per endpoint with least privilege.
- Restrict who can view/edit endpoints.
- Rotate webhook URLs or routing keys if leaked or upon staff changes.
- Never hard-code credentials inside Flux scripts or message templates.
- Never include tokens, passwords, or sensitive payloads inside notification messages.
- Verify DNS, TLS certificates, firewalls, and network reachability from the InfluxDB server to the endpoint.

## 11. Custom Notifications and `monitor.notify()`

Notification rules built in the UI are the standard deployment path. For custom workflows, the Flux `monitor` package provides `monitor.notify()` to send notifications via an endpoint function and write receipts to the `notifications` measurement in `_monitoring`.

`monitor.notify()` requires:

- An input status stream.
- An endpoint function that knows how to deliver to the target.
- Notification metadata including rule ID/name and endpoint ID/name.

Custom notification tasks can use `monitor.from()` to read statuses and pass them through `monitor.notify()`. This is the custom Flux Task path; do not confuse it with creating notification endpoints and rules in the UI.

### 11.1. Reducing Repeated Notifications in Custom Tasks

When a `crit` status persists across multiple evaluations, a custom task may want to notify only when the status changes.

The Flux `monitor` package provides:

- `monitor.stateChanges()`: selects transitions from one status level to another.
- `monitor.stateChangesOnly()`: keeps representative records for each status change.

`monitor.stateChangesOnly()` requires Flux 0.65.0 or later. `monitor.stateChanges()` is available from Flux 0.42.0. Check the Flux version bundled with your server before using them.

This technique is for custom Flux pipelines. Do not assume every UI-created notification rule automatically shares identical state-change-only semantics. Verify notification history in a test environment to confirm whether current rules send on every evaluation or only on state transitions.

## 12. Tracking Statuses and Notification History

InfluxDB 2.x stores statuses and notifications in the `_monitoring` system bucket:

| Measurement | Contents |
|---|---|
| `statuses` | Statuses generated by checks |
| `notifications` | Notification events generated by rules or monitor pipelines |

Inspectable in the UI:

- Check history: view statuses produced by a check.
- Notification rule history: view statuses and notifications associated with a rule.
- Endpoint history: view statuses and notifications dispatched to an endpoint.

When alerts fail to reach recipients, check history to distinguish:
- Check produced no status.
- Status was produced, but the rule did not match.
- Rule matched, but the endpoint encountered an error.
- Notification was recorded, yet the target system did not display it as expected.

### 12.1. Reading Critical Statuses with Flux

Use `monitor.from()` to read statuses:

```flux
import "influxdata/influxdb/monitor"

monitor.from(
    start: -1h,
    fn: (r) => r._level == "crit",
)
```

This example fetches `crit` statuses over the last hour. You can add tag conditions to filter by a specific environment or team.

### 12.2. Reading Notification Events

Use `monitor.logs()` to query notification events:

```flux
import "influxdata/influxdb/monitor"

monitor.logs(
    start: -24h,
    fn: (r) => true,
)
```

If inspecting a specific endpoint or rule, filter on the notification metadata columns matching the actual schema returned by `monitor.logs()`. Before building a history dashboard, inspect raw output to confirm exact field and tag names for your running version.

### 12.3. Do Not Arbitrarily Delete the System Bucket

The `_monitoring` bucket holds `statuses` and notification history. Deleting system data or setting an overly short retention can deprive operations teams of evidence for investigating past incidents.

Review retention policies and access permissions on system buckets before making changes. Never use `_monitoring` as a general-purpose bucket for arbitrary business metrics.

## 13. HTTP API v2 for Managing Checks, Rules, and Endpoints

InfluxDB OSS 2.x exposes HTTP API v2 routes for all three resource types. Requests use `Authorization: Bearer` with a token carrying appropriate organization permissions.

### 13.1. Checks

Common routes:

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/v2/checks?orgID=ORGID` | List checks in an organization |
| POST | `/api/v2/checks` | Create a check |
| GET | `/api/v2/checks/CHECKID` | Read a check |
| PATCH | `/api/v2/checks/CHECKID` | Update select properties |
| PUT | `/api/v2/checks/CHECKID` | Replace check configuration |
| DELETE | `/api/v2/checks/CHECKID` | Delete a check |
| GET | `/api/v2/checks/CHECKID/query` | Read the Flux query of a check |

Example listing checks:

```bash
curl --request GET \
  "http://localhost:8086/api/v2/checks?orgID=ORGID" \
  --header "Authorization: Bearer INFLUX_TOKEN"
```

### 13.2. Notification Endpoints

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/v2/notificationEndpoints?orgID=ORGID` | List endpoints |
| POST | `/api/v2/notificationEndpoints` | Create an endpoint |
| GET | `/api/v2/notificationEndpoints/ENDPOINTID` | Read an endpoint |
| PUT | `/api/v2/notificationEndpoints/ENDPOINTID` | Replace an endpoint |
| PATCH | `/api/v2/notificationEndpoints/ENDPOINTID` | Update supported properties |
| DELETE | `/api/v2/notificationEndpoints/ENDPOINTID` | Delete an endpoint |

Example listing endpoints:

```bash
curl --request GET \
  "http://localhost:8086/api/v2/notificationEndpoints?orgID=ORGID" \
  --header "Authorization: Bearer INFLUX_TOKEN"
```

### 13.3. Notification Rules

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/v2/notificationRules?orgID=ORGID` | List rules |
| GET | `/api/v2/notificationRules?orgID=ORGID&checkID=CHECKID` | Filter rules by check |
| POST | `/api/v2/notificationRules` | Create a rule |
| GET | `/api/v2/notificationRules/RULEID` | Read a rule |
| PUT | `/api/v2/notificationRules/RULEID` | Replace a rule |
| PATCH | `/api/v2/notificationRules/RULEID` | Update supported properties |
| DELETE | `/api/v2/notificationRules/RULEID` | Delete a rule |
| GET | `/api/v2/notificationRules/RULEID/query` | Read the Flux query of a rule |

Example listing rules attached to a check:

```bash
curl --request GET \
  "http://localhost:8086/api/v2/notificationRules?orgID=ORGID&checkID=CHECKID" \
  --header "Authorization: Bearer INFLUX_TOKEN"
```

The API supports pagination via `limit` and `offset`. During automation, store server-returned IDs to update or delete the exact resource. Never rely on rule names assuming IDs are deterministically reproducible.

### 13.4. Enabling/Disabling a Notification Rule

The PATCH API for notification rules supports `status` `active` or `inactive`. You can temporarily mute a rule during maintenance without deleting its configuration. After maintenance, confirm the rule is re-enabled and the endpoint remains valid.

Illustrative payload:

```json
{
  "status": "inactive"
}
```

Only send fields supported by the PATCH API of your running version. When using APIs to create or replace resources, consult the official API schema to construct complete JSON payloads; never guess payloads from abbreviated examples.

## 14. End-to-End Walkthrough: Disk Usage

Goal: when disk usage on a production host exceeds 90%, generate a `crit` status and notify Slack or PagerDuty.

### Step 1 — Verify Data

Verify the Telegraf bucket contains measurement `disk` and field `used_percent`. Confirm tags `host` and `path` exist, timestamps are fresh, and percentage units span 0 to 100.

Preview query:

```flux
from(bucket: "telegraf")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "disk" and
        r._field == "used_percent"
    )
```

If the query yields no rows, fix ingestion before creating a check. Alerts cannot accurately detect metrics that sources fail to write or that schema filters miss.

### Step 2 — Create a Threshold Check

- Name: Disk used percentage.
- Query: `disk.used_percent`.
- Group by `host` and `path`.
- Aggregate: `max` or `mean` per requirement.
- Schedule Every: 5m.
- Offset: 1m.
- `crit`: above 90%.
- `warn`: above 80% to 90%.
- `info`: above 70% to 80%.
- `ok`: 0% to 70%.
- Custom tags: `environment=prod`, `team=platform`.
- Message: include host, path, value, and status level.

### Step 3 — Inspect `statuses`

Open check history or run:

```flux
import "influxdata/influxdb/monitor"

monitor.from(
    start: -30m,
    fn: (r) =>
        r._check_name == "Disk used percentage",
)
```

Verify accurate statuses per host/path and confirm `_message` has the necessary context. If statuses are missing, revisit the query, schedule, offset, and threshold conditions.

### Step 4 — Create an Endpoint

Choose HTTP, Slack, or PagerDuty. Configure credentials, name, and description. Verify the InfluxDB server can reach the destination over the network.

### Step 5 — Create a Notification Rule

- Name: Production disk critical.
- Schedule Every: 1m.
- Offset: 15s.
- Condition: `status=crit`.
- Tag filters: `environment=prod`, `team=platform`.
- Endpoint: select the endpoint matching the severity.
- Message: sufficient details for on-call staff to identify the host and open a runbook.

### Step 6 — Trigger a Test Scenario

In a test environment, write a sample with `used_percent` above 90% for a test host. Wait for the check to run, confirm `statuses` records `crit`, then wait for the notification rule to run and check endpoint history.

Do not intentionally fill up a real production disk to test alerts. Use test data, a canary host, or a staging bucket sharing the same schema.

### Step 7 — Verify Recovery

Write a sample below the `ok` threshold. Wait for the check to evaluate and confirm the status returns to `ok`. Inspect history to see whether the rule notifies on `ok` or only on configured severity levels.

## 15. Deadman Walkthrough: Host Stops Sending Metrics

Goal: detect when a host stops sending CPU metrics for 5 minutes.

1. Pick a steady heartbeat metric, e.g., `cpu.usage_idle`.
2. Keep `host` as a grouping tag.
3. Create a deadman check.
4. Set an appropriate Schedule Every, e.g., `1m`.
5. Set `for` duration to `5m`.
6. Choose `crit` status for dead groups.
7. Add `environment` and `team` tags.
8. Create a `status=crit` rule with production tag filters.
9. Attach a PagerDuty or Slack endpoint.
10. Test on a canary host by stopping Telegraf or blocking outbound delivery in staging.
11. Restart the agent and confirm new data appears and the check returns to healthy.

If an agent is intentionally stopped during maintenance, temporarily exclude that host from check scope or adjust maintenance schedules. Do not disable the entire deadman check merely because one group of hosts has a maintenance window.

## 16. Reducing False Alerts and Repeated Notifications

A useful alert must reflect an actionable incident. Common sources of noise:

| Cause | Consequence | Improvement |
|---|---|---|
| Threshold too close to normal noise | Status flips continuously | Use aggregate windows and SLO-based thresholds |
| Check runs faster than data arrives | Re-reads stale/same data | Tune Schedule Every and Offset |
| Not grouped by host/device | Unable to tell which entity failed | Retain identifying tags in query |
| Rule does not filter `environment` | Staging triggers production alerts | Add tag filters |
| Every check uses different tag keys | Rules hard to reuse | Standardize custom tags |
| Rule sends every status level | Too many notifications | Split rules by severity and recipient group |
| Missing deadman check | Silence mistaken for normal | Create a dedicated heartbeat check |
| Query fills zero for missing data | Blurs zero vs. missing data | Use deadman or explicit missing-data handling |

### 16.1. Separating Severity and Notification Channels

A practical design:

| Status | Channel | Goal |
|---|---|---|
| `crit` | PagerDuty | Page on-call responder |
| `warn` | Operations Slack channel | Early investigation |
| `info` | History or summary channel | Trend observation |
| `ok` | History or recovery alert per policy | Confirm resolution |

Do not send every `ok` status to PagerDuty. If recovery notifications are desired, create an appropriate rule and verify message content to avoid adding extra noise.

### 16.2. State Changes in Custom Flux

If a custom notification task should notify only when the status level changes, use `monitor.stateChangesOnly()` or `monitor.stateChanges()`. Example data:

```text
ok → ok → warn → warn → crit
```

`stateChangesOnly` retains only records representing status transitions:

```text
warn → crit
```

This reduces repeated notifications in custom tasks. However, it does not replace picking proper Schedule Every, Offset, and rule conditions. Verify actual behavior in history before deploying.

## 17. Protecting Query Quality and Cardinality

A check query runs periodically. If a query reads too much data or creates too many groups, evaluation cost rises rapidly.

Principles:

- Filter early by measurement and field.
- Use a time range just wide enough for the check.
- Keep only tags needed to distinguish alert targets.
- Aggregate before applying thresholds when metrics have multiple samples.
- Do not group by tags with unique per-event values unnecessarily.
- Avoid joining multiple large measurements on every check run if rollups or custom tasks can be used instead.
- Check query preview before saving checks.
- Monitor check execution time and output row counts.

If one check monitors hundreds of thousands of series, status writes can scale proportionally. Consider splitting checks by service, environment, or region to bound scope and clarify routing.

## 18. Operations, History, and Troubleshooting

### 18.1. Check Produces No Status

Verify:

1. Are bucket and organization correct?
2. Does the query have data within the time range?
3. Are measurement, field, and tag filter names spelled accurately?
4. Does aggregate interval match check interval?
5. Is Offset too short or too long?
6. Do conditions cover actual values?
7. Is the Flux Task or check currently enabled?
8. Are there data-type or Flux runtime errors in the query?

### 18.2. Status Exists But Notification Is Not Sent

Verify:

1. Is the notification rule active?
2. Does the rule select the right `_level`?
3. Do tag filters match exact keys and values?
4. Are Schedule Every and Offset aligned?
5. Is the rule bound to the right endpoint?
6. Are endpoint credentials still valid?
7. Can InfluxDB reach the endpoint over the network?
8. Does notification history log errors or missing notifications?

### 18.3. Endpoint History and Rule History

Endpoint history helps verify statuses and notifications sent to an endpoint. Rule history shows statuses and notifications generated by a rule. Check history shows whether rule inputs were created properly.

When investigating, do not check only whether Slack/PagerDuty received a message. Cross-reference all three history layers to locate where the pipeline broke.

### 18.4. Tokens and Permissions

API tokens used to manage checks, rules, and endpoints need appropriate organization permissions. Use tokens scoped to minimum required privileges. Do not share a single admin token across all automation if responsibilities can be separated.

In InfluxDB OSS 2.9.0 and later, API tokens are hashed on disk by default. Previously issued plaintext tokens still authenticate, but hashed storage cannot recover plaintext values. Save necessary tokens in a secret manager before upgrading from older versions.

## 19. Hands-On Exercises with Solutions

### Exercise 1 — Threshold or Deadman?

A host sends `CPU usage=0%`. The check does not report `crit`. Later, the host stops sending altogether. Which checks should be used?

**Answer:** Threshold check to evaluate CPU values when data is present; deadman check to detect when the host stops sending. Never use a zero threshold to detect missing data.

### Exercise 2 — Meaning of `_level`

A check produces a row with `_level=warn`. Does that mean Slack has already received an alert?

**Answer:** Not yet. `_level` is only the status created by the check. A notification rule must match the status and tags; the endpoint then handles sending the message.

### Exercise 3 — Role of `_monitoring`

Where are `statuses` and `notifications` stored?

**Answer:** In the `_monitoring` system bucket, under measurements `statuses` and `notifications` respectively.

### Exercise 4 — Schedule Every and Aggregate Interval

A check aggregates every 5 minutes, yet Schedule Every is 1 minute. Should you leave this unchanged without verification?

**Answer:** No. The check schedule should match the aggregate interval to avoid repeated evaluations or misaligned windows. Pick a different cadence only when you explicitly understand the time range and desired output.

### Exercise 5 — Offset

Telegraf data commonly arrives about 30 seconds late. The check runs every 5 minutes. Can Offset be set to 1 minute?

**Answer:** It can serve as a starting point since offset exceeds observed latency and is shorter than the check interval. Verify actual latency so alerts are not delayed unnecessarily.

### Exercise 6 — Notification Rule Tag Filtering

A check has tags `environment=prod` and `team=platform`. A rule filters only `environment=staging`. Will production alerts be sent?

**Answer:** No, because the status does not match the rule's tag filter.

### Exercise 7 — HTTP Endpoint

An HTTP endpoint requires Bearer authentication. What needs to be configured?

**Answer:** Destination notification URL, choose Bearer auth, and enter the token. Use HTTPS, protect the token as a secret, and verify the server receives requests.

### Exercise 8 — Custom Check

A Flux Task using `monitor.check()` produces `crit` statuses. Why has no email been sent yet?

**Answer:** `monitor.check()` generates and stores statuses; it does not automatically create notification endpoints or notification rules. Configure an endpoint and rule to deliver alerts.

### Exercise 9 — Repeated Notifications

A custom task sends the same alert on every run while the status remains `crit`. How can you keep only status changes?

**Answer:** Use `monitor.stateChangesOnly()` or `monitor.stateChanges()` in a custom Flux pipeline, if supported by your Flux version. Check history after deployment.

### Exercise 10 — Endpoint Receives No Messages

Check history shows `crit`, yet endpoint history has no notifications. What should you inspect first?

**Answer:** Whether the notification rule is active, status filter, tag filters, schedule/offset, and selected endpoint. If the rule creates notifications yet the destination does not receive them, check endpoint history, URL/webhook, credentials, TLS, and network connectivity.

## 20. Production Checklist

- [ ] Identified the exact InfluxDB OSS 2.x or Cloud TSM version in use.
- [ ] Verified bucket, measurement, field, and tag set of source data.
- [ ] Selected threshold checks for values and deadman checks for stopped data.
- [ ] Chose aggregate functions matching metric semantics.
- [ ] Check interval matches aggregate interval.
- [ ] Offset is sized for data latency and shorter than check interval.
- [ ] Thresholds do not overlap and clearly handle boundary values.
- [ ] Status messages include host/device, metric, value, and alert level.
- [ ] Custom tags are standardized for rule filtering.
- [ ] Notification rules have accurate status and tag conditions.
- [ ] Rule schedule and offset align with checks.
- [ ] Endpoints use HTTPS or secured webhooks.
- [ ] Slack webhooks / PagerDuty routing keys are managed as secrets.
- [ ] Separate endpoints and rules exist per severity/team as needed.
- [ ] Inspected check history, rule history, and endpoint history.
- [ ] Confirmed `statuses` and `notifications` inside `_monitoring`.
- [ ] Tested `crit`, `warn`, `ok`, and deadman scenarios.
- [ ] Tested endpoint behavior with invalid credentials or unreachable targets.
- [ ] Maintenance procedures exist to prevent deadman false positives.
- [ ] Query time ranges and group cardinality are bounded.
- [ ] Checked token permissions and organization access rights.
- [ ] Do not arbitrarily delete the `_monitoring` system bucket.
- [ ] Custom Flux uses `monitor.stateChangesOnly()` only when supported by the Flux version.
- [ ] Do not assume UI notification rules automatically send only on state transitions.
- [ ] Runbooks exist for checks producing no status and rules sending no notifications.

## 21. Compatibility Scope and Version Notes

| Component | Version/Condition | Notes |
|---|---|---|
| InfluxDB OSS 2.x Checks UI | InfluxDB 2.x | Create threshold and deadman checks |
| Flux `monitor` package | Flux 0.39.0+ for `monitor.check()` | Generate statuses and custom checks |
| `monitor.stateChanges()` | Flux 0.42.0+ | Filter transitions from one status level to another |
| `monitor.stateChangesOnly()` | Flux 0.65.0+ | Retain representative records for status changes |
| Notification endpoints | InfluxDB OSS 2.x API/UI | HTTP, Slack, PagerDuty |
| Notification rules | InfluxDB OSS 2.x API/UI | Schedule, offset, status, and tag conditions |
| HTTP API | `/api/v2/checks`, `/api/v2/notificationRules`, `/api/v2/notificationEndpoints` | Manage resources by organization |

Current InfluxDB OSS v2 documentation continues to document these monitoring and alerting features, while InfluxDB 3 is the newer product generation. When deploying on 2.x, pin server and Flux versions, verify matching API schemas, and test rules and endpoints before enabling production paging.

## 22. Conclusion

InfluxDB 2.x's alerting system consists of three components with distinct responsibilities. Checks query metrics and assign `crit`, `warn`, `info`, or `ok` statuses. Notification rules filter statuses and tags on a schedule to decide when to send. Notification endpoints store connection details to HTTP, Slack, or PagerDuty.

Statuses and notification receipts are stored in `_monitoring`, enabling end-to-end traceability from input data to statuses and deliveries. Threshold checks fit out-of-bounds values; deadman checks fit stopped data; custom Flux checks fit specialized logic. For stable operations, choose the right aggregates, intervals, offsets, and tags, inspect history at every layer, protect webhooks/tokens, and test both normal and missing-data scenarios.

## Official InfluxData References

1. InfluxDB OSS v2 — Monitor data and send alerts, architecture of checks, statuses, rules, endpoints, and notifications: https://docs.influxdata.com/influxdb/v2/monitor-alert/
2. InfluxDB OSS v2 — Create checks, threshold/deadman, Schedule Every, Offset, tags, and status message: https://docs.influxdata.com/influxdb/v2/monitor-alert/checks/create/
3. InfluxDB OSS v2 — Create notification rules, Schedule Every, Offset, status, and tag conditions: https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-rules/create/
4. InfluxDB OSS v2 — Create notification endpoints, HTTP authentication, Slack Incoming Webhook, and PagerDuty routing key: https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-endpoints/create/
5. InfluxDB OSS v2 — View notification endpoint history: https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-endpoints/view/
6. InfluxDB OSS v2 — View notification rule history: https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-rules/view/
7. Flux — `monitor.check()`, predicate statuses, and writing statuses to `_monitoring`: https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/check/
8. Flux — `monitor.deadman()`, detecting groups that stop sending data: https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/deadman/
9. Flux — `monitor.from()`, reading check statuses: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/monitor/from/
10. Flux — `monitor.logs()`, reading notification events: https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/logs/
11. Flux — `monitor.stateChangesOnly()`, reducing repeated records when status is unchanged: https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/statechangesonly/
12. Flux — `monitor.stateChanges()`, filtering transitions from one status to another: https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/statechanges/
13. InfluxDB OSS v2 API — Checks: https://docs.influxdata.com/influxdb/v2/api/checks/
14. InfluxDB OSS v2 API — NotificationRules: https://docs.influxdata.com/influxdb/v2/api/notificationrules/
15. InfluxDB OSS v2 API — NotificationEndpoints: https://docs.influxdata.com/influxdb/v2/api/notificationendpoints/