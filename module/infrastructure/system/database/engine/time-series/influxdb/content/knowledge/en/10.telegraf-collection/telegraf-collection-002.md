# Configuration File Structure and Pre-Send Data Verification

> **Chapter:** Collection with Telegraf  
> **Scope:** Organizing Telegraf configuration files, understanding configuration block roles, splitting plugins across files, configuring agent and outputs, protecting connection credentials, and verifying metrics before enabling the write flow. This lesson focuses on the **configuration lifecycle and verification workflow**, without going deep into JSON/CSV to Line Protocol conversion.
>
> **Context:** Telegraf collects host, sensor, and event metrics; data is processed via processors/aggregators and sent to InfluxDB. A good configuration must be readable, testable, environment-separated, catch errors before sending, and run stably as a background service.

## 1. How Does Telegraf Read Configuration and Build the Metrics Flow?

Telegraf is a plugin-based data collection agent. One process can load multiple inputs, processors, aggregators, and outputs. Configuration determines:

- **What to collect:** CPU, memory, disk, network, MQTT, HTTP, SNMP, files, or custom sources.
- **How to process:** rename measurements/fields, add/drop tags, filter metrics, normalize, or aggregate.
- **Where to send:** InfluxDB 1.x, InfluxDB 2.x, InfluxDB 3 via compatible outputs, files, or other systems.
- **When to run:** input intervals, flush timing, batching, and buffering.
- **How to verify:** load config, test-run inputs, inspect output metrics, send once to a test destination, and read back.

~~~mermaid
flowchart LR
    A["TOML file"] --> B["Telegraf loads config"]
    B --> C["Inputs: collect"]
    C --> D["Processors: transform / filter"]
    D --> E["Aggregators: summarize (if any)"]
    E --> F["Outputs: send batch"]
    F --> G["InfluxDB / File / Other target"]
    H["--test / --once / --debug"] -.-> C
    H -.-> F
~~~

An internal **metric** typically has a measurement name, tags, fields, and a timestamp. Input plugins create metrics; processors can modify or drop metrics; aggregators create windowed summary metrics; outputs serialize and send. Each plugin has its own options, so configurations must match the **installed Telegraf and plugin versions**.

### 1.1. Overall Structure of a TOML File

A Telegraf file usually contains the following groups:

| Block | TOML Syntax | Role |
| --- | --- | --- |
| Agent | `[agent]` | Collection interval, batch, buffer, flush, hostname |
| Input | `[[inputs.<plugin>]]` | Metric sources |
| Processor | `[[processors.<plugin>]]` | Metric transformation/filtering |
| Aggregator | `[[aggregators.<plugin>]]` | Generate aggregated metrics |
| Output | `[[outputs.<plugin>]]` | Metric destinations |
| Secret store | `[[secretstores.<plugin>]]` | Provide secrets via supported mechanisms |

Double square brackets `[[...]]` denote a **plugin instance** in a TOML array. Multiple inputs of the same type or multiple outputs can be declared; instances can have different options. The `[agent]` block is a shared configuration table, usually declared once in the combined configuration.

Minimal skeleton example:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
~~~

This example collects CPU and memory, then writes metrics as Line Protocol to stdout for inspection. Without an InfluxDB output, no data is written to the database.

---

## 2. Agent Configuration: Interval, Batch, Buffer, and Flush

The `[agent]` block affects every plugin in the process. This is where collection cadence and sending cadence are decided.

~~~toml
[agent]
  interval = "10s"
  round_interval = true
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  flush_interval = "10s"
  flush_jitter = "2s"
  precision = "1s"
  hostname = "edge-gateway-01"
  omit_hostname = false
~~~

| Option | Meaning | How to Choose |
| --- | --- | --- |
| `interval` | How often inputs are called to collect | Choose based on metric rate of change and source load |
| `round_interval` | Align collection schedule to interval boundaries | Useful when you want agents on near-synchronized schedules |
| `metric_batch_size` | Maximum metrics in a single batch sent to an output | Increasing can reduce request overhead, but large batches need more memory and larger payloads |
| `metric_buffer_limit` | Maximum buffered metrics per output when destination is slow/disconnected | Must suffice to absorb brief outages; does not replace a durable queue |
| `flush_interval` | Cadence at which Telegraf attempts to flush batches to outputs | Can match `interval` or be longer depending on acceptable latency |
| `flush_jitter` | Adds random offset to flush schedule | Reduces multiple agents hitting the target simultaneously |
| `precision` | Timestamp precision of metrics | Do not raise precision beyond actual source fidelity |
| `hostname` | Default `host` tag value attached to metrics if applicable | Should be stable and free of sensitive data |
| `omit_hostname` | Omit default `host` tag | Use when another identifier tag exists or for consistent schemas |

### 2.1. Understanding the Relationship Between Interval, Batch, and Buffer

Suppose an agent collects 500 metrics every 10 seconds and flushes every 10 seconds:

- Each cycle produces about 500 metrics.
- `metric_batch_size = 1000` allows one batch to fit that amount.
- `metric_buffer_limit = 10000` per output can hold roughly 20 cycles at 500 metrics/cycle, assuming no other factors change metric counts.

This is only a **count estimate**, not a guarantee of retaining 200 seconds of data in every scenario. Metrics can spike, processors/aggregators can multiply or reduce counts, and buffers can fill before the output recovers.

If an output is slow:

1. Telegraf keeps collecting metrics while buffer space remains.
2. The output retries sending according to plugin mechanics.
3. When the buffer is full, new metrics may be dropped; logs will indicate the output cannot keep up.
4. Increasing the buffer only extends outage tolerance while increasing RAM usage; fix the root cause of slow outputs or design durable queueing at another layer if zero data loss is required.

**Do not set `metric_buffer_limit` too low relative to batch size**, or outputs may not accumulate enough metrics to form full batches as intended. Nor should you set a huge buffer without estimating RAM across the number of agents and outputs.

### 2.2. Choosing Interval by Data Type

| Source | Illustrative Interval | Considerations |
| --- | --- | --- |
| Host CPU/memory | `10s` | Low read cost, sufficient for operational dashboards |
| Filesystem capacity | `1m` | Rarely needs per-second polling |
| Slow temperature sensor | Per sensor cadence, e.g., `30s` | Do not fabricate duplicate samples between measurements |
| Message queue | `5s`–`10s` | Balance API rate and backlog detection |
| Instantaneous events | Driven by event source, not necessarily polled on an interval | Distinguish event-driven from polling |

A shorter interval does not automatically make data more accurate. If a source only updates once per minute, polling every second repeats the same value. If every event must be stored, choose an event-capable input/plugin rather than simulating with polling.

---

## 3. Declaring Inputs: Collect Only What Is Needed

Each `[[inputs.<plugin>]]` is an input instance. Linux host example:

~~~toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false

[[inputs.mem]]

[[inputs.disk]]
  ignore_fs = ["tmpfs", "devtmpfs", "overlay"]

[[inputs.net]]
  interfaces = ["eth0", "ens*"]
~~~

Some principles:

- Enable only the metrics you will use. `percpu = true` adds per-core dimensionality; enable it only when dashboards require per-core analysis.
- Filter irrelevant filesystems/interfaces to reduce metric count and cardinality.
- Verify actual interface names on target machines; do not copy `eth0` from a sample host if the machine uses `ens160`.
- Input plugins may require specific OS permissions, packages, or endpoints. Valid TOML syntax does not guarantee the plugin has permission to read the source.
- For cross-OS plugins, options can differ; check the plugin page for your installed Telegraf version.

### 3.1. One Plugin, Multiple Instances

You can declare multiple instances of the same plugin when two endpoints or two filters are needed:

~~~toml
[[inputs.http]]
  urls = ["https://api-a.example.net/metrics"]
  method = "GET"
  timeout = "5s"

[[inputs.http]]
  urls = ["https://api-b.example.net/metrics"]
  method = "GET"
  timeout = "5s"
~~~

Two instances produce metrics from two sources. If they generate identical measurement/tag/timestamp combinations, consider source identification to avoid collisions or ambiguity. Do not rely on config filenames to auto-tag metrics; declare source dimensions explicitly in metrics or processors.

### 3.2. Check Plugin Options Before Writing Configuration

Telegraf has many plugins and options change across releases. On a host with the target binary installed:

~~~bash
telegraf --version
telegraf --usage cpu
telegraf --usage mem
telegraf --usage influxdb_v2
~~~

`--usage` prints configuration guidance for plugins compiled into the binary. If a plugin is missing from your build or named differently, do not copy options from a guide for another release. Check the plugin directory and matching release before deploying.

---

## 4. Processors and Aggregators: Placing Processing in the Right Stage

### 4.1. Processors Modify Metrics Before Output

Processors can rename measurements/fields, convert types, add tags, filter, or transform metrics. Example renaming a field for consistent naming:

~~~toml
[[processors.rename]]
  [[processors.rename.replace]]
    measurement = "cpu"
    field = "usage_user"
    dest = "cpu_user_pct"
~~~

Only enable processors with a clear schema goal. If dashboards query `usage_user`, renaming it to `cpu_user_pct` breaks existing queries. When migrating, emit both old and new fields in parallel during transition or update consumers on a planned schedule.

### 4.2. Aggregators Create Summary Metrics

Aggregators receive metrics over a window or plugin rule and emit new metrics. For example, `basicstats` generates basic statistics from numeric fields:

~~~toml
[[aggregators.basicstats]]
  period = "1m"
  drop_original = false
  stats = ["mean", "max", "min"]
~~~

Aggregator configurations must be verified against the current version/plugin; some aggregators require explicit field or metric selection. Verify output with `--test`/`--once` and inspect aggregated metric names, timestamps, and tags.

**Do not confuse Telegraf aggregators with InfluxDB automatic retention/downsampling.** Telegraf generates aggregated metrics prior to writing; retention policies/buckets only manage storage duration, not automatic mean/max calculation.

### 4.3. Watch Processing Order

Logically, the flow is input → processor → aggregator → output, though plugins can have specific ordering rules and options. If a processor renames a field, the aggregator must reference the post-transform name. If an aggregator drops originals, dashboards lose raw data from that output. Verify exact output metrics in a test environment before enabling production configurations.

---

## 5. Output: Choosing the Right Destination and Connection Settings

### 5.1. Sending to InfluxDB 2.x OSS

Example output plugin:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory"
  bucket = "metrics_raw"
  timeout = "5s"
~~~

Fields to verify:

| Option | Question |
| --- | --- |
| `urls` | Are host, port, HTTP/HTTPS, and region right? |
| `token` | Does the token have write permission on the right bucket? |
| `organization` | Does the organization exist with the exact name/ID? |
| `bucket` | Does the bucket match the intended retention and environment? |
| `timeout` | Is it appropriate for network latency and endpoint responsiveness? |

For InfluxDB 1.x, use `[[outputs.influxdb]]` with URL/database/retention policy. For InfluxDB 3, output selection depends on the product: Core/Enterprise can use the native v3 output on supported Telegraf versions, whereas some managed services use v2-compatible APIs. Do not simply swap a v2 URL for a v3 URL while keeping options unchanged without checking plugin and product docs.

### 5.2. File Output to Inspect Metrics

When you only want to view data after input/processor/aggregator stages:

~~~toml
[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
~~~

File output is helpful for viewing metrics as Line Protocol. In `--once` mode, if both file output and InfluxDB output are configured, Telegraf sends metrics to **both outputs**. Avoid letting test outputs accidentally write into production.

### 5.3. Multiple Outputs Mean Fan-Out

You can configure a file output and an InfluxDB output simultaneously, or two different endpoints. Each output has its own buffer and can fail independently. If one output slows down, the other can keep running; monitor logs for each output separately. Do not treat fan-out as a durable backup mechanism unless completeness checks and replay workflows are explicitly designed.

---

## 6. Splitting Configuration into Multiple Files for Maintainability

When an agent collects from many sources, a single file grows long and hard to review. Telegraf supports loading a main config file alongside a directory of additional configs.

Linux layout example:

~~~text
/etc/telegraf/
  telegraf.conf
  telegraf.d/
    10-input-host.conf
    20-input-http.conf
    30-processors.conf
    90-output-influx.conf
~~~

The main file holds global settings:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
~~~

File `10-input-host.conf`:

~~~toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]
~~~

File `90-output-influx.conf`:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory"
  bucket = "metrics_raw"
~~~

Run:

~~~bash
telegraf \
  --config /etc/telegraf/telegraf.conf \
  --config-directory /etc/telegraf/telegraf.d \
  --test
~~~

`--config-directory` loads configuration files ending in `.conf` in the specified directory. Keep only valid Telegraf configs there; avoid putting backups, temp files, or old versions with `.conf` extensions in that directory because they will also be loaded.

### 6.1. Principles for Splitting Files

- One file per related input group, one for processors, one for outputs.
- Keep `[agent]` in the main file to prevent duplicating or losing track of global settings.
- Name files in readable order; however, **do not rely on filenames to guarantee plugin execution order**.
- Avoid unintentionally duplicating outputs; two instances pointing to the same endpoint can send duplicate data.
- Keep endpoints and secrets separate per environment (dev/staging/prod).
- When deploying, inspect the **actual set of loaded files**, not just the main file.

### 6.2. Loading a Dedicated File for Testing

You can pass `--config` directly to a test file:

~~~bash
telegraf --config ./telegraf-lab.conf --test
~~~

When running as a service, make sure the service points to the intended config path. One terminal run with a lab file does not prove the systemd/Windows service loads the same file.

---

## 7. Environment Variables and Protecting Tokens

Never place real tokens in committed configuration files. Telegraf supports environment variable substitution in configs:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.net"]
  token = "${INFLUX_TOKEN}"
  organization = "factory"
  bucket = "metrics_raw"
~~~

On Linux shell:

~~~bash
export INFLUX_TOKEN="token-value-from-secret-store"
telegraf --config telegraf.conf --test
~~~

On Windows PowerShell:

~~~powershell
$env:INFLUX_TOKEN = "token-value-from-secret-store"
telegraf.exe --config .\telegraf.conf --test
~~~

Operational notes:

- Variables must exist in the **environment of the Telegraf process itself**. Variables exported in an interactive terminal do not automatically appear in a Windows service or systemd unit.
- When running Telegraf as a service, configure variables via the OS service/secret manager; after changes, restart the service following standard procedure.
- Grant least-privilege tokens, usually write-only to the required bucket.
- Restrict read permissions on config files and logs; avoid printing tokens to stdout/debug logs.
- Do not pass real tokens on the command line where they may appear in process lists or shell history.
- Use secret-store plugins if supported by your version and deployment; verify plugin/config against release docs rather than assuming every build includes them.

**Safety check:** in logs or config output, only confirm that variables resolved and connections succeeded; never paste token values into tickets, chats, or reports.

---

## 8. Pre-Send Verification Workflow

No single command proves the entire pipeline is healthy. Use different Telegraf modes for different goals.

### 8.1. Checking Binary Version and Plugin Usage

~~~bash
telegraf --version
telegraf --usage cpu
telegraf --usage influxdb_v2
~~~

Confirm the binary matches the expected version and contains the required plugins. If a config was written for a newer Telegraf 1.x release while the server runs an older version, new options may be rejected or plugins may not exist.

### 8.2. `--test`: Trial Collection and Metric Printing

~~~bash
telegraf --config telegraf.conf --test
~~~

`--test` invokes inputs once and prints metrics to stdout. This checks:

- Whether input plugins initialize and read their sources.
- Whether metrics are produced.
- Whether measurements, tags, fields, and timestamps make sense.
- Whether processors accidentally drop everything or rename incorrectly.

**Critical limitation:** `--test` does not run the normal output path to confirm writes to InfluxDB. Seeing metrics on screen **does not prove the token, bucket, DNS, TLS, or write permissions are correct**.

If no metrics appear, check the input plugin, OS permissions, source endpoint, filters, and input wait times. Some inputs need time or events before emitting data.

### 8.3. `--once`: Collect Once and Send via Real Outputs

~~~bash
telegraf --config telegraf.conf --once
~~~

`--once` runs inputs once and flushes metrics to configured outputs. This is an integration test with real side effects. Before running:

1. Point outputs to a lab database/bucket or staging environment.
2. Ensure inputs do not generate an excessively large metric volume.
3. Verify token and target destination.
4. Run once, inspect exit code/logs.
5. Query the exact time range in InfluxDB to confirm data actually arrived.

If run against production outputs, `--once` **still writes real data**. Never treat it as a dry run.

### 8.4. `--debug`: Observing Continuous Execution

~~~bash
telegraf --config telegraf.conf --debug
~~~

Debug mode increases logging detail for investigating plugins, batches, outputs, and connection errors. Use briefly and protect logs since operational details can be sensitive. Revert to normal log levels once resolved.

### 8.5. Comparing Modes

| Command | Inputs Executed | Outputs Called via Normal Flow | Purpose |
| --- | --- | --- | --- |
| `telegraf --version` | No | No | Verify binary |
| `telegraf --usage <plugin>` | No | No | Inspect plugin options |
| `telegraf --test` | Yes, once | **No** | Inspect metrics before sending |
| `telegraf --once` | Yes, once | **Yes** | Test real writing |
| `telegraf --debug` | Yes, continuously | Yes | Operational troubleshooting |

`--test` and `--once` do not replace each other. Use `--test` to inspect metric contents; use `--once` against a safe target to verify end-to-end output.

---

## 9. Verifying Metrics Before Sending: Reading Output Correctly

Suppose `--test` prints:

~~~text
cpu,cpu=cpu-total,host=edge-01 usage_idle=91.2,usage_system=3.4,usage_user=5.4 1765000000000000000
mem,host=edge-01 available=4294967296i,used_percent=37.5 1765000000000000000
~~~

Before sending, check:

| Check | Passing Example | Needs Review |
| --- | --- | --- |
| Measurement | `cpu`, `mem` | Dynamic names changing every run |
| Host tag | Stable `host=edge-01` | Empty host or wrong machine |
| CPU tag | `cpu=cpu-total` when total is needed | Unexpected per-run values |
| Field types | `available` integer, `used_percent` float | Numeric fields turned into strings |
| Timestamp | Close to measurement time | Year 1970 or far future due to precision |
| Metric count | Matches input/device count | Sudden spike from enabling `percpu` or duplicate inputs |
| Processors | Names/fields match contract | Fields dropped or renamed unexpectedly |

Because `--test` prints Line Protocol, it validates **output after inputs and processors/aggregators**. Focus on confirming the Telegraf configuration generates the expected metrics.

### 9.1. Counting Metrics and Spotting Missing Sources

With 4 network interfaces, `inputs.net` can produce multiple metrics per interface. If the config specifies `interfaces = ["eth0"]` while the actual host only has `ens160`, the input may return fewer metrics than expected. Check the source itself and filters before modifying outputs.

For CPU, `percpu = true` generates metrics for each core plus the total. If dashboards only need total CPU, `percpu = false`, `totalcpu = true` cuts metric volume right at input configuration.

### 9.2. Verifying Output with a Single Write

After `--once`, verify in InfluxDB:

- Query the right database/bucket.
- Select the time range just executed, not an old historical range.
- Check measurement and `host`/`device` tags.
- Count a specific field to avoid confusing result rows with point counts.
- Compare write timestamps with input cadence.
- If the output returns an error, check status and body/logs; HTTP 204 applies only to write APIs contracted to return 204.

One error-free run does not prove the agent can survive a 10-minute network drop or a 10x traffic surge. After basic verification, run an appropriate soak test and monitor buffers/outputs.

---

## 10. Complete Sample Configuration for a Linux Host

The example below collects CPU, memory, and disk, adding a file output to observe and an InfluxDB 2.x output to write. Use in **lab/staging**; with two outputs, metrics fan out to both.

~~~toml
[agent]
  interval = "10s"
  round_interval = true
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  flush_interval = "10s"
  flush_jitter = "2s"
  precision = "1s"
  hostname = "edge-gateway-01"
  omit_hostname = false

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[inputs.disk]]
  ignore_fs = ["tmpfs", "devtmpfs", "overlay"]

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory"
  bucket = "metrics_raw"
  timeout = "5s"
~~~

Testing workflow:

~~~bash
# 1. Inspect output metrics; does not send to output plugins normally
telegraf --config ./telegraf.conf --test

# 2. Send once to configured outputs
telegraf --config ./telegraf.conf --once

# 3. When detailed troubleshooting is needed, run a debug process separately
telegraf --config ./telegraf.conf --debug
~~~

In step 1, `--test` confirms metrics. In step 2, both file output and InfluxDB receive metrics per configuration. Do not run `--once` if you do not want to write into the configured bucket.

### 10.1. Separating Production Outputs from Testing

A safe practice is maintaining a `telegraf-lab.conf` using a file output or lab bucket, while the production file is only loaded by the service after validation. Do not share production tokens in lab files unnecessarily.

Example lab output config:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_LAB_TOKEN}"
  organization = "factory_lab"
  bucket = "telegraf_test"
~~~

Changing input/processor config does not have to alter outputs; maintaining this boundary lets you test metrics without polluting operational data.

---

## 11. Running Telegraf as a Service and Inspecting the Active Config

Manual terminal runs and service execution are two different contexts. A service can have a different binary, config path, environment, user, and working directory.

### 11.1. Linux with systemd

Check status:

~~~bash
systemctl status telegraf
~~~

Follow logs:

~~~bash
journalctl -u telegraf -f
~~~

After changing config or environment, restart per operational procedures:

~~~bash
sudo systemctl restart telegraf
~~~

`systemctl status` confirms whether the service is running; `journalctl` reveals plugin init or write errors. Never assume `export INFLUX_TOKEN=...` in a terminal reached the systemd service. Service environments must be configured via unit/drop-in files or a proper secret mechanism, followed by reload/restart per host procedure.

### 11.2. Windows Service

On Windows, verify the Telegraf service uses the intended executable and config arguments. Use Services or service management tools to inspect status; check Event Viewer or the configured log path. When testing in PowerShell, `$env:INFLUX_TOKEN` exists only in child processes of that shell and does not apply to an already-running Windows service.

### 11.3. Verifying Config Path and Config Fragments

When the service does not pick up new configuration:

- Inspect `--config` and `--config-directory` arguments.
- Verify the service account has read permissions on the files.
- Check that fragment files end in `.conf` and have valid TOML syntax.
- Confirm the service restarted and the new process is running.
- Check startup logs to see which plugins loaded.

A valid file in a user home directory does not prove the service has permission to read it.

---

## 12. Common Configuration Errors and Troubleshooting

| Symptom | Common Cause | How to Investigate |
| --- | --- | --- |
| `Error parsing ...` | Invalid TOML syntax, quotes/brackets, or wrong type | Run `--test`, check filename and error line |
| Empty environment variable | Variable missing in process environment | Check service environment and variable name |
| Input produces no metrics | Plugin lacks permissions, wrong endpoint/interface, overly narrow filter | Use `--usage`, run `--test`, inspect input logs |
| `--test` shows metrics but InfluxDB has no data | `--test` does not run normal output writes | Run `--once` with a lab bucket and read back |
| `401` or `403` | Wrong/expired token or insufficient permissions | Verify token and bucket write permissions |
| DNS/TLS/timeout | Wrong host, CA, proxy, firewall, or timeout | Test network connectivity from the Telegraf host itself |
| Output queue/buffer full | Slow destination or prolonged disconnect | Inspect output logs, batch, buffer, throughput |
| Field type conflict | Source sends same field with differing types | Normalize types before output; check target schema |
| Timestamp in 1970/future | Wrong precision or timezone | Verify event time and units |
| Duplicate metrics | Two config fragments loading the same input or two parallel agents | Check services/processes and loaded config set |
| Dashboard missing new host | Hostname omitted, wrong tag filter, or input missing tag | Inspect `--test` metric and query time range |
| Old plugins still active after restart | Service loads another config or restart failed | Check process args, service status, and startup logs |

### 12.1. A Short Investigation Sequence

1. Confirm exact binary and version: `telegraf --version`.
2. Confirm exact config files: `--config` path and `--config-directory`.
3. Check plugin options: `telegraf --usage <plugin>`.
4. Run `--test` to verify inputs and metrics.
5. If metrics look right, run `--once` to a lab destination to verify outputs.
6. Query InfluxDB and inspect timestamps, measurements, tags, and fields.
7. If failures happen only under the service, compare environment, user, file permissions, network, and service arguments.

Do not change input, processor, output, token, and interval simultaneously during one investigation; change one factor at a time to identify where the fix occurred.

---

## 13. Pre-Release Configuration Checklist

### Structure and Version

- [ ] Confirmed Telegraf version and that required plugins exist in the binary.
- [ ] `[agent]` is declared once in the combined configuration.
- [ ] Each input/processor/aggregator/output uses valid `[[...]]` syntax.
- [ ] Fragment files live in the right directory and contain only intended configuration.
- [ ] No unintended duplicate plugin instances or parallel services are running.

### Collection and Processing

- [ ] Inputs have access permissions to sources and filter the right interfaces/endpoints.
- [ ] Intervals match source cadence.
- [ ] Processors do not drop fields/tags required by consumers.
- [ ] Aggregators generate correct stats, windows, and timestamps if used.
- [ ] `--test` produces metrics with accurate measurements, tags, fields, and timestamps.

### Sending and Operations

- [ ] Output matches destination product host, scheme, org, bucket/database, and API.
- [ ] Tokens are absent from public source control and have least privilege.
- [ ] `--once` succeeded against a lab/staging target.
- [ ] Queried InfluxDB to confirm end-to-end delivery.
- [ ] Batch, buffer, flush, and timeout fit real load.
- [ ] Service account has file read permissions and receives environment variables.
- [ ] Logging/monitoring is set up for output errors, buffers, drops, and service restarts.
- [ ] Previous configuration backup and rollback plan are in place.

**Operational principle:** A configuration is only considered ready when all three layers pass: **Telegraf loads the right config**, **inputs produce the right metrics**, and **outputs deliver to the right target**. `--test` validates collection; `--once` against a test environment validates the write path; service logs confirm the live process runs with the expected files and permissions.

## Official References

1. [Telegraf — Configuration options](https://docs.influxdata.com/telegraf/v1/configuration/) — configuration structure, agent, config files, and plugins.
2. [Telegraf — Command line options](https://docs.influxdata.com/telegraf/v1/commands/) — `--config`, `--config-directory`, `--test`, `--once`, `--debug`, `--usage`.
3. [Telegraf — Input plugins](https://docs.influxdata.com/telegraf/v1/plugins/#input-plugins) — collection plugin directory.
4. [Telegraf — Processor plugins](https://docs.influxdata.com/telegraf/v1/plugins/#processor-plugins) — metric transformation/filtering.
5. [Telegraf — Aggregator plugins](https://docs.influxdata.com/telegraf/v1/plugins/#aggregator-plugins) — metric aggregation.
6. [Telegraf — Output plugins](https://docs.influxdata.com/telegraf/v1/plugins/#output-plugins) — metric destinations.
7. [Telegraf — InfluxDB v2 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) — token, org, and bucket configuration.
8. [Telegraf — File output](https://docs.influxdata.com/telegraf/v1/output-plugins/file/) — observing metrics/Line Protocol.
9. [Telegraf — Environment variables](https://docs.influxdata.com/telegraf/v1/configuration/#environment-variables) — substituting environment variables in configs.
10. [Telegraf — Installation](https://docs.influxdata.com/telegraf/v1/installation/) — installing and running the agent by OS.
