# Estimating Spans Per Second, Span Size, and Storage Capacity by Retention

## Objectives and Context

Jaeger v2 receives traces via OpenTelemetry/OTLP, processes spans in the pipeline, and writes them to storage so operators can search and analyze them. When designing a Jaeger backend, three questions directly affect performance and cost:

1. How many spans per second does the system send during normal hours and peak hours?
2. How much storage space does each span occupy after being stored and indexed?
3. How long does the data need to be retained before deletion under the retention policy?

Underestimating causes storage to fill up quickly, write queues to grow, queries to slow down, or old data to be deleted prematurely. Overestimating increases node, disk, replica, and operational costs. Therefore, a capacity plan needs to be based on actual traffic, sampling, measured span size, replication, and headroom for growth.

This lesson belongs to the **Performance and Scaling** chapter of the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module. The objective is to calculate the span rate from request/trace volume, measure span size at the storage layer, estimate primary storage by retention, add replicas and headroom, and then reconcile forecasts against Jaeger and storage backend metrics.

## Distinguishing Trace, Span, and Ingest Rate

A trace describes the path of a request or job across multiple components. A trace consists of one or more spans; each span describes an operation with start/end timestamps, parent-child or link relationships, status, attributes, and events.

Quantities to distinguish:

| Quantity | Meaning | Unit |
|---|---|---|
| Request rate | Number of business requests arriving at the application per second | request/s |
| Trace rate | Number of traces created or sampled and sent per second | trace/s |
| Spans per trace | Average number of spans in a trace | span/trace |
| Span rate | Number of spans Jaeger receives per second | span/s |
| Ingest byte rate | Number of telemetry bytes Jaeger receives per second | byte/s or MiB/s |
| Stored byte rate | Number of storage bytes growing per second after indexing/encoding | byte/s or MiB/s |

You cannot treat request/s as span/s without knowing how many spans each request creates and how many traces sampling retains. One request can create spans at the API gateway, service, database, cache, and message broker; an asynchronous trace can also include consumer spans that run later.

## Estimating Spans Per Second

### Basic Formula

If a service group receives `R` requests/second, each request creates an average of `S` spans, and the trace sampling rate is `P`, the estimated spans sent to Jaeger is:

\[
SpanRate \approx R \times S \times P
\]

Where `P` is expressed as a number from 0 to 1. For example, 25% sampling means `P = 0.25`.

Example: a service processes 2,000 request/s, each request creates an average of 6 spans, and head sampling keeps 25% of traces:

\[
2{,}000 \times 6 \times 0.25 = 3{,}000\;spans/s
\]

This estimate is only accurate when the average span count and sampling rate represent the traffic being measured. For multiple services, you need to sum the contributions of each request group or directly measure the number of spans Jaeger receives.

### Summing by Service and Workload Type

In a real system, API requests, scheduled jobs, Kafka consumers, and background workers may have different spans per request. A separate table can be built:

| Workload | Requests/jobs per second | Average spans per request/job | Sampling | Estimated span/s |
|---|---:|---:|---:|---:|
| API gateway | 2,000 | 2 | 25% | 1,000 |
| Checkout service | 1,000 | 5 | 25% | 1,250 |
| Payment service | 300 | 4 | 50% | 600 |
| Kafka consumer | 500 message/s | 3 span/message | 50% | 750 |
| **Total** | | | | **3,600 span/s** |

Do not sum request rates across services if they process the same distributed request and then multiply by spans-per-trace; that approach can double-count. Choose one of two approaches:

- Calculate from root request/trace rate multiplied by average spans across the entire trace.
- Calculate each independent span/service source and sum them, ensuring spans already counted in another group are not counted twice.

With Kafka, consumer spans may occur after the producer request finishes. Count message processing as a separate workload or use the receiver accepted spans metric to cover the full actual volume.

### Impact of Sampling

Sampling determines which traces are sent to the backend. Head sampling at the SDK usually makes the decision early, before the full trace completes. Tail sampling at the Collector/gateway needs to receive the spans before deciding whether to keep or drop the trace.

The two cases have different impacts:

| Sampling location | Load before sampler | Jaeger storage write load |
|---|---|---|
| Head sampling at SDK | Only spans of selected traces proceed | Roughly equal to sampled spans sent to Jaeger. |
| Tail sampling at Collector/gateway | Collector must receive and buffer candidate spans to make a decision | Storage only receives traces retained after the sampler. |

When sizing Jaeger storage capacity, use the span rate after sampling and before the storage exporter. When sizing CPU, memory, network, and queues for a tail-sampling Collector, you must use the rate before the tail-sampling decision. Do not use the final retention ratio to size the tail sampler's buffer because dropped spans still consume resources in the preceding stage.

Sampling rates can vary by service, environment, error rate, or latency. With tail sampling keeping 100% of error traces but only 5% of successful traces, `P` is a composite rate based on the actual distribution, not a single constant applied to every trace.

### Using Actual Metrics to Verify Forecasts

Jaeger v2 is based on the OpenTelemetry Collector. Internal telemetry usually includes receiver accepted/refused span metrics. Metric names and suffixes can vary depending on Collector version and Prometheus exporter, so check the deployment's metrics endpoint before writing fixed queries.

If the exposed counter is `otelcol_receiver_accepted_spans`, the 5-minute span rate can be estimated with:

```promql
sum(rate(otelcol_receiver_accepted_spans[5m]))
```

To inspect by receiver or instance, preserve the appropriate labels:

```promql
sum by (receiver) (rate(otelcol_receiver_accepted_spans[5m]))
```

For cumulative counters, use `rate()` or `increase()`, not the raw current counter value as span/s. With multiple replicas, do not look only at the total; look for Pods with skewed traffic or rising refused spans.

You can cross-check with:

- Receiver accepted/refused spans to know incoming and rejected volume.
- Processor accepted/dropped spans if the processor emits corresponding metrics.
- Exporter sent/failed spans to know volume delivered to storage.
- Exporter queue size/capacity to spot when the backend cannot drain fast enough.
- Network ingress bytes if you need to calculate OTLP byte rate.

Accepted spans and stored spans are not necessarily equal within the same window due to batching, retries, sampling, processor drops, and write latency. Compare over a sufficiently long interval and investigate discrepancies rather than expecting counters to match instantaneously.

## Measuring Span Size

### OTLP Payload Size Does Not Equal Storage Size

A span can contain:

- Trace ID, span ID, parent span ID, timestamps, name, and kind.
- Status and status description.
- Resource attributes such as `service.name`, environment, host, and container.
- Span attributes such as HTTP method, route, status code, database operation, or messaging destination.
- Events, exception attributes, and stack traces.
- Links to other spans/traces.
- Instrumentation scope and resource metadata.

The protobuf/OTLP size on the wire does not equal the space stored in Elasticsearch/OpenSearch. Storage also includes document structure, inverted index, doc values, metadata, segments, and mapping overhead. Compression can make disk usage lower than some intermediate representations, while indexing can make size larger than the original payload.

Therefore, capacity planning should use **bytes per span at the storage layer** if the goal is storage sizing. Payload bytes per span is still useful for network and Collector memory, but requires a separately measured conversion factor.

### Measuring with Index Statistics

For Elasticsearch/OpenSearch, you can retrieve primary store size and document count for Jaeger indices:

```bash
curl --fail --silent --show-error \
  --user "${ES_USER}:${ES_PASS}" \
  "${ES_URL}/_cat/indices/jaeger-*?v&h=index,docs.count,pri.store.size,store.size"
```

`pri.store.size` is the size of primary shards; `store.size` includes both primary and replica shards. To estimate bytes/span in primary storage:

\[
AvgPrimaryBytesPerSpan \approx \frac{PrimaryStoreBytes}{PrimaryDocumentCount}
\]

For example, an index set with 120 million documents and `pri.store.size` of 180 GiB:

\[
\frac{180 \times 1024^3}{120{,}000{,}000} \approx 1{,}611\;bytes/span
\]

The average is approximately 1.57 KiB/span. Use stabilized indices, excluding active indices currently mid-ingestion or indices with different data types if they do not represent the workload being sized.

### Measuring via Delta Over Time

A single-point measurement can be skewed by segment merges, replica recovery, retention deletion, or older data with a different structure. A better approach is taking two snapshots separated by a sufficiently long interval:

\[
AvgBytesPerSpan \approx \frac{\Delta PrimaryStoreBytes}{\Delta PrimaryDocuments}
\]

For example, over 24 hours:

- Primary store grew by 75 GiB.
- Primary documents grew by 50 million spans.

Average incremental size:

\[
\frac{75 \times 1024^3}{50{,}000{,}000} \approx 1{,}611\;bytes/span
\]

If retention deletes old indices, replica recovery occurs, or a force merge runs during the measurement window, the store size delta no longer reflects only new data volume. Choose a measurement window without major lifecycle events or adjust the figures for those events.

### Measuring OTLP Size for Network Sizing

To estimate network and pre-storage buffers, measure bytes received at the receiver or proxy/gateway over the same window:

\[
AvgOTLPBytesPerSpan \approx \frac{ReceivedOTLPBytes}{AcceptedSpans}
\]

This value depends on batch size, protobuf encoding, compression, and HTTP/gRPC overhead. If a proxy measures compressed bytes while receiver metrics count spans, clearly record whether the measurement uses compressed or uncompressed bytes. Do not substitute `AvgOTLPBytesPerSpan` for `AvgPrimaryBytesPerSpan` when calculating disk space.

## Factors That Increase Span Size

| Factor | Impact | Control measure |
|---|---|---|
| Many span attributes | Increases document size and indexing work | Keep only attributes that support investigation or analysis. |
| High-cardinality values | Increases index size and query cost | Avoid user ID, request ID, or dynamic values as broadly searchable tags. |
| Exception stack traces | One error span can be much larger than normal spans | Keep necessary exceptions, limit length, and avoid logging sensitive payloads. |
| Events and links | Increases number of fields in a span | Emit only events/links with diagnostic value. |
| Repeated resource attributes | Can increase payload or index depending on storage model | Set reasonable resource attributes and avoid redundant metadata. |
| Dynamic operation names | Increases cardinality and index size | Use route templates such as `/orders/{id}` instead of URLs containing IDs. |
| SQL/HTTP payloads | Increases size and data exposure risk | Do not log bodies or queries containing sensitive data unless necessary. |

Do not optimize size by deleting all attributes. Keep fields that identify service, operation, status, dependencies, and errors. The goal is to reduce redundant or low-value metadata without stripping traces of investigative value.

## Formula for Estimating Primary Storage by Retention

Once you have span rate and average primary bytes per span, raw primary capacity can be estimated:

\[
PrimaryStorageBytes \approx SpanRate \times AvgPrimaryBytesPerSpan \times 86{,}400 \times RetentionDays
\]

Where:

- `SpanRate`: spans stored per second after sampling and processor filtering.
- `AvgPrimaryBytesPerSpan`: average size of one span in primary storage, already reflecting index overhead if measured from the backend.
- `86,400`: number of seconds in a day.
- `RetentionDays`: number of days data needs to remain queryable.

If using bytes/span taken directly from `pri.store.size / docs.count`, do not multiply by an index overhead factor again because the measurement already includes observed overhead in the primary index. If using only OTLP payload size, measure the storage amplification factor separately:

\[
StorageAmplification = \frac{PrimaryBytesStored}{OTLPBytesReceived}
\]

Then:

\[
PrimaryStorageBytes \approx OTLPBytesPerSecond \times 86{,}400 \times RetentionDays \times StorageAmplification
\]

These two methods are alternative estimation paths. Do not apply amplification to bytes/span already measured at primary storage, or overhead will be double-counted.

## Calculating Replicas and Headroom

Primary storage is only the logical data volume before multiplying by replicas. If each primary shard has `r` replicas, estimated shard capacity across the cluster is:

\[
ClusterStoreBytes \approx PrimaryStorageBytes \times (1 + r)
\]

Then add headroom for ingest spikes, segment merges, shard relocation, index rollover, and free space needed for safe backend operation:

\[
ProvisionedBytes \approx ClusterStoreBytes \times (1 + HeadroomFraction)
\]

For example, with `r = 1` and 30% headroom, multiply primary storage by `2 × 1.3 = 2.6`. This is an estimate of data storage capacity; when converting to raw disk, also factor in filesystem reserves, disk watermarks, node imbalance, and cluster operational policies. Never plan for disks to regularly hit high or flood-stage watermarks.

Replicas provide node fault tolerance and improve read capacity, but do not replace backups/snapshots. If recovery from accidental deletion, operational error, or cluster-wide failure is required, you must have verified backup/restore procedures.

## Complete Capacity Planning Example

Suppose a production Jaeger deployment has the following measured metrics:

| Parameter | Value |
|---|---:|
| Post-sampling span rate | 5,000 span/s |
| Average primary stored size | 1.5 KiB/span (1,536 bytes) |
| Retention | 7 days |
| Replicas | 1 |
| Headroom | 30% |

Primary storage:

\[
5{,}000 \times 1{,}536 \times 86{,}400 \times 7
= 4{,}644{,}864{,}000{,}000\;bytes
\]

Equivalent to about 4.64 decimal TB (approximately 4.22 TiB) of primary data.

Accounting for one replica:

\[
4.644864\;TB \times (1 + 1) = 9.289728\;TB
\]

Adding 30% headroom:

\[
9.289728\;TB \times 1.3 \approx 12.08\;TB
\]

The cluster needs about 12.1 TB of data storage capacity under these assumptions, before adding separate reserves for filesystem/cluster overhead and backup snapshots. When allocating nodes, ensure every node retains free space below watermarks and shards are evenly balanced; having enough total cluster disk does not prevent an individual node from filling up.

### Traffic Doubling Scenario

If the span rate increases from 5,000 to 10,000 span/s while span size and retention remain unchanged, primary storage and cluster storage scale nearly linearly by 2x. With the same replica/headroom settings:

\[
12.08\;TB \times 2 \approx 24.16\;TB
\]

If sampling drops from 100% to 50% and traffic stays constant, storage can drop by nearly half, but only when sampling occurs before Jaeger storage. With tail sampling, the Collector still has to receive and buffer the larger candidate span volume before dropping traces; do not reduce Collector sizing by the same ratio without measuring pre-sampling load.

## Calculating Span Rate from Time Windows

Traffic is not uniform throughout the day. Using a 24-hour average can underestimate peak ingest and queue capacity. At a minimum, calculate:

- Average span/s over the day.
- P95/P99 span/s over a 1-minute or 5-minute window.
- Peak span/s during major traffic surges.
- Burst duration and the time the backend needs to drain backlog after a burst.

If an accepted spans counter increases by 15 million in 5 minutes:

\[
SpanRate = \frac{15{,}000{,}000}{300} = 50{,}000\;spans/s
\]

This is the 5-minute window average. A 10-second burst can be much higher; use histograms/recording rules or an appropriate scrape interval to observe short-term spikes.

For retention-based storage sizing, use the time-weighted average or actual daily total spans. For sizing CPU, network, receivers, and queues, evaluate peaks and bursts rather than averages alone.

## Retention and Data Lifecycle

Retention is how long data must remain queryable. It does not necessarily match trace duration. A trace may complete in seconds yet be kept for days for incident investigation. Storage backends usually manage lifecycle through their own mechanisms:

- Elasticsearch uses Index Lifecycle Management (ILM) or an equivalent policy.
- OpenSearch uses Index State Management (ISM).
- Cassandra has schema/table-level TTL or time-based deletion mechanisms depending on storage configuration.
- Other backends have their own expiration/retention mechanisms.

For Elasticsearch/OpenSearch, identify the exact index pattern created by Jaeger before applying rollover/delete policies. Do not apply overly broad wildcards that could delete indices from other services or environments. After configuration, verify that the policy actually attaches to both new and existing indices.

### Varying Retention by Environment

| Environment | Reference retention | Purpose |
|---|---|---|
| Local/dev | A few hours to a few days | Learning and short-term debugging. |
| Test/staging | A few days to one week | Investigating tests, regressions, and integration failures. |
| Production | Based on SLOs, incident response, and organizational policy | Supporting incident investigation, operational audits, and retention requirements. |

These are only examples to start the discussion. Production retention must be based on investigative needs, legal/compliance requirements, budget, and sensitive data risk.

### Calculating Retention by Cost

If the storage budget is fixed, you can estimate how many days of data can be retained:

\[
RetentionDays \approx \frac{AvailablePrimaryBytes}{SpanRate \times AvgPrimaryBytesPerSpan \times 86{,}400}
\]

If the budget is total cluster capacity including replicas and headroom, divide by `(1 + replicas) × (1 + headroom)` before calculating primary retention. Ensure `AvailablePrimaryBytes` is the space dedicated to primary data, not total raw disk including OS reserves and watermarks.

Do not adjust retention based solely on theoretical forecasts. Compare against actual index growth, lifecycle deletion lag, and per-node disk usage. If the deletion policy fails, storage usage will keep growing even though retention is configured correctly.

## Storage Sizing vs. Buffer Sizing

Storage retention holds data for days; exporter queues and Kafka buffers typically absorb only short bursts or outages. Do not use retention days to calculate queue memory.

A simple queue estimate:

\[
QueueBytes \approx IncomingBytesPerSecond \times BufferDurationSeconds
\]

For example, OTLP ingest at 8 MiB/s with a desired 30-second buffer:

\[
8 \times 30 = 240\;MiB
\]

This is ideal payload size, excluding queue overhead, object allocation, retries, and in-flight batches. If using Kafka, capacity also depends on replication factor, segment/index overhead, topic retention, and partition count. A Kafka buffer does not replace Jaeger storage retention; after the consumer writes successfully, data still needs to be stored in the Jaeger backend under its own retention policy.

## Growth Forecasting and Periodic Review

A capacity plan should be updated whenever changes occur:

- Request traffic or message throughput increases.
- New services, instrumentation, or span events are added.
- Head/tail sampling changes.
- Additional attributes, exception stack traces, or links are enabled.
- Storage backend, mapping, shard layout, or replica count changes.
- Retention is extended or additional environments are added to the same cluster.

Track weekly or per operational cycle:

1. Average/P95/P99 span rate and accepted/refused rate.
2. Primary store growth/day by index prefix and environment.
3. Average primary bytes/span over a multi-day window.
4. Disk usage per node, not just cluster total.
5. Replica allocation, shard relocation, and index lifecycle status.
6. Exporter queue size, send failures, and storage write latency.
7. Query latency and query cost by lookback window.
8. Projected date to hit disk watermarks if capacity/retention remain unchanged.

If bytes/span increases while span rate stays flat, review attributes/events and mapping. If span rate increases while stored bytes/span stays stable, capacity scales nearly linearly with ingest. If disk grows faster than forecasted, check replicas, index overhead, retention jobs, and data accidentally written from the wrong environment.

## Runbook When Capacity Grows Faster Than Expected

1. Check whether span/s and accepted spans have increased compared to the baseline.
2. Identify changes in sampling, instrumentation, or newly added services.
3. Read `pri.store.size`, `store.size`, and `docs.count` by index prefix.
4. Recalculate primary bytes/span from the delta between two snapshots.
5. Check replica count, shard relocation, and node disk distribution.
6. Confirm ILM/ISM/TTL policies are applied and deletion/rollover jobs are not failing.
7. Check for high-cardinality attributes, events, and large exception payloads.
8. Estimate the date watermarks will be hit at the current growth rate.
9. Choose an action: expand storage, tighten sampling in a controlled way, trim unnecessary metadata, or adjust retention per policy.
10. After making changes, re-measure span rate, bytes/span, query latency, and disk growth to verify the updated forecast.

Do not manually delete indices to free disk space before confirming which environment the index belongs to, whether it is within retention, and whether it is needed for an ongoing incident. Use controlled lifecycle policies unless an incident runbook explicitly approves another action.

## Capacity Planning Checklist

- [ ] Span rate is measured after sampling right before the storage exporter.
- [ ] Peak/P95/P99 are accounted for, not just the daily average.
- [ ] API, background job, and messaging workloads are calculated separately without double-counting.
- [ ] Pre-tail-sampling load is distinguished from post-sampling storage rate.
- [ ] Average bytes/span is derived from primary store size and document count or an equivalent measurement.
- [ ] OTLP payload bytes/span is not mistakenly used as stored bytes/span.
- [ ] Retention days and growth over time are factored in.
- [ ] Replicas, headroom, and disk watermark reserves are included.
- [ ] Index amplification is not counted twice if the measurement comes from the primary index.
- [ ] ILM/ISM/TTL policies target the right index patterns and have been verified in operation.
- [ ] Queue/Kafka buffers are sized separately from storage retention.
- [ ] Bytes/span, disk growth/day, and projected watermark hit date are monitored.
- [ ] A scaling plan and rapid-growth storage runbook are in place.

## Key Takeaways

Jaeger storage depends on the number of spans retained per second, the actual span size after indexing, and the number of retention days. Estimate span rate from request rate, spans per trace, and sampling, then verify using receiver accepted spans. With tail sampling, the Collector still has to process the pre-sampling span volume even though storage only writes the retained portion.

For disk sizing, prefer measuring `pri.store.size / docs.count` on representative indices and use deltas over time to reduce error. Calculate primary storage as `span/s × bytes/span × 86,400 × retention days`, then add replicas and headroom. If using OTLP payload size, measure storage amplification separately and do not double-count overhead. Finally, periodically track peak ingest, per-node disk usage, lifecycle policies, and bytes/span to keep the capacity plan up to date.

## References

- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): backend selection and trace storage characteristics.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): storage extension, exporter, and query configuration.
- [Jaeger v2.23 – Sampling](https://www.jaegertracing.io/docs/2.23/sampling/): sampling and its impact on stored traces.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): span structure, attributes, events, and links.
- [OpenTelemetry Collector – Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): receiver/exporter metrics for measuring pipeline throughput and errors.
- [Elasticsearch – CAT Indices API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cat-indices.html): checking document count and primary/total store size.
- [Elasticsearch – Index Lifecycle Management](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html): rollover, retention, and index lifecycle management.
- [OpenSearch – Index State Management](https://docs.opensearch.org/latest/im-plugin/ism/index/): automating index lifecycle and retention.
