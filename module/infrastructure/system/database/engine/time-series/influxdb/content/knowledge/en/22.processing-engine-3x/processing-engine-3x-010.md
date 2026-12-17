# Observing Errors, Preventing Write Loops, and Safe Reprocessing

> **Chapter:** Processing Engine (3.x). **Scope:** monitoring trigger and plugin health, identifying errors from logs and metrics, preventing write triggers from triggering loops, designing idempotency for repeated runs, and recovering safely after partial failures, retries, or restarts. Examples use the **telemetry** database, **env_sensor** source table, **env_sensor_alert** derived table, and **site**/**device_id** tags.

A Processing Engine trigger can run the same batch more than once. A plugin may have already written partial results or called an external service before raising an error; a trigger may retry, re-run after a restart, or receive the same event in a cluster. If logic is not designed for repeated execution, the system can write duplicate alerts, fire webhooks multiple times, loop infinitely, or leave raw and derived states inconsistent.

Safe operations require addressing three layers together: **observable state**, **controlled data flow**, and **making repeated runs produce predictable outcomes**. Logs show what the plugin reported; trigger states and metrics show whether work is progressing or stalled; idempotency and replay policies ensure recovery without duplicating side effects.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Query Processing Engine logs by trigger, database, and severity level.
2. Distinguish plugin-emitted logs from runtime-emitted tracebacks.
3. Check whether triggers are enabled, disabled, synchronous, or asynchronous.
4. Monitor pending, retrying, running counts and WAL/scheduler watermarks on supported releases.
5. Identify loops when a plugin writes into the table watched by its trigger.
6. Design unidirectional trigger flows with clear boundaries among raw, derived, audit, and outbox tables.
7. Generate stable event keys and design outputs tolerant of re-execution.
8. Understand partial side-effect risks when plugins both write data and make HTTP calls in one run.
9. Choose `log`, `retry`, or `disable` based on error type and blast radius.
10. Distinguish between retries, replays, backfills, and client request retries.
11. Test plugins with controlled inputs before enabling production triggers.
12. Recover WAL/scheduled triggers after restarts in Enterprise clusters and recognize WAL retention limits.
13. Verify results after replay using counts, event keys, output tables, and logs.

## 2. Lifecycle of an Invocation and Failure Points

The Processing Engine calls plugins according to triggers. For write triggers, data is batched from the WAL; scheduled triggers receive the scheduled timestamp; request triggers receive HTTP requests. Plugins can query, write points, update cache, log, or call external services.

An invocation can follow this path:

```mermaid
flowchart TD
    A["Trigger fires"] --> B["Runtime calls entry point"]
    B --> C["Plugin reads batch / args / request"]
    C --> D["Query or validate data"]
    D --> E["Produce derived results"]
    E --> F["Write to InfluxDB / call external service"]
    F --> G["Complete"]
    F --> H["Error after partial side effects"]
    H --> I["log / retry / disable"]
    I --> J["Re-run or await operator intervention"]
    J --> B
```

Failures do not occur only at the start of a function. For instance, a plugin might successfully send an alert to a webhook and then fail when writing results to InfluxDB. The runtime sees the invocation fail and may retry the whole plugin. Re-running sends the webhook again unless an idempotency key is present.

Another failure mode is writing back to the source table. The new write generates another WAL event for that table, firing the trigger again and causing the plugin to write once more. Without a stopping condition, invocations escalate in a chain.

Accordingly, you cannot check only “does the plugin run.” You must verify post-failure state and side effects that occurred before the failure.

## 3. Three Trigger Error-Handling Policies

InfluxDB 3 supports three `error_behavior` values:

| Value | Behavior | When appropriate |
|---|---|---|
| **log** | Log the error and keep the trigger active | Errors do not corrupt data and subsequent batches should keep processing |
| **retry** | Retry the failed run per retry policy | Transient errors where operations are already idempotent |
| **disable** | Automatically disable the trigger on error | Critical pipelines that must stop to avoid producing further bad side effects |

### 3.1 `log`: Continue After Recording Errors

`log` is the default. The runtime writes errors to server output and `system.processing_engine_logs`; the trigger continues accepting subsequent invocations.

This mode is helpful when an isolated batch has invalid data that should not halt the whole pipeline. However, if the failure stems from a bad schema, missing write permissions, or a recurring plugin bug, the trigger keeps failing on later batches. Set alerts on error counts and trends, not solely on whether the trigger remains enabled.

### 3.2 `retry`: Handling Transient Errors

The current API reference describes retries with **exponential backoff** up to 5 attempts before recording failure. Errors classified as permanent are not retried. Enterprise exposes `--trigger-retry-max-attempts` defaulting to 5.

Some older guides describe retrying “immediately after an error.” When deploying, defer to the API reference and release notes for your exact InfluxDB version; never build SLAs around an assumed fixed retry delay.

Specifically in InfluxDB 3 Core 3.11, async trigger retry behavior changed from infinite retries to a maximum of 5 attempts before dropping the invocation. When upgrading from older builds, review release notes and design replay/backfill for invocations that may exhaust retries.

`retry` fits transient failures such as a target service being briefly unavailable. It does not automatically make side-effecting plugins safe. If a webhook received a request whose response was lost, retrying can still transmit a second request.

### 3.3 `disable`: Halting Triggers After Errors

`disable` causes the trigger to turn itself off when an invocation fails. The runtime records the disablement in logs; administrators must fix the root cause before re-enabling the trigger.

Use this mode when continuing could corrupt data, emit false alerts, or duplicate side effects. After fixing the plugin, do not re-enable immediately without determining which batches were partially processed and how to replay them.

Starting in InfluxDB 3 Core 3.11, disabled state caused by errors persists across restarts. On older releases, persistence behavior may differ; check version release notes before relying on `disable` as the sole safeguard.

### 3.4 Choosing Policy by Error Type

| Error | Suggested policy | Reason |
|---|---|---|
| A row lacks an optional field | `log` after the plugin skips the row cleanly | No need to retry the entire batch |
| Webhook service times out | `retry` if receiver supports idempotency keys | Error may be transient |
| Expired token or missing permissions | `disable` or `log` with operational alert | Retrying cannot fix credentials |
| Output table not created in explicit schema | `disable` in production until schema is fixed | Deterministic repeating configuration error |
| Plugin writes to wrong table or creates loop | `disable` immediately to stop further writes | Trigger flow must be fixed before resuming |
| Data error isolatable per row | Catch at row level, log row key, and continue batch | Avoid losing the entire batch due to one row |

Never catch every exception only to log and return normally. If an error leaves outputs incomplete, allow the exception to propagate to the runtime so `retry`/`disable` policies engage. Catch only errors the plugin genuinely knows how to handle, such as routing an invalid row to a rejection table.

## 4. Observing Processing Engine Logs

### 4.1 Where Are Logs Stored?

`system.processing_engine_logs` stores messages from plugins and triggers. Core documentation describes logs in two places:

- The database bound to the trigger: used to debug a specific trigger.
- The `_internal` database: aggregates logs from triggers across databases.

Commonly used columns:

| Column | Meaning |
|---|---|
| `event_time` | Timestamp when the log was recorded |
| `trigger_name` | Trigger that generated the log |
| `log_level` | `INFO`, `WARN`, or `ERROR` |
| `log_text` | Message contents |

### 4.2 Querying Logs for a Specific Trigger

Example for a trigger named `sensor_alert` in database `telemetry`:

```sql
SELECT
  event_time,
  trigger_name,
  log_level,
  log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'sensor_alert'
ORDER BY event_time DESC
LIMIT 100;
```

Filter specifically for errors:

```sql
SELECT
  event_time,
  log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'sensor_alert'
  AND log_level = 'ERROR'
ORDER BY event_time DESC
LIMIT 100;
```

To inspect all triggers, query the table in `_internal`:

```sql
SELECT
  event_time,
  trigger_name,
  log_level,
  log_text
FROM system.processing_engine_logs
ORDER BY event_time DESC
LIMIT 200;
```

The log table may update with some delay relative to plugin execution. On Enterprise process nodes, documentation notes some log rows can appear up to roughly 50 seconds late. Do not conclude a trigger failed to log merely because querying immediately after an invocation shows no rows yet.

### 4.3 Plugin Logs vs. Runtime Tracebacks

Plugins explicitly emit messages via:

```python
influxdb3_local.info("Batch accepted", batch_id)
influxdb3_local.warn("Temperature above threshold", device_id)
influxdb3_local.error("Output validation failed", event_key)
```

These calls add business context: which batch, which device, which event key, which step. Avoid logging entire payloads or tokens.

Full Python tracebacks may appear only in the process node server log rather than in `system.processing_engine_logs`. When a plugin errors without a traceback in the log table, look for `trigger execution failed` in stdout/server logs of the node that executed the trigger. In Enterprise, the `node_id` column can help identify the executing node; check the actual schema before referencing that column in queries.

### 4.4 Logs Must Contain Enough Detail for Replay

A useful log should answer:

- Which trigger and database?
- Which batch or event was being processed?
- Which source table and time range?
- How many rows were read, skipped, written successfully, or failed?
- Did the error occur during query, transform, write, or an external call?
- Did any side effects finish before the error?
- Which event key or run ID is used for reconciliation?

Structured log example:

```python
influxdb3_local.info(
    "processing_complete",
    "run_id", run_id,
    "source_table", "env_sensor",
    "rows_seen", rows_seen,
    "rows_written", rows_written,
    "rows_skipped", rows_skipped,
)
```

Never log a generic message like “done” for every run. When partial failures occur, logs with run IDs and counts pinpoint the exact scope requiring reprocessing.

## 5. Inspecting Trigger Status and Queue Health

### 5.1 Listing Triggers

In an Enterprise cluster, inspect `system.processing_engine_triggers` from a query node:

```bash
influxdb3 show system \
  --host http://query-node:8181 \
  --token "$ADMIN_TOKEN" \
  --database telemetry \
  table processing_engine_triggers
```

This table helps inspect triggers, disabled states, and stored settings. In some versions, the table does not expose every trigger-creation attribute; for example, `run_async` may need to be cross-checked against initial deployment configurations.

### 5.2 Disabling and Enabling Deliberately

When a loop or data-corrupting bug is spotted, halt the trigger before deep investigation:

```bash
influxdb3 disable trigger \
  --database telemetry \
  --token "$ADMIN_TOKEN" \
  sensor_alert
```

After fixing code, schema, or permissions:

```bash
influxdb3 enable trigger \
  --database telemetry \
  --token "$ADMIN_TOKEN" \
  sensor_alert
```

Triggers can be managed via the corresponding HTTP APIs. In Enterprise clusters, trigger changes can take a few seconds for process nodes to apply. If a process node is offline, disable/delete states still persist when the node starts back up per current docs.

### 5.3 Monitoring Processing Engine Metrics

Recent releases expose metric families for:

- Pending, running, retrying, or auto-disabling invocation counts.
- WAL watermarks showing how far each process node has processed.
- Scheduler timer watermarks.
- Saved restart-state checkpoint counts.

Metric names use prefixes `influxdb3_processing_engine_scheduler_`, `influxdb3_processing_engine_wal_`, and `influxdb3_processing_engine_timer_`. Exact suffixes vary by release; inspect the server's `/metrics` endpoint instead of guessing metric names.

One key metric documented for detecting WAL triggers stalled after a long outage is `influxdb3_processing_engine_wal_processed_watermark`. If this value stops advancing while ingestion keeps writing data, check process nodes, WAL availability, and trigger ownership.

### 5.4 Distinguishing Plugin Bugs from Infrastructure Failures

| Symptom | Likely source | Where to check |
|---|---|---|
| Repeated ERROR on the same row key | Data or plugin logic | `system.processing_engine_logs`, tracebacks |
| Pending growing, running steady | Slow trigger or clogged queue | `/metrics`, process node logs |
| Retries climbing continuously | Downstream dependency failing or write failures | Plugin logs, network, ingest/query nodes |
| WAL watermark stalled | Process node falling behind or missing WAL files | `/metrics`, object storage, ingest nodes |
| Trigger disabled | `error_behavior=disable` triggered | `system.processing_engine_triggers`, server logs |
| Log table empty despite errors | Traceback only in process node log or log not yet persisted | stdout/server logs |
| `write()` reports no error in plugin yet output missing | Queued write failed after plugin returned | Executing node's server logs, log table if persisted |

## 6. Preventing Write Loops

### 6.1 How Loops Happen

A write trigger watches the `env_sensor` table. When the plugin receives a batch, it writes results back into `env_sensor`. The new write creates another WAL event for `env_sensor`, triggering the plugin again. If the plugin keeps writing, the loop never terminates on its own.

```mermaid
flowchart TD
    A["Write to env_sensor"] --> B["Trigger table:env_sensor"]
    B --> C["Plugin processes"]
    C --> D["Plugin writes back to env_sensor"]
    D --> A
```

Loops can also span multiple triggers:

```mermaid
flowchart LR
    A["env_sensor"] --> B["Trigger A"]
    B --> C["sensor_enriched"]
    C --> D["Trigger B"]
    D --> E["env_sensor"]
```

An indirect loop is harder to spot because each individual plugin looks valid in isolation. Inspect the entire dependency graph between trigger sources and output tables.

### 6.2 Separating Source Tables and Output Tables

The simplest design:

- `env_sensor`: raw data written by Telegraf.
- `env_sensor_alert`: alert events created by plugins.
- `env_sensor_5m`: aggregated data.
- `processing_audit`: operational status or results if persistence is needed.

Create a specific trigger on the source:

```bash
influxdb3 create trigger \
  --database telemetry \
  --path sensor_alert.py \
  --trigger-spec "table:env_sensor" \
  --token "$ADMIN_TOKEN" \
  sensor_alert
```

The plugin writes only to `env_sensor_alert`. Because the trigger listens only to `env_sensor`, outputs do not re-trigger it.

### 6.3 Caution with `all_tables`

`all_tables` receives write events from every table in the database. When using this trigger, the plugin must explicitly filter an allowed list of source tables and ignore output tables, audit tables, rejection tables, and state tables.

Example:

```python
SOURCE_TABLES = {"env_sensor", "host_metrics"}

def process_writes(influxdb3_local, table_batches, args=None):
    for table_batch in table_batches:
        table_name = table_batch["table_name"]

        if table_name not in SOURCE_TABLES:
            continue

        # Only process approved source tables.
```

An allowlist is safer than merely excluding one known output table, because when new plugins or tables are added later, the plugin will not accidentally process out-of-scope data.

### 6.4 Unidirectional Trigger Topology

For multi-step pipelines, design a directed acyclic flow:

```mermaid
flowchart LR
    A["raw sensor"] --> B["normalize trigger"]
    B --> C["sensor_normalized"]
    C --> D["alert / rollup trigger"]
    D --> E["sensor_alert"]
    D --> F["sensor_5m"]
    E --> G["notification worker"]
```

Do not create reverse triggers from `sensor_alert` or `sensor_5m` back to `raw sensor`. If raw data must be corrected based on outputs, use a separate bounded remediation process with clear termination conditions rather than wiring a direct cycle.

### 6.5 Signs of a Loop

- Trigger invocation counts rise faster than source batch counts.
- Logs show the same trigger repeatedly processing its own output table.
- A derived table receives continuous new WAL writes even with no new Telegraf inputs.
- Point counts or storage size spike abnormally.
- CPU, write throughput, and pending queues climb together.

When a loop is suspected, disable the affected triggers first. Then inspect source/output tables and the trigger graph; do not wait for the plugin to exit the loop on its own.

## 7. Idempotency: Making Repeated Runs Safe

### 7.1 What Is Idempotency?

An idempotent operation can execute multiple times with the same input while leaving the final state identical to a single execution. For plugins, the goal is that a retried or replayed batch produces no duplicate alerts, derived records, or unwanted side effects.

Never assume the Processing Engine guarantees exactly-once execution for every trigger. WAL/scheduled invocations can re-run after restarts; retries can re-invoke the entire function after errors; async execution and multiple process nodes can introduce concurrency if configured.

### 7.2 Generating Stable Event Keys

Prefer a unique `event_id` provided by the source. If the source lacks an event ID, construct a key from the point's stable identity:

```text
database
+ source_table
+ canonical tag set
+ event timestamp in nanoseconds
+ source event type (if relevant)
```

Canonicalize tag ordering before building the key. Never use the current wall-clock timestamp, random numbers, or Python's `hash()` as an idempotency key because these vary across runs or processes.

Example generating SHA-256 from a canonical string:

```python
import hashlib

def make_event_key(source_table, event_time_ns, site, device_id):
    canonical = "|".join([
        source_table,
        str(event_time_ns),
        str(site or ""),
        str(device_id or ""),
    ])
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
```

If two valid events can share the same timestamp and tags, include a source `event_id` or a stable distinguishing attribute. Do not blindly assume timestamp + tags is unique across all domains.

### 7.3 Writing Derived Points with Stable Identity

For derived data, use the exact same table, tag set, timestamp, and field values for the same event on every run. Never use `now()` as the output timestamp if retries must converge to the same point.

Example:

```python
def write_alert(influxdb3_local, row, event_key):
    line = LineBuilder("env_sensor_alert")
    line.tag("site", str(row["site"]))
    line.tag("device_id", str(row["device_id"]))
    line.time_ns(int(row["time"]))
    line.float64_field("temperature_c", float(row["temperature_c"]))
    line.string_field("event_key", event_key)

    # Synchronous so the plugin receives write errors inline during this call.
    influxdb3_local.write_sync(line, no_sync=True)
```

Using identical point identity and identical field values ensures repeated runs yield the same logical outcome. However, InfluxDB is not a database with unique constraints to lock an event key across concurrent invocations. Do not rely on field-overwrite conflict resolution to arbitrate two workers modifying the same point concurrently.

### 7.4 Idempotency for External Services

If a plugin sends webhooks, emails, creates tickets, or calls payment APIs, send the same event key in the idempotency header supported by the target service:

```http
Idempotency-Key: <stable-event-key>
```

The receiving service must persist the key and reject or return the cached outcome when receiving the same key again. Merely adding an event key to a payload that the receiver ignores does not provide idempotency.

### 7.5 Do Not Use Cache as a Durable Ledger

`influxdb3_local.cache` suits temporary state across runs within the same runtime, yet cache is lost on server restart. Do not rely solely on the cache as proof that an event was sent or processed.

If a durable ledger is required:

- Store event keys, status, and processing timestamps in a durable system.
- If uniqueness/atomic claims across concurrent workers are required, use a data store with unique constraints or transactions.
- Use InfluxDB for event history and telemetry; do not assume a query-then-write in InfluxDB is an atomic compare-and-set operation.

## 8. Partial Side Effects and Operation Ordering

### 8.1 Why Can Retries Cause Duplicates?

Suppose a plugin executes:

1. Sends webhook successfully.
2. Writes alert to InfluxDB.
3. Write fails due to a connection error.
4. Function raises an exception.

The runtime observes the invocation failed. On retry, step 1 may execute again and send the webhook a second time. Conversely, if the database write succeeded and then the webhook failed, the re-run may write the point again and retry the webhook.

There is no atomic distributed transaction spanning InfluxDB and external HTTP services. Thus, call ordering alone cannot prevent partial failure.

### 8.2 Queued Writes vs. Synchronous Writes

`influxdb3_local.write()` and `write_to_db()` queue rows until the plugin returns. If a queued write fails afterward, the plugin cannot catch that error inside the same function; server logs may record the failure and queued rows are discarded.

`write_sync()` and `write_sync_to_db()` execute synchronously and raise errors inside the plugin when a write fails. For logic that needs write results verified before proceeding, use synchronous writes and handle errors explicitly.

Synchronous writes do not create cross-system transactions. They simply inform the plugin immediately whether the write failed; if a webhook already succeeded earlier, the plugin still needs idempotency to handle retries safely.

### 8.3 Outbox Pattern for Critical Notifications

When notifications must be delivered reliably, separate event creation from delivery:

1. The plugin processes the raw batch and writes an event to an outbox table with a stable event key.
2. A notification worker reads the outbox per status/retry policy.
3. The worker calls the external service with an idempotency key.
4. The worker records the send outcome or delivery state in a durable ledger.
5. If the worker restarts, it resumes incomplete events; the receiver deduplicates requests via the idempotency key.

An outbox table in InfluxDB helps record event history and observable status, but does not natively offer atomic claims/unique constraints. If you must guarantee two workers never claim the same event, use a queue or transactional store with proper claim semantics.

## 9. Synchronous, Asynchronous, and Concurrency

### 9.1 Synchronous Triggers

By default, invocations of the same trigger execute sequentially: the next waits for the prior one to finish. This simplifies ordering and shared state, though a slow invocation can grow the queue.

### 9.2 Asynchronous Triggers

When `run_async` is enabled, multiple invocations can execute concurrently up to the server's concurrency limit. In Core, current API docs specify a default concurrency limit of 8; settings and defaults may change by release.

Async works well when invocations are independent with clear partition keys. Avoid enabling async if invocations mutate the same aggregate, cache key, or global state without synchronization.

### 9.3 Common Race Conditions

- Two invocations both read “event unprocessed” and both fire the webhook.
- Two batches update the same rollup window, where one batch holds older data.
- One invocation records a `complete` status while another invocation is still retrying.
- Two process nodes execute the same schedule/WAL trigger due to overly broad node ownership.

Solutions: partition by tags/time windows, avoid shared mutable state, use idempotency keys, and raise concurrency only after verifying concurrency safety.

## 10. Retry, Replay, and Backfill Are Not the Same

| Concept | Meaning | Scope |
|---|---|---|
| Retry | Runtime re-invokes a failed invocation | One run and its corresponding input |
| Replay | Re-running a previously processed or missed event/batch | Selected event/batch |
| Backfill | Recomputing a historical span from source data | Time range or partition |
| Request retry | Client resends an HTTP request when no success response arrived | Request trigger and idempotency key |

Retry is automatic behavior controlled by `error_behavior`. Replay/backfill is a controlled operational workflow; there is no universal command that automatically replays every historical WAL event in all editions.

### 10.1 Choosing Replay Scope

Before replaying, determine:

- Trigger and plugin version.
- Database and source table.
- Event key or run ID.
- Half-open time range `[start, end)`.
- Tag dimensions/partitions.
- Whether outputs were partially written.
- Whether external side effects already occurred.

Never replay an entire database because one small batch failed. Start from the affected batch or time window, then verify counts and outputs.

### 10.2 Replaying Write Triggers

Write triggers fire on WAL events and do not automatically re-run just because you query an old raw table. To reprocess historical data, build a scheduled/request backfill path accepting explicit start/end bounds, query the raw table, and invoke the same transform function with a stable event key.

Do not re-ingest raw points into the source table just to force triggers to fire again unless the plugin is already idempotent; doing so creates extra WAL events and repeats side effects.

### 10.3 Replaying Scheduled Triggers

For scheduled jobs, use explicit time windows rather than only `now() - interval` if exact replays are needed. Include `run_id`, `window_start`, and `window_end` in logs; rerunning the same window must produce the same output identity.

### 10.4 Replaying HTTP Request Triggers

HTTP requests do not automatically replay after restarts. If a client receives 503, a timeout, or a dropped connection, the client may resend the request; therefore, payloads should carry a stable request ID/idempotency key. If the request queue is full, the endpoint returns 503; throttle send rates and monitor pending invocations instead of retrying aggressively.

## 11. Restarts and WAL Replay in Enterprise Clusters

### 11.1 Persisted Restart State

On Enterprise process nodes, the scheduler persists restart state to object storage keyed by cluster ID and node ID. Per current docs, state is snapshotted roughly every second by default and on shutdown.

After restart:

- WAL triggers resume reading from the saved position if required WAL files remain.
- Scheduled triggers re-run ticks that became due while the node was offline.
- Request triggers do not replay old requests; clients must retry.
- Pending retries are preserved.

Because WAL/scheduled runs can repeat after restart, plugins must be safe under repeated execution.

### 11.2 WAL Retention Can Prevent Catch-Up

If a process node is offline too long or the WAL queue processes too slowly, ingest nodes can delete WAL files before the process node reads them. Triggers may report `WAL object is no longer available`. An outage longer than WAL retention can leave WAL triggers unable to process missed writes after restart.

Monitor the `influxdb3_processing_engine_wal_processed_watermark` metric at `/metrics`. If ingestion continues while the watermark fails to advance, check WAL availability and process nodes; current documentation notes restarting the process node again as a workaround for this known issue.

### 11.3 New Process Nodes Do Not Read Prior History

When adding a new process node in Enterprise, the node starts reading the WAL from the current position; it does not retroactively run WAL events that occurred before the node was added. If full history must be processed, plan a separate backfill before considering the migration complete.

### 11.4 Queues and Limits

Enterprise process nodes cap pending runs at 60 per trigger. When a request trigger queue fills, `/api/v3/engine/<path>` returns 503 indicating the queue is full. `--trigger-retry-max-attempts` defaults to 5 attempts for triggers using `retry`.

Do not raise retries or concurrency to hide a backlog. First reduce per-invocation work, scale processing capacity properly, and verify the plugin is not looping.

## 12. Safe Incident-Response Procedure

When a trigger begins failing or generating abnormal outputs, follow this order:

1. **Isolate:** identify the database, trigger, process node, plugin path, and time of failure.
2. **Stop further damage:** disable the trigger if there is a loop, wrong output, or dangerous side effect.
3. **Collect evidence:** query logs, trigger states, server logs, metrics, and raw/output samples.
4. **Pinpoint failure step:** query, transform, write, external request, or runtime/cluster.
5. **Assess partial side effects:** inspect webhooks/tickets/outbox/output tables before retrying.
6. **Fix root cause:** code, schema, tokens, dependencies, node routing, or network.
7. **Test in isolation:** run plugin tests with representative inputs in a test database or safe environment.
8. **Scope replay:** narrowest identifiable batch/event/window.
9. **Replay idempotently:** use stable event keys and output identities.
10. **Re-enable:** only after verifying the plugin and trigger configuration.
11. **Monitor recovery:** logs, retry queues, watermarks, output counts, and downstream systems.
12. **Post-incident record:** root cause, data scope, remediated side effects, and run IDs.

### 12.1 Do Not Immediately Delete Triggers on Failure

Disabling preserves configuration for investigation and re-enabling after fixes. Deleting a trigger can discard configuration attached to the plugin and hinder before/after comparisons. Delete only when intentionally replacing a trigger or moving node ownership per Enterprise procedures.

### 12.2 Do Not Delete Restart State to “Clear the Queue”

Enterprise restart state stores WAL positions, pending retries, and scheduler state. Deleting the restart-state object can lose queues/retries and WAL positions. If state is corrupted, follow version-specific recovery instructions; back up the object before deleting and understand which data must be backfilled.

## 13. Pre-Production Testing Before Enabling Triggers

### 13.1 Testing WAL Plugins

The Processing Engine API provides `POST /api/v3/plugin_test/wal`. Requests accept:

- `database`: test database.
- `filename`: plugin path.
- `input_lp`: Line Protocol input.
- `input_arguments`: simulated arguments if needed.
- `cache_name`: optional test cache.

Condensed request example:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/plugin_test/wal" \
  --header "Authorization: Bearer $ADMIN_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "database": "telemetry_test",
    "filename": "sensor_alert.py",
    "input_arguments": {"threshold_c": "35"},
    "input_lp": "env_sensor,site=hcm,device_id=s-01 temperature_c=38.2 1796647200000000000"
  }'
```

Test in an isolated database when plugins query/write or call external systems; plugin tests do not replace testing external side effects.

### 13.2 Testing Scheduled Plugins

`POST /api/v3/plugin_test/schedule` lets you pass database, filename, arguments, and schedule. Use a test data span with clear expected outputs, then compare results.

### 13.3 Required Test Cases

- Normal input yields strictly one output.
- Duplicate input twice does not double the logical result.
- A row missing a field does not crash the whole batch when policy permits skipping.
- Write failures are detected and logged with sufficient context.
- Webhook timeout followed by retry does not send two notifications.
- Plugin outputs do not re-trigger the source trigger.
- Two concurrent invocations do not corrupt state.
- Restart mid-processing does not drop or duplicate unintended side effects.
- Large batches do not cause the pending queue to grow continuously.

### 13.4 Enabling Triggers After Testing

You can create a trigger in a disabled state using `--disabled`, then enable it after verifying the plugin and configuration. In production, separate uploading plugins, testing, creating disabled triggers, verifying, and enabling so a new plugin does not start executing unobserved.

## 14. Comprehensive Example: Alert Pipeline with Idempotency

**Context:** Telegraf writes `env_sensor`; the `sensor_alert` trigger processes batches; outputs go to `env_sensor_alert`; a notification system reads events and sends webhooks.

### 14.1 Data Flow

```mermaid
flowchart LR
    A["Telegraf"] --> B["env_sensor"]
    B --> C["table:env_sensor trigger"]
    C --> D["Validate + event key"]
    D --> E["env_sensor_alert / outbox"]
    E --> F["Notification worker"]
    F --> G["Webhook receiver"]
    G --> H["Idempotency store"]
    F --> I["Delivery status"]
```

The trigger watches only `env_sensor`; the `env_sensor_alert` table is excluded from trigger sources. The plugin generates a stable event key from an event ID or timestamp/tag identity.

### 14.2 Illustrative Plugin

The example below writes derived events with the source timestamp. For production, add schema setup, run-ID logging, and an idempotent receiver for webhook delivery.

```python
import hashlib

def event_key(row):
    source_event_id = row.get("event_id")
    if source_event_id:
        raw = "env_sensor|" + str(source_event_id)
    else:
        raw = "|".join([
            "env_sensor",
            str(row.get("time")),
            str(row.get("site") or ""),
            str(row.get("device_id") or ""),
        ])

    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def process_writes(influxdb3_local, table_batches, args=None):
    args = args or {}
    threshold = float(args.get("threshold_c", "35"))

    for batch in table_batches:
        if batch["table_name"] != "env_sensor":
            continue

        for row in batch["rows"]:
            value = row.get("temperature_c")
            if value is None or float(value) < threshold:
                continue

            key = event_key(row)
            site = row.get("site")
            device_id = row.get("device_id")
            event_time = row.get("time")
            if site is None or device_id is None or event_time is None:
                influxdb3_local.warn(
                    "alert_row_missing_identity",
                    "event_key", key,
                )
                continue

            line = LineBuilder("env_sensor_alert")

            line.tag("site", str(site))
            line.tag("device_id", str(device_id))
            line.time_ns(int(event_time))
            line.float64_field("temperature_c", float(value))
            line.float64_field("threshold_c", threshold)
            line.string_field("event_key", key)

            try:
                influxdb3_local.write_sync(line, no_sync=True)
            except Exception as exc:
                influxdb3_local.error(
                    "alert_write_failed",
                    "event_key", key,
                    "error", str(exc),
                )
                raise

            influxdb3_local.info(
                "alert_event_written",
                "event_key", key,
                "device_id", device_id,
            )
```

If the same row is reprocessed, the plugin generates the same event key, timestamp, and values. This property ensures repeated outputs converge; it does not create a unique constraint or concurrency lock in InfluxDB. When sending webhooks, use `event_key` as the idempotency key at the receiver or let a notification worker read the outbox and manage delivery state.

### 14.3 Trigger Configuration

```bash
influxdb3 create trigger \
  --database telemetry \
  --path sensor_alert.py \
  --trigger-spec "table:env_sensor" \
  --trigger-arguments "threshold_c=35" \
  --error-behavior retry \
  --token "$ADMIN_TOKEN" \
  sensor_alert
```

Choose `retry` only when both the write path and all side effects are replay-safe. Without idempotency for webhooks or tickets, use `disable` to halt on error until the workflow is made safe.

## 15. Common Error Diagnostics

| Symptom | Possible cause | Investigation step |
|---|---|---|
| Trigger fails repeatedly yet stays enabled | `error_behavior=log` | Query ERROR logs and assess whether to disable |
| Trigger auto-disables | `error_behavior=disable` | Search for `trigger execution failed; disabling`, fix, then re-enable |
| Webhook receives duplicates | Retry/restart after HTTP call succeeded | Use idempotency keys and inspect receiver ledger |
| Derived table grows continuously | Trigger watches its own output table or triggers form a cycle | Disable trigger, inspect source/output graph |
| Plugin log claims write succeeded yet output missing | Queued write failed after plugin returned | Check server logs; consider `write_sync()` |
| No traceback in log table | Traceback lives in process node log | Search for `trigger execution failed` in stdout/server logs |
| `system.processing_engine_logs` appears delayed | Async log persistence or slow internode writes | Wait, check node logs and `node_id` if present |
| Trigger fails to run after replacing process node | Trigger still pinned to old node ID | Check `--node-spec`; delete/recreate per guide |
| WAL trigger falls behind after outage | WAL files deleted by ingest nodes | Check WAL watermark and `WAL object no longer available` messages |
| Request trigger returns 503 | Request queue full or server shutting down | Throttle request rate, retry with idempotency key |
| Retries fail to resolve errors | Permanent error such as schema, permissions, or code bug | Fix root cause instead of raising retry counts |
| Async produces out-of-order results | Concurrent invocations updating same state/window | Partition, serialize, or use storage with atomic coordination |
| Cache “forgets” events after restart | Cache resides only in memory | Use a durable ledger or outbox |
| Replay doubles dashboard figures | Output timestamp or event key changes per run | Use deterministic identity and inspect output before replay |

## 16. Self-Check Exercises

### Exercise A — Detecting Loops

A `table:env_sensor` trigger writes results back into `env_sensor`. Why can it loop indefinitely?

**Answer:** Output writes generate new WAL events on the table watched by the trigger, invoking the plugin again. Separate the output table or filter source tables explicitly.

### Exercise B — Choosing Error Behavior

A plugin calls a webhook that can time out, and the receiver supports idempotency keys. Which policy is better suited?

**Answer:** `retry` can be used because the receiver deduplicates requests via the idempotency key. Still log event keys and verify delivery status.

### Exercise C — Partial Writes

A plugin calls `write()` and returns; the queued write fails after the function completes. Can the plugin catch that exception?

**Answer:** No. `write()` queues data until the plugin returns; queued write errors are not thrown back for the plugin to catch. Use `write_sync()` when write errors must be handled inside the function.

### Exercise D — Disabled Triggers

A trigger auto-disabled after an error. Is re-enabling it immediately safe?

**Answer:** Not necessarily. Fix the root cause first, inspect side effects that already occurred, and determine which batches need replay; enable only after passing tests.

### Exercise E — Enterprise Restarts

After a restart, do WAL triggers always replay all historical data?

**Answer:** No. The process node resumes from its saved WAL position if the WAL files still exist. If files were deleted during a long outage, check watermarks and plan a separate backfill.

### Exercise F — Exactly-Once

Does writing the same event key into a field in InfluxDB guarantee two workers never send the webhook simultaneously?

**Answer:** No. Fields in InfluxDB do not enforce unique constraints or atomic claims. The receiver or a ledger with uniqueness/transactions must guard external side effects.

### Exercise G — Replays

A failed batch was written cleanly to raw storage, but the trigger exhausted retries. Does querying the raw table cause the write trigger to run again?

**Answer:** No. Queries do not generate new WAL write events. Use a replay/backfill plugin with explicit time range/event keys or an idempotently designed re-ingest process.

## 17. Operations and Recovery Checklist

- [ ] Every trigger has its name, database, source table, and output table documented.
- [ ] No cycles exist in the source/output graph across triggers.
- [ ] Specific triggers use `table:<SOURCE>` where possible; `all_tables` uses an allowlist.
- [ ] Logs include trigger name, run ID, event key, source range, and row counts.
- [ ] Team knows where to inspect `system.processing_engine_logs` and server/process node logs.
- [ ] Alerts exist for rising ERRORs, disabled triggers, or growing pending/retrying backlogs.
- [ ] WAL watermark and scheduler watermark are monitored on supported releases.
- [ ] `log`, `retry`, or `disable` chosen based on severity and error type.
- [ ] `retry` enabled only when side effects are replay-safe.
- [ ] Stable event keys derived from source IDs or canonical identities.
- [ ] Output points use deterministic timestamps/tags/fields.
- [ ] External receivers use idempotency keys or an appropriate outbox/ledger.
- [ ] Never rely on cache as a durable checkpoint.
- [ ] Use `write_sync()` when write errors must be caught inside plugins.
- [ ] Async enabled only when logic is concurrency-safe and ordering is non-critical.
- [ ] Plugins tested with representative inputs in a safe database.
- [ ] Replays specify source ranges, event keys, run IDs, and verify partial side effects.
- [ ] Enterprise process nodes have restart, WAL retention, and watermark monitoring plans.
- [ ] Verified raw, derived, outbox, and downstream systems after recovery.

## 18. Conclusion

Observing errors goes beyond reading a single `ERROR` line. Combine plugin logs, process node tracebacks, trigger states, retry backlogs, and WAL/scheduler watermarks to identify where a plugin failed and whether queues are backed up. `log`, `retry`, and `disable` serve distinct policies; `retry` fits only when repeated runs do not duplicate side effects.

Prevent loops by separating source and output tables, using explicit trigger scopes, and maintaining a unidirectional processing graph. Make replays safe using stable event keys, deterministic timestamps/outputs, idempotent receivers, and narrow backfill scopes. Above all, never assume an InfluxDB write and an HTTP call form a single transaction, never use cache as a durable ledger, and never treat WAL replay as a guarantee that old data remains available after long outages. Only when plugins can re-run without producing bad results can the system retry, restart, and recover in a controlled manner.

### Official Documentation

- [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/).
- [InfluxDB 3 Core — Processing engine API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/).
- [InfluxDB 3 Core — Query system data and trigger logs](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/).
- [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/).
- [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/).
- [InfluxDB 3 Enterprise — Create trigger and node ownership](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/create/trigger/).
- [InfluxDB 3 Enterprise — Processing engine reference](https://docs.influxdata.com/influxdb3/enterprise/reference/processing-engine/).