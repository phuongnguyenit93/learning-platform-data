# Testing Storage Outages and Reconciling Sent vs. Stored Traces

A data durability test is valuable only when you know exactly which traces were generated, sent, accepted by the system, write-acknowledged by the backend, and finally searchable in Jaeger. During a storage outage, these milestones decouple: the Collector keeps accepting OTLP and Kafka retains messages, yet the Ingester fails to write to the database; or Jaeger returns early success while subsequent flushes to storage fail.

This hands-on lab creates a controlled set of identifiable traces, tracks counts and states at each layer, intentionally makes storage unreachable in a test environment, and then restores storage and reconciles data. You will exercise two common paths: Collector writing directly to storage and Collector → Kafka → Ingester → storage. The goal is to distinguish which traces were stored, which are awaiting retries, which are merely unsearchable due to refresh lag, and which were genuinely lost or rejected.

Never use this exercise to disrupt production. Run on an isolated lab cluster with separate topics, indices, service names, and test data. An "OTLP success" or "Kafka produce success" outcome is not enough to conclude traces exist in the backend queried by Jaeger Query.

## Learning Objectives

After this lesson, you will be able to:

- Design a trace set with known Trace IDs, Span IDs, and run IDs.
- Build a manifest to reconcile emitted traces and spans against stored data.
- Distinguish client exports, receiver acceptance, Kafka acknowledgements, storage acknowledgements, and search visibility.
- Conduct controlled storage outage tests with rollback readiness.
- Observe differences between Jaeger sync and async storage writers.
- Inspect queues, retries, Kafka consumer lag, and offsets while storage is unavailable.
- Restore storage and verify the pipeline catches up.
- Classify missing traces, late traces, rejected spans, duplicate traces, and retention-expired traces.
- Evaluate at-least-once delivery without assuming exactly-once.
- Write an evidence-backed report using Trace IDs, logs, metrics, and backend queries.

## 1. States to Reconcile

A trace traverses multiple components. Each component confirms something different:

| State | Evidence | What that state confirms |
|---|---|---|
| Generated | Manifest or test generator log | Test created the expected Trace ID and Span ID |
| Client exported | OTLP exporter response/log | Client sent the batch and received a response |
| Collector accepted | Receiver/pipeline telemetry | Collector ingested the request/spans |
| Kafka acknowledged | Producer result and topic offset | Broker accepted the record per producer config |
| Ingester consumed | Consumer group offset/lag | Ingester read records up to a given position |
| Storage acknowledged | Storage writer result, bulk item response | Backend accepted the write operation per durability policy |
| Searchable | Jaeger Query finds the Trace ID | Trace is currently queryable |
| Retained | Re-queried within retention window | Data remains within storage retention |

States do not substitute for one another. Kafka producer success does not mean the Ingester wrote spans to storage. Storage acknowledgement does not mean documents are immediately searchable. Empty search results right after a write do not prove data loss, as Elasticsearch/OpenSearch may not have refreshed yet.

```mermaid
flowchart LR
    A["Generated"] --> B["Client export"]
    B --> C["Collector accepted"]
    C --> D["Kafka acknowledged"]
    D --> E["Ingester consumed"]
    E --> F["Storage acknowledged"]
    F --> G["Searchable in Jaeger"]
    G --> H["Retained until expiry"]
```

In a direct-to-storage path, Kafka acknowledged and Ingester consumed do not exist; the Collector writes via the storage exporter. In a Kafka path, both steps serve as separate checkpoints.

### Never Rely on a Single Aggregate Number

Suppose the generator creates 100 traces, each containing 4 spans. Expected results are 100 unique Trace IDs and 400 unique Span IDs. If Jaeger Search returns 100 traces, that alone does not prove every trace has all 4 spans; inspect the span count within each trace.

Conversely, if the backend stores 400 span documents while the UI returns only 95 traces, check Query filters, index aliases, refresh, retention, and how the backend assembles traces. Reconcile by identifier, not solely by total record counts.

## 2. Preparing the Test Environment

Set up an isolated environment containing:

- A test application or OTLP generator.
- Jaeger v2 Collector.
- Jaeger Query and UI.
- Elasticsearch or OpenSearch as trace storage.
- Kafka and Jaeger Ingester if testing a buffered architecture.
- Prometheus or a telemetry collector for Collector/Jaeger metrics.
- Tools to read logs, inspect topics/consumer groups, and query Trace IDs.

Use separate namespaces, databases/indices, and Kafka topics. Example naming identifiers:

| Component | Lab name |
|---|---|
| Service name | `durability-lab` |
| Run ID | `outage-2026-12-08-a` |
| Kafka topic | `jaeger-durability-lab` |
| Kafka consumer group | `jaeger-durability-lab-ingester` |
| Index prefix | `jaeger-durability-lab` |

These names are examples; actual Jaeger and storage configurations may use different index templates/prefixes. Never alter production indices to run a lab.

### Pre-Flight Checks

- Clocks across generator, Collector, Kafka, Ingester, and storage are NTP-synchronized.
- Storage is healthy and Query points to the right backend.
- Kafka topics already exist if auto-topic creation is disabled on brokers.
- Kafka retention exceeds expected outage plus catch-up duration.
- Trace storage retention is long enough for the test to complete.
- No unexpected cleanup jobs or index rollovers run during the test window.
- Network/storage recovery procedures are ready and tested.
- Logs and metrics cover the entire pipeline.

Record versions of Jaeger, OpenTelemetry Collector, Kafka, and Elasticsearch/OpenSearch. Version differences can affect schemas, components, exporter queues, and metric names.

## 3. Creating a Reconcilable Trace Manifest

Every test trace needs clear identification. Use one shared run ID and distinct Trace IDs. Each trace holds one or more spans with distinct Span IDs, valid parent-child relationships, and a fixed service name.

Example trace metadata:

```yaml
run_id: outage-2026-12-08-a
service_name: durability-lab
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
spans:
  - span_id: 00f067aa0ba902b7
    operation: POST /checkout
    kind: SERVER
  - span_id: b7ad6b7169203331
    parent_span_id: 00f067aa0ba902b7
    operation: payment.authorize
    kind: CLIENT
expected_span_count: 2
```

Trace IDs in this example illustrate the 32-hex-character W3C Trace ID format; Span IDs use 16 hex characters. When using a generator, you can let the SDK generate random IDs and capture them into the manifest from generator logs/output. No need to force manual IDs if your test tool does not support it.

Attach run-marking attributes to resources or spans:

```text
service.name = durability-lab
lab.run_id = outage-2026-12-08-a
deployment.environment.name = lab
```

In this lab, `lab.run_id` isolates test data cleanly. Never add high-cardinality run IDs or request IDs to production metrics without a cardinality management plan.

### What Should the Manifest Store?

| Field | Purpose |
|---|---|
| `run_id` | Groups traces belonging to the same test run |
| `trace_id` | Reconciles a specific trace |
| `span_id` | Confirms which spans were stored |
| `parent_span_id` | Verifies trace structure |
| `service.name` | Confirms service identity |
| `operation` | Matches operations |
| `expected_span_count` | Expected span count inside the trace |
| `generated_at` | UTC timestamp when generator created the trace |
| `sent_at` | Timestamp when client sent the batch |
| `export_result` | Response outcome from client |

Do not record only total trace counts in the manifest. When errors occur, explicit ID lists let you locate the exact missing traces and pinpoint which layer lost them.

## 4. Establishing a Baseline While Storage Is Healthy

Before inducing an outage, run a baseline pass with storage operating normally.

Procedure:

1. Pick a dedicated run ID for the baseline.
2. Generate a fixed set of traces, e.g., 100 traces × 4 spans.
3. Record all Trace IDs and Span IDs in the manifest.
4. Send all traces down the exact ingest path used in the experiment.
5. Record successful batches, failed batches, and export duration.
6. Wait for storage writes and index refresh.
7. Look up every Trace ID in Jaeger Query.
8. Count unique traces and spans within each trace.
9. Record latency from client send until traces become searchable.

Baseline table:

| Metric | Expected value | Actual value |
|---|---:|---:|
| Trace IDs generated | 100 | Recorded from manifest |
| Spans generated | 400 | Recorded from manifest |
| Client export success | 100 traces equivalent | Recorded from responses |
| Trace IDs searchable | 100 | Counted via Query |
| Spans searchable | 400 | Reconciled per Trace ID |
| Missing Trace IDs | 0 | Computed from manifest |
| Duplicate span IDs | 0 | Checked inside traces |

If the baseline already misses traces, do not proceed to fault injection. Fix lab issues first to establish a reliable benchmark.

### Confirm Query and Storage Share the Same Backend

Verify `jaeger_query.storage.traces` matches the backend written to by the Ingester/Collector. If writers write to one cluster while Query reads another, the test will produce false failures despite successful backend writes.

With Elasticsearch/OpenSearch, confirm the index/alias Jaeger Query reads. Never query a separate test index and conclude Jaeger stored the traces.

## 5. Capturing Pre-Outage Telemetry Snapshots

Record baseline state across components:

**Collector**

- Accepted/refused spans.
- Exporter sent/failed spans.
- Queue size and capacity.
- Retry counts and exporter errors.
- OTLP request counts and response codes.

**Kafka (if present)**

- Topic partition count.
- Producer successes/errors.
- Consumer group committed offsets.
- Consumer lag per partition.
- Broker disk usage and under-replicated partitions.

**Ingester**

- Kafka receiver accepted/refused records.
- Storage exporter successes/failures.
- Retries and queue saturation.
- Partition assignments/rebalances.
- Logs containing topic, partition, offset, and Trace ID if available.

**Storage**

- Cluster health.
- Bulk request latency.
- Item-level rejections.
- Indexing pressure and disk watermarks.
- Translog durability and refresh intervals.
- Shard allocation and replica status.

**Query**

- Query errors.
- Search latency.
- Baseline Trace ID results.
- Time from write acknowledgement to search visibility.

Capture snapshots at a consistent UTC timestamp. When comparing post-outage, you must know whether metrics were already elevated beforehand or rose during the experiment.

## 6. Designing a Controlled Outage Scenario

Disrupt storage only in the lab environment. Prefer blocking connections from the Jaeger writer to storage or stopping lab services with a clean rollback mechanism. Never delete indices, delete volumes, or alter schemas to simulate an outage; those test data-destruction scenarios rather than temporary disconnections.

Candidate scenarios:

| Scenario | How to simulate in lab | What to observe |
|---|---|---|
| Storage unreachable | Block network from Collector/Ingester to storage | Timeouts, retries, queues, and write errors |
| Storage restart | Restart test node/service | Unavailability duration and recovery |
| Storage overload | Constrain resources or apply controlled load | 429s, timeouts, queue growth, and backpressure |
| Kafka unavailable | Block Collector to brokers | Producer failures and Collector queues |
| Ingester stopped | Stop Ingester while keeping Kafka running | Rising consumer lag, records retained in topic |
| Partial item rejection | Use a bad-mapping fixture in a lab index | Bulk HTTP status and per-item responses |

Change only one variable at a time. Stopping Kafka, Ingester, and storage simultaneously makes it nearly impossible to isolate which component caused trace loss.

### Preparing Rollback

Before starting, document:

- Current network policies/rules.
- Replica counts or service states.
- Kafka topic and consumer group names.
- Storage endpoints and health.
- Rollback commands or procedures.
- Owner responsible for monitoring the lab.

Pick an outage duration shorter than Kafka retention and queue endurance. If consumer lag exceeds retention limits, records can expire before the Ingester processes them.

## 7. Scenario A: Collector Writes Directly to Storage

In the direct path, the Collector receives OTLP and passes spans to the Jaeger Storage exporter. No Kafka exists to hold records after the Collector publishes.

```mermaid
flowchart LR
    A["OTLP generator"] --> B["Jaeger Collector"]
    B --> C["Storage exporter"]
    C --> D[("Elasticsearch / OpenSearch")]
    D --> E["Jaeger Query"]
```

### Testing with the Sync Writer

When using Elasticsearch/OpenSearch, set `write_mode: sync` so the writer waits for the Bulk API and returns errors when the backend fails to write. For acknowledgements to propagate back to the receiver, the traces pipeline must contain no early-acknowledging components; if an exporter queue is used, set `wait_for_result: true`.

While storage is blocked:

1. Send a batch with new Trace IDs.
2. Record OTLP client responses.
3. Observe storage exporter errors and retries.
4. Check queue size and backpressure.
5. Restore storage.
6. Wait for retries to complete.
7. Search all Trace IDs in the manifest.

Expected outcome with a properly configured sync path: storage errors propagate back to clients or hold requests open; after storage recovers, retries succeed. Do not conclude traces were lost merely because requests returned errors during the outage; clients may need to retry batches per policy.

### Testing with the Async Writer

In the lab only, switch to `write_mode: async` and repeat the same scenario. The writer may accept spans into a buffer and return success before bulk flushing completes. If flushing fails, Jaeger logs/metrics may record errors after the client already received success.

Compare both runs:

| Observation | Sync writer | Async writer |
|---|---|---|
| Storage unavailable | Errors can propagate back to pipeline | Client may already have received success before flush |
| Backpressure | Can propagate back to receiver/client | Buffer can absorb temporarily |
| Client-side retries | Can rely on returned errors | Cannot retry batches already reported as success |
| Evidence to inspect | Bulk responses, receiver errors, retries | Async flush errors, buffer/worker metrics |
| Primary risk | Latency and queue pressure | Premature acknowledgement and span loss on flush errors |

Never conclude from a single async run that all spans are lost. Outcomes depend on flush timing, buffer size, and outage duration. Reconcile every Trace ID in the manifest.

## 8. Scenario B: Kafka Retains Records During a Storage Outage

In the Kafka architecture, the Collector publishes spans to a topic. The Ingester reads the topic and writes spans to storage. While storage is unreachable but Kafka stays up, the Collector keeps publishing and Kafka retains records within retention.

```mermaid
flowchart LR
    A["OTLP generator"] --> C["Collector"]
    C --> K[("Kafka topic")]
    K --> I["Ingester"]
    I -. storage unavailable .-> S[("Trace storage")]
    S --> Q["Jaeger Query"]
```

During the outage:

- Producers continue receiving acknowledgements from Kafka.
- Consumer lag grows because the Ingester cannot complete storage writes.
- If offsets commit only after pipeline processing succeeds, Kafka keeps records for retries.
- Jaeger Query does not yet see traces not written to the backend.

### Conditions for At-Least-Once

To test at-least-once, configure the entire path from Kafka receiver to storage:

- Kafka receiver uses `message_marking.after: true`.
- `message_marking.on_error: false` so failing records are not skipped.
- No batch processor acknowledging before storage writes complete.
- Exporter queue enables `wait_for_result: true`.
- Queue enables `block_on_overflow: true` if delivered records must wait while storage is slow.
- Retries do not drop batches prematurely.
- Elasticsearch/OpenSearch uses `write_mode: sync`.
- Poison pills have a clear handling policy.

Core configuration excerpt:

```yaml
receivers:
  kafka:
    brokers: [kafka-1:9092, kafka-2:9092]
    traces:
      topics: [jaeger-durability-lab]
      encoding: otlp_proto
    message_marking:
      after: true
      on_error: false

processors: []

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store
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

This is a core excerpt, not a full Ingester config file. Add brokers, Jaeger Storage extension, backend settings, service pipelines, and security for your environment. Never copy the example queue size without checking memory limits.

### Observing During the Outage

1. Send a new batch with a distinct run ID.
2. Confirm the Collector published records to the topic.
3. Record initial committed offsets and consumer lag.
4. Make storage unavailable for the planned window.
5. Confirm the Ingester receives write errors and retries.
6. Verify offsets do not advance past unprocessed records.
7. Monitor Kafka disk/retention and Ingester queues.
8. Search Trace IDs in Jaeger Query; traces not yet written to storage will not appear.

If offsets still advance while storage cannot write, inspect message marking, batch processors, exporter queues, and write mode. Premature offset commits let Kafka expire records by retention before traces are stored.

## 9. Restoring Storage and Waiting for Pipeline Catch-Up

Once the outage window ends:

1. Restore network or storage services.
2. Wait for cluster health to return to a writable state.
3. Confirm the Ingester reconnects and retries batches.
4. Watch storage exporter errors drop.
5. Watch consumer lag shrink per partition.
6. Wait for committed offsets to reach the log tail at normal pace.
7. Confirm queues no longer hold abnormal backlogs.
8. Wait for refresh/indexing so traces become searchable.
9. Look up every Trace ID in the manifest.
10. Verify span counts and parent-child relationships.

Do not end the test merely because consumer lag hit 0. Confirm storage writes succeeded and Query can read the data. Conversely, if traces are searchable yet lag remains high, other records may still be pending processing.

### Catch-Up Time

If post-recovery Ingester speed only matches current producer rate, consumer lag will not drop. To catch up, processing capacity must exceed incoming rate so lag decreases:

```text
net_drain_rate = ingester_processing_rate - incoming_rate

catch_up_time ≈ backlog_records / net_drain_rate
```

If `net_drain_rate` is zero or negative, the system cannot catch up while traffic continues. Scale processing capacity, reduce traffic, or increase partitions/Ingesters appropriately.

Never scale Ingesters beyond useful partition counts. A consumer group cannot process one partition across multiple concurrent consumers; partition count caps parallelism.

## 10. Reconciling Sent Traces Against Stored Traces

Once the pipeline stabilizes, compare the manifest against Query and backend outcomes.

### Reconciling by Trace ID

For each Trace ID in the manifest, assign one final state:

- **Found complete:** trace exists and contains all expected spans.
- **Found partial:** trace exists but misses one or more Span IDs.
- **Not found:** Query returns no trace.
- **Duplicate/overlap:** spans or traces appear repeated due to retry/replay.
- **Rejected:** evidence shows backend item rejection.
- **Pending:** records still sit in Kafka or retry queues; not yet declared lost.

Example table:

| Trace ID | Expected spans | Found spans | Status | Evidence |
|---|---:|---:|---|---|
| T1 | 4 | 4 | Found complete | Query trace details |
| T2 | 4 | 3 | Found partial | Missing Span ID from manifest |
| T3 | 4 | 0 | Pending | Kafka lag still holds records |
| T4 | 4 | 0 | Not found | Gone from topic, absent in storage |
| T5 | 4 | 4 | Found complete | Retry/replay succeeded |

Trace IDs in the table are illustrative labels. In real reports, use actual IDs from the manifest.

### Reconciling by Span ID

Trace IDs show whether a trace appeared. Span IDs show whether the trace is complete. Reconcile by `(trace_id, span_id)` pairs to catch partial traces and duplicate retries.

Also verify:

- Parent span IDs exist.
- Span kinds match client/server correctly.
- Service names are consistent.
- Timestamps fall within the searched time range.
- Run ID attributes survived processors.

A trace with the right span count yet missing its parent span can still render an incomplete structure. Do not only count spans; verify their relationships.

### Reconciliation Formulas

Compute:

```text
trace_coverage = unique_trace_ids_found / trace_ids_generated

span_coverage = unique_span_ids_found / span_ids_generated

missing_trace_count = generated_trace_ids - found_trace_ids

missing_span_count = generated_span_ids - found_span_ids
```

Reconcile over the same run ID and time window. If Query caps returned results, do not use displayed result count as the total count; query each Trace ID individually or use properly paginated APIs.

## 11. Distinguishing Data Loss from Unsearchable Data

A trace missing from UI results can belong to several cases:

| Observation | Likely interpretation | Next step |
|---|---|---|
| Records still in Kafka, lag rising | Not yet processed by Ingester | Wait for recovery/catch-up |
| Ingester reads records yet storage writes retry | Not yet successfully stored | Check storage errors and retries |
| Storage acknowledged, Query shows nothing | Likely awaiting refresh or Query reading wrong alias | Wait for refresh, inspect index/alias |
| Backend holds documents yet Trace ID query is empty | Query points to wrong backend/index or bad filter/time range | Inspect Query storage reference |
| Bulk items hit mapping rejections | Spans were rejected | Inspect item-level responses, poison pills/DLQ |
| Offsets committed, records expired retention, storage lacks spans | Likely lost due to premature commits | Check message marking and acknowledgement path |
| Traces existed then vanished later | Retention/ILM/cleanup deleted data | Check index lifecycle and TTL |
| Trace has partial spans | Some batches/spans failed or were filtered | Reconcile Span IDs, processors, and retry logs |

With Elasticsearch/OpenSearch, a bulk request returning HTTP success can still contain item-level rejections. Inspect every item in the response; HTTP 200 alone is insufficient.

If storage acknowledged writes under translog durability yet Search does not show documents yet, wait for refresh before retrying. Unnecessary retries create duplicate data and add load.

## 12. Evaluating Duplicates and At-Least-Once

At-least-once means records are reprocessed whenever the system lacks a confirmed completion; duplicates are therefore an expected possibility.

Example:

1. Ingester writes traces successfully to storage.
2. Process stops before Kafka offset commits.
3. Consumer group restarts from the old offset.
4. The same record is read and written again.

Do not call this exactly-once. Storage idempotency, how Jaeger writes spans, and document keys determine whether replays create physical duplicates or overwrite/update the same IDs. Verify your specific backend instead of assuming.

When reconciling:

- Compare unique Trace IDs.
- Compare unique Span IDs within each Trace ID.
- Inspect physical document counts if backend access permits.
- Check whether timestamps/attributes were rewritten differently.
- Record retry/replay counts and offset resets.

Seeing a trace once in the UI does not prove the backend holds only one document. Query may merge or reconstruct traces from multiple span records. To verify physical duplicates, inspect backend indices per Jaeger's schema and Trace ID/Span ID.

## 13. Metrics and Logs to Monitor

Exact metric names depend on Collector/Jaeger and exporter versions. Inspect the live metrics list from your telemetry endpoint rather than assuming all distributions share identical names.

| Layer | Data to observe | Question |
|---|---|---|
| OTLP client | Export requests, successes/failures, retries | Did generator send all batches? |
| Collector receiver | Accepted/refused spans | How many did Collector ingest? |
| Kafka producer | Produce requests/errors, ack latency | Did brokers receive records? |
| Kafka broker | Partition health, disk, ISR, retention | Are records still retained? |
| Kafka consumer | Lag, committed offsets, rebalances | How far has Ingester read? |
| Ingester exporter | Storage write errors, retries, queues | Were spans written? |
| Elasticsearch/OpenSearch | Bulk latency, item failures, refresh, shard health | Did backend accept and publish documents? |
| Jaeger Query | Search errors, latency, storage target | Is Query reading the right backend? |

Several common Collector queue and exporter metrics carry the `otelcol_` prefix; the Kafka receiver may publish offset lag metrics. Exact metric names and labels must be verified on your running version.

### Correlating Logs by Identifier

In the lab, set log levels high enough to record:

- Run ID.
- Trace ID if logged by components.
- Kafka topic, partition, and offset.
- Consumer group.
- Storage index/backend.
- Error type and retry attempt.
- UTC timestamp.

Never leave prolonged debug logging enabled in production if logs can leak sensitive attributes or generate excessive volume. In the lab, bound test durations and use synthetic data only.

## 14. Designing Outage Duration and Capacity

Outages must last long enough to observe queue/lag growth without exceeding planned retention or capacity.

### Estimating Backlog

A rough estimate:

```text
backlog_records = incoming_records_per_second × outage_seconds
```

Approximate backlog volume:

```text
backlog_bytes = backlog_records × average_record_size
```

For example, 2,000 records/second over 5 minutes produces about 600,000 records. At a 2 KB average serialized size, payload data is roughly 1.2 GB before replication, index overhead, segments, and metadata.

This is only a starting estimate. Use actual record sizes, compression ratios, replication factors, and broker overhead for disk sizing.

### Catch-Up Capacity

If producers continue sending while the Ingester drains backlogs, Ingester capacity must exceed incoming rates so lag drops:

```text
net_drain_rate = ingester_processing_rate - incoming_rate

catch_up_time ≈ backlog_records / net_drain_rate
```

If `net_drain_rate` is zero or negative, the system cannot catch up while traffic continues. Increase processing capacity, throttle traffic, or scale partitions/Ingesters accordingly.

### Queues and Backpressure

- Small queues fill quickly during prolonged storage outages.
- Large queues consume RAM and can mask bottlenecks longer.
- `block_on_overflow: true` blocks callers on full queues, yet can stall Kafka partition progress.
- Kafka retention must be long enough for records to wait until storage recovers.
- Never substitute oversized queues for capacity planning.

## 15. Checking Retention After an Outage

Kafka retention and trace storage retention are independent policies:

- Kafka retains records until topic policies delete log segments, regardless of whether consumers read them (within cleanup policies).
- Trace storage retains spans per TTL, index lifecycle, rollover, or cleanup jobs.
- Dead-letter storage carries its own retention for rejected spans.

Before running an outage test, verify:

1. Kafka retention exceeds outage + recovery + catch-up time.
2. Topics have sufficient disk headroom at current replication factors.
3. Storage trace retention will not delete lab data before reconciliation.
4. Index rollover/ILM will not break Query aliases pointing to indices holding test traces.
5. Dead-letter retention lasts long enough to investigate mapping errors.

After recovery, query traces by ID and inspect timestamps. If records survived in Kafka yet had already passed trace storage retention upon ingestion, traces may be written and immediately cleaned up before you search for them.

## 16. Capstone Exercise: Full Outage Run with Complete Reconciliation

Goal: produce a report for a controlled storage outage accounting for how every trace in the test set was handled.

### Phase A — Baseline

1. Choose run ID `outage-lab-a`.
2. Generate 100 traces, 4 spans each.
3. Save a manifest with Trace IDs, Span IDs, and creation timestamps.
4. Send via your chosen direct or Kafka path.
5. Wait for traces to become searchable.
6. Verify 100/100 Trace IDs and 400/400 Span IDs.
7. Save snapshots of metrics, consumer offsets/lag, and storage health.

### Phase B — Outage

1. Confirm rollback is ready.
2. Make test storage unavailable via network block or stopping the lab service.
3. Generate 50 new traces with run ID `outage-lab-b`.
4. Send traces during the outage.
5. Record client/Collector responses.
6. If using Kafka, record producer outcomes, topic offsets, and consumer lag.
7. Observe Ingester retries, storage errors, and queue pressure.
8. Do not delete topics, offsets, or indices during the run.

### Phase C — Recovery

1. Restore storage.
2. Confirm the cluster accepts writes again.
3. Wait for Ingester retries and consumer lag to decline.
4. Inspect storage exporter errors and queues.
5. Wait for refresh/search visibility.
6. Query all Trace IDs across both runs.
7. Count spans and verify parent-child relationships.
8. Reconcile duplicates/replays and rejected records.

### Phase D — Classification

Each Trace ID receives one final status:

- Complete: all spans present and searchable.
- Partial: missing spans.
- Replayed: re-read/rewritten after retries.
- Rejected: evidence of backend rejection.
- Pending: still in Kafka/queues/retries.
- Missing: absent from Kafka, queues, and storage after the pipeline stabilized and before retention expiry.

Mark Missing only after ruling out remaining backlogs, active retries, and refresh delays. If you cannot prove a record is gone from every layer, label it Unknown/Pending rather than claiming data loss.

## 17. Result Report Template

Record outcomes per run ID to compare configurations:

```text
Run ID: outage-lab-b
Topology: Collector -> Kafka -> Ingester -> OpenSearch
Jaeger version:
Kafka version:
Storage version:
Outage start UTC:
Outage end UTC:

Generated traces:
Generated spans:
Client export success:
Collector accepted:
Kafka records produced:
Ingester records consumed:
Storage write success:
Storage write failures:
Trace IDs searchable:
Span IDs searchable:
Complete traces:
Partial traces:
Duplicates/replays:
Rejected spans:
Pending records:
Missing traces:

Peak consumer lag:
Peak exporter queue:
Storage recovery time:
Catch-up time:
Search visibility delay:
Kafka retention remaining:
Trace storage retention:

Conclusion:
Evidence:
Follow-up:
```

This template separates counts per layer. For direct paths, mark Kafka/Ingester fields as N/A and note why. When retries occur, report retry counts alongside unique identifiers; never add retry attempts into unique sent trace counts.

### Coverage Metrics

```text
trace_coverage_percent =
  unique_trace_ids_found / trace_ids_generated × 100

span_coverage_percent =
  unique_span_ids_found / span_ids_generated × 100

partial_trace_count =
  count(trace_id where found_span_count < expected_span_count)
```

Compute coverage once the pipeline stabilizes and within the same retention window. With sampling, include only traces intentionally emitted by the generator in the manifest; do not compare against total application requests if sampling dropped requests prior to export.

## 18. Conclusions Not to Jump To Prematurely

- **OTLP success does not always mean durable storage.** Verify writer mode and pipeline acknowledgements.
- **Kafka producer success does not mean Jaeger Query sees traces.** The Ingester must still consume and write to the backend.
- **Advancing consumer offsets do not always prove storage writes succeeded.** Check message marking and exporter `wait_for_result`.
- **Empty search immediately after writing does not prove data loss.** Check refresh and Query targets.
- **Zero consumer lag does not prove every trace is complete.** Reconcile Trace IDs and Span IDs.
- **At-least-once is not exactly-once.** Retries/replays can create repeated writes.
- **A Trace ID appearing does not prove all spans were stored.** Check span counts and parent references.
- **Backend recovery cannot recover records past Kafka retention or prematurely committed offsets.** Check offsets, retention, and storage.
- **A successful lab test does not prove production shares identical durability.** Topologies, load, replication, disks, and networks differ.

## 19. Pre-Test and Post-Test Checklist

### Before Testing

- [ ] Running only in an isolated lab, never touching production storage/topics.
- [ ] Have a manifest of Trace IDs and Span IDs.
- [ ] Full baseline completed prior to outage injection.
- [ ] Component clocks synchronized to UTC.
- [ ] Storage backend and Query references verified.
- [ ] Kafka topics, partitions, replication, and retention documented.
- [ ] Captured pre-outage snapshots of metrics/logs/offsets.
- [ ] Have a rollback plan and bounded outage duration.
- [ ] Queues/disks sized for expected backlog.
- [ ] Trace storage retention exceeds test duration.

### During Outage

- [ ] Changing only one variable at a time.
- [ ] Recorded outage start/end timestamps.
- [ ] Recorded client responses and Collector accepted/refused counts.
- [ ] Monitored producer acknowledgements if using Kafka.
- [ ] Monitored consumer lag and offsets per partition.
- [ ] Monitored storage write errors, retries, and queues.
- [ ] Did not reset offsets or delete records to tidy results.
- [ ] Did not mark traces as Missing while still Pending.

### After Recovery

- [ ] Storage cluster is healthy and accepting writes.
- [ ] Ingester retries completed or remaining backlog explained.
- [ ] Consumer lag and exporter queues stabilized.
- [ ] Waited for refresh/search visibility.
- [ ] Reconciled every Trace ID and Span ID.
- [ ] Classified complete, partial, rejected, replayed, pending, and missing.
- [ ] Checked Kafka retention and trace storage retention.
- [ ] Saved report, logs, metrics, and query evidence.
- [ ] Rolled back network rules or fault-injection settings.
- [ ] Confirmed the lab returned to a healthy state.

## Conclusion

Storage outage testing must track the entire trace lifecycle: generated, exported, accepted, buffered, consumed, storage-acknowledged, and searchable. Direct paths depend on Jaeger writers and pipeline acknowledgements; Kafka paths add producers, partitions, consumer offsets, and retention. After storage recovers, wait for retries/catch-up and refresh, then reconcile every Trace ID and Span ID in your manifest. Declare data loss only after ruling out records still sitting in queues/Kafka, active retries, search visibility delays, and retention expiry. Identifier-based verification cleanly separates late data, partial traces, replays, and true data loss.

## References

- [Jaeger v2.23 — Data Durability and Delivery Guarantees](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [Jaeger v2.23 — Kafka Buffer](https://www.jaegertracing.io/docs/2.23/storage/kafka/)
- [Jaeger v2.23 — Elasticsearch Storage](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/)
- [Jaeger v2.23 — OpenSearch Storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/)
- [Elasticsearch — Translog Settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog)
- [OpenSearch — Index Refresh API](https://docs.opensearch.org/latest/api-reference/index-apis/refresh/)
