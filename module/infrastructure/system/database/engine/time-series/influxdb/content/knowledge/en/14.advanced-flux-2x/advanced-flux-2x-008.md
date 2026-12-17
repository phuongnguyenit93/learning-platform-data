# stateDuration(), stateCount(), and State Analysis

> **Chapter:** Advanced Flux (2.x). **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. This lesson uses Flux to analyze consecutive state sequences in metrics and events: whether a device is normal or alerting, a door is open or closed, a service is healthy or failed, or a machine is idle or busy. It focuses on two questions: how long has a state persisted, and for how many consecutive records has that state appeared?

In time-series data, a single isolated value is often insufficient to understand operational health. A server reporting `critical` once may be a brief spike; a server reporting `critical` for 10 consecutive samples or across 5 minutes is a different signal. `stateCount()` counts consecutive records satisfying a condition, whereas `stateDuration()` sums the elapsed time across consecutive records satisfying a condition.

Both functions operate per Flux table. Therefore, you must identify the target device/entity properly via the group key and sort records chronologically before analyzing state. Mixing multiple devices into one table, or filtering out rows representing state transitions, can yield wrong results even when syntax is valid.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Express a state as a predicate returning `true` or `false` for each record.
2. Distinguish consecutive record count from consecutive state duration.
3. Use `stateCount()` to count consecutive measurements matching a condition.
4. Use `stateDuration()` to compute accumulated time across records matching a condition.
5. Use `stateTracking()` when both count and duration are needed in the same pipeline.
6. Partition streams by device/host, sort by timestamp, and avoid mixing states across entities.
7. Identify the impact of missing data, irregular sampling intervals, `range()` boundaries, and predicate errors.
8. Use results to detect sustained incidents, consecutive failed checks, and time spent by a device in a given state.

## 2. State Analysis in Time Series

### 2.1. State is a per-record condition

A state is defined by a predicate `fn`. The predicate receives the current record `r` and returns a boolean.

High-temperature state example:

~~~flux
fn: (r) => r._value >= 85.0
~~~

Machine busy state example:

~~~flux
fn: (r) => r.machine_state == "busy"
~~~

Failed service state example:

~~~flux
fn: (r) => r.health == "failed"
~~~

Each record is classified as:

- `true`: the record belongs to the tracked state.
- `false`: the record does not belong to that state; the consecutive streak is reset.
- Predicate evaluation error: the record may be dropped from output and will not update the counter/state.

The predicate can inspect fields, tags, or multiple columns in the record. With long-format InfluxDB data, filter to the right measurement and field first, then evaluate `_value`.

### 2.2. Operational example

Suppose a system checks the health of three servers every minute. The `state` field takes values `healthy`, `warning`, and `critical`.

| Time | Host | State |
| --- | --- | --- |
| 10:00 | api-01 | healthy |
| 10:01 | api-01 | critical |
| 10:02 | api-01 | critical |
| 10:03 | api-01 | critical |
| 10:04 | api-01 | healthy |

Two perspectives:

- **By check count:** `api-01` has three consecutive `critical` records.
- **By elapsed time:** from the first critical record at 10:01 to the subsequent critical record at 10:03, the state was observed consecutively over 2 minutes.

To alert when at least three consecutive critical checks occur, use state count. To alert when critical persists for at least 120 seconds, use state duration. The two conditions can produce different results when sampling intervals are irregular.

### 2.3. Distinguishing state, transition, and event

`stateCount()` and `stateDuration()` do not directly count state transitions. They track streaks of records satisfying a predicate.

Example sequence:

~~~text
healthy -> critical -> critical -> critical -> healthy -> critical
~~~

The predicate `state == "critical"` produces the boolean sequence:

~~~text
false -> true -> true -> true -> false -> true
~~~

Count results:

~~~text
-1 -> 1 -> 2 -> 3 -> -1 -> 1
~~~

Duration results (unit depends on configuration):

~~~text
-1 -> 0 -> +delta -> +delta -> -1 -> 0
~~~

If the goal is counting how many times the state transitioned from `healthy` to `critical`, perform transition analysis (e.g., comparing current state against previous state). Never interpret the total number of records with `stateCount > 0` as the number of state transitions.

## 3. Comparing stateDuration(), stateCount(), and stateTracking()

### 3.1. Comparison table

| Function | Measures | First `true` record | Consecutive `true` records | `false` record |
| --- | --- | ---: | --- | ---: |
| `stateCount()` | Consecutive record count | 1 | Increments by 1 per record | -1 and resets |
| `stateDuration()` | Accumulated time | 0 | Adds time delta between current and previous record | -1 and resets |
| `stateTracking()` | Count and duration together | Count = 1, duration = 0 | Updates both | Both = -1 |

The `-1` values are sentinels meaning the current record does not belong to the tracked state. They are not negative counts or negative durations in business terms. When feeding results into dashboards or alerts, treat `-1` as "not in this state".

### 3.2. When to choose which function?

- Use `stateCount()` when consecutive check count matters more than elapsed time, such as 3 consecutive failed probes.
- Use `stateDuration()` when consecutive duration of a state is needed, such as a device remaining `critical` for at least 5 minutes.
- Use `stateTracking()` when one pipeline needs both sample count and duration columns to compare "how many samples" alongside "how much time".
- Use a separate transition query when you need event start/end timestamps or counts of transitions from value A to value B.

### 3.3. Note on stateDuration() support in InfluxDB

Flux documentation currently contains an inconsistency you should know before deploying:

- The **InfluxDB OSS v2 Monitor states** guide still shows examples using `stateDuration()`.
- However, the `stateDuration()` function reference page explicitly notes that no InfluxDB version supports this function.

Therefore, never assume that because a function exists in the Flux standard library it is loaded in every InfluxDB OSS 2.x build. Run a smoke test on your exact target server build before deploying to production. If the runtime reports the function as missing or unsupported, check `stateTracking()` as a combined count/duration alternative; it has its own parameters and is documented in the Flux reference. `stateCount()` has dedicated support listing InfluxDB OSS versions.

This lesson still explains `stateDuration()` so you understand state-duration semantics and can read existing Flux pipelines; operational examples include `stateTracking()` alternatives for verifiable execution.

## 4. stateCount(): Counting Consecutive Records in a State

### 4.1. Syntax and parameters

~~~flux
data
    |> stateCount(
        fn: (r) => r._value == "critical",
        column: "critical_count",
    )
~~~

| Parameter | Meaning | Default |
| --- | --- | --- |
| `fn` | Predicate determining whether a record belongs to the state | Required |
| `column` | Name of the new column holding the consecutive count | `"stateCount"` |
| `tables` | Input stream | Piped in |

`stateCount()` takes no time parameters. It increments per consecutive record matching the predicate, not per elapsed second between records.

### 4.2. Example: counting three consecutive failed probes

~~~flux
from(bucket: "ops")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "service_health" and
        r._field == "state"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateCount(
        fn: (r) => r._value == "failed",
        column: "failed_checks",
    )
~~~

Each host gets its own table. When a host's record is `failed`, `failed_checks` takes 1, 2, 3... When a record switches to `healthy` or another state, the column receives -1 and the consecutive `failed` streak resets.

Filtering by measurement and field beforehand is necessary. However, do not filter specifically for `_value == "failed"` before `stateCount()`, because doing so removes `healthy`/`warning` records and prevents the function from seeing reset points.

### 4.3. Example output

| _time | _value (state) | failed_checks |
| --- | --- | ---: |
| 10:00 | healthy | -1 |
| 10:01 | failed | 1 |
| 10:02 | failed | 2 |
| 10:03 | failed | 3 |
| 10:04 | healthy | -1 |
| 10:05 | failed | 1 |
| 10:06 | failed | 2 |

You can filter the output for checks meeting a threshold:

~~~flux
data
    |> stateCount(
        fn: (r) => r._value == "failed",
        column: "failed_checks",
    )
    |> filter(fn: (r) => r.failed_checks >= 3)
~~~

The result retains only `failed` records from the third consecutive occurrence onward. If you want to fire a single alert right when the threshold is crossed, add a step detecting the transition of `failed_checks` from below 3 to 3; otherwise, the query emits every subsequent record in the same outage.

### 4.4. stateCount counts records, not time

Whether two consecutive `failed` checks are 10 seconds apart or 10 minutes apart, `stateCount()` increments by 1 each time. Thus, three consecutive failures do not automatically equate to three continuous minutes of failure.

Use counts when the source emits on a steady cadence and observation count is the rule. If sampling intervals vary or lag, also inspect elapsed time between records to avoid mistaking consecutive counts for duration.

## 5. stateDuration(): Accumulating Time Across Consecutive Matching Records

### 5.1. Syntax and parameters

~~~flux
data
    |> stateDuration(
        fn: (r) => r._value == "critical",
        column: "critical_seconds",
        unit: 1s,
        timeColumn: "_time",
    )
~~~

| Parameter | Meaning | Default |
| --- | --- | --- |
| `fn` | Predicate defining the state | Required |
| `column` | Integer column storing duration in `unit` | `"stateDuration"` |
| `timeColumn` | Time column used to compute spacing between records | `"_time"` |
| `unit` | Time unit of the output | `1s` |
| `tables` | Input stream | Piped in |

Common units: `1ms`, `1s`, `1m`, `1h`, `1d`. The output is an integer in the chosen `unit`. For example, `unit: 1s` returns seconds; `unit: 1m` returns minutes.

### 5.2. How duration is calculated

Across consecutive records matching the predicate:

1. The first `true` record receives 0 because there is no prior record in the same state from which to compute a delta.
2. The next `true` record adds the elapsed time since the previous record's timestamp.
3. Each subsequent `true` record continues adding the delta between adjacent timestamps.
4. A `false` record receives -1 and resets the accumulator.
5. When the state resumes after a `false` record, the first `true` record of the new streak again receives 0.

Example with 1-minute sampling:

| Time | State | critical_seconds |
| --- | --- | ---: |
| 10:00 | healthy | -1 |
| 10:01 | critical | 0 |
| 10:02 | critical | 60 |
| 10:03 | critical | 120 |
| 10:04 | healthy | -1 |
| 10:05 | critical | 0 |

At 10:03, two minutes have elapsed between the first `critical` record and the current `critical` record. The value 120 is not total critical time for the whole day; it is only the accumulated duration within the current consecutive streak inside the queried record set.

### 5.3. Example: finding devices continuously overheating

If `temperature_c` is numeric, the predicate can evaluate a threshold:

~~~flux
from(bucket: "factory")
    |> range(start: -2h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "temperature_c"
    )
    |> group(columns: ["device_id"])
    |> sort(columns: ["_time"])
    |> stateDuration(
        fn: (r) => r._value >= 85.0,
        column: "overheat_seconds",
        unit: 1s,
    )
    |> filter(fn: (r) => r.overheat_seconds >= 300)
~~~

This pipeline finds records where consecutive observations at or above 85°C have accumulated at least 300 seconds. On runtimes that do not support `stateDuration()`, replace it with `stateTracking()` using `durationColumn` and `durationUnit`.

### 5.4. Duration is not exact event duration if sampling is sparse

Suppose a sensor reports `critical` at 10:00 and next reports `critical` at 10:10. `stateDuration()` adds 600 seconds between those two records. This assumes the state remained unchanged throughout that entire span.

If the sensor actually recovered to `healthy` at 10:02 and went `critical` again at 10:09, two samples alone cannot reveal the intermediate transitions. The 600-second figure is an inferred duration across two observations, not proof of uninterrupted state.

For SLA or audit requirements needing exact transition timestamps, collect full state-transition events or increase sampling frequency. Never claim higher precision from state duration than the source data provides.

## 6. stateTracking(): Computing Count and Duration in One Pipeline

### 6.1. When to use it?

`stateTracking()` tracks both consecutive record count and consecutive duration matching a predicate. It is useful when you need to check simultaneously:

- How many consecutive probes failed?
- How many seconds has the failure streak lasted?
- Have both the sample count and duration thresholds been met for alerting?

### 6.2. Syntax

~~~flux
data
    |> stateTracking(
        fn: (r) => r._value == "critical",
        countColumn: "critical_samples",
        durationColumn: "critical_seconds",
        durationUnit: 1s,
        timeColumn: "_time",
    )
~~~

| Parameter | Meaning |
| --- | --- |
| `fn` | Predicate defining the state |
| `countColumn` | Name of column holding consecutive record count; omit if count is not needed |
| `durationColumn` | Name of column holding duration; omit if duration is not needed |
| `durationUnit` | Duration unit, default `1s` |
| `timeColumn` | Time column used to compute deltas, default `_time` |

If only `countColumn` is specified, only count is produced. If only `durationColumn` is specified, only duration is produced. When the predicate evaluates to `false`, the declared count/duration columns receive -1.

### 6.3. Combined alerting example

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "service_health" and
        r._field == "state"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateTracking(
        fn: (r) => r._value == "critical",
        countColumn: "critical_samples",
        durationColumn: "critical_seconds",
        durationUnit: 1s,
    )
    |> filter(fn: (r) =>
        r.critical_samples >= 3 and
        r.critical_seconds >= 120
    )
~~~

A record passes the filter only when it has both at least three consecutive `critical` samples and a duration of at least 120 seconds. This prevents alerts from brief spikes or isolated error samples. Actual thresholds should match collection intervals and operational requirements.


## 7. Group Key and Chronological Order Determine Results

### 7.1. Compute separately per device

State functions run per input table. If a stream contains multiple hosts, group by the identifying key of the entity being tracked:

~~~flux
data
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateCount(fn: (r) => r.state == "failed")
~~~

If a host runs multiple independent services, use `["host", "service"]`. If a sensor has multiple channels, group by `["device_id", "sensor_id"]`. Never group solely by `host` if multiple independent state streaks would be interleaved.

### 7.2. Sort ascending by timestamp

`stateDuration()` needs time deltas between records; `stateCount()` needs record order to identify consecutive streaks. Always sort ascending by time:

~~~flux
data
    |> group(columns: ["device_id"])
    |> sort(columns: ["_time"])
    |> stateTracking(
        fn: (r) => r.state == "busy",
        countColumn: "busy_samples",
        durationColumn: "busy_seconds",
        durationUnit: 1s,
    )
~~~

If sorted descending, newer records precede older ones; streaks and delta calculations will no longer reflect forward chronological progression. If you call `group()` after sorting, re-sort afterward because altering the group key can change row order.

### 7.3. Do not filter out records representing other states

The following is wrong if the goal is resetting a `critical` streak when the device returns to `healthy`:

~~~flux
data
    |> filter(fn: (r) => r.state == "critical")
    |> stateCount(fn: (r) => r.state == "critical")
~~~

The filter drops all `healthy`/`warning` records. The state function sees only remaining `critical` records and may treat them as one unbroken streak even when other states occurred in between.

The right approach is filtering only by measurement, device, field, and time range; keep all state values and let the state function's predicate determine `true`/`false`:

~~~flux
data
    |> filter(fn: (r) => r._measurement == "machine_health")
    |> group(columns: ["device_id"])
    |> sort(columns: ["_time"])
    |> stateCount(fn: (r) => r.state == "critical")
~~~

With long-format line protocol, if `state` is stored in a dedicated field, filter for that `_field` without filtering `_value` to the target state prior to calling the function.

## 8. Hands-On Dataset: Two API Servers

### 8.1. Input data

We track service health for two hosts. Host `api-01` has a two-minute sampling gap between 00:02 and 00:04; `api-02` has a two-minute gap between 00:03 and 00:05.

| Time UTC | host | state |
| --- | --- | --- |
| 2025-01-01 00:00 | api-01 | healthy |
| 2025-01-01 00:01 | api-01 | critical |
| 2025-01-01 00:02 | api-01 | critical |
| 2025-01-01 00:04 | api-01 | critical |
| 2025-01-01 00:05 | api-01 | healthy |
| 2025-01-01 00:06 | api-01 | critical |
| 2025-01-01 00:00 | api-02 | critical |
| 2025-01-01 00:01 | api-02 | critical |
| 2025-01-01 00:02 | api-02 | healthy |
| 2025-01-01 00:03 | api-02 | critical |
| 2025-01-01 00:05 | api-02 | critical |

### 8.2. Create the stream with array.from()

~~~flux
import "array"

sample = array.from(rows: [
    {_time: time(v: "2025-01-01T00:00:00Z"), host: "api-01", state: "healthy"},
    {_time: time(v: "2025-01-01T00:01:00Z"), host: "api-01", state: "critical"},
    {_time: time(v: "2025-01-01T00:02:00Z"), host: "api-01", state: "critical"},
    {_time: time(v: "2025-01-01T00:04:00Z"), host: "api-01", state: "critical"},
    {_time: time(v: "2025-01-01T00:05:00Z"), host: "api-01", state: "healthy"},
    {_time: time(v: "2025-01-01T00:06:00Z"), host: "api-01", state: "critical"},
    {_time: time(v: "2025-01-01T00:00:00Z"), host: "api-02", state: "critical"},
    {_time: time(v: "2025-01-01T00:01:00Z"), host: "api-02", state: "critical"},
    {_time: time(v: "2025-01-01T00:02:00Z"), host: "api-02", state: "healthy"},
    {_time: time(v: "2025-01-01T00:03:00Z"), host: "api-02", state: "critical"},
    {_time: time(v: "2025-01-01T00:05:00Z"), host: "api-02", state: "critical"},
])

sample
~~~

### 8.3. Run stateTracking()

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateTracking(
        fn: (r) => r.state == "critical",
        countColumn: "critical_samples",
        durationColumn: "critical_seconds",
        durationUnit: 1s,
    )
~~~

Expected output:

| host | _time | state | critical_samples | critical_seconds |
| --- | --- | --- | ---: | ---: |
| api-01 | 00:00 | healthy | -1 | -1 |
| api-01 | 00:01 | critical | 1 | 0 |
| api-01 | 00:02 | critical | 2 | 60 |
| api-01 | 00:04 | critical | 3 | 180 |
| api-01 | 00:05 | healthy | -1 | -1 |
| api-01 | 00:06 | critical | 1 | 0 |
| api-02 | 00:00 | critical | 1 | 0 |
| api-02 | 00:01 | critical | 2 | 60 |
| api-02 | 00:02 | healthy | -1 | -1 |
| api-02 | 00:03 | critical | 1 | 0 |
| api-02 | 00:05 | critical | 2 | 120 |

On `api-01`, the span from 00:02 to 00:04 is 120 seconds, so duration increases from 60 to 180. On `api-02`, the span from 00:03 to 00:05 is 120 seconds, so duration increases from 0 to 120. State functions use actual timestamps rather than assuming all samples are exactly one minute apart.

This result does not prove the state remained unchanged across the two-minute gap; it merely sums the delta between two observations that both satisfied the predicate.

### 8.4. Cross-checking stateCount() and stateDuration() individually

If the runtime supports both standalone functions:

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateCount(
        fn: (r) => r.state == "critical",
        column: "critical_samples",
    )
~~~

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateDuration(
        fn: (r) => r.state == "critical",
        column: "critical_seconds",
        unit: 1s,
    )
~~~

Both outputs should match the respective columns of `stateTracking()` when both functions exist in the runtime and process the exact same stream. This is also a smoke test for verifying support on your exact InfluxDB release before deploying to production.

## 9. Interpreting Results for Operational Analysis

### 9.1. Detecting failures by check count

Example: alert after three consecutive failed health checks:

~~~flux
data
    |> stateCount(
        fn: (r) => r.state == "failed",
        column: "failed_count",
    )
    |> filter(fn: (r) => r.failed_count >= 3)
~~~

Use when the source emits records reliably and business rules depend on failure count. If a probe runs every 30 seconds, three consecutive failures are three observations; do not automatically infer the incident lasted exactly 90 seconds.

### 9.2. Detecting prolonged critical states

Example: alert when `critical` is observed consecutively for at least 5 minutes:

~~~flux
data
    |> stateTracking(
        fn: (r) => r.state == "critical",
        countColumn: "critical_count",
        durationColumn: "critical_duration",
        durationUnit: 1s,
    )
    |> filter(fn: (r) => r.critical_duration >= 300)
~~~

If using `stateDuration()` instead, set `unit: 1s` and filter on the corresponding duration column. The 300-second threshold is an example; tune it based on SLOs, ingest cadence, and acceptable alert latency.

### 9.3. Tracking multiple states

To track `critical` and `warning` separately, you can add two independent pairs of columns:

~~~flux
data
    |> stateTracking(
        fn: (r) => r.state == "critical",
        countColumn: "critical_count",
        durationColumn: "critical_seconds",
        durationUnit: 1s,
    )
    |> stateTracking(
        fn: (r) => r.state == "warning",
        countColumn: "warning_count",
        durationColumn: "warning_seconds",
        durationUnit: 1s,
    )
~~~

When a record is `critical`, the critical columns hold count/duration while the warning columns hold -1. When a record is `warning`, the reverse happens. This suits tracking target states independently; it does not classify all states into a single event-transition log.

### 9.4. State duration differs from total daily duration

If a device has three separate `critical` episodes in a day, `stateDuration()` resets after each `false` record. It does not sum the durations of all three episodes into one number. To compute total critical time in a day, extract the final duration at the end of each episode and sum across episodes; never sum duration values across every record, as doing so double-counts earlier intervals.

For instance, an episode has durations 0, 60, 120, 180 seconds. Summing those values gives 360, whereas the episode duration was only 180 seconds. Select the last record of each run before summing across runs.

## 10. Limitations to Understand Before Using in Alerts or SLAs

### 10.1. range() cuts off history prior to the query window

If a query uses `range(start: -5m)` and the first record inside the window is already `critical`, `stateDuration()`/`stateTracking()` initializes duration to 0 and count to 1 at that record. The function cannot know that `critical` actually began 20 minutes before the window.

If you need the true elapsed duration of an ongoing state, query far enough back before the reporting boundary to capture the most recent state transition, or persist state/checkpoints in another system. Never interpret a duration starting at 0 inside a query window as meaning the state actually just began.

### 10.2. Absence of records does not mean state is false

When an agent stops sending data, there are no new records for the predicate to evaluate. State functions do not synthesize `false` rows during data loss. Consequently, a `true` streak can continue from the last observation before the outage to the next observation after recovery if the new record still satisfies the predicate.

To distinguish "still critical" from "sensor lost connectivity", monitor timestamp gaps or use dedicated deadman/stale-data checks. State duration is not a replacement for source freshness monitoring.

### 10.3. Irregular sampling intervals can overstate duration

`stateDuration` adds the delta between two adjacent `true` records. If a long gap sits between two records, the entire gap is added to duration. This is valid only under the assumption that state remained constant during the unmeasured period.

For critical machinery:
- Maintain a stable sampling schedule.
- Define a maximum gap threshold acceptable to the business.
- Detect stale sensors independently.
- Never treat duration inferred over a long gap as definitive proof that the state never changed.

### 10.4. Predicate errors drop records

If a predicate accesses a missing column or performs an invalid cast, evaluation can error. Errored records are skipped and do not reset state. Verify schema, field types, and column presence before running state functions.

If a field can be `null` or absent, write predicates defensively against the actual schema, and decide separately how to handle missing records. Never assume `null` automatically behaves like `false`.

### 10.5. Duplicate timestamps

Two records with identical timestamps still count as two separate records for `stateCount()`; count can increment by 1. For duration, the delta between two equal timestamps is 0, so duration does not increase. If duplicates occur due to source retries, counts can be inflated. Deduplicate at ingest or normalize before computing state.

### 10.6. Resets across tables and across query runs

State is tracked only within the current table and current stream. When a new query runs, functions do not persist running counters from previous runs. If state must accumulate across task runs or window boundaries, query sufficient history or persist results/checkpoints externally.

## 11. Testing and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Count is always 1 | Each table has only one `true` record; overly granular group key; `false` records interleaved | Inspect table count and group key; inspect state over time |
| Duration is always 0 | Each table has only one `true` record; duplicate timestamps; query cut off prior streak | Check timestamps and `range` |
| Count/duration never resets | Filter removed `false` or other-state records | Keep other state records in the stream |
| Duration jumps unexpectedly | Large sampling gap or missing data | Check gaps and freshness separately |
| One host affects another host | Group key lacks device identifier | Group by host/device/sensor |
| Output out of chronological order | Stream unsorted or sorted descending | Sort `_time` ascending after the last `group()` |
| Unrecognized function | Flux runtime/edition does not support the function | Check server build; try `stateTracking()` or `stateCount()` as appropriate |
| Alert fires repeatedly on every record past threshold | Query filters `count >= N` or `duration >= T` | Detect threshold crossing instead of emitting every subsequent record |

### Pre-production checklist

- [ ] Filtered to the right measurement, field, and devices.
- [ ] Did not filter out `false`/other-state records before the state function.
- [ ] Group key uniquely identifies a single state-tracking entity.
- [ ] Sorted ascending by time after the final `group()` step.
- [ ] Predicate tested against all possible data types and nulls.
- [ ] Count vs. duration thresholds aligned with ingest cadence.
- [ ] Verified whether `range` captures the true start of the state.
- [ ] Missing/stale data monitored independently of state.
- [ ] Smoke-tested the function on the exact target Flux/InfluxDB version.
- [ ] Verified output against hand-crafted state sequences with known answers.

## 12. Hands-On Lab: Analyzing Critical Streaks on Two Hosts

Run this lab using `sample` from Section 8.2.

### Step 1: verify records and order

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
~~~

Confirm there are two tables—one for `api-01` and one for `api-02`—with ascending timestamps in each table.

### Step 2: compute count

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateCount(
        fn: (r) => r.state == "critical",
        column: "critical_samples",
    )
~~~

Verify that `api-01` reaches a longest `critical` streak of three records, while `api-02` has two streaks of two records each.

### Step 3: compute duration

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateDuration(
        fn: (r) => r.state == "critical",
        column: "critical_seconds",
        unit: 1s,
    )
~~~

If the function is unavailable on your runtime, use `stateTracking` with corresponding `durationColumn` and `durationUnit`.

### Step 4: compute both simultaneously

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateTracking(
        fn: (r) => r.state == "critical",
        countColumn: "critical_samples",
        durationColumn: "critical_seconds",
        durationUnit: 1s,
    )
~~~

Compare against the output table in Section 8.3. Specifically inspect both two-minute gaps: `api-01` reaches 180 seconds at 00:04 and `api-02` reaches 120 seconds at 00:05.

### Step 5: filter episodes meeting thresholds

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateTracking(
        fn: (r) => r.state == "critical",
        countColumn: "critical_samples",
        durationColumn: "critical_seconds",
        durationUnit: 1s,
    )
    |> filter(fn: (r) =>
        r.critical_samples >= 3 and
        r.critical_seconds >= 120
    )
~~~

The output contains only `api-01` at 00:04 in the sample dataset. `api-01` reached three critical samples and 180 seconds duration; `api-02` did not reach three consecutive samples. To emit a single alert right at threshold crossing, add threshold-crossing detection logic.

## 13. Self-Check Exercises

### Exercise 1 — Counting a failed streak

A host has states in order: `healthy, failed, failed, failed, healthy, failed`. What is the `stateCount` output for predicate `failed`?

**Answer:** `-1, 1, 2, 3, -1, 1`. The `healthy` record resets the streak; the subsequent `failed` starts back at 1.

### Exercise 2 — Computing duration in real time

States are: `ok` at 00:00, `critical` at 00:01, `critical` at 00:03, `critical` at 00:04, `ok` at 00:05. With `unit: 1s`, what is the `critical` duration at each record?

**Answer:** `-1, 0, 120, 180, -1`. The 2-minute interval from 00:01 to 00:03 adds 120 seconds; the next interval adds 60 seconds.

### Exercise 3 — Are count and duration identical?

A sensor sends two `critical` records 15 minutes apart. By how much do `stateCount` and `stateDuration` increase?

**Answer:** `stateCount` increments from 1 to 2; `stateDuration` increases by 900 seconds if `unit: 1s`. Count counts records; duration measures timestamp spacing.

### Exercise 4 — Why keep healthy records?

A query filters only `state == "critical"` before calling `stateCount`. Later the sensor emits `healthy` and then `critical`. Why might the count fail to reset?

**Answer:** The `healthy` record was removed by the filter. The state function never sees a `false` record to trigger a reset, so the two `critical` records straddling `healthy` get treated as consecutive.

### Exercise 5 — Multiple hosts in the same stream

There are 2 hosts, each with two consecutive `critical` records. If you do not group by host, what can happen?

**Answer:** The state function can process records in one shared table in combined order, causing one host's streak to affect the other's. Group by host identity before computing state.

### Exercise 6 — Query starts mid-incident

A host has been `critical` since 09:50. A query starts at 10:00 and the first record in the query is still `critical`. `stateDuration` returns 0 on that first record. Why?

**Answer:** The function has no preceding record inside the current stream from which to compute a delta. Query earlier history prior to 10:00 or pull state boundaries from an external checkpoint.

### Exercise 7 — Missing data

A sensor reports `critical` at 10:00, sends nothing for 20 minutes, then reports `critical` at 10:20. Can you conclude the sensor was continuously `critical` for 20 minutes?

**Answer:** No. `stateDuration` can add 1,200 seconds between the two `true` records, but a gap does not prove the state remained unchanged. Monitor freshness separately or collect full transition events.

### Exercise 8 — Choosing the right function

Requirement A: alert after three consecutive failed checks. Requirement B: alert when an error state persists for at least 5 minutes. Which functions do you choose?

**Answer:** Use `stateCount` for A; use `stateDuration` or `stateTracking` with `durationColumn` for B. If both conditions are required together, use `stateTracking` to generate both count and duration.

## 14. Key Takeaways

- Predicate `fn` defines whether each record belongs to the tracked state.
- `stateCount()` counts consecutive `true` records: first record = 1, `false` = -1 and resets.
- `stateDuration()` sums time deltas across consecutive `true` records: first record = 0, `false` = -1 and resets.
- `stateTracking()` returns both count and duration simultaneously via `countColumn`, `durationColumn`, `durationUnit`, and `timeColumn`.
- Functions run per input table. Group by host/device/sensor and sort ascending by `_time`.
- Never filter out `false` records before running a state function; otherwise streaks will not reset.
- Count measures record occurrences; duration sums elapsed time between timestamps. The two are not interchangeable.
- Missing samples do not turn into `false`. Duration across a gap is an inference from two observations, not proof of continuous state.
- Query ranges starting mid-state restart streaks from the first record in range.
- Verify `stateDuration()` support on your exact runtime: function docs and OSS v2 guide currently have inconsistent support notes. Consider `stateTracking()` after smoke-testing.
- InfluxDB 3 uses SQL/InfluxQL for queries; do not assume this Flux pipeline runs on InfluxDB 3.

## Official References

1. [Flux — stateCount() function: predicate, consecutive rows, and output column](https://docs.influxdata.com/flux/v0/stdlib/universe/statecount/)
2. [Flux — stateDuration() function: duration, unit, timeColumn, and reset values](https://docs.influxdata.com/flux/v0/stdlib/universe/stateduration/)
3. [Flux — stateTracking() function: countColumn, durationColumn, and durationUnit](https://docs.influxdata.com/flux/v0/stdlib/universe/statetracking/)
4. [InfluxDB OSS v2 — Monitor states: stateDuration() and stateCount() guide](https://docs.influxdata.com/influxdb/v2/query-data/flux/monitor-states/)
5. [Flux — Flux versions in InfluxDB: matching Flux runtimes by version](https://docs.influxdata.com/flux/v0/influxdb-versions/)
6. [InfluxDB OSS v1 — Monitor states: state duration and state count examples](https://docs.influxdata.com/influxdb/v1/flux/guides/monitor-states/)

*Function documentation currently describes `stateDuration()`, but its support note is inconsistent with the InfluxDB OSS v2 Monitor states guide. Test against your exact deployed Flux/InfluxDB release. This lesson focuses on Flux in InfluxDB 1.x/2.x; it does not apply by default to InfluxDB 3. This article has not yet undergone STEP 6 NEW technical Content QA.*