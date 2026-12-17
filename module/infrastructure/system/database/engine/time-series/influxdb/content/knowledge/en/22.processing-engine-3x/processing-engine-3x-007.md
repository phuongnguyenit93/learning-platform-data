# In-Memory State, Lifecycle, and Restart Limitations

> **Chapter: Processing Engine (3.x).** This lesson belongs to the DATABASE_ENGINE_TIME_SERIES_INFLUXDB module, helping learners organize and query time-series data for metrics, sensors, and events. It focuses on the state that InfluxDB 3 Processing Engine Python plugins hold in RAM, how that state persists across trigger invocations, what happens when the server restarts, and the differences between InfluxDB 3 Core and InfluxDB 3 Enterprise during scheduler recovery. The emphasis is on choosing the right storage for state, avoiding the assumption that cache is durable data, and designing plugins safely when an invocation may run again.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between invocation-local variables, Processing Engine cache, durable data in the database, and scheduler restart state.
2. Use trigger-local and global caches with the appropriate scope.
3. Choose suitable TTLs and understand that test and production caches have different default TTLs.
4. Warm the cache after a restart by reloading from a durable data source.
5. Explain the lifecycle of write triggers, scheduled triggers, and request triggers.
6. Handle concurrent triggers, competing cache key updates, and stale state.
7. Differentiate the restart behavior of single-node InfluxDB 3 Core from an Enterprise dedicated process node starting in 3.12.
8. Understand scheduler checkpoints, WAL replay, missed schedule ticks, pending retries, and non-replayed requests.
9. Design idempotent plugins to tolerate at-least-once execution.
10. Monitor watermarks, queues, logs, and restart checkpoints to detect triggers falling behind after an outage.

## 2. Version Scope

This lesson describes the InfluxDB 3.x Processing Engine, primarily following current InfluxDB 3 Core documentation and capabilities specific to InfluxDB 3 Enterprise:

- **InfluxDB 3 Core:** The Processing Engine runs inside the server process. Plugin cache persists across plugin executions but is cleared when the server restarts. Core does not have Enterprise's dedicated process node architecture.
- **InfluxDB 3 Enterprise 3.12 and later:** can run the Processing Engine on a dedicated process node in a cluster. The process node stores scheduler state in object storage to recover schedules, WAL reading positions, and retries after restart.
- **Enterprise scheduler checkpoint is not plugin cache persistence:** the checkpoint preserves trigger coordination state; it does not turn the Python cache in RAM into durable storage. Python cache is still cleared when the server process restarts per the Python API reference.

Do not apply Enterprise process node restart semantics to single-node Core. Nor should you infer that cache data is saved to Parquet merely because the database uses object storage.

## 3. Five Types of State to Distinguish

A plugin can interact with several types of state. They have different lifecycles and durability guarantees.

| State type | Example | Lifetime scope | After server restart |
|---|---|---|---|
| In-invocation variables | Local variables, temporary lists, intermediate results | Single function call | Lost when invocation ends |
| Processing Engine cache | Counters, last lookups, response cache | Across invocations in the same process; may have TTL | Cleared |
| Data stored in the database | Processed cursors, device states, aggregated results | Per database retention and storage policies | Preserved if writes were durably persisted |
| Trigger configuration/state | Plugin path, schedule, disabled/enabled, error behavior | Per trigger configuration | Trigger configuration persists; disabled state is preserved from Core 3.11 |
| Enterprise scheduler restart state | WAL watermarks, schedule ticks, pending retries | Process node in a cluster | Stored in object storage and recovered within Enterprise limits |

There are two separate questions when designing state:

1. **Does state need to survive between two plugin runs?** If yes, the cache may be appropriate.
2. **Must state survive restarts, crashes, node replacements, or long outages?** If yes, you need a durable source such as the database or a version-supported checkpointing mechanism.

Cache is suited for speeding up access or holding temporary state. Database/object storage is suited for holding data that the system must accurately recover after a failure.

## 4. Lifecycle of a Plugin Invocation

The Processing Engine is a Python VM embedded in InfluxDB 3. Triggers invoke plugins on data write events, scheduled ticks, or HTTP requests.

```mermaid
flowchart TD
    A["Trigger event"] --> B["Load plugin and create invocation context"]
    B --> C["Read arguments and state"]
    C --> D["Query / process / call services"]
    D --> E["Write results or update cache"]
    E --> F["Invocation completes"]
    F --> G["Engine waits for next trigger"]
    H["Server restart"] --> I["RAM cache is cleared"]
    I --> J["Plugin runs again and warms cache"]
    K["Enterprise process restart"] --> L["Read scheduler checkpoint"]
    L --> M["Replay schedule / resume WAL / retry"]
```

Three common entry point types:

| Trigger | Entry point | When it runs |
|---|---|---|
| WAL/write | process_writes() | When data is flushed to the WAL for the selected table |
| Scheduled | process_scheduled_call() | According to `every` or `cron` |
| HTTP request | process_request() | When a client calls the `/api/v3/engine/...` endpoint |

Each invocation receives the `influxdb3_local` object to query, write, log, and access the cache. Once the invocation ends, local variables inside the function no longer retain state for the next run. To keep values between invocations, use the cache or persist data to the database.

### 4.1. Function-Local State Does Not Persist Across Calls

The following example keeps `counter` only within a single invocation:

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    counter = 0
    counter += 1
    influxdb3_local.info("counter:", counter)
```

Every time the function runs, `counter` starts from 0 again. Keeping a Python module in the plugin directory does not mean local variables from an invocation are persisted like database records.

If you want `counter` to persist across invocations in the same process, use the cache. If you want `counter` to survive restarts, write checkpoints to the database or another durable store.

## 5. Processing Engine Cache API

Plugins access the cache through the shared `influxdb3_local` object:

```python
cache = influxdb3_local.cache
```

The cache supports three main operations:

| Method | Parameters | Result |
|---|---|---|
| put(key, value, ttl=None, use_global=False) | Key, Python object, TTL in seconds, namespace choice | Stores value |
| get(key, default=None, use_global=False) | Key, default value, namespace | Returns stored value or default/None |
| delete(key, use_global=False) | Key and namespace | True if deleted, False if absent |

Example:

```python
cache = influxdb3_local.cache

cache.put("last_successful_run", "2026-12-07T08:00:00")
last_run = cache.get("last_successful_run", default=None)

if last_run is None:
    influxdb3_local.info("Cache is empty; initialize state")

deleted = cache.delete("temporary_lookup")
influxdb3_local.info("deleted:", deleted)
```

The cache can store Python objects. However, keep objects small, well-structured, and recreatable. Avoid caching entire large datasets, massive query results, or unnecessary sensitive data.

## 6. Two Namespaces: Trigger-Local and Global

The cache has two namespaces with different scopes.

| Namespace | Selection | Scope | Use when |
|---|---|---|---|
| Trigger-local | Default, `use_global=False` | A single database and trigger pair | Counters, temporary cursors, trigger-specific lookups |
| Global | `use_global=True` | All triggers in the same process | Shared configuration or lookups |

### 6.1. Prefer Trigger-Local

Each trigger usually has its own logic and lifecycle. Using the default namespace prevents one plugin from accidentally overwriting keys belonging to another plugin.

Example:

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    cache = influxdb3_local.cache

    count = cache.get("run_count", default=0)
    count += 1
    cache.put("run_count", count)

    influxdb3_local.info("This trigger has run", count, "times")
```

If another trigger also uses the `run_count` key without `use_global`, its state is isolated to that trigger.

### 6.2. Use Global Only When Sharing Is Truly Needed

For example, multiple triggers needing the same device mapping table:

```python
# Trigger A: load lookup into the global namespace
influxdb3_local.cache.put(
    "device_lookup_v1",
    {"sensor-01": "hcm", "sensor-02": "danang"},
    ttl=3600,
    use_global=True,
)

# Trigger B: read lookup from the global namespace
lookup = influxdb3_local.cache.get(
    "device_lookup_v1",
    default={},
    use_global=True,
)
```

Global means shared across triggers within the same process. In an Enterprise cluster with multiple process nodes, do not treat the global cache as a distributed cache shared across nodes. Each process has its own memory space; data does not synchronize automatically to other process nodes.

If multiple process nodes need the same configuration, load it from the database/object storage or a shared config source, then cache it locally on each node.

## 7. TTL and Cache Entry Lifecycle

TTL (time-to-live) is the duration in seconds for which a cache entry is allowed to exist.

Example caching an API response for 5 minutes:

```python
influxdb3_local.cache.put(
    "weather_api_response",
    response_data,
    ttl=300,
)
```

Rules to remember:

- Omitting TTL means no automatic expiration deadline is set.
- In production, entries without a TTL can remain until the server process restarts or they are explicitly deleted.
- In the test cache used by `influxdb3 test`, the default TTL when omitted is 30 minutes.
- Expired entries are evicted on read; cache access also triggers periodic expiry sweeps.
- Negative, NaN, or unrepresentably large TTL values are rejected.

Do not confuse TTL with a database's retention period. TTL applies solely to cache entries in RAM; retention governs data written into the database.

### 7.1. Choosing TTL by Data Characteristics

| Cached data | Suggested starting TTL | Reason |
|---|---:|---|
| Helper token or short-lived API response | 1–5 minutes | Reduce external service calls |
| Infrequently changing device lookup | 15–60 minutes | Reduce repeated queries |
| Expensive computation result | Matches data change cadence | Avoid unnecessary recomputation |
| Temporary counter for one trigger | No TTL or observation-window TTL | Depends on purpose and footprint |
| Cursor that must survive restarts | Do not use cache as primary store | Must be stored durably |

A long TTL does not turn the cache into durable storage. An entry that does not expire for a day is still lost on server restart.

## 8. Warming the Cache After Startup

Because the cache is cleared on server restart, plugins must treat a cache miss as a normal condition. For reloadable data, re-initialize it when needed.

Example warming a global lookup:

```python
def load_device_lookup(influxdb3_local):
    rows = influxdb3_local.query(
        "SELECT device_id, site FROM device_registry"
    )
    return {
        row["device_id"]: row["site"]
        for row in rows
    }

def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    cache = influxdb3_local.cache

    lookup = cache.get(
        "device_lookup_v1",
        default=None,
        use_global=True,
    )

    if lookup is None:
        lookup = load_device_lookup(influxdb3_local)
        cache.put(
            "device_lookup_v1",
            lookup,
            ttl=1800,
            use_global=True,
        )

    influxdb3_local.info("lookup entries:", len(lookup))
```

This is lazy initialization: loading data only when the key is missing. For data that must be ready right when triggers run, you can create a scheduled trigger to pre-warm the cache, though other triggers must still handle cache misses since the process can restart or entries can expire.

Do not use a falsy value like `0` or an empty dictionary to infer a cache miss if that is a valid value. Check for `None` or use a dedicated sentinel to distinguish “key absent” from “key holds an empty value.”

## 9. Cache Is Not Durable Storage

The Python API reference explicitly specifies that the server clears both trigger-local and global caches on restart.

This applies to InfluxDB 3 Core and plugin caches on process nodes. Even when Enterprise has a scheduler restart checkpoint, that checkpoint does not store Python cache contents.

| Event | Plugin cache | Database data | Enterprise scheduler checkpoint |
|---|---|---|---|
| Invocation completes | Preserved | Preserved | Unchanged |
| TTL expires | Entry evicted | Unaffected | Unaffected |
| Trigger disabled | Cache entries are not durable; do not rely on them to store state | Preserved | Trigger disabled state is preserved |
| Server/process restart | Cleared | Preserved if writes were durably persisted | Enterprise process node can recover checkpoint |
| Cache key deleted | Key lost | Unaffected | Unaffected |
| Object store/database unreachable | Cache may remain in the running process | Cannot read/write normally | Enterprise may fail to read/write checkpoint |

A sound design treats the cache as an acceleration copy of durably sourced state. When the cache is lost, the plugin can query the database, read configuration, or reconstruct state without sacrificing correctness.

## 10. Persisting Critical State to the Database

If a plugin must remember “up to which timestamp has been processed,” “which alerts were already sent,” or “a counter accumulated across restarts,” persist checkpoints as data in the database.

Example writing a checkpoint point for a processor:

```python
def save_checkpoint(influxdb3_local, cursor_ns, checkpoint_time_ns):
    line = LineBuilder("processor_checkpoint")
    line.tag("processor", "temperature_alerts")
    line.int64_field("last_processed_ns", cursor_ns)
    line.time_ns(checkpoint_time_ns)

    # Wait for the write to pass WAL synchronization.
    influxdb3_local.write_sync(line, no_sync=False)
```

Reading the latest checkpoint:

```python
def load_checkpoint(influxdb3_local):
    rows = influxdb3_local.query(
        """
        SELECT last_processed_ns
        FROM processor_checkpoint
        WHERE processor = 'temperature_alerts'
        ORDER BY time DESC
        LIMIT 1
        """
    )

    if not rows:
        return None

    return rows[0]["last_processed_ns"]
```

On startup or cache miss:

1. Read the checkpoint from the database.
2. If no checkpoint exists, pick an initial point per business requirements.
3. Query data from that point to the present.
4. Process in bounded batches.
5. Write output results.
6. After outputs are successfully written, update the checkpoint.
7. Store the cursor in cache for faster reads on subsequent runs.

If the output and checkpoint are two separate writes, define an explicit ordering. Never update the checkpoint before the protected results are successfully written; if a crash occurs between the two steps, unprocessed data could otherwise be skipped.

### 10.1. Why Must Reprocessing Be Tolerated?

If a plugin writes outputs successfully but crashes before writing the checkpoint, the next run may read the same data again. This is safer than checkpointing first and losing data.

To ensure reprocessing does not create wrong results:

- Use stable business keys such as `processor`, `device_id`, and event timestamp.
- Write results with the same measurement, tag set, field keys, and timestamp when recomputing the same event.
- If storing distinct events individually, use a unique event ID and proper deduplication.
- Do not increment a counter a second time solely because an invocation was retried.
- Write the checkpoint only after outputs are confirmed.

This is a replay-tolerant at-least-once design, not an exactly-once guarantee.

## 11. Trigger Lifecycle and How Failures Affect State

Triggers have three main `error_behavior` policies:

| error_behavior | When an invocation fails |
|---|---|
| log | Log the error and keep the trigger active |
| retry | Retry with exponential backoff within version limits |
| disable | Disable the trigger; fix the root cause and re-enable |

The default is `log`. In current documentation, `retry` attempts up to 5 times; errors identified as permanent are not retried.

If `disable` is chosen, the disabled state persists across restarts starting in InfluxDB 3 Core 3.11.0. This is trigger configuration state, distinct from data in the cache.

### 11.1. Synchronous vs. Asynchronous Invocations

With `run_async=false`, invocations of a trigger run sequentially: the next waits for the previous one to finish. This is easier to reason about when a plugin updates shared state.

With `run_async=true`, multiple invocations can run concurrently up to the configured concurrency limit. In that case, two invocations can read the same cache key and then write two new values, causing one update to overwrite the other.

Example of a read-modify-write counter unsafe under concurrency:

```python
count = influxdb3_local.cache.get("counter", default=0)
count += 1
influxdb3_local.cache.put("counter", count)
```

If two invocations both read 10, both compute 11 and write 11. The final result is 11 instead of 12. The Cache API should not be treated as an atomic counter transaction.

For state with concurrent updates:

- Prefer sequential triggers if throughput permits.
- Shard keys by device/partition to reduce contention.
- Do not use global cache for multi-writer data without synchronization.
- Use the database and idempotent design if state must live long or be auditable.
- Set concurrency limits suited to processing capacity and data semantics.

## 12. Cancellation on Server Shutdown or Trigger Disable

When the server is shutting down or a trigger is disabled/deleted, the current invocation may be cancelled. The `influxdb3_local` log, write, and query APIs can raise `KeyboardInterrupt`.

`KeyboardInterrupt` inherits from `BaseException`, not `Exception`. Therefore, the handler:

```python
try:
    run_long_job()
except Exception:
    recover()
```

does not catch `KeyboardInterrupt`. Do not use `except BaseException` to swallow cancellation, because the plugin could keep running when the server needs to stop.

If the plugin needs cleanup, use `finally` for temporary resources and let cancellation propagate outward. Do not assume final cache writes will be flushed to disk at shutdown; cache remains in RAM and is lost after restart.

### 12.1. Queued Writes and Synchronous Writes

The Python API has two write groups:

- `write()` and `write_to_db()` queue data; the queue is flushed when the plugin returns.
- `write_sync()` and `write_sync_to_db()` write synchronously through the write buffer while the plugin is executing.

If a queued write fails after the plugin returns, the engine can discard queued rows and the plugin cannot catch that error. For operations that must know the write outcome immediately before deciding whether to update a checkpoint, use `write_sync()` or `write_sync_to_db()` and handle exceptions.

Example:

```python
line = LineBuilder("derived_metric")
line.tag("device_id", "sensor-01")
line.float64_field("temperature_c", 29.4)

try:
    influxdb3_local.write_sync(line, no_sync=False)
except Exception as err:
    influxdb3_local.error("write failed:", err)
    raise
```

`write_sync` with `no_sync=False` waits for WAL synchronization per API semantics. This does not replace idempotent design, but tells the plugin whether the synchronous write failed.

## 13. InfluxDB 3 Core: Restart Limitations

Core runs the Processing Engine inside the server process. After restart:

- Trigger cache is cleared.
- Global cache is also cleared.
- Plugins must warm their caches or reload state from the database.
- Do not use cache to store the sole cursor, alert delivery counts, or critical transaction states.
- If a trigger was disabled via `error_behavior=disable`, its disabled state persists across restarts from 3.11.0.
- Do not assume missed scheduled calls during server downtime will automatically replay. For tasks that must process complete data, store durable cursors and query backlogs when the trigger resumes.

In Core 3.12.3, shutdown was fixed so it does not wait indefinitely on a plugin stuck in a blocking call: the server waits up to 2 seconds for plugin threads and 5 seconds for query threads that have not stopped. This is a shutdown timeout, not a guarantee that in-flight invocations finished or that caches were persisted.

### 13.1. Example: Core Recovery Using a Durable Cursor

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    cache = influxdb3_local.cache

    cursor_ns = cache.get("last_processed_ns")

    if cursor_ns is None:
        cursor_ns = load_checkpoint(influxdb3_local)

    if cursor_ns is None:
        influxdb3_local.warn("No durable cursor; initialize from policy")
        cursor_ns = initial_cursor_ns()

    rows = query_unprocessed_rows(influxdb3_local, cursor_ns)

    new_cursor = process_rows_idempotently(influxdb3_local, rows)

    if new_cursor is not None:
        save_checkpoint(
            influxdb3_local,
            new_cursor,
            current_time_ns(),
        )
        cache.put("last_processed_ns", new_cursor)
```

This is an illustrative architectural skeleton; the query, processing, and timestamp helpers must be implemented for your actual schema. The key point is that on a cache miss, the plugin recovers the cursor from the database and continues.

## 14. InfluxDB 3 Enterprise 3.12+: Scheduler Restart Checkpoints

In Enterprise 3.12 and later, the Processing Engine can run on a dedicated process node. Process nodes do not accept direct writes or serve data queries; they run plugins while ingest/query nodes handle writes and reads.

The process node saves scheduler state to object storage at the path:

```text
<cluster-id>/<node-id>/processing_engine/restart-state.postcard
```

Checkpoints are written:

- On the interval configured by `--processing-engine-restart-state-snapshot-interval`.
- Default: 1 second.
- Once more when the process node shuts down.

This is scheduler state, not Python cache contents. It assists in recovering trigger coordination when a process node restarts.

### 14.1. What Is Recovered

After restart, an Enterprise process node:

| Component | Behavior |
|---|---|
| WAL triggers | Resumes reading ingest node WAL from the saved position, if required WAL files still exist |
| Schedule triggers | Runs schedule ticks that fell due while the node was down |
| Pending retries | Preserves pending retries |
| Triggers disabled/deleted while node was down | Preserves disabled/deleted state |
| In-flight request triggers | Does not replay requests |

Replayed schedule ticks and WAL runs may re-execute if the process node stopped right as an invocation was running or just completing. Therefore, never assume each event executes strictly once.

### 14.2. At-Least-Once and Idempotence

Enterprise restart checkpoints recover coordination progress, but do not provide an exactly-once transaction spanning plugins, the database, and external systems.

A WAL trigger or scheduled call can execute again after a restart. Plugins must be idempotent:

- Write identical results with identical point identity and timestamp.
- Use event IDs/natural keys to detect previously processed events.
- Avoid sending a second email or payment merely because an invocation replayed.
- When calling external APIs, pass idempotency keys if the service supports them.
- Update cursors only after outputs are written or confirmed per your chosen policy.

Example: an alert per device and 5-minute bucket should have a key comprising `alert_type`, `device_id`, and `window_start`. If the invocation reruns for the same window, the plugin can recognize the alert was already emitted or rewrite the same state record rather than creating a new alert.

## 15. Recovery Limitations of Enterprise Process Nodes

Scheduler checkpoints cannot recover data whose source WAL has already been deleted, and cannot replay an HTTP request that the client does not resend.

### 15.1. Expired WAL While the Process Node Was Down

If a process node stays down longer than ingest nodes retain WAL files:

- Required WAL files may already be deleted.
- The process node no longer has log data to replay missed writes.
- WAL triggers may stop processing new writes after restart.
- In some cases, the node may not clearly log that it fell behind the WAL.

Known issues documentation recommends monitoring the watermark metric:

```text
influxdb3_processing_engine_wal_processed_watermark
```

If the watermark stops advancing after a restart, investigate the process node, WAL availability, and logs. The documented workaround for a WAL trigger stalled after a long outage is restarting the process node again; do not treat this as a mechanism to recover deleted WAL data.

### 15.2. New Process Nodes Do Not Replay Old WAL

When adding a new process node to an Enterprise cluster, the node starts reading each ingest node's WAL from the current position. It does not automatically run triggers for writes that already existed in the WAL before the node started following. If every historical write must be processed, plan a backfill from data stored in the database or pause ingestion during cutover and verify the process node before resuming.

In a cluster with multiple process nodes, node ownership configuration also affects how many times a trigger runs. With `node-spec=all`, each process node's scheduler owns the trigger; WAL/schedule triggers can run once on every process node for the same event. If only one execution per WAL flush is required, select the appropriate `node-spec` and verify trigger configuration before scaling out process nodes.

### 15.3. Falling Behind on the WAL Queue

A WAL trigger may have been queued without starting execution yet. If an ingest node deletes the WAL file before the invocation reads it, the invocation can fail with a message stating the WAL object is no longer available. The error may appear only in the process node logs.

To reduce this risk:

- Monitor lag between the WAL processed watermark and write activity.
- Provision enough resources on process nodes to drain queues.
- Avoid outages longer than WAL retention.
- Design backfills from database data if business requirements mandate reprocessing missed intervals.

### 15.4. Request Triggers Are Not Replayed

Request triggers are client-initiated calls, not events reliably reconstructible from the WAL or schedule.

During a graceful shutdown of a process node, in-flight requests may return HTTP 503 stating the server is shutting down. On a forced stop, connections may drop. Clients must retry per application policy.

Do not treat a request trigger as a durable queue unless the client persists and retries failed requests.

### 15.5. Corrupted Checkpoints

If `restart-state.postcard` is corrupted, the process node may fail to start. Enterprise documentation instructs:

1. Back up the `restart-state.postcard` object first.
2. Confirm the exact cluster ID and node ID.
3. Only after saving a backup copy, delete the original object per supported recovery procedures.
4. Restart the process node.
5. Note that queued runs, pending retries, and saved WAL positions will be lost when starting without that checkpoint.
6. Reconcile against source data and backfill required intervals.

Never delete the checkpoint just to “clean up” state. It is coordination state critical for recovery.

## 16. Queues, Retries, and Concurrency in Enterprise

Enterprise process node documentation specifies these limits:

| Setting/limit | Default value | Meaning |
|---|---:|---|
| `--processing-engine-restart-state-snapshot-interval` | 1s | Scheduler state persistence interval |
| `--trigger-retry-max-attempts` | 5 | Maximum attempts for triggers using `error_behavior=retry` |
| `--trigger-work-silence-timeout` | 60s | Time the scheduler waits for a silent node before dropping an invocation |
| Pending queue per trigger | 60 | Maximum queued pending invocations |

When a request trigger queue is full, `/api/v3/engine/<path>` returns HTTP 503 indicating the trigger queue is full. Clients must retry with backoff rather than retrying relentlessly without limits.

Retries do not guarantee eventual success. After the maximum attempts, failed invocations are recorded and dropped per policy. Set up alerts and backfill procedures for critical triggers.

## 17. Monitoring State and Detecting Incomplete Restarts

Plugin logs can be observed in `system.processing_engine_logs` and server logs. In Enterprise clusters, Processing Engine metrics track the scheduler and WAL reading progress.

| Metric family | Meaning |
|---|---|
| `influxdb3_processing_engine_scheduler_*` | Invocations pending, running, retrying, and auto-disabling |
| `influxdb3_processing_engine_wal_*_watermark` | How far each process node has tracked the WAL |
| `influxdb3_processing_engine_timer_*_watermark_unix_seconds` | Clock/schedule progress processed |
| `influxdb3_processing_engine_restart_state_checkpoints` | Count/status of saved scheduler checkpoints |

Operational questions:

- Pending growing continuously: are invocations accumulating faster than they complete?
- Retrying growing: does the plugin have transient errors or an unstable external dependency?
- Auto-disabling growing: is a trigger failing repeatedly and disabling itself?
- WAL watermark not advancing: is the process node still reading the WAL?
- Timer watermark stalled: is the scheduler advancing through ticks?
- Restart state checkpoints not incrementing: is the process node saving state to object storage?

Query logs:

```sql
SELECT *
FROM system.processing_engine_logs
ORDER BY time DESC
LIMIT 100;
```

On an Enterprise process node, plugin logs may be written through ingest nodes and appear with delay in the system table. Python tracebacks may also appear only in the process node logs. Always inspect both the SQL system table and server logs.

## 18. Design Example: Counting Sensor Alerts Across Restarts

Requirement: a plugin runs on a 1-minute schedule, counts sensor threshold exceedances, displays the counter, and maintains an accurate total across restarts.

### 18.1. Unsafe Design

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    count = influxdb3_local.cache.get("alert_count", default=0)
    count += 1
    influxdb3_local.cache.put("alert_count", count)
    influxdb3_local.info("alert_count:", count)
```

This counter exists only in the cache. A Core restart wipes the cache and resets the counter to 0. An Enterprise process node restart also wipes the Python cache even though scheduler checkpoints are recovered.

### 18.2. Design Backed by Durable Data

A better approach:

1. Query raw measurements in the unprocessed interval.
2. Compute alert counts and construct alert records with a natural key.
3. Write alert records synchronously or in an error-detectable way.
4. Write the checkpoint cursor to the database.
5. Update the cache so the next run reads faster.
6. On restart, read the cursor from the database and rebuild the cache.

The cache is only a copy of the cursor; the database is the source of truth.

### 18.3. Safe Handling of Re-Execution

Suppose each alert has a key made of `device_id` and time bucket. When the same window is reprocessed, the plugin writes the same point identity rather than creating an uncontrolled new event.

If sending notifications to an external service, pass an idempotency key derived from the same natural key. If the external service does not support idempotency, persist delivery status and run a reconciliation process to avoid duplicate sends.

## 19. Restart Testing Procedure

Do not test only that a plugin succeeds once. Test the state lifecycle:

1. Write a key to the trigger-local cache.
2. Read the key back in the next invocation and verify the value persists.
3. Write a global key and verify another trigger in the same process can read it.
4. Set a short TTL, wait for expiration, and verify `get` returns the default.
5. Restart the Core server; verify the cache miss and that the plugin warms state from the database.
6. Restart Core with a trigger set to `error_behavior=disable`; verify the disabled state does not auto-enable on versions 3.11.0+.
7. Run two asynchronous invocations updating the same key concurrently; test for race conditions.
8. On an Enterprise 3.12+ process node, create WAL/schedule triggers, stop the node, and start it again.
9. Verify the scheduler replays due ticks, WAL resumes if WAL remains, and pending retries are restored.
10. Verify in-flight request triggers do not auto-replay; client retries.
11. Simulate an outage longer than WAL retention in a test environment; monitor watermarks and perform backfill.
12. Back up `restart-state.postcard` in backup procedures; test recovery in staging.

Never test by deleting checkpoints or dropping WAL in production.

## 20. Comparison Table: Core vs. Enterprise

| Topic | InfluxDB 3 Core | InfluxDB 3 Enterprise 3.12+ |
|---|---|---|
| Processing Engine | Embedded in the server process | Embedded or running on a dedicated process node |
| Plugin cache | RAM; cleared on restart | RAM; still cleared on process restart |
| Global cache | Shared within the same process | Shared within each process node, not a distributed cache |
| Scheduler restart checkpoint | Dedicated process node architecture does not apply | Yes, saved to object storage every 1s by default and on shutdown |
| Missed schedule ticks | Do not assume replay; use durable cursors/catch-up | Replays schedule ticks due during downtime |
| WAL position | No cluster process-node follower checkpoint like Enterprise | Resumes WAL position if WAL files remain |
| Requests running at restart | Client must retry; do not rely on cache | Request triggers do not replay; graceful stop may return 503 |
| Pending retries | Per trigger behavior in the running process | Scheduler checkpoint preserves pending retries |
| At-least-once replay | Design plugins to tolerate re-runs if app retries | WAL/schedule runs may repeat after restart |
| Process node queue limit | Dedicated process node queue does not apply | 60 pending invocations per trigger per documentation |

Core difference: Core must recover application state from durable data itself. Enterprise adds scheduler checkpoints to recover trigger coordination, yet still does not make plugin cache durable or guarantee exactly-once execution.

## 21. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing the sole cursor in cache | Restart loses processing position | Write cursor to database/object store |
| Assuming a long TTL means durable | Server restart still clears entries | Distinguish TTL from persistence |
| Using global cache instead of a shared database | Other nodes cannot see this process's cache | Store shared state in a durable source |
| Using one key across multiple triggers | Plugins overwrite each other's state | Use trigger-local or clear key namespaces |
| Updating counters via get-then-put in async runs | Race conditions, lost increments | Serialize, partition keys, or use durable event state |
| Treating Enterprise scheduler checkpoints as cache backups | Python cache is still lost after restart | Rehydrate cache from database |
| Assuming schedule ticks always run strictly once | Replay can generate duplicate invocations | Design idempotently |
| Assuming WAL checkpoints can read deleted WAL | Missing event window during long outages | Monitor WAL retention/watermarks and backfill |
| Not retrying request triggers after 503 | Lost requests when client fails to resend | Bounded client retries with idempotency keys |
| Swallowing `KeyboardInterrupt` | Plugin blocks shutdown/disable | Let cancellation propagate |
| Using only queued writes for critical checkpoints | Write errors may surface after plugin returns | Use `write_sync` when errors must be caught |
| Deleting `restart-state.postcard` without backup | Loss of queues, retries, and WAL positions | Back up object before recovery |
| Ignoring auto-disabled triggers | Plugin stops running after errors | Monitor disabled state and fix root cause |

## 22. State Design Checklist

- [ ] Distinguished invocation variables, plugin cache, database state, and scheduler checkpoints.
- [ ] Identified which state needs to survive only between runs.
- [ ] Persisted critical cursors in database/object storage.
- [ ] Selected the trigger-local namespace unless sharing is required.
- [ ] Used global cache only when sharing within the same process.
- [ ] Set TTLs on entries that can expire.
- [ ] Handled cache misses as a normal state.
- [ ] Implemented cache-warming logic after restarts.
- [ ] Avoided caching large datasets that can be re-queried.
- [ ] Evaluated concurrency and get/put race conditions.
- [ ] Decided whether triggers run sequentially or asynchronously.
- [ ] Plugin does not rely on exactly-once execution.
- [ ] Outputs carry natural keys/idempotency keys to tolerate replay.
- [ ] Checkpoints update only after protected outputs are written.
- [ ] Handled cancellation via `KeyboardInterrupt` properly.
- [ ] Used `write_sync` for writes requiring immediate error detection.
- [ ] For Enterprise process nodes, documented WAL retention and checkpoint interval.
- [ ] Configured alerts when WAL/timer watermarks stop advancing.
- [ ] Defined retry handling for request triggers and HTTP 503 responses.
- [ ] Established `restart-state.postcard` backups and recovery procedures.
- [ ] Tested restarts and outages in staging.

## 23. Practice Exercises with Solutions

### Exercise 1 — Does Cache Survive a Restart?

A plugin calls `cache.put("counter", 10)` in production with no TTL. The server restarts. Does the value remain?

**Answer:** No. No TTL in production means the entry does not expire over time, but a server restart still clears both trigger-local and global caches.

### Exercise 2 — How Do Trigger-Local and Global Differ?

**Answer:** Trigger-local is the default, isolated per database/trigger pair. Global is shared among triggers inside the same process. Global is not a distributed cache across multiple process nodes.

### Exercise 3 — Should the Sole Processing Cursor Be Stored in Cache?

**Answer:** No, if it must survive restarts. The cache should only serve as an accelerator; the authoritative cursor must be written to the database or a durable store.

### Exercise 4 — Two Invocations Increment a Counter Concurrently

Both read 10, both add 1, and both put 11. What is the result?

**Answer:** 11, not 12. This is a read-modify-write race condition during concurrent invocations.

### Exercise 5 — Enterprise Process Node Restart

Which triggers are replayed?

**Answer:** Due schedule ticks are replayed; WAL triggers resume from the saved position if required WAL files still exist; pending retries are preserved. Request triggers are not replayed.

### Exercise 6 — What Does At-Least-Once Mean?

**Answer:** The same WAL/schedule event may be processed again after a restart. Plugins must be idempotent or deduplicate so they do not produce duplicate results.

### Exercise 7 — WAL Deleted During a Long Outage

A process node restarts, but the WAL watermark does not advance. What could be the cause?

**Answer:** The process node may have been down longer than ingest nodes retain WAL files, leaving the files needed for replay missing. Check watermarks, logs, and backfill from the database if needed.

### Exercise 8 — Does the Enterprise Checkpoint Preserve Python Cache?

**Answer:** No. Scheduler checkpoints preserve schedule/WAL/retry coordination. Python cache is still cleared when the server process restarts.

### Exercise 9 — Request Trigger Returns 503 During Graceful Shutdown

What should the client do?

**Answer:** Retry with limits and backoff, ideally with an idempotency key. Requests do not automatically replay from the scheduler checkpoint.

### Exercise 10 — `error_behavior=disable`

A trigger auto-disables and then the server restarts. Does the trigger re-enable itself?

**Answer:** No, starting from InfluxDB 3.11.0; disabled trigger state is preserved across restarts. Fix the root cause and re-enable the trigger per procedure.

## 24. Conclusion

The Processing Engine cache lets plugins hold state across executions, yet the cache remains in RAM. The trigger-local namespace fits plugin-private state; the global namespace shares within the same process. TTL controls entry lifetime, but does not protect entries against server restarts.

For InfluxDB 3 Core, persist critical state in the database and use the cache as a rebuildable accelerator. For InfluxDB 3 Enterprise 3.12+ dedicated process nodes, scheduler checkpoints add recovery for schedule ticks, WAL positions, and pending retries; nevertheless, replays can run duplicates, requests do not replay, and expired WAL files can leave unrecoverable gaps. Designing idempotent plugins, persisting durable cursors, monitoring watermarks, and testing restarts are essential for reliable Processing Engine operations.

## Official InfluxData References

1. InfluxDB 3 Core — Processing Engine Python API reference, cache methods, TTL, restart clearing, plugin cancellation, and write behavior: https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/
2. InfluxDB 3 Core — Extend plugins with API features and state management, cache namespaces, TTL, cache warming, and limitations: https://docs.influxdata.com/influxdb3/core/plugins/extend-plugin/
3. InfluxDB 3 Core — Processing engine reference, embedded Python VM, trigger lifecycle, memory management, and architecture: https://docs.influxdata.com/influxdb3/core/reference/processing-engine/
4. InfluxDB 3 Core — Processing engine and Python plugins, trigger types, plugin lifecycle, and error behavior: https://docs.influxdata.com/influxdb3/core/plugins/
5. InfluxDB 3 Core — Release notes, v3.11 disabled trigger state persistence and retry behavior; v3.12.3 shutdown fix: https://docs.influxdata.com/influxdb3/core/release-notes/
6. InfluxDB 3 Enterprise — Configure a standalone process node, restart checkpoint, WAL resume, schedule replay, request limitations, and recovery: https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/
7. InfluxDB 3 Enterprise — Run the Processing Engine in a cluster, at-least-once replay, idempotence, and request queue limits: https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine-cluster/
8. InfluxDB 3 Core — Processing Engine API, trigger settings, retry, concurrency, and trigger specifications: https://docs.influxdata.com/influxdb3/core/api/processing-engine/