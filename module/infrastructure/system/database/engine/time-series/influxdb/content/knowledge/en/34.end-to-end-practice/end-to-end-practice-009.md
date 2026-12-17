# Migrating a Data Pipeline from InfluxDB 2.x to InfluxDB 3

> **Chapter:** End-to-End Practice  
> **Scenario:** Migrate a `cpu` measurement currently written by Telegraf into InfluxDB OSS 2.x over to InfluxDB 3 Core. The lab walks through source inventory, line protocol export, target database creation, data import, result reconciliation, switching Telegraf to dual-write, cutover, and rollback. Sample commands use Windows PowerShell; adjust URLs, paths, database names, and environment variables for your lab.

## 1. Expected Outcomes

Complete this practice when you can:

1. Accurately identify the bucket, measurement, retention, tags, fields, and time range of an active pipeline on InfluxDB 2.x.
2. Produce an inspectable and reusable line protocol export.
3. Create an InfluxDB 3 Core database with matching retention and import with exact timestamp precision.
4. Prove target data matches source using independent queries across time ranges, tag groups, and fields.
5. Configure Telegraf to write the same stream to both v2 and v3 during validation.
6. Convert queries from Flux to SQL or InfluxQL, checking dependent dashboards and alerts.
7. Execute cutover with a defined watermark, PASS/FAIL criteria, and a rollback plan.

The objective is migrating one selected data stream. Finishing this lab does not automatically migrate all v2 organizations, tasks, dashboards, tokens, and applications to v3.

## 2. Lab Scope and Assumptions

### 2.1. Before and After Architecture

| Component | Before Migration | After Migration |
|---|---|---|
| Database engine | InfluxDB OSS 2.x (TSM) | InfluxDB 3 Core |
| Collector | Telegraf | Telegraf |
| Measurement/table | `cpu` | `cpu` |
| Database namespace | Organization + bucket `machine_metrics` | Database `machine_metrics` |
| Write protocol | InfluxDB v2 `/api/v2/write` | Native v3 `/api/v3/write_lp` or v2 compatibility |
| Query language | Flux | SQL or InfluxQL |
| Assumed retention | 90 days | 90 days |

In InfluxDB 3 Core, the target database corresponds in storage role to a bucket. A v2 organization does not carry over as an organization structure in Core. Measurements become tables; tags and fields become typed columns; timestamps are stored in the `time` column.

### 2.2. Selected Data Stream

We use Telegraf `inputs.cpu`, collecting total CPU only to produce measurement `cpu`:

- Tags: `host`, `cpu`.
- Fields: `usage_user`, `usage_system`, `usage_idle`, and other CPU fields emitted by the plugin.
- Illustrative collection cadence: 10 seconds.
- Source bucket: `machine_metrics`.
- Target database: `machine_metrics`.
- Retention: 90 days.

Keeping identical measurement and tag keys minimizes schema churn for applications. If your real system uses another measurement, substitute its name consistently across all commands and queries, maintaining a single mapping throughout the lab.

### 2.3. Prerequisites

- Read permissions on the v2 bucket and write permissions on the v3 target database.
- Running InfluxDB OSS 2.x containing `cpu` measurement data.
- Access to the v2 engine directory if using `influxd inspect export-lp`.
- Installed InfluxDB 3 Core and `influxdb3` CLI.
- Installed Telegraf; Telegraf 1.38 or later is required for native `influxdb_v3` output.
- NTP-synchronized system clocks; all lab timestamps are interpreted as UTC.
- Storage space for exports, checksums, query outputs, and the migration manifest.

Never place real tokens in documentation, Git, shared command history, or CI logs. Use environment variables or secret stores with least-privilege lab tokens.

## 3. Understanding Mapping Before Migrating

### 3.1. Data Mapping

| InfluxDB 2.x | InfluxDB 3 Core | How to Verify |
|---|---|---|
| Organization | No direct mapping in Core | Record org name in manifest for traceability |
| Bucket `machine_metrics` | Database `machine_metrics` | `SHOW DATABASES` or CLI |
| Measurement `cpu` | Table `cpu` | `SHOW TABLES` |
| Tag `host` | String tag column `host` | `SHOW COLUMNS FROM cpu` |
| Tag `cpu` | String tag column `cpu` | `SHOW COLUMNS FROM cpu` |
| Field `usage_idle` | Typed field column `usage_idle` | Inspect schema and query |
| Field `usage_user` | Typed field column `usage_user` | Inspect schema and query |
| `_time` | `time` | Compare UTC instants and precision |
| Bucket retention | Database retention | Configured at v3 Core database creation |

Line protocol carries measurements/tables, tag sets, field sets, and timestamps. It does not carry full metadata for organizations, buckets, tokens, dashboards, tasks, or alert rules. Those must be inventoried and configured separately.

### 3.2. Mapping Does Not Imply Query Compatibility

InfluxDB 3 Core supports SQL and InfluxQL. v2 Flux is unsupported in Core. Therefore:

- Write workloads can retain line protocol and use compatibility endpoints to minimize changes.
- Flux queries, tasks, dashboards, and alerts must be rewritten in SQL/InfluxQL or replaced by an alternative design.
- Never assume data appearing in table `cpu` guarantees old queries will execute.

## 4. Inventory and Baseline Capture on the v2 Source

### 4.1. Declaring Connection Details

In PowerShell, configure variables using lab secrets:

~~~powershell
$env:INFLUX_V2_URL = "http://localhost:8086"
$env:INFLUX_V2_ORG = "<v2-organization>"
$env:INFLUX_V2_TOKEN = "<v2-read-write-token>"
$env:INFLUX_V2_BUCKET = "machine_metrics"

$env:INFLUXDB3_HOST_URL = "http://localhost:8181"
$env:INFLUXDB3_AUTH_TOKEN = "<v3-admin-or-database-token>"
~~~

Values in `<...>` are placeholders, not usable tokens.

### 4.2. Confirming Bucket and Retention

~~~powershell
influx bucket list --host $env:INFLUX_V2_URL --org $env:INFLUX_V2_ORG --token $env:INFLUX_V2_TOKEN
~~~

Record the bucket ID, name, organization, and retention duration. Confirm `machine_metrics` holds the exact stream to migrate; avoid picking a similarly named bucket in another organization.

### 4.3. Inventorying Measurement, Tags, and Fields

Run Flux's `schema` package:

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(bucket: "machine_metrics")
schema.tagKeys(bucket: "machine_metrics")
schema.fieldKeys(bucket: "machine_metrics")
schema.tagValues(
    bucket: "machine_metrics",
    tag: "host"
)
~~~

Save outputs alongside inspection timestamps. Confirm `cpu` is the target measurement and list actual tag and field keys. Any extra tags or fields beyond the example must likewise be preserved during export and verified at the destination.

### 4.4. Choosing Time Range and Watermark

Choose a watermark `W` corresponding to a point where source writes have completed, e.g., `2026-12-01T00:00:00Z`. Document:

- `T0`: start of history to preserve.
- `W`: end boundary of the historical snapshot.
- Timezone: UTC.
- Comparison interval: `[T0, W)` — inclusive of `T0`, exclusive of `W`.
- Grace period for late-arriving data if the pipeline emits late events.

Never grab the laptop clock as a watermark if Telegraf/producers hold queued backlogs. Anchor the boundary using event times and source flush state.

### 4.5. Running a Baseline Query on an Always-Present Field

For the CPU plugin, `usage_idle` is used to count samples in this lab. Run the query over the exact time range:

~~~flux
from(bucket: "machine_metrics")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-12-01T00:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle"
    )
    |> group(columns: ["host", "cpu"])
    |> count()
~~~

Save counts per `host` and `cpu`, not merely a grand total. If `usage_idle` is absent in your real environment's schema, pick a field guaranteed to exist on every sample and document that decision in the manifest.

### 4.6. Source Manifest

Before exporting, record:

| Attribute | Lab Value |
|---|---|
| Source product | InfluxDB OSS 2.x |
| Organization | Actual lab organization |
| Bucket | `machine_metrics` |
| Bucket ID | From `influx bucket list` |
| Measurement | `cpu` |
| Tags | `host`, `cpu`, and any actual extra tags |
| Fields | `usage_idle`, `usage_user`, and any actual extra fields |
| Retention | 90 days per lab assumption; verify against source |
| Time range | `[T0, W)` |
| Timestamp precision | Inspect export output; state precision explicitly |
| Baseline query | Flux query from Section 4.5 |

Do not proceed without knowing the bucket ID, engine path, retention, and target measurement.

## 5. Preparing Export Storage and Extracting Data

### 5.1. Creating the Working Directory

~~~powershell
New-Item -ItemType Directory -Force -Path .\migration
~~~

Store in this directory:

- `cpu.lp`: line protocol export.
- `source-manifest.txt`: bucket, schema, retention, time range, and watermark details.
- `source-count.csv`: baseline counts by `host`/`cpu`/time window.
- `target-count.csv`: reconciliation results from v3.
- `checksums.txt`: checksums of exports and batches.

Never store tokens inside these files.

### 5.2. Exporting InfluxDB OSS 2.x as Line Protocol

When accessing InfluxDB OSS 2.x engine files directly, use `influxd inspect export-lp`. The tool takes a bucket ID, engine path, and output path, and supports filtering by measurement and time bounds:

~~~powershell
influxd inspect export-lp --bucket-id "<bucket-id>" --engine-path "<path-to-influxdbv2-engine>" --measurement cpu --start "2026-11-01T00:00:00Z" --end "2026-12-01T00:00:00Z" --output-path ".\migration\cpu.lp"
~~~

This exports measurement `cpu` across the selected history. `--start` and `--end` accept RFC3339 timestamps. Inspect actual results at both ends of the window and record boundary behavior in the manifest; never assume adjacent export batches are automatically gap-free and non-overlapping.

This command reads on-disk TSM data for the bucket. For a consistent snapshot in the lab, pause writers per your maintenance plan, wait for Telegraf flushes to succeed, and follow snapshot/inspection procedures appropriate to your deployment before exporting. Never treat TSM exports as capturing unflushed cache/WAL data from a continuously receiving source.

`influxd inspect export-lp` applies to OSS with local engine files. On InfluxDB Cloud TSM, users lack server engine-path access; use service-supported query/export APIs and convert outputs to line protocol using verified mappings.

### 5.3. Inspecting the Export File

~~~powershell
Get-Item .\migration\cpu.lp | Select-Object Name, Length, LastWriteTime
Get-Content .\migration\cpu.lp -TotalCount 5
Get-FileHash .\migration\cpu.lp -Algorithm SHA256
~~~

Verify:

- File is non-empty and contains measurement `cpu`.
- Tags/fields match the baseline schema.
- Every line includes a timestamp; do not let the server assign current time.
- Integer fields retain the `i` suffix where line protocol represents signed integers.
- Strings remain quoted and special characters properly escaped.
- Timestamp precision in the file is explicitly confirmed prior to import.

Record the SHA-256 hash in the manifest. Checksums prove files/batches did not mutate between export and import; they do not prove file contents match the logical source dataset.

### 5.4. Checking Line Counts vs. Data Points

One line protocol line corresponds to one exported point, not one field value. A point can contain multiple fields. Therefore:

- Never equate total field values with point counts.
- Pick a field present on every point, such as `usage_idle`, to reconcile sample counts.
- Compare counts per `host`/`cpu` tag set and time window.
- If exports span multiple files, verify total line counts and time-range boundaries.

If the source has duplicate point identities or field conflicts, investigate and resolve per business rules before importing; do not rely on replay to reproduce last-write ordering deterministically in v3.

## 6. Creating the Target Database and Mapping Retention

### 6.1. Choosing Retention Before Database Creation

Assume the v2 bucket uses a 90-day retention. Create the Core database with matching duration:

~~~powershell
influxdb3 create database --host $env:INFLUXDB3_HOST_URL --token $env:INFLUXDB3_AUTH_TOKEN --retention-period 90d machine_metrics
~~~

In InfluxDB 3 Core, retention is set at database creation and cannot be edited later. Changing retention afterward requires creating a new database with the desired duration and migrating data over.

If the v2 source uses infinite retention (duration `0` in v2 config), specify `--retention-period none` in v3. Never carry `0d` from v2 into `0d` in v3: in Core, `0d` expires data immediately so queries return nothing. Never skip this step, as retention defines data semantics.

### 6.2. Confirming the Target Database

~~~powershell
influxdb3 show databases --host $env:INFLUXDB3_HOST_URL --token $env:INFLUXDB3_AUTH_TOKEN
~~~

Confirm database `machine_metrics` exists with accurate retention. Core uses implicit schema mode; tables and columns are created automatically on write. Schema mode cannot be altered after database creation.

### 6.3. Accounting for Retention Differences Before Reconciling Counts

When reconciling, compare only time intervals queryable on both source and target. InfluxDB 3 Core enforces retention at query time; expired points are filtered from query results even if physical deletion is still pending. Thus:

- Do not compare full v2 history if older portions exceed target retention.
- Use identical `T0`, `W`, and retention windows across source and target.
- Document any spans excluded due to retention policy.

## 7. Importing Line Protocol into InfluxDB 3 Core

### 7.1. Confirming Timestamp Precision

Line protocol timestamps can be seconds, milliseconds, microseconds, or nanoseconds. InfluxDB 3 Core can auto-detect precision on its native v3 endpoint, yet migrations should specify precision explicitly so points never land in 1970 or at shifted times.

In this lab, after verifying the export uses Unix nanoseconds, pass `ns`:

~~~powershell
influxdb3 write --host $env:INFLUXDB3_HOST_URL --database machine_metrics --token $env:INFLUXDB3_AUTH_TOKEN --precision ns --file .\migration\cpu.lp
~~~

If the file came from another source/adapter using milliseconds, pass `--precision ms`. Never rely on client defaults out of habit; inspect actual timestamps in the file and manifest.

### 7.2. Choosing Partial-Write Behavior

The native v3 HTTP endpoint `/api/v3/write_lp` permits partial writes by default: valid lines may persist even when some lines are rejected. For tightly controlled historical imports, pass `accept_partial=false` to reject the entire batch on any error:

~~~powershell
curl.exe --request POST "$env:INFLUXDB3_HOST_URL/api/v3/write_lp?db=machine_metrics&precision=nanosecond&accept_partial=false" --header "Authorization: Bearer $env:INFLUXDB3_AUTH_TOKEN" --header "Content-Type: text/plain; charset=utf-8" --data-binary "@.\migration\cpu.lp"
~~~

On failure, inspect the response body for line numbers and reasons. With `accept_partial=false`, the whole batch is rejected; fix errors and resend. When using the v2-compatible `/api/v2/write` endpoint, it rejects whole batches on invalid lines and does not support partial writes.

Never pass `no_sync=true` for durability-verified imports. Core waits for WAL persistence before acknowledging by default; `no_sync=true` responds faster at the cost of reduced durability guarantees.

### 7.3. Batching Large Historical Imports

For large exports, split into manageable batches by time range or size:

1. Define non-overlapping intervals and record each batch's start/stop bounds.
2. Preserve original timestamps and tag sets in line protocol.
3. Record checksums and line counts per batch.
4. Import one batch, verify response, and run read-back queries.
5. Proceed to the next batch only after the current batch is confirmed.

If replaying a batch, resend only when contents match the verified original or after analyzing duplicate semantics. InfluxDB 3 merges duplicates by table/tag set/timestamp; when colliding fields carry differing values, the surviving value is not guaranteed deterministic.

### 7.4. Verifying Auto-Generated Schema

~~~sql
SHOW TABLES;
SHOW COLUMNS FROM cpu;
~~~

Check:

- Table `cpu` exists.
- Tag columns `host` and `cpu` have matching string/tag types.
- Field columns like `usage_idle` and `usage_user` have matching numeric types.
- Column `time` exists.
- No tag was mistakenly written as a field or vice versa.

If any field key carries conflicting data types in the export, resolve the schema conflict before importing the full dataset.

## 8. Reconciling Source and Target Data

### 8.1. Running SQL Queries on v3

Example reconciling one historical day:

~~~sql
SELECT
    host,
    cpu,
    COUNT(*) AS point_count,
    AVG(usage_idle) AS avg_idle,
    MIN(usage_idle) AS min_idle,
    MAX(usage_idle) AS max_idle
FROM cpu
WHERE time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-11-02T00:00:00Z'
GROUP BY host, cpu
ORDER BY host, cpu;
~~~

`COUNT(*)` counts rows/points in the table. In the CPU stream, `usage_idle` is expected on every sample; if your actual schema has sparse fields, compare field-specific counts separately from point counts rather than assuming equality.

Run via CLI:

~~~powershell
influxdb3 query --host $env:INFLUXDB3_HOST_URL --database machine_metrics --token $env:INFLUXDB3_AUTH_TOKEN "SELECT host, cpu, COUNT(*) AS point_count, AVG(usage_idle) AS avg_idle, MIN(usage_idle) AS min_idle, MAX(usage_idle) AS max_idle FROM cpu WHERE time >= '2026-11-01T00:00:00Z' AND time < '2026-11-02T00:00:00Z' GROUP BY host, cpu ORDER BY host, cpu"
~~~

### 8.2. Running the Same Scope in Flux on v2

~~~flux
from(bucket: "machine_metrics")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-11-02T00:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle"
    )
    |> group(columns: ["host", "cpu"])
    |> count()
~~~

Flux `count()` here counts records of field `usage_idle` within each group table. Compare it against v3 `COUNT(*)` only when that field appears on every point in the stream. Otherwise, use field-specific counts and row-level/export queries to isolate differences.

### 8.3. InfluxDB 3 Core Query Time-Range Limit

Current InfluxDB 3 Core documentation limits query time ranges to roughly 72 hours, covering both recent and historical data. When validating 30 or 90 days of history, chunk queries into windows under 72 hours, such as daily slices. Never treat a time-range limit error on a 90-day query as a migration failure.

### 8.4. Comparing by Key, Not Just Grand Totals

Build a reconciliation table by `host`, `cpu`, and time window:

| Host | CPU Tag | Window UTC | Source Count | Target Count | Delta |
|---|---|---|---:|---:|---:|
| host-a | cpu-total | 00:00–01:00 | 360 | 360 | 0 |
| host-b | cpu-total | 00:00–01:00 | 360 | 359 | -1 |

For every non-zero delta:

1. Check min/max timestamps on both sides.
2. Drill down to identify missing or extra timestamps.
3. Compare tag sets and field values at those timestamps.
4. Inspect rejected lines, retention, batch boundaries, and duplicates.
5. Document root cause and remediation; never adjust expected counts just to force a PASS.

### 8.5. Verifying Values and Business Queries

Beyond counts, compare:

- Sample start, middle, and end timestamps for each host.
- `usage_idle` and `usage_user` values at identical timestamps.
- `AVG`, `MIN`, `MAX` across identical time windows.
- Tag value sets and group counts.
- Active alert thresholds, e.g., `usage_idle < 10`.

Both queries must share identical UTC start/stop bounds, tag filters, group keys, and empty-window rules. If a Flux query uses `fill()` or `aggregateWindow()`, translate those semantics faithfully into SQL/InfluxQL and verify output rather than translating function names mechanically.

## 9. Switching Telegraf to Dual-Write

### 9.1. Why Use Dual-Write During Validation

After importing history and confirming counts/values, write the live stream simultaneously to v2 and v3 briefly. This lets you compare live data at matching event times while keeping v2 warm as a rollback path.

In a lab with a maintenance window, you can pause Telegraf during history export/import and restart it with dual-write configured. For production requiring minimal downtime, enable dual-write ahead of the watermark, split historical backfill and catch-up into non-overlapping spans, and reconcile every span before cutover.

### 9.2. Configuration for Telegraf 1.38 and Later

The configuration below collects total CPU and ships each metric to both InfluxDB v2 and InfluxDB 3 Core:

~~~toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false
  report_active = false

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_V2_TOKEN}"
  organization = "${INFLUX_V2_ORG}"
  bucket = "machine_metrics"

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUXDB3_AUTH_TOKEN}"
  database = "machine_metrics"
~~~

Output `influxdb_v3` uses native `/api/v3/write_lp` and requires Telegraf 1.38 or later. Inject tokens from a secret store or environment variables; never hardcode tokens into committed config files.

### 9.3. If Upgrading Telegraf to 1.38 Is Not Yet Possible

You can use `outputs.influxdb_v2` to write into v3 via its v2 compatibility API. On the output targeting v3 Core, set `organization` to an empty string and `bucket` to the v3 database name. When dual-writing with two instances of the same output plugin, assign each its own URL, token, and bucket; verify with `telegraf --test` before enabling the service.

### 9.4. Testing Config and Sending One Batch

Verify inputs/plugins and formatting:

~~~powershell
telegraf --config .\telegraf-migration.conf --test
~~~

Then execute a single gather/flush cycle across configured outputs:

~~~powershell
telegraf --config .\telegraf-migration.conf --once
~~~

Confirm a fresh batch lands in both v2 and v3. `--test` prints collected metrics; `--once` performs one collection pass and flushes through outputs. Inspect logs for invalid tokens, wrong databases, HTTP errors, or write rejections.

### 9.5. Avoiding Duplicate Conflicts Where Backfill and Dual-Write Overlap

Points are identified by measurement/table, tag set, and timestamp. If the same identity is written twice with differing field values, InfluxDB 3 does not guarantee which overwrite wins. Therefore:

- Lock watermark `W` and separate historical, catch-up, and live spans cleanly.
- Avoid importing a span while Telegraf actively writes the same identity with potentially differing values.
- If overlap occurs, replay only verified identical payloads; never use replay to update stale values.
- For event/state streams with multiple changes sharing a timestamp/tag set, use append-only event times or unique event IDs rather than relying on overwrites.

## 10. Migrating Queries and Application Components

### 10.1. Example Translating Flux Aggregation to SQL

Flux in v2:

~~~flux
from(bucket: "machine_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle"
    )
    |> group(columns: ["host", "cpu"])
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
~~~

Purpose-equivalent SQL in v3:

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 minute', time) AS window_start,
    host,
    cpu,
    AVG(usage_idle) AS avg_idle
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY window_start, host, cpu
ORDER BY window_start, host, cpu;
~~~

This translates the 1-minute mean across identical dimensions. Verify window alignment, timezone, group keys, and gap handling against real data. Flux `createEmpty: false` omits rows for empty windows; the SQL query above likewise returns only groups with data. If dashboards require zeroes or carry-forward values, engineer explicit gap-filling and verify expected output.

### 10.2. Inventorying Flux Tasks, Dashboards, and Alerts

Before cutover, list every consumer reading measurement `cpu`:

| v2 Component | Action for v3 |
|---|---|
| Flux dashboard query | Rewrite as SQL/InfluxQL and compare outputs |
| Flux alert/check | Translate condition and window logic; test true/false cases |
| Flux task/downsampling | Redesign using scheduler/processing path supported by target edition |
| Telegraf write | Switch to native v3 output or v2 compatibility API |
| App using v2 client | Audit endpoint, auth scheme, query language, and response schema |
| Grafana/data source | Add or update data source, check query mode and panels |

Flux is in maintenance mode and unsupported in InfluxDB 3. Flux tasks cannot be moved into Core as runnable tasks. If existing tasks produce rollups, evaluate whether direct v3 queries suffice or an external scheduled job is required; never retire tasks before matching outputs exist.

### 10.3. Verifying Alert Thresholds

Example alert condition when idle CPU drops below 10%:

~~~sql
SELECT
    host,
    cpu,
    AVG(usage_idle) AS avg_idle
FROM cpu
WHERE time >= now() - INTERVAL '5 minutes'
GROUP BY host, cpu
HAVING AVG(usage_idle) < 10;
~~~

Test at least three scenarios:

- Values consistently above threshold: no alert.
- Values consistently below threshold: alert fires.
- Values oscillating around threshold: verify window, duration, and debounce.

Ensure rewritten alert rules preserve units, time windows, and grouping dimensions. Compare outputs against the v2 rule during dual-write.

## 11. Cutover, Rollback, and Ending Dual-Write

### 11.1. Cutover for a Lab with a Maintenance Window

In a lab, use an observable workflow with a collector pause:

1. Lock watermark `W` after Telegraf completes flushing.
2. Stop Telegraf or input producers; record stop time and final batch.
3. Export `cpu` from v2 and import into v3.
4. Run schema, count, timestamp, and value comparisons.
5. Configure Telegraf dual-write to v2 and v3; verify with a test batch.
6. Switch applications/dashboards/alerts to v3 and monitor queries/ingest.
7. Keep the v2 output active throughout the rollback window.

The lab may leave a collection gap during the maintenance window. Document that gap in the report; never fabricate timestamps to fill it.

### 11.2. Cutover for Production Minimizing Downtime

Enable dual-write before backfilling, lock watermark `W` after both outputs confirm writes, then export a consistent snapshot of history prior to `W`. For OSS v2, manage TSM/cache/WAL per deployment snapshot procedures; if reading active write streams, use API/query exports and proper catch-up workflows. Import in batches, reconcile spans before and after the watermark, and avoid overlaps with field conflicts. Never assume disk-level exports capture in-buffer writes.

### 11.3. Criteria to Cut Over Read Traffic

Switch dashboards and applications only when:

- Table/tag/field schemas match mapping.
- Counts by `host`/`cpu`/time window match, or every delta is explained and approved.
- Min/max timestamps and boundary points match.
- Raw and aggregated values satisfy acceptance criteria.
- Replacement SQL/InfluxQL queries are tested with identical time ranges and group keys.
- Alert thresholds pass both false and true cases.
- Telegraf writes cleanly to v3 with zero write rejects or token/permission errors.
- Rollback owner, rollback window duration, and dual-write status are clearly documented.

### 11.4. Rollback

During the rollback window:

1. Keep Telegraf writing to both v2 and v3.
2. If serious query or ingest failures occur on v3, switch read endpoints/dashboards back to v2.
3. Preserve logs, query errors, rejected batches, and watermarks.
4. Fix v3 issues in testing; rerun comparisons before attempting cutover again.

Never disable the v2 output immediately after switching read traffic. If v2 writes stop, subsequent data will be missing upon rollback unless a pre-tested reverse-sync/catch-up plan exists.

### 11.5. Closing the Rollback Window

Only after owners confirm v3 stability for the agreed duration:

- Remove the v2 output from Telegraf configs.
- Place the v2 source in read-only/standby per retention policies.
- Archive manifests, export checksums, query outputs, and the migration report.
- Update runbooks, dashboard data sources, alert routing, and application docs.
- Schedule v2 retirement separately via change management; never delete the source immediately after cutover.

## 12. Official References

1. [Migrate from InfluxDB v1 or v2 to InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/migrate-from-influxdb-v1-v2/).
2. [InfluxDB OSS v2: influxd inspect export-lp](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/export-lp/).
3. [InfluxDB 3 Core: write data and timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
4. [InfluxDB 3 Core: influxdb3 write](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/).
5. [InfluxDB 3 Core: create database and retention](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).
6. [Configure Telegraf to write to InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).
7. [InfluxDB 3 Core: query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
8. [Which InfluxDB 3 should I use? — Flux support and migration](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
