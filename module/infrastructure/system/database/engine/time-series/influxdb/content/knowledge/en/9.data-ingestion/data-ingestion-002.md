# Synchronous Writes, Asynchronous Writes, and When Success Is Acknowledged

> **Chapter:** Data Ingestion  
> **Scope:** Ingestion pipelines for metrics, sensors, and events into InfluxDB; focusing on when the application receives acknowledgment, client queues, batching, HTTP acknowledgments, readback visibility, data durability, and error handling.  
> **Versions:** Compares InfluxDB 1.x OSS, InfluxDB 2.x OSS/Cloud (TSM), InfluxDB 3 Core, and Telegraf. Managed service behavior may differ from OSS of the same generation; always verify against the specific product and endpoint.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **client-side synchronous writes**, **client-side asynchronous writes**, **server-side synchronous processing**, and **service-side asynchronous processing**.
2. Explain why `write()` returning, `flush()` completing, HTTP `204`, WAL synchronization, and query visibility are **distinct milestones**.
3. Correctly interpret write acknowledgments across InfluxDB 1.x, InfluxDB 2.x OSS, InfluxDB Cloud (TSM), and InfluxDB 3 Core.
4. Choose between single-point sends, batching, client queues, and Telegraf buffers based on latency, throughput, and outage tolerance requirements.
5. Design retries/backoff, handle partially failed batches, preserve ordering, and limit duplicate writes during client timeouts.
6. Set operational thresholds for queues, buffers, rejected writes, write latency, query visibility, and data loss during disconnects.

**The question to answer before reporting "write succeeded":** Did the application only place the point into a buffer, did the server receive the request, did the server write the data, is the data durable across crashes, or can a query see the point? Each case carries a different guarantee.

## 2. Lifecycle of a write

Suppose a gateway measures temperature and humidity. Data is generated on the device, flows through Telegraf or an SDK, and reaches InfluxDB:

~~~mermaid
sequenceDiagram
    participant S as Sensor / producer
    participant Q as Client queue / Telegraf
    participant H as HTTP client
    participant I as InfluxDB
    participant W as WAL / storage
    participant R as Query API
    S->>Q: Generate metric, event time
    Q->>Q: Buffer / batch / retry policy
    Q->>H: Send line protocol
    H->>I: POST write request
    I->>I: Validate request and schema
    I->>W: Ingest / write WAL
    W-->>I: Engine persistence boundary
    I-->>H: HTTP response / ACK
    H-->>Q: Callback / request result
    Q-->>S: Report status per app contract
    R->>I: Query by time range
    I-->>R: Readable results
~~~

The flow above is a conceptual model. In some products, persistence and queryability are coordinated in the same step; in Cloud services, the server may acknowledge **queued** before the write completes.

| Milestone | Meaning | Can we report "durably stored" yet? |
|---|---|---|
| **M0 — Created** | Producer creates a sample/point in memory | No |
| **M1 — Enqueued** | Point resides in the SDK/Telegraf queue | No; the queue can be lost if the process/host stops |
| **M2 — Sent** | HTTP request has left the client | No; no response yet |
| **M3 — Accepted / ACK** | Server returns a success response per API contract | Check exact API: may mean "queued", "written", or "persisted" |
| **M4 — Durable boundary** | Data has crossed the WAL/object store boundary promised by the product | Meaningful only under the product's durability semantics |
| **M5 — Query visible** | Readable via the query API | Confirms readability, but does not prove backup/replication |
| **M6 — Protected copy** | Data has a copy/backup per policy | Cannot be inferred from HTTP `204` |

An application should name states according to their exact milestones. For example, `queued` when a point enters the queue, `accepted` on server ACK, `query_verified` after readback, and `protected` only after passing an independent backup/replication process.

## 3. "Synchronous" and "asynchronous" have two layers of meaning

The terms *synchronous/asynchronous* are often conflated across the **client API** and the **server write path**:

### 3.1. Synchronous/asynchronous on the client

- **Client synchronous:** the write call waits for the HTTP response or an error before returning to the caller. It is easy to know whether a specific request succeeded or failed, but the producer is blocked for the duration of network transit and server processing.
- **Client asynchronous / batching:** the write call may only append the point to a queue, while a background worker groups batches and sends them later. The producer does not wait for each HTTP request; callbacks/error channels or queue draining are required to know when the server processed the batch.
- **Async I/O (`async/await`):** the program can `await` an HTTP request without blocking the event loop. This does not make the server eventually consistent; when `await` resolves, the result still follows the endpoint's contract.

### 3.2. Synchronous/asynchronous on the server

- **Server synchronous:** processes the write inside the request and returns success only after reaching the documented milestone (for example, OSS v2 finishing the batch write).
- **Server asynchronous:** validates/queues first, returns ACK, and finishes writing later; data may not be immediately queryable (for example, InfluxDB Cloud TSM).
- **Early ACK option:** an API may wait for durability by default, yet offer a mode that responds before the persistence milestone to lower latency (for example, `no_sync=true` on InfluxDB 3 Core).

| Combination | Example | What the application must do |
|---|---|---|
| Client sync + server sync | Python v2 `SYNCHRONOUS` to InfluxDB OSS v2 | Catch errors right at the call; HTTP success confirms per OSS API |
| Client sync + server async | Python v2 sync to InfluxDB Cloud (TSM) | The call waits for ACK, but ACK only confirms the request was queued |
| Client batching async + server sync | Python v2 default `WriteApi` to OSS v2 | Monitor callbacks; `write()` is not yet a server ACK |
| Client batching async + server async | Telegraf/SDK batching to async Cloud service | Monitor both the client queue and service ACK/visibility |
| Client sync + early ACK | HTTP v3 `no_sync=true` | Receive fast responses, but without the default persistence boundary |

**Rule:** Do not infer from the word "async" in an SDK name or "204" in HTTP that data has the same durability across every engine.

## 4. When ACK occurs across InfluxDB editions

| Write target | Request behavior | Meaning of success response | When to pay attention? |
|---|---|---|---|
| **InfluxDB 1.x OSS** — `POST /write` | Synchronous write per v1 API | HTTP `204` means write succeeded | Does not mean backup/DR exists; check `400`, `401`, `404`, `413`, `500` errors |
| **InfluxDB 2.x OSS** — `POST /api/v2/write` | Validates and processes write synchronously | `204` confirms the entire batch was written; invalid batches return an error | In OSS v2, no partial batch writes: one bad line rejects the whole batch |
| **InfluxDB Cloud (TSM)** — v2 API | Validates and queues request; processes write asynchronously | `2xx`/`204` confirms the request was validated and queued | Points may not be queryable immediately; service is eventually consistent |
| **InfluxDB 3 Core native** — `POST /api/v3/write_lp` default | Synchronous write; waits for WAL flush to object store | `204` when the batch is written and queryable; `no_sync=false` default | Higher latency than early ACK; still not a backup or HA guarantee |
| **InfluxDB 3 Core native** — `no_sync=true` | Validates, writes to WAL, responds before WAL persistence finishes | Early ACK, lower latency | Increases data loss risk on crash before WAL persists; may mask some write errors |

### 4.1. InfluxDB 1.x OSS and InfluxDB 2.x OSS

In v1, `POST /write?db=...` accepts line protocol and returns `204` when the write succeeds. The v1 endpoint defaults to nanosecond precision if omitted. Batching multiple lines per request reduces network overhead.

In v2 OSS, `POST /api/v2/write?org=...&bucket=...` also processes synchronously. `204` means the entire batch was written. If the payload has syntax errors, field type mismatches, or invalid credentials, the client receives an error response and must handle it immediately.

**Do not equate "synchronous" with "backed up".** An ACK from OSS confirms the write operation per API/engine; it does not prove an offsite backup exists, a replica is in sync, or data can be recovered if a volume is deleted.

### 4.2. InfluxDB Cloud (TSM) — ACK can arrive before query visibility

Cloud TSM receives, validates, and queues the request. Once accepted into the queue, the API returns success; actual writing and data synchronization occur asynchronously. Therefore:

- An application may receive `204`, yet an immediate query does not see the point.
- If requests must be ordered, wait for the success response before sending the next request.
- If read-after-write is required, perform bounded query retries with appropriate backoff; do not re-write the point just because the first query did not see the data.

This behavior is documented for **InfluxDB Cloud (TSM)**; do not generalize it to all InfluxDB generation 3 Cloud products.

### 4.3. InfluxDB 3 Core — `no_sync` is a durability choice

The native endpoint `POST /api/v3/write_lp` has two modes:

| Parameter | Behavior | Trade-off |
|---|---|---|
| `no_sync=false` (default) | ACK after the WAL flushes to object store (default interval around 1 second) | Higher latency, lower risk of data loss on crash |
| `no_sync=true` | Validates, writes to WAL, then ACKs before persistence completes | Lower latency, higher risk of data loss if server crashes before WAL persists |

Default request example:

~~~bash
curl --include --request POST \
  'http://localhost:8181/api/v3/write_lp?db=sensor_lab&precision=second&no_sync=false' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600'
~~~

Early ACK example:

~~~bash
curl --include --request POST \
  'http://localhost:8181/api/v3/write_lp?db=sensor_lab&precision=second&no_sync=true' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600'
~~~

Do not enable `no_sync=true` just to make "the API faster" if the data represents production evidence, critical event transactions, or hard-to-recreate telemetry. Benchmark latency **and** test crash/restart scenarios, WAL/object store behavior, and replay capabilities before accepting the risk.

## 5. ACK, readability, and durability are distinct contracts

An endpoint may return success after different steps. Document the application contract clearly using this table:

| Confirmation level | Question | Example evidence |
|---|---|---|
| **Queued on client** | Has the producer handed off to the SDK/Telegraf? | Queue counter increments, client API accepts point |
| **Received by server** | Has the server authenticated the request and accepted it for processing? | HTTP `2xx` in async Cloud services |
| **Written per API** | Did the engine confirm the whole batch write succeeded? | `204` from v1/v2 OSS or default 3 Core |
| **Crossed published durability boundary** | What boundary has WAL/object storage reached? | InfluxDB 3 Core default waits for WAL flush to object store |
| **Queryable** | Does read-after-write see the point? | Query on same database/time range returns point |
| **Recoverable** | Is there a tested backup/replica and restore drill? | Backup report + independent restore drill |

Not every product exposes separate endpoints for each level. For example, `204` on InfluxDB Cloud (TSM) is a queue ACK, whereas `204` on InfluxDB OSS v2 confirms the entire batch was written. Same HTTP code, different contracts.

### 5.1. When is read-after-write needed?

Verify via query when:

- A new pipeline is deployed and needs a smoke test.
- An application needs to display data immediately after sending it to an eventually consistent service.
- Investigating data loss, schema conflicts, or timestamp precision issues.
- Migrating engines and needing source/target data reconciliation.

You do not need to re-query every point after every request in high-volume metric pipelines. Doing so multiplies query load and cost. Instead, use **sample verification**, ACK counters/metrics, windowed point-count checks, and periodic queries.

## 6. Synchronous writes from an application

Synchronous writes are useful when an application needs immediate feedback on whether a specific request succeeded or failed, or when operations must be serialized per device.

### 6.1. InfluxDB 2.x OSS — synchronous HTTP request

~~~bash
curl --include --request POST \
  'http://localhost:8086/api/v2/write?org=plant_lab&bucket=sensor_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5 1735689600000000000'
~~~

With InfluxDB OSS v2, HTTP `204` means the batch was written. If calling Cloud (TSM), the same endpoint has queue ACK semantics; do not use the OSS example to assume queries will immediately see data.

### 6.2. Python v2 client — `SYNCHRONOUS` mode

~~~python
import os
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS

url = os.environ["INFLUX_URL"]
token = os.environ["INFLUX_TOKEN"]
org = "plant_lab"
bucket = "sensor_lab"

with InfluxDBClient(url=url, token=token, org=org) as client:
    with client.write_api(write_options=SYNCHRONOUS) as write_api:
        point = (
            Point("factory_sensor")
            .tag("site", "hcm")
            .tag("device", "s17")
            .field("temperature_c", 28.6)
        )
        # Call blocks for HTTP result; with OSS v2, success confirms batch write.
        write_api.write(bucket=bucket, org=org, record=point)
        print("HTTP write completed according to target API")
~~~

This example uses the `influxdb-client` for InfluxDB 2.x. `SYNCHRONOUS` does not alter server semantics: if the target is Cloud TSM, the response still only confirms the request was queued.

### 6.3. When to choose sync?

Suitable when:

- Saving a small volume of event data where the application must handle errors immediately.
- Business logic requires the next request to run only after the previous request is ACKed.
- Critical data requires the default durability mode of InfluxDB 3 Core.
- One-off administrative tools that need concrete results and controlled retries.

Not suitable when tens of thousands of sensors send individual points over high network latency. If each request takes 20 ms and a producer sequentially sends 1,000 requests, cumulative wait time approaches 20 seconds (excluding server/serialization time); batching and concurrency are far more efficient.

## 7. Asynchronous writes via client-side batching

In batching mode, `write()` may only place the metric into a buffer. A background writer accumulates data by **point count** or **time**, sending requests later. The application must monitor callbacks and handle shutdown so the final batch is not abandoned.

### 7.1. Python v2 client — batching mode

~~~python
import os
from influxdb_client import InfluxDBClient, Point, WriteOptions

def on_success(conf, data):
    # Batch received a success response from target API.
    # Do not log tokens or sensitive payloads.
    print("batch acknowledged")

def on_error(conf, data, exception):
    # Log sanitized batch ID / count / error.
    print(f"batch failed: {type(exception).__name__}")

def on_retry(conf, data, exception):
    print(f"batch retry: {type(exception).__name__}")

with InfluxDBClient(
    url=os.environ["INFLUX_URL"],
    token=os.environ["INFLUX_TOKEN"],
    org="plant_lab",
) as client:
    options = WriteOptions(
        batch_size=500,
        flush_interval=1_000,   # milliseconds
        jitter_interval=200,
        retry_interval=5_000,
        max_retries=5,
    )
    with client.write_api(
        write_options=options,
        success_callback=on_success,
        error_callback=on_error,
        retry_callback=on_retry,
    ) as write_api:
        for device in range(100):
            point = (
                Point("factory_sensor")
                .tag("site", "hcm")
                .tag("device", f"s{device}")
                .field("temperature_c", 28.6)
            )
            # Only enqueues; not a server ACK yet.
            write_api.write(bucket="sensor_lab", record=point)

        # Request flush of pending batch; callbacks reflect the response.
        write_api.flush()
    # Context manager closes writer and waits for flush within client limits.
~~~

In the Python v2 client, batching is the default mode of `WriteApi`; `WriteOptions` controls `batch_size`, `flush_interval`, jitter, and retries. With batching, errors are not raised directly on each `write()` call as in synchronous mode; you must register callbacks and close the writer properly. Never ignore error callbacks simply because `write()` did not throw an exception.

### 7.2. Three meanings of "async" in the Python client

| Usage | Behavior | What to wait for |
|---|---|---|
| `write_api(write_options=SYNCHRONOUS)` | Request sent immediately on call | Return/exception of `write()` |
| Default `write_api()` (batching) | Queued and sent by batch/time window in background | Success/error callbacks and flush/close |
| `InfluxDBClientAsync` + `await write_api.write(...)` | HTTP I/O does not block event loop | Result of `await`; still depends on target API |

**Async I/O does not mean the server is eventually consistent.** `await` allows the program to wait for a network operation while letting the event loop run other tasks. When `await` finishes, the HTTP response still carries the specific contract of OSS/Cloud/Core.

## 8. Batching: balancing throughput, latency, and blast radius

Batching combines multiple line protocol lines into a single request:

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600000000000
factory_sensor,site=hcm,device=s18 temperature_c=29.1 1735689600000000000
factory_sensor,site=hn,device=s19 temperature_c=27.4 1735689600000000000
~~~

### 8.1. Impact of batch size and flush interval

| Parameter | Increasing value | Decreasing value |
|---|---|---|
| `batch_size` | Fewer HTTP requests, generally higher throughput; larger payloads and longer wait for the first point | Lower batching latency, but higher request overhead |
| `flush_interval` | Fewer flushes under low load; point wait time can increase | Points wait less; more small batches during low traffic |
| `jitter_interval` | Spreads flush times across multiple agents | Simultaneous flushes easily cause write spikes |
| `retry_interval` | Reduces aggressive retries, but increases recovery delay | Can trigger a retry storm before the server recovers |

Write optimization documentation recommends reference values by edition:

- InfluxDB 1.x: batches around **5,000–10,000 lines** are noted in documentation as a starting point.
- InfluxDB OSS 2.x: reference batch of **5,000 lines**.
- InfluxDB 3 Core: initial optimum around **10,000 line protocol lines or 10 MB, whichever comes first**.

These are benchmarking baselines, **not mandatory values**. Line protocol lines vary in length; a 5,000-line batch might be a few hundred KB or several MB. Measure p95 write latency, payload size, `413` errors, CPU, memory, and request rate to tune.

### 8.2. Estimating request rate

Suppose a producer generates **20,000 metrics/second** and the batch size is **5,000 metrics**:

\[
\text{requests/second}
\approx \frac{20.000}{5.000}
= 4.
\]

With a 1-second flush interval, this load normally fills the batch before the timer expires. If it only generates 100 metrics/second, the timer will flush smaller batches of fewer than 5,000. Thus, batch size and flush interval jointly determine request rate, latency, and the amount of data sitting in the buffer.

### 8.3. Large batches change error handling

- Larger payloads reduce overhead, but one schema error can reject many points (depending on endpoint).
- A timeout after the server finishes processing—but when the response is lost—leaves the client unsure whether the batch was written.
- Retrying an entire batch can re-send lines that already succeeded on the previous attempt.
- Log the batch ID, line count, time range, and status; avoid logging raw payloads containing sensitive data.

## 9. Buffering, retries, and backpressure with Telegraf

Telegraf collects via input plugins, transforms with processors/aggregators, and each output plugin maintains **its own buffer**. When a destination is unreachable, metrics wait in the buffer and are retried on subsequent flushes.

### 9.1. Common parameters

~~~toml
[agent]
  interval = "10s"
  flush_interval = "1s"
  metric_batch_size = 5000
  metric_buffer_limit = 100000

  # Telegraf versions supporting disk buffer:
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  database = "sensor_lab"
  token = "${INFLUXDB3_AUTH_TOKEN}"
  metric_batch_size = 5000
  metric_buffer_limit = 100000
~~~

This example shows the native `influxdb_v3` output for **InfluxDB 3 Core** and a Telegraf version that includes this plugin (current docs require Telegraf 1.38+). If targeting OSS v2, use `outputs.influxdb_v2`; for v1, use `outputs.influxdb`. Do not use `influxdb_v3` for a Cloud service just because the service name contains "v3"; verify the target API.

### 9.2. Memory buffer vs. disk buffer

| Mode | Behavior during disconnect | Operational risks |
|---|---|---|
| `memory` (default) | Holds metrics in RAM, retries on next flush | When buffer fills, Telegraf drops the oldest metrics to make room; restarts/stops lose buffered metrics |
| `disk` (supported versions; documented as experimental) | Each output writes buffer to a WAL in `buffer_directory`; sends remaining backlog after restart | Improves resilience, but buffer files can grow unbounded; disk space must be monitored |

**Disk buffer is not a database backup.** It is a queue of unsent data; if the volume is lost, full, or corrupted, metrics can still be lost. Keep the buffer directory on a persistent volume, monitor free space, and configure alert thresholds.

### 9.3. Calculating outage tolerance

If an output receives **10,000 metrics/second** and `metric_buffer_limit = 100,000`, the theoretical queue tolerance is:

\[
\text{outage tolerance}
= \frac{100.000}{10.000}
= 10\text{ seconds}.
\]

This estimate assumes a steady ingestion rate and excludes in-flight batches, filtered metrics, or drain rates after server recovery. If a 15-minute outage tolerance is required:

\[
10000\ \text{metrics/s}\times900\ \text{s}
=9.000.000\ \text{metrics}.
\]

That is the number of metrics to buffer **per output** at the assumed load. Verify actual RAM/disk capacity, bytes per metric, and recovery time. A full queue when input rate exceeds output drain rate causes data loss according to the buffer policy.

### 9.4. What is backpressure?

When the server is slow or rejecting writes, the backlog grows. The system needs an explicit policy:

- **Block/pause producer:** reduce upstream load if the input supports backpressure.
- **Spool to disk:** move the queue to disk to survive longer outages.
- **Drop oldest/newest:** only use when the business accepts sample loss and counts dropped items.
- **Sample/aggregate:** intentionally reduce data (e.g., keep 10-second raw data and 1-minute rollups) instead of letting buffers overflow and drop randomly.

Do not solve backlogs by increasing buffers indefinitely. If the sustainable throughput of the destination is lower than the generation rate, a larger queue only delays the point of data loss.

## 10. Retries, timeouts, and duplicate writes

### 10.1. Timeouts do not tell you whether the server wrote the data

Scenario:

1. Client sends a batch.
2. Server receives and writes the batch.
3. Server sends the response, but the network drops before the client receives it.
4. Client observes a timeout.

The client cannot tell from a timeout alone whether the request succeeded. Resending may cause duplicate writes. Discarding it may lose data if the first request never reached the server.

This is why we must distinguish:

- **At-most-once:** do not retry uncertain cases; points may be lost.
- **At-least-once:** retry until ACK; the same payload may be written multiple times.
- **Exactly-once:** requires identifiers, offsets/transactions/deduplication across the pipeline; a lone HTTP write ACK does not provide end-to-end exactly-once semantics.

### 10.2. Practical retry rules

| Error | Action |
|---|---|
| Network timeout / connection reset | Result unknown; record `UNKNOWN` state, query/reconcile, or retry using a source idempotency key |
| `429 Too Many Requests` | Respect `Retry-After` if present; reduce concurrency/rate, retry with backoff and jitter |
| `503 Service Unavailable` | Retry after server-suggested delay; keep batch in queue |
| Transient `5xx` | Bounded retry, exponential backoff + jitter; alert if retry budget is exceeded |
| `400 Bad Request` / schema conflict | Do not retry the entire batch infinitely; inspect rejected lines and fix data |
| `401/403` | Stop retrying quickly, report credential/permission error; do not blindly rotate tokens |
| `404` database/bucket | Check target resource/version/config; do not treat as a transient network error |
| `413 Payload Too Large` | Split into smaller batches; check body and proxy limits |

### 10.3. Stable timestamps and duplicate points

In InfluxDB, point identity is based on measurement/table + tag set + timestamp; resending the same payload with **the same identity and same field values** generally does not add a separate logical point. However, do not rely on this as an exactly-once transaction:

- Writing the same point with different values can replace/merge fields per engine rules; on InfluxDB 3 Core, do not assume "last write wins" for duplicate fields.
- Two producers writing to the same tag set/timestamp can cause data conflicts.
- If each retry generates a fresh `now()` timestamp, a single event becomes multiple points.
- Accumulation/counter operations should not rely on "writing +1" as an atomic increment.

**Good design:** assign a stable event time at the source, keep an event ID/sequence in the queue or business metadata, retry the exact same payload, and run reconciliation/dedup jobs when strong business guarantees are needed. InfluxDB is a time-series database, not a transactional message broker.

## 11. Write ordering and concurrency

A single batch preserves line order; across concurrent requests, the order in which the server receives or finishes processing may differ from producer generation order. For state events such as `started`, `paused`, `stopped`, ordering matters:

- If request ordering within a stream must be preserved, **wait for the ACK of the previous request before sending the next**, as recommended by the InfluxDB Cloud TSM and InfluxDB 3 Core APIs.
- If high throughput is needed, partition by `device_id`/entity, serialize within each partition, and allow concurrency across partitions.
- Store accurate event timestamps/sequences; do not infer order solely from line positions across concurrently sent batches.
- Query the latest state using the defined timestamp/sequence, handling late arrivals and duplicates.

| Model | Advantages | Trade-offs |
|---|---|---|
| One request at a time | Easy to reason about ordering, errors tie directly to requests | Low throughput, producer waits on latency |
| Multiple concurrent requests | Higher throughput, utilizes server better | Completion order not guaranteed, requires partitioning/sequencing |
| One batch with multiple events | Reduces request overhead, line order easy to control within batch | Large batches increase error blast radius and delay the first point |

## 12. Acknowledging a batch: HTTP codes and partial writes

### 12.1. Status codes cannot be interpreted separately from the endpoint

| HTTP | Common write meaning | Action |
|---|---|---|
| `204 No Content` | Success per endpoint contract | Record ACK and remove batch from queue; understand product-specific durability/visibility |
| Other `2xx` | Success per API/service | Check specific response contract; do not assume OSS/Cloud equivalence |
| `400 Bad Request` | Invalid line protocol, data type, or request | Read body and rejected lines; check for partial writes |
| `401 Unauthorized` | Missing/invalid token or auth | Fix secret/credentials; do not retry continuously |
| `403 Forbidden` | Token lacks permissions | Grant proper scope through admin workflow |
| `404 Not Found` | Database/bucket or route does not exist | Verify URL, resource names, and API version |
| `413 Payload Too Large` | Request exceeds size limit | Reduce batch size or compress if supported by endpoint |
| `429 Too Many Requests` | Rate limit/throttling | Backoff, reduce concurrency, and respect `Retry-After` |
| `500/503` | Server error or temporarily unavailable | Bounded retry, retain batch, and alert |

### 12.2. InfluxDB 3 Core native write API may accept part of a batch

With `POST /api/v3/write_lp`, `accept_partial=true` is the default:

- Valid lines can be written.
- Invalid lines are rejected.
- The server still returns `400 Bad Request` with a response body listing errors/line numbers.

Therefore, **400 does not always mean zero lines were written** on this endpoint. If the application wants the entire batch accepted or rejected as a unit, use `accept_partial=false`; when any line errors, the API rejects the entire batch.

Example schema conflict test in a **dedicated lab database**:

~~~bash
# First line declares temp as float; second line sends temp as string.
curl --include --request POST \
  'http://localhost:8181/api/v3/write_lp?db=ingest_lab&precision=second&accept_partial=true' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary $'sensor,device=s17 temp=28.6 1735689600\nsensor,device=s17 temp="hot" 1735689601'
~~~

With `accept_partial=true`, the float line is expected to be accepted, the string line rejected, and the response is `400` with partial write details. If repeated in a fresh database with `accept_partial=false`, the entire batch is rejected. **Never run this test in production** because valid lines may already be written.

In InfluxDB 2 OSS, the v2 API lacks the native v3 partial-write behavior: an invalid batch is rejected as a whole. When writing via the v2 compatibility endpoint on InfluxDB 3 Core, adhere to the v2 endpoint contract rather than assuming `/api/v3/write_lp` partial defaults.

## 13. Read-after-write and the acknowledgment problem

If an application needs to answer a user asking "is my data saved yet?", clearly define the business states:

~~~text
producer event
  |
  v
CLIENT_QUEUED
  |
  v
REQUEST_SENT
  |
  v
SERVER_ACKED
  |-- OSS v2: entire batch written per API
  |-- Cloud TSM: request queued
  |-- Core no_sync=true: ACK before WAL persistence completes
  |-- Core default: ACK after WAL flush to object store
  |
  v
QUERY_VERIFIED (if required by business logic)
  |
  v
BACKUP_VERIFIED (independent workflow)
~~~

Every request does not have to go through both query and backup steps. However, the application API must distinguish these levels if users or downstream workflows depend on them.

### 13.1. Query verification after ACK

With InfluxDB 3 Core, after receiving `204` in default mode, you can read back the recently written time range:

~~~sql
SELECT time, site, device, temperature_c
FROM factory_sensor
WHERE time >= now() - INTERVAL '10 minutes'
  AND site = 'hcm'
  AND device = 's17'
ORDER BY time DESC
LIMIT 10;
~~~

With Cloud TSM, if a query does not find the point immediately after `204`, it may be eventual consistency rather than a write failure. Retry the **query** with a bounded timeout; do not rush to retry the **write** with a new timestamp.

### 13.2. When is query verification enough?

A query returning the point proves the data is readable at that moment via the query endpoint. It does not prove:

- Data has been replicated to another region.
- Backups have completed and can be restored.
- Another writer will not overwrite/merge the point immediately afterward.
- Data will survive past retention or deletion policies.

To protect critical events, add backups/replication, auditing, and source reconciliation.

## 14. Practice: observing sync, batching, ACK, and errors

> **Environment:** InfluxDB 3 Core lab, `ingest_lab` database, valid token, `curl`, and `influxdb3` CLI. Do not run schema-error payloads or `no_sync=true` in production.

### Step 1 — Send a default synchronous point

~~~bash
curl --include --request POST \
  'http://localhost:8181/api/v3/write_lp?db=ingest_lab&precision=second&no_sync=false&accept_partial=false' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'factory_sensor,site=lab,device=s17 temperature_c=28.6 1735689600'
~~~

Record the request duration, HTTP status, and `cluster-uuid` response header. In default Core mode, `204` reflects a successful write after WAL flush per API semantics.

### Step 2 — Read back

~~~bash
influxdb3 query --database ingest_lab \
  "SELECT time, site, device, temperature_c
   FROM factory_sensor
   WHERE time = '2025-01-01T00:00:00Z'"
~~~

The timestamp in the example is an old illustrative date; if database retention no longer covers it, replace it with a current timestamp or omit the trailing timestamp in line protocol so the server assigns ingestion time. When omitting the timestamp, query by `now() - INTERVAL '10 minutes'`.

### Step 3 — Compare early ACK

In the lab, send a fresh point with `no_sync=true`, measure response latency, and verify readback. Query results do not substitute for durability guarantees; the goal is to observe the difference in **ACK timing**. Run additional restart/crash tests in a disposable environment if evaluating persistence risk.

### Step 4 — Compare batching with Telegraf

~~~toml
[agent]
  interval = "1s"
  flush_interval = "1s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  database = "ingest_lab"
  token = "${INFLUXDB3_AUTH_TOKEN}"
~~~

Observe:

- When metrics are collected versus when batches flush.
- Metrics per batch, request rate, and write latency.
- Buffered metric count when the server is temporarily stopped.
- After restarting the server, whether the buffer drains faster or slower than new metric arrival.

To test disk buffering, use a supported Telegraf version and a persistent volume for `buffer_directory`; do not intentionally fill the host's root disk.

### Step 5 — Interpret statuses and decide actions

| Result | Conclusion | Action |
|---|---|---|
| `204`, query sees point | Written and readable | Complete per selected confirmation level |
| `204`, query misses point on Cloud TSM | Request likely queued, query not yet eventually consistent | Bounded query retry |
| `400` with v3 partial write | Some lines succeeded and some were rejected | Parse line by line; resend only lines needing fixes |
| `400` with `accept_partial=false` | Entire batch rejected | Fix payload and resend |
| Timeout, no response | Status unknown | Reconcile/identify batch; retry per policy |
| `401/403` | Auth/permission error | Stop retrying, fix credentials |
| `429/503` | Server requested throttling or temporarily unavailable | Backoff, reduce concurrency, retain queue |

## 15. Designing delivery policies for metrics and events

Not all data types require the same level of guarantee:

| Data type | Suggested target | Strategy |
|---|---|---|
| CPU/memory sampled every 10 seconds | Tolerates small sample loss during short outages | Batching, buffering, metered drop policy; rollup to reduce load |
| Sensor telemetry for maintenance | Minimize data loss during network outages | Disk buffer, retry/backoff, preserve event timestamps, monitor queue |
| Safety alert events | Cannot treat queue ACK as durable storage | Appropriate sync/durability mode, ACK verification, audit, and backup/replication per SLO |
| Billing/transaction counting events | Needs deduplication and reconciliation | Durable source queue + offset/event ID + business-layer dedup/ledger; do not rely solely on HTTP retries |
| Temporary debug data | Prioritize throughput, accept controlled loss | Async/batching, short TTL, bounded budget |

**Exactly-once is not achieved simply by setting `batch_size=1` or waiting for HTTP `204`.** You must examine the entire pipeline from source, queue, retry, write endpoint, and storage through to downstream consumers.

## 16. Essential monitoring metrics

### 16.1. On producer / Telegraf / SDK

- `metrics_generated_total`, `metrics_enqueued_total`, `metrics_dropped_total`.
- Queue depth, buffer bytes, age of the oldest metric in the queue.
- Actual batch size, flush count, flush latency.
- HTTP request counts by status code; retries, retry delays, timeouts.
- Success/error callback counts; time from enqueue to callback.
- Disk buffer utilization, free space, and buffer limit breach counts.

### 16.2. On InfluxDB and query layer

- Accepted/rejected write points, partial writes, schema conflicts.
- Request latency p50/p95/p99, throughput in points/s and bytes/s.
- `429`, `413`, `5xx`, WAL/object-store flush latency, and persistence errors.
- Time from write ACK to query visibility (especially Cloud eventual consistency).
- Query errors/timeouts and missing point counts reconciled against sources.
- Backup success, restore tests, and actual RPO intervals.

### 16.3. Defining SLOs by exact milestones

Example specification:

~~~text
SLO ingest:
  99.9% of batches receive server ACK within <= 2 seconds

SLO visibility:
  99.9% of points are query-visible within <= 10 seconds after event time

SLO loss:
  metrics_dropped_total = 0 under normal operating conditions

SLO recovery:
  queue backlog after outage drains within <= 15 minutes
~~~

These are **sample SLOs**, not defaults or guarantees from InfluxDB. Define clearly whether measurement starts from event time, enqueue, or request start; otherwise, two dashboards may both report "write latency" while measuring completely different segments.

## 17. Self-assessment questions and exercises

### Exercise 1 — HTTP 204 on Cloud TSM

An application sends `POST /api/v2/write`, receives `204`, and an immediate query finds no points. Should it resend the batch with a new timestamp?

**Answer:** No. On Cloud TSM, `204` may only confirm the data was validated and queued; writes are asynchronous and eventually consistent. Retry the query with bounded backoff/timeout and check rejected-write logs if still missing. Do not generate new timestamps as that can create duplicate events.

### Exercise 2 — Python batching

`write_api.write()` throws no error, yet data has not appeared. Why?

**Answer:** Default batching `WriteApi` may only enqueue the metric; batches are sent only when `batch_size` is reached, `flush_interval` elapses, or flush/close is called. You must use success/error/retry callbacks and ensure proper closing. Background errors do not necessarily surface immediately on the `write()` line.

### Exercise 3 — InfluxDB 3 Core `no_sync`

A team enables `no_sync=true` to cut latency from 15 ms to 2 ms and reports all requests as durable. What is wrong?

**Answer:** Early ACK occurs before WAL persistence finishes. If the server crashes before the WAL is persisted, data loss is possible. Treat early ACK as a separate status level rather than a durable commit; evaluate risks and keep the default for critical data.

### Exercise 4 — Batch v3 returns 400

A batch has 1,000 lines, and the v3 API returns `400` with `accept_partial=true`. Can you discard the whole batch or retry it as-is?

**Answer:** No. `accept_partial=true` may have already written the valid lines; parse the response to find which lines were rejected, fix them, and resend only what is needed per deduplication policy. If you want all-or-nothing per submission, use `accept_partial=false` from the start.

### Exercise 5 — Buffer sizing

Telegraf receives 2,000 metrics/s; a 5-minute outage tolerance is required. Theoretically, how many metrics must the buffer hold for one output?

**Answer:**

~~~text
2,000 metrics/s * 300 s = 600,000 metrics
~~~

This excludes safety margins, in-flight batches, byte capacity, and drain time. Measure bytes/metric and verify disk/RAM before finalizing configuration.

### Exercise 6 — Event ordering

A device sends `started` and `stopped` via two concurrent HTTP requests. Why can you not assume `stopped` is always the final state?

**Answer:** Requests may arrive/complete out of order. Serialize per device or use explicit sequences/event times, wait for ACKs when request ordering must be guaranteed, and query according to defined state rules.

## 18. Official reference documentation

1. [InfluxDB 1.x — Write API, HTTP responses, and precision](https://docs.influxdata.com/influxdb/v1/api/write/).
2. [InfluxDB OSS v2 — Write API: synchronous OSS and asynchronous Cloud TSM](https://docs.influxdata.com/influxdb/v2/api/write/).
3. [InfluxDB OSS v2 — Troubleshoot write errors and HTTP status](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
4. [InfluxDB Python client — Synchronous `WriteApi`](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/python/).
5. [InfluxDB Python client — Batching, callbacks, retry, and async API](https://github.com/influxdata/influxdb-client-python).
6. [InfluxDB 3 Core — Native `write_lp` API, `no_sync`, and partial writes](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
7. [InfluxDB 3 Core — CLI `influxdb3 write`, `--no-sync`, and precision](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/).
8. [InfluxDB 3 Core — Troubleshoot write responses, `503 Retry-After`](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).
9. [InfluxDB 3 Core — Optimize writes, batching, and gzip](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
10. [Telegraf — Data pipeline, batching, flushing, retries, and buffer strategy](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/).
11. [Telegraf — Common plugin options, `metric_batch_size`, and `metric_buffer_limit`](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/).

**Key takeaway:** Synchronous writes give the application immediate request results on the calling thread; asynchronous writes boost throughput and decouple producers from network latency. However, you can only report "success" when you know **which milestone you mean**: enqueue, server ACK, WAL persistence, query visibility, or backup. Design delivery policies around data value, read the exact API contract for your InfluxDB version, and monitor backlogs/retries/rejected writes so speed does not turn into silent data loss.
