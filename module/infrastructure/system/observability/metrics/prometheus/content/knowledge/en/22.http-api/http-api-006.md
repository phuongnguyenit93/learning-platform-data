# Reading TSDB Information, Effective Configuration, and Process Version

## Objectives and Scope

When a Prometheus instance begins consuming abnormal RAM, loses series after a config change, or produces differing PromQL results across two nodes, operators need to answer three questions **before modifying the system**:

1. **What data does TSDB hold?** How many time series are in the head, which metrics/labels drive cardinality, and what do historical blocks look like?
2. **Which configuration is the process actually using?** Did the YAML file load cleanly, which command-line flags are active, and where are retention and query lookback set?
3. **Which Prometheus version is running and what is its runtime state?** What are the binary version/revision, start time, reload status, and WAL replay progress?

Prometheus provides an HTTP API under `/api/v1` to read this information. This lesson belongs to the **HTTP API** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, connecting scraping, the time-series model, PromQL, TSDB, alerting/recording rules, Grafana, and cardinality control into an evidence-based investigation workflow.

After this lesson, you can:

- Query and decode JSON returned by `/api/v1/status/*` endpoints using `curl` and JSON tools.
- Read `headStats`, metric series counts, label cardinality, and label-pair counts without confusing them with total retained data.
- Distinguish **loaded** YAML config from files on disk and **startup flags**.
- Verify `buildinfo`, `runtimeinfo`, reload status, and process age.
- Understand the purpose of the TSDB blocks and WAL replay endpoints, as well as version differences.
- Diagnose drift across replicas, rising cardinality, failed reloads, and process restarts.
- Collect operational evidence selectively, secure the API, and avoid out-of-scope write/delete operations.
- Practice with decision tables, concrete commands, exercises, and a production checklist.

**Scope:** This lesson focuses on **reading process and TSDB status via the HTTP API**. `/api/v1/status/tsdb` reports statistics for the **head block**, not an exact audit of total historical series across all TSDB blocks or remote storage.

## 1. Endpoint map: which API answers which question?

| Need to know | HTTP method and endpoint | Key output |
|---|---|---|
| Currently loaded YAML config | `GET /api/v1/status/config` | `data.yaml`: YAML string |
| Active command-line flags | `GET /api/v1/status/flags` | `data`: map of flag names to strings |
| Runtime info and last reload | `GET /api/v1/status/runtimeinfo` | `startTime`, `reloadConfigSuccess`, `lastConfigTime`, process stats |
| Version, revision, and Go version | `GET /api/v1/status/buildinfo` | `version`, `revision`, `branch`, `buildDate`, `goVersion` |
| TSDB head and cardinality stats | `GET /api/v1/status/tsdb` | `headStats` and top metric/label tables |
| Persisted TSDB blocks list | `GET /api/v1/status/tsdb/blocks` | `data.blocks`, ULIDs, and block info; **experimental** |
| Startup WAL replay progress | `GET /api/v1/status/walreplay` | Replay state, progress info depending on version |
| Is HTTP process healthy? | `GET /-/healthy` | HTTP 200 when health endpoint responds |
| Is process ready to serve queries? | `GET /-/ready` | HTTP 200 when ready |
| Query metrics from TSDB | `GET /api/v1/query` | PromQL result at timestamp T |
| Inspect labels/series over a range | `GET /api/v1/series` or `/api/v1/labels` | Metadata lists; not a substitute for TSDB status |

`/-/healthy` and `/-/ready` belong to the **Management API**, not `/api/v1/status`. HTTP 200 health **does not prove** scrape targets are healthy, rules are succeeding, or application metrics are present.

### 1.1. Visualizing the investigation flow

~~~mermaid
flowchart TD
    A["Symptom: slow queries / no data / rising cardinality"] --> B["GET status/buildinfo & status/runtimeinfo"]
    B --> C["GET status/config & status/flags"]
    C --> D["GET status/tsdb"]
    D --> E{"What needs checking?"}
    E --> F["Config / reload drift"]
    E --> G["Top series / label cardinality"]
    E --> H["Blocks or WAL replay"]
    F --> I["Query raw metrics, targets, logs, and change history"]
    G --> I
    H --> I
    I --> J["Propose action with before/after measurements"]
~~~

Never blame exporters, Grafana, or config based on a single isolated number. Compare **before/after changes, on the same instance, at the same timestamp, and within the same storage scope**.

## 2. HTTP API conventions: safe querying and reading JSON

Suppose a lab machine runs Prometheus at:

~~~text
http://127.0.0.1:9090
~~~

This is an **illustrative** address. For Prometheus in containers/Kubernetes or behind a reverse proxy, hostname, port, TLS, and URL prefix can differ. Do not assume every host runs the service on `localhost:9090`.

### 2.1. A minimal GET request

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo
~~~

Typically returns:

~~~json
{
  "status": "success",
  "data": {
    "version": "3.x.y",
    "revision": "example-revision",
    "branch": "main",
    "buildUser": "example",
    "buildDate": "example-build-date",
    "goVersion": "go1.xx"
  }
}
~~~

This is **example JSON with hypothetical values**, not data from the learner's own server.

Meaning:

- `status: "success"`: the API processed the request successfully.
- `data`: the endpoint payload.
- `warnings` or `infos` may appear on applicable APIs; callers should handle them if present.
- HTTP status code matters alongside JSON: failed requests can return non-2xx with `errorType` and `error`; network/proxy failures may **not return JSON**.

`curl -f` fails on HTTP >=400; `-sS` hides progress noise while still printing connection errors. For debugging, inspect response headers and status codes, and avoid dumping full configs into shared logs.

### 2.2. Using jq to read specific fields

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo \
  | jq -r '.data | [.version, .revision, .goVersion] | @tsv'
~~~

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo \
  | jq '{status, startTime:.data.startTime, reload:.data.reloadConfigSuccess, lastConfigTime:.data.lastConfigTime}'
~~~

`jq` must be installed separately in the runtime environment; use `jq -e` or check `status=="success"` if integrating into scripts needing fail-fast behavior. A missing field in output must not be silently turned into 0 or false.

### 2.3. PowerShell example on Windows

In Windows PowerShell 5.1, `curl` can be an alias for `Invoke-WebRequest`, not the OS `curl` binary. Use:

~~~powershell
$base = 'http://127.0.0.1:9090'
$build = Invoke-RestMethod -Uri "$base/api/v1/status/buildinfo" -Method Get
$build.status
$build.data.version
$build.data.revision
$build.data.goVersion
~~~

To view all flags:

~~~powershell
$flags = Invoke-RestMethod -Uri "$base/api/v1/status/flags"
$flags.data
~~~

In PowerShell, `data` is an object with properties. For flag names containing dots or hyphens, quote the property name, e.g., `$flags.data.'query.lookback-delta'`; some PowerShell outputs may yield a hashtable/PSCustomObject depending on parsing. Do not write unquoted `$flags.data.query.lookback-delta` because it can be parsed as subtraction.

### 2.4. Error states to distinguish

| Symptom | Possible cause | Next step |
|---|---|---|
| `Connection refused` | Process not running, wrong port/host | Check listener, container mapping, readiness |
| HTTP 404 | Wrong URL prefix/reverse proxy or endpoint unsupported in version | Check `buildinfo` and version docs; don't guess endpoints |
| HTTP 401/403 | Rejected by proxy/auth/RBAC | Use authorized credentials; never bypass controls |
| HTTP 503/not ready | Starting up/WAL replay or storage not ready | Check `/api/v1/status/walreplay` if supported |
| HTTP 200 yet `data` missing field | Different version/feature flag or N/A property | Match actual server schema, handle optional fields |
| JSON `status:"error"` | Invalid request or server error | Read `errorType`/`error`; don't just glance at HTTP body |
| Proxy returns HTML instead of JSON | Route, WAF, login gateway, or upstream failure | Check Content-Type, status, request path |

**Security:** These APIs expose configuration, hostnames, labels, metric names, and system layout. Restrict access via internal networks, HTTPS, and proxy/system auth; never post full JSON dumps to chat, CI logs, or public tickets.

## 3. Reading TSDB head via /api/v1/status/tsdb

### 3.1. Calling the endpoint and limiting stat entries

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb
~~~

To view the top 20 entries in **each stats list**:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20'
~~~

Per current API documentation, `limit` defaults to **10**, maximum **10,000**. It caps the number of items returned **per statistics table**, **not** raw series in TSDB, nor does it reduce Prometheus memory, alter cardinality, or affect retention.

Avoid routinely setting `limit=10000` just to “see everything”: payloads get larger and take more work to process. Start at 10 or 20, and raise selectively when investigating a label outside the top entries.

### 3.2. Example JSON structure

~~~json
{
  "status": "success",
  "data": {
    "headStats": {
      "numSeries": 500000,
      "chunkCount": 920000,
      "minTime": 1796500000000,
      "maxTime": 1796507200000
    },
    "seriesCountByMetricName": [
      {"name": "http_requests_total", "value": 360000},
      {"name": "container_cpu_usage_seconds_total", "value": 60000}
    ],
    "labelValueCountByLabelName": [
      {"name": "user_id", "value": 250000},
      {"name": "pod", "value": 7000}
    ],
    "memoryInBytesByLabelName": [
      {"name": "user_id", "value": 2500000},
      {"name": "pod", "value": 180000}
    ],
    "seriesCountByLabelValuePair": [
      {"name": "job=api", "value": 370000},
      {"name": "namespace=payments", "value": 155000}
    ]
  }
}
~~~

**All numbers, label names, and timestamps in this JSON are hypothetical data for learning how to read the API**, not output from any live Prometheus. Some versions may add/remove fields or change how stats are computed.

### 3.3. Meaning of headStats

| Field | Meaning | What not to infer |
|---|---|---|
| `numSeries` | Time series in the TSDB **head block** at read time | Not total series that ever existed since system creation |
| `chunkCount` | Head chunk count per current implementation | Not total series, samples, or bytes of all TSDB |
| `minTime` | Minimum timestamp in head, **milliseconds since Unix epoch** | Not Prometheus creation date or retention start |
| `maxTime` | Maximum timestamp in head, **milliseconds since Unix epoch** | Does not prove all targets scraped cleanly up to this time |

The head holds recent data currently being ingested. Older data lives in **persisted blocks** on disk or in a remote backend. Thus `headStats.numSeries` is a very useful indicator of **head cardinality**, yet **not** the total unique series across all history or all currently active targets.

For instance, `headStats.numSeries = 500000` does not prove there are 500,000 targets. One target can expose thousands of metrics/labels; stale series can also remain in the head until compaction/cleanup per TSDB lifecycle.

### 3.4. Converting timestamps to UTC

`minTime` and `maxTime` in TSDB stats are in **milliseconds**, unlike **seconds** timestamps common in HTTP API query results.

With `jq`, convert `maxTime` to UTC:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb \
  | jq -r '.data.headStats.maxTime / 1000 | floor | todateiso8601'
~~~

In PowerShell:

~~~powershell
$tsdb = Invoke-RestMethod -Uri "$base/api/v1/status/tsdb"
$ms = [int64]$tsdb.data.headStats.maxTime
[DateTimeOffset]::FromUnixTimeMilliseconds($ms).UtcDateTime
~~~

Forgetting to divide by 1,000 before converting as **Unix seconds** produces a wrong far-future date or conversion failure; this is a very common pitfall when comparing `headStats` against PromQL timestamps.

### 3.5. Reading just series/chunks counts

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb \
  | jq '.data.headStats | {numSeries, chunkCount, minTime, maxTime}'
~~~

Do not divide `chunkCount` by `numSeries` to deduce “average samples per series” because a chunk is a storage structure, not a single sample. To track actual storage/memory, inspect Prometheus `/metrics`, disk usage, and compaction status.

## 4. Reading cardinality statistics tables

### 4.1. seriesCountByMetricName: which metrics contribute the most series?

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20' \
  | jq -r '.data.seriesCountByMetricName[] | [.name, .value] | @tsv'
~~~

Example from the hypothetical JSON:

~~~text
http_requests_total                     360000
container_cpu_usage_seconds_total        60000
~~~

This shows `http_requests_total` contributes **360,000 series within head statistics scope**. Its relative share of `headStats.numSeries=500000`:

\[
360000/500000=0.72=72\%.
\]

This prioritizes investigating that metric, **not proof of an error by itself**. A metric having many series may be legitimate in a large multi-workload cluster, or it may stem from unbounded `user_id`/`path`/`request_id` labels.

Do not rush to `drop` the metric via `metric_relabel_configs` before knowing which alerts, recording rules, and dashboards depend on it. Find the label driving cardinality and redesign labels toward bounded patterns.

### 4.2. labelValueCountByLabelName: how many distinct values does a label have?

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb \
  | jq -r '.data.labelValueCountByLabelName[] | [.name, .value] | @tsv'
~~~

Suppose:

~~~text
user_id    250000
pod        7000
~~~

`user_id` has **250,000 distinct values in the head**, not 250,000 targets or 250,000 requests. Labels like `user_id`, raw URL paths with IDs, session IDs, trace IDs, or order IDs explode cardinality and **are unsuitable as metric labels**.

A label with **few distinct values** can still appear across huge numbers of series. Therefore, never look at distinct value counts alone: inspect series counts by metric and label pair as well.

### 4.3. memoryInBytesByLabelName: avoid mistaking for heap RAM

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb \
  | jq -r '.data.memoryInBytesByLabelName[] | [.name, .value] | @tsv'
~~~

Per the HTTP API docs, memory per label in this table is calculated from **the total length of values** for that label name. It is a useful statistic for ranking labels carrying many text bytes, **not the actual total heap RAM allocated by Prometheus for that label**.

Never use `sum(memoryInBytesByLabelName)` to infer “exactly how many GB of RAM Prometheus uses”: TSDB, head chunks, indexes, caches, query engine, WAL, and Go runtime all have separate overheads. To inspect RSS/heap, use process/Go runtime metrics, container resource metrics, and proper profiling tools.

### 4.4. seriesCountByLabelValuePair: which label values appear most often?

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb \
  | jq -r '.data.seriesCountByLabelValuePair[] | [.name, .value] | @tsv'
~~~

Example:

~~~text
job=api                   370000
namespace=payments        155000
~~~

This table counts **series carrying each `label=value` pair**. One series can contain both `job=api` and `namespace=payments`, so **never sum** rows as disjoint sets: doing so double-counts shared series.

The output field used in the documented JSON example is `seriesCountByLabelValuePair`. Some prose mentions “label pair” informally; when writing scripts, inspect **the real JSON field names of your running version** rather than guessing names from English prose.

### 4.5. Four distinct metrics — do not conflate them

| Indicator | Unit | Question |
|---|---|---|
| `headStats.numSeries` | series | How many series are currently in the head? |
| `seriesCountByMetricName[].value` | series/metric | Which metric accounts for the most series? |
| `labelValueCountByLabelName[].value` | distinct values/label | Which label has the most distinct values? |
| `seriesCountByLabelValuePair[].value` | series/label pair | On how many series does a specific label value appear? |
| `memoryInBytesByLabelName[].value` | bytes of label lengths per API formula | Which label has long/high-total-byte values? |

**Read multiple indicators together.** High cardinality comes from the Cartesian product of combined dimensions; seeing one label with only 10 values does not guarantee a metric combining 8 labels is safe.

## 5. Cardinality investigation workflow using TSDB status

### 5.1. Start with a timestamped baseline

Record before a rollout or scaling up scrape targets:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20' \
  | jq '.data | {headStats, seriesCountByMetricName, labelValueCountByLabelName}'
~~~

Do not post full dumps to public tickets. Keep only needed fields, mask sensitive labels, and record **Prometheus instance, UTC timestamp, version, and job/cluster**.

### 5.2. Compare before and after changes

Suppose:

| Time | `numSeries` | Top metric | Top label by distinct values |
|---|---:|---|---|
| 09:00 | 120,000 | `http_requests_total` 40,000 | `route` 200 |
| 10:00 | 450,000 | `http_requests_total` 370,000 | `route` 210,000 |

When `route` jumps from 200 to 210,000 values, the pattern fits instrumentation putting **paths with IDs** into labels instead of route templates. Investigation steps:

1. Verify the change occurred on the same instance/TSDB, not scaling from 10 to 100 targets.
2. Check scrape/relabeling configs and recent SDK/deployment rollouts.
3. Inspect actual labels of `http_requests_total` via bounded series API/PromQL queries.
4. Confirm `route` looks like `/orders/1234` instead of `/orders/{id}` (using dummy non-real IDs).
5. Fix instrumentation to emit bounded label values, then monitor output trends.
6. Do not expect `numSeries` to drop immediately after fixing, as the head has its own lifecycle/compaction and older series persist for a while.

### 5.3. Comparing against self-monitoring metrics

~~~promql
prometheus_tsdb_head_series
~~~

is a gauge metric commonly used to track TSDB head series trends over time. You can compare it alongside `headStats.numSeries` taken closely in time to explain movements, noting:

- They may be read at **two slightly different timestamps**.
- One is an HTTP status snapshot; the other is sampled per scrape interval.
- Do not demand **exact unit-for-unit equality** in a system under continuous ingestion.
- The series trend alone does not pinpoint the culprit; you still need the top metric and label tables.

If memory rises while series count stays nearly flat, investigate sample/histogram sizes, query load, chunks, remote write, Go heap, and runtime instead of jumping straight to “high cardinality.”

## 6. Reading effective config: /api/v1/status/config

### 6.1. Why not just inspect `prometheus.yml` on disk?

A YAML file on disk might have been edited yet **not successfully reloaded** into the running process. In containers/Kubernetes, the actual path may be mounted or generated by an operator; command-line flags also govern behaviors absent from YAML.

To read **the currently loaded YAML**:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/config
~~~

Example response:

~~~json
{
  "status": "success",
  "data": {
    "yaml": "global:\n  scrape_interval: 15s\n  evaluation_interval: 1m\nscrape_configs:\n- job_name: prometheus\n  static_configs:\n  - targets:\n    - localhost:9090\n"
  }
}
~~~

`data.yaml` is **a YAML string inside JSON**, not a JSON object readable directly via `data.global.scrape_interval`.

Prometheus docs describe this as **the currently loaded configuration**, dumped back as YAML; **comments are stripped** due to YAML library limitations. It is not a byte-for-byte copy of the source file. Defaults and formatting can vary by version, so never use plain text diffs to prove all runtime settings are identical.

### 6.2. Print only what you need

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/config \
  | jq -r '.data.yaml'
~~~

This command is handy in a lab, yet you should not paste **full production output** into public logs/tickets because it can reveal paths, hostnames, discovery topology, or sensitive config details.

Example quick scan for scrape/rule-related lines:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/config \
  | jq -r '.data.yaml' \
  | grep -E '^[[:space:]]*(scrape_interval|evaluation_interval|job_name|rule_files):'
~~~

Line-based `grep` is only **text filtering**, not a YAML parser: it can miss nesting, quoted keys, defaults, or settings in other stanzas.

PowerShell:

~~~powershell
$config = Invoke-RestMethod -Uri "$base/api/v1/status/config" -Method Get
$config.status
$config.data.yaml

# Display only relevant lines without logging the full config:
$config.data.yaml -split [char]10 |
  Where-Object { $_ -match 'scrape_interval|evaluation_interval|job_name' }
~~~

### 6.3. A loaded config does not prove scraping succeeds

Suppose loaded YAML contains:

~~~yaml
scrape_configs:
  - job_name: payment-api
    scrape_interval: 30s
~~~

Still possible:

- Service discovery returns an empty target list.
- `relabel_configs` drops targets before scraping.
- Exporter fails TLS, network, authorization, or times out.
- `metric_relabel_configs` drops metrics after scraping.
- Query/retention settings are controlled by **flags**, not YAML.

Always cross-check `GET /api/v1/targets`, `up`, and scrape metrics. `status/config` reports **loaded YAML**, not end-to-end collection verification.

## 7. Reading command-line flags: /api/v1/status/flags

### 7.1. Command-line flags complement YAML

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/flags
~~~

The response maps **flag name → string**:

~~~json
{
  "status": "success",
  "data": {
    "query.lookback-delta": "5m",
    "query.max-concurrency": "20",
    "storage.tsdb.path": "data/",
    "storage.tsdb.retention.time": "15d",
    "web.listen-address": "0.0.0.0:9090"
  }
}
~~~

This example selects a few hypothetical flags; exact names, defaults, and present flags depend on version and execution mode. Do not assume every process has 15-day retention or the same listen address.

| Area of interest | Flag to look for if present | Why it matters |
|---|---|---|
| TSDB path | `storage.tsdb.path` | Where the process writes local data |
| Time retention | `storage.tsdb.retention.time` | When old data may be deleted |
| Size retention | `storage.tsdb.retention.size` | May enforce a separate disk cap |
| Lookback | `query.lookback-delta` | Why instant selectors pick or skip old samples |
| Query concurrency | `query.max-concurrency` | Cap on concurrent queries |
| HTTP listener | `web.listen-address` | Configured interface/port |
| External URL | `web.external-url` | Reverse proxy routing and UI links |
| Lifecycle reload | `web.enable-lifecycle` | Whether HTTP reload/quit endpoints are enabled |
| Admin API | `web.enable-admin-api` | Whether TSDB admin endpoints are enabled |
| Experimental features | `enable-feature` | Enabled opt-in features |

Flags may be renamed or change semantics across versions. Do not treat this list as proof that every Prometheus release supports every flag name above.

### 7.2. Selectively viewing key flags

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/flags \
  | jq -r '.data | to_entries[] | select(.key | test("storage.tsdb|query.lookback|web.enable")) | "\(.key)=\(.value)"'
~~~

PowerShell:

~~~powershell
$flags = Invoke-RestMethod -Uri "$base/api/v1/status/flags"
$flags.data.'storage.tsdb.retention.time'
$flags.data.'query.lookback-delta'
$flags.data.'web.enable-lifecycle'
~~~

When a property does not exist, scripts must handle **missing** explicitly instead of substituting a default from memory. Flag values are usually strings even when representing durations, booleans, or integers.

### 7.3. Example: loaded config and flags tell two different parts of the story

Suppose loaded YAML:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
~~~

And flags:

~~~text
storage.tsdb.retention.time=7d
query.lookback-delta=2m
~~~

You can conclude:

- Default scrape interval per loaded config is **15 seconds**.
- Default rule evaluation interval is **1 minute**.
- Instant selector lookback is **2 minutes** per process flag, unless overridden per query.
- Time-based retention is configured at **7 days**; also check size limits/backend exceptions.

Never equate lookback, retention, scrape interval, and rule interval. They affect data and queries in entirely different ways.

## 8. Reading process runtime: /api/v1/status/runtimeinfo

### 8.1. Common fields

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo
~~~

Illustrative response:

~~~json
{
  "status": "success",
  "data": {
    "startTime": "2026-12-06T01:15:00Z",
    "serverTime": "2026-12-06T02:00:00Z",
    "reloadConfigSuccess": true,
    "lastConfigTime": "2026-12-06T01:30:00Z",
    "timeSeriesCount": 500000,
    "corruptionCount": 0,
    "goroutineCount": 180,
    "GOMAXPROCS": 8,
    "storageRetention": "7d"
  }
}
~~~

Timestamps and figures are **hypothetical**. Prometheus docs explicitly note **runtime properties may change without notice between releases**; in production scripts, never treat every field as guaranteed.

| Field | Reasonable interpretation |
|---|---|
| `startTime` | When the current Prometheus process started |
| `serverTime` | Server clock when generating the response |
| `reloadConfigSuccess` | Config reload status reported by the process |
| `lastConfigTime` | Time config was loaded/processed per version semantics |
| `timeSeriesCount` | A runtime series stat; does not replace top-cardinality tables |
| `corruptionCount` | Runtime corruption indicator; investigate if abnormal |
| `goroutineCount` | Number of goroutines; not OS thread count |
| `GOMAXPROCS` | Go scheduler parallelism setting, not CPU usage |
| `storageRetention` | Retention reported by runtime; cross-check flags/storage policy |

`timeSeriesCount` should not be treated as an exact mirror of `headStats.numSeries`, since snapshots may differ in timing, ongoing ingestion, and version schema.

### 8.2. Checking reload status

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo \
  | jq '{reloadConfigSuccess:.data.reloadConfigSuccess, lastConfigTime:.data.lastConfigTime, startTime:.data.startTime}'
~~~

- `reloadConfigSuccess=false`: the process reports config reload failed; do not claim your edited YAML took effect.
- `reloadConfigSuccess=true`: the process reports reload succeeded; **does not prove** all scrapes, rules, and alerts work correctly at the business level.
- `lastConfigTime` must be interpreted alongside logs, deploy times, and the running version's field definition.
- To verify a specific setting took effect, cross-check `status/config` and flags.

### 8.3. Distinguishing restart from reload

Suppose:

~~~text
startTime       = 01:15 UTC
lastConfigTime  = 01:30 UTC
serverTime      = 02:00 UTC
reloadSuccess   = true
~~~

The process started at 01:15 and subsequently reloaded configuration at 01:30. **Reload does not mean restart**; if `startTime` stayed unchanged while config updated, the process did not necessarily restart.

When investigating WAL replay, Prometheus's own counter resets, or binary/flag changes, `startTime` is key evidence. Conversely, `lastConfigTime` is not process uptime.

### 8.4. Reading server time and clock skew

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo \
  | jq -r '.data.serverTime'
~~~

Compare `serverTime` against your OS UTC clock. Large skew can distort sample timestamps, query windows, staleness, and remote write ordering. However, network round-trip latency also introduces error: to measure clock drift seriously, use NTP/chrony and clock-monitoring metrics rather than just subtracting two timestamps from one HTTP call.

## 9. Verifying binary version: /api/v1/status/buildinfo

### 9.1. Version and revision are distinct fields

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo
~~~

Illustrative JSON:

~~~json
{
  "status": "success",
  "data": {
    "version": "3.x.y",
    "revision": "example-commit-sha",
    "branch": "main",
    "buildUser": "builder",
    "buildDate": "example-build-date",
    "goVersion": "go1.xx"
  }
}
~~~

`version` is the release or build tag; `revision` ties back to source commit/artifact; `branch`, `buildDate`, and `goVersion` provide build context. These strings are **placeholders**, not details from a real machine.

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo \
  | jq -r '.data | [.version, .revision, .branch, .buildDate, .goVersion] | @tsv'
~~~

### 9.2. Why record `revision` as well?

- An HA pair may share a version label while running different binary builds.
- After a deploy, PromQL queries return different results across replicas.
- A new endpoint works on one server yet returns 404 on another.
- You need to verify compatibility of feature flags, TSDB, and rule expressions.
- An incident occurs after an image digest update even though the Helm chart version stayed the same.

Recording `version + revision + startTime + selected flags + instance identity` per process makes incidents far more reproducible than screenshotting “Prometheus 3.x” in the UI.

### 9.3. Difference from the `prometheus_build_info` metric

~~~promql
prometheus_build_info
~~~

`prometheus_build_info` is normally exported by Prometheus on `/metrics`; querying it in TSDB requires an active **self-scrape of Prometheus** or a backend collecting that metric. If self-scraping breaks, PromQL queries may return empty even while the process runs.

`/api/v1/status/buildinfo` returns info directly from **the HTTP process being called**, requiring no self-scrape job. When HTTP is reachable yet TSDB returns no metrics, `buildinfo` remains a reliable way to identify the node and version.

An exporter/application's own `build_info` metric is not evidence of the Prometheus binary version.

## 10. Listing TSDB blocks: /api/v1/status/tsdb/blocks

### 10.1. What question does this endpoint answer?

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb/blocks
~~~

This endpoint returns information about **currently loaded TSDB blocks**. Current API documentation explicitly marks it **experimental**, meaning endpoint names, payloads, or fields may change across versions. Do not build rigid schema parsing on this endpoint into critical automation without version pinning and testing.

Illustrative JSON data:

~~~json
{
  "status": "success",
  "data": {
    "blocks": [
      {
        "ulid": "01EXAMPLEBLOCK00000000000001",
        "minTime": 1796500000000,
        "maxTime": 1796507200000,
        "stats": {
          "numSeries": 716,
          "numSamples": 13701,
          "numChunks": 716
        },
        "compaction": {
          "level": 1,
          "sources": ["01EXAMPLEBLOCK00000000000001"]
        },
        "version": 1
      }
    ]
  }
}
~~~

All values in this JSON are **syntax illustrations only**, including the fake ULID, timestamps, and stats; do not treat them as real machine data.

| Field | Meaning |
|---|---|
| `blocks[]` | List of loaded blocks with metadata |
| `ulid` | Block identifier |
| `minTime`/`maxTime` | Block time boundaries in **milliseconds Unix epoch** |
| `stats.numSeries` | Number of series stored in the block |
| `stats.numSamples` | Number of samples in the block |
| `stats.numChunks` | Number of chunks in the block |
| `compaction.level` | Block compaction level |
| `compaction.sources` | Source ULIDs compacted into this block |
| `version` | Block metadata format version |

Never naively sum `stats.numSeries` across all blocks and call it “unique series in retention.” The same label set can appear across **multiple blocks** in different time ranges; summing double-counts series identities. Recent data also still resides in the **head**, without a persisted block yet.

### 10.2. Checking block count and time boundaries

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb/blocks \
  | jq '.data.blocks | length'
~~~

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb/blocks \
  | jq -r '.data.blocks[] | [.ulid, .minTime, .maxTime, .stats.numSeries, .stats.numSamples] | @tsv'
~~~

Run these only if supported by your server. If it returns HTTP 404, check `buildinfo`/version docs first instead of concluding “Prometheus lost all data.”

To convert `minTime` to UTC:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/tsdb/blocks \
  | jq -r '.data.blocks[] | [.ulid, (.minTime / 1000 | floor | todateiso8601)] | @tsv'
~~~

### 10.3. Blocks vs. head, compaction, and remote storage

- `/api/v1/status/tsdb` mainly reports **TSDB head** and cardinality snapshots.
- `/api/v1/status/tsdb/blocks` reports **persisted loaded blocks**, not remote blocks queried through external systems.
- A small block or different compaction level does not prove data corruption; compaction is normal storage behavior.
- A time span missing a persisted block does not prove missing samples: data may still sit in the head, lie outside retention, or live on another backend.
- To verify queryability at timestamp T, run PromQL or `query_range` at T; the blocks list is supplemental evidence only.

For instance, `headStats.numSeries=500000` while block `stats.numSeries` is only a few thousand is not necessarily an error; those figures measure **two different data sets**.

## 11. When startup is slow: /api/v1/status/walreplay

### 11.1. What is WAL replay?

Prometheus uses a **Write-Ahead Log (WAL)** to recover TSDB head data after restarts. While replaying the WAL on startup, the server may not yet be **ready** to serve queries, even though the process and HTTP listener are up.

This state differs from raw metrics truly not existing or scrape configs being broken.

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/walreplay
~~~

Per the documentation, the WAL replay endpoint can return states such as:

- `waiting`: waiting to begin.
- `in progress`: currently replaying.
- `done`: completed.

Fields describing segment counts and progress **can differ across versions**; docs include payload examples using `min`/`max`/`current` while prose sometimes refers to read/total/progress. **Never hardcode parsers to field names without inspecting your real server's response**.

### 11.2. Why is this endpoint more informative than just pinging /-/ready?

~~~bash
curl -i http://127.0.0.1:9090/-/healthy
curl -i http://127.0.0.1:9090/-/ready
~~~

- `/-/healthy` mainly confirms the HTTP health endpoint responds.
- `/-/ready` returns HTTP 200 when Prometheus is ready to serve queries.
- `/api/v1/status/walreplay` supplies **WAL progress context** while not yet ready, if supported by your version.

A process returning HTTP 200 on health yet not ready during WAL replay may simply be progressing through startup recovery, not experiencing a scrape or config failure.

### 11.3. Reading state defensively

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/walreplay \
  | jq '.data'
~~~

Print full `data` in a lab environment to inspect the real schema, then design automation that tolerates **optional fields** and version differences.

If replay drags on abnormally, inspect logs, storage latency, WAL size, disk I/O, filesystem health, CPU, and memory. Never delete WAL files just because startup is slow—doing so risks losing uncompacted data.

### 11.4. Completed WAL replay does not guarantee scrapes have recovered

Even after `state="done"`, issues can remain:

- Target discovery hasn't populated yet or target lists changed.
- Exporters aren't up or connections fail.
- Reloaded config differs from before the restart.
- Rules don't yet have enough raw samples to compute `rate`.
- Remote write has a large backlog or TSDB is under other pressure.

Combine readiness, `status/config`, `status/runtimeinfo`, `/api/v1/targets`, `up`, and WAL/disk metrics before drawing conclusions.

## 12. Distinguishing status-reading APIs from process/TSDB-mutating APIs

### 12.1. The GET endpoints in this lesson are read-only

This group of endpoints:

~~~text
GET /api/v1/status/config
GET /api/v1/status/flags
GET /api/v1/status/runtimeinfo
GET /api/v1/status/buildinfo
GET /api/v1/status/tsdb
GET /api/v1/status/tsdb/blocks
GET /api/v1/status/walreplay
~~~

is strictly for **observing state**. They do not require enabling the TSDB admin API and neither create snapshots nor delete data.

However, because they expose internal topology, read-only **does not mean public-safe**. Access must be restricted appropriately for the environment.

### 12.2. Reload is an action, not “reading config”

~~~text
POST /-/reload
PUT  /-/reload
~~~

The reload endpoint belongs to the **Management API**, disabled by default and gated by `--web.enable-lifecycle`. Reloading is also possible via `SIGHUP` per official docs.

After reloading, check:

~~~text
GET /api/v1/status/runtimeinfo
GET /api/v1/status/config
~~~

Before triggering a reload in production, ensure proper authorization and a rollback plan. In this lesson, we **only read** config and reload status, never triggering mutating actions ourselves.

### 12.3. Admin TSDB endpoints carry far greater risk

Admin APIs include:

~~~text
POST /api/v1/admin/tsdb/snapshot
POST /api/v1/admin/tsdb/delete_series
POST /api/v1/admin/tsdb/clean_tombstones
~~~

They belong to **TSDB Admin APIs** and normally require `--web.enable-admin-api`. These actions create snapshots, mark data for deletion, or rewrite storage; they are outside a status-reading workflow.

**Never enable admin or lifecycle APIs merely to read status.** During incidents, deleting/cleaning WAL, manual compaction, or server restarts require dedicated change procedures to avoid data loss.

### 12.4. HTTP API security boundaries

| Risk source | Mitigation |
|---|---|
| `status/config` exposing topology/credential metadata | Restrict endpoint, mask/redact output, never post raw YAML publicly |
| Unencrypted HTTP over network | HTTPS via reverse proxy or secured ingress |
| Unauthorized API queries | Authentication + authorization/allowlist |
| Port 9090 accidentally public | Network policy/firewall/private listener |
| Scripts saving raw output in CI logs | Log only needed fields, enforce retention and access controls |
| Docs or scripts embedding passwords in URLs | Use secret management, never hardcode credentials |
| Using `kubectl port-forward` | Restrict local binding, close after use, enforce RBAC |
| Confusing read-only status with admin actions | Check HTTP method and path prefix before calling |

Do not assume Prometheus enforces full gateway-grade authentication/authorization out of the box in all setups. Access control may sit at the proxy, ingress, service mesh, or deployment layer.

## 13. Four real-world investigation scenarios

### 13.1. Scenario A — Edited YAML yet new target does not appear

**Symptom:** An operator updated `scrape_configs` to add `job="payment-api"`, yet Grafana still shows no metrics.

**Check sequence:**

1. Call `/api/v1/status/buildinfo` to confirm querying **the right process/version**.
2. Call `/api/v1/status/runtimeinfo` to read `reloadConfigSuccess`, `lastConfigTime`, and `startTime`.
3. Call `/api/v1/status/config` to see if `job_name: payment-api` appears in **loaded YAML**.
4. If missing: inspect the file/mount on disk and why reload failed; validate YAML/PromQL before authorized reload.
5. If present: check `/api/v1/targets`, discovery, relabeling, metrics path/TLS, and `up{job="payment-api"}`.
6. If `up=1` yet business metrics are missing: check exporter output, metric relabeling, and actual metric names.

**Do not conclude:** “The job is in config, so Prometheus must be scraping it.” Config loading and data ingestion are two separate stages.

### 13.2. Scenario B — Head series tripled after deploy

**Hypothetical data:**

~~~text
09:00  headStats.numSeries = 100000
10:00  headStats.numSeries = 320000
Top metric:     http_requests_total jumped from 40000 to 255000 series
Top label:      route distinct values jumped from 300 to 190000
~~~

**Reasoning:**

- `headStats` confirms the head grew substantially in series.
- `seriesCountByMetricName` identifies the metric driving most of the increase.
- `labelValueCountByLabelName` pinpoints `route` exploding in distinct values.
- Inspect instrumentation: is `route` carrying user IDs/order IDs instead of `/orders/{id}` templates?
- Check target count: did pod count triple while still using bounded labels?
- After fixing instrumentation, watch the **trend**, rather than expecting old head series to vanish instantaneously.

**Do not conclude:** Lots of series automatically means an exporter bug. Legitimate scaling can also increase series; compare change history and series-per-target ratios.

### 13.3. Scenario C — Two replicas return different PromQL results

Suppose both Prometheus instances share the same config source, yet querying at the same T yields different output.

**Gather evidence per replica:**

| Property | Replica A | Replica B |
|---|---|---|
| `buildinfo.version` | e.g., 3.x | e.g., 3.y |
| `buildinfo.revision` | Revision A | Revision B |
| `runtimeinfo.startTime` | Timestamp A | Timestamp B |
| `status/config` | Loaded hash/fields A | Loaded hash/fields B |
| `status/flags` | Lookback/TSDB/feature flags A | Lookback/TSDB/feature flags B |
| `headStats.maxTime` | Data timestamp A | Data timestamp B |
| Raw `up`/job series | Selective capture | Selective capture |

Possible causes:

- Different binaries/revisions.
- Config reload succeeded on only one replica.
- Differing `query.lookback-delta` or feature flags.
- Same query yet different T or different scrape/remote ingest data.
- One replica recently restarted/replayed WAL, leaving head or targets incomplete.
- HA dedup/remote read or differing external labels at the data source.

**Do not conclude:** Same config file in the repo guarantees identical outputs. Inspect **loaded config + flags + actual build + data state** on each process.

### 13.4. Scenario D — After restart, HTTP health returns 200 yet queries still fail

**Observations:**

~~~text
GET /-/healthy                  -> HTTP 200
GET /-/ready                    -> HTTP 503
GET /api/v1/status/walreplay    -> state = in progress
~~~

This can be normal WAL recovery before the server becomes ready, not necessarily a dashboard bug. Next actions:

1. Monitor WAL progress via the endpoint if supported by your version.
2. Check storage I/O, free disk space, logs, and startup time vs. baseline.
3. Compare `runtimeinfo.startTime` with the recent restart time.
4. Once `/-/ready` returns HTTP 200, confirm loaded config and returning metrics/queries.
5. If replay stalls abnormally, follow storage/TSDB runbooks with backups; **never delete WAL manually “to speed things up.”**

**Do not conclude:** Health 200 means TSDB is query-ready. Health and readiness have distinct contracts.

## 14. A read-only inspection workflow without changing config

### 14.1. Bash with curl and jq

These commands only issue **GET** requests, suited for endpoints you are authorized to access. Substitute `BASE` with your actual internal/HTTPS URL:

~~~bash
BASE='http://127.0.0.1:9090'

# 1. Process/version
curl -fsS "$BASE/api/v1/status/buildinfo" \
  | jq -r '.data | {version, revision, goVersion, buildDate}'

# 2. Runtime + config reload
curl -fsS "$BASE/api/v1/status/runtimeinfo" \
  | jq '.data | {startTime, serverTime, reloadConfigSuccess, lastConfigTime, storageRetention}'

# 3. Key flags
curl -fsS "$BASE/api/v1/status/flags" \
  | jq '.data | with_entries(select(.key | test("storage.tsdb|query.lookback|web.enable")))'

# 4. TSDB head and top metric counts
curl -fsS "$BASE/api/v1/status/tsdb?limit=10" \
  | jq '.data | {headStats, seriesCountByMetricName}'

# 5. Is loaded config readable?
curl -fsS "$BASE/api/v1/status/config" \
  | jq -e '.status == "success" and (.data.yaml | type == "string")'

# 6. Health and readiness
curl -s -o /dev/null -w 'healthy_http=%{http_code}\n' "$BASE/-/healthy"
curl -s -o /dev/null -w 'ready_http=%{http_code}\n' "$BASE/-/ready"
~~~

Step 5's `status/config` check **only outputs a boolean**, avoiding leaking full YAML. If inspecting individual config fields, use an authorized channel and redact sensitive output.

**Note:** `jq -e` exits non-zero on false/null; `curl -f` exits non-zero on HTTP >=400. In full scripts, handle network, HTTP, and parser errors explicitly instead of relying only on final stdout.

### 14.2. PowerShell 5.1: collecting a summary table

~~~powershell
$ErrorActionPreference = 'Stop'
$base = 'http://127.0.0.1:9090'

$build = (Invoke-RestMethod -Uri "$base/api/v1/status/buildinfo").data
$runtime = (Invoke-RestMethod -Uri "$base/api/v1/status/runtimeinfo").data
$tsdb = (Invoke-RestMethod -Uri "$base/api/v1/status/tsdb?limit=10").data
$flags = (Invoke-RestMethod -Uri "$base/api/v1/status/flags").data

[PSCustomObject]@{
    Version = $build.version
    Revision = $build.revision
    StartTime = $runtime.startTime
    LastConfigTime = $runtime.lastConfigTime
    ReloadSuccess = $runtime.reloadConfigSuccess
    HeadSeries = $tsdb.headStats.numSeries
    HeadChunks = $tsdb.headStats.chunkCount
    LookbackDelta = $flags.'query.lookback-delta'
    TSDBPath = $flags.'storage.tsdb.path'
    Retention = $flags.'storage.tsdb.retention.time'
} | Format-List
~~~

This example writes no files and mutates nothing on the server. It assumes endpoints are reachable and fields exist; on older servers missing `tsdb` stats or specific flags, check optional fields before formatting.

### 14.3. Recording evidence safely

When capturing evidence for incident records, save **selectively**:

~~~text
Incident UTC timestamp:
Prometheus endpoint/replica identifier:
Build version + revision:
Process startTime:
Last loaded config time + reloadSuccess:
Relevant flag names/values:
headStats.numSeries + chunkCount:
Top metric names and series counts:
Top label names and distinct counts:
WAL state (if startup):
Hypothesis and next test:
~~~

Never attach entire loaded YAML files or raw labels containing internal topology to public tickets. When sensitive evidence must be archived, store it in access-controlled internal repositories with proper retention policies.

## 15. Monitoring with metrics to know when to call the status API

HTTP status endpoints provide **a snapshot at call time**. For long-term trends, scrape Prometheus's own self-monitoring metrics (when an appropriate scrape pipeline exists):

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

~~~promql
prometheus_build_info
~~~

These metrics supply trends and labels for dashboards/alerts; `status/*` lets you inspect detailed process state when anomalies arise.

### 15.1. Alerting on config reload failures

Example alert rule when Prometheus self-scrapes `/metrics`:

~~~yaml
groups:
  - name: prometheus-self-health
    rules:
      - alert: PrometheusConfigReloadFailed
        expr: prometheus_config_last_reload_successful == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus reports last config reload failed"
~~~

`for: 2m` is an illustrative threshold. If **Prometheus itself goes down**, it cannot evaluate this alert either; an external monitor or HA setup is needed to detect process outages.

### 15.2. Tracking head series on dashboards

~~~promql
prometheus_tsdb_head_series
~~~

You can show the gauge's rate of change using an appropriate gauge function like:

~~~promql
deriv(prometheus_tsdb_head_series[30m])
~~~

Here `deriv` estimates the **series/second** trend over a 30-minute window, not a request rate. Because head series fluctuates with churn, compaction, and restarts, interpret short-window trends carefully.

Never hardcode a universal `numSeries > N` threshold across all Prometheus instances: actual capacity depends on RAM, scrape interval, histogram shapes, query load, label lengths, retention, remote write, and hardware.

### 15.3. Status API and PromQL complement each other

| Question | Appropriate status API | Helpful metric/PromQL |
|---|---|---|
| Which binary is running right now? | `status/buildinfo` | `prometheus_build_info` if self-scraped |
| Did the recent reload succeed? | `status/runtimeinfo` | `prometheus_config_last_reload_successful` |
| Does loaded config have the new job? | `status/config` | `up`, `targets` confirm live scraping |
| What is query lookback set to? | `status/flags` | Verify effect via raw query at T |
| How many series are in the head? | `status/tsdb` | `prometheus_tsdb_head_series` trend |
| Which metrics/labels drive high cardinality? | Top tables in `status/tsdb` | Bounded metadata/raw metric/series queries |
| What do persisted blocks look like? | `status/tsdb/blocks` (experimental) | TSDB self-metrics, storage monitoring |
| Is startup replaying WAL? | `status/walreplay` | Readiness and logs/storage metrics |

## 16. Troubleshooting table for reading HTTP status APIs

| Symptom | Possible cause | Check/remediation |
|---|---|---|
| `status/tsdb` returns HTTP 404 | Wrong URL prefix or server/version unsupported | Check `status/buildinfo`, `web.external-url`, proxy path, and version docs |
| `status/tsdb/blocks` missing | Experimental endpoint or older version | Check `buildinfo`; don't assume TSDB has no blocks |
| `status/config` shows old config | File changed on disk but reload hasn't succeeded | Check `runtimeinfo.reloadConfigSuccess`, `lastConfigTime`, reload logs |
| `status/config` lacks comments | YAML dump API strips comments | Compare YAML semantically, not byte-for-byte text diff |
| `status/config` has job yet `up` is missing | Discovery/relabeling/targets or scrape failure | Check `/api/v1/targets`, target relabeling, logs, and `up` |
| `status/flags` missing expected flag | Different version, config/flag renamed | List keys on actual server; don't fill defaults from memory |
| Query lookback differs between HA replicas | Different `query.lookback-delta` or query overrides | Compare `status/flags` and `buildinfo` per process |
| Retention in flags differs from expected | Deployment passed flags overriding YAML assumptions | Check startup args, data path, size/time retention |
| `runtimeinfo.reloadConfigSuccess=false` | YAML/rules or reload error | Check logs, inspect loaded config, validate before reload |
| `runtimeinfo.startTime` unexpectedly recent | Process restart/rollout/eviction | Check orchestration events, restarts, WAL replay |
| `runtimeinfo.timeSeriesCount` differs from `headStats.numSeries` | Different snapshot time T/schema/semantics | Read from same process closely in time; don't require exact match |
| `headStats.maxTime` looks like a far-future year | Confused milliseconds with seconds | Divide by 1000 before Unix time conversion |
| `headStats.numSeries` rising rapidly | Growing targets or dynamic labels/cardinality | Inspect top metrics, top label values, fix instrumentation |
| `labelValueCountByLabelName.user_id` very high | User IDs injected into metric labels | Move IDs to logs/traces; normalize routes/labels |
| Sum of `seriesCountByLabelValuePair` exceeds `numSeries` | One series carries multiple label pairs | Do not sum pair rows as disjoint sets |
| `memoryInBytesByLabelName` misread as heap RAM | Stat measures byte lengths of label values | Use Go/process/TSDB metrics for real memory |
| `tsdb/blocks` shows many blocks for same metric | Series spans multiple time ranges | Never sum block `numSeries` to count unique series |
| `walreplay` state in progress, `ready` failing | WAL replaying on startup | Monitor replay, disk I/O, and logs; never delete WAL |
| `/-/healthy` returns 200 yet queries fail | Health differs from readiness/query availability | Check `/-/ready` and WAL/TSDB |
| HTTP 200, JSON `data` missing expected field | Version difference or optional schema field | Check server version, handle missing keys |
| Response is HTML | Proxy/login/wrong route | Check status, Content-Type, path, and permissions |
| API returns HTTP 403 | Blocked by policy/auth/ingress | Use valid permissions; never bypass security |
| Graph shows TSDB series rising slowly while snapshot differs | Different scrape vs. HTTP read times | Compare timestamps and trend direction, not exact equality |
| `prometheus_build_info` absent in PromQL | Self-scrape missing or metrics stale | Use `status/buildinfo` directly for the process |
| Two replicas share version string yet behave differently | Revision, flags, loaded config, or data diverged | Compare `revision`, `flags`, `config`, `runtime`, and raw data |
| Output leaks internal URLs in tickets | Unredacted YAML/labels dump | Extract only needed fields, check access, scrub sensitive artifacts |
| Query `status/tsdb?limit=10000` too heavy | Unnecessarily huge stats payload | Lower `limit` to 10–20 and inspect targeted slices |

### 16.1. Incident handling sequence

1. Confirm URL points to **the right instance** and check `/-/ready`/`/-/healthy`.
2. Record `buildinfo.version` + `revision` and `runtimeinfo.startTime`.
3. Check `runtimeinfo.reloadConfigSuccess` and `lastConfigTime`.
4. Read **selectively** the relevant loaded config and flags.
5. If data is missing, move to `targets`, `up`, raw metric queries, and scrape logs.
6. If latency/memory spiked, inspect `headStats` + top cardinality tables.
7. If startup is slow, inspect `walreplay`, storage I/O, and readiness.
8. If persistence/compaction is suspect, check `tsdb/blocks` (if supported) alongside TSDB metrics.
9. Compare measurements **before/after changes on the same server** before acting.
10. Perform restart/reload/admin operations strictly under dedicated change procedures, never as part of “status inspection.”

## 17. Practice exercises with answers

### Exercise A — Which endpoint returns loaded YAML config?

An operator wants to check which `scrape_interval` is currently loaded into Prometheus, not the edited file on disk. Which endpoint fits?

**Answer:** `GET /api/v1/status/config`, reading `data.yaml` and parsing YAML. Also check `status/runtimeinfo.reloadConfigSuccess` if a change occurred recently.

### Exercise B — Does 7-day retention live in flags or config?

`status/config` shows `global.scrape_interval: 15s`, while `status/flags` shows `storage.tsdb.retention.time="7d"`. Can you say retention is 15 seconds?

**Answer:** No. 15 seconds is the **scrape interval**; 7 days is the **time-based retention** set by flag; also check size limits/storage policies.

### Exercise C — Reading head cardinality

`headStats.numSeries=500000`; `seriesCountByMetricName` shows `http_requests_total=360000`. What percentage of head series does this metric represent?

**Answer:** `360000/500000=0.72=72%` of the snapshot's head series. This flags the metric for investigation, though it does not automatically prove a bug.

### Exercise D — Distinct label values vs. number of targets

`labelValueCountByLabelName` shows `user_id=250000`. Can you infer there are 250,000 Prometheus targets?

**Answer:** No. That is **250,000 distinct values of the `user_id` label** within TSDB head statistics, not target count. This indicates unbounded cardinality.

### Exercise E — Is summing label-pair series counts valid?

`seriesCountByLabelValuePair` shows `job=api → 370000` and `namespace=payments → 155000`. Can you state the head has at least 525,000 series?

**Answer:** No. A single series can carry both label pairs simultaneously, so summing double-counts. Read the head total from `headStats.numSeries`.

### Exercise F — Does memoryInBytesByLabelName mean RSS?

A label entry shows 2,500,000 bytes. Can you conclude the Prometheus process allocates 2.5 MB of RAM for all processing related to that label?

**Answer:** No. The API documents this stat as derived from **total length of label values**; it is not an exact measure of heap/RSS across all memory structures and caches.

### Exercise G — Unix timestamp in headStats

`headStats.maxTime` is a 13-digit number in milliseconds. When passing it to a function expecting **Unix seconds**, what must you do?

**Answer:** **Divide by 1000** first, then convert to UTC. Do not pass it directly as seconds.

### Exercise H — Why does health return 200 while readiness fails?

`GET /-/healthy` returns 200, `GET /-/ready` returns 503, and WAL replay state is `in progress`. Can you assert Prometheus is query-ready?

**Answer:** No. Health only indicates the HTTP endpoint is alive; the server may still be replaying the WAL and not ready for queries. Monitor replay, readiness, and storage health.

### Exercise I — Can TSDB block numSeries be summed for unique history?

Two blocks contain the same metric with identical label sets over two consecutive time windows. Each block has `numSeries=100`. Is total unique series definitely 200?

**Answer:** No. The same series identity can exist in both blocks. Summing `numSeries` only adds per-block entries, not distinct series across retention.

### Exercise J — Why does buildinfo work while prometheus_build_info is empty?

The server still responds to HTTP `status/buildinfo`, yet the self-scrape job was removed. What happens?

**Answer:** `status/buildinfo` reads the process's build metadata directly, so it still succeeds. `prometheus_build_info` in PromQL requires scraped samples stored in TSDB, so it may be absent.

### Exercise K — Failed reload vs. changed file on disk

`runtimeinfo.reloadConfigSuccess=false` while the file on disk was edited. Can you conclude the new changes are active?

**Answer:** No. The file may have changed while the process continues running the old loaded config. Inspect `status/config` and logs; validate syntax before an authorized reload.

### Exercise L — Two replicas with the same version returning different results

Replicas A and B both report version `3.x.y`, yet their `revision` differs. Can you conclude the binaries are identical?

**Answer:** No. Inspect `revision`, build metadata, flags, loaded config, and raw data on each instance. Identical version strings do not guarantee identical binaries/feature flags.

### Exercise M — Does limit=10 delete series from TSDB?

A user queries `/api/v1/status/tsdb?limit=10`. The API returns only 10 entries per table. Does this shrink the head down to 10 series?

**Answer:** No. `limit` only caps **the number of entries returned per statistics table**; it never alters TSDB data or retention.

### Exercise N — Label cardinality spike after deployment

A service adds label `route="/orders/84721"` with a different value per request. Which indicator highlights the issue and what is the fix?

**Answer:** `labelValueCountByLabelName` for `route` spikes sharply; `seriesCountByMetricName` for the request metric also rises. Use route templates `/orders/{id}` or bounded labels; keep per-request IDs in logs/traces.

### Exercise O — Which API creates a TSDB snapshot?

A learner is authorized only to **read status**. Should they run `POST /api/v1/admin/tsdb/snapshot` in the lab?

**Answer:** No. Snapshot is a mutating **TSDB Admin API** operation; this lesson only reads state via `GET /api/v1/status/...`. Never enable `web.enable-admin-api` just to inspect head stats.

## 18. Production checklist: safely reading TSDB, config, and process status

### 18.1. Verify process and version

- [ ] Calling the exact **Prometheus instance**, not a proxy routing randomly to a different HA replica.
- [ ] URL, reverse proxy prefix, HTTPS, and permissions have been verified.
- [ ] Read `/api/v1/status/buildinfo` and captured **version + revision** for the incident record.
- [ ] Read `runtimeinfo.startTime` to detect recent restarts/rollouts.
- [ ] Aware that TSDB `prometheus_build_info` **differs** from HTTP process `buildinfo` if self-scraping fails.
- [ ] When using newer endpoints, verified server version support or checked OpenAPI/docs for the running version.
- [ ] JSON parser tolerates optional fields and schema differences across releases.
- [ ] Scripts do not treat HTTP 200 with empty data or missing fields as a default 0 value.

### 18.2. Inspect loaded config and flags

- [ ] Use `/api/v1/status/config` to inspect **currently loaded YAML**, not just files on disk.
- [ ] Know `data.yaml` is a **YAML string inside JSON**, not a `data.global` object.
- [ ] Do not rely on comments or byte-for-byte diffs because the YAML dump strips comments.
- [ ] Check `runtimeinfo.reloadConfigSuccess` and `lastConfigTime` after recent changes.
- [ ] When reload fails, never assume YAML on disk became the active config.
- [ ] Read `/api/v1/status/flags` for retention, lookback, data path, and lifecycle/admin flags when needed.
- [ ] Never infer flag values from doc examples; always inspect the target process.
- [ ] Distinguish `scrape_interval`, `evaluation_interval`, `query.lookback-delta`, and `storage.tsdb.retention.time`.
- [ ] After config loads, still check `targets`, `up`, and raw metrics to confirm collection actually works.

### 18.3. Analyze TSDB and cardinality

- [ ] Know `headStats.numSeries` measures **TSDB head** series, not total unique series over retention.
- [ ] Know `chunkCount` is not series count, sample count, or bytes.
- [ ] Know `headStats.minTime`/`maxTime` are in **milliseconds** and convert timestamps accurately.
- [ ] Inspect `seriesCountByMetricName` to find metrics occupying many series.
- [ ] Inspect `labelValueCountByLabelName` to find labels with many distinct values.
- [ ] Inspect `seriesCountByLabelValuePair` without summing rows as disjoint series sets.
- [ ] Never treat `memoryInBytesByLabelName` as exact process RSS/heap memory.
- [ ] Know `limit` caps statistics entries, not actual TSDB cardinality.
- [ ] Compare before/after snapshots **on the same process with UTC timestamps**.
- [ ] Cross-check with `prometheus_tsdb_head_series`, process memory, and query load when diagnosing resource growth.
- [ ] Do not blindly drop metrics feeding alerts/dashboards merely because they top series count tables.
- [ ] For `route` labels, confirm route patterns do not embed per-request dynamic IDs.

### 18.4. Persistence, startup, and security

- [ ] Know `/api/v1/status/tsdb/blocks` is **experimental** and may change across versions.
- [ ] Never sum `stats.numSeries` across blocks to derive total unique series.
- [ ] Never treat an absent block or min/max gap as sole proof of data loss.
- [ ] On slow startup, check `/api/v1/status/walreplay` and `/-/ready`; distinguish health from readiness.
- [ ] Never delete WAL files or invoke TSDB admin actions just because WAL replay is running.
- [ ] Never enable `--web.enable-admin-api` or `--web.enable-lifecycle` just to read status.
- [ ] Restrict access to config, flags, runtime, and label metadata via network/proxy controls.
- [ ] Never paste raw YAML containing infrastructure details into public tickets/logs.
- [ ] Verify lab commands are strictly **GET/read-only** before running them.
- [ ] For severe incidents, handle restarts/reloads/deletes/backfills under separate change control and backups.

### 18.5. Validate conclusions, not just data collection

- [ ] Every conclusion cites **endpoint, process identity, UTC timestamp, and exact field**.
- [ ] Clearly separate results **direct from the HTTP process** from scraped metrics stored in TSDB.
- [ ] Compare config + flags + runtime + buildinfo whenever two replicas disagree.
- [ ] Evaluate cardinality growth alongside target count, instrumentation changes, and top labels.
- [ ] For multi-hour/multi-day trends, use time-series self-metrics rather than HTTP snapshots alone.
- [ ] Every diagnosis includes **follow-up verification** via raw metrics, targets, logs, or storage monitoring when needed.

**Key takeaway:** Diagnosing Prometheus properly means more than asking “how many series?” or “which version?”. Link three layers of evidence: **(1) TSDB head/cardinality, (2) loaded YAML and startup flags, (3) runtime/build/reload/WAL state**. Then cross-check with `up`, raw queries, Grafana, and business behavior. The status HTTP API is an **observation tool**, not permission to modify or delete data.

## 19. Official references

1. [Prometheus HTTP API — Status: config, flags, runtimeinfo, buildinfo, tsdb, blocks, WAL replay](https://prometheus.io/docs/prometheus/latest/querying/api/)
2. [Prometheus Management API — healthy, ready, reload, quit](https://prometheus.io/docs/prometheus/latest/management_api/)
3. [Prometheus configuration — global scrape/evaluation, scrape_configs, TSDB settings](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
4. [Prometheus storage — local TSDB, WAL, retention, and block lifecycle](https://prometheus.io/docs/prometheus/latest/storage/)
5. [Prometheus data model — time series identity and labels](https://prometheus.io/docs/concepts/data_model/)
6. [Prometheus metric and label naming — controlling cardinality](https://prometheus.io/docs/practices/naming/)
7. [Prometheus instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
8. [Prometheus querying basics — time selectors and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
9. [Prometheus query operators — aggregation and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
10. [Prometheus command-line promtool — validating configs and rule files](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus recording rules — rule configuration and reload](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
12. [Prometheus alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)

**Version note:** Endpoints `/api/v1/status/config`, `flags`, `runtimeinfo`, `buildinfo`, and `tsdb` follow current official Prometheus documentation at the time of writing (2026-12-06). `tsdb/blocks` is marked **experimental**; `runtimeinfo` fields and WAL replay progress details can vary. When operating a specific Prometheus release, always prioritize that version's actual API response and docs over hardcoding illustrative fields from this lesson.
