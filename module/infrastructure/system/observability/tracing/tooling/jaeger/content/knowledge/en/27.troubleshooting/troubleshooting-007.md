# Spans Not Stored Due to Mapping, Document Limits, or Backend Overload

A trace may be exported successfully by an application over OTLP yet one or more spans fail to appear in Jaeger. The cause may lie in the Collector pipeline, the storage exporter, or the storage backend. With Elasticsearch/OpenSearch, common issues include mapping conflicts, mapping explosions, oversized documents, bulk requests exceeding limits, full write queues, disk watermarks, or backends rejecting writes due to overload.

It is important to determine at which layer the span stopped. Receiver acceptance of OTLP does not mean storage durably persisted the data. The Bulk API can return HTTP 200 even while individual items inside fail. A mapping error may affect only spans containing a specific attribute, while most other traces continue to be stored. Therefore, investigate by Trace ID, timestamp, exporter logs, and per-document write outcomes rather than looking solely at overall request success counts.

## 1. Understanding the Path from OTLP to Storage

In Jaeger v2, traces typically pass through an OpenTelemetry Collector-based receiver and pipeline before being written to storage:

```text
Application / OpenTelemetry SDK
          |
          | OTLP export
          v
Jaeger v2 OTLP receiver
          |
          v
Processors
  memory_limiter / attributes / batch
          |
          v
Storage exporter
          |
          | bulk or write request
          v
Elasticsearch / OpenSearch / other backend
          |
          v
Jaeger Query
```

Some architectures place an OpenTelemetry Collector gateway, Kafka, or a separate storage writer between the receiver and backend. In those cases, every hop must be inspected. Exporter names, metrics, and config schemas depend on the Jaeger v2 distribution and running component versions; do not assume every Jaeger v2 deployment uses the same storage exporter.

Milestones to distinguish:

| Milestone | What is confirmed | What is not yet confirmed |
|---|---|---|
| OTLP receiver returns success | Request was accepted by the receiver/pipeline per component semantics | Spans are not guaranteed to be exported or stored |
| Processors complete | Spans passed through pipeline processors | Exporter may not have sent yet or may be queued |
| Exporter reports sent | Exporter sent successfully based on the response it received | Backend responses and bulk item errors still need checking |
| Backend confirms item write | Document accepted by backend per its write semantics | Replication, refresh, and durability depend on backend config |
| Jaeger Query finds trace | Data is readable along the Query path | Does not prove every span in the trace was stored |

If the backend returns an error, the exporter may retry, enqueue the request, or drop data depending on the component and config. Check exporter logs and metrics for actual semantics; do not infer them from a single HTTP status.

## 2. Identifying Symptoms Before Changing Configuration

Record details of a missing trace:

- Trace ID and Span ID if available from the application or logs.
- Service name, operation, environment, and send timestamp.
- Expected span count vs. actual span count appearing in Jaeger.
- OTLP endpoint, protocol, and Collector/Jaeger instance receiving the request.
- Jaeger, Collector, and Elasticsearch/OpenSearch versions.
- Index/alias configured for trace storage at the time of the incident.
- Exporter errors, backend response body, and request ID if present.

Classify symptoms:

| Symptom | Cause group to inspect |
|---|---|
| No new spans appear at all | Storage unavailable, exporter auth/network, queue, or backend overload |
| Only spans with a specific attribute are missing | Mapping conflict, inconsistent data types, or oversized document |
| Spans from a new service fail to write after rollout | Stale index template, new field mapping, or new service/resource attributes |
| Bulk request returns success yet some spans are missing | Bulk item-level failures or partial writes |
| Trace appears delayed and becomes complete later | Retries, queue backlog, Kafka lag, indexing/refresh delay |
| Small spans write fine but spans with many events/attributes fail | Document size, field count, nested objects, or payload limits |
| Write failures coincide with disk/heap/queue pressure | Backend overload or cluster block |

Do not blame storage for lost spans if the SDK sampled/dropped them before export or a Collector filter dropped them. Check receiver accepted/refused, processor drops, and exporter sent/failed to tell them apart.

## 3. What Is Mapping in Elasticsearch/OpenSearch?

Mapping describes how the backend interprets fields in a document: data types, indexing behavior, analyzers, object structures, and search options. Trace storage converts spans and metadata into documents or corresponding storage structures. When a field has already been created with an incompatible type, the backend may reject new documents.

For example, one service sends attribute `http.status_code` as an integer, while another service sends the same key as a string:

```json
{
  "attributes": {
    "http.status_code": 200
  }
}
```

Another document might send:

```json
{
  "attributes": {
    "http.status_code": "OK"
  }
}
```

If mapping defines that field as numeric, the string value can trigger a parsing error. Conversely, if mapped as keyword/string, numeric values may be coerced or rejected depending on mapping and backend settings. Inspect the actual error rather than guessing.

Mapping conflicts also occur when the same field is a scalar in one document and an object in another:

```json
{ "client": "mobile" }
```

```json
{ "client": { "name": "mobile", "version": "5.2" } }
```

The backend cannot treat the same field path as both a string and an object within a standard mapping. Standardize the schema or rename fields before writing.

## 4. Mapping Conflicts from Inconsistent Attribute Types

OpenTelemetry attributes can come from multiple languages and instrumentation libraries. One service may send an integer, another a string, or the same key may change type after a library upgrade.

Common cases:

- Integer vs. string: `retry.count = 3` vs. `retry.count = "three"`.
- Boolean vs. string: `cache.hit = true` vs. `cache.hit = "true"`.
- Timestamp/date vs. text: one service sends a timestamp, another sends a status label.
- Scalar vs. object: `user` is a string in one place and an object in another.
- Arrays with mixed element types or changing structures.
- Attribute keys reused with different meanings across two services.

To fix this, unify semantic meaning and data types before export. You can use Collector `attributes`/`transform` processors to rename or convert certain fields where supported by the component; verify conversion capabilities and semantics for your exact processor version. If two fields carry different meanings, use distinct keys like `client.name` and `client.id` rather than forcing them into one field.

Do not mechanically cast every attribute to strings. Doing so avoids some conflicts but breaks numeric range queries, sorting, and aggregations. Standardize around semantic conventions and query use cases.

## 5. Mapping Explosion and Field Count Limits

Mapping explosion occurs when an index continually accumulates new fields. A common source is dynamic attribute keys—for example, creating a distinct field name per customer or per request:

```text
customer_1001.region
customer_1002.region
customer_1003.region
...
```

Or instrumentation flattening every key from an uncontrolled map into document fields. Rising field counts bloat mappings, increase heap/cluster-state pressure, and eventually hit the backend's field limit. Once exceeded, the backend typically rejects new fields or documents depending on configuration and version.

Distinguish **field cardinality** from **mapping field count**:

- Field count is the number of field names declared in the mapping.
- Cardinality is the number of distinct values for a single field.

A `user.id` field with millions of distinct values can cause cardinality/aggregation issues, yet does not create millions of mapping fields. By contrast, an attribute map generating thousands of distinct key names rapidly inflates mapping field count.

Inspect mappings and field counts:

```http
GET /jaeger-*/_mapping
GET /jaeger-*/_field_caps?fields=*
```

Index prefixes may vary with storage config. `_field_caps` can return large responses on wide indexes; narrow scope by index or time window if supported by the backend. Use appropriate monitoring/APIs to count mapping fields instead of dumping huge mappings into a terminal in production.

## 6. Checking Index Templates and Aliases

Jaeger storage often relies on pre-created index mappings/templates or deployment-managed lifecycle workflows. If a template is not applied to a new index, the backend may dynamically map fields from the first arriving document; subsequent documents with different types will fail.

Check:

1. Current alias/index the Jaeger exporter writes to.
2. Whether the newest created index has the expected template applied.
3. Whether the template pattern matches the index prefix and rollover naming.
4. Whether template priority is overridden by another template.
5. Whether mappings differ between old and new indexes.
6. Whether the Jaeger storage bootstrap/init job ran successfully.
7. Whether the storage exporter identity has document write permissions without being confused with template admin permissions.

Example checking index templates in Elasticsearch/OpenSearch (exact APIs may vary by version):

```http
GET /_index_template
GET /_index_template/jaeger*
GET /_cat/aliases?v
GET /_cat/indices/jaeger-*?v
```

If the deployment uses legacy template APIs or custom index management, check the corresponding APIs. Do not apply Jaeger templates from another release without confirming schema compatibility; field names and index layouts can change across storage versions.

## 7. Existing Mappings Usually Cannot Change Type Directly

In Elasticsearch/OpenSearch, once a field is indexed with a given type, it typically cannot be changed to an incompatible type via a simple mapping update. For example, a numeric field cannot be converted directly into an object within the same index.

A safe remediation workflow is usually:

1. Identify the conflicting field and its current mapping.
2. Define the right schema for new data.
3. Update the index template for future indexes.
4. Choose how to create/roll over to a new index with the right mapping.
5. If old data must be retained, plan a reindex or transform into a new index.
6. Verify Jaeger's read alias/path points to the right index set.
7. Delete old indexes only after verifying backups, retention, and rollback capability.

Do not delete production indexes just to force mapping recreation. Doing so destroys trace history and disrupts investigations. Reindexing can consume substantial time, disk, and CPU; execute it under backend procedures with snapshots and an approved maintenance window.

## 8. Dynamic Mapping and Attribute Controls

Dynamic mapping is convenient when documents introduce new fields, but unsuitable for uncontrolled attribute keys. You can reduce risk by:

- Standardizing resource/span attribute keys around semantic conventions.
- Using an allowlist for fields permitted to be indexed/searched.
- Renaming dynamic keys into a stable field and storing values in an appropriate format.
- Using map/flattened structures if supported by the backend and Jaeger query model.
- Using `dynamic: false` or suitable mapping policies for sections not needing indexing, after confirming query impact.
- Capping new fields and alerting on mapping growth.

Note: `dynamic: false` can preserve fields in `_source` without creating indexable fields in the way users expect. That can prevent attributes from being searchable via Query filters. Choose policies based on required queries; never disable dynamic mapping index-wide without testing.

Collector `transform`/`attributes` processors can filter or normalize certain attributes before storage. Before dropping a field, check whether it is needed for incident response, compliance, or correlation. Document the rationale and policy owner.

## 9. Oversized Documents and Payload Limits

A span can carry many attributes, events, links, exception stack traces, or large text values. When converted to a storage document, payloads can exceed limits in the backend, proxy, or exporter. Limits to distinguish:

| Limit | Where it sits | Symptom |
|---|---|---|
| OTLP request/message size | SDK, receiver, or gRPC/HTTP server | Client export fails before full pipeline processing |
| Collector batch/request size | Processor or exporter | Batch too large; request rejected or split unexpectedly |
| Proxy/load balancer body size | Ingress/gateway between Collector and backend | HTTP 413 or connection reset |
| Bulk request size | Elasticsearch/OpenSearch HTTP endpoint | Entire bulk request rejected even though individual docs are valid |
| Document/field limits | Backend mapping/indexing | Specific item fails due to oversized doc, field/nested limit, or parse error |
| Storage-specific limits | Backend/plugin | Backend-specific error code or exception |

HTTP 413 typically indicates a request body exceeded a limit at an HTTP layer. Yet the bulk API can accept the entire request and return HTTP 200 while a single item fails due to mapping or document-level constraints. Inspect response bodies and item statuses—not solely HTTP status codes.

## 10. Why Can One Span Produce an Oversized Document?

Common sources:

- Long or repeated exception stack traces.
- Request/response bodies mistakenly recorded as span attributes.
- Large SQL statements or query parameters.
- Baggage or attributes containing deeply nested JSON.
- Excessive span events or events holding large payloads.
- Entire arrays/lists dumped into attributes.
- Binary/base64 blobs or log contents attached to spans.
- A single trace with so many spans that the aggregate bulk batch is huge, even when individual spans are normal.

Tracing should store metadata needed for correlation and diagnostics, not replace logging systems or object storage. Instead of attaching full request bodies, store a request ID or safe object reference; instead of storing raw SQL containing sensitive data, store normalized operations/templates and redacted attributes.

Do not split one span into artificial spans just to evade document limits. Reduce or normalize payloads at instrumentation/Collector while preserving attributes needed for analysis.

## 11. The Bulk API Can Succeed Partially

The Elasticsearch/OpenSearch Bulk API processes multiple actions in one request. A successful HTTP response does not mean every item succeeded. The response may have `"errors": true` with individual item statuses/errors.

Illustrative example:

```json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "jaeger-span-2026.12.09",
        "status": 201
      }
    },
    {
      "index": {
        "_index": "jaeger-span-2026.12.09",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field"
        }
      }
    }
  ]
}
```

This response is an abbreviated illustration, not a fixed schema across all backends. Some exporters log only summary errors or aggregate errors; enable sufficiently detailed logging in staging to identify failing items/fields without logging sensitive data. If an exporter checks only HTTP status, verify how the storage client interprets `errors` and item responses.

## 12. Common Backend Errors and Their Meanings

| Common error/status | Likelihood | What to verify |
|---|---|---|
| `mapper_parsing_exception` | Value mismatches mapping or field structure changed | Field path, expected type, actual value type |
| `strict_dynamic_mapping_exception` | Mapping disallows new fields | Template dynamic policy and attribute keys |
| `Limit of total fields [N] has been exceeded` | Mapping field count hit its cap | Field growth, dynamic keys, and index templates |
| `document_parsing_exception` | Document has invalid field/value | Specific parsing error and redacted payload |
| `entity_too_large` or HTTP `413` | Request/document exceeds a layer limit | Identify proxy, HTTP server, bulk request, or backend |
| HTTP `429` / `rejected_execution_exception` | Backend overloaded or queue/thread pool full | Write queue, CPU, heap, indexing pressure |
| `circuit_breaking_exception` | Backend protecting memory from excessive requests | Heap, request size, aggregations/bulk, and concurrency |
| `cluster_block_exception` | Index/cluster blocked, often from disk watermarks or read-only state | Disk watermarks, index blocks, and cluster health |
| HTTP `503` / timeout | Node/service unavailable or request exceeded deadline | Node health, network, load balancer, and backend logs |

Exception names and statuses can vary across Elasticsearch/OpenSearch versions. Use the verbatim backend error as evidence; do not map every HTTP 400 to a mapping conflict or every HTTP 429 to insufficient CPU.

## 13. Detecting Backend Overload

Backend overload usually shows up as a combination of queue growth, rejections, latency, and resource pressure:

- Increasing write thread-pool queues or indexing pressure.
- Rising rejected write/bulk counts.
- Increasing bulk latency and storage exporter retries.
- Sustained heap pressure/GC or tripped circuit breakers.
- CPU saturation, high disk I/O, or disk approaching watermarks.
- Prolonged shard allocation/recovery.
- Nodes leaving the cluster, unavailable replicas, or cluster health turning yellow/red.
- Rising Kafka consumer lag because storage writers cannot keep up.

Do not check CPU alone. Disk I/O or heap pressure can be the bottleneck even while CPU looks modest. A cluster can return `429` when thread pool queues fill; aggressive retries make things worse without backoff and capacity.

## 14. Inspecting Cluster Health, Nodes, and Write Queues

For Elasticsearch/OpenSearch, these APIs are helpful if operators have read access:

```http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/indices/jaeger-*?v
GET /_cat/shards/jaeger-*?v
GET /_cat/thread_pool/write?v
GET /_nodes/stats/jvm,process,fs,thread_pool,indices
```

Index prefixes and API endpoints depend on storage configuration and backend version. Different versions may use different thread pool names or indexing pressure metrics. Avoid polling admin APIs at high frequency; use Prometheus exporters/monitoring integrations for ongoing observation.

Minimum checks:

1. Are any cluster nodes missing, joining, or recovering?
2. Are any primary/replica shards unassigned?
3. Has disk usage crossed high or flood-stage watermarks?
4. Are write queues and rejected counts increasing?
5. Are heap usage and GC pauses prolonged?
6. Are indexes under read-only blocks?
7. Are large bulk requests or concurrent writes spiking?

If disk watermarks triggered a read-only block, free disk space and clear blocks per backend guidance after fixing the root cause. Never just clear the block while disk remains full; the backend will re-block and risk of data loss continues.

## 15. Distinguishing Mapping Failures from Overload

Mapping failures typically tie to a specific field/value or document group; overload typically affects traffic broadly over time and load. However, both can occur together.

| Evidence | Mapping/document issue | Backend overload |
|---|---|---|
| HTTP/item error | 400 parsing/mapping, strict dynamic field | 429, 503, timeouts, rejections |
| Scope | One field, one service, or specific payloads | Multiple services / most requests in the same time window |
| Load correlation | Can happen even at low load | Usually rises with traffic, queues, or resource pressure |
| Backend resources | May be normal | CPU/heap/disk/queues typically abnormal |
| Remediation | Standardize schema/template or shrink payloads | Relieve pressure, restore capacity, backoff, and drain backlog |

A mapping conflict will not clear up by adding replicas. Conversely, raising field limits will not clear a full write queue. Identify the exact exception and metric before making changes.

## 16. Tracing a Specific Span from Collector to Backend

Recommended workflow:

1. Obtain Trace ID, Span ID, service name, and timestamp from the application.
2. Check SDK export results and sampling decisions.
3. Check Collector receiver accepted/refused spans.
4. Check processor filter/drop metrics and memory limiter.
5. Check exporter sent/failed spans, queue size, and retry logs.
6. Find backend bulk responses or error logs at the matching timestamp.
7. If bulk shows partial errors, determine the failing item status, index, and field path.
8. Inspect target index mappings and applied templates.
9. Check document/request sizes if errors mention payload limits.
10. Inspect write queues, rejections, heap, disk, and cluster health if backend overload is suspected.
11. After fixing, send a canary trace with controlled attributes and verify all spans appear via Query.

Do not paste full span payloads or exception bodies containing sensitive data into tickets or chat. Use Trace ID, error type, field path, and dummy/redacted values to describe the failure.

## 17. Remediation for Mapping Conflicts and Mapping Explosion

Proceed in order:

1. Identify the field path, current mapping, and actual data types sent by producers.
2. Define the canonical semantic meaning of the field.
3. Standardize instrumentation or Collector transforms so all producers emit the same type.
4. Rename fields with distinct meanings rather than reusing keys.
5. Update the index template for new/rolled-over indexes.
6. If the active index cannot change types, plan a new index and reindex any data that must be kept.
7. Test with a canary service and sample documents before broad rollout.
8. Monitor mapping field counts and parsing errors after the change.

Only increase `index.mapping.total_fields.limit` once you confirm field growth is intentional, mappings are controlled, and the backend has sufficient resources. Raising limits while leaving dynamic keys uncontrolled only postpones failure and worsens cluster-state/heap pressure.

## 18. Remediation for Oversized Documents

Prioritize trimming unnecessary data at the source or Collector:

- Do not attach large request/response bodies to span attributes.
- Truncate stack traces or keep only exception fields needed for investigation.
- Bound event/attribute counts and individual value sizes.
- Redact or drop sensitive data before export.
- Use reference/request IDs in place of raw payloads.
- Normalize deep JSON/maps into a small set of meaningful fields.
- Choose an OTLP batch size compatible with request limits in receivers, proxies, and backends.

Reducing batch size can resolve bulk requests that are too large due to aggregating many documents, but will not fix a single document/span that exceeds limits. If an individual span is oversized, shrink the span payload. Never raise proxy/backend limits before identifying which request exceeded the limit and assessing memory impact.

## 19. Remediation When the Backend Is Overloaded

Once the backend is proven to be the bottleneck:

- Recover unhealthy nodes and resolve shard allocation/recovery.
- Check disk capacity, watermarks, and I/O throughput.
- Smooth bursts using appropriate batching/queues, backoff, and rate control.
- Scale data nodes or indexing capacity based on benchmarks and backend guidance.
- Review shard count/size, replicas, and rollover policies.
- Optimize index mappings to reduce field count and indexing overhead.
- Isolate read/query load from the write path if supported by the architecture.
- Cap consumer concurrency so writes do not exceed what the backend can absorb.
- Monitor retry queues and Kafka retention so backlogs do not expire before processing.

Do not arbitrarily disable replicas, durability, or authentication to boost throughput. Do not retry infinitely when the backend returns `429`/`503`; use exponential backoff, bounded queues, and alerts on near-full queues. If temporary sampling/rate reduction is required during an incident, document the coverage loss and time window.

## 20. Recovery and Data Replay

If the pipeline uses Kafka or a persistent exporter queue, data can be replayed after the backend recovers, provided records remain within retention and offset/queue state has not been discarded. Check:

- Consumer offset/commit semantics.
- Kafka retention and remaining capacity.
- Dead-letter queues or failed request handling if configured.
- Exporter retry/queue capacity and persistence.
- Duplicate behavior when replaying after partial backend writes.
- How to identify the time range/partitions needing replay.

Do not reset consumer offsets or replay an entire topic in production without a plan. Replaying can write duplicates, cause traffic spikes, and overload the backend again. If an exporter lacks DLQ support, determine whether failed documents are dropped or retried; never assume messages are automatically saved.

## 21. Sample Inspection Queries

### View Index Mappings

```http
GET /jaeger-span-*/_mapping
```

### Check Field Capabilities

```http
GET /jaeger-span-*/_field_caps?fields=service.name,span.name,attributes.*
```

### View Indexes and Shards

```http
GET /_cat/indices/jaeger-span-*?v
GET /_cat/shards/jaeger-span-*?v
```

### View Templates

```http
GET /_index_template
```

### View Write Thread Pool and Node Pressure

```http
GET /_cat/thread_pool/write?v
GET /_nodes/stats/jvm,fs,thread_pool,indices
```

Index names like `jaeger-span-*` are examples only. Jaeger storage may use different index prefixes and schemas; verify actual indexes from configuration and aliases. Use appropriately scoped read-only accounts—never embed admin credentials in applications or dashboards.

## 22. Hands-On Exercise: Reproducing and Fixing Mapping Errors in Staging

Run in a recoverable staging cluster:

1. Record current mappings/templates and index prefixes.
2. Create a canary service emitting spans with a numeric attribute `demo.status`.
3. Send another test document using the same key as a string into a separate test index—never a production index.
4. Observe the backend bulk item error and save the error type and field path.
5. Inspect the mapping to confirm the field type was locked in.
6. Standardize the attribute in instrumentation or Collector transform into one consistent type.
7. Create a new test index with an appropriate template and resend the canary trace.
8. Confirm the Trace ID and spans appear completely in Jaeger Query.
9. Experiment with adding many dynamic keys in the test index to observe mapping growth; do not raise the field limit in this exercise.
10. Generate a span with a large payload in test and identify whether the limit triggers at the SDK, receiver, proxy, bulk, or backend layer.
11. Reset the test index and document detection signals, root causes, and fixes.

## 23. Hands-On Exercise: Distinguishing Backend Overload from Mapping Errors

In staging, set up two separate scenarios:

**Scenario A — Mapping conflict**

- Emit an attribute with inconsistent types across two test traces.
- Confirm errors are localized to documents containing that field.
- Inspect mappings and bulk item responses.
- Standardize the data type and verify new traces write cleanly.

**Scenario B — Controlled backend overload**

- Generate gradually increasing load within defined limits.
- Monitor write queues, rejections, latency, heap, and disk.
- Confirm exporter retries/queues behave as configured.
- Stop load and watch the backlog drain once the backend recovers.

The exercise succeeds when learners can explain why Scenario A requires fixing schemas/templates whereas Scenario B requires restoring capacity and throttling load. Never run stress tests, intentionally fill disks, or modify production mappings just to reproduce errors.

## 24. Production Checklist

- [ ] Able to trace a Trace ID from SDK through receiver, processor, exporter, and backend.
- [ ] Receiver accepted/refused and exporter sent/failed spans are monitored.
- [ ] Logs or metrics exist to detect bulk partial failures.
- [ ] Index templates and aliases are checked during Jaeger/storage version rollouts.
- [ ] Attribute keys and data types are standardized across services.
- [ ] Alerts exist for mapping field growth and field limits.
- [ ] Dynamic mapping does not accept uncontrolled dynamic keys.
- [ ] Document size, OTLP request size, and bulk request size are distinguished.
- [ ] Spans do not carry request bodies, SQL literals, or unnecessary large payloads.
- [ ] Backend write/read queues, rejections, heap, disk, and shard health are monitored.
- [ ] Retries/backoff/queues are bounded and backlog alerts are configured.
- [ ] Reindex/rollover and backup plans exist before changing mappings.
- [ ] Replay/Kafka offsets are operated strictly via validated runbooks.
- [ ] Canary trace verifies complete spans after backend recovery.
- [ ] Error logs and tickets contain no sensitive data.
- [ ] Mapping conflict, document-too-large, and overload drills practiced in staging.

Spans failing to persist can result from mapping conflicts, mapping explosions, oversized documents, or backend overload. Remediation depends on evidence: parsing/item-level errors typically require standardizing attributes and templates; size limits require shrinking payloads or tuning limits at the right layer; `429`s, rejections, circuit breakers, and disk blocks require restoring capacity and regulating load. Always watch receiver, exporter, and backend responses together, since OTLP success or bulk HTTP 200 does not by itself prove every span was written. After fixing, use a canary trace to verify the full path through to Jaeger Query.

## References

- [Jaeger v2 - Storage configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 - Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [OpenTelemetry Collector - Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry Collector - Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [Elasticsearch - Mapping](https://www.elastic.co/guide/en/elasticsearch/reference/current/mapping.html)
- [Elasticsearch - Mapping limits](https://www.elastic.co/guide/en/elasticsearch/reference/current/mapping-settings-limit.html)
- [Elasticsearch - Bulk API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-bulk.html)
- [Elasticsearch - Cluster health API](https://www.elastic.co/guide/en/elasticsearch/reference/current/cluster-health.html)
- [OpenSearch - Mapping](https://docs.opensearch.org/latest/field-types/)
- [OpenSearch - Bulk API](https://docs.opensearch.org/latest/api-reference/document-apis/bulk/)
