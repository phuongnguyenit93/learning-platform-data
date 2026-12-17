# Handling Repeatedly Rejected Spans and Choosing Fail, Drop, or Dead-Letter

Jaeger must store complete spans so operators can search traces and analyze dependencies between services. When Jaeger v2 writes traces to OpenSearch or Elasticsearch, the backend can reject documents or bulk requests due to overload, network errors, incompatible mappings, insufficient permissions, or unavailable indices. If the same span is resent repeatedly without resolving the root cause, queues grow, the exporter keeps retrying, backend load worsens, and fresh data gets delayed or lost.

When encountering repeated write failures, classify the root cause before choosing **fail**, **drop**, or **dead-letter**. **Fail** keeps errors visible and requires the sending layer to handle them via retry policies or failure reporting. **Drop** intentionally discards data and must record counts and reasons. **Dead-letter** routes unwriteable data to a separate store where it can be safeguarded and replayed once fixed. No single option suits every error; decisions depend on recoverability, trace criticality, and system overload risk.

## 1. Where Do Span Rejections Occur in the Write Flow?

The storage flow normally begins in applications instrumented with OpenTelemetry, exporting OTLP to Jaeger v2. The Collector pipeline ingests, processes, and routes spans through the storage exporter. The storage exporter writes data to OpenSearch or Elasticsearch via backend APIs.

```mermaid
flowchart LR
    A["Application / OTLP"] --> B["Jaeger v2 receiver"]
    B --> C["Collector processors"]
    C --> D["Storage exporter"]
    D --> E["Bulk API"]
    E --> F["OpenSearch / Elasticsearch"]
    F -->|Success| G["Queryable trace"]
    F -->|Rejected| H["Classify error"]
    H --> I["Retry / Fail"]
    H --> J["Controlled drop"]
    H --> K["Dead-letter"]
```

Pinpoint which layer generated the error:

- The receiver fails to accept OTLP due to connectivity, auth, or malformed payloads.
- Processors reject or discard spans due to config, filters, sampling, or memory limits.
- The exporter cannot reach the backend or fails to construct bulk requests.
- The backend accepts the bulk request yet rejects some or all documents.
- The backend wrote the data yet Query cannot see it due to index, refresh, mapping, or read configuration.

An HTTP success status on a bulk request does not guarantee every document was written. The OpenSearch/Elasticsearch Bulk API can return an overall success status while the `errors` flag indicates failed items. Check per-item results or storage client logs; checking only HTTP 200 misses partial write failures.

## 2. Distinguishing Transient from Permanent Errors

Retries suit errors likely to resolve over time. They cannot fix broken configuration or invalid data. Before configuring retries, classify errors by status code, backend message, and failed items.

| Symptom | Common error class | Initial handling |
|---|---|---|
| Timeout, connection reset, transient DNS | Transient | Retry with backoff; check network and backend |
| HTTP 429 / too many requests | Overload or rate limiting | Shed/reduce load, backoff, and inspect indexing pressure |
| HTTP 502/503/504 or 5xx errors | Backend/proxy temporarily unavailable | Bounded retry; check cluster health |
| HTTP 400 from mapping or parse error | Invalid data/configuration | Do not retry verbatim; fix mapping or normalize data |
| HTTP 401/403 | Wrong credentials or missing permissions | Fix auth/roles; constant retries achieve nothing |
| HTTP 404 from missing index/alias | Configuration or lifecycle/index not ready | Check index prefix, templates, aliases, and create permissions |
| HTTP 413 / payload too large | Bulk request exceeds size limits | Split batches and bound span/document size |
| TLS certificate or hostname error | Security configuration | Fix CA, certificate, or hostname |
| Bulk response contains partial item errors | Per-document failure | Classify per item; avoid retrying whole batch if possible |

An HTTP status code is only an initial clue. For instance, 400 might stem from a mapping conflict, mistyped field, or malformed request; inspect `error.type`, `reason`, and target index. A 404 might mean the index was not created, an alias is wrong, or the endpoint is wrong. Rely on actual backend responses and storage exporter logs.

For transient errors, retries can succeed once the backend recovers. For permanent errors, repeated retries waste queue capacity, CPU, network, and logs. When bulk responses report item-level errors, check how your storage exporter handles them: it might retry the whole batch, retry only failed items, or return a combined error. Behavior depends on version and implementation; do not assume uniform behavior across exporters.

## 3. Retries and Backoff Without Overloading the Backend

Retries help recover from temporary backend unavailability. However, immediate or unbounded retries create feedback loops: multiple exporters resend simultaneously, keeping the backend overloaded, filling queues, and delaying fresh requests.

A retry policy should include:

- **Exponential backoff:** progressively lengthen waits between attempts.
- **Jitter:** add randomness so multiple clients do not retry in lockstep.
- **Time or attempt caps:** avoid holding data indefinitely in memory.
- **Error classification:** retry only recoverable errors; fix data or permission issues via configuration.
- **Concurrency limits:** avoid spawning more bulk requests while the backend signals overload.
- **Queue visibility:** track queued items, oldest item age, and retry counts.

Illustrative backoff schedule:

```text
Attempt 1: 1 second
Attempt 2: 2 seconds
Attempt 3: 4 seconds
Attempt 4: 8 seconds
Subsequent attempts: increase up to configured cap
```

Jitter varies actual wait times around these base intervals. Exact values should reflect backend recovery speed and trace latency needs. Do not treat this illustration as a universal default across exporters.

Once retry budgets expire, define the next step: return an error upstream, persist to a queue, move to a dead-letter store, or drop per approved policy. An in-memory-only queue loses data on restart or OOM. If restart durability is required, use a component-supported persistent queue backed by durable volumes, checking disk space, permissions, and upgrade compatibility.

## 4. Fail: Keep Errors Visible and Delegate Recovery Upstream

Fail fits when silent trace loss is unacceptable and the sending tier can handle errors, retry, or buffer temporarily. When the exporter cannot write data, it returns an error to the pipeline or caller per component contract. The Collector may retry as configured; upstream tiers receive the OTLP error and apply retry/backoff.

Benefits of fail:

- Failures are not masked as false successes.
- Alerts and metrics reflect write failures accurately.
- Upstream tiers get an opportunity to retain or resend data if supported.
- Invalid data is not retried forever without diagnostics if classified properly.

However, fail alone does not guarantee data preservation. If an upstream SDK or Collector lacks retries and durable queues, rejected spans are still lost. Verify end-to-end behavior across the full exporter/receiver chain, including timeouts, retries, queues, and ACK timing.

Avoid creating infinite retry loops across multiple Collectors. For example, a gateway sends OTLP to Jaeger, Jaeger errors because storage rejected the write, and the gateway retries forever while Jaeger also maintains retry queues. Dual-layer retries amplify load and drag out backlogs. Assign primary retry ownership to one layer, set bounded deadlines, and design explicit backpressure.

Fail is appropriate when:

- Traces carry high audit or investigative value.
- Upstream tiers have persistent queues and retry capabilities.
- Errors demand prompt attention with zero silent data loss.
- Monitoring and operational workflows exist to drain backlogs.

## 5. Drop: Intentional Discarding with Telemetry

Drop means discarding spans or documents that cannot be written. It may be necessary when data is invalid, cannot be auto-repaired, or the system must shed load to protect the backend during severe overload. Yet dropping must be deliberate, justified, and metered.

Never drop simply because a single retry failed. Before discarding, ask:

- Is the failure truly permanent, or is the backend only temporarily overloaded?
- Can the span be normalized or fixed prior to resending?
- Should a copy be saved to a dead-letter store for analysis?
- Does the data belong to high-value traces that must be preserved?
- Do retention and security policies permit storing errored payloads elsewhere?

Cases where dropping can be considered:

- Spans contain invalid documents that cannot be repaired under safe rules.
- Data violates privacy policies or configured cardinality caps.
- Queues are full and operational policy prioritizes protecting core systems after designed backpressure/overflow controls.
- Duplicate or low-value telemetry filtered by explicit pipeline rules.

Drops must be quantified by span count, affected traces, reason, source service, and time window. Logging one line per dropped span scales log volume directly with failure volume. Prefer aggregate metrics, sampled or rate-limited logs, and drop-rate alerts.

When drops occur, the Jaeger UI cannot show discarded spans. If only some items in a bulk batch drop, traces look partial and mimic missing instrumentation. Record clearly which layer dropped data so investigators do not mistakenly blame missing application instrumentation.

## 6. Dead-Letter: Retaining Failed Data for Later Processing

A dead-letter queue (DLQ) isolates spans or batches that could not be written to primary storage. Its goal is preserving failed data to diagnose root causes, repair payloads or schemas, and replay them later. DLQ fits when endless verbatim retries fail yet telemetry still must be preserved.

A DLQ can use a separate queue or store such as Kafka, object storage, or a dedicated Collector pipeline. Verify whether your exact component natively supports dead-letter routing. Neither the Jaeger v2 storage exporter nor every OpenTelemetry Collector exporter ships a built-in DLQ toggle. If absent, design an intermediate layer or error-handling consumer; never invent unsupported DLQ config fields.

Reference flow:

```mermaid
flowchart TD
    A["OTLP spans"] --> B["Jaeger v2 / storage exporter"]
    B --> C{"Backend write succeeded?"}
    C -->|Yes| D["OpenSearch / Elasticsearch"]
    C -->|No| E{"Transient error?"}
    E -->|Yes| F["Retry with backoff"]
    F --> B
    E -->|No / retries exhausted| G["Dead-letter queue"]
    G --> H["Investigate and fix"]
    H --> I["Test, controlled replay"]
    I --> B
    G --> J["DLQ retention / alerts"]
```

A useful DLQ record should preserve:

- OTLP payload or span representation sufficient to reconstruct the original data.
- Trace ID, span ID, and service/resource attributes.
- Timestamp, batch ID, or send-attempt metadata.
- Target backend, relevant index/alias, and operation type.
- HTTP status, error type, reason, and failure timestamp.
- Retry count and last attempt timestamp.
- Schema or instrumentation version if available.

Never store only error strings while throwing away span payloads. Without payloads and metadata, you cannot replay or tell which document failed. Conversely, trace payloads can hold URLs, headers, business data, or PII; DLQs require encryption, access controls, retention, and auditing at least as strict as primary storage.

## 7. Distinguishing Whole-Batch vs. Item-Level Failures

The Bulk API typically processes multiple documents per request, returning per-item outcomes. Distinguish:

- **Request-level failure:** connection failure, timeout, proxy rejection, or the entire bulk request going unprocessed.
- **Item-level failure:** the bulk request was received yet one or more documents were rejected.
- **Partial success:** some documents succeeded while others failed.

If an exporter retries the whole bulk request after partial success, already-written documents are re-sent. Depending on how the Jaeger storage plugin generates document IDs and handles indexing, replay might overwrite the same document or create duplicates. Verify storage idempotency and never assume whole-batch retries are universally safe.

For item-level errors, isolating and handling only failed items is ideal. However, this depends on the storage client and exporter. If a component surfaces only an aggregate error for the entire batch, understand its semantics before building a DLQ or replay flow; otherwise, succeeded items may enter the DLQ or failed items may be missed.

Never mark a batch successful solely on a 2xx HTTP status. Check the `errors` flag and each `items` entry per backend API specs. Logs should capture index, operation, status, and error reason sufficiently for debugging without exposing full sensitive payloads.

## 8. Preventing Retry Loops and Unbounded Backlogs

Repeatedly rejected spans can form loops when identical data is retried unchanged. Symptoms include climbing retry counts, rising queue age, identical error messages repeating in logs, and sustained bulk rejections.

To control this:

1. Retry only transient errors.
2. Use exponential backoff and jitter.
3. Enforce maximum retry counts or durations.
4. Bound queues and define full-queue behavior.
5. Separate permanently failing data from the primary retry path.
6. Rate-limit repetitive error logs.
7. Alert when oldest item age or error rates exceed thresholds.
8. Maintain runbooks for DLQ handling and replay.

Never let a DLQ consumer automatically re-inject every item immediately without fixing root causes. If a mapping remains broken, the DLQ becomes a second retry loop. Hold items, group by error type, repair schemas or backends, replay a small test batch, and verify outcomes before running a full replay.

When the backend is overloaded, lowering concurrency and bulk rate aids recovery. Enlarging queues only delays saturation; it never speeds up the backend. If ingest rate consistently exceeds storage throughput, expand backend capacity, shed data intentionally, or adjust sampling rather than just adding buffer memory.

## 9. Example Retry and Queue Config on an Upstream Collector

An upstream Collector gateway in front of Jaeger can use an OTLP exporter to forward traces to Jaeger v2. Several exporters share OpenTelemetry Collector's exporter helper supporting retries and sending queues. Illustrative example:

```yaml
exporters:
  otlp/jaeger:
    endpoint: jaeger-v2.observability.svc.cluster.local:4317
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
    sending_queue:
      enabled: true
      queue_size: 10000
```

This illustrates policy on an upstream Collector using the OTLP exporter. Queue, retry, and persistent storage schemas depend on Collector and exporter versions; these fields do not copy verbatim onto Jaeger v2's storage exporter. If restart-safe queues are required, configure a supported storage extension backed by persistent volumes and verify exporter integration.

On Jaeger v2, the storage exporter may expose its own retry or queue settings depending on the component. Check config schemas and docs for your exact deployed version. Avoid stacking identical retry budgets across every hop without an overall retry budget. If the upstream Collector retries for 5 minutes and the storage exporter also retries for 5 minutes, total retention time and queue footprints exceed naive expectations.

A DLQ is not shown above because a standard OTLP exporter does not create a DLQ merely by enabling retry queues. Building a DLQ requires an explicitly supported error route or intermediate layer that captures failed payloads into separate storage.

## 10. Investigation Workflow for Repeatedly Rejected Spans

When encountering repeated error logs or missing traces, follow this sequence:

1. **Identify error source:** receiver, processor, storage exporter, proxy, or OpenSearch/Elasticsearch.
2. **Capture exact error details:** status code, error type, reason, index, operation, and timestamp.
3. **Determine scope:** entire bulk or specific items; single service or multiple services.
4. **Classify transient vs. permanent:** timeout/429/5xx differ from mapping/permission/TLS errors.
5. **Inspect retry state:** attempt counts, backoff, deadlines, queue depth, and item age.
6. **Inspect backend:** cluster health, disk watermarks, indexing pressure, bulk rejections, mappings, and permissions.
7. **Choose fail/drop/DLQ:** per data preservation requirements and recoverability.
8. **Test on a small sample:** fix root cause, replay a small batch, and confirm no unwanted duplicates.
9. **Monitor backlog:** verify queues drain and ingestion normalizes.
10. **Verify in Jaeger Query:** search by test trace ID to confirm spans are stored and visible.

For 429s, inspect indexing pressure and bulk rates instead of simply raising retries. For mapping errors, locate mistyped fields and fix emitters or transforms. For 401/403, inspect credentials and roles. When bulk responses show partial failures, identify which items failed and how the exporter treats the remainder.

## 11. Monitoring Retries, Drops, and Dead-Letters

Systems implementing fail/drop/DLQ policies need metrics and alerts showing where data goes. Exact metric names vary by Collector, exporter, and storage plugin version, yet key signal groups include:

| Group | Signals to monitor | Meaning |
|---|---|---|
| Ingestion | Received spans vs. exported spans | Identifies divergence between intake and output |
| Retry | Retry count, errors by status, retry duration | Surfaces flaky backends or recurring errors |
| Queue | Queue size, utilization, oldest item age | Surfaces backlogs and saturation risk |
| Drop | Dropped spans/items by reason | Quantifies intentional data loss |
| DLQ | Incoming items, total backlog, oldest item age | Ensures failed data is not forgotten |
| Backend | Bulk rejections, indexing latency, disk/heap pressure | Pinpoints storage-side causes |
| Query | Whether test Trace IDs are found | Confirms data is ultimately queryable |

Set alerts on trends and operational thresholds rather than isolated log lines. Alert when queues climb steadily, oldest item age breaches targets, or DLQ ingestion persists. Brief 429 bursts may self-recover; sustained 429s alongside growing queues call for load shedding or backend scaling.

Comparing received spans, exported spans, and stored items is not always 1:1 because sampling, processor filters, batching, and retries alter counts. Understand what each layer's metrics measure before building dashboards or alerts.

## 12. Safe DLQ Replay

Replaying returns DLQ-stored data to the pipeline once the root cause is fixed. Execute under strict controls:

- Confirm the original rejection cause is fixed and the backend is healthy.
- Validate schemas, mappings, and permissions using a single sample payload.
- Preserve original trace IDs, span IDs, timestamps, Resources, and attributes.
- Determine whether writes are idempotent or risk creating duplicates.
- Replay in small, rate-limited batches.
- Monitor per-item bulk responses and confirm traces appear in Jaeger.
- Delete DLQ records only after confirming successful replay per policy.
- Maintain audit trails of item counts, timestamps, operators/processes, and results.

If batches partially succeeded prior to rejection, replay can resend already-stored spans. Verify how the storage plugin generates document IDs and handles duplicate writes before replaying whole batches. Without idempotency guarantees, reconcile trace IDs/span IDs and handle duplicates within backend capabilities.

DLQs also require retention limits. Errored payloads must not sit indefinitely, as they consume storage and may hold sensitive data. Enforce expiration windows, alert on aging backlogs, and define disposition rules for expired items. If retention expires before remediation, make an explicit drop or archive decision per data policy.

## 13. Decision Matrix: Fail, Drop, or Dead-Letter

| Scenario | Preferred action | Rationale |
|---|---|---|
| Backend briefly times out or returns 503 | Bounded retry; fail once budget exhausted | Likely recoverable; preserve data if upstream supports it |
| Backend returns sustained 429s | Backoff, reduce load; fail or persistent queue | Fast retries aggravate overload |
| Document fails mapping and cannot auto-repair | Dead-letter | Preserves payload for schema fix and replay |
| Credential 401/403 error | Fail and alert | Fix permissions; retries cannot solve auth failures |
| Payload too large | Split batch; if still failing, dead-letter or drop per policy | Fixable via size bounds or payload trimming |
| Data violates security/privacy policy | Drop or redact prior to export | Avoid storing sensitive payloads in uncontrolled DLQs |
| Queue full while backend remains unhealthy | Backpressure/fail per contract; drop only if policy allows | Protects stability and prevents silent loss |
| Item fails repeatedly while backend is healthy | Dead-letter after retry exhaustion | Prevents one poison pill from blocking the entire write stream |

Final choices should be codified into operational policy. For example, incident-investigation traces may mandate persistent queues and DLQs; test telemetry may accept metered drops; auth errors must fail and page immediately. Never allow silent dropping to become the default merely because an exporter ran out of retries.

## 14. Production Operations Checklist

- Separate request-level and item-level failures in bulk responses.
- Classify transient vs. permanent data/configuration errors.
- Retry with exponential backoff, jitter, and time caps.
- Never infinitely retry mapping, permission, or TLS errors.
- Bound queues, monitor queue age, and define full-queue behavior.
- Use persistent queues when restart tolerance is needed and supported by the component.
- Drop only under explicit policy with metrics and reasons.
- Design DLQs with payloads, metadata, error reasons, security controls, and retention.
- Verify whether the actual storage exporter supports DLQ natively or needs an intermediate layer.
- Verify partial bulk failures and idempotency during replay.
- Rate-limit replay and test with small batches first.
- Monitor ingestion, retries, drops, DLQ, backend rejections, and Query.
- Maintain runbooks for 429, 5xx, mapping conflicts, 401/403, 413, and TLS errors.
- Confirm test trace IDs appear intact in Jaeger after recovery.

Repeatedly rejected spans must be handled according to root cause and data value. Backoff retries suit transient errors; fail keeps failures visible and delegates recovery upstream; drop is reserved for explicit policies with clear telemetry; dead-letter preserves payloads for investigation and replay after permanent errors are fixed. With Jaeger v2 and OpenSearch/Elasticsearch, inspecting bulk responses at both request and item levels, bounding queues, and verifying outcomes by trace ID prevent retry storms, reduce span loss, and maintain trace queryability.
