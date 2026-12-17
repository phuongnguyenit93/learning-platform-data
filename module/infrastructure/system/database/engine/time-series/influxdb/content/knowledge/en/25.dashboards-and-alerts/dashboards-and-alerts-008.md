# Alert Thresholds, Persistence Duration, and Missing-Data Detection

> **Chapter:** Dashboards and Alerts  
> **Scope:** Designing alert conditions for time-series data: WARN/CRIT thresholds, conditions that must persist long enough before firing, detecting when a series or device stops sending data, and handling ingestion latency. This lesson distinguishes implementation across InfluxDB 1.x with Kapacitor, InfluxDB 2.x with Checks/Flux, and InfluxDB 3 with Processing Engine plugins.
>
> **Expected Outcomes:** Choose sensible thresholds and evaluation intervals; distinguish instant thresholds from sustained conditions; configure deadman checks for heartbeats; understand violation counting and duration semantics across generations; reduce false alerts from late-arriving data or oscillation; and test both alerting and recovery states.

## 1. Three Distinct Questions When Designing an Alert

A well-designed operational alert must answer three independent questions:

1. **Has the value crossed a threshold?** For example, average CPU above 80% is WARN, above 95% is CRIT.
2. **Has the condition lasted long enough?** A single 98% CPU sample may just be a brief spike. Fire CRIT only if the elevated state lasts at least 5 minutes or spans a configured number of consecutive windows.
3. **Is data still arriving?** A device sending zero records differs from a device sending a value of 0. Deadman checks for the absence of records or low throughput.

| Check Type | Condition | Example | Appropriate Mechanism |
| --- | --- | --- | --- |
| Threshold | Measured value falls outside limits | CPU > 95% | Threshold check/plugin |
| Persistence | Threshold stays true long enough or for consecutive runs | CPU > 95% for 5 minutes | `stateDuration`, duration threshold, `trigger_count` |
| Deadman | No records arrive within allowed timeframe | Heartbeat absent for 5 minutes | Deadman check/plugin, Kapacitor `deadman` |
| Low throughput | Record count per interval drops below minimum | Telegraf sends only 2 points/min instead of 60 | Kapacitor `deadman` or `count` check |
| Recovery | Value returns to safe zone or data resumes | CPU drops below 75%, heartbeat resumes | OK/recovery status |

Do not use a threshold check to substitute for deadman. If a sensor stops sending, there are no new values to compare against the threshold. Conversely, if a sensor keeps reporting normally with a field equal to 0, deadman must not report missing data.

### 1.1. Time-Series Example

Suppose a machine sends CPU every 30 seconds:

~~~text
Time            CPU       Heartbeat
10:00:00        42%       Yes
10:00:30        44%       Yes
10:01:00        97%       Yes
10:01:30        98%       Yes
10:02:00        96%       Yes
10:02:30        97%       Yes
10:03:00        95%       Yes
10:03:30        45%       Yes
~~~

If checking only `CPU > 95%`, the system may alert immediately at 10:01. If requiring 2 minutes of persistence, it alerts only after the condition holds continuously long enough. When CPU returns to 45%, the alert must transition back to OK or emit a recovery notice.

If heartbeat records stop arriving from 10:04 onward, deadman must detect that separately. A lack of new CPU values must never be interpreted as CPU equal to 0.

---

## 2. Building Meaningful Thresholds

### 2.1. Selecting the Exact Measurement, Field, and Tag Set

Before setting thresholds, confirm:
- Measurement or table containing the target data.
- Numeric field to evaluate.
- Tags identifying the subject: `host`, `device`, `site`, `service`, `sensor`, or `region`.
- Expected collection cadence.
- Appropriate aggregation: `mean`, `max`, `min`, `count`, or `percentile`.

Example Telegraf CPU write:

~~~text
cpu,cpu=cpu-total,host=app-01 usage_idle=4.2,usage_user=72.1,usage_system=18.4 1796630400000000000
~~~

If the goal is CPU utilization, convert idle to busy or collect the `usage_active` field if supported by your plugin/version. Never set a `CPU > 80` threshold on `usage_idle`; the two fields have inverse meanings.

Example sensor data:

~~~text
temperature,device_id=sensor-17,site=warehouse-a value=38.7
~~~

Temperature thresholds must match the device or device class sharing operating limits. A temperature of 38.7°C might be normal for one machine yet hazardous for another.

### 2.2. Using Multiple Severity Levels

Define clear levels:

| Level | Purpose | CPU Utilization Example |
| --- | --- | ---: |
| OK | Normal state | < 75% |
| INFO | Worth observing | 75–80% |
| WARN | Risk of impact | >= 80% |
| CRIT/ERROR | Immediate action needed | >= 95% |

Configure non-overlapping conditions or explicit precedence rules. If a value satisfies both WARN and CRIT, the system must emit the higher severity.

Example thresholds are not universal standards for every workload. Use historical baselines, SLOs, and application limits to choose appropriate levels.

### 2.3. Aggregation and Time Windows

A single point can be noisy. Aggregation evaluates the trend over a window:

- `mean`: average load within the window.
- `max`: catches spikes; sensitive to a single outlier.
- `min`: detects voltage dips or abnormally low temperatures.
- `count`: checks record/heartbeat volume.
- `percentile`: evaluates latency distributions, e.g., p95 or p99 where query support exists.

For example, `CPU mean` over 80% in a 1-minute window is less sensitive to a lone spike than `max`. Conversely, for peak temperatures or safety pressure limits, `max` is often more suitable.

Do not confuse:
- **Aggregation window:** span of data combined into one value.
- **Evaluation cadence:** how often the check runs.
- **Persistence duration:** duration or consecutive count the condition must remain true.
- **Notification cadence:** how often rules send notifications.

These four parameters can differ independently.

### 2.4. Hysteresis to Prevent Flapping

If WARN triggers at 80% and clears immediately below 80%, readings oscillating between 79.9% and 80.1% generate repeated state transitions.

Use two thresholds:
- Trigger WARN when `CPU >= 80%`.
- Recover to OK only when `CPU <= 75%`.

The gap between trigger and recovery thresholds is hysteresis. It dampens flapping when metrics hover near a boundary.

Example:
- WARN triggers at 80%.
- CRIT triggers at 95%.
- CRIT downgrades to WARN when `CPU < 90%`.
- WARN clears to OK when `CPU < 75%`.

If a tool lacks native recovery threshold support, implement a custom check/state machine or manage state transitions in the alerting layer.

---

## 3. Persistence Duration: Cadence, Counts, and Duration

### 3.1. Do Not Treat Violation Count as Exact Wall-Clock Duration

If data arrives every 30 seconds:
- 3 consecutive samples typically span roughly 60 seconds from the first sample to the third.
- 5 consecutive samples typically span roughly 2 minutes from the first sample to the fifth.

Sample count multiplied by interval does not always equal persistence duration. The first sample typically starts at duration 0; actual elapsed time between timestamps determines duration.

If data arrives irregularly, "3 consecutive breaches" might span 20 seconds or 10 minutes. When real elapsed time is required, prefer timestamp-based duration over raw counts.

### 3.2. Detection Latency

Suppose:
- data arrives every 30 seconds;
- check runs every 1 minute;
- persistence requires 5 minutes;
- an offset of 10 seconds waits for late data.

Actual alert time can exceed 5 minutes because the system waits for qualifying samples and the next check execution. When designing alert SLAs, sum:
1. collection cadence;
2. aggregation window;
3. persistence duration;
4. evaluation cadence;
5. offset/late-data allowance;
6. notification delivery time.

Do not set every interval identically out of habit. For instance, running a check every 5 minutes while expecting alerts within 1 minute is impossible at low latency.

### 3.3. Count-Based vs. Time-Based

| Mechanism | Condition | When Appropriate |
| --- | --- | --- |
| Consecutive count | N consecutive breaches | Data has a steady cadence |
| State duration | State stays true continuously for X seconds/minutes | True elapsed persistence is required |
| Scheduled trigger count | N consecutive scheduled evaluations breach | Schedule-driven alerting |
| Deadman duration | No data for X duration | Heartbeat/sensor/agent stops sending |

If collection cadence varies across devices, use duration rather than inferring time from counts.

---

## 4. Detecting Missing Data Properly

### 4.1. Heartbeats Are Dedicated Liveness Signals

For sensors or agents, emit a periodic heartbeat record separate from business measurements. Example:

~~~text
heartbeat,device_id=sensor-17,site=warehouse-a alive=1i
~~~

The device sends a heartbeat every minute. If no new record arrives for 5 minutes, deadman alerts.

Heartbeats distinguish:
- Device is running, but the measured value is 0.
- Device cannot read a sensor value, yet still sends status.
- Telegraf/agent stopped sending data.
- Network path or InfluxDB failed to ingest data.

Relying solely on a temperature measurement makes it difficult to separate "unchanged temperature" from "sensor disconnected" if the sensor suppresses duplicate values.

### 4.2. Identifying Expected Series

Deadman typically evaluates series that have appeared or exist in the queried set. If a host has never sent a single point, it may have no group to evaluate.

To detect new devices that have never reported:
- Maintain an inventory list of expected devices.
- Emit heartbeats from the control plane or provisioning service.
- Compare inventory against active reporting series.
- Create checks per device group with known operating schedules.

Never conclude "all devices are healthy" simply because deadman returns empty results; the query may simply have zero groups.

### 4.3. Distinguishing Zero from No Row

| Observation | Meaning |
| --- | --- |
| Record has `value = 0` | Data arrived, value is 0 |
| Record has `status = offline` | Device explicitly reported offline status |
| No record in window | No data observed during that span |
| No series in query result | Never reported, filtered out, or past retention |

Do not apply `fill(value: 0)` or replace nulls with 0 before deadman if doing so fabricates synthetic values and masks missing records.

### 4.4. Late Data and Clock Skew

A point carrying an older timestamp can arrive after the check runs. If a check evaluates a window immediately upon closing, it can raise false deadman alerts.

Ways to reduce false positives:
- Set an offset so checks run slightly after the window closes.
- Synchronize clocks via NTP on agents and servers.
- Measure late-data allowance across the transport path.
- Pick windows wide enough relative to collection cadence.
- Track both event timestamps and ingest timestamps if the pipeline records both.

Offsets delay alerts while reducing false alarms. Do not lengthen offsets excessively if rapid fault detection is critical.

### 4.5. Maintenance and Non-Operating Hours

A sensor operating only during day shifts should not trigger deadman alerts overnight. Options:
- Restrict check schedules to active operating hours.
- Use maintenance-state tags/metadata.
- Temporarily disable checks during maintenance windows.
- Maintain separate inventories for devices currently expected to report.

Deadman does not infer maintenance schedules automatically unless reflected in data or configuration.

---

## 5. InfluxDB 2.x: Threshold Checks and Deadman Checks

InfluxDB OSS v2 has a monitoring/alerting pipeline consisting of:
1. Checks querying data and assigning statuses.
2. Statuses written to the `statuses` measurement in the `_monitoring` system bucket.
3. Notification rules reading statuses and matching tag/status filters.
4. Notification endpoints delivering alerts to external services.
5. Notification history stored in the `notifications` measurement of `_monitoring`.

### 5.1. Threshold Check in the UI

In InfluxDB OSS v2:
1. Open Alerts > Alerts.
2. Click Create and choose Threshold Check.
3. Select the bucket, measurement, field, and tag set to monitor.
4. Choose an aggregate function and aggregate interval.
5. Set Schedule Every equal to the aggregation interval.
6. Set Offset if data can arrive late.
7. Define WARN, CRIT, INFO, and OK conditions.
8. Set the status message template.

Threshold checks support above, below, inside, and outside range conditions. Status results are stored in `_level`; messages are stored in `_message`.

Example:
- Query field `cpu_usage`.
- Aggregate `mean` every 1 minute.
- Schedule Every 1 minute.
- WARN when mean > 80.
- CRIT when mean > 95.
- OK when mean <= 75.

Offset delays execution to await late data; offset must be shorter than the check interval. Offset does not shift the query time range.

**Note:** UI Threshold Checks have schedule and aggregation intervals; the `for` duration field in the Deadman Check UI is the no-data threshold. Do not confuse deadman `for` with a built-in persistence counter for every threshold. If a threshold condition must hold for a sustained duration, use Flux `stateDuration` or a custom check.

### 5.2. Deadman Check in the UI

Deadman Checks emit statuses when a series or group stops reporting for a specified duration.

Configuration:
- Query picks bucket, measurement, field, and tag set.
- Schedule Every sets evaluation cadence.
- Offset waits for late data.
- The `for` field sets the no-data duration before changing status.
- Set status picks WARN or CRIT for dead series.
- `And stop checking after` defines when to stop monitoring that series.

Example:
- Sensor emits every minute.
- Schedule Every = 1m.
- Offset = 10s.
- Deadman `for` = 5m.
- Status = CRIT.

When the sensor stops reporting for 5 minutes per check logic, deadman status transitions to CRIT. Verify actual run schedules and late-data allowances rather than treating 5 minutes as an exact millisecond deadline.

### 5.3. Flux `stateDuration` for Threshold Persistence

Flux `stateDuration()` computes the cumulative consecutive time a predicate evaluates to true. For each consecutive matching record, duration increases by the timestamp delta between records. When the predicate becomes false, duration resets to -1.

Example query tracking high CPU duration:

~~~flux
from(bucket: "telegraf")
    |> range(start: -10m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user" and
        r.cpu == "cpu-total"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateDuration(
        fn: (r) => r._value > 80.0,
        column: "cpu_high_seconds",
        unit: 1s
    )
    |> last()
~~~

The result yields one latest row per host:
- `cpu_high_seconds = 0` on the first matching record.
- Duration grows by the timestamp delta between consecutive matching records.
- Duration = `-1` once the value drops to or below 80%.

To require CPU high continuously for 5 minutes, check `cpu_high_seconds >= 300`.

**Important limitation:** `stateDuration()` computes exclusively from records actually present. If two records sit 5 minutes apart and both are high, the function adds the full timestamp delta; it does not prove the device reported steadily throughout those 5 minutes. Verify cadence or combine with deadman/heartbeat checks to catch gaps.

### 5.4. Integrating `stateDuration` into a Custom Check

A custom Flux task can use `stateDuration` to generate statuses:

~~~flux
import "influxdata/influxdb/monitor"

option task = {
    name: "cpu-high-for-five-minutes",
    every: 1m,
    offset: 10s,
}

from(bucket: "telegraf")
    |> range(start: -10m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user" and
        r.cpu == "cpu-total"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateDuration(
        fn: (r) => r._value > 80.0,
        column: "cpu_high_seconds",
        unit: 1s
    )
    |> last()
    |> monitor.check(
        crit: (r) => r.cpu_high_seconds >= 300,
        warn: (r) =>
            r.cpu_high_seconds >= 180 and
            r.cpu_high_seconds < 300,
        ok: (r) => r.cpu_high_seconds < 180,
        messageFn: (r) =>
            "CPU high duration is " + string(v: r.cpu_high_seconds) + " seconds",
        data: {
            _check_id: "cpu_high_5m",
            _check_name: "CPU above 80 percent for five minutes",
            _type: "custom",
            tags: {},
        },
    )
~~~

The task runs every minute with a 10-second offset. It reads the last 10 minutes, calculates duration per host, grabs the latest record, and assigns a status.

After creating the custom check:
- Verify statuses in `_monitoring`.
- Create notification rules filtering by status and tags.
- Configure Schedule Every/Offset on the notification rule.
- Pick target endpoints.
- Test both WARN/CRIT transitions and recovery back to OK.

To notify only on status level changes, Flux provides `monitor.stateChangesOnly()` to capture state-transition records in custom notification pipelines. Do not confuse it with `stateDuration()`: `stateChangesOnly` suppresses duplicate notifications, whereas `stateDuration` measures how long a condition has persisted.

### 5.5. Flux `monitor.deadman()` to Detect Absent Data

Example checking per-host heartbeats:

~~~flux
import "date"
import "influxdata/influxdb/monitor"

from(bucket: "telegraf")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "heartbeat" and
        r._field == "alive"
    )
    |> group(columns: ["host"])
    |> monitor.deadman(
        t: date.add(d: -5m, to: now())
    )
~~~

`monitor.deadman()` preserves the latest record per group and adds a `dead` column:
- `dead = false` if a record exists after timestamp `t`.
- `dead = true` if the latest record is not after timestamp `t`.

The query can only evaluate groups present in its input. Hosts that never emitted a heartbeat may not appear in results. Use an inventory or expected-host list to catch devices that have never reported.

### 5.6. Notification Rules and Endpoints

Once checks write statuses:
1. Create a notification endpoint, e.g., Slack, PagerDuty, or HTTP.
2. Create a notification rule.
3. Set Schedule Every and Offset.
4. Filter statuses such as `warn` or `crit`.
5. Optionally filter by `host`, `service`, or `site` tags.
6. Select the endpoint and message template.

Status checks and notification rules are separate layers. Checks determine whether data is anomalous; notification rules determine when and where alerts are sent.

---

## 6. InfluxDB 3 Core/Enterprise: Processing Engine Plugins

InfluxDB 3 uses a different model than InfluxDB 2. The examples below rely on official Processing Engine plugins, not InfluxDB 2 Flux Tasks or UI Checks.

Threshold Deadman Checks and State Change plugins are documented by InfluxDB 3 Core for Core/Enterprise with the Processing Engine enabled. Sending notifications requires the Notification Sender/Notifier plugin and corresponding channel configuration.

### 6.1. Threshold Deadman Checks Plugin

This plugin supports:
- Scheduled aggregation threshold checks.
- Real-time threshold checks on data writes.
- Deadman detection when a measurement stops receiving data.
- Multi-level severities.
- `trigger_count` for consecutive violations.

Key parameters:

| Parameter | Meaning |
| --- | --- |
| `measurement` | Measurement/table to monitor |
| `field_aggregation_values` | Aggregation-based threshold conditions for scheduled checks |
| `field_conditions` | Per-field threshold conditions on data write |
| `window` | Time range checked for data presence |
| `interval` | `DATE_BIN` interval for aggregation |
| `deadman_check` | Enable missing-data detection |
| `trigger_count` | Consecutive breaches required before alerting |
| `senders` | Notification channels such as Slack, Discord, or HTTP |

Documented window/interval units include seconds, minutes, hours, days, and weeks.

### 6.2. Scheduled Threshold Check

Example monitoring average CPU and maximum memory:

~~~bash
influxdb3 create trigger \
  --database monitoring \
  --path "gh:influxdata/threshold_deadman_checks/threshold_deadman_checks_plugin.py" \
  --trigger-spec "every:5m" \
  --trigger-arguments "measurement=system_metrics,senders=slack,field_aggregation_values='cpu_usage:avg@>=80-WARN cpu_usage:avg@>=95-ERROR memory_usage:max@>=90-WARN',window=5min,interval=1min,trigger_count=3,slack_webhook_url=$SLACK_WEBHOOK_URL" \
  system_threshold_monitor

influxdb3 enable trigger \
  --database monitoring \
  system_threshold_monitor
~~~

How to read this configuration:
- Trigger runs every 5 minutes.
- Plugin inspects data in a 5-minute window.
- `DATE_BIN` slices data into 1-minute intervals.
- CPU mean >= 80 emits WARN; >= 95 emits ERROR.
- Memory max >= 90 emits WARN.
- `trigger_count = 3` requires consecutive breaches per row identifier.

In scheduled mode, threshold checks count consecutive breaching bins, including bins within the same scheduled run. Therefore, `trigger_count = 3` cannot always be interpreted as "3 runs" or "15 minutes." Calculate according to actual `interval` and `window`.

### 6.3. Real-Time Threshold on Data Writes

To evaluate immediately upon data writes:

~~~bash
influxdb3 create trigger \
  --database applications \
  --path "gh:influxdata/threshold_deadman_checks/threshold_deadman_checks_plugin.py" \
  --trigger-spec "all_tables" \
  --trigger-arguments "measurement=response_times,field_conditions=latency>500-WARN:latency>1000-ERROR:error_rate>0.05-CRITICAL,senders=slack,trigger_count=2,slack_webhook_url=$SLACK_WEBHOOK_URL" \
  app_performance_monitor

influxdb3 enable trigger \
  --database applications \
  app_performance_monitor
~~~

The `all_tables` trigger fires on write events. `trigger_count = 2` requires two consecutive matches per row identifier. This is a match count, not a fixed duration if write cadence fluctuates.

### 6.4. Scheduled Deadman Check

Example expecting heartbeats every minute, alerting when data stops:

~~~bash
influxdb3 create trigger \
  --database sensors \
  --path "gh:influxdata/threshold_deadman_checks/threshold_deadman_checks_plugin.py" \
  --trigger-spec "every:5m" \
  --trigger-arguments "measurement=heartbeat,senders=slack,window=5min,deadman_check=true,trigger_count=2,slack_webhook_url=$SLACK_WEBHOOK_URL" \
  heartbeat_deadman

influxdb3 enable trigger \
  --database sensors \
  heartbeat_deadman
~~~

In this configuration:
- A scheduled run executes every 5 minutes.
- The plugin checks data inside a 5-minute window.
- `deadman_check` enables data-absence detection.
- `trigger_count = 2` requires two consecutive runs seeing no data before alerting.

Actual detection time is approximately twice the run cadence plus window and scheduler delays. Do not treat this as a second-accurate deadline.

### 6.5. State Change Plugin: Duration-Based Thresholds

The official State Change plugin supports `field_thresholds` by count or duration when processing data writes.

Example monitoring field `status` remaining `error` for 5 minutes:

~~~bash
influxdb3 create trigger \
  --database applications \
  --path "gh:influxdata/state_change/state_change_check_plugin.py" \
  --trigger-spec "all_tables" \
  --trigger-arguments "measurement=app_health,field_thresholds=status:error:5min,senders=slack,slack_webhook_url=$SLACK_WEBHOOK_URL" \
  app_status_error_5m

influxdb3 enable trigger \
  --database applications \
  app_status_error_5m
~~~

Time-based threshold format in the plugin is `field:value:duration`. For instance, `status:error:5min` tracks field `status` holding value `error` for 5 minutes per plugin semantics.

The plugin also supports count-based thresholds. For example, `temp:30:10` expresses `temp` staying at 30 across 10 consecutive writes per plugin format. Do not replace duration with counts when write rates are unstable.

Documented duration units include microsecond, millisecond, second, minute, hour, day, and week.

State Change triggers running in `all_tables` mode execute on data writes. Consequently, the plugin's duration threshold evaluates state when new records arrive; if the stream stops writing altogether, no new write triggers the next evaluation. Pair it with a scheduled Deadman Check if silent devices must also be caught.

### 6.6. State Change Stability and Flapping

The State Change plugin provides:
- `state_change_window`: number of recent values used to evaluate stability.
- `state_change_count`: number of state changes inside the stability window that suppresses notifications.

Stability checks operate only when `state_change_window >= 2`. The default of 1 disables this filter. For example, `state_change_window = 5` and `state_change_count = 3` suppresses notifications when the window experiences 3 changes—allowing two flips before suppression.

Do not use stability filtering as a substitute for duration persistence. Duration verifies a state held long enough; stability filtering suppresses noise from rapid back-and-forth transitions.

### 6.7. Installation and Notification Delivery on InfluxDB 3

These plugins require:
- InfluxDB 3 Core/Enterprise with Processing Engine enabled.
- Plugin directory configured when starting the server.
- Required Python packages installed for the plugins.
- Notification Sender/Notifier plugin when sending to Slack, Discord, HTTP, SMS, or WhatsApp.

Example installing dependencies for Threshold Deadman Checks and Notifier in InfluxDB 3 Core:

~~~bash
influxdb3 install package "influxdata-plugin-utils>=0.3.0"
influxdb3 install package requests
influxdb3 install package httpx
~~~

SMS/WhatsApp plugins via Twilio require the `twilio` package and corresponding credentials. Verify exact package names and requirements against the deployed plugin version.

Threshold Deadman Checks and State Change plugins dispatch via notifier channels. Never assume enabling a trigger guarantees message delivery; verify the notifier plugin, webhooks, credentials, and plugin logs.

Never hard-code webhook tokens/credentials in configuration files or source control. Use environment variables/secret managers and least-privilege tokens.

---

## 7. InfluxDB 1.x: Kapacitor

InfluxDB 1.x commonly uses Kapacitor/TICKscript for stream/batch processing and alerting. Thresholds, persistence, and deadman checks run in Kapacitor; InfluxDB stores the time-series data.

### 7.1. `stateDuration` for Sustained States

Example detecting sustained low CPU idle:

~~~text
var cpu = stream
    |from()
        .measurement('cpu')
    |where(lambda: "cpu" == 'cpu-total')
    |groupBy('host')

cpu
    |stateDuration(lambda: "usage_idle" <= 10)
        .unit(1m)
    |alert()
        .warn(lambda: "state_duration" >= 1)
        .crit(lambda: "state_duration" >= 5)
        .stateChangesOnly()
        .slack()
~~~

Explanation:
- `stateDuration` creates a `state_duration` field.
- `unit(1m)` expresses duration in minutes.
- WARN when `idle <= 10%` lasts at least 1 minute.
- CRIT when the state lasts at least 5 minutes.
- `stateChangesOnly` emits events only when alert severity changes, reducing repeated notifications.

This example uses low `usage_idle` as a proxy for high busy CPU. If monitoring another field, adjust the predicate to match field semantics.

### 7.2. Throughput-Based Deadman

Kapacitor offers the `deadman(threshold, interval)` helper. It alerts when throughput drops below a point-count threshold within the inspection interval.

Documentation example:

~~~text
var data = stream
    |from()
        .measurement('cpu')

data
    |deadman(100.0, 10 s)
        .slack()
        .channel('#dead_tasks')
~~~

A threshold of 100 points/10 seconds is illustrative. In production, base it on the stream's normal minimum throughput. If merely detecting silence, set the threshold to match expected point counts per interval and test edge cases.

### 7.3. `stateDuration` Does Not Detect Missing Data

Kapacitor `StateDurationNode` only generates output when receiving points. If no new data arrives, it does not infer that the prior state continues and cannot advance duration.

Therefore:
- Use `stateDuration` to measure a state observed across incoming points.
- Use `deadman` to detect throughput drops or stopped streams.
- Combine both when needing both "sustained high CPU" and "agent stopped reporting" alerts.

Do not attempt to use `stateDuration` as a deadman check. Without points, `stateDuration` has no events to evaluate.

### 7.4. Preventing Notification Loops

Kapacitor `AlertNode` supports `stateChangesOnly()`. When enabled, events fire only when status transitions among OK/INFO/WARNING/CRITICAL. You can set `maxInterval` to still send reminders if an alert stays active past a given duration.

Distinction:
- `stateDuration` determines how long a condition must hold before qualifying for an alert.
- `stateChangesOnly` determines when to send events based on status transitions.
- `deadman` detects low throughput or stopped data.

---

## 8. Comparing Mechanisms Across Generations

| Requirement | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core/Enterprise |
| --- | --- | --- | --- |
| Instant threshold | Kapacitor `AlertNode` | UI Threshold Check or Flux `monitor.check` | Threshold Deadman Checks data-write trigger |
| Aggregated threshold | Kapacitor batch/stream pipeline | Threshold Check with aggregate interval | Threshold Deadman Checks scheduled trigger |
| Time-based persistence | Kapacitor `stateDuration` | Flux `stateDuration` | State Change plugin `field_thresholds` duration |
| Count-based persistence | Kapacitor `stateCount` or custom logic | Flux `stateCount`/custom task | `trigger_count` or count-based `field_thresholds` |
| Missing-data detection | Kapacitor `deadman` | UI Deadman Check or `monitor.deadman` | Threshold Deadman Checks `deadman_check` |
| Notification delivery | Kapacitor handlers | Notification endpoints/rules | Notifier plugin and sender channels |

Never copy configurations verbatim across generations:
- InfluxDB 1 uses TICKscript/Kapacitor.
- InfluxDB 2 uses Checks, Flux tasks, and its notification pipeline.
- InfluxDB 3 uses Processing Engine triggers/plugins; SQL/InfluxQL are the primary query languages, not v2 Flux Check UIs.

---

## 9. Choosing Parameters to Avoid False Positives and False Negatives

### 9.1. Sizing Windows Relative to Sample Intervals

Example for a sensor emitting every 60 seconds:
- A 1-minute window is too tight; a single delayed packet can trigger deadman.
- A 3–5 minute window tolerates a few delayed transmissions.
- A 30-minute window detects slowly and may miss rapid-incident SLAs.

Size windows based on:
- Actual sample interval.
- P95/P99 ingestion delay.
- Network packet loss rates.
- Sensor criticality.
- Acceptable detection latency for operations.

### 9.2. Aligning `trigger_count` with Cadence

If a scheduled trigger runs every 5 minutes and deadman requires two empty runs, detection time is near 10 minutes plus scheduler/window delays.

If `trigger_count = 3` on a scheduled threshold with a 1-minute aggregation interval, the plugin may count three consecutive violating bins inside a single run. Do not multiply `trigger_count` by the 5-minute trigger schedule in that scenario.

Read the plugin's exact semantics before converting counts into elapsed time.

### 9.3. Using Offsets for Late Data

If Telegraf sends every minute but can lag by 20 seconds:
- check interval: 1 minute.
- offset: 20–30 seconds.
- query range must align with execution time and window.

In InfluxDB 2, offset must be shorter than the check interval. Offset delays the task so late data can arrive; it does not shift the queried time range.

In InfluxDB 3 scheduled triggers, align window and schedule to ingest arrival times; if a plugin lacks a dedicated trigger offset, build the late-data allowance into the window/cadence and test it.

### 9.4. Hysteresis and Recovery

An alert must have explicit recovery criteria:
- CRIT activates at >= 95%.
- CRIT clears below 90%.
- WARN activates at >= 80%.
- WARN clears below 75%.

If a plugin supports only one predicate, create separate levels or states; avoid creating duplicate overlapping rules without deduplication.

### 9.5. Grouping by Tags

Deadman must evaluate the exact series being monitored:
- Group by `host`/`device_id`.
- Retain `site`/`service` tags for notification routing.
- Do not group too broadly, which hides single-device failures.
- Do not pull unnecessary high-cardinality tags into alert identity/state.

Merging all hosts into one group lets a single reporting host mask another host going silent.

---

## 10. Designing Notifications and Recovery States

### 10.1. Messages Must Enable Action

A good notification should include:
- Check name.
- Severity.
- Host/device/service/site.
- Current value.
- Threshold.
- Duration or violation count.
- Start/evaluation timestamp.
- Link to dashboard or runbook.

Example:

~~~text
[CRIT] Sustained High CPU
Host: app-01
Value: 97.4%
Threshold: 95%
Duration: 5 minutes
Started: 2026-12-07T08:15:00Z
Action: inspect process load and request queue
~~~

For deadman:

~~~text
[CRIT] Heartbeat Lost
Device: sensor-17
Site: warehouse-a
Expected cadence: 60 seconds
No data received for: 5 minutes
Action: check power, network, and Telegraf agent
~~~

### 10.2. Separating Alerts and Recovery

A rule should distinguish states:
- OK.
- WARN.
- CRIT.
- RECOVERED or transition back to OK.

When data returns, deadman must return to alive status. When metrics fall below the recovery threshold, thresholds must transition back to OK/lower WARN.

If a notification pipeline sends only failure states without recovery notices, responders may continue investigating an already resolved incident.

### 10.3. Preventing Notification Storms

Reduce repeated alerts via:
- `stateChangesOnly` or equivalent deduplication.
- Grouping alerts by service/site.
- Rate-limiting notifications per interval.
- Hysteresis.
- Persistence duration.
- Severity routing: WARN to watch channels, CRIT to on-call paging.
- Repeat interval when incidents remain unresolved.

Do not inflate `trigger_count` solely to curb notifications; doing so can push incident detection beyond your SLA.

---

## 11. Testing Alerts

An alert configuration is not finished merely because the trigger was created. Test inputs, statuses, notifications, and recovery.

### 11.1. Testing Thresholds

1. Write normal values.
2. Write a spike shorter than the persistence duration.
3. Verify CRIT does not fire if persistence is required.
4. Write values exceeding the threshold long enough.
5. Verify expected severity and message.
6. Drop values below the recovery threshold.
7. Verify recovery status.

### 11.2. Testing Deadman

1. Send heartbeats at normal cadence.
2. Verify healthy status.
3. Stop the agent or cut the data stream in staging.
4. Wait past the deadman window/`for` duration.
5. Verify the alert fires.
6. Restore the agent.
7. Verify recovery status.

### 11.3. Testing Late Data

1. Create a point timestamped in the previous window but send it late.
2. Verify whether the check runs before the point arrives.
3. Tune offset/window.
4. Verify no false deadman alert fires under normal network latency.

### 11.4. Testing Flapping

Write values oscillating around the threshold:
- 79.9%.
- 80.1%.
- 79.8%.
- 80.2%.

Verify hysteresis and state-change suppression. If alerts toggle rapidly, widen the recovery gap or persistence duration.

### 11.5. Testing Devices That Have Never Reported

Create a `device_id` in inventory that never writes a heartbeat. Confirm the system catches the missing device; deadman relying solely on previously seen series may miss this case.

---

## 12. Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Threshold alerts immediately on one spike | Missing persistence or aggregation window too short | Use appropriate duration/count |
| Alert arrives later than expected | Large evaluation cadence, offset, or `trigger_count` | Recalculate total latency budget |
| Deadman fails to alert when host shuts down | Query has no group for that host or inventory not tracked | Maintain expected-host list/heartbeat |
| Deadman alerts while device is still running | Late data, offset too short, or skewed clock | Sync clocks and increase late-data allowance |
| Fails to alert when field is 0 | Check confuses zero with missing data | Use dedicated heartbeats and deadman |
| Alert repeats every cycle | Missing state-change suppression or dedup | Use `stateChangesOnly`, dedup, or repeat intervals |
| Threshold never recovers | Missing OK predicate or recovery threshold | Define explicit recovery criteria |
| Multiple hosts merged into one alert | Incorrect grouping/tag set | Group by `host`/`device` |
| v3 trigger created but sends no Slack | Notifier plugin missing/disabled or wrong webhook | Check Processing Engine, plugin logs, and channel config |
| v3 `threshold_count` mismatches elapsed time | Confusing scheduled runs with `DATE_BIN` intervals | Review `trigger_count` and `interval` semantics |
| Kapacitor `stateDuration` stops alerting on data loss | `StateDuration` only evaluates incoming points | Pair with `deadman` |
| Flux `stateDuration` computes overly long durations | Large timestamp gaps due to dropped samples | Check cadence and combine with `deadman` |

---

## 13. Hands-On Exercise: 5-Minute High CPU and 5-Minute Heartbeat Loss

Assume:
- Host `app-01` sends CPU metrics every 30 seconds.
- Device `sensor-17` sends heartbeats every 60 seconds.
- WARN CPU when > 80%.
- CRIT CPU when > 95% for 5 minutes.
- Deadman when sensor stops sending heartbeats for 5 minutes.
- Recovery CPU when < 75%.

### Step 1 — Verify Input Data

Ensure the CPU measurement has tag `host` and numeric fields. Heartbeat has `device_id`/`site` tags and field `alive`.

~~~text
cpu,host=app-01 usage_user=82.5,cpu=cpu-total
heartbeat,device_id=sensor-17,site=warehouse-a alive=1i
~~~

### Step 2 — Pick Evaluation Cadence

- CPU sample interval: 30 seconds.
- CPU evaluation: 1 minute.
- CPU persistence: 5 minutes.
- Heartbeat interval: 60 seconds.
- Deadman window: 5 minutes.
- Late-data offset: determined from measured ingestion latency.

### Step 3 — Select Engine by Server Version

- InfluxDB 1.x: Kapacitor `stateDuration` for CPU, `deadman` for heartbeat.
- InfluxDB 2.x: Flux `stateDuration`/custom check for CPU, Deadman Check for heartbeat.
- InfluxDB 3: State Change plugin duration threshold for suitable fields/states, Threshold Deadman Checks for scheduled aggregation and missing data.

### Step 4 — Verify Severity and Recovery

Drive CPU to 82%, then 97% continuously for 5 minutes. Confirm WARN/CRIT fire accurately. Drop CPU to 70% and verify recovery.

### Step 5 — Stop Heartbeat

Stop sending heartbeats for `sensor-17` in staging. Verify deadman alerts after the configured timeframe. Resume heartbeats and verify recovery.

### Step 6 — Inspect Logs and History

- Inspect check statuses.
- Inspect notification history or trigger logs.
- Confirm `host`/`device` tags are accurate.
- Compare alert time against point timestamp and ingest time.

### Completion Criteria

- [ ] Distinguished threshold, persistence, and deadman.
- [ ] Selected the right measurement, field, and tag set.
- [ ] Used aggregation suited to the metric type.
- [ ] Calculated total latency from cadence, window, offset, and persistence.
- [ ] Designed WARN/CRIT and recovery/hysteresis.
- [ ] Understand UI thresholds and Deadman Check in InfluxDB 2.
- [ ] Understand `stateDuration` and `monitor.deadman` in Flux.
- [ ] Understand State Change and Threshold Deadman Checks plugins in InfluxDB 3.
- [ ] Understand Kapacitor `stateDuration` and `deadman` in InfluxDB 1.x.
- [ ] Distinguished count-based from time-based thresholds.
- [ ] Distinguished value 0 from missing records.
- [ ] Detect never-seen devices via inventory/expected series.
- [ ] Checked late data and offsets.
- [ ] Tested threshold, recovery, deadman, and flapping.

---

## 14. Production Checklist

### Thresholds and Persistence

- [ ] Measurement/field/tag set is accurate.
- [ ] Aggregation window fits the data.
- [ ] WARN/CRIT severities are clearly defined.
- [ ] Persistence uses duration or count with accurate semantics.
- [ ] Never interpret `trigger_count` as elapsed time when cadence varies.
- [ ] Recovery threshold or OK status exists.
- [ ] Hysteresis/debounce is configured for oscillating metrics.

### Missing Data

- [ ] Dedicated heartbeat or liveness signal exists.
- [ ] Deadman window exceeds normal latency.
- [ ] Offset/late-data allowance is configured appropriately.
- [ ] Grouped cleanly by `host`/`device`/`site`.
- [ ] Inventory detects series that have never reported.
- [ ] Zero is distinguished from missing records.
- [ ] Maintenance schedules/off-hours are accounted for.

### Notifications and Operations

- [ ] Notification endpoints/channels are tested.
- [ ] Messages include host/device, severity, value, threshold, and duration.
- [ ] Recovery notifications are configured.
- [ ] State-change suppression/dedup is active.
- [ ] Logs/history exist for troubleshooting.
- [ ] Tested false positives, false negatives, late data, and flapping.
- [ ] Verified version/server generation and plugin/task compatibility.

**Key Takeaway:** Threshold answers "did the value cross a limit"; persistence answers "did the condition last long enough"; deadman answers "is data still arriving." These three questions need distinct logic. Always compute latency from cadence, window, offset, and persistence; and use heartbeats/inventory to detect missing data rather than inferring silence from absent field records.

## Official References

1. [InfluxDB OSS v2 — Create checks](https://docs.influxdata.com/influxdb/v2/monitor-alert/checks/create/) — threshold/deadman checks, schedule, offset, deadman duration, and statuses.
2. [InfluxDB OSS v2 — Monitor data and send alerts](https://docs.influxdata.com/influxdb/v2/monitor-alert/) — check, statuses, notification rules, and endpoints pipeline.
3. [InfluxDB OSS v2 — Create notification rules](https://docs.influxdata.com/influxdb/v2/monitor-alert/notification-rules/create/) — Schedule Every, Offset, status, and tag conditions.
4. [Flux — stateDuration()](https://docs.influxdata.com/influxdb/v2/query-data/flux/monitor-states/) — computing duration of consecutive states.
5. [Flux — monitor.deadman()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/monitor/deadman/) — detecting groups that stop sending data.
6. [Flux — monitor.check()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/check/) — severity, status message, and saving check status.
7. [Flux — monitor.stateChangesOnly()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/statechangesonly/) — retaining records representing state changes.
8. [InfluxDB 3 Core — Threshold Deadman Checks plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/threshold-deadman-checks/) — scheduled/data-write thresholds, `DATE_BIN`, `trigger_count`, and `deadman_check`.
9. [InfluxDB 3 Core — State Change plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/state-change/) — count-based and duration-based field thresholds.
10. [InfluxDB 3 Core — Notifier plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/notifier/) — Slack, Discord, HTTP, SMS, WhatsApp, and notification dispatch.
11. [Kapacitor — StateDurationNode](https://docs.influxdata.com/kapacitor/v1/nodes/state_duration_node/) — state duration and behavior when points stop arriving.
12. [Kapacitor — AlertNode](https://docs.influxdata.com/kapacitor/v1/reference/nodes/alert_node/) — severity, handlers, `stateChangesOnly`, and recovery events.