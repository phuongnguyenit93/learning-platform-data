# Role of Chronograf and Kapacitor in the TICK Stack Using InfluxDB 1.x

> **Chapter:** Dashboards and Alerts. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson explains two commonly confused components in the TICK stack: Chronograf is the UI for exploring data, building dashboards, and managing rules; Kapacitor is the time-series processing engine that runs TICKscripts, detects conditions, and sends alerts or runs ETL tasks. InfluxDB 1.x remains the primary data store; Telegraf collects and writes measurements.

## 1. Objectives and Scope

A monitoring system must answer three distinct questions:

- What do current and historical data look like? Dashboards and Data Explorer solve this.
- When does a condition require notification? The alert engine evaluates conditions and dispatches alerts.
- How do you process data continuously or in windows to generate alerts, transform data, or detect anomalies? That is Kapacitor's job.

After this lesson, learners will be able to:

1. Explain the roles of Telegraf, InfluxDB, Chronograf, and Kapacitor in TICK.
2. Distinguish Chronograf from Kapacitor and understand how they interact.
3. Connect Chronograf to InfluxDB 1.x and Kapacitor.
4. Use the InfluxQL Data Explorer, dashboards, template variables, and dashboard JSON.
5. Distinguish Kapacitor stream tasks from batch tasks.
6. Read and write basic TICKscripts for threshold alerts and deadman alerts.
7. Define, enable, disable, inspect tasks, and monitor InfluxDB subscriptions.
8. Securely operate service ports, credentials, and configuration stores of the TICK stack.

**Version scope:** this lesson focuses on InfluxDB 1.x with InfluxQL, Chronograf 1.x, and Kapacitor 1.x. TICKscript examples and CLI commands belong to Kapacitor v1. InfluxDB 2.x can use some compatibility APIs in Chronograf; the 2.x bucket/Flux Tasks model and InfluxDB 3 Explorer/Alerting are outside the scope of this lesson.

## 2. What Is the TICK Stack?

TICK is an acronym for four components:

| Component | Primary Role | What It Is Responsible For |
| --- | --- | --- |
| **T — Telegraf** | Collection | Reads metrics from OS, apps, databases, devices, and services; normalizes and sends line protocol |
| **I — InfluxDB** | Storage and querying | Stores time series by database/retention policy/measurement; provides InfluxQL and HTTP API |
| **C — Chronograf** | User interface | Data Explorer, dashboards, Host List, connection setup, and UI for managing Kapacitor alert rules |
| **K — Kapacitor** | Processing and alerting | Receives streams or queries batches, transforms/analyzes data via TICKscript, triggers alerts, ETL, or automated actions |

### 2.1. Data Flow Diagram

~~~mermaid
flowchart LR
    A[Host / application / sensor] --> B[Telegraf]
    B -->|line protocol write| C[(InfluxDB 1.x)]
    C -->|InfluxQL query| D[Chronograf Data Explorer]
    C -->|read data| E[Chronograf dashboards]
    C -->|subscription: stream points| F[Kapacitor stream task]
    F --> G[TICKscript pipeline]
    C -->|periodic query: batch data| H[Kapacitor batch task]
    H --> G
    D --> E
    E --> I[Operator]
    G --> J[Alert / log / HTTP / Slack / PagerDuty]
    G -->|optional ETL output| C
    K[Chronograf Alert Rule Builder] -->|define / manage task| F
    K -->|define / manage task| H
~~~

Key takeaway: Chronograf is not where alert conditions execute. Chronograf provides the UI to create and manage rules; Kapacitor executes the tasks. Dashboards only read and display data from InfluxDB—they do not replace an alert engine.

### 2.2. Different Read and Processing Flows

- Chronograf queries InfluxDB when a user opens Data Explorer or a dashboard.
- Kapacitor stream tasks receive newly written points via InfluxDB subscriptions.
- Kapacitor batch tasks periodically query InfluxDB to fetch a data interval and process it.
- Kapacitor can write transformed results back into InfluxDB, but you must avoid looping writes back into the exact measurement the task reads.

## 3. Versions and Technology Boundaries

| Component | Version in Lesson | Common Protocol/Language | Default Port |
| --- | --- | --- | --- |
| InfluxDB OSS/Enterprise | 1.x | HTTP API, InfluxQL, line protocol | TCP 8086 |
| Telegraf | 1.x | Input/output plugins, line protocol | Depends on plugin; agent typically initiates outbound connections |
| Chronograf | 1.x (1.11.x branch in current docs) | HTTP UI, InfluxQL queries to InfluxDB | TCP 8888 |
| Kapacitor | 1.x | HTTP API/CLI, TICKscript, InfluxDB subscriptions | TCP 9092 |

Ports are defaults; deployments may change them via configuration or reverse proxies. Kapacitor can use random UDP ports for subscriptions if configured with UDP subscription protocol; examples in this lesson use HTTP subscriptions over TCP 9092.

Do not confuse these models:

- InfluxDB 1.x + Chronograf + Kapacitor: classic TICK stack, InfluxQL and TICKscript.
- InfluxDB 2.x: organizes data by organization/bucket, with Flux Tasks as the built-in 2.x task engine. Chronograf can still be used in certain compatibility scenarios, but it does not turn Flux Tasks into Kapacitor tasks.
- InfluxDB 3.x: uses Explorer and processing/alerting mechanisms suited to the 3.x line; do not use TICKscript/Kapacitor 1.x as the default architecture for new deployments.

## 4. Chronograf: Exploration and Observation UI

### 4.1. Connecting to InfluxDB 1.x

Chronograf is a web application. After installing and starting it, open:

~~~text
http://localhost:8888
~~~

In Configuration, add an InfluxDB source with:

- **Connection URL:** InfluxDB hostname/IP and HTTP port, defaulting to `http://influxdb:8086`.
- **Connection Name:** an identifiable name, e.g., `production-influxdb`.
- **Username/Password:** fill only when InfluxDB authentication is enabled.
- **Telegraf Database Name:** database where Telegraf writes metrics, commonly `telegraf`.
- **Default Retention Policy:** default retention policy, commonly `autogen` unless configured otherwise.

Once added, Chronograf uses that connection in Data Explorer, Host List, and dashboards. A database connection can use a read-only account; an administrator account is not required.

### 4.2. Data Explorer and InfluxQL

Data Explorer allows you to:

1. Select a database and retention policy.
2. Select measurements, fields, and tags.
3. Build queries or enter InfluxQL directly.
4. Select time ranges and intervals.
5. Inspect results as charts or tables.

Example querying average CPU idle per host over 15 minutes:

~~~sql
SELECT mean("usage_idle")
FROM "telegraf"."autogen"."cpu"
WHERE time > now() - 15m
GROUP BY time(30s), "host"
fill(null)
~~~

This is InfluxDB 1.x InfluxQL. `GROUP BY time(30s)` builds 30-second time buckets; `host` preserves per-machine grouping; `fill(null)` represents empty intervals as null rather than assuming 0.

### 4.3. Dashboards Built from Cells

A Chronograf dashboard consists of multiple cells. Each cell has a query, visualization type, display options, size, and color options. Common steps:

1. Open Dashboards and create a new dashboard.
2. Add cells using queries from Data Explorer.
3. Select an appropriate visualization: line, single stat, gauge, table, or other types available in your installed version.
4. Set titles, units, and legends so viewers understand the metrics.
5. Choose suitable time range and auto-refresh settings.
6. Arrange cells following an investigation flow: high-level overview first, then drilling into service/host/measurement details.

Chronograf includes pre-created dashboards for several Telegraf input plugins. For example, host/system dashboards depend on metrics collected by system plugins. Pre-created dashboards speed up onboarding; custom dashboards fit business-specific metrics better.

### 4.4. Template Variables

Template variables allow reusing a dashboard across databases, measurements, hosts, or environments without editing every query. Chronograf supports variable types such as:

- Database, measurement, field key, tag key, and tag value.
- User-provided CSV and Map.
- InfluxQL meta queries and text.
- Flux queries in Flux-enabled modes.

Example using variable `hostVar` in InfluxQL:

~~~sql
SELECT mean("usage_idle")
FROM "telegraf"."autogen"."cpu"
WHERE time > :dashboardTime:
  AND "host" = :hostVar:
GROUP BY time(:interval:)
fill(null)
~~~

Variable names are wrapped in colons per Chronograf template variable syntax. With predefined meta-query variables such as Tag Values, do not add extra quotes if the variable type docs specify pre-formatted values. Inspect the interpolated query after substitution to avoid quoting errors.

### 4.5. Importing, Exporting, and Storing Dashboards

Chronograf can export dashboards as JSON and import them into other instances. Export files contain dashboard definitions such as:

- Template variables.
- Cells and InfluxQL queries.
- Dimensions, visualization types, and color schemes.
- Dashboard-related configuration metadata.

JSON files do not contain time-series data. When importing into an instance with a different source name, reconcile mismatched sources so the dashboard queries the right InfluxDB connection.

Chronograf stores dashboards and connection metadata in an internal datastore `chronograf-v1.db`. Place this file on a persistent volume and back it up whenever dashboards or connections change. When upgrading Chronograf, keep the old datastore in a persistent location so configurations are not lost.

## 5. Kapacitor: Processing and Alerting Engine

### 5.1. Tasks and TICKscript

Kapacitor executes tasks. A task describes:

- Data source: measurement, database/retention policy, or query.
- Data scope: tag/group keys, time windows, and filter conditions.
- Transformations: `filter`, `eval`, `mean`, `percentile`, `derivative`, `join`, `stateCount`, or `stateDuration`.
- Conditions and actions: alerts, logs, HTTP posts, InfluxDB writes, or other event handlers.

TICKscript is Kapacitor's declarative pipeline language. A pipeline consists of chained nodes; nodes receive, transform, or trigger actions on data. The two fundamental task types are `stream` and `batch`.

### 5.2. Stream Tasks

Stream tasks process data points as they are written to InfluxDB. With InfluxDB 1.x, Kapacitor uses an InfluxDB subscription to receive a copy of newly written points:

- InfluxDB forwards points belonging to the subscribed database/retention policy to Kapacitor.
- Kapacitor ingests points, routes them through the TICKscript pipeline, and emits alerts/ETL outputs.
- This flow avoids querying InfluxDB for every incoming point and offloads processing to Kapacitor.
- Kapacitor stores required state/data on disk; Kapacitor's data directory must remain persistent.

Stream tasks suit near-real-time alerting such as CPU, latency, or sensor threshold breaches.

### 5.3. Batch Tasks

Batch tasks query InfluxDB over a time range. Tasks declare:

- `period`: length of the data window to fetch.
- `every`: how often to start a new batch.
- InfluxQL query: pulls data from the database/retention policy/measurement.

For example, `period(5m).every(1m)` means every minute Kapacitor queries the last 5 minutes of data for processing. Windows can overlap; choose `period`/`every` based on goals, query cost, and latency.

Batch tasks suit historical window evaluations, periodic aggregations, trend checks, or computations requiring re-reading stored data.

### 5.4. Comparing Stream and Batch

| Criterion | Stream | Batch |
| --- | --- | --- |
| How data arrives | InfluxDB subscription forwards new writes | Kapacitor queries InfluxDB on a schedule |
| Latency | Typically low, following write stream | Depends on `every`, `period`, and query duration |
| Load on InfluxDB | Subscription writes to Kapacitor; no per-point queries | Generates periodic queries |
| Core requirement | Healthy subscription and Kapacitor receiving points | Accurate DBRP query and time window |
| Use cases | Near-real-time thresholds, deadman, stateful tracking | Rollups, historical window evaluation, periodic reports |

The two task types cannot be mixed in a single task pipeline. Pick the task type from the initial node and specify the matching `-type` when defining the task.

## 6. TICKscript: Common Pipelines and Nodes

A pipeline usually begins with `stream` or `batch`, then uses `from()` or `query()` to specify the source. Subsequent nodes can include:

| Node / Chaining Method | Purpose |
| --- | --- |
| `from()` | Receives stream data by measurement/database/RP |
| `query()` | Runs InfluxQL to create a batch |
| `where()` | Filters by tag or field |
| `groupBy()` | Splits streams by tag dimensions |
| `window()` | Creates time windows for streams |
| `mean()`, `max()`, `percentile()` | Aggregates data |
| `eval()` | Creates or recomputes fields |
| `stateCount()`, `stateDuration()` | Counts points or duration in a state |
| `alert()` | Evaluates alert levels and sends events |
| `deadman()` | Triggers alerts when throughput drops below threshold |
| `influxDBOut()` | Writes pipeline results back into InfluxDB |

Field/tag names in lambdas use double quotes; string literals use single quotes. Never write results back into the exact same measurement and source in a way that creates an infinite feedback loop.

## 7. Stream Alert Example: Low CPU Idle

Suppose Telegraf writes measurement `cpu` with tag `host`, tag `cpu=cpu-total`, and field `usage_idle`. We want to alert when average CPU idle drops below 20% in a one-minute window.

### 7.1. TICKscript

~~~text
stream
    |from()
        .database('telegraf')
        .retentionPolicy('autogen')
        .measurement('cpu')
    |where(lambda: "cpu" == 'cpu-total')
    |groupBy('host')
    |window()
        .period(1m)
        .every(10s)
    |mean('usage_idle')
    |alert()
        .id('{{ .Name }}/{{ index .Tags "host" }}')
        .message('{{ .ID }}: CPU idle mean={{ index .Fields "mean" }}%')
        .crit(lambda: "mean" < 20.0)
        .stateChangesOnly()
        .log('/var/log/kapacitor/cpu-idle-alert.log')
~~~

Explanation:

1. `from()` ingests new points from measurement `cpu`.
2. `where()` retains only total CPU, avoiding mixing individual CPU cores.
3. `groupBy('host')` creates an independent group per host.
4. `window()` collects data over 1 minute and emits updates every 10 seconds.
5. `mean('usage_idle')` computes the average idle value for the window.
6. `alert()` sets critical severity when mean idle drops below 20.
7. `stateChangesOnly()` sends only on state transitions, preventing continuous duplicate notifications while the condition holds.

Low CPU idle generally corresponds to high busy CPU. If alerting directly on high CPU utilization, compute a new field with `eval()` such as `100.0 - usage_idle` and compare that new field against utilization thresholds.

### 7.2. Defining and Enabling the Task

Save the script as `cpu_idle_alert.tick`, then run:

~~~bash
kapacitor define cpu_idle_alert \
  -tick cpu_idle_alert.tick \
  -type stream \
  -dbrp telegraf.autogen

kapacitor enable cpu_idle_alert
kapacitor list tasks
kapacitor show cpu_idle_alert
~~~

Newly created tasks start disabled. `define` registers the TICKscript and DBRP; `enable` starts execution. When editing scripts, update the task via CLI/API and disable/enable again if running tasks need to reload changes.

## 8. Batch Task Example: Checking CPU over Historical Windows

A batch task can compute the mean CPU idle of the last 5 minutes, running every minute:

~~~text
batch
    |query('SELECT mean("usage_idle") AS "idle" FROM "telegraf"."autogen"."cpu" GROUP BY "host", "cpu"')
        .period(5m)
        .every(1m)
    |alert()
        .id('{{ .Name }}/{{ index .Tags "host" }}')
        .message('{{ .ID }}: 5-minute CPU idle mean={{ index .Fields "idle" }}%')
        .crit(lambda: "idle" < 20.0)
        .stateChangesOnly()
        .log('/var/log/kapacitor/cpu-batch-alert.log')
~~~

The InfluxQL query groups separately by `host` and `cpu` tags, so each host/CPU tag combination is evaluated independently. To alert only on total CPU (`cpu=cpu-total`), add a filter condition using the string-escaping syntax supported by your Kapacitor version's TICKscript parser. Verify scripts with `kapacitor define` and task logs before enabling in production.

Define the task:

~~~bash
kapacitor define cpu_idle_batch \
  -tick cpu_idle_batch.tick \
  -type batch \
  -dbrp telegraf.autogen

kapacitor enable cpu_idle_batch
~~~

`period(5m)` and `every(1m)` create a 4-minute overlap. This enables continuous evaluation while risking repeated alerts; use `stateChangesOnly()` or suitable deduplication logic.

## 9. Deadman Alert: Detecting Stopped Data

Threshold alerts only detect out-of-bounds values. A separate issue is when no new points arrive at all: a device loses connectivity, Telegraf stops, or a subscription breaks. Without data, threshold tasks may receive no points to evaluate.

`deadman()` is a helper that alerts when throughput drops below a point-count threshold over a time interval. Example for hosts expected to report CPU metrics regularly:

~~~text
stream
    |from()
        .database('telegraf')
        .retentionPolicy('autogen')
        .measurement('cpu')
    |groupBy('host')
    |deadman(1.0, 2m)
        .id('{{ .Name }}/{{ index .Tags "host" }}')
        .message('{{ .ID }}: telemetry throughput is too low')
        .log('/var/log/kapacitor/deadman.log')
~~~

A threshold of `1.0` means throughput falling below one point in the two-minute inspection interval triggers the alert. Tune this to actual sampling cadence; if a device reports slower than every two minutes, this threshold will false-alarm. Add time conditions to avoid alerting during maintenance windows.

Deadman works only after the task has seen the group to monitor. For brand-new hosts that have never sent a point, use an independent inventory/heartbeat mechanism to catch missing hosts.

## 10. Chronograf Managing Kapacitor Alert Rules

### 10.1. Connecting Kapacitor

In Chronograf:

1. Open Configuration.
2. Click Add Kapacitor Connection or add Kapacitor to an existing InfluxDB source.
3. Enter the Kapacitor URL, defaulting to `http://kapacitor:9092`.
4. Set a connection name.
5. Enter username/password if Kapacitor authorization is enabled.
6. Save the connection and configure alert endpoints.

A Kapacitor connection is bound to its corresponding InfluxDB source. Both Chronograf and Kapacitor must be able to reach the exact InfluxDB instance/databases used by tasks.

### 10.2. Alert Rule Builder

Chronograf provides a UI to create common alert categories:

- **Threshold:** alerts when a field crosses a ceiling/floor or leaves a fixed range.
- **Relative threshold:** alerts when a value changes by a percentage or absolute delta from a baseline.
- **Deadman:** alerts when point count/throughput drops below a threshold.

Rules in Chronograf map to Kapacitor tasks expressed in TICKscript. Chronograf simplifies quick creation and managing enable/disable, history, and endpoints; more complex tasks can be written directly in TICKscript and managed in Kapacitor/Chronograf.

### 10.3. Alert Endpoints and Event Handlers

Kapacitor can dispatch alerts to multiple handlers depending on configuration:

- Log files for investigation.
- HTTP POST to webhooks or incident systems.
- Slack, PagerDuty, and integrations supported in your installed Kapacitor release.
- Email or other handlers if corresponding endpoints are configured.

Distinguish two configuration parts:

1. **Event handler/endpoint:** connection details, tokens, channels, routing keys, or URLs.
2. **Alert rule:** conditions, severity, message, and which handlers receive events.

Never put secrets inside TICKscripts or dashboard JSON exports. Store credentials in protected Kapacitor configuration files with restricted file permissions.

## 11. InfluxDB Subscriptions: The Bridge Between InfluxDB and Kapacitor

### 11.1. How Subscriptions Work

An InfluxDB subscription is an endpoint receiving a copy of data written to a database/retention policy. Kapacitor registers subscriptions to receive streaming data:

- InfluxDB must have its subscriber service enabled.
- Kapacitor configures the InfluxDB URL, database/RP to subscribe to, and subscription protocol.
- The InfluxDB user creating subscriptions needs admin permissions under InfluxDB 1.x's subscription mechanism.
- Kapacitor persists a server/cluster ID in its data directory to recognize subscriptions across restarts.

Example subscriber config in `influxdb.conf`:

~~~toml
[subscriber]
  enabled = true
  http-timeout = "30s"
  write-concurrency = 40
  write-buffer-size = 1000
~~~

### 11.2. Configuring Kapacitor Subscriptions

Illustrative snippet in `kapacitor.conf`:

~~~toml
[[influxdb]]
  enabled = true
  default = true
  name = "primary"
  urls = ["http://influxdb:8086"]
  username = "kapacitor_subscription_admin"
  password = "LOAD_FROM_SECRET"
  disable-subscriptions = false
  subscription-mode = "server"
  subscription-protocol = "http"
  subscriptions-sync-interval = "1m0s"

  [influxdb.subscriptions]
    telegraf = ["autogen"]
~~~

Database and retention policy names in the subscriptions block must match real data. Without explicit subscription lists, Kapacitor may subscribe more broadly per include/exclude settings; restrict subscriptions to needed DBRPs to cut unnecessary traffic.

### 11.3. Keeping a Persistent Data Directory

Kapacitor stores its server ID and state in its data directory, typically `/var/lib/kapacitor`. In containers, if this directory is wiped on every container restart, Kapacitor generates a new ID and registers a fresh subscription, leaving orphaned stale subscriptions behind.

Therefore:

- Mount a persistent volume for `/var/lib/kapacitor`.
- Back up Kapacitor configuration and BoltDB storage.
- When decommissioning Kapacitor, drop old subscriptions from InfluxDB.
- Run `SHOW SUBSCRIPTIONS` in InfluxQL when spotting duplicated deliveries or dead subscription endpoints.

### 11.4. Subscriptions Do Not Replace Batch Queries

Subscriptions forward newly written points; they do not automatically replay historical data written before a task was enabled. When historical data must be processed, use batch tasks or appropriate replay mechanisms. This is an important distinction when deploying alerts on an already-running system.

## 12. Managing Tasks via CLI and HTTP API

### 12.1. Common CLI Commands

~~~bash
# List tasks
kapacitor list tasks

# Show definition and status of a task
kapacitor show cpu_idle_alert

# Disable a task during maintenance
kapacitor disable cpu_idle_alert

# Re-enable a task
kapacitor enable cpu_idle_alert

# View Kapacitor stats
kapacitor stats general
~~~

`kapacitor define` creates or updates a task definition; new tasks default to disabled. After verifying the script and DBRP, enable it. The CLI calls Kapacitor's HTTP API, so host/port/credentials in CLI settings must point to the target instance.

### 12.2. HTTP API

Kapacitor v1 exposes task management at `/kapacitor/v1/tasks`. You can POST task definitions with attributes such as:

- `id`: unique identifier.
- `type`: `stream` or `batch`.
- `dbrps`: list of database/retention policies the task is allowed to access.
- `script`: TICKscript content.
- `status`: `enabled` or `disabled`.
- `vars`: variable substitutions in the TICKscript if the task uses variables.

When PATCHing a task, definition edits do not automatically update a running task; disable and re-enable to load new settings.

### 12.3. Storing Tasks and Configurations

Kapacitor stores configurations/state in a BoltDB file store. Chronograf has its own `chronograf-v1.db` datastore. These two stores are distinct:

- Backing up `chronograf-v1.db` preserves dashboards, connections, and UI metadata.
- Backing up Kapacitor data/BoltDB preserves task/configuration state per deployment.
- InfluxDB backups preserve time-series data and database metadata.

Do not back up only InfluxDB expecting to restore dashboards and alert rules; all three components maintain separate operational state.

## 13. Security and Access Control

### 13.1. Separating Accounts by Role

Deployments should separate:

- **Telegraf writer:** write permission on collected databases/RPs.
- **Chronograf reader:** read permission for dashboards and Data Explorer.
- **Kapacitor subscription account:** permissions required to manage InfluxDB 1.x subscriptions; subscription setup requires admin rights.
- **Kapacitor task user:** database read/query permissions, plus write permissions if tasks write outputs back.

Never share a single admin credential across all components. If Kapacitor needs admin rights to register subscriptions, restrict that credential to the specific instance, secure the secret, and reduce permissions afterward if operational models allow.

### 13.2. Chronograf Users and InfluxDB Users Are Separate Systems

Chronograf manages its own UI users/roles. Credentials in the InfluxDB connection are what Chronograf uses when querying the database. Chronograf users do not automatically become InfluxDB users.

Chronograf supports OAuth 2.0 and TLS/HTTPS. OAuth 2.0 is preferred wherever available. Basic authentication can be enabled when OAuth is unavailable; Chronograf documentation notes that Basic auth assigns SuperAdmin privileges to users and bypasses OAuth role authorization rules.

### 13.3. Securing Networks and Secrets

- Do not expose ports 8086, 8888, or 9092 directly to the Internet without protective layers.
- Use TLS/reverse proxies and strict network policies.
- Enable InfluxDB authentication whenever reachable from untrusted networks.
- Enable Kapacitor authorization if the API is not protected by network isolation.
- Never write tokens, passwords, or routing keys into TICKscripts or dashboard exports.
- Restrict write permissions on alert log files and `.exec()` permissions; never allow arbitrary rule authors to execute shell commands.

## 14. Operations, Monitoring, and Troubleshooting

### 14.1. Common Symptoms

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Chronograf fails to load dashboards | Wrong InfluxDB URL, auth, database, or retention policy | Inspect connection and test an InfluxQL query directly |
| Host List is empty | Telegraf is not writing to the database Chronograf uses | Check Telegraf outputs and database name |
| Dashboard cell has no points | Wrong measurement/field, too short a time range, or overly strict tag filter | Open query in Data Explorer and strip filters one by one |
| Chronograf fails to connect to Kapacitor | Wrong URL/port, Kapacitor stopped, or auth mismatch | Check TCP 9092 and Kapacitor logs |
| Stream task receives no new points | InfluxDB subscriber disabled, DBRP unsubscribed, unreachable endpoint | Inspect subscriber config, `kapacitor.conf`, and `SHOW SUBSCRIPTIONS` |
| Duplicate subscriptions after restart | Kapacitor data directory not persistent, server ID changed | Check `/var/lib/kapacitor` and subscription list |
| Batch task returns no results | Wrong query DBRP, wrong `period`/`every`, or no historical data | Run the InfluxQL query standalone and check task logs |
| Alert fails to send to Slack/PagerDuty | Event handler unconfigured or wrong secret/routing key | Inspect endpoint config and Kapacitor logs |
| Alert repeats continuously | Missing `stateChangesOnly()`, improper task grouping, or oscillating threshold | Inspect group keys, windows, and alert state |
| Deadman triggers falsely | Threshold/interval mismatches sampling cadence or host lacks group | Check ingest cadence and host inventory |
| High Kapacitor CPU/RAM | Subscribing to too many DBRPs, high window/group cardinality, or heavy batch queries | Narrow subscriptions, `groupBy`, and query periods |
| InfluxDB logs subscriber retries | Kapacitor endpoint unreachable or protocol/port mismatch | Check network, subscription protocol, and Kapacitor service |

### 14.2. Checking Subscriptions

On InfluxDB 1.x:

~~~sql
SHOW SUBSCRIPTIONS
~~~

Inspect database, retention policy, subscription name, mode, and destination. When a Kapacitor endpoint is decommissioned, InfluxDB does not automatically remove that subscription; drop stale subscriptions once confirmed unused.

### 14.3. Checking Tasks

- Use `kapacitor list tasks` to verify whether tasks exist and are enabled.
- Use `kapacitor show <task-id>` to inspect task type, DBRP, script, and status.
- Read Kapacitor logs for TICKscript parse errors, query errors, subscription errors, or event handler failures.
- When updating a running task, disable/enable to reload the modified script.
- Use replay/test flows in staging before enabling critical alerts.

### 14.4. Avoiding ETL Feedback Loops

If a task reads measurement `cpu`, transforms it, and writes back to the exact same `cpu` measurement in the same database/RP monitored by the subscription, output points can re-trigger the task. Direct outputs to a separate measurement/database or filter inputs explicitly to prevent loops.

## 15. Lab: Setting Up the TICK Stack and Building a CPU Alert

### Step 1. Prepare InfluxDB 1.x

- Install InfluxDB 1.x and identify the database/retention policy, e.g., `telegraf.autogen`.
- Enable authentication if appropriate for the environment.
- Enable the subscriber service so Kapacitor receives stream subscriptions.
- Ensure the default HTTP API listens on port 8086.

### Step 2. Collect with Telegraf

Configure Telegraf with the `system` input and an InfluxDB output pointing to database `telegraf`. Verify `cpu`, `mem`, and `disk` measurements contain data and the `host` tag appears.

### Step 3. Install and Connect Chronograf

- Install a compatible Chronograf 1.x release.
- Start the service and open `http://localhost:8888`.
- Add an InfluxDB source at `http://influxdb:8086`.
- Select the Telegraf database and default retention policy.
- Open Data Explorer and run the CPU idle query from Section 4.2.

### Step 4. Install and Configure Kapacitor

- Install Kapacitor 1.x.
- Configure the InfluxDB URL and subscription for `telegraf.autogen`.
- Ensure subscriptions are enabled on InfluxDB.
- Mount a persistent volume for `/var/lib/kapacitor`.
- Start Kapacitor and verify its API on port 9092.

### Step 5. Connect Chronograf to Kapacitor

In Chronograf Configuration, add Kapacitor connection `http://kapacitor:9092`. Verify connection health and configure alert endpoints.

### Step 6. Create a Stream Alert

1. Save the low CPU idle TICKscript from Section 7 as `cpu_idle_alert.tick`.
2. Run `kapacitor define` with type `stream` and DBRP `telegraf.autogen`.
3. Inspect the task with `kapacitor show`.
4. Enable the task.
5. Generate CPU load in the lab or replay test data.
6. Check logs/alert endpoint when mean idle drops below threshold.

### Step 7. Create a Deadman Rule

Create a deadman task matching the sampling interval. Stop Telegraf on a lab host and verify the alert fires only after the configured duration.

### Step 8. Test Recovery

- Restart Kapacitor and verify subscriptions do not duplicate.
- Briefly stop InfluxDB/Kapacitor in the lab and inspect retry logs.
- Disable a task, modify its TICKscript, and re-enable it.
- Export dashboard JSON and import it into another lab Chronograf; confirm the JSON contains no time-series data.

### Completion Criteria

- Chronograf queries and visualizes InfluxDB 1.x data.
- Dashboards feature cells by host and time range.
- Kapacitor receives stream subscriptions.
- Stream tasks and batch tasks are properly distinguished.
- CPU threshold alerts and deadman alerts operate in the lab.
- Learners know how to back up `chronograf-v1.db`, Kapacitor data, and InfluxDB data separately.

## 16. Chronograf vs. Kapacitor Selection Table

| Need | Appropriate Component | Rationale |
| --- | --- | --- |
| Inspecting data, exploring InfluxQL | Chronograf Data Explorer | UI for querying and visualization |
| Operational dashboards by host/service | Chronograf | Cells, templates, and variables |
| Creating threshold/relative/deadman rules via UI | Chronograf + Kapacitor | Chronograf defines/manages rules, Kapacitor executes them |
| Processing new points near real time | Kapacitor stream task | Receives data via subscription |
| Periodically recalculating historical windows | Kapacitor batch task | Queries data by `period`/`every` |
| TICKscript ETL and anomaly detection | Kapacitor | Pipeline nodes for transformation and action |
| Storing dashboard definitions | Chronograf datastore | `chronograf-v1.db` holds configs/dashboards |
| Storing alert tasks and state | Kapacitor datastore | Kapacitor BoltDB/data directory |

## 17. Self-Check Questions

1. **What does TICK stand for?** Telegraf, InfluxDB, Chronograf, Kapacitor.
2. **Does Chronograf execute TICKscripts?** No; it provides a UI to create and manage Kapacitor tasks.
3. **Which language does Kapacitor use?** TICKscript.
4. **Which query language does Chronograf use with InfluxDB 1.x?** InfluxQL.
5. **What is Chronograf's default port?** TCP 8888.
6. **What is Kapacitor's default listening port?** TCP 9092.
7. **What is InfluxDB's default HTTP API port?** TCP 8086.
8. **How do stream tasks get data?** InfluxDB subscriptions forward newly written points to Kapacitor.
9. **How do batch tasks get data?** Kapacitor runs periodic queries according to `period`/`every`.
10. **What state does a new task start in after `kapacitor define`?** Disabled; it must be enabled to run.
11. **What does DBRP mean?** Database and retention policy that a task is permitted to access.
12. **What does a deadman alert detect?** Throughput/data points falling below a threshold within an inspection interval.
13. **Does an exported dashboard JSON contain time-series data?** No; it only contains dashboard structure and cell/variable configurations.
14. **Where does Chronograf store dashboards?** In the `chronograf-v1.db` datastore.
15. **Where does Kapacitor store its server ID/state?** In its data directory, typically `/var/lib/kapacitor`.
16. **Why is a persistent Kapacitor volume needed?** To preserve ID/state and avoid creating duplicate InfluxDB subscriptions after restarts.
17. **Why avoid writing ETL outputs back to the input measurement?** It can create a subscription loop that reprocesses newly written output points.

## 18. Pre-Deployment Checklist

- [ ] Confirmed compatible InfluxDB 1.x, Chronograf 1.x, and Kapacitor 1.x versions.
- [ ] Telegraf writes to the exact target database and retention policy.
- [ ] Chronograf connects to the right InfluxDB source with required read permissions.
- [ ] Dashboards use InfluxQL queries and controlled tag filters.
- [ ] `chronograf-v1.db` resides on persistent storage with backups.
- [ ] Chronograf is protected with OAuth/TLS or equivalent safeguards.
- [ ] Kapacitor connects properly to InfluxDB and port 9092.
- [ ] InfluxDB subscriber service is enabled for stream tasks.
- [ ] Kapacitor subscription user is secured and properly privileged.
- [ ] Kapacitor `/var/lib/kapacitor` is persisted.
- [ ] Subscriptions include only necessary databases/RPs.
- [ ] Tasks have unique IDs, matching stream/batch types, and valid DBRPs.
- [ ] TICKscripts are validated before enabling.
- [ ] Thresholds, windows, `period`/`every`, and deadman intervals align with sampling frequency.
- [ ] Alert handlers/endpoints use dedicated credentials and have been tested.
- [ ] ETL outputs cannot loop back into input measurements.
- [ ] Subscriptions, task status, Kapacitor logs, and alert delivery are monitored.
- [ ] Separate backups exist for InfluxDB, Chronograf, and Kapacitor.

## 19. Official References

- [InfluxData Platform — TICK stack and InfluxDB 1](https://docs.influxdata.com/platform/): roles of Telegraf, InfluxDB, Chronograf, and Kapacitor.
- [Chronograf — Install and connect](https://docs.influxdata.com/chronograf/v1/introduction/installation/): installing Chronograf, port 8888, InfluxDB sources, and Kapacitor connections.
- [Chronograf — Get started](https://docs.influxdata.com/chronograf/v1/introduction/getting-started/): Data Explorer, dashboards, template variables, alert rules, and alert endpoints.
- [Chronograf — Create dashboards](https://docs.influxdata.com/chronograf/v1/guides/create-a-dashboard/): cells, pre-created dashboards, visualizations, and refresh.
- [Chronograf — Template variables](https://docs.influxdata.com/chronograf/v1/guides/dashboard-template-variables/): database, measurement, tag values, CSV, Map, and InfluxQL meta-query variables.
- [Chronograf — Import and export dashboards](https://docs.influxdata.com/chronograf/v1/administration/import-export-dashboards/): JSON export/import and the absence of time-series data.
- [Chronograf — Create alert rules](https://docs.influxdata.com/chronograf/v1/guides/create-alert-rules/): threshold, relative threshold, deadman, and Kapacitor task integration.
- [Kapacitor — Get started](https://docs.influxdata.com/kapacitor/v1/introduction/getting_started/): stream/batch tasks and TICKscript examples.
- [Kapacitor — TICKscript language](https://docs.influxdata.com/kapacitor/v1/tick/introduction/): pipelines, nodes, and stream/batch processing.
- [Kapacitor — TICKscript nodes](https://docs.influxdata.com/kapacitor/v1/reference/nodes/): node reference.
- [Kapacitor — CLI client](https://docs.influxdata.com/kapacitor/v1/working/cli_client/): define, enable, disable, and task management.
- [Kapacitor — Subscription management](https://docs.influxdata.com/kapacitor/v1/administration/subscription-management/): InfluxDB subscriptions, persistence, and duplicate subscription troubleshooting.
- [InfluxDB 1.x — Subscription management](https://docs.influxdata.com/influxdb/v1/administration/subscription-management/): subscriber config, `SHOW SUBSCRIPTIONS`, and `DROP SUBSCRIPTION`.
- [Chronograf — Security](https://docs.influxdata.com/chronograf/v1/administration/managing-security/): OAuth 2.0, TLS, and basic authentication.

**Key Takeaway:** Chronograf helps humans explore data, build dashboards, and manage rules; Kapacitor processes data using TICKscripts and executes alerts. In the TICK stack with InfluxDB 1.x, stream tasks rely on InfluxDB subscriptions, while batch tasks query data on a schedule. Stable operations require keeping Chronograf/Kapacitor data persistent, monitoring subscriptions, separating credential permissions, and clearly distinguishing dashboards from the alert engine.