# Collecting Host Metrics with Telegraf and Verifying Input Data

> **Chapter:** End-to-End Practice  
> **Scope:** Set up a Telegraf agent on a Linux server to collect CPU, RAM, filesystem, disk I/O, network, and system info; verify metrics directly at the agent; send data to InfluxDB; then query to prove data has the right measurement, tags, fields, and timestamps. This guide also shows how to swap the output plugin when targeting InfluxDB 1.x, 2.x, or 3.x.
>
> **Expected Outcomes:** Install and verify the Telegraf version; understand the input–processor–aggregator–output pipeline; configure six common host inputs; distinguish tags from fields; run test mode and one-shot mode; write data to the right database/bucket; run verification queries across InfluxDB generations; and troubleshoot common issues with OS permissions, filters, hostname, intervals, and outputs.

## 1. Practice Objectives and Architecture

Telegraf is a plugin-driven metric collection agent. Each input plugin reads a data source and normalizes it into metrics with a measurement, tags, fields, and a timestamp. The agent can add global tags, run processors/aggregators, and then send metrics through an output plugin to InfluxDB.

This lab uses one server as the data source and a dedicated database/bucket for easy verification. Data flow:

~~~text
Linux host
  |
  +-- /proc, /sys, filesystem, network interfaces
  |
  v
Telegraf agent
  |
  +-- inputs.cpu
  +-- inputs.mem
  +-- inputs.disk
  +-- inputs.diskio
  +-- inputs.net
  +-- inputs.system
  |
  v
Global tags + processors (if any)
  |
  v
Output plugin matching InfluxDB version
  |
  v
InfluxDB database / bucket
  |
  v
Flux (v2) / InfluxQL (v1) / SQL or InfluxQL (v3)
~~~

We will verify data across two layers:

1. **Input verification:** Can Telegraf read OS metrics and print them to stdout?
2. **Storage verification:** Does the output plugin send metrics to the right InfluxDB resource, and can queries find the expected points?

Never start with a dashboard. If inputs do not produce metrics, dashboards cannot display them. If inputs produce metrics but the database stays empty, inspect the output and connectivity before changing queries.

### 1.1. Gathering Information Before Configuring

Record the following values for the lab environment:

| Attribute | Example | Meaning |
| --- | --- | --- |
| Hostname | srv-01 | Identifies the host in the `host` tag |
| Environment | staging | Distinguishes production/staging |
| Role | web | Categorizes server role |
| Region/site | ap-southeast-1 | Groups machines by location |
| Telegraf interval | 10s | Collection period |
| InfluxDB URL | http://127.0.0.1:8086 | Server address |
| Destination | server-metrics | v2 bucket or v1/v3 database |
| Output plugin | influxdb_v2 | Selected by target version |

Do not use example names if they do not reflect the real environment. In particular, `host` must be stable and unique within the storage destination.

---

## 2. Choosing Input Plugins for Host Metrics

You do not need custom scripts to read files in `/proc` when Telegraf already provides suitable input plugins. For basic host monitoring, these six plugins deliver the foundational metric set.

| Input Plugin | Default Measurement | Primary Data | Common Tags |
| --- | --- | --- | --- |
| inputs.cpu | cpu | CPU usage, CPU time by state | `cpu` such as `cpu-total`, `cpu0` |
| inputs.mem | mem | RAM and swap | `host` |
| inputs.disk | disk | Filesystem capacity, inodes | `path`, `device`, `fstype`, `mode` |
| inputs.diskio | diskio | I/O counts, bytes, wait times | `name`, sometimes `serial` |
| inputs.net | net | Bytes, packets, errors, and drops per interface | `interface` |
| inputs.system | system | Load average, uptime, CPU count, and users | `host` |

These plugins exist in Telegraf v1 and support multiple operating systems. However, field names and detailed collection capabilities can vary by platform. For example, `inputs.mem` has OS-dependent fields; `inputs.diskio` on Linux gathers statistics from kernel disk stats.

### 2.1. CPU: Distinguishing Total CPU vs. Per-Core

`inputs.cpu` collects CPU states. Two important options:

- `percpu = true`: generates metrics per CPU/core.
- `totalcpu = true`: generates a total metric, typically identified by tag `cpu=cpu-total`.

Commonly used fields:
- `usage_user`: percentage of CPU time running user code.
- `usage_system`: percentage of CPU time running kernel/system code.
- `usage_idle`: percentage of idle time.
- `usage_iowait`: I/O wait time, platform-dependent.
- `time_user`, `time_system`, `time_idle`: cumulative CPU time counters.

For instance, when `percpu=true` and `totalcpu=true`, the same timestamp can yield series `cpu=cpu-total`, `cpu=cpu0`, `cpu=cpu1`, etc. For overview dashboards, filter `cpu=cpu-total`; when hunting hot cores, keep the per-core series.

Busy CPU can be estimated as `100 - usage_idle`. Do not add `usage_user + usage_system` and assume that represents all busy time if workloads also consume `nice`, `irq`, `softirq`, `steal`, or other states.

### 2.2. RAM: Reading Used and Available Together

`inputs.mem` collects memory statistics. Commonly used fields:
- `total`, `used`, `free`.
- `used_percent`.
- `available`, `available_percent`.
- `cached`, `buffered`, `swap_total`, `swap_free` on supported platforms.

On Linux, cached memory can be used by the OS to accelerate I/O and can be reclaimed. Therefore, low `free` does not automatically mean the server is running out of RAM. When evaluating memory pressure, inspect `available_percent`, `used_percent`, swap, and trends over time together.

### 2.3. Filesystem: Distinguishing Mount Point and Device

`inputs.disk` creates metrics per filesystem/mount point. Common tags:
- `path`: mount point, e.g., `/`, `/var`, `/data`.
- `device`: device or volume.
- `fstype`: filesystem type.
- `mode`: read-write or read-only.

Commonly used fields:
- `total`, `used`, `free` (bytes).
- `used_percent`.
- `inodes_total`, `inodes_used`, `inodes_free`.
- `inodes_used_percent`.

One detail to know when comparing against the `df` command: Telegraf calculates `used_percent` as `used / (used + free)`, not `used / total`. Special filesystems such as `tmpfs`, `overlay`, and `squashfs` may need to be excluded from physical disk capacity dashboards.

### 2.4. Disk I/O: Counters Differ from Gauges

`inputs.diskio` collects statistics per block device. Common fields:
- `reads`, `writes`: number of completed I/O requests.
- `read_bytes`, `write_bytes`: total bytes read/written.
- `read_time`, `write_time`, `io_time`: duration in milliseconds.
- `iops_in_progress`: number of pending I/O requests.
- `io_util`, `io_await`: gauge-style metrics when supported by the platform.

`reads`, `writes`, `read_bytes`, and `write_bytes` are monotonically increasing counters. To compute throughput in bytes/second or IOPS, take the delta between samples divided by the actual elapsed time between those samples. Never plot raw counter values as if they were instantaneous rates.

### 2.5. Network: Monitoring Each Interface

`inputs.net` collects interface statistics. By default, the plugin collects interfaces that are up and excludes loopback. You can narrow it using `interfaces` after checking interface names.

Commonly used fields:
- `bytes_sent`, `bytes_recv`.
- `packets_sent`, `packets_recv`.
- `err_in`, `err_out`.
- `drop_in`, `drop_out`.
- `speed` if provided by the driver.

The `interface` tag distinguishes `eth0`, `ens5`, `enp1s0`, or the corresponding OS interface name. `bytes_sent` and `bytes_recv` are cumulative byte totals, not bytes/second.

### 2.6. System: Load Average and Uptime

`inputs.system` provides system-level information such as:
- `load1`, `load5`, `load15`: load averages over 1, 5, and 15 minutes.
- `uptime`: seconds the machine has been running.
- `n_cpus`, `n_physical_cpus`: logical/physical CPU counts.
- `n_users` and unique user counts if OS and permissions allow.

Load average is not CPU percentage. On a multi-core machine, a load of 4 has a very different meaning than on a single-core machine. Read load alongside CPU utilization and CPU count to avoid false alerts.

---

## 3. Designing Tags and Fields Before Enabling Collection

Telegraf automatically generates the measurement from the input plugin name, adds the `host` tag from the machine hostname, and records observed values as fields.

Example CPU point:

~~~text
cpu,cpu=cpu-total,environment=staging,host=srv-01,role=web usage_idle=91.7,usage_user=5.1,usage_system=2.2 1765101600000000000
~~~

In this example:
- `cpu` is the measurement.
- `cpu`, `environment`, `host`, `role` are tags.
- `usage_idle`, `usage_user`, `usage_system` are fields.
- The trailing number is the Unix timestamp in nanoseconds.

### 3.1. Use Tags for Stable Grouping Dimensions

Suitable tags:
- `host`: stable hostname.
- `environment`: production, staging, development.
- `role`: web, worker, database.
- `region` or `site`.
- `cpu`: `cpu-total`, `cpu0`, `cpu1`.
- `path`: mount point.
- `interface`: network interface name.
- `name`: block device name.

Suitable fields:
- CPU/RAM/disk percentages.
- Bytes, packets, IOPS counters.
- Load average.
- Uptime.
- Other measured numeric values.

Do not put continuously changing or near-unique values into tags if you do not need to query by them. PIDs, request IDs, timestamp strings, or command lines can spike cardinality dramatically. Put them in fields or omit them from host metrics if there is no clear use case.

### 3.2. Global Tags and the Host Tag

`[global_tags]` applies common tags to all metrics, such as `environment`, `role`, and `region`. Telegraf adds the `host` tag from the machine's hostname by default. You can set `hostname` under `[agent]` to standardize the name; only set `omit_hostname=true` if you already have another host identity and understand the impact on queries.

Do not define a global tag `host` that differs from the agent hostname unintentionally. Avoid changing hostnames across runs, as the same machine will be split across multiple series.

### 3.3. Cardinality When Collecting Across Many Hosts

If you have 500 hosts and each collects 6 measurements, cardinality also depends on the number of tag values such as CPU cores, mount paths, devices, and interfaces. This is normal when those dimensions have bounded cardinality.

Avoid:
- A `process_id` tag that changes constantly.
- A `container_id` tag if containers are frequently created and destroyed without analytical need.
- A `request_id` or per-request UUID tag.
- Tags containing timestamps or metric values.

Keeping the tag set consistent across machines makes queries and dashboards easy to reuse.

---

## 4. Configuring Telegraf for the Lab

The example below uses a Linux host, Telegraf v1, and InfluxDB OSS 2.x as the primary target. The input configuration is reusable across other InfluxDB versions; just swap the output plugin according to Section 7.

Create or edit `/etc/telegraf/telegraf.conf`:

~~~toml
[global_tags]
  environment = "staging"
  role = "web"
  region = "ap-southeast-1"

[agent]
  interval = "10s"
  round_interval = true
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  hostname = "srv-01"
  omit_hostname = false

[[inputs.cpu]]
  percpu = true
  totalcpu = true
  collect_cpu_time = false

[[inputs.mem]]
  collect_extended = false

[[inputs.disk]]
  mount_points = ["/"]
  ignore_fs = ["tmpfs", "devtmpfs", "devfs", "iso9660", "overlay", "aufs", "squashfs"]

[[inputs.diskio]]
  devices = ["*"]

[[inputs.net]]
  # Collects interfaces that are up by default, excluding loopback.
  # After checking interface names, you can restrict them:
  # interfaces = ["ens*", "eth*"]

[[inputs.system]]
  include = ["cpus", "load", "uptime"]

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "platform"
  bucket = "server-metrics"
  timeout = "5s"
~~~

### 4.1. Explaining the Agent Section

- `interval = "10s"`: collect metrics every 10 seconds.
- `round_interval = true`: align collection times to interval boundaries.
- `flush_interval = "10s"`: send metrics periodically; do not set smaller than `interval` without good reason.
- `metric_batch_size = 1000`: maximum metrics per outbound batch.
- `metric_buffer_limit = 10000`: maximum metrics buffered per output.
- `hostname = "srv-01"`: standardizes the `host` tag.
- `omit_hostname = false`: keeps the `host` tag on metrics.

These batch/buffer values are lab settings. Production must size them according to plugin count, host count, metric size, InfluxDB capacity, and tolerable outage duration.

### 4.2. Explaining the Input Sections

`inputs.cpu` enables both per-CPU and total CPU. If you only need one overview metric, set `percpu = false` to reduce series count.

`inputs.mem` uses the default configuration without extended fields in the lab. If detailed Linux fields from `/proc/meminfo` are needed, enable `collect_extended = true` after evaluating data volume.

`inputs.disk` limits `mount_points` to `/` to keep the lab concise. In real operations, add `/var`, `/data`, or critical mount points. `ignore_fs` skips temporary or overlay filesystems that do not represent monitored disk capacity.

`inputs.diskio` collects per-device statistics. If the system has many devices or virtual block devices, inspect `telegraf --test` output to decide whether to restrict `devices`.

`inputs.net` collects active non-loopback interfaces by default. Configure `interfaces` only after confirming actual interface names.

`inputs.system` collects only CPU count, load average, and uptime to keep the lab focused. Add `os` or `users` if OS info and login session counts are needed.

### 4.3. Protecting Tokens

Never commit tokens to Git or include real tokens in shared configuration examples. Telegraf supports environment variables with dollar-brace syntax; the example above expects the Telegraf process environment to contain `INFLUX_TOKEN`.

In production:
- Use a secret store or secret manager if supported by the environment.
- Grant the token write permissions only to the target bucket.
- Use HTTPS/TLS when transmitting over untrusted networks.
- Ensure the service account running Telegraf can read the secret.
- Do not enable debug logging at levels that may expose headers/tokens.

### 4.4. Checking Interface and Filesystem Names Before Running

On Linux:

~~~bash
ip -brief link
df -h
lsblk
~~~

These commands identify network interface names, mount points, and block devices. Do not copy `eth0` or `/dev/sda` from another machine if your lab host uses `ens5`, `nvme0n1`, or other names.

---

## 5. Verifying Inputs Before Writing to InfluxDB

This is the most critical step in the lab. Confirm Telegraf can read metrics before investigating the database or dashboards.

### 5.1. Confirm Version and Available Plugins

~~~bash
telegraf version
telegraf --input-list
telegraf --usage cpu
telegraf --usage disk
~~~

Verify the Telegraf version and plugin names. If a plugin is missing from the installed binary, check the package/build and configuration instead of assuming the TOML file is invalid.

### 5.2. Run Test Mode

~~~bash
sudo telegraf --config /etc/telegraf/telegraf.conf --test
~~~

`--test` runs input plugins, processors, and aggregators once, prints metrics to stdout, and exits. This mode does not run output plugins, so it writes nothing to InfluxDB. It is the standard way to validate inputs and the local pipeline.

If you only want to test a subset of inputs:

~~~bash
sudo telegraf \
  --config /etc/telegraf/telegraf.conf \
  --input-filter cpu:mem:disk:diskio:net:system \
  --test
~~~

Inspect the output and confirm all six measurements appear:
- `cpu`
- `mem`
- `disk`
- `diskio`
- `net`
- `system`

If `cpu` reports data while `disk` or `diskio` does not, troubleshoot permissions or plugin config specifically for those plugins. Do not move on to database writes while required inputs are still failing to collect.

### 5.3. Expected Data Shape

Telegraf output is typically in Line Protocol format. Illustrative example:

~~~text
cpu,cpu=cpu-total,environment=staging,host=srv-01,region=ap-southeast-1,role=web usage_idle=91.7,usage_user=5.1,usage_system=2.2 1765101600000000000
mem,environment=staging,host=srv-01,region=ap-southeast-1,role=web available_percent=74.2,used_percent=25.8 1765101600000000000
disk,device=/dev/nvme0n1p2,environment=staging,fstype=ext4,host=srv-01,mode=rw,path=/,region=ap-southeast-1,role=web used_percent=58.1,free=120000000000i 1765101600000000000
diskio,environment=staging,host=srv-01,name=nvme0n1,region=ap-southeast-1,role=web read_bytes=123456789i,write_bytes=987654321i,reads=1200i,writes=950i 1765101600000000000
net,environment=staging,host=srv-01,interface=ens5,region=ap-southeast-1,role=web bytes_recv=1234567890i,bytes_sent=987654321i,packets_recv=12000i,packets_sent=9500i 1765101600000000000
system,environment=staging,host=srv-01,region=ap-southeast-1,role=web load1=0.34,load5=0.29,load15=0.21,n_cpus=4i,uptime=1249632i 1765101600000000000
~~~

Numeric values here are purely structural examples; real readings depend on the host. Tag ordering may differ. Integer fields in Line Protocol have the `i` suffix; float fields do not.

### 5.4. Input PASS Criteria

| Check | PASS When |
| --- | --- |
| CPU | Measurement `cpu` exists with tag `cpu-total` and field `usage_idle` |
| RAM | Measurement `mem` exists with `used_percent` and `available_percent` if supported |
| Disk | Measurement `disk` exists for monitored mount points |
| Disk I/O | Measurement `diskio` exists with device tag |
| Network | Measurement `net` exists with expected `interface` tag |
| System | `load1`, `load5`, `load15`, `uptime` exist |
| Host identity | Metrics carry tag `host=srv-01` |
| Environment | Metrics carry tag `environment=staging` |
| Timestamp | Timestamp is near test execution time, not in 1970 or unexpectedly in the future |

If test mode prints no metrics, inspect debug logs and test each plugin individually. Never blame the output plugin when inputs have not produced data.

---

## 6. Writing a Single Cycle to InfluxDB

Once inputs PASS, use `--once` to run a single cycle including outputs. Unlike `--test`, `--once` executes output plugins and exits after one collect/write pass.

With the v2 config from Section 4:

~~~bash
sudo INFLUX_TOKEN="$INFLUX_TOKEN" \
  telegraf --config /etc/telegraf/telegraf.conf --once --debug
~~~

The environment variable syntax above is for POSIX-style shells. If running from PowerShell:

~~~powershell
$env:INFLUX_TOKEN = "YOUR_TOKEN"
telegraf.exe --config "C:\Program Files\Telegraf\telegraf.conf" --once --debug
~~~

After running:
1. Check logs for connection or authentication errors.
2. Confirm the output plugin initialized.
3. Verify the right URL, organization, and bucket.
4. Query the bucket for metrics filtered by host and time range.

`--once` is a short integration check and does not replace running the service continuously. To validate a production configuration, run under the exact service account and environment that the real service will use.

### 6.1. Output Configuration for InfluxDB 1.x

If targeting InfluxDB 1.x, replace the `outputs.influxdb_v2` block with:

~~~toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8086"]
  database = "telegraf"
  retention_policy = "autogen"
  username = "${INFLUX_USERNAME}"
  password = "${INFLUX_PASSWORD}"
  timeout = "5s"
~~~

`outputs.influxdb` is the output plugin for InfluxDB v1.x, supporting HTTP or UDP. With HTTP, `database` and `retention_policy` determine the write target. If using UDP, the database must be configured on the server side. Do not enable v1 and v2 blocks simultaneously unless dual-write is intentional.

### 6.2. Output Configuration for InfluxDB 2.x

Primary lab block:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "platform"
  bucket = "server-metrics"
  timeout = "5s"
~~~

`organization` and `bucket` must exist, and the token needs write permission to the bucket. If `bucket_tag` is configured, that tag's value overrides the default target bucket; only enable this when per-metric routing is actually needed.

### 6.3. Output Configuration for InfluxDB 3 Core/Enterprise

`outputs.influxdb_v3` was introduced in Telegraf v1.38.0. Use this plugin when running a compatible Telegraf version:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUX_TOKEN}"
  database = "server_metrics"
  sync = true
  omit_timestamp = false
  timeout = "5s"
~~~

- `database` is the target InfluxDB 3 database.
- `sync = true` waits for synchronous WAL persistence before acknowledging the output; setting `false` lowers latency at the cost of higher data-loss risk.
- `omit_timestamp = false` preserves timestamps collected by Telegraf. Setting `true` causes the server to assign ingest time, altering the metric's temporal meaning.

Do not use `outputs.influxdb_v3` on older Telegraf releases lacking the plugin. Verify with `telegraf --output-list` or `telegraf --usage influxdb_v3`.

### 6.4. Comparing Output Plugins by Version

| Target InfluxDB | Telegraf Output Plugin | Since Telegraf Version | Target Settings |
| --- | --- | --- | --- |
| InfluxDB 1.x | outputs.influxdb | v0.1.1+ | database, retention policy, credentials |
| InfluxDB 2.x | outputs.influxdb_v2 | v1.8.0+ | organization, bucket, token |
| InfluxDB 3 Core/Enterprise | outputs.influxdb_v3 | v1.38.0+ | database, token, WAL sync |

Choose one primary output plugin for the lab. If dual-write is required, configure multiple outputs deliberately and verify whether each output has separate filters/destinations.

---

## 7. Querying InfluxDB to Verify Data

After writing, verify with direct queries. Start with a single measurement and a short time range before moving to dashboards.

### 7.1. InfluxDB 1.x: InfluxQL

Select the right database and list measurements:

~~~sql
SHOW MEASUREMENTS;
~~~

Query total CPU for the host:

~~~sql
SELECT "usage_idle", "usage_user", "usage_system"
FROM "cpu"
WHERE
  time >= now() - 15m
  AND "host" = 'srv-01'
  AND "cpu" = 'cpu-total'
LIMIT 20;
~~~

Query RAM and filesystem:

~~~sql
SELECT "used_percent", "available_percent"
FROM "mem"
WHERE time >= now() - 15m AND "host" = 'srv-01'
LIMIT 20;

SELECT "used_percent"
FROM "disk"
WHERE
  time >= now() - 15m
  AND "host" = 'srv-01'
  AND "path" = '/'
LIMIT 20;
~~~

If no data appears:
- Check the database and retention policy used by the output plugin.
- Remove the `host` or `cpu` filter to see which tag is mismatched.
- Expand the time range.
- Check timestamps and read permissions of the querying user.

### 7.2. InfluxDB 2.x: Flux

Check total CPU:

~~~flux
from(bucket: "server-metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.cpu == "cpu-total" and
        r.host == "srv-01",
    )
    |> keep(columns: ["_time", "_value", "host", "cpu", "environment"])
    |> sort(columns: ["_time"])
    |> limit(n: 20)
~~~

Check RAM:

~~~flux
from(bucket: "server-metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "mem" and
        r._field == "used_percent" and
        r.host == "srv-01",
    )
    |> sort(columns: ["_time"])
    |> limit(n: 20)
~~~

Check usage for mount point `/`:

~~~flux
from(bucket: "server-metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "disk" and
        r._field == "used_percent" and
        r.host == "srv-01" and
        r.path == "/",
    )
    |> sort(columns: ["_time"])
    |> limit(n: 20)
~~~

In Flux, `_measurement` is the measurement name, `_field` is the field key, and `_value` is the value of the selected field. Tags such as `host`, `cpu`, and `path` are filtered via their respective tag columns.

To estimate per-minute non-idle CPU:

~~~flux
from(bucket: "server-metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.cpu == "cpu-total" and
        r.host == "srv-01",
    )
    |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
    |> map(fn: (r) => ({r with _value: 100.0 - r._value}))
~~~

The resulting `_value` after `map` is the non-idle CPU percentage. This is derived from `usage_idle`, not a raw field emitted by the input plugin.

### 7.3. InfluxDB 3 Core/Enterprise: SQL

Inspect tables:

~~~sql
SHOW TABLES;
SHOW COLUMNS IN cpu;
~~~

Query total CPU:

~~~sql
SELECT time, host, cpu, usage_idle, usage_user, usage_system
FROM cpu
WHERE
    time >= now() - INTERVAL '15 minutes'
    AND host = 'srv-01'
    AND cpu = 'cpu-total'
ORDER BY time DESC
LIMIT 20;
~~~

Query RAM and filesystem:

~~~sql
SELECT time, host, used_percent, available_percent
FROM mem
WHERE time >= now() - INTERVAL '15 minutes' AND host = 'srv-01'
ORDER BY time DESC
LIMIT 20;

SELECT time, host, path, used_percent
FROM disk
WHERE
    time >= now() - INTERVAL '15 minutes'
    AND host = 'srv-01'
    AND path = '/'
ORDER BY time DESC
LIMIT 20;
~~~

In InfluxDB 3, the database is selected via CLI/API/connection; `FROM cpu` selects the table. Measurements from previous generations are represented as tables in InfluxDB 3. SQL is the primary query language; Flux is not supported on InfluxDB 3.

### 7.4. Comparing Results Across Layers

| Check | Input stdout | InfluxDB Query |
| --- | --- | --- |
| Measurement | `cpu`, `mem`, `disk`, ... present | Corresponding table/measurement present |
| Host tag | `host=srv-01` present | Query filters exact host |
| CPU total | Tag `cpu=cpu-total` present | Query returns `usage_idle` |
| Filesystem | `path=/` present | Query returns `used_percent` |
| Network | `interface=...` present | Query returns `bytes_recv`/`bytes_sent` |
| Timestamp | Near collection time | Query time range contains timestamp |
| Sample count | New sample every interval | Timestamps advance periodically |

If stdout has metrics but InfluxDB does not, the fault lies in the output, credentials, endpoint, or target resource. If InfluxDB queries return data but the dashboard does not, the fault lies in the data source, time picker, filters, or dashboard read permissions.

---

## 8. Reading Metrics Correctly

Collecting metrics is not enough; you must understand which fields are gauges and which are counters to avoid misleading dashboards.

### 8.1. Gauges and Counters

| Metric | Semantic Type | How to Read |
| --- | --- | --- |
| `cpu.usage_idle` | Percentage gauge | Higher values mean more idle CPU |
| `mem.used_percent` | Percentage gauge | Sustained high values may indicate RAM pressure |
| `disk.used_percent` | Percentage gauge | Monitor per mount point |
| `diskio.read_bytes` | Counter | Monotonic; compute rate via delta/time |
| `diskio.write_bytes` | Counter | Monotonic; compute rate via delta/time |
| `net.bytes_recv` | Counter | Total bytes received on interface |
| `net.bytes_sent` | Counter | Total bytes sent on interface |
| `system.uptime` | Counter-like value | Increases steadily and resets on reboot |
| `system.load1` | Gauge | Load average, not CPU percentage |

### 8.2. Calculating Network Throughput from Counters

Suppose two consecutive samples:
- Sample 1: `bytes_recv = 1,000,000,000`.
- Sample 2 after 10 seconds: `bytes_recv = 1,000,200,000`.

Average receive rate:

~~~text
(1,000,200,000 - 1,000,000,000) / 10
= 20,000 bytes/second
~~~

If the machine reboots or the counter resets, the delta can become negative. Rate queries or rules must handle resets instead of displaying negative throughput.

### 8.3. Do Not Confuse Disk Capacity with Disk I/O

- `disk.used_percent` shows how much capacity a filesystem has used.
- `diskio.read_bytes` and `diskio.write_bytes` show total I/O completed on a block device.
- `diskio.io_await`/`io_util` describe device latency or utilization when supported by the platform.

A full filesystem and a slow I/O disk are two distinct failure modes. Dashboards should separate panels for capacity and performance.

### 8.4. Checking Collection Cadence

With `interval = 10s`, a 5-minute window ideally yields around 30 collections per active input/series. Actual counts may be lower due to:
- Input plugin failing to read data.
- Agent restart.
- Host network disconnection.
- Output buffer full or write failures.
- Query time range or retention not covering the data.

Count timestamps and measure intervals between samples to detect gaps.

---

## 9. Running Telegraf Continuously as a Service

After both `--test` and `--once` pass, switch to running as a service. Do not run a foreground Telegraf instance simultaneously with a production service using the same config, as this can create duplicate metrics.

### 9.1. Linux systemd

If Telegraf was installed via a package that provides a systemd service:

~~~bash
sudo systemctl enable --now telegraf
sudo systemctl status telegraf
sudo journalctl -u telegraf -f
~~~

Verify:
- Which user the service runs as.
- Whether the service can read the config file and secrets.
- Whether logs show permission, timeout, or authentication errors.
- Whether the process is restarting repeatedly.

### 9.2. Windows

On Windows, Telegraf manages the Windows service via `telegraf service`. Place config files and environment variables in the context used by the service account; never assume environment variables in an interactive user terminal are automatically available to the service.

Example version and plugin checks:

~~~powershell
telegraf.exe version
telegraf.exe --input-list
telegraf.exe --output-list
~~~

### 9.3. Docker/Containers

When running Telegraf in a container, distinguish container metrics from host metrics. To read the host filesystem, `/proc`, disk devices, or network namespaces, you must mount the right host resources and configure environment variables/plugins accordingly. `inputs.disk` and `inputs.diskio` have specific mount/permission requirements inside containers; never assume a container sees the entire host.

Prefer running the agent on the host if the goal is measuring the host. If a container is mandatory, explicitly define which namespaces and resources each plugin observes.

---

## 10. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `telegraf --test` prints no measurement | Input disabled or plugin missing from binary | Check TOML, `--input-list`, `--usage` |
| CPU present but disk missing | Telegraf user cannot read mount metadata | Check permissions on `/proc/self/mounts` and `statfs` |
| Disk I/O empty | Devices not visible or sysfs/proc access denied | Check `lsblk`, `devices`, plugin logs |
| Network empty | Interface down or interface name fails filter | Check `ip -brief link`, remove `interfaces` filter to test |
| Metrics present but `host` tag missing | `omit_hostname=true` or tag filtered out | Check `[agent]`, `taginclude`, `tagexclude` |
| Only `cpu0` visible, no CPU total | `totalcpu=false` | Enable `totalcpu=true` |
| No per-core metrics | `percpu=false` | Enable `percpu=true` if needed |
| `--test` shows metrics but InfluxDB stays empty | `--test` skips outputs | Run `--once`, check output config |
| HTTP 401/403 | Wrong token/password or missing write permission | Check secret and database/bucket permissions |
| HTTP 404 or database/bucket not found | Wrong URL/resource | Cross-check endpoint and resource name |
| Some measurements missing | `namepass`, `namedrop`, `fieldinclude`, `fieldexclude` | Inspect input/output filters |
| Data appears in another bucket | `bucket_tag` or another output configuration | Query other buckets and check tag routing |
| Timestamps outside Last 15 minutes | Clock skew or altered timestamps | Compare stdout timestamp with current UTC |
| Duplicate data | Service and `--once` process running simultaneously | Check Telegraf processes and schedules |
| Dashboard empty while CLI query has data | Wrong data source, variable, or read token | Open query inspector and compare URL/resource |
| Disk metrics show unexpectedly high usage | Measuring `overlay`/`tmpfs` or unwanted mounts | Check `fstype`, `path`, `ignore_fs` |

### 10.1. Checking Telegraf User Permissions

On Linux, the `disk` plugin needs to read the mount list and query filesystem stats. You can test under the exact service account:

~~~bash
sudo -u telegraf cat /proc/self/mounts
sudo -u telegraf stat /
~~~

If the plugin needs a specific mount, check read/traverse permissions for user `telegraf` on that path. Grant only the minimum required permissions for relevant paths; do not run the agent as `root` as a default workaround for every error.

### 10.2. Checking Output and Logs

Run a single pass with debug enabled:

~~~bash
sudo telegraf --config /etc/telegraf/telegraf.conf --once --debug
~~~

Read the logs to distinguish:
- Input plugin failing to collect metrics.
- Processor/filter dropping metrics.
- Output plugin failing to initialize.
- Connection to InfluxDB failing.
- Server rejecting the request due to token, schema, or payload.

If needed, add a `file` output in the lab environment to inspect the exact Line Protocol after processors run. Never leave debug output containing sensitive details in production logs.

---

## 11. Complete Lab Exercise and Acceptance Criteria

### Step 1 — Prepare Database/Bucket

For InfluxDB 2.x, create bucket `server-metrics` in organization `platform` and a token with write permission to that bucket. For InfluxDB 1.x, create database `telegraf` and an appropriate retention policy. For InfluxDB 3, create database `server_metrics` and a token with database write permission.

### Step 2 — Configure Telegraf

- Set `interval` to 10 seconds.
- Set global tags `environment`, `role`, `region`.
- Set a stable `hostname`.
- Enable all six input plugins.
- Configure only one output plugin matching the target version.
- Provide tokens/credentials via environment variables or a secret store.

### Step 3 — Verify Inputs

Run:

~~~bash
sudo telegraf --config /etc/telegraf/telegraf.conf --test
~~~

Save the test output and confirm six measurements appear. If any measurement is missing, stop here and fix the input/permissions before writing.

### Step 4 — Write One Pass

Run:

~~~bash
sudo telegraf --config /etc/telegraf/telegraf.conf --once --debug
~~~

Inspect the output logs. Then query InfluxDB by host and the recent time range.

### Step 5 — Query at Least Three Metric Types

- CPU: `cpu=cpu-total`, field `usage_idle`.
- RAM: field `used_percent`.
- Disk: `path=/`, field `used_percent`.
- Recommended additional checks: network `bytes_recv` and disk I/O `read_bytes`.

### Step 6 — Run as a Service

Once the one-shot write succeeds, enable the service and wait at least 3–5 interval cycles. Query again to verify timestamps continue advancing.

### Step 7 — Test Failure Scenarios

In the lab:
- Change the bucket/database to a wrong name and observe output errors.
- Set `interfaces` to a nonexistent interface name and observe `net` metrics disappear.
- Set `percpu=false` and compare the CPU series count.
- Add an incorrect `namepass` filter and observe measurements getting dropped.
- Restore the valid config and confirm metrics return.

Never perform tests that disrupt production agents or alter system permissions on live machines.

### Acceptance Criteria

- [ ] `telegraf version` returns the running version.
- [ ] `--input-list` includes the required plugins.
- [ ] `--test` produces `cpu`, `mem`, `disk`, `diskio`, `net`, `system`.
- [ ] The `host` tag accurately identifies the machine.
- [ ] Global tags are attached to metrics.
- [ ] CPU includes total CPU and/or per-core metrics as configured.
- [ ] RAM includes `used_percent` and `available_percent` if supported.
- [ ] Disk includes critical mount points.
- [ ] Disk I/O includes monitored block devices.
- [ ] Network includes monitored interfaces.
- [ ] Output plugin matches the InfluxDB version.
- [ ] `--once` writes metrics to the right database/bucket.
- [ ] Verification queries return data within the expected time range.
- [ ] The service continuously writes new samples on interval.
- [ ] No real tokens/secrets exist in shared config files or Git.

---

## 12. Official References

1. [Telegraf configuration file](https://docs.influxdata.com/telegraf/v1/configuration/file/) — TOML, global tags, agent settings, and plugin structure.
2. [Telegraf commands and flags](https://docs.influxdata.com/telegraf/v1/commands/) — `--test`, `--once`, input/output filters, and debug.
3. [Collect data with input plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/) — how input plugins collect and feed metrics into the pipeline.
4. [CPU input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/cpu/) — per-CPU, total CPU, and usage fields.
5. [Memory input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/mem/) — RAM, used/available, and extended statistics.
6. [Disk input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/disk/) — mount points, filesystem tags, `used_percent`, and access permissions.
7. [DiskIO input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/diskio/) — block device counters, bytes, and I/O timing.
8. [Network input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/net/) — interface metrics, bytes, packets, errors, and drops.
9. [System input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/system/) — load average, uptime, CPU count, and users.
10. [InfluxDB v1.x output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb/) — database, retention policy, and credentials.
11. [InfluxDB v2.x output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) — URL, token, organization, and bucket.
12. [InfluxDB v3.x output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/) — Telegraf v1.38.0+ requirement, database, token, and WAL sync.
13. [Troubleshoot Telegraf](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/) — test mode, once mode, file output, and debug.
14. [Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/get-started/query-influxdb/) — range, filter, and field/tag queries.
15. [Perform a basic SQL query in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/) — SELECT, FROM, WHERE, and time predicates.

**Takeaway:** `--test` proves inputs can read and produce metrics; `--once` proves the pipeline can deliver metrics to the output. Only when direct queries against the target database/bucket return points with the expected host, fields, and timestamps is the practice complete. Only then should you switch Telegraf to a continuous service and build dashboards/alerts on verified data.
