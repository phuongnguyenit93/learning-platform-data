# Bounded Retries, Exponential Backoff, and Jitter

> **Chapter:** Data Ingestion  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Focus:** Designing retries for metrics, sensor, and event ingestion pipelines: bounding attempt count and duration, exponential backoff, jitter, error classification, partial batch handling, buffering, and preventing accidental data corruption when requests are resent. Examples distinguish **InfluxDB 2.x, InfluxDB 3 Core, and Telegraf** per each product's documentation.

## 1. Why do retries need bounds?

An IoT gateway sends 500 measurement points every 10 seconds to InfluxDB. For a few minutes, the local network glitches or the server is flushing data; write requests time out. If the client retries immediately and continuously, request volume surges right when the system is already overloaded. A minor transient glitch turns into a **retry storm**: multiple clients resend simultaneously, saturating connections and CPU, lengthening queues, and preventing server recovery.

Retries are necessary because timeouts, connection resets, and certain server errors are transient. However, **unlimited or unpaced retries** cause severe problems:

- **Amplifying load while the server degrades:** one original request can turn into dozens of new requests.
- **Synchronized write spikes:** thousands of gateways rebooting or reconnecting together resend at the exact same moment.
- **Starving fresh data:** old batches monopolize connections, memory, and buffer space.
- **Duplicate or out-of-order writes:** the client does not know whether the server ingested the batch before the connection dropped.
- **Masking config errors:** invalid tokens, nonexistent databases, or broken schemas never heal through retries.

A sound retry policy must answer five questions: **which errors are retryable**, **at most how many times**, **how long to wait between attempts**, **where data goes once the budget runs out**, and **how to resend without unintended side effects**.

After this lesson, learners can design bounded retries for InfluxDB write APIs; calculate waits with exponential backoff and jitter; separate transient faults from data/permission errors; understand partial writes in InfluxDB 3 Core; and size Telegraf buffers for target outage durations.

## 2. Ingestion flow and where retry ownership lives

A typical pipeline:

```mermaid
flowchart LR
  A["Sensor / App / Host"] --> B["Collector / Gateway / Telegraf"]
  B --> C["Queue or output buffer"]
  C --> D["HTTP write client"]
  D --> E["InfluxDB API"]
  E --> F["WAL / storage"]
  D -->|Timeout / 429 / 5xx| G["Retry policy"]
  G -->|Retryable, within budget| D
  G -->|Budget exhausted| H["Durable queue / DLQ / alert"]
  E -->|4xx data/auth error| H
```

Retry logic may reside in:

1. **Application/gateway client:** controls requests, deadlines, error codes, batching, and business retry policies.
2. **Message queue/stream consumer:** retains unacknowledged messages, retries on schedule, or routes to a dead-letter queue (DLQ).
3. **Telegraf output:** each output holds its own buffer, keeps metrics on write failure, and retries on the next flush.
4. **HTTP/client library:** some libraries have built-in retries; check documentation for your exact language and version.

**Pick one layer to own retries per hop.** If the application retries 5 times, the SDK retries 4 times, and a proxy retries 3 times, a single fault can generate `5 × 4 × 3 = 60` transmissions. Disable overlapping retries or enforce an aggregate retry budget to avoid unintended multiplication.

Retries do not replace durable buffering. If data must survive extended outages, persist it to a disk-backed queue or buffer before sending. When retry budgets exhaust, data must be **retained for follow-up**, never silently dropped.

## 3. Classifying errors before retrying

Not every failed response represents a transient error. A practical policy classifies by **HTTP status + body + endpoint/edition context**:

| Condition | Retry? | Action |
| --- | --- | --- |
| Transient DNS error, connection reset/refused, timeout, socket closed before response | Usually yes, bounded | Use backoff+jitter; if uncertain whether server received it, resend payload with stable timestamps |
| HTTP **408 Request Timeout** | Usually yes | Wait with backoff; shrink batch/concurrency if recurring |
| HTTP **429 Too Many Requests** | Yes, honor `Retry-After` if present | Slow down, apply jitter, avoid bursting immediately once wait expires |
| HTTP **500/502/503/504** | Usually yes, bounded | Read body/headers; on `503` honor `Retry-After` |
| HTTP **400 Bad Request** due to line protocol/type/schema | Do not retry unchanged payload | Route failing lines for repair; note partial writes in v3 `write_lp` |
| HTTP **401/403** | Do not retry continuously | Check token, scope/permissions, headers, and secret expiry |
| HTTP **404** | Do not retry continuously | Check URL, database/bucket, organization, or route |
| HTTP **413 Request Entity Too Large** | Do not resend identical batch | Split batch smaller, check request size limits |
| HTTP **422** due to schema/resource limits | Do not retry verbatim | Fix schema or configuration, then replay valid subset |
| Parse / field type conflict errors | Do not retry verbatim | Fix data type or serializer; preserve failing lines for investigation |
| Local system faults: out of memory/disk, full queue, stopped worker | Do not fix via tight retries | Apply backpressure, stop intake cleanly, free resources, or alert |

### 3.1. Error codes depend on InfluxDB version

**InfluxDB OSS 2.x — `POST /api/v2/write`:**

- OSS docs state the server validates and processes writes synchronously; if all points succeed it returns HTTP 2xx, and on error the response identifies the first failing line.
- **InfluxDB Cloud (TSM)** enforces service limits and may return **429** with `Retry-After` for self-recovering quotas; API docs note **OSS does not return 429** for this Cloud quota scenario.
- **503 Service Unavailable** can signal the server is temporarily refusing writes; if `Retry-After` is present, treat it as the minimum wait.

**InfluxDB 3 Core — `POST /api/v3/write_lp`:**

- **204 No Content:** batch ingested successfully.
- **400 Bad Request:** part or all lines rejected; response body details failing lines. By default `accept_partial=true`: valid lines may **already be written** while invalid lines are rejected. With `accept_partial=false`, the whole batch is rejected.
- **401/403/404:** authentication/permission/resource errors requiring config fixes.
- **413:** request too large; split batch.
- **422:** may indicate schema/resource limits; retrying unchanged fails.
- **503:** server temporarily unavailable for writes; read `Retry-After`.
- In **InfluxDB 3 Core 3.12+**, when the write buffer hits its configured limit, the server returns **429** reporting a full WAL buffer and asking to retry after a short delay. This is retryable; reduce write rate and monitor flush health.

**v1/v2 compatibility APIs on InfluxDB 3:** `/write` and `/api/v2/write` are **all-or-nothing** on invalid lines; the `accept_partial` parameter does not enable partial writes on them. When batches need partial acceptance and per-line rejection details, use the native `/api/v3/write_lp` endpoint and handle responses properly.

Never copy an error table from Cloud, OSS 2.x, or Core 3.x and apply it blindly across all products. The same status code can stem from Cloud quotas, WAL limits, or distinct server settings.

### 3.2. Distinguishing no-response errors from server responses

When a client times out, two possibilities exist:

1. The request never reached the server or dropped before processing.
2. The server received and wrote the data, but the response was lost or arrived after the client deadline.

Therefore, a timeout is an **ambiguous outcome**, not proof that "nothing was written". Retry design must account for replay and point identity (section 7). For explicit HTTP responses like `401` or `400`, never treat them like timeouts and resend indefinitely.

## 4. Exponential backoff: progressively increasing wait times

**Exponential backoff** widens wait intervals after each failed attempt. Let:

- `B`: *base delay*.
- `C`: *maximum delay/cap*.
- `n`: retry index, starting at 1 after the initial send.

Uncapped-jitter delay:

```text
D(n) = min(C, B × 2^(n - 1))
```

Example with `B = 500 ms`, `C = 8 s`:

| Attempt | Role | Wait after previous send |
| ---: | --- | ---: |
| 1 | Initial send | 0 |
| 2 | Retry 1 | 0.5 seconds |
| 3 | Retry 2 | 1 second |
| 4 | Retry 3 | 2 seconds |
| 5 | Retry 4 | 4 seconds |
| 6 | Retry 5 | 8 seconds (cap reached) |
| 7 | Retry 6 | 8 seconds (stops growing) |

Backoff slows retries during sustained faults, yet **is insufficient to stop thousands of clients from sending together**. If every gateway restarts at once and follows `0.5 s → 1 s → 2 s`, they still fire synchronized waves. You need **jitter**.

### 4.1. What is jitter?

**Jitter** injects randomness into wait times so clients desynchronize retries. One common approach is **full jitter**:

```text
ceiling(n) = min(C, B × 2^(n - 1))
wait(n)    = random(0, ceiling(n))
```

`random(0, x)` picks a random duration between 0 and `x`. For `B=500 ms`, `C=8 s`, retry windows are:

| Retry | Full jitter window | Example if random returns 0.5 |
| ---: | ---: | ---: |
| 1 | 0–0.5 s | 0.25 s |
| 2 | 0–1 s | 0.5 s |
| 3 | 0–2 s | 1 s |
| 4 | 0–4 s | 2 s |
| 5 | 0–8 s | 4 s |

Values in the last column illustrate just one sample draw; other runs follow different schedules. With full jitter, **not every retry waits exactly half the window**. This cuts the odds of multiple clients converging on the same instant.

### 4.2. Common jitter strategies

| Strategy | Illustrative formula | Characteristics |
| --- | --- | --- |
| Full jitter | `random(0, D(n))` | Wide spread, strongly breaks synchronization; lower average wait than pure backoff |
| Equal jitter | `D(n)/2 + random(0, D(n)/2)` | Always waits at least half the window; narrower spread |
| Decorrelated jitter | Randomized based on prior wait, capped | Useful in some distributed clients; requires tracking prior wait state |

Pick **one explicit strategy**, set a cap, and measure behavior under heavy load. Avoid stacking multiple jitter layers unnecessarily; that can blow deadlines or make response times erratic.

### 4.3. Honoring `Retry-After`

When the server returns `Retry-After`, the value may be **seconds** or an **HTTP-date**. Parse the header properly, verify system clocks, and treat it as a **minimum delay before resending**. One way to apply it:

```text
backoff = full_jitter_delay(...)
server_minimum = parse_retry_after(response)
wait = max(backoff, server_minimum) + small_positive_jitter
```

Never retry earlier than the server requested. If `Retry-After` exceeds the request's deadline or budget, **return the batch to the queue for later processing** instead of ignoring the header and retrying right away. If no header is provided, use the client's backoff schedule.

### 4.4. Bounding both attempt count and total duration

**Max attempts** and **total deadline** are two distinct bounds:

- `max_attempts = 5` normally includes **the initial send**: one original send plus up to four retries.
- `deadline = 30 s` caps total wait and processing time. If the next retry would exceed the deadline, abort the current request and hand the batch to a queue/another worker.
- `max_delay = 8 s` caps a single wait; it does not mean total retry time stays under 8 seconds.

An example starting policy might be `max_attempts=5`, `base_delay=500ms`, `max_delay=8s`, `total_deadline=30s`. These are **illustrative benchmark numbers**, not defaults recommended by InfluxDB for all workloads. Tune values to match latency SLAs, generation rates, queue capacity, and required outage survival.

## 5. Bounded retry algorithm

A safe retry loop follows these steps:

1. Record the start time and attempt count; each request has an **overall deadline**.
2. Send the batch; if wholly successful, mark the batch acknowledged.
3. On error, classify by status/body/endpoint. For permanent errors, route to data repair or DLQ.
4. For transient errors, check remaining attempts; compute backoff + jitter and read `Retry-After`.
5. If enough time budget remains, sleep and resend **the same batch with stable timestamps**.
6. If budget is exhausted, save the batch and error metadata to a queue/DLQ or alert operations. Never silently drop the batch.

### 5.1. Pseudocode

```text
started_at = monotonic_clock()
attempt = 0

while attempt < max_attempts:
    if monotonic_clock() >= deadline:
        defer_to_durable_queue(batch, reason="deadline_exceeded")
        stop

    attempt += 1
    response = send(batch)

    if response.is_full_success:
        acknowledge(batch)
        stop

    if response.is_partial_write:
        accepted = response.accepted_lines
        rejected = response.rejected_lines
        acknowledge_only(accepted)
        send_to_repair_or_retry_queue(rejected)
        stop

    if not is_transient(response):
        send_to_dead_letter_queue(batch, response)
        stop

    if attempt == max_attempts:
        defer_to_durable_queue(batch, reason="attempts_exhausted")
        stop

    delay = full_jitter(base_delay, cap, attempt)
    delay = max(delay, response.retry_after_if_present)

    if monotonic_clock() + delay >= deadline:
        defer_to_durable_queue(batch, reason="deadline_exhausted")
        stop

    sleep(delay)
```

This is **pseudocode**, not a built-in InfluxDB API. `acknowledge_only` confirms only lines accepted by the server; never apply it when an endpoint returns an all-or-nothing result. `monotonic_clock` measures the deadline because wall clocks may jump during NTP adjustments; measurement point timestamps remain separate business data.

### 5.2. JavaScript helper example

The following assumes `sendBatch` throws errors carrying `status`, `headers`, and body, while `isRetryable` and `parseRetryAfterMs` are implemented per endpoint by the application:

```javascript
const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));

function fullJitterMs(retryNumber, baseMs, capMs, random = Math.random) {
  const ceiling = Math.min(capMs, baseMs * (2 ** (retryNumber - 1)));
  return Math.floor(random() * ceiling);
}

async function writeWithRetry(sendBatch, batch, options) {
  const {
    maxAttempts = 5,       // includes the first request
    baseMs = 500,
    capMs = 8000,
    deadlineMs = 30000,
    isRetryable,
    parseRetryAfterMs,
  } = options;

  const started = Date.now();
  let lastError;

  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    try {
      return await sendBatch(batch);
    } catch (error) {
      lastError = error;

      if (!isRetryable(error) || attempt === maxAttempts) {
        throw error;
      }

      const backoff = fullJitterMs(attempt, baseMs, capMs);
      const serverWait = parseRetryAfterMs(error);
      const delay = serverWait == null
        ? backoff
        : Math.max(backoff, serverWait) + Math.floor(Math.random() * 250);

      if (Date.now() - started + delay >= deadlineMs) {
        throw new Error("Retry deadline exhausted", { cause: lastError });
      }

      await sleep(delay);
    }
  }

  throw lastError;
}
```

**Additions needed before production:** `sendBatch` must enforce a per-request timeout; `isRetryable` must distinguish partial write errors from transient faults; `parseRetryAfterMs` must handle both numeric seconds and HTTP-dates; once the deadline expires, the caller must **persist the batch into a durable queue**. The helper only throws when exhausted rather than queuing itself. Where clocks may step, replace deadline tracking with the runtime's monotonic clock.

## 6. Batching and partial writes: never blindly resend everything

Batching cuts HTTP overhead, yet a single batch can hold points of mixed validity. **Partial write behavior differs by endpoint**:

| Endpoint / product | When one line in a batch is invalid | Correct retry behavior |
| --- | --- | --- |
| InfluxDB OSS 2.x `/api/v2/write` | OSS processes synchronously; if a batch fails, response identifies the first failing line | Check response and repair bad lines; do not endlessly retry unfixed batches |
| InfluxDB 3 Core `/api/v3/write_lp`, default `accept_partial=true` | Valid lines are written; invalid lines rejected; `400` response details rejected lines (up to response limit) | Retain/route **only rejected lines** to repair and retry |
| InfluxDB 3 Core `/api/v3/write_lp`, `accept_partial=false` | Entire batch rejected on any error | After fixing, resend whole batch since zero lines were written |
| InfluxDB 3 Core `/api/v2/write` or `/write` compatibility | All-or-nothing; any error stops whole batch; `accept_partial` ignored | Fix batch and resend whole batch |

### 6.1. Why can retrying an entire batch create duplicates?

Suppose a 100-line batch hits `/api/v3/write_lp` with default `accept_partial=true`. The server writes 98 lines, rejects 2 for field type errors, and returns **400 partial write**. If the client treats every 400 as "nothing written" and resends all 100 lines, 98 valid lines are sent twice. In InfluxDB 3 Core, rewriting duplicate points has limitations around resolving conflicting field values on identical keys (section 7); never rely on overwrite semantics to cover sloppy retry logic.

Standard handling:

1. Read the 400 body and identify rejected lines.
2. Confirm whether the endpoint uses **partial write** or **all-or-nothing**.
3. Mark confirmed lines as written; isolate failing lines with their error reasons.
4. Repair the data or schema, then resend only the fixed valid subset.

### 6.2. Splitting batches on 413

HTTP `413 Request Entity Too Large` cannot be solved by resending the same payload. If a batch has `N` lines, split it smaller (e.g., halves) and send within known size limits. Preserve ordering/metadata, never split a Line Protocol line mid-record, and track which subsets succeeded. If the server still returns 413, shrink further or fix server/proxy limits; never repeat the same payload size.

Oversized batches also widen the blast radius of a single data error, increase lines requiring analysis, and make response times erratic. Tune batch sizes experimentally against point width, compression, latency, and real throughput.

## 7. Is resending safe? Timestamps, duplicate points, and idempotency

**Idempotency** means repeating the same operation causes no unintended extra side effects. With InfluxDB, this depends on **table/measurement, tag set, timestamp, and field set**, not merely the HTTP method.

### 7.1. Preserve timestamps across retries

Line protocol permits omitting the timestamp, letting the receiving server assign UTC system time. For a sensor, if each retry rebuilds a payload **without a timestamp**, the server can attach a new time on every attempt. One measurement sent three times turns into three separate points.

Example **unsuitable for retrying a measurement emitted at a source**:

```text
sensor_temp,device_id=p07 temperature_c=38.4
```

If resent several seconds later, server-assigned timestamps differ. Instead, the source/gateway stamps the observation time and keeps it intact in the queue:

```text
sensor_temp,device_id=p07 temperature_c=38.4 1735689600000000000
```

Every retry of the **same observation** reuses that exact payload, tag set, and timestamp. Timestamp units must match endpoint/client precision. Never mint fresh timestamps on retry.

### 7.2. Duplicate point rules differ across generations

| Version | Point identity | On writing the same identity |
| --- | --- | --- |
| InfluxDB 1.x/2.x (TSM) | Measurement + tag set + timestamp | Old/new field sets merge; for matching field keys, the later write overwrites the older value per 1.x/2.x docs |
| InfluxDB 3 Core | Table + tag set + timestamp | Field sets merge; if two writes supply **the same field** with different values, which value survives is **not guaranteed** |

With InfluxDB 3 Core, **never use duplicate overwrites to maintain latest state**. Snapshots, flushes, compactions, and ingest nodes can yield outcomes out of the order the app expects. Use an **append-only** pattern: each state change is a new point with a fresh timestamp; to inspect latest state, query ordered by time. In 1.x/2.x, duplicate overwrite semantics are deterministic, yet timestamps and field sets must still stay accurate for repeatable retries.

### 7.3. An `event_id` field does not automatically create a unique key

In InfluxDB, an `event_id` written as a **field** does not alter point identity. Given the same table, tag set, and timestamp, two events with different `event_id` values still collide as duplicate points. Promoting event ID to a tag differentiates identities, but you must evaluate tag cardinality, key sizes, and query patterns; it still does not replace queue-layer idempotency.

For events requiring exact counting:

- Store event IDs and offsets/sequences at the source or message queue.
- Consumers ACK messages only after writes succeed under endpoint semantics.
- Maintain a dedup store or pipeline idempotency when ensuring each event applies once.
- Record stable event timestamps, keeping event time distinct from ingest time.
- Never treat InfluxDB as a unique constraint store on an `event_id` field.

### 7.4. Ambiguous timeouts: replay the same payload, never regenerate the reading

Suppose a client sends a batch and times out. Handle it as follows:

1. **Never re-sample metrics from the source** if doing so alters timestamps or values; reuse the saved batch.
2. Keep precision, measurement/table, tags, fields, and timestamps intact.
3. If the endpoint reports partial writes, replay only rejected lines after fixing the cause.
4. On InfluxDB 3 Core, avoid competing batches writing different values to the same key and field; emit new timestamped points for state changes.

### 7.5. Write confirmation and durability in InfluxDB 3 Core

By default, InfluxDB 3 Core waits for data to flush from the WAL to object storage before confirming a write. `no_sync=true` responds early before WAL persistence finishes; it lowers latency at the risk of data loss if the server crashes before data persists. For irreplaceable data, **do not enable `no_sync` merely to reduce timeouts**. Distinguish `204` from the durability level your application requires and verify configured write options.

## 8. Configuring Telegraf: retries, buffers, and jitter

Telegraf has its own delivery mechanics: each output holds a buffer, sends batches per `metric_batch_size`/`flush_interval`, and retries failed batches on the next flush. Reference config for **Telegraf 1.38+ writing to InfluxDB 3 Core**:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  flush_jitter = "3s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  buffer_strategy = "disk"
  buffer_directory = "C:/ProgramData/telegraf/buffer"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "ops_metrics"
```

This is a **lab/starting configuration example**, not production sizing. The buffer directory must grant write access to the Telegraf service account, hold sufficient disk capacity, and be monitored. When the server uses TLS, configure proper CA/certificates; never disable TLS validation just to make retries pass.

For **InfluxDB OSS 2.x**, choose `[[outputs.influxdb_v2]]` and configure `organization`, `bucket`, and `token` instead of v3's `database`. Always match the output plugin to the server version; never copy v3 configs directly onto 2.x.

### 8.1. Telegraf `flush_jitter` is not exponential backoff

`flush_jitter = "3s"` shifts flush schedules randomly so agents do not fire at once. It is **jitter on periodic flush intervals**, not an increasing per-failure backoff schedule. For example, if 5,000 Telegraf agents flush every 10 seconds, jitter spreads out normal waves, yet during sustained server errors Telegraf still retries via its buffer and flush cycle.

Similarly, `startup_error_behavior = "retry"` (where supported) tells Telegraf to retry plugin initialization every gather/write cycle; do not describe it as capped exponential backoff.

### 8.2. Memory vs. disk buffers

| Strategy | Advantages | Risks / limitations |
| --- | --- | --- |
| `memory` (default) | Fast, no separate volume required | Buffer lost when Telegraf stops; when full, drops oldest metrics |
| `disk` | Persists each output's buffer to WAL in `buffer_directory`; resumes flushing after restart | Disk usage can grow unbounded; monitor volume capacity and backlog rate |

When buffers fill, Telegraf **drops the oldest metrics to make room for new ones**. Thus, buffers alone do not equal absolute delivery guarantees. To survive longer outages, size buffers deliberately, enable disk buffers, use durable queues, or throttle input rates; configure alerts for rising buffers and dropped metrics.

Under `buffer_strategy = "disk"`, Telegraf writes each output's buffer to a write-ahead log inside `buffer_directory`; entries are cleared once writes succeed. Upon restart, Telegraf prioritizes flushing existing disk entries before sending new metrics. Current documentation notes disk buffers **do not cap disk usage automatically**. Therefore:

- Monitor `buffer_directory` usage and growth rate.
- Alert on low free space and estimated backlog age.
- Never place buffers on temporary volumes or storage wiped on restart.
- Plan for disk-full events: apply backpressure, expand storage, divert to another queue, or stop collection cleanly.
- Test Telegraf restarts in a lab and confirm backlogs drain before trusting the setup.

### 8.3. Startup retries differ from write-failure retries

Depending on the plugin, `startup_error_behavior` controls how Telegraf handles plugin initialization failures:

| Value | Behavior |
| --- | --- |
| `error` | Default; Telegraf exits if the plugin fails to start |
| `ignore` | Disables the failing plugin and continues running others |
| `retry` | Retries initializing the plugin every gather/write cycle until it succeeds |
| `probe` | Probes if supported by the plugin; if unsupported, behaves like `ignore` |

`startup_error_behavior = "retry"` does not imply exponential backoff by attempt count; docs describe retrying on each gather/write interval. Distinguish **plugin startup failures** from **output batch write failures** when designing monitoring.

### 8.4. Estimating buffer outage horizon

Suppose an output receives `R = 200 metrics/second`, with `metric_buffer_limit = 10,000 metrics`. Ignoring batch variance, how long the buffer holds data is roughly:

```text
buffer_horizon ≈ metric_buffer_limit / incoming_rate
               ≈ 10,000 / 200
               ≈ 50 seconds
```

This is a simple estimate. Multi-field metrics alter bytes/metric; multiple outputs maintain independent buffers; input bursts or partial flushes shift actual duration. Surviving a 30-minute outage at 200 metrics/second requires far more than 10,000 metrics—roughly `200 × 1,800 = 360,000 metrics` (before headroom), or a separate durable queue/buffer.

Never raise buffers arbitrarily without measuring RAM/disk budgets. With disk buffers, practical bounds depend on volume capacity, operational policy, and post-recovery drain speed.

## 9. Designing production retries for InfluxDB pipelines

A production policy requires more than a backoff formula. Combine retries, rate limiting, concurrency, queuing, batching, timestamps, and monitoring.

### 9.1. Decision patterns

| Condition | Client retry | Parallel action |
| --- | --- | --- |
| Network timeout/reset, server 503 | Backoff + full jitter, bounded attempts and deadline | Keep batch; cut concurrency if multiple requests time out together |
| 429 from rate limit or full WAL buffer | Honor `Retry-After`; retry after server delay | Throttle send rate, monitor queue and WAL/flush health |
| 400 partial write on `/api/v3/write_lp` | Do not retry entire batch | Confirm accepted lines, fix and replay only rejected lines |
| 400 on all-or-nothing endpoint | Do not retry until repaired | Fix invalid lines; resend whole batch only once valid |
| 401/403 | Stop retrying | Alert on token/permission misconfiguration; update secret |
| 413 | Do not resend unchanged payload | Split into smaller batches; track subset states |
| Attempts/deadline exhausted | Stop tight retries | Move to durable queue/DLQ, alert on backlog |
| Queue/buffer threshold breached | Avoid adding tight retries | Apply backpressure, rate-limit inputs, or pause consumers |

### 9.2. Circuit breakers and concurrency limits

If failure rates exceed a windowed threshold, a **circuit breaker** can trip open: pausing new requests briefly, holding data in queues, and allowing only limited probe requests to test recovery. Once probes succeed, transition through half-open to closed. This prevents all workers from hammering a broken server.

Pair with:

- **Concurrency limit:** cap concurrent in-flight requests; never scale worker count unbounded with backlog.
- **Rate limiter / token bucket:** cap points/bytes per second, smoothing bursts to stay within server capacity.
- **Backpressure:** when queues near saturation, slow intake from upstream or signal upstream callers to throttle.
- **Batch sizing:** large enough to amortize HTTP overhead yet small enough to limit blast radius and processing latency.
- **Retry budget:** cap total ratio of retry requests to original requests; when exhausted, prioritize buffering and load shedding over more attempts.

### 9.3. Avoid multiplying retries across layers

For example, suppose a gateway has:

- HTTP client: up to 5 attempts.
- SDK: auto-retries up to 3 attempts per call.
- Proxy: auto-retries 2 times.

A persistent fault can trigger `5 × 3 × 2 = 30` server requests for a single batch. To prevent this, assign one primary retry owner; make other layers fail fast/propagate errors or share an overall retry budget. Document **effective total attempts**, not just a single library's config.

### 9.4. Monitoring retry metrics

Track at least these metrics and logs:

| Metric | Meaning | Alert when |
| --- | --- | --- |
| `write_attempts_total` by status/endpoint | Total sends and error breakdown | Retry ratio spikes suddenly |
| `write_retries_total` | Count of retried requests | Retries make up a high share of original writes |
| `retry_exhausted_total` | Batches hitting max attempts/deadline | Any unexpected rise or SLO breach |
| `write_latency` p50/p95/p99 | Write response duration | Tail latency climbs continuously |
| `queue_depth` and `oldest_message_age` | Backlog and age of waiting data | Queue grows without draining or age exceeds SLA |
| `telegraf_buffer_size` / drop count | Output buffer usage and dropped metrics | Buffer nears full or any drops occur |
| `partial_write_rejected_lines` | Lines rejected in partial writes | Schema/serializer errors spike |
| `http_429_total` / `http_503_total` | Throttling and server unavailable signals | Rises alongside backlog |

Retry logs should include `batch_id`, endpoint, database/bucket, attempt number, status, wait duration, batch line count, and partial results. Never log tokens, sensitive payloads, or personal data. Keep `batch_id` consistent across retries for traceability.

## 10. Lab: simulating write errors and testing retry policies

This lab is a **controlled design/verification exercise**—never induce faults against production servers. Use a test database, a scriptable client, and a batch with fixed timestamps. Test only against InfluxDB versions/endpoints you operate.

### 10.1. Prepare a batch with fixed timestamps

Example line protocol:

```text
sensor_retry_lab,site=hn01,device_id=p07 temperature_c=38.4 1735689600000000000
sensor_retry_lab,site=hn01,device_id=p08 temperature_c=39.1 1735689600000000000
```

Persist this payload in a file/queue before sending. If the client times out, **reuse the exact same content**; never mint new timestamps for retries.

### 10.2. Configure an illustrative policy

```yaml
retry:
  max_attempts: 5       # includes the initial request
  base_delay_ms: 500
  max_delay_ms: 8000
  jitter: full
  total_deadline_ms: 30000
  retryable_status:
    - 408
    - 429
    - 500
    - 502
    - 503
    - 504
  respect_retry_after: true
  exhausted_action: durable_queue
```

This is an **illustrative application config**, not an InfluxDB or Telegraf config. Add network error classification plus 400 partial, auth/permission, and 413 handling per endpoint; never throw 400 into a blanket retry list.

### 10.3. Scenarios to test

| Scenario | How to reproduce in lab | Expected outcome |
| --- | --- | --- |
| Server temporarily unavailable | Target an unused test endpoint, or cleanly stop the lab service | Client retries on jittered schedule; moves batch to queue once budget expires |
| Server returns 429/503 with `Retry-After` | Use a mock HTTP server returning matching status/headers | Client never sends before server-requested delay |
| Invalid token | Use a test token lacking write access | Stop tight retries; log 401/403 and alert on config |
| One type-mismatched line on `/api/v3/write_lp` | Send a batch with one field type conflict and `accept_partial=true` | Parse 400 response; route only failing line for repair |
| Payload too large | Grow batch size in mock/lab until hitting 413 | Split batch smaller; never resend oversized payload |
| Timeout after server receives request | Mock server logs body yet delays response past client timeout | Client replays **same payload/timestamp**, never creating a new timestamp |
| Telegraf disconnect | Stop lab Core, keep Telegraf running with monitored buffer, then restart Core | Buffer grows, flushes once server recovers; verify zero drops |

### 10.4. Evaluation criteria

1. Total requests never exceed `max_attempts` on the retry-owning client.
2. Wait times grow up to the cap and scatter via jitter; zero tight immediate retry loops.
3. `Retry-After` is honored; when deadlines expire, data stays safe in queues.
4. 400 partial errors never trigger blind whole-batch retries.
5. Timestamps for the same measurement remain unchanged across retries.
6. 401/403/404 and schema faults are classified for repair, not infinite retry.
7. Buffers/queues expose monitoring metrics and alert before filling up.

## 11. Case study exercise

A plant operates 4,000 gateways, each sending 200 metrics every 10 seconds. After maintenance, many gateways reconnect simultaneously. InfluxDB 3 Core returns `429` while the WAL buffer fills; some batches also contain field type mismatches. Currently, clients retry entire batches every 100 ms with no bounds.

Propose:

1. How to classify `429` vs. field type conflicts; which to retry and which to fix?
2. Choice of `max_attempts`, `base_delay`, `cap`, `total_deadline`, and jitter. Explain why these are only starting values requiring benchmarks.
3. Handling `Retry-After` if returned; what if it exceeds the deadline?
4. Designing queues/disk buffers and backpressure to survive outages longer than retry budgets.
5. When using `/api/v3/write_lp` with `accept_partial=true`, how to avoid resending 98 written lines when 2 fail?
6. Which timestamps must stay invariant across retries? Why is an `event_id` field insufficient to deduplicate events?
7. Which metrics prove the retry storm is controlled and no data is dropped?

**An acceptable solution** includes bounded retries with jitter, header compliance, per-line partial-write handling, stable timestamps, and spilling unacknowledged data into monitored buffers/queues. Simply raising retry counts without slowing send rates during server overload fails to fix the root cause.

## 12. Official docs for verification

1. [Telegraf — The data pipeline and buffering/delivery](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/): output buffers, retries on next flush, memory/disk buffering, and full-buffer behavior.
2. [Telegraf — Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/): batching, flushing, buffer limits, and partial writes per output plugin.
3. [Telegraf — Common plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/): `flush_jitter`, `metric_batch_size`, `metric_buffer_limit`, and `startup_error_behavior`.
4. [InfluxDB OSS 2.x — Write API](https://docs.influxdata.com/influxdb/v2/api/write/): `/api/v2/write`, HTTP statuses, Cloud quotas, and `Retry-After`.
5. [InfluxDB 3 Core — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/): endpoints, statuses, and write options.
6. [InfluxDB 3 Core — v3 write_lp API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/): `accept_partial`, `no_sync`, precision, and partial responses.
7. [InfluxDB 3 Core — Troubleshoot write failures](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/): HTTP statuses, `Retry-After`, schema errors, and write performance.
8. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): WAL buffer limits and 429 responses in Core 3.12+.
9. [InfluxDB 3 Core — Duplicate points in line protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): point identity and nondeterministic duplicate field overwrites.
10. [InfluxDB OSS 2.x — Duplicate points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/): field set merging on duplicate writes in 2.x.

**Remember:** Retries are strictly for likely transient errors. Always **cap attempts and total duration**, widen backoff, add jitter, honor `Retry-After`, handle partial writes per endpoint, and keep payloads/timestamps invariant. Once budgets run out, **hold data in queues/buffers and raise operational signals**—never turn a write fault into silent data loss or a retry storm.
