# InfluxDB 2.x: Organizations, Buckets, Tokens, and Flux

> **Scope:** InfluxDB OSS **2.x** (e.g., server at `http://localhost:8086`) and the **Flux** language. This lesson belongs to the **InfluxDB Generations** chapter and clarifies how to organize, secure, write, and query time-series data for metrics, sensors, and events. The `influx` commands refer to the **2.x CLI**, separate from the `influxd` server process.

## 1. What will you be able to do after this lesson?

- Explain the relationship among **organization**, **bucket**, **API token**, and data inside InfluxDB 2.x.
- Select appropriate **tags**, **fields**, **timestamps**, and retention periods for a data stream.
- Create buckets, issue least-privilege tokens, write **line protocol**, and query with **Flux** via the UI, CLI, or HTTP API.
- Compute time-windowed averages, reshape tables, schedule periodic aggregation tasks, and connect Telegraf to InfluxDB 2.x.
- Recognize differences between InfluxDB 1.x, 2.x, and 3.x so you do not mix up commands or query languages.

## 2. Where does InfluxDB 2.x fit across generations?

| Aspect | InfluxDB 1.x | **InfluxDB 2.x (focus)** | InfluxDB 3.x |
|---|---|---|---|
| Common storage organization | `database` and `retention policy` | **`organization` → `bucket`**, retention tied to bucket | Database/table model of the 3.x engine |
| Typical authentication | Username/password, database privileges | **API token**, scoped by resource permissions | Product-specific tokens/security mechanisms in 3.x |
| Query language | InfluxQL; some versions have Flux if enabled/configured | **Flux** via v2 API; InfluxQL via v1 compatibility interface if properly configured | **SQL and InfluxQL**; no official Flux support |
| Write/query APIs to distinguish | v1-style `/write`, `/query` | `/api/v2/write`, `/api/v2/query` for Flux | 3.x API/CLI, with compatibility endpoints depending on product |

**Do not conflate generations.** For example, `SELECT mean(...) FROM ...` is InfluxQL, **not** Flux syntax. Likewise, do not take a Flux script to InfluxDB 3.x expecting it to run unchanged. InfluxData still supports Flux for 2.x but has placed Flux into **maintenance mode** (maintained for critical fixes; no new feature development). When learning or maintaining a **2.x** system, Flux remains the right tool.

## 3. Mental model: organization, storage, permissions, and queries

```mermaid
flowchart LR
    C["Sensors / Apps / Telegraf"] -->|"Line protocol"| W["/api/v2/write"]
    W --> B["Bucket: iot_raw"]
    O["Organization: plant-ops"] -->|"owns"| B
    B --> Q["Flux: from → range → filter"]
    Q --> R["Charts / aggregations / alerts"]
    T["API token"] -. "authorizes writes" .-> W
    T -. "authorizes reads" .-> Q
    B -->|"Flux task, downsampling"| D["Bucket: iot_5m"]
```

Separate four questions:

1. **Which organization owns the data?** → `organization`.
2. **Where is the data stored and for how long?** → `bucket` and retention.
3. **Who or which program can read/write?** → `API token` and attached permissions.
4. **How should samples be fetched, filtered, and processed over time?** → `Flux`.

### 3.1 Organization

An `Organization` is a logical workspace for users, buckets, dashboards, tasks, and related resources. Every bucket belongs to one organization. A write/query request must be routed to the proper organization, typically using the **organization name or ID**, in addition to carrying a valid token.

For instance, a factory manages telemetry under the `plant-ops` organization. Inside it, you might organize `iot_raw` (raw data), `iot_5m` (aggregated data), and `ops_metrics` (server metrics). This is **one design pattern**, not names auto-created by InfluxDB.

### 3.2 Bucket

A `Bucket` is a **named** time-series storage area belonging to an organization with a **retention period**. In InfluxDB 2.x, a bucket roughly combines the two concepts learners encounter in 1.x—*database* and *retention policy*—for administrative purposes; they are not identical structures across all APIs.

- `iot_raw`: retains granular sensor samples for 7 days.
- `iot_5m`: retains 5-minute aggregated values for 90 days.
- `ops_metrics`: retains server metrics for 7 days.

**Retention applies at the bucket level**, not per tag or per measurement within the same bucket. A value of `0` means infinite retention; the minimum finite retention in OSS 2.x docs is **1 hour**. Expired data is *eligible* for deletion, but deletion runs by **shard group** and enforcement cycle: do not treat the retention mark as a second-accurate deletion timer. Retention does not replace a backup policy.

### 3.3 Token

An **API token** is the credential sent by the CLI, Telegraf, or applications with HTTP requests. A token can carry broad privileges (operator/all-access) or only **read/write access to specific buckets**. Write and read are distinct permissions; a collector that only sends data points normally does not need read access.

| Principal | Recommended token | Reason |
|---|---|---|
| Initial admin CLI | Token with permission to create buckets/tokens | System configuration operations |
| Telegraf sending metrics | **Write** on target bucket | No need to read historical data |
| Read-only dashboard | **Read** on source bucket | Restricts write/config mutations |
| Aggregation task | **Read** on source bucket and **write** on target bucket (per task execution model) | Access only required resources |

Tokens and permissions are managed server-side; **do not place tokens in source code, screenshots, or public examples**. After creating a token, store its value in a secret manager; in recent 2.x releases—especially since **OSS 2.9.0** with token hashing enabled by default—you cannot expect to read back the raw token string from the server. Permissions on an existing token cannot be edited directly; issue a new token with the desired permissions and revoke the old one during rotation.

## 4. Data model inside a bucket

A time-series point in InfluxDB consists of:

- **measurement**: name of the observed phenomenon, e.g., `env_sensor`, `cpu`, `http_request`;
- **tag set**: string key/value pairs suited for identifiers and frequent filters, e.g., `device_id=sensor-01`, `site=hcm`;
- **field set**: measured quantities or event values, e.g., `temperature_c=28.4`, `humidity_pct=61.2`, `battery_pct=89i`;
- **timestamp**: time the point was recorded; normally stored as a Unix timestamp and displayed in UTC or query timezone context.

Example of properly formatted **line protocol**:

```text
env_sensor,device_id=sensor-01,site=hcm temperature_c=28.4,humidity_pct=61.2,battery_pct=89i
env_sensor,device_id=sensor-02,site=hcm temperature_c=29.1,humidity_pct=58.6,battery_pct=86i
```

The first space separates **measurement/tags** from **fields**; a second space, if present, separates **fields** from **timestamp**. Here the timestamp is omitted so InfluxDB assigns the receipt time (convenient for exercises reading recent data). `89i` is an *integer*; `28.4` is a *float*. If you send epoch timestamps in **seconds**, you must set `precision=s`; by default the v2 API interprets timestamps as **nanoseconds**, which easily places data at the wrong time if the parameter is forgotten.

**Tag or field?** `device_id` and `site` are typically tags because they are frequently filtered/grouped; `temperature_c` and `humidity_pct` are fields because they are measured values. Do not make per-request IDs, string timestamps, or unbounded unique strings into tags unless necessary: they rapidly multiply series combinations, impacting memory and indexing in InfluxDB 2.x's TSM engine.

In Flux output, data typically appears as **one row per field** at each timestamp:

| `_time` | `_measurement` | `device_id` | `_field` | `_value` |
|---|---|---|---|---|
| Time T | `env_sensor` | `sensor-01` | `temperature_c` | `28.4` |
| Time T | `env_sensor` | `sensor-01` | `humidity_pct` | `61.2` |
| Time T | `env_sensor` | `sensor-01` | `battery_pct` | `89` |

`_measurement`, `_field`, `_value`, and `_time` are key columns of the Flux model. Results may comprise **multiple tables** because Flux groups by keys such as measurement, field, and tags; do not assume all rows sit in a single table.

## 5. Practice 1 — creating organizations/buckets and assigning permissions

**Assumptions:** InfluxDB OSS 2.x is installed, running at `http://localhost:8086`, and initial UI setup is complete (user created, organization `plant-ops`, initial bucket, admin token). The machine has the **InfluxDB 2.x CLI** (`influx`). Commands below use **Bash**; on PowerShell adjust environment variable syntax accordingly (e.g., `$env:INFLUX_ORG = "plant-ops"`).

### Step 1: configure CLI connection

```bash
export INFLUX_HOST="http://localhost:8086"
export INFLUX_ORG="plant-ops"
export INFLUX_TOKEN="REPLACE_WITH_ADMIN_TOKEN"
```

These are **terminal session environment variables** for illustration only. In real deployments, use a secret store or secure token distribution method; avoid recording tokens in shell history. Replace the placeholder token before running commands. If you manage multiple connections, the CLI also supports `influx config create` and active configs.

### Step 2: create buckets with explicit retention

```bash
influx bucket create --org plant-ops --name iot_raw --retention 7d
influx bucket create --org plant-ops --name iot_5m --retention 90d
influx bucket list --org plant-ops
```

`influx bucket list` shows the **bucket ID**, name, and retention period. Record the actual ID of `iot_raw`; creating a bucket-scoped token requires the **bucket ID**, not just the bucket name.

### Step 3: create least-privilege tokens

```bash
# Replace ID_IOT_RAW with the bucket ID returned by influx bucket list.
influx auth create --org plant-ops \
  --description "telegraf-write-iot-raw" \
  --write-bucket ID_IOT_RAW

# Create another token for a read-only dashboard application.
influx auth create --org plant-ops \
  --description "dashboard-read-iot-raw" \
  --read-bucket ID_IOT_RAW
```

The CLI requires an active token with **authorization-creation privileges** to issue these tokens. Copy the newly issued value into a secret store; do not confuse the **token ID** with the **token string sent in the Authorization header**. During testing, the admin token creates resources; afterward, switch Telegraf to the **write-only token** and dashboards to the **read-only token**.

Distinguish the `--write-bucket ID` flag (write access to **one specific bucket**) from `--write-buckets` (administrative permission over buckets in the organization); the names look similar, but their permission semantics differ.

## 6. Practice 2 — writing sensor data via CLI and HTTP API

### Write a point via CLI

```bash
influx write --org plant-ops --bucket iot_raw \
  'env_sensor,device_id=sensor-01,site=hcm temperature_c=28.4,humidity_pct=61.2,battery_pct=89i'

influx write --org plant-ops --bucket iot_raw \
  'env_sensor,device_id=sensor-02,site=hcm temperature_c=29.1,humidity_pct=58.6,battery_pct=86i'
```

Because no timestamp is specified, both points receive timestamps close to when the command runs and will be found by a `-1h` query. In production systems, sensors should send the **actual measurement timestamp** when tracking latency or synchronization, with matching precision.

### Write via the InfluxDB 2.x HTTP API

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/write?org=plant-ops&bucket=iot_raw&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'env_sensor,device_id=sensor-03,site=hn temperature_c=26.7,humidity_pct=67.0,battery_pct=92i'
```

The `POST /api/v2/write` endpoint accepts **line protocol**, not Flux statements. In this example `precision=s` is included to show how to set precision when sending Unix timestamps in seconds; because the data line **omits a timestamp**, the server still uses the receipt time. A successful write response is normally **HTTP 204 No Content**, with no JSON body to print.

> **Version note:** The v2 API defaults to `precision=ns` when a timestamp is present. If you send a 10-digit epoch (seconds) without setting `precision=s`, the point lands near the year 1970, causing a "last hour" query to return nothing.

## 7. Practice 3 — reading and transforming data with Flux

Flux is a **pipeline**-based data processing language; the `|>` operator passes the output of one function into the next. For InfluxDB 2.x, the most basic pipeline is:

```flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "hcm")
  |> yield(name: "temperature_hcm")
```

Step-by-step explanation:

1. `from(bucket: ...)` selects the source to read; it **does not create** the bucket.
2. `range(start: -1h)` is required to bound time when querying an InfluxDB source; you can also provide `stop` or absolute timestamps as needed.
3. `filter(fn: (r) => ...)` filters by measurement, field, tag, or other columns. Inside the predicate, `r` represents **one row**.
4. `yield(name: ...)` names the output stream sent to the UI/CLI/API.

### 7.1 Aggregating over time windows

To reduce point counts when charting temperature, compute the mean temperature over **5-minute** windows for each data group:

```flux
from(bucket: "iot_raw")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "temp_mean_5m")
```

`aggregateWindow()` partitions time into windows and applies the `mean` aggregation function. By default, data remains grouped by series keys (such as `site`, `device_id`), so the output **does not automatically merge all sensors into one**. If you want an overall mean across all devices, you must explicitly inspect and adjust group keys with `group()` before aggregating.

### 7.2 Turning multiple fields into columns (pivot)

Because Flux by default represents `temperature_c` and `humidity_pct` in separate rows, use `pivot()` when you need a wide tabular layout:

```flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) =>
    r._field == "temperature_c" or r._field == "humidity_pct"
  )
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> keep(columns: ["_time", "site", "device_id", "temperature_c", "humidity_pct"])
```

The expected output has columns `_time`, `site`, `device_id`, `temperature_c`, and `humidity_pct`. If samples of the two fields do not share the **exact same timestamp**, they may not land on the same row; data written together in **a single point** as in the line protocol example aligns cleanly for `pivot`.

### 7.3 Detecting threshold breaches via queries

```flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r._value > 30.0)
```

This query **only returns points exceeding 30°C**. It **does not send alerts on its own**: to alert periodically, you must configure a **check** and **notification endpoint/rule** in InfluxDB 2.x's monitoring system or process the results in an external application.

### 7.4 Running Flux via CLI and API

You can paste each script above into Data Explorer in the InfluxDB 2.x UI, or run directly:

```bash
influx query --org plant-ops '
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "env_sensor" and r._field == "temperature_c")
'
```

For HTTP applications, the query endpoint is **different** from the write endpoint:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/query?org=plant-ops" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Accept: application/csv" \
  --header "Content-Type: application/vnd.flux" \
  --data-binary 'from(bucket: "iot_raw")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "env_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")'
```

The HTTP response from Flux in this mode is **annotated CSV** (containing group and data-type metadata), not a plain JSON array of rows. Application parsers reading tabular responses must handle the `#group`, `#datatype`, and `#default` annotation lines when using the default format.

## 8. How does Telegraf connect to InfluxDB 2.x?

**Telegraf** is an agent that collects metrics from the OS, applications, or devices and pushes them to InfluxDB. You must use **`[[outputs.influxdb_v2]]`** for an InfluxDB 2.x target, with three core fields: **organization, bucket, token**. To test with CPU metrics, create a dedicated bucket:

```bash
influx bucket create --org plant-ops --name ops_metrics --retention 7d
```

Create a **write-only token** for `ops_metrics` by getting its ID from `influx bucket list` and running `influx auth create --write-bucket ID_OPS_METRICS` as in Section 5. Then use the illustrative `telegraf.conf` configuration:

```toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  organization = "plant-ops"
  bucket = "ops_metrics"
  token = "$INFLUX_WRITE_TOKEN"
```

`INFLUX_WRITE_TOKEN` is an environment variable holding the **dedicated write token**. Start Telegraf with this configuration and query `ops_metrics` to verify the `cpu` measurement:

```flux
from(bucket: "ops_metrics")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_user")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Depending on input configuration and OS, tags such as `cpu` and `host` may appear. In production systems, consider batching writes, tuning sampling frequency, and monitoring flush latency to reduce write load.

## 9. Retention, periodic aggregation, and alerting

### 9.1 From raw data to aggregated data

To retain data long-term without storing every granular point, you can run a **Flux task** every 5 minutes that reads `iot_raw` and writes averages to `iot_5m`:

```flux
option task = {
  name: "rollup_env_5m",
  every: 5m,
  offset: 1m
}

from(bucket: "iot_raw")
  |> range(start: -task.every)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) =>
    r._field == "temperature_c" or r._field == "humidity_pct"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> to(bucket: "iot_5m", org: "plant-ops")
```

Create the task via the InfluxDB 2.x UI or save the script to **a Flux file outside the scope of this lesson** and run `influx task create --file ...` on your system. For the task to succeed, the executing principal needs **read** permission on the source bucket and **write** permission on the destination bucket. `offset: 1m` provides a one-minute buffer for late-arriving data; if devices report later than that, adjust windowing or reprocessing accordingly. Monitor task run history rather than assuming a schedule guarantees on-time completion.

**Make a clear distinction:** `range(start: -7d)` in a query is the **search window**, whereas a `7d` bucket retention is the **storage retention policy**. Increasing `range` does not make InfluxDB retain points that have already been deleted.

### 9.2 Threshold alerting workflow

A typical workflow for temperature sensors:

1. Create a **check** evaluating conditions such as temperature exceeding 30°C or a device stopping transmission.
2. Define a **notification endpoint** (such as a destination supported by the product).
3. Attach a **notification rule** to send notifications on status transitions or matching conditions.
4. Verify permissions, measurement latency, evaluation intervals, and deadman/missing-data behavior before going live.

The Flux script `filter(_value > 30)` in Section 7.3 is a **query building block**, not a substitute for configuring notifications. Monitoring UI/API details vary between OSS and Cloud editions; verify against your exact deployment version.

## 10. Common mistakes and troubleshooting

| Symptom | Possible cause | Check/remediation |
|---|---|---|
| Query runs but returns empty | Wrong bucket/org, `range` too narrow, wrong `_measurement`/`_field`, or data expired | List buckets, widen `range`, test filters one by one, verify timestamps |
| Write succeeds but recent data is "missing" | Timestamps sent in seconds while server expected nanoseconds | Set `precision=s` for epoch seconds; inspect actual `_time` |
| HTTP returns `401` or `403` | Missing/invalid token, revoked token, or missing bucket scope | Check Authorization header token and scope; issue a properly scoped token |
| CLI reports bucket not found | Misspelled bucket name or wrong organization | `influx bucket list --org ...`, compare **name** and **ID** |
| Slow queries, high series growth | Placing unbounded unique values (request IDs, timestamps) in tags; overly wide scan range | Redesign tags, reduce cardinality, filter before aggregating, use downsampled buckets |
| Data past retention remains readable briefly | Deletion happens by shard group and enforcement cycle | Check retention duration and shard group duration; do not assume retention is broken |
| Task writes nothing to target bucket | Task inactive, token lacks permissions, source data misses filter, or run error | Inspect task run history/logs, check `to()` and target write permissions |
| `pivot` produces extra rows or empty cells | Fields were not written with identical timestamps or group keys differ | Inspect `_time` and tags, decide whether window alignment or `group()` is needed |
| Confusing InfluxQL with Flux | Sending Flux to v1 `/query` or sending SQL/InfluxQL to `/api/v2/query` as Flux | Confirm **language, API, and server version** before sending |

### Operational principles

- Separate buckets by **purpose, data lifecycle, and access permissions**; avoid creating unbounded buckets per individual sensor.
- Bound tag cardinality, monitor disk usage/performance, and plan downsampling around dashboard needs.
- Verify timestamp accuracy, UTC vs. display timezone, and late-arrival behavior.
- Enforce least-privilege tokens and rotate tokens as needed; do not hand operator tokens to collection agents.
- Size retention around incident investigation requirements and cost; test backup restores, because retention is not a backup.
- When upgrading to 3.x, re-evaluate **query languages, Flux tasks, and the data model** instead of merely swapping API URLs.

## 11. Self-practice exercises with verification criteria

**Context:** Three temperature sensors across two sites send data every 10 seconds. Dashboards inspect the last 24 hours; reports only need 5-minute averages over three months.

1. In organization `plant-ops`, create `iot_raw` with 7-day retention and `iot_5m` with 90-day retention. **Verification:** `influx bucket list` shows both buckets and their respective retentions.
2. Create a write-only token for `iot_raw`; create a read-only token for dashboards. **Verification:** the write token submits points but cannot administer buckets; the read token runs queries but cannot write.
3. Write at least three `env_sensor` points with tags `site` and `device_id`, fields `temperature_c` and `humidity_pct`, at the current time. **Verification:** Flux `range(start: -1h)` returns the new points and filters properly by site and measurement.
4. Write a Flux query filtering `temperature_c` and computing 5-minute `mean` values; write another query using `pivot` to turn temperature and humidity into two columns. **Verification:** expected columns appear and you can explain why table/row counts may differ from device counts.
5. Configure a 5-minute task writing aggregated data to `iot_5m`; inspect logs after execution. **Verification:** the target bucket contains matching points queryable over time.
6. Explain why moving to InfluxDB 3.x can force rewriting Flux queries and Flux tasks. **Core answer:** 3.x centers on SQL/InfluxQL and does not officially support Flux.

**Comprehension questions:**

- Why do `bucket` and `token` solve **two different classes of problems**?
- Why should `device_id` be a tag while `temperature_c` is a field?
- If the write API returns `204` but Flux `range(start: -1h)` is empty, what should you inspect?
- When keeping short-term raw data and long-term aggregated data, do you need **one or two buckets**, and why?

## 12. Key takeaways

For **InfluxDB 2.x**, the workflow can be summarized as:

**Organization** defines administrative scope → **Bucket** holds time series and controls retention → **Token** governs read/write permissions → **Line protocol/Telegraf** ingests data → **Flux** filters, groups, aggregates, and feeds dashboards, tasks, and alerts.

InfluxDB's strength comes from treating **time and time-series structure** as first-class citizens. Schema quality, cardinality, timestamps, access control, and retention policies directly impact performance, reliability, and operational cost.

### Official documentation for version cross-checking

- [InfluxDB OSS 2.x – buckets and retention](https://docs.influxdata.com/influxdb/v2/admin/buckets/) and [data retention internals](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [InfluxDB OSS 2.x – create tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/create-token/) and [`influx auth create` flags](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/create/).
- [InfluxDB OSS 2.x – write line protocol](https://docs.influxdata.com/influxdb/v2/get-started/write/) and [query with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/).
- [InfluxDB OSS 2.x – HTTP query API](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/).
- [Telegraf – InfluxDB v2 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) and [InfluxDB 2.x – tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/).
- [Flux maintenance mode and limits when moving to InfluxDB 3](https://docs.influxdata.com/flux/v0/future-of-flux/) (cross-check with [InfluxDB 3 products](https://docs.influxdata.com/influxdb3/which-influxdb-3/)).
