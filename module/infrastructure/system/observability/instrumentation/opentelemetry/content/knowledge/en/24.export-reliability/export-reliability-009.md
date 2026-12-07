# Duplicate Telemetry and Limits of Exactly-Once Guarantees

In an OpenTelemetry pipeline, the same telemetry record can appear multiple times in the backend even though the application created it only once. One common cause is an exporter sending a batch to the backend, the backend accepting it, and the response getting lost on the return path. The exporter does not know the data was received and retries. Another cause is an application using both Java Agent auto-instrumentation and manual instrumentation for the same operation, or the same telemetry source traversing two export paths.

Distinguish **retries** from **duplicates**. A retry is the act of resending after a failed send or missing acknowledgement; a duplicate is the observed result when the same data appears multiple times at the destination. Retries can create duplicates, but not every retry creates duplicates. Conversely, duplicates can appear without any retries.

The OpenTelemetry API, SDK, OTLP, and Collector support transmitting, queuing, and retrying data, but do not provide an end-to-end exactly-once transaction from the application to every backend. This lesson explains sources of duplication, limits of delivery guarantees, how to identify duplicates per signal, and how to design a resilient pipeline that still keeps duplicates under control.

## 1. Distinguishing Delivery Attempts, Retries, and Duplicates

One export call is a delivery attempt. When the exporter encounters a recoverable error or receives no response within the deadline, it may retry according to its retry policy. If the previous send was actually accepted by the backend, a retry can cause the backend to see the same data a second time.

~~~text
Application / SDK
      |
      | Export batch A
      v
Collector / Backend
      |
      | Backend accepts batch A
      |
      X Response is lost
      |
Exporter times out
      |
      | Retry batch A
      v
Backend receives batch A again
      |
      v
Duplicate may be visible
~~~

The crux is that the exporter cannot always tell these two situations apart:

- The backend never received the data because the request was lost in transit.
- The backend received the data, but the response was lost before reaching the exporter.

From the exporter's perspective, both can appear as a timeout or connection error. Without retries, the first situation loses data. With retries, the second situation can create duplicates.

### 1.1. Retries Do Not Automatically Equal Duplicates

If the request was lost before the backend accepted it, the retry may be the first time the backend sees the batch. If the backend already received and processed the request, the retry can create a second ingestion. The outcome depends on failure timing, the receiver's acknowledgement contract, and the backend's deduplication capabilities.

Therefore, you cannot conclude that enabling retries always causes duplicates, nor that disabling retries guarantees exactly-once data.

### 1.2. Duplicates Can Be Created Before the Exporter

A span can be created twice right inside the application if:

- The Java Agent automatically instruments an HTTP/JDBC operation.
- A developer simultaneously creates a manual span wrapping that exact operation with a duplicate technical name/meaning.
- Two logging integrations emit the same log record.
- The application initializes two SDK/exporter pipelines collecting from the same telemetry source.

That is duplication at the data creation stage. Exporter retries cause duplication at the transmission stage. The remediation for these two types differs.

## 2. Looking at the Full Telemetry Path

To locate the source of duplicates, trace data from creation to backend:

~~~text
Spring Boot application
   |
   +-- Java Agent instrumentation
   +-- Manual instrumentation
   |
   v
SDK processors / exporters
   |
   | OTLP
   v
Collector receiver
   |
   v
Collector processors
   |
   v
Exporter sending queue / retry
   |
   v
Backend ingestion
   |
   v
Storage / query layer
~~~

A record can be duplicated at any point:

| Location | Common causes | Signs |
|---|---|---|
| Application | Agent and manual instrumentation create duplicate spans | Two similar spans within the same request |
| SDK | Two exporters or two SDK pipelines send concurrently | Backend shows copies coming from two ingest paths |
| Network/export | Retry after timeout or lost response | Same identity sent multiple times close together |
| Collector | Two pipelines or two Collectors receive the same source | Duplicates arrive from two collector instances/paths |
| Fan-out | Same pipeline sends to multiple backends | Same data appears in separate backends by design |
| Backend | Ingestion retries or repeated write paths | Backend stores the same record multiple times |
| Query/dashboard | Joins, unions, or queries expanding data | Records display twice even though storage has no duplicates |

Fanning out to two distinct backends is intentional behavior, not duplication, when each backend is a separate destination. Duplication occurs when the same backend receives the same data via multiple branches or when one branch resends already-accepted data.

### 2.1. Distinguishing Storage Duplicates from Query Duplicates

Before changing the exporter, verify whether the backend actually stores multiple records or the UI/query is combining data from multiple sources. A dashboard might query two tenants, two data sources, or two overlapping indexes and display the same record multiple times.

Pick a specific trace ID/span ID or log event and inspect the backend data directly. If storage holds only one record, the problem is in the query or visualization. If storage holds multiple records with the same identity, inspect the creation and export paths.

## 3. Delivery Guarantee Models

Three concepts are commonly used to describe delivery behavior:

| Model | Meaning | Trade-off |
|---|---|---|
| At-most-once | A record is sent at most once; can be lost if send fails | Minimizes duplicates, accepts data loss |
| At-least-once | Keeps resending until acknowledged or retry policy expires; can be received multiple times | Reduces loss on transient errors, must handle duplicates |
| Exactly-once | Each record takes effect exactly once at the destination | Requires stable identity and coordinated dedup/transactions at destination |

In distributed systems, acknowledgements can be lost after the receiver has already processed the data. Thus, retries and acknowledgements alone are insufficient to guarantee exactly-once across all failure modes.

The table above describes conceptual semantics. An exporter configured with time-bounded retries can give up before the backend acknowledges; therefore, do not label the entire pipeline at-least-once if failure modes still drop or lose batches. Likewise, a successful response indicates the receiver accepted the request per its contract; whether the data is durably written to storage still depends on the backend.

### 3.1. OTLP Is Not an Exactly-Once Transaction

OTLP defines how telemetry is sent and acknowledged. Exporters can retry recoverable errors; the Collector can use queues to hold batches awaiting export. These mechanisms improve delivery resilience across transient failures.

However, OTLP does not provide a global transaction ID with commit/rollback across applications, Collectors, networks, and backends. Nor does it force every backend to store strictly one record per Trace ID, Span ID, or log event.

A successful OTLP response does not automatically imply the same durability guarantee across all backends. A receiver may acknowledge after placing data into a buffer or after handing it to a storage layer; read your backend's ingest contract before interpreting an acknowledgement as durably committed data.

Consequently, practical designs should assume delivery can repeat under certain failure modes, then control duplicates via identity, deduplication, and signal-specific semantics.

### 3.2. Why Disabling Retries Is Not a Complete Solution

Disabling retries can reduce duplicates caused by exporter timeouts, but increases telemetry loss when requests genuinely never reach the backend. Brief disconnects, backend restarts, or packet loss can prevent batches from being received.

An at-most-once choice fits only when the system accepts data loss and prioritizes avoiding duplicate writes. For incident-diagnosis telemetry, bounded retries are usually more useful, provided duplicate risk is monitored and understood.

### 3.3. Exactly-Once Is a Property of the Whole Flow

Achieving an exactly-once effect typically requires:

- A stable identity for each event or record.
- A destination capable of deduplicating by that identity.
- Atomic rules for persisting both the identity and processing outcome.
- Dedup state retention long enough to cover the retry/replay window.
- Clear behavior on backend restarts, failovers, or re-received batches.
- Mechanisms for ordering and updating existing records.

Even when a backend deduplicates, the guarantee's scope may apply only to one data type, one time window, or one specific ingest API. Do not generalize it as exactly-once for the entire OpenTelemetry pipeline.

## 4. Identifying Duplicates by Signal

No single deduplication key suits traces, metrics, and logs alike. Each signal has a different identity and semantics.

### 4.1. Traces: Trace ID and Span ID

A span is identified by the Trace ID and Span ID pair within the trace model. When an exporter retries the same batch, the span keeps the same IDs if data is resent verbatim.

If the backend supports deduplicating by this identity, it can eliminate copies. However, not every backend guarantees this behavior, and the same span ID sent with altered content may be handled differently.

When investigating:

- Compare Trace ID and Span ID.
- Compare Resource and Instrumentation Scope.
- Compare span name, start/end times, parent, and attributes.
- Check whether spans were created by two different instrumentation scopes.
- Check whether the same trace was sent through multiple endpoints or collector paths.

If two spans have different Span IDs despite identical names and timestamps, they may be two distinct spans actually created by code rather than a retry of one span.

### 4.2. Metrics: Datapoint Identity and Aggregation

A metric stream is distinguished by Resource, Instrumentation Scope, metric name, metric type, and stream attributes. Each datapoint in the stream has a start time, timestamp, and corresponding value or aggregation structure. Duplicating the same datapoint can skew aggregations, especially for Sums or Counters if the backend adds received points as independent contributions.

Distinguish:

- The same datapoint being resent.
- Two valid datapoints with the same value at two different timestamps.
- Two processes emitting metrics with different Resource identities.
- Cumulative streams and delta streams being converted or recorded inconsistently.

Do not deduplicate metrics solely by metric name and value. Two datapoints with the same value can be two valid measurements. Account for Resource, Scope, attributes, temporality, start time, and timestamp per metric semantics.

### 4.3. Logs: Record Identity Is Not Always Available

A log record may include timestamp, observed time, body, severity, attributes, and trace/span correlation. Yet not every log carries a unique, stable event ID.

Two log records with identical body and timestamp could be:

- One record retried.
- Two valid log writes within the same millisecond.
- Two processes emitting the same message.
- One log collected by two agents.

If logs need deduplication, generate a stable event ID at the source or rely on trustworthy source metadata. Never use body text alone as a key, because two separate events can share identical message text.

### 4.4. Do Not Put Unique Identities into Metric Labels for Dedup

Trace ID, Span ID, request ID, and message ID have very high cardinality. Putting them into metric attributes explodes time-series counts and storage costs.

Use traces/logs to investigate individual records. Metrics should track duplicate counts, retries, or export failures using bounded-value dimensions such as signal, exporter, backend, service, and outcome.

## 5. Common Causes of Duplicate Sends

### 5.1. Backend Accepted Batch but Response Was Lost

This is ambiguous acknowledgement:

1. The exporter sends a batch.
2. The backend writes or ingests the batch.
3. The response fails to reach the exporter due to timeout, connection reset, or proxy issue.
4. The exporter treats the send as unacknowledged.
5. The exporter retries the batch.
6. The backend receives the data again.

You cannot infer that the backend failed to write data solely from a client-side timeout error.

### 5.2. Application Sends Directly and via Collector

A service may configure an exporter to send directly to the backend while also sending the same signal to the Collector. If the Collector also forwards to that same backend, the backend receives two copies.

Pick one clear export path per signal unless data replication is intentional. Check `OTEL_EXPORTER_OTLP_ENDPOINT`, signal-specific endpoint settings, SDK exporters, and Collector pipelines.

### 5.3. Two Instrumentations Describing the Same Operation

The Java Agent can automatically create HTTP server/client, JDBC, or messaging spans. If manual instrumentation also creates a span with the same technical boundary and purpose, the trace looks as if the operation happened twice.

Fix this by separating boundaries:

- Auto spans describe library or framework calls.
- Business spans describe meaningful domain steps.
- Do not add manual spans merely to repeat operations the agent already instruments.

### 5.4. Multiple Collectors Receiving the Same Source

This can occur when an application sends to both a sidecar and a gateway, or an agent forwards to two gateways that both export to the same backend. Check DNS, load balancers, service discovery, exporter lists, and forwarding topologies.

Load balancing across multiple Collector replicas does not inherently create duplicates if each request routes to only one replica. However, if the application has two independent exporters or a request is mirrored/fanned out, data can arrive multiple times.

### 5.5. Replay After Restart or Queue Recovery

A persistent queue can preserve batches across restarts and resume sending when the Collector comes back up. If the backend already received a batch before the Collector durably recorded completion, the batch can be replayed. Persistent queues reduce data-loss risk, but do not turn exports into exactly-once.

## 6. Retry Policy: Bounded Recovery

Retries should be enabled for recoverable errors, with backoff and a maximum duration. The goal is surviving short outages without holding batches indefinitely.

Exporter configuration example:

~~~yaml
exporters:
  otlp/traces:
    endpoint: tempo:4317
    timeout: 10s
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
~~~

This is an illustrative example; verify fields and defaults against your running Collector version.

### 6.1. Exponential Backoff

Exponential backoff increases the wait between retries, usually with an upper cap and jitter depending on implementation. This prevents hundreds of exporters from hammering an overloaded backend in sync.

Do not set retry intervals too short if the backend needs breathing room to recover. Aggressive retries can worsen the outage and raise queue pressure.

### 6.2. Retryable vs. Permanent Errors

Not every error should be retried:

| Error | Common handling |
|---|---|
| Connection reset or timeout | Can be retried per policy |
| Backend temporarily overloaded / 5xx | Can be retried with backoff |
| Rate limit / 429 | Follow retry policy and backend guidance |
| Authentication 401/403 | Fix credentials/permissions; continuous retries will not solve root cause |
| Wrong endpoint or path | Fix configuration |
| Invalid TLS certificate | Fix trust/certificate |
| Invalid payload | Fix data or schema; retries will likely keep failing |

Collectors and exporters can classify errors differently depending on protocol, status code, and version. Check exporter logs to see which errors are being retried and which are dropped.

### 6.3. Bounded Retries Mean Batches Can Be Lost

Once `max_elapsed_time` is exceeded, the exporter can stop retrying that batch. Without a persistent queue or another recovery mechanism, telemetry can be lost.

Therefore, clarify:

- How long can the backend be down while data still needs to be retained?
- Does the queue have enough capacity for that window?
- Which batches are dropped when retries expire?
- Who gets alerted when the exporter fails to deliver data?
- Is replay from the source or another durable buffer needed?

## 7. Queues, Backpressure, and Persistent Storage

The sending queue decouples telemetry arrival cadence from the exporter's backend send cadence. Queues absorb short disruptions, but have finite capacity. When the backend is slower than arrival, the queue grows until full.

~~~text
Incoming telemetry rate > Backend export rate
                 |
                 v
          Queue grows
                 |
        +--------+--------+
        |                 |
   Backend recovers   Queue reaches limit
        |                 |
        v                 v
   Queue drains      Backpressure / drop
~~~

### 7.1. In-Memory Queues

An in-memory queue is easy to deploy and low-latency. However, unexported data can be lost if the Collector process is killed, the node loses power, or the container restarts.

Use an in-memory queue when partial loss during severe failures is acceptable, or when applications can regenerate telemetry another way. Do not treat an in-memory queue as durable storage.

### 7.2. Persistent Queues

Some exporter helpers support persisting queues via a storage extension. Configuration example using `file_storage`:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp/traces:
    endpoint: tempo:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true
      max_elapsed_time: 5m

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/traces]
~~~

This example depends on the Collector component and version. The storage directory must reside on a durable volume with proper read/write permissions and monitored capacity. If the directory sits on the container's ephemeral filesystem, data can still be lost when the container is replaced.

A persistent queue improves export continuity across restarts, yet can still replay batches and create duplicates if previous send outcomes were not durably recorded.

### 7.3. Backpressure and Queue Full

When the queue fills up, the exporter may refuse additional data or exert pipeline backpressure depending on how components and receivers handle it. Applications may see export errors, and the Collector may record refused data or drops per limits.

Do not solve full queues solely by raising `queue_size`. If the backend always ingests slower than arrival, a larger queue only delays when it fills and increases resource usage.

Inspect arrival/export rates, backend latency, batch size, consumer count, queue capacity, memory, and disk I/O before tuning.

### 7.4. Sizing Queues by Outage Budget

Required capacity can be estimated from average data rate and target outage duration:

\[
Q \approx R \times T
\]

Where:

- \(Q\): amount of data to buffer.
- \(R\): incoming data rate per second.
- \(T\): duration the backend may be disrupted.

This is a starting estimate. Add headroom for peak traffic, record size, serialization overhead, batching, and disk usage. Collector `queue_size` can count requests, batches, or the configured sizer; do not assume it equals span count.

## 8. Deduplication and Idempotency at the Destination

If the backend supports idempotency keys or deduplication, stable identities can identify duplicate sends. This mechanism must reside where identities can be checked and processing state stored reliably.

### 8.1. Idempotency Keys

An idempotency key is a stable identifier for an operation or event. Upon receiving the same key multiple times, the backend can return the already-processed result or ignore duplicate writes per its API contract.

For telemetry, no single idempotency key is universally guaranteed by all backends. Natural signal identities can be used if supported by the backend:

- Traces: Trace ID + Span ID.
- Metrics: Resource + Scope + metric identity + datapoint attributes + time/temporality.
- Logs: source-generated event ID if available; otherwise construct a key matching system semantics.

Do not concatenate arbitrary fields and assume the backend will deduplicate. Verify the actual ingest API and storage policy.

### 8.2. Deduplication Windows

Deduplication typically requires retaining seen identities for a time window. Too short a window can miss late retries or post-outage replays. Too long a window increases state size and can mistakenly drop a new event if the key is poorly designed.

Choose the window based on:

- Maximum exporter retry duration.
- How long queues can retain items.
- Post-restart replay duration.
- Message/batch latency.
- Backend retention policies.

### 8.3. Idempotent Writes Differ from Deduplicating All Signals

An idempotent write can update the same entity to the same state with no extra side effects. However, telemetry is usually append-only or time-series data; writing the same datapoint a second time can be handled differently depending on backend rules.

Do not apply uniform upserts or deduplication across all signals without understanding trace, metric, and log semantics. Faulty deduplication can erase valid data.

## 9. Reducing Duplicates from the Java/Spring Boot Side

Applications should produce one telemetry record per instrumented operation and use one intentional export path.

### 9.1. Avoid Duplicate Instrumentation

When the Java Agent already instruments HTTP server/client, JDBC, or messaging, create manual spans only for distinct business steps. Example:

~~~text
HTTP server span
   |
   +-- checkout.place-order (business span)
          |
          +-- HTTP client span (auto)
          |
          +-- JDBC client span (auto)
~~~

This structure gives traces both a domain view and a technical view without creating two spans describing the same HTTP client call.

### 9.2. Use One Consistent SDK/Export Pipeline

If the Spring Boot starter or Java Agent already manages the OpenTelemetry SDK, use that same instance for manual instrumentation. Do not spin up a second provider/exporter sending the same data again.

Check environment variables and signal-specific exporter configurations. In particular, confirm the application does not send directly to the backend while also sending to a Collector that forwards back to the same backend.

### 9.3. Do Not Retry Business Operations Just Because Telemetry Export Failed

Telemetry export should be decoupled from business outcomes. If sending telemetry fails, never automatically rerun an order, payment, or request just to regenerate telemetry. Doing so causes business side effects and generates new traces/logs.

The SDK batch processor and exporter have their own mechanisms for handling telemetry. Keep the application's business flow governed by its business contract while monitoring export errors independently.

## 10. Graceful Shutdown and Data Flushing

When the application or Collector stops, batches remaining in buffers should be flushed within the allowed shutdown window.

With the OpenTelemetry SDK in Java, providers such as `SdkTracerProvider`, `SdkMeterProvider`, and `SdkLoggerProvider` offer corresponding `forceFlush`/`shutdown` lifecycle methods. If managing the SDK yourself, invoke these on providers in order within the application's time limit. If the Java Agent or Spring Boot integration owns the SDK, use the lifecycle hooks provided by the integration rather than creating a second provider.

On the Collector side:

- Use a termination grace period long enough for the queue to drain.
- Avoid `kill -9` or immediate process termination while the queue holds data.
- If using a persistent queue, mount durable storage and check state after restarts.
- Ensure the orchestrator does not replace the Pod before the Collector has a chance to shut down cleanly.

A successful flush at the SDK only confirms data was handed off through the export step controlled by the SDK. It does not prove the backend durably stored all data.

## 11. Monitoring Duplicates and Export Reliability

Monitor both exporter health and backend data quality.

Metrics to observe:

- Spans, metric points, and log records received.
- Records successfully exported or failed by the exporter.
- Queue size and queue capacity.
- Retry counts and export duration.
- Records refused or dropped.
- Backend ingest errors and throttling.
- Duplicate rate if the backend can measure repeated identities.
- Persistent queue disk usage.
- Shutdown/drain duration.

Collector internal metric names can change by version and distribution. Inspect the actual exposed metrics instead of hardcoding dashboards based on names from another release.

### 11.1. Create Low-Cardinality Duplicate Signals

If the backend can detect duplicates, aggregate counts by signal, service, exporter, or backend. Do not create metric labels for Trace ID, Span ID, request ID, or event ID.

An aggregate metric such as duplicate count by signal and outcome reveals trends without creating a separate time series per record.

### 11.2. Reconcile Identities Across Layers

When duplicates rise, compare:

1. Records created by the application.
2. Records exported by the SDK.
3. Records received by the Collector.
4. Batches sent and retried by the exporter.
5. Records stored by the backend.
6. Records returned by queries.

Discrepancies between two adjacent layers isolate where data is being duplicated or lost. If identity metrics are not available at every layer, trace a test event with a stable ID to inspect the path.

## 12. Testing Failure Modes and Duplicates

You cannot prove exactly-once behavior from a single successful send. Simulate failures at different points in time.

### 12.1. Request Lost Before Backend Receives It

- Block or reset the connection before the request reaches the backend.
- Confirm the exporter retries per policy.
- Verify the backend receives only one copy if the first attempt never arrived.
- Confirm the queue does not drop the batch while errors remain within the retry window.

### 12.2. Backend Receives Data but Response Is Lost

This is a key test for evaluating duplicates:

1. Let the backend ingest the batch.
2. Drop the response or reset the connection after the backend processes it.
3. Observe the exporter retry.
4. Check whether the backend deduplicates identical identities or stores two copies.
5. Document actual backend behavior and limits.

If you cannot control responses at the backend layer, use a test proxy to simulate a failure after forwarding the request. The test must verify the proxy actually forwarded the request before cutting the response.

### 12.3. Restarting the Collector with Data in the Queue

- Induce a backend outage so batches accumulate in the queue.
- Restart the Collector using normal deployment procedures.
- Confirm the persistent queue retains data after restart.
- Restore the backend and watch the queue drain.
- Check for duplicates if pre-restart batches had ambiguous acknowledgement states.

### 12.4. Testing Duplicates from Application Configuration

Send a request through a service running both the Java Agent and manual instrumentation. Inspect the trace for spans with duplicate boundaries. Disable each instrumentation source in a test environment to pinpoint where records originate.

### 12.5. Test Each Signal Separately

Traces, metrics, and logs have different semantics. Do not use trace deduplication results to conclude metrics or logs are also deduplicated. Test each record type separately and verify backend behavior.

## 13. Runbook When Duplicates Appear in the Backend

When duplicates are detected, proceed in order:

1. **Pick a concrete sample:** grab a Trace ID/Span ID, metric identity, or log event ID.
2. **Verify in storage:** rule out duplicates caused solely by dashboards/queries.
3. **Compare records:** determine whether data is completely identical or just shares a name/body/value.
4. **Inspect creation sources:** Java Agent, manual instrumentation, logging bridges, and SDK providers.
5. **Inspect export paths:** direct exporters, Collector receivers, pipelines, and fan-out.
6. **Inspect retries:** timeouts, connection resets, 429/5xx, retry windows, and queue replays.
7. **Inspect topology:** sidecars, agents, gateways, load balancers, and multiple backend routes.
8. **Confirm dedup policy:** does the backend support idempotency or deduplication for that signal?
9. **Adjust one cause:** fix the creation source, export path, or dedup policy.
10. **Rerun failure tests:** confirm duplicates drop without causing unintended telemetry loss.

Do not turn off retries across the board just to make dashboards duplicate-free. First determine where duplicates originate and how much data loss the system can tolerate.

## 14. Export Reliability Design Checklist

- [ ] Distinguish retry attempts from duplicate records.
- [ ] Identify duplicate sources across application, SDK, network, Collector, backend, or queries.
- [ ] Choose delivery semantics matching acceptable data-loss levels.
- [ ] Do not assume OTLP/Collector provides end-to-end exactly-once.
- [ ] Configure retries with backoff and a maximum duration.
- [ ] Monitor permanent errors such as authentication, TLS, and wrong endpoints.
- [ ] Size sending queues by traffic volume and outage budget.
- [ ] Use persistent storage if queues must recover across restarts.
- [ ] Understand that persistent queues can replay and still produce duplicates.
- [ ] Verify idempotency/deduplication per backend and per signal.
- [ ] Use Trace ID + Span ID when investigating trace duplicates.
- [ ] Check Resource, Scope, attributes, timestamps, and temporality when analyzing metric duplicates.
- [ ] Use an appropriate event identity for logs when deduplication is needed.
- [ ] Do not put unique IDs into metric dimensions.
- [ ] Avoid sending both directly and via the Collector to the same backend unintentionally.
- [ ] Avoid auto instrumentation and manual instrumentation duplicating operations.
- [ ] Flush/shutdown the SDK and Collector within the graceful shutdown window.
- [ ] Monitor queues, retries, export failures, refused/dropped records, and backend ingest.
- [ ] Test lost requests, lost responses after ingest, restarts, and replays.
- [ ] Document delivery guarantee limits in operational runbooks.

## Conclusion

Duplicate telemetry is a possible consequence when systems balance data loss against retries in environments prone to network or backend failures. OTLP and the Collector provide batching, queuing, and retries to improve resilience, but cannot guarantee exactly-once across applications, Collectors, and backends. The right design finds the true source of duplicates, uses stable signal-specific identities, leverages backend dedup/idempotency where supported, bounds retries, protects queues, and tests ambiguous-acknowledgement scenarios.