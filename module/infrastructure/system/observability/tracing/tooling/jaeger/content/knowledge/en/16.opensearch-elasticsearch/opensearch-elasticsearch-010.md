# Data Durability vs. When Data Becomes Searchable

When Jaeger receives a span and Elasticsearch or OpenSearch returns success for the write operation, operators still might not immediately find that span in the Jaeger UI. This does not necessarily mean data was lost. Search backends separate two milestones: when data is acknowledged as durably written and when data is published for search queries. The translog guarantees crash recovery; refresh makes new changes searchable. The two mechanisms serve different purposes.

With Jaeger, an additional critical layer sits before the backend: the storage writer and Collector pipeline must propagate write outcomes back to the receiver. Elasticsearch/OpenSearch can durably store data while Jaeger still acknowledges too early if the writer uses async mode or a pipeline component acknowledges before storage completes. End-to-end durability therefore depends simultaneously on backend settings, Jaeger's write mode, and how the pipeline handles acknowledgements.

This lesson distinguishes durability from search visibility, explains translog, refresh, and flush, compares Jaeger `write_mode: async` against `sync`, highlights how the batch processor and exporter queue affect acknowledgements, and walks through verifying a span from ingest to Search. You will also practice diagnosing cases where the backend acknowledged yet the UI shows nothing, as well as cases where the receiver returned success even though data was never written.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish storage acknowledgement, durability, and search visibility.
- Explain the role of the translog in Elasticsearch/OpenSearch.
- Distinguish refresh from flush and understand why refresh is not a durability commit.
- Describe the effects of `index.translog.durability=request` versus `async`.
- Understand why Jaeger defaults to `write_mode: async` for Elasticsearch/OpenSearch.
- Choose `write_mode: sync` when write failures must propagate back to the pipeline.
- Recognize how the batch processor and exporter queue can mask storage failures.
- Configure `wait_for_result: true` and exporter-side batching while preserving acknowledgements.
- Distinguish transient errors from permanently rejected documents (poison pills).
- Verify writes, refreshes, searches, retries, and retention layer by layer.
- Build a trace verification workflow using Trace IDs and UTC timestamps.

## 1. Three Distinct Milestones in a Span's Lifecycle

When an application sends a span to Jaeger, at least three milestones must be distinguished:

1. **Accepted:** the OTLP receiver received the request and the pipeline began processing.
2. **Durably stored:** Elasticsearch/OpenSearch acknowledged the write under the configured translog durability policy.
3. **Searchable:** the index refreshed and the document became visible to search queries.

```mermaid
sequenceDiagram
    participant A as OpenTelemetry SDK
    participant J as Jaeger Collector
    participant W as Jaeger Storage Writer
    participant E as Elasticsearch / OpenSearch
    participant Q as Jaeger Query
    A->>J: OTLP export batch
    J->>W: WriteTraces
    W->>E: Bulk indexing request
    E-->>W: Bulk acknowledgement
    Note over E: Translog durable per configuration
    W-->>J: Write result
    J-->>A: OTLP success
    Note over E: Refresh publishes document for search
    Q->>E: Search by service / tag / time
    E-->>Q: Document is searchable
    Q-->>A: Trace appears in UI
```

This timeline illustrates when both the writer and pipeline wait for write results. If Jaeger uses an async writer or the pipeline acknowledges early, OTLP success can happen before the backend responds. In that case, acceptance does not equate to durable storage.

### What Is Durability?

Durability is the ability to preserve acknowledged writes across process or node crashes within the backend's guarantee scope. In Elasticsearch/OpenSearch, the translog records operations not yet fully committed to Lucene segments. When the translog is fsynced and committed, the backend can replay operations during recovery.

### What Is Search Visibility?

Search visibility is the moment a document can be matched by search queries. Elasticsearch/OpenSearch is a near-real-time search engine: a document can be written and durable yet absent from search results until the next refresh.

### Why Separate the Two Concepts?

If a trace does not show up in the UI immediately after OTLP success, it may merely be refresh latency. However, if the backend never received the write or Jaeger returned success before a failed flush, that is a durability/acknowledgement gap. Identify which milestone occurred instead of concluding from a single search check.

## 2. Translog: The Durability Foundation of Elasticsearch/OpenSearch

Elasticsearch and OpenSearch use Lucene for indexing and searching. When a document is indexed, the operation is written both to shard memory structures and to the translog. The translog allows recovering acknowledged operations if a node crashes before the next Lucene commit finishes.

Key setting:

```text
index.translog.durability
```

Two common values:

| Value | Behavior | Consequence |
|---|---|---|
| `request` (default) | Fsyncs and commits translog after every index, delete, update, or bulk request | Backend acknowledges only after the operation is durably written on primary and allocated replicas |
| `async` | Fsyncs/commits translog periodically per `index.translog.sync_interval` | Requests may be acknowledged prior to the next fsync; crashes can lose writes acknowledged since the last commit |

With `request`, a successful bulk acknowledgement proves the backend completed translog durability per configuration. This still assumes the cluster and replication operate properly, required replicas are allocated, and underlying storage honors fsync semantics.

With `async`, the backend trades fsync guarantees to reduce I/O overhead. Acknowledged writes can still vanish if a node crashes before the next sync interval. Therefore, if losing acknowledged writes is unacceptable, never casually set translog durability to `async`.

### Replicas and Acknowledgement Scope

In `request` mode, Elasticsearch/OpenSearch waits for the translog to fsync on the primary and allocated replicas before acknowledging. If an index has zero replicas or replicas are unassigned, actual protection differs from a fully replicated cluster. Verify replica counts, shard allocation, cluster health, and recovery policies.

Replication does not replace backups. Replicas protect against node/shard failures inside the cluster; snapshots/backups recover from operator mistakes, accidental deletions, cluster corruption, or failures beyond replication scope.

### Inspecting Translog Settings

Inspect index settings with:

```http
GET jaeger-span-*/_settings?filter_path=*.settings.index.translog.*
```

Actual index names depend on Jaeger configuration, time-based indices, aliases, or data streams. Do not assume every deployment uses the `jaeger-span-*` pattern.

Values to check:

- `index.translog.durability`: `request` or `async`.
- `index.translog.sync_interval`: sync interval when using `async`.
- Replica count and shard status: verify via cluster health and index settings.

Do not alter translog durability merely to improve benchmark charts without quantifying data-loss exposure.

## 3. Refresh: When Documents Become Searchable

Refresh publishes new index changes so search can see them. In Elasticsearch/OpenSearch, refresh turns buffered documents into searchable Lucene segments. This provides near-real-time search.

Setting:

```text
index.refresh_interval
```

The default is commonly around one second for actively searched indices. Right after a document is indexed, queries might not see it until the next refresh runs.

```mermaid
flowchart TD
    A["Bulk request receives document"] --> B["Write to translog"]
    B --> C["Acknowledge once durability policy completes"]
    C --> D["Document is durable"]
    D --> E["Wait for refresh"]
    E --> F["Searchable Lucene segment"]
    F --> G["Search returns document"]
```

Key point: refresh does not make a write durable. A document can become searchable via refresh while translog durability depends on its own setting. Conversely, a document can be durable in the translog yet not yet searchable.

### API Refresh Options

Index, Update, Delete, and Bulk APIs accept a `refresh` parameter:

| Value | Behavior | When to use |
|---|---|---|
| `false` (default) | Does not force refresh; waits for background interval | Normal high-throughput ingestion |
| `wait_for` | Waits for the next scheduled refresh to make changes visible | Tests or workflows verifying search visibility without forcing refreshes |
| `true` | Forces an immediate shard refresh before returning | Only when instant visibility is truly required and cost is acceptable |

Jaeger does not require refreshing on every span batch. Forced refreshes generate many small segments, elevate merge overhead, and strain indexing without adding durability. For continuous tracing ingestion, the default refresh interval is generally the right balance.

### Refresh Interval Is Not a Strict SLA

One second is a common default, not a hard guarantee that every document is always searchable within one second. Indices may configure custom refresh intervals; infrequently queried shards may adjust refresh behavior via backend search-idle handling; overloaded clusters can also delay visibility.

For deterministic test checks, use `refresh=wait_for` or wait according to index policy. Never force refresh on every batch in production simply to make the Jaeger UI show traces faster.

## 4. How Flush Differs from Refresh

These two terms are often confused:

| Mechanism | Purpose | Primary effect |
|---|---|---|
| Refresh | Makes new changes searchable | Creates searchable segments; not an fsync durability commit |
| Flush | Performs a Lucene commit and starts a new translog generation | Reduces how much translog must replay on recovery |
| Translog fsync | Ensures translog operations hit disk | Determines durability acknowledgement per policy |

Refresh serves search visibility. Flush serves index commit/recovery lifecycles. Translog fsync underpins durable write acknowledgement when `index.translog.durability=request`.

OpenSearch/Elasticsearch automatically manages refresh, flush, and segment merges in the background. Operators rarely need to call flush manually per batch. When investigating search visibility, inspect refresh; when investigating durability, inspect translog policies and acknowledgements. Triggering flush is neither a proper substitute for refresh nor a fix for Jaeger's async writer.

## 5. Jaeger `write_mode`: Async vs. Sync

Even when the backend provides strong durability, Jaeger must wait for the backend's reply in order to propagate write outcomes back to the pipeline. Elasticsearch/OpenSearch storage in Jaeger supports two write modes via `write_mode`.

```yaml
extensions:
  jaeger_storage:
    backends:
      es_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          write_mode: sync
```

OpenSearch uses the same structure under the `opensearch` backend type.

### Async Mode

```yaml
write_mode: async
```

This is the default in Jaeger v2.23. The writer puts spans into a client-side bulk buffer; background workers flush buffers to Elasticsearch/OpenSearch later. Write calls can return success before bulk requests are sent or acknowledged by the backend.

Advantages:

- Lower ingest-path latency.
- Efficiently groups spans into bulk requests.
- Higher throughput in some workloads.

Risks:

- If a flush fails, upstream pipeline stages already received success.
- The receiver never learns the backend rejected or failed to store spans.
- Clients have no signal to retry batches already marked successful.
- Flush errors are logged/metered yet can result in dropped spans.

Jaeger's async writer is client-side batching; it is completely separate from Elasticsearch/OpenSearch async translog durability. They are two distinct settings:

| Setting | Where it lives | What it controls |
|---|---|---|
| Jaeger `write_mode: async` | Jaeger storage writer | When Jaeger returns status to the pipeline relative to bulk flush |
| `index.translog.durability: async` | Elasticsearch/OpenSearch index | When the backend fsyncs the translog to disk |

You can accidentally enable async at both layers, widening the gap between "accepted" and "durable." Inspect both independently.

### Sync Mode

```yaml
write_mode: sync
```

In sync mode, each batch is sent as a blocking `_bulk` request. Jaeger returns write status only after the backend acknowledges; if any spans fail to save, the writer returns an error to the pipeline.

Advantages:

- Storage failures propagate back to the receiver.
- The pipeline can retry or exert backpressure.
- Enables clearer delivery guarantees.

Trade-offs:

- Every batch incurs a backend round trip.
- Higher write latency than async buffering.
- Slow or unavailable backends can stall or fail ingest requests.
- Requires proper retry, queuing, and failed-document handling.

In sync mode, `bulk_processing.max_bytes` can still cap batch/chunk sizes. Async settings like `flush_interval` and `workers` do not govern the sync write path in the same way.

## 6. Sync Writer Alone Is Not Enough: The Pipeline Must Wait for Results

A common configuration mistake is enabling `write_mode: sync` while leaving pipeline stages that acknowledge spans before the storage exporter finishes. Two components can undermine a sync writer:

- `batch` processor: accumulates batches in the background and returns success to the pipeline before export completes.
- Exporter queue without `wait_for_result`: exporter returns success upon enqueue before storage writes finish.

When end-to-end acknowledgements are required, storage must report errors faithfully and every component between the receiver and storage must wait for those results.

### Batch Processor

Example unsuitable for ingest paths needing durable acknowledgement:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

The batch processor can accept spans, hand batches to a background goroutine, and immediately return success. If the subsequent storage write fails, errors never reach the OTLP receiver. Therefore, for the loss-aware setups described in Jaeger v2.23 Data Durability, omit the `batch` processor from this traces pipeline.

### Exporter Queue

If the exporter enables a queue, configure:

```yaml
queue:
  wait_for_result: true
```

With `wait_for_result: true`, callers wait until the batch finishes writing and receive storage outcomes. Without this property, the queue may acknowledge immediately upon enqueue.

If queuing is unnecessary, omit the queue entirely so the exporter invokes storage synchronously. When batching across multiple clients is needed, an exporter queue with a batcher and `wait_for_result: true` is Jaeger's recommended pattern; set `batch.min_size` above `0` so requests actually batch before flushing.

## 7. Example Ingest Configuration with Acknowledgements

The example below illustrates direct OTLP ingest, Elasticsearch storage, sync writer, and an exporter queue waiting for results. Adjust hostnames, queue sizes, and batch sizes for live workloads.

```yaml
extensions:
  jaeger_storage:
    backends:
      es_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: drop

  jaeger_query:
    storage:
      traces: es_store
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  jaeger_storage_exporter:
    trace_storage: es_store
    queue:
      wait_for_result: true
      sizer: bytes
      num_consumers: 4
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [jaeger_storage_exporter]
```

Key takeaways:

- `write_mode: sync` makes the storage writer wait for the Bulk response.
- `wait_for_result: true` makes the exporter queue wait for write outcomes.
- No `batch` processor sits in the traces pipeline.
- Batching lives inside the exporter queue with a positive `min_size`.
- Prometheus/internal telemetry, TLS, authentication, and resource limits must be configured per environment.

The example sets `poison_pill_handling: drop` so a single permanently rejected document does not block batches forever. That means mapping-errored spans are intentionally discarded. If dropping errored spans is unacceptable, use `fail` paired with a dead-letter pipeline or a mapping-fix-and-retry workflow. Do not choose `drop` without a policy approving document discard.

With default `request` translog durability, the backend acknowledges after fsyncing translog per policy. If an index was altered to `async`, Jaeger's sync config cannot restore the backend's default durability level.

## 8. Poison Pills: Transient vs. Permanent Errors

The Bulk API can return an HTTP success status at the request level while rejecting one or more items in the response. For instance, a span may carry an attribute whose type conflicts with existing mappings. Inspect per-item outcomes rather than only the overall request status.

| Error category | Examples | Handling |
|---|---|---|
| Transient failure | HTTP 429, node unavailable, timeout, 5xx | Retry batch with backoff; investigate load and cluster health |
| Terminal rejection / poison pill | Mapping conflict, malformed field, repeated 4xx | Fix mapping/data, drop per policy, or route to dead-letter |
| Search visibility delay | Write acked yet not refreshed | Wait for refresh or test with `wait_for`; never retry writes just because Search cannot see them yet |

In sync mode, Jaeger classifies item errors and applies `poison_pill_handling`:

- `fail` (default): the batch errors out on permanently rejected documents; pipeline retries may keep hitting the same error, causing head-of-line blocking.
- `drop`: discards rejected documents, logs/meters the event, and lets the rest of the batch proceed; those spans are not stored.
- Dead-letter pipeline: configures `jaeger_storage_exporter` as a connector to route rejected spans to a separate sink.

Transient errors must still be retried even when `drop` is selected; `drop` applies strictly to terminally rejected documents. A dead-letter pipeline fits when failed spans must be preserved for investigation without stalling the main batch stream. Ensure the dead-letter sink also receives data reliably with suitable durability.

## 9. Kafka Ingester and Offset Acknowledgements

When Kafka buffers between Collectors and storage, durability also depends on when offsets are committed. If the Kafka receiver commits offsets immediately upon pipeline intake before storage writes finish, a backend outage can make Kafka mark messages as processed even though spans were never saved.

To achieve at-least-once delivery, coordinate settings:

- The Kafka receiver marks offsets only after pipeline processing succeeds.
- On processing errors, records are not marked as processed.
- The exporter waits for storage outcomes.
- The Jaeger storage writer uses sync mode for Elasticsearch/OpenSearch.
- Retries must not expire if the requirement is holding records until processed.
- Queue overflows must not drop records consumed from Kafka.

Illustrative key configuration snippets:

```yaml
receivers:
  kafka:
    brokers: [kafka:9092]
    topic: jaeger-spans
    message_marking:
      after: true
      on_error: false

exporters:
  jaeger_storage_exporter:
    trace_storage: es_store
    retry_on_failure:
      enabled: true
      max_elapsed_time: 0
    queue:
      wait_for_result: true
      block_on_overflow: true
      sizer: bytes
      num_consumers: 1
      queue_size: 104857600
```

These are illustrative snippets, not a complete Kafka ingester configuration. Verify consumer groups, partition counts, error backoff, queue sizing, and storage write mode. At-least-once delivery can cause redeliveries; the storage writer should handle retries idempotently to avoid duplicate data.

Do not confuse Kafka retention with trace storage retention. Kafka retains messages for consumer replay; once the ingester writes traces into Elasticsearch/OpenSearch, Jaeger Query reads traces from that backend rather than searching Kafka topics directly.

## 10. Durability and Search Visibility in Practice

The following scenarios demonstrate why a single indicator cannot tell the whole story:

| Scenario | Durable? | Searchable? | Interpretation |
|---|---|---|---|
| Backend has not received bulk request | No | No | No evidence storage wrote anything |
| Jaeger async buffer accepted span, not yet flushed | Unconfirmed | No | Pipeline may have reported success too early |
| Bulk success, `translog.durability=request`, not yet refreshed | Yes per backend policy | No | Normal state between write and refresh |
| Bulk success, `translog.durability=async`, not yet fsynced | Not guaranteed across crash | Possibly not | Search could even see data before translog syncs |
| Bulk success, refresh completed | Yes per translog policy | Yes | Trace can be queried |
| Bulk item rejected for mapping | No for that item | No | Check poison-pill handling/dead-letter |
| Document deleted by retention/cleanup | Previously durable | No longer | Trace is past retention scope |

### Normal Delay Example

An application sends a span at `10:00:00.000`. Jaeger sync writer sends a bulk request; Elasticsearch acknowledges at `10:00:00.050` after translog fsync. A query at `10:00:00.100` finds nothing because refresh has not run yet. After the next refresh, Query finds the trace.

This is search visibility delay, not data loss. Do not resend the same span just because the first search missed it; unnecessary retries inflate load and complicate analysis.

### Data Loss Example

An application sends a span. Jaeger async writer buffers it and returns success. Moments later, the bulk flush fails due to backend overload. The application already got success so it does not retry; the span is never stored. This is a durability gap caused by premature acknowledgement.

Switching to the sync writer returns bulk errors to the pipeline, yet you must also remove the `batch` processor or configure the exporter queue to wait for results. If backend translog is simultaneously set to `async`, backend acknowledgements still do not guarantee fsync before a crash.

## 11. Verifying with a Trace ID

The clearest verification method is sending a test trace with a known Trace ID and recording UTC timestamps.

### Step 1 — Generate a Test Trace

Use a test app or OTLP generator to emit a trace with:

- An identifiable service name, e.g., `storage-durability-lab`.
- A fixed operation name.
- A test marker attribute, e.g., `lab.run_id=durability-001`.
- The Trace ID recorded from the generator or SDK.
- Send timestamp recorded in UTC.

Never use sensitive data or Trace IDs colliding with production data.

### Step 2 — Record Acknowledgements

Record:

- OTLP response code and timestamp.
- Jaeger receiver/exporter logs.
- Storage writer mode.
- Bulk response or errors, if any.
- Backend cluster/index health.

With direct OTLP ingest, the sync path should return retryable errors to clients when storage writes fail. Clients need sufficient retry budgets to ride out bounded outages.

### Step 3 — Search Immediately by Trace ID

Right after acknowledgement, query Jaeger by Trace ID. If not found yet:

1. Wait for the current refresh interval.
2. Retry the exact same Trace ID.
3. Inspect index refresh settings.
4. Check whether the backend holds documents for that Trace ID.
5. If documents exist yet Query returns nothing, check read aliases, index patterns, and Query storage references.

Do not widen time ranges or switch Trace IDs before confirming the query targets the exact data.

### Step 4 — Cross-Check the Backend

With Elasticsearch/OpenSearch, inspect indices and documents by Trace ID via appropriate APIs or admin tools. Remember Jaeger stores a trace as multiple span documents; one Trace ID can map to multiple documents.

Example checking index settings:

```http
GET jaeger-span-*/_settings?filter_path=*.settings.index.refresh_interval,*.settings.index.translog.durability
```

Example checking cluster health:

```http
GET _cluster/health
```

Replace the example index pattern with your actual index/alias. Avoid heavy wildcard queries on production without assessing load.

### Step 5 — Test After Restart/Failure in a Lab Environment

To verify durability experimentally, use a controlled test environment:

- Write traces and wait for acknowledgements.
- Verify translog durability mode.
- Run a safe lab restart/failure scenario.
- Inspect traces after recovery.
- Compare `request` vs. `async` in isolation if needed to observe the difference.

Never intentionally kill production nodes to test durability. Use fault injection or a dedicated test cluster.

## 12. Diagnosing When the Backend Acknowledged Yet Search Misses Traces

| Symptom | Possible cause | What to check |
|---|---|---|
| Sync bulk success yet Trace ID missing right away | Refresh has not run yet | Check `index.refresh_interval`, wait for refresh, and re-query |
| Trace appears after a steady delay | Near-real-time refresh | Measure time from bulk ack to search visibility |
| Trace stays missing after multiple refresh cycles | Wrong index/alias, write failure, mapping rejection, or Query reading another backend | Check bulk item responses, aliases, and Query storage config |
| OTLP returned success yet no document exists | Jaeger async writer or premature pipeline ack | Check `write_mode`, batch processor, and exporter queue |
| Jaeger logs bulk flush errors while client got no error | Async write mode | Switch to sync and ensure pipeline waits for results |
| Backend returned success yet data vanished after crash | `translog.durability=async` or infrastructure failure beyond assumptions | Check translog settings, replicas, disk, and recovery |
| Bulk HTTP 200 yet one span rejected | Item-level error inside bulk response | Check per-item outcomes and poison-pill handling |
| Trace appears intermittently | Replica/refresh/alias or cluster health anomaly | Check shard allocation, index state, and Query target |
| Old traces vanish | Retention, ILM, rollover, or index cleaner | Check index lifecycle and retention duration |
| Kafka offset committed yet trace missing | Offset committed prior to storage durability | Check `message_marking.after`, sync writer, and `wait_for_result` |

### Isolation Sequence

1. **Check receiver:** did the request reach Jaeger and what was the response code?
2. **Check writer:** is Jaeger using async or sync?
3. **Check pipeline:** is a batch processor or exporter queue acknowledging early?
4. **Check bulk:** did the request succeed and were all individual items accepted?
5. **Check translog:** is the backend using `request` or `async` durability?
6. **Check refresh:** is the document searchable yet?
7. **Check Query:** is Query reading the right cluster, index, and alias?
8. **Check retention:** was the document deleted or outside the search window?

Each step should yield concrete evidence: a response, log, metric, setting, or query output. Never conclude "storage lost data" from a single empty UI search.

## 13. Measuring Latency Between Write Acknowledgement and Search Visibility

Measure both timestamps using a test trace with a known Trace ID:

- `t_ack`: timestamp when Jaeger/OTLP reports write success on the sync path.
- `t_visible`: timestamp when Query first finds the trace.

Visibility delay:

```text
search_visibility_delay = t_visible - t_ack
```

Measure repeatedly across varying load levels. Also record refresh interval, active vs. idle index state, cluster health, and search load. Never treat one isolated measurement as a fixed property of the backend.

Metrics to monitor:

- Jaeger storage exporter write errors.
- Bulk request latency and item-level failures.
- Queue size, queue utilization, and retry counts.
- Elasticsearch/OpenSearch indexing latency, refresh time, and rejected writes.
- Cluster health, shard allocation, disk watermarks, and thread pool rejections.
- Elapsed time from receiver acknowledgement until Query first sees the trace.

If search visibility delay rises while write errors stay flat, inspect refresh and indexing pressure. If write errors climb or exporter queues back up, investigate storage capacity and pipeline backpressure.

## 14. Tuning Without Unintentionally Compromising Durability

### Refresh Interval

Increasing `index.refresh_interval` can boost indexing throughput by refreshing less often, at the cost of higher delay before documents become searchable. This is a trade-off between visibility and resources, not a durability setting.

Lowering refresh intervals makes Search update faster while raising segment creation/merge overhead. Do not set `refresh=true` on every bulk write in high-throughput tracing systems without benchmarking.

### Translog Durability

Setting `index.translog.durability: async` reduces fsync overhead, yet weakens guarantees for acknowledged writes during node crashes. Consider it only if the organization explicitly accepts the risk and can replay from another source. For tracing data relied upon during incidents, weigh the cost of lost traces before changing it.

### Jaeger Write Mode

Jaeger's async writer can raise throughput yet hides bulk flush failures from upstream pipeline stages. The sync writer surfaces write outcomes; pair it with proper queue/retry sizing to absorb latency and outages.

### Queues and Batching

An exporter queue with `wait_for_result: true` batches concurrent requests while keeping callers waiting for results. Tuning `min_size`, `max_size`, `flush_timeout`, queue size, and consumer counts affects throughput, latency, and memory. Large queues alone do not create durability; they work only when acknowledgements and retries are configured properly.

### Backpressure

When storage slows, the system should propagate backpressure to clients or hold Kafka offsets for retry. If every layer acknowledges prematurely, queues overflow or spans vanish silently without applications knowing. Watch queue saturation and retries for early warnings.

## 15. Hands-On Exercise: Distinguishing Durable from Searchable

Objective: verify both timestamps using a test trace.

**Step 1 — Prepare the lab.** Run Jaeger v2 with a dedicated Elasticsearch or OpenSearch instance, never production. Record backend and Jaeger versions.

**Step 2 — Inspect settings.** Confirm `index.translog.durability=request` and record `index.refresh_interval`.

**Step 3 — Configure Jaeger sync.** Set `write_mode: sync`; remove the `batch` processor from the traces pipeline; if using an exporter queue, set `wait_for_result: true`.

**Step 4 — Send a trace.** Emit a trace with a distinct service name, test attribute, and known Trace ID. Record the OTLP acknowledgement timestamp.

**Step 5 — Search immediately.** Search by Trace ID right after acknowledgement. If absent, note the timestamp and wait for refresh.

**Step 6 — Search again.** Re-query after refresh. Record when the trace first appears and calculate visibility delay.

**Step 7 — Inject a controlled storage failure in the lab.** Make the backend reject writes or become briefly unavailable in a controlled test. Verify the sync writer propagates errors back to the pipeline and the client receives a retryable response.

**Step 8 — Compare async writer.** Strictly in the lab, switch `write_mode` to `async`, simulate a bulk flush failure, and inspect logs/metrics. Observe how the pipeline can return success prior to flush failure.

**Step 9 — Document findings.** Separate write acknowledgement, translog durability, refresh, and search visibility. Never collapse them into a single "trace saved" state.

Expected outcome: you prove a document can be durable before it becomes searchable, while also seeing how Jaeger can acknowledge prematurely before storage actually saves data.

## 16. Pre-Production Checklist

- [ ] Receiver acceptance, backend durability, and search visibility clearly distinguished.
- [ ] Elasticsearch/OpenSearch uses `index.translog.durability=request` if ack-aligned durability is required.
- [ ] Primary/replica allocation and cluster health verified.
- [ ] Jaeger `write_mode` chosen intentionally.
- [ ] Risks of Jaeger `write_mode: async` understood.
- [ ] For loss-aware ingest, `write_mode: sync` enabled.
- [ ] No premature-acknowledging `batch` processor in durability-critical pipelines.
- [ ] Exporter queue either disabled or configured with `wait_for_result: true`.
- [ ] If exporter queue batching is enabled, `batch.min_size` > 0 and batch limits tuned.
- [ ] Explicit poison-pill handling policy chosen: fail, drop, or dead-letter.
- [ ] Kafka receiver commits offsets only after pipeline processing succeeds when at-least-once is required.
- [ ] Jaeger async writer distinguished from backend translog async mode.
- [ ] Refresh interval aligned with search freshness needs.
- [ ] Forced refresh per batch disabled in production unless benchmarked.
- [ ] Bulk item-level failures and mapping conflicts monitored.
- [ ] Metrics/logs capture exporter errors, queues, retries, refreshes, and cluster health.
- [ ] Search visibility delay measured using a test Trace ID.
- [ ] Retention, rollover, ILM, and index cleaner properly configured.
- [ ] Appropriate backups/snapshots and recovery procedures in place.

## Conclusion

Durability and search visibility are separate properties. In Elasticsearch/OpenSearch, translog durability governs when the backend acknowledges a durable write; refresh governs when documents appear in search. A bulk request can be durable yet unsearchable during the refresh window. On the Jaeger side, `write_mode: sync` propagates storage errors back through the pipeline, yet works only if the batch processor and exporter queue do not acknowledge prematurely. Check the entire chain from OTLP receiver, writer, pipeline, and translog to refresh and Query before concluding traces were lost.

## References

- [Jaeger v2.23 — Data Durability and Delivery Guarantees](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [Jaeger v2.23 — Elasticsearch Storage and Write Modes](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/)
- [Jaeger v2.23 — OpenSearch Storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/)
- [Jaeger v2.23 — Configuration: Jaeger Storage Exporter](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Elasticsearch — Translog Settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog)
- [OpenSearch — Index Settings: Translog and Refresh](https://docs.opensearch.org/latest/install-and-configure/configuring-opensearch/index-settings/)
- [OpenSearch — Refresh Index API](https://docs.opensearch.org/latest/api-reference/index-apis/refresh/)
- [OpenSearch — Document APIs and Refresh Behavior](https://docs.opensearch.org/latest/api-reference/document-apis/index/)
