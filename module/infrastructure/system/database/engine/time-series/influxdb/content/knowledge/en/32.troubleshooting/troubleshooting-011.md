# Capturing a Minimal Reproducible Example and Verifying Root Cause After Fixing

An InfluxDB bug can only be resolved reliably when someone else can reproduce it using a small dataset, configuration, and sequence of steps, and when the post-fix outcome can be independently verified. A dashboard screenshot or single log line usually only describes the symptom; they are not sufficient to prove root cause.

The workflow in this guide applies to InfluxDB OSS 1.x and 2.x, plus Telegraf 1.x. Commands explicitly note versions because endpoints, authentication, query languages, and diagnostic tools vary across generations. Before running commands, determine the exact server and client versions experiencing the error.

## 1. What Is a Minimal Reproducible Example?

A minimal reproducible example (MRE) is the smallest combination of data, configuration, and actions that still triggers the bug with observable output. A good MRE answers five questions:

1. Which systems and components are affected?
2. What initial conditions are required?
3. What exact steps trigger the failure?
4. Where does actual output differ from expected output?
5. What evidence proves the bug reproduces consistently and disappears after fixing?

The goal is stripping out irrelevant factors. For example, if a sensor point fails to appear in a bucket, narrow down the entire Telegraf pipeline to one input, one processor, one output, and one line of line protocol. If a query is slow, pin the bucket, measurement, time range, tag filter, and series count before altering query syntax.

An MRE does not need to be a copy of production data. It must preserve the fault-triggering conditions such as field types, tag set, timestamp precision, retention, cardinality, or request ordering. If removing a condition makes the bug disappear, that condition is likely part of the cause.

## 2. Capture Incident State Before Making Changes

Before restarting services, editing configuration, or deleting data, save the initial state. A restart can wipe transient evidence, alter caches, or make intermittent errors harder to reproduce.

### 2.1. Minimal Incident Intake Form

| Group | Information to record |
|---|---|
| Timing | Failure start time, last known good time, timezone, and observation window |
| Scope | Single host or full cluster; one measurement, bucket/database, dashboard, or all ingest streams |
| Versions | InfluxDB, Telegraf, CLI, plugins, client libraries, OS, and architecture |
| Symptom | Verbatim error messages with secrets redacted, HTTP status, request ID, log ID, and frequency |
| Expected | What the data point or query result should look like |
| Actual | Missing points, wrong timestamp, wrong field, wrong tag, slow query, or rejected request |
| Recent changes | Deployments, token updates, config, plugins, retention, schema, DNS, firewall, or upgrades |
| Reproducibility | Always, intermittent, only on one host, one batch, or one time range |

Never put tokens, passwords, private keys, cookies, URLs with embedded credentials, or sensitive sensor values in intake forms. Use consistent placeholders like `TOKEN_REDACTED`; keep option names, data types, tag structures, and inter-field relationships intact so the reproduction stays valid.

### 2.2. Identify Exact Versions

For InfluxDB 1.x:

~~~sh
influxd version
curl -i http://localhost:8086/ping
~~~

Response headers from `/ping` can contain `X-Influxdb-Version`. 1.x services commonly log to the systemd journal or `/var/log/influxdb` depending on OS and installation method.

For InfluxDB OSS 2.x:

~~~sh
influxd version
curl -s http://localhost:8086/health
curl -s http://localhost:8086/ready
~~~

On 2.x, `/health` reports instance health status; `/ready` reports whether the instance is ready to serve requests or still starting up. InfluxDB 2.10 and later may redact details in responses when hardening or `health-auth-mode` is enabled. Never interpret a redacted response as if no checks failed.

For Telegraf:

~~~sh
telegraf version
~~~

Also record plugin versions if plugins are installed externally. The same plugin name can have different options or behavior across Telegraf releases.

## 3. Split the Pipeline into Layers to Isolate Faults

Do not start by bulk-editing configuration. Pinpoint where in the data path the fault occurs:

~~~mermaid
flowchart LR
    A["Source / device"] --> B["Telegraf input"]
    B --> C["Processor / aggregator"]
    C --> D["Telegraf output"]
    D --> E["HTTP / network / auth"]
    E --> F["InfluxDB write API"]
    F --> G["Bucket or DB / RP"]
    G --> H["Query API"]
    H --> I["Dashboard / alert / app"]
~~~

| Layer | Diagnostic question | Evidence |
|---|---|---|
| Source | Does the device or source endpoint return data? | Raw payload, status code, response latency |
| Input | Does the plugin collect metrics? | `Telegraf --test` output, plugin logs |
| Processor/aggregator | Does anything rename measurements, tags, fields, or drop metrics? | Compare metrics before and after each processor |
| Output | Does Telegraf send to the right host, organization, bucket, or database/RP? | Redacted configuration, debug logs, file output |
| Network/auth | Are DNS, TLS, proxy, firewall, and tokens valid? | Connectivity checks, HTTP status, certificate, permissions |
| Write API | Does the server accept the full batch or reject partially? | Response status and body |
| Storage/schema | Were points written to the right destination, right type, and within retention? | Direct read query, schema, and retention |
| Query | Does the query filter the wrong time, tag, field, or bucket? | Minimal query, raw results |
| Application | Does the dashboard use the right datasource, timezone, and variables? | Actual request/query sent by application |

If direct queries succeed while the dashboard fails, focus on datasources, template variables, timezones, and dashboard caching. If Telegraf produces valid metrics yet writes fail, focus on outputs, HTTP, and permissions. If writes succeed yet queries return empty, inspect bucket/database, RP, timestamps, and query predicates.

## 4. Build the Smallest Reproducible Dataset

Line protocol is a convenient way to remove devices, input plugins, and most of the Telegraf pipeline from the test. A single line contains measurement, tag set, field set, and timestamp.

Example:

~~~text
sensor,device=sensor-07,site=plant-a temperature=21.4,quality=1i 1765000000000000000
~~~

In this example:

- Measurement is `sensor`.
- Tags are `device` and `site`.
- Fields are float `temperature` and integer `quality`.
- The trailing timestamp is Unix nanoseconds.

Preserve the exact field types and timestamps from the real incident. If an issue occurs only when a field flips from float to integer, a float-only MRE will not reproduce the schema conflict. If the bug involves tag cardinality, retain enough representative series to cross the threshold; a single series cannot simulate cardinality issues.

### 4.1. Test Write to InfluxDB OSS 2.x

Create `repro.lp` containing only the minimal required lines, then post it directly to the write API:

~~~sh
curl -i --request POST \
  "http://localhost:8086/api/v2/write?org=my-org&bucket=debug-repro&precision=ns" \
  --header "Authorization: Token INFLUX_TOKEN" \
  --data-binary @repro.lp
~~~

Replace organization, bucket, and token with test values. The token must have write permissions on the bucket. Use `--data-binary` to preserve newlines and raw file contents. When reproducing batch bugs, start with one line and scale up batch size until the failure triggers.

### 4.2. Test Write to InfluxDB 1.x

On InfluxDB 1.x, the write endpoint is `/write`; database and retention policy are passed via query parameters:

~~~sh
curl -i --request POST \
  "http://localhost:8086/write?db=debug_repro&rp=autogen&precision=ns" \
  --data-binary @repro.lp
~~~

If authentication is enabled, supply credentials matching the server configuration. Do not copy 2.x token syntax verbatim onto 1.x endpoints.

### 4.3. Read Back the Exact Written Point

On 2.x, run a minimal Flux query scoped to bucket, measurement, field, and time range:

~~~flux
from(bucket: "debug-repro")
    |> range(start: 2025-12-06T00:00:00Z, stop: 2025-12-07T00:00:00Z)
    |> filter(fn: (r) =>
        r._measurement == "sensor" and
        r._field == "temperature" and
        r.device == "sensor-07")
~~~

Adjust the time range to cover the test point's timestamp. On 1.x InfluxQL:

~~~sql
SELECT "temperature", "quality"
FROM "debug_repro"."autogen"."sensor"
WHERE "device" = 'sensor-07'
  AND "site" = 'plant-a'
  AND time >= '2025-12-06T00:00:00Z'
  AND time < '2025-12-07T00:00:00Z'
LIMIT 10
~~~

If direct queries find the point while the application does not, data traversed the write path; proceed to check application queries, read permissions, and datasources. If direct queries also miss it, revisit write responses and verify the bucket or database/RP.

## 5. Read HTTP Responses Before Guessing

InfluxDB OSS 2.x returns the final status of the write request. HTTP 204 means all data in the request was written. HTTP 422 means some or all points were rejected; non-rejected points may still have been written and become queryable. Therefore, never blindly retry entire batches without reading the response body.

| HTTP status | Common meaning on 2.x write API | What to inspect |
|---|---|---|
| 204 | Entire request was written | Check query, bucket, time range if data is unseen |
| 400 | Malformed request or line protocol; entire batch rejected | Read first failing line and check escaping, commas, spaces, newlines |
| 401 | Missing/wrong token header or token lacks write permission | Check `Token` scheme, token, and bucket/organization permissions |
| 404 | Organization or bucket does not exist | Verify target resource name and ID |
| 413 | Request too large; entire request rejected | Reduce batch size, inspect proxy and HTTP limits |
| 422 | Syntactically valid data with semantically invalid points | Read message, partial write, schema conflicts, and retention |
| 500 | Server internal error | Correlate logs at same timestamp, request ID, and system load |
| 503 | Server temporarily unable to accept writes | Read `Retry-After`, check readiness, retry with backoff |

The 422 body may detail dropped point counts, conflicting fields, or points outside retention policies. Common causes for rejected points are line protocol parse errors, invalid timestamps, schema conflicts, and retention violations.

### 5.1. Narrow Down a Failing Batch

If a 1,000-line batch returns 422:

1. Save the original batch file and response body.
2. Test a single representative line to verify endpoint and permissions.
3. Split the failing batch in half and send each half separately.
4. Keep bisecting the failing half until you isolate the offending line or subset.
5. Compare the failing line against a succeeding line: measurement, tag set, field types, timestamp, and retention.

This binary search isolates bad input. Only run it in a test bucket or after understanding side effects, because the write API may persist partial batches. Avoid using lines sharing the same series and timestamp in batch-splitting tests if duplicate writes could alter existing fields.

### 5.2. Common Data Errors

| Indicator | Cause to inspect |
|---|---|
| Parse error on one line | Bad escaping of commas, spaces, equals signs, quotes, or newlines |
| Field type conflict | Same measurement/series already has that field key stored under another type |
| Point dropped for retention | Timestamp older than or outside bucket/RP retention window |
| Point shifted far from current time | Declared precision mismatches timestamp unit |
| Query misses data despite 204 write | Query hits wrong bucket/DB/RP, wrong time range, or wrong tag/field filters |
| Part of batch missing | 422 partial write; only valid points written |

In InfluxDB 1.x, field types can vary across shards, causing queries over long ranges to fail or return inconsistent results. Narrow the time range per shard and inspect field types in each span before concluding data was lost.

## 6. Reproduce Issues in Telegraf

Telegraf can collect properly yet mutate metrics or write to the wrong output. Use step-by-step execution modes to pinpoint boundaries.

### 6.1. Test Input, Processors, and Aggregators

~~~sh
telegraf --config telegraf.conf --test
~~~

`--test` runs inputs, processors, and aggregators once and prints metrics to stdout; it skips outputs and writes nothing to InfluxDB. For service inputs waiting on pushed data, pass `--test-wait` to give plugins time to receive payloads:

~~~sh
telegraf --config telegraf.conf --test --test-wait 10
~~~

If output metrics already look wrong during `--test`, the fault lies in the source, input, processor, or aggregator. Remove processors one by one from a copied config to locate which step alters or drops data. Never edit production configs directly while gathering evidence.

### 6.2. Test Output and Connectivity

Once `--test` produces valid metrics, run the full pipeline once:

~~~sh
telegraf --config telegraf.conf --once
~~~

Unlike `--test`, `--once` also runs outputs and writes to configured destinations. Run only against test data or safe targets if plugins could hit production.

If `--test` shows valid metrics yet InfluxDB receives nothing, add a file output to the reproduction config:

~~~toml
[[outputs.file]]
  files = ["stdout"]
~~~

The file output reveals the exact post-input/processor/aggregator line protocol Telegraf emits. Compare this line protocol against the `repro.lp` file sent directly via `curl`. If file output looks right while the InfluxDB output fails, focus on URL, token, bucket/database, TLS, proxy, and permissions.

### 6.3. Enable Time-Bounded Debugging

Debug logging can be enabled in the agent table:

~~~toml
[agent]
  debug = true
~~~

Or run Telegraf with `--debug`. Collect logs over the reproduction window, then revert to normal log levels. Debug logs may expose endpoints, plugin names, payloads, or sensitive values depending on plugins; review and redact before sharing.

When suspecting abnormal CPU or memory usage in Telegraf, enable `pprof` on loopback:

~~~sh
telegraf --config telegraf.conf --pprof-addr localhost:6060
~~~

Then inspect profiles at `/debug/pprof/`. `pprof` is disabled by default. Never bind profiling endpoints to public interfaces; enable only during diagnosis and close when finished.

## 7. Collect Diagnostics from InfluxDB

### 7.1. Server Logs

On Linux with systemd for InfluxDB 1.x:

~~~sh
sudo journalctl -u influxdb.service --since "2025-12-06 10:00:00" --until "2025-12-06 10:15:00"
~~~

On some SysV systems, logs reside in `/var/log/influxdb/influxd.log`. When run directly, InfluxDB 1.x logs to stderr.

On InfluxDB OSS 2.x, logs go to `influxd` stdout by default. Under systemd, inspect the service journal:

~~~sh
sudo journalctl -u influxdb.service --since "2025-12-06 10:00:00" --until "2025-12-06 10:15:00"
~~~

2.x log levels are `error`, `info`, and `debug`; `info` is default. Only raise to `debug` briefly because verbose logs consume disk space, add noise, and impact performance. When running in containers, fetch logs from the container runtime instead of assuming log files exist inside the container.

InfluxDB 2.x can enable Flux query logging via `flux-log-enabled`:

~~~sh
export INFLUXD_FLUX_LOG_ENABLED=true
~~~

Or pass `--flux-log-enabled` at startup. Query logs can capture verbatim Flux queries, compile/execute times, response sizes, and memory allocations. Enable only when needed; queries can contain resource names or sensitive values, requiring controlled log access.

### 7.2. Health, Readiness, and Metrics in 2.x

~~~sh
curl -i http://localhost:8086/health
curl -i http://localhost:8086/ready
curl -i http://localhost:8086/metrics
~~~

Health and ready distinguish whether the server is running, starting up, or ready for traffic. The metrics endpoint exports internal Prometheus metrics useful for correlating load, resources, and system activity at the error timestamp.

When hardening or `health-auth-mode` is enabled, `/health` and `/ready` responses may hide check details from callers lacking operator privileges. Starting in InfluxDB OSS 2.10, keep this in mind when collecting health evidence.

### 7.3. Runtime Profiling

InfluxDB OSS 2.x exposes `pprof` endpoints to capture CPU, heap, goroutine, block, and mutex profiles. Example capturing the profile bundle:

~~~sh
curl --request GET \
  "http://localhost:8086/debug/pprof/all" \
  --header "Authorization: Bearer INFLUX_TOKEN" \
  --output influxdb-profiles.tar.gz
~~~

Profiles can contain stack traces and internal process details. Store them with restricted access, record start/end timestamps, and never expose debug endpoints on untrusted networks.

For InfluxDB 1.x, logs and query analysis tools usually suffice initially. If deeper profiling is needed, consult documentation for your exact version; never apply 2.x debug endpoints to 1.x servers.

## 8. Reproduce and Analyze Queries

Queries must be reduced to the exact same data, time range, and group keys. Run a raw query with `LIMIT` first, then layer conditions one by one.

### 8.1. When InfluxQL Returns Empty

A frequent cause is misquoting tag or string field values. In InfluxQL:

- Use double quotes for identifiers such as measurements, field keys, and tag keys.
- Use single quotes for string literals in `WHERE`.

Example:

~~~sql
SELECT "temperature"
FROM "sensor"
WHERE "device" = 'sensor-07'
  AND time >= '2025-12-06T00:00:00Z'
  AND time < '2025-12-07T00:00:00Z'
LIMIT 10
~~~

Unquoted or double-quoted tag values can cause queries to return empty without raising a clear syntax error. When a tag key and field key share the same name, use `::tag` or `::field` syntax to disambiguate identifiers in `SELECT`.

### 8.2. Check Measurements, Tags, and Fields

On InfluxDB 1.x, inspect schema with:

~~~sql
SHOW MEASUREMENTS
SHOW TAG KEYS FROM "sensor"
SHOW FIELD KEYS FROM "sensor"
SHOW RETENTION POLICIES ON "debug_repro"
~~~

Ensure measurements, tag keys, field keys, and RPs match actual data. A common bug is querying the default RP while Telegraf writes to a different RP.

### 8.3. Isolate Time Range and GROUP BY

Build queries step by step:

1. One measurement and one field, without `GROUP BY`.
2. Add a narrow time range.
3. Add each tag filter.
4. Add aggregate functions.
5. Add `GROUP BY` tags.
6. Finally add `GROUP BY time()` and `fill()`.

`GROUP BY time()` aligns windows by boundaries and offsets; output timestamps typically reflect window starts rather than the first point's timestamp. Empty intervals return null by default. `fill(previous)`, `fill(linear)`, `fill(none)`, and `fill(number)` alter how gaps display; `fill` never invents values if zero points exist across the entire query range.

To reproduce time-boundary bugs, document timezone, inclusive start, and exclusive/inclusive stop per query language. Never compare two queries using slightly different windows and conclude data vanished.

### 8.4. Measure Query Performance by Version

In InfluxDB 1.x, `EXPLAIN ANALYZE` executes `SELECT` and returns an analysis tree covering planning time, execution time, iterators, cursors, and storage blocks:

~~~sql
EXPLAIN ANALYZE
SELECT MEAN("usage_user")
FROM "cpu"
WHERE time >= '2025-12-06T00:00:00Z'
  AND time < '2025-12-06T01:00:00Z'
~~~

`EXPLAIN ANALYZE` omits JSON/CSV result serialization cost. Therefore it does not measure full end-to-end latency seen by dashboards or clients.

For Flux in InfluxDB OSS 2.x, use the `profiler` package:

~~~flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "debug-repro")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor" and
        r._field == "temperature")
~~~

The query profiler reports compile, queue, plan, and execute times across the whole query; the operator profiler pinpoints expensive steps. Profiler results return as an extra result table. Do not assume 1.x `EXPLAIN ANALYZE` works on every 2.x InfluxQL compatibility endpoint.

## 9. Shrink the MRE by Eliminating One Factor at a Time

When an issue appears only inside a large configuration, apply controlled elimination:

1. Copy the necessary config and data into a reproduction environment.
2. Record failing behavior under the original config.
3. Disable a group of plugins or a processor, and re-run the same input.
4. If the bug persists, keep that group disabled; if it disappears, restore that group and narrow down components inside it.
5. Repeat until only the minimal config that still triggers the bug remains.
6. Apply the same process to payload, query, time range, tags, and batch size.

This is elimination testing. Change only one variable at a time so you know which change made the bug vanish. If you swap token, query, and retention policy together, an improvement fails to prove which factor caused it.

### Example Narrowing Down a Missing Metric Bug

Suppose a dashboard is missing the `temperature` metric:

| Step | Test | Possible conclusion |
|---|---|---|
| 1 | Check source device or API | Confirm the source emits measurements |
| 2 | Run `telegraf --test` | If metric is absent, isolate input or parser |
| 3 | Remove processors one by one | Identify which processor renames fields or drops metrics |
| 4 | Add file output | Inspect final line protocol emitted by Telegraf |
| 5 | Write that file via `curl` | Separate Telegraf output bugs from InfluxDB bugs |
| 6 | Read back point via minimal query | Verify bucket, time range, and schema |
| 7 | Reintroduce trimmed config pieces one by one | Prove which condition causes the bug to reappear |

Results are convincing when identical input triggers the exact error before the fix, the fix eliminates the error, and reverting the causal change brings the error back in testing.

## 10. Identify Root Cause Rather Than Stopping at Symptoms

A root cause must explain why the failure occurred under specific conditions and predict what happens when those conditions change.

Write hypotheses in this form:

**When [condition], [component] performs [behavior], resulting in [symptom]. If [condition or behavior] changes, the error must disappear; if the original condition is restored, the error must reappear.**

Example:

“When Telegraf sends `temperature` as an integer into a series that already stores `temperature` as a float, InfluxDB returns `422 partial write` due to a schema conflict. If the serializer emits float consistently, the line is accepted. If an integer is sent again on the same series, the error returns.”

Separate three layers:

- **Symptom:** dashboard misses a span of data.
- **Immediate cause:** several points rejected by InfluxDB due to a field type conflict.
- **Root cause:** a change in a parser or serializer caused the same field to be emitted under two different types depending on the source.

Editing error messages or raising timeouts can mask symptoms without fixing root causes. Raising timeouts never fixes a field type conflict; infinite retries never turn malformed payloads into valid ones.

### Hypothesis and Evidence Matrix

| Hypothesis | Discriminating test | Confirming evidence |
|---|---|---|
| Wrong token permissions | Send one valid line with a test token holding write permission | 401 disappears with proper token |
| Wrong bucket or database | Write one point to an explicit target and query that same target directly | 404 or empty query explained by mismatched name/ID |
| Wrong precision | Send same payload with known precision and read back timestamp | Timestamp matches once precision is right |
| Field type conflict | Write same series with known field types | 422 appears only when types conflict |
| Processor drops metric | Compare `--test` before/after enabling processor | Metric vanishes at that exact processing stage |
| Query filters wrong tag | Strip filter then re-add with properly quoted value | Results appear only with the right filter |
| Memory-heavy query | Cap time range, add profiler and pushdown filters | Duration or memory allocation drops at expensive stage |
| Server not ready | Correlate `/health` and `/ready` with error timestamps | 503 coincides with unready or unhealthy states |

If collected evidence cannot distinguish between two hypotheses, do not declare root cause yet. Design an additional test where the two hypotheses yield different outcomes.

## 11. Verify the Fix

A fix is valid only when retested under the exact conditions that triggered the bug. Before/after comparisons must share the same payload, version, time range, query, permissions, and environment.

### 11.1. Post-Fix Test Suite

| Test type | Question it must answer |
|---|---|
| Reproduction test | Does the old input still trigger the error? |
| Positive test | Do similar valid cases still succeed? |
| Negative test | Is invalid input still properly rejected with clear errors? |
| Boundary test | Are boundary timestamps, precision, retention, and batch size limits accurate? |
| Regression test | Do other related measurements, tags, fields, and queries stay accurate? |
| Integration test | Do Telegraf, write API, queries, dashboards, and alerts work end to end? |
| Performance test | Are latency, CPU, RAM, and throughput within SLO? |

For query fixes, save expected results for sample timestamps and values. For ingest fixes, check both accepted and rejected line counts. For processor fixes, inspect output line protocol to verify tags/fields and data types did not change unexpectedly.

### 11.2. Repeat Testing and Observation

Re-run the MRE multiple times, both idle and under representative load. Race conditions or buffering bugs may not trigger in a single run. Afterward monitor write error rates, 422 partial writes, queue lag, query latency, and host resources across an agreed observation window.

If a fix eliminates the bug in the MRE yet it persists in production, inspect conditions omitted from the MRE: multiple concurrent writers, high series cardinality, different shards, real retention windows, late-arriving payloads, proxies, TLS, or version mismatches.

### 11.3. Incident Closure Criteria

Close an incident only when:

- The MRE reproduced the failure prior to the fix.
- Concrete evidence proves root cause.
- The fix passes the MRE and related regression tests.
- No recurring errors appear across the observation window.
- Missing or rejected data has been handled per recovery policy.
- Runbooks, configurations, and version notes are updated.

If the pre-fix bug could not be reproduced, explicitly document the evidence limitation. A change correlated with an error vanishing does not automatically prove causation.

## 12. Complete Example: Telegraf Reports Write Success Yet Dashboard Misses Points

### Symptom

Telegraf continues running while the dashboard misses several `temperature` points. Operators notice no obvious errors from the agent.

### Initial Collection

1. Record Telegraf and InfluxDB versions.
2. Record missing UTC time window, measurement, device tag, and span.
3. Save Telegraf logs, output HTTP statuses/bodies if present, and actual dashboard query.
4. Check bucket/database, RP, and retention.
5. Copy Telegraf configuration with tokens and sensitive endpoints stripped.

### Reproduction

Run:

~~~sh
telegraf --config telegraf.conf --test
~~~

The `temperature` metric appears with an integer field type. Use file output to verify the final line protocol. Write that exact line directly into a test bucket and receive 422. The response body reports a `temperature` field type conflict within the same series.

### Identify Root Cause

A processor casts numeric strings from one sensor source into integers, while another source sends the same field as floats. Historical data in the series used floats, causing batches carrying integers to be rejected.

### Fix and Verify

Standardize `temperature` type in the processor/serializer to float. Re-run `--test` and confirm uniform line protocol types. Send a test batch, confirm 204, query back the right points, and run regression tests covering both sensor sources. Finally monitor 422 counts and the dashboard across the observation window.

This case illustrates why you must inspect post-processor metrics, write responses, and read-back data. Seeing the Telegraf service running does not prove every point was written.

## 13. Handoff Evidence Bundle

A reproduction bundle should be small, self-describing, and runnable. Suggested structure:

~~~text
influxdb-issue/
  README.md
  versions.txt
  repro.lp
  repro-query.flux
  repro-query.influxql
  telegraf-minimal.conf
  expected.txt
  actual.txt
  logs/
    influxd-window.log
    telegraf-window.log
  results/
    before-fix.txt
    after-fix.txt
~~~

`README.md` should cover:

- Prerequisites and exact versions.
- Steps to create the minimal bucket/database and retention.
- Step-by-step commands to reproduce.
- Expected results vs actual results.
- How to test the fix and PASS criteria.
- Parts trimmed from the original production config.

Never attach full databases, tokens, config files with passwords, personal data, or unbounded logs. Include only the required lines and time windows. If the bug depends on cardinality or load, document series counts, write rates, and load-generation steps rather than shipping production data.

## 14. Practice Checklist

### Collect Before Fixing

- [ ] Recorded timestamps, timezone, server/client versions, and blast radius.
- [ ] Saved logs, HTTP status/body, request ID, and secret-redacted configs.
- [ ] Confirmed canonical data source and expected results.
- [ ] Built the smallest possible payload or query.
- [ ] Pinpointed the first pipeline step where metrics or query results diverge.
- [ ] Checked health/readiness, permissions, bucket/DBRP, schema, and retention.

### Identify Root Cause

- [ ] Stated a testable hypothesis.
- [ ] Designed a discriminating test.
- [ ] Changed one variable at a time.
- [ ] Reproduced the pre-fix bug under identical conditions.
- [ ] Collected evidence linking immediate cause to symptoms.

### Post-Fix Verification

- [ ] MRE no longer fails.
- [ ] Positive, negative, and boundary tests PASS.
- [ ] Regression tests for related measurements, tags, fields, queries, and dashboards PASS.
- [ ] No increase in write errors, queue lag, or query latency beyond thresholds.
- [ ] Missing data remediated.
- [ ] Evidence bundle and reproduction steps updated.

## References

- [Troubleshoot Telegraf](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/) — validating configs with `--test`, running `--once`, file outputs, debug logs, and pprof.
- [Telegraf commands and flags](https://docs.influxdata.com/telegraf/v1/commands/) — behavior of run modes and debug flags.
- [Troubleshoot issues writing data to InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/) — HTTP status, partial writes, rejected points, schema conflicts, and retention violations.
- [Manage InfluxDB logs](https://docs.influxdata.com/influxdb/v2/admin/logs/) — log locations, log levels, and Flux query logs.
- [InfluxDB configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — `flux-log-enabled`, `hardening-enabled`, and `health-auth-mode`.
- [Health API](https://docs.influxdata.com/influxdb/v2/api/health/) — health checks for InfluxDB OSS 2.x.
- [Ready API](https://docs.influxdata.com/influxdb/v2/api/ready/) — checking instance readiness for requests.
- [InfluxDB OSS metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/) — internal metrics in Prometheus exposition format.
- [Debug API](https://docs.influxdata.com/influxdb/v2/api/debug/) — runtime profiles and pprof.
- [Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/) — pushdowns and Flux query profiler.
- [InfluxQL EXPLAIN ANALYZE](https://docs.influxdata.com/influxdb/v1/query_language/spec/) — measuring planning, execution, iterators, cursors, and blocks in InfluxDB 1.x.
- [Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — `WHERE` syntax, tag/string quoting, `GROUP BY time()`, and `fill()`.
- [InfluxDB 1.x frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — version identification, logs, timestamps, and common query errors.

> InfluxQL and Flux examples in this guide apply to InfluxDB 1.x and OSS 2.x respectively. Endpoints, authentication schemes, plugin options, and profiling tools can change across releases. When creating an MRE, always record exact versions and check documentation for your running branch.
