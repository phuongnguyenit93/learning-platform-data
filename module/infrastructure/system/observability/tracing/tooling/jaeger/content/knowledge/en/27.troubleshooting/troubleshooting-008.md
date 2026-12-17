# Data Written but Not Yet Searchable Due to Refresh, Time Range, Index, or Tenant

## Objectives

A trace may have been exported successfully by an application yet still fail to appear in the Jaeger UI or Query API. This situation does not necessarily mean the trace was lost. Data moves through multiple stages: SDK export, OTLP receiver intake, pipeline processing, storage writes, backend searchability updates, and finally Query service retrieval within the exact time range, index, and tenant.

Jaeger v2 is built on the OpenTelemetry Collector framework and can use Elasticsearch, OpenSearch, Cassandra, or other backends. Each backend has distinct semantics for write acknowledgement, search visibility, index lifecycle, and querying. Therefore, identify the exact backend and running configuration before drawing conclusions.

This lesson covers investigating four common cause groups:

- **Refresh:** storage received and wrote the document, yet the index has not refreshed to make it visible to Search.
- **Time:** the query uses wrong units, timezone, or time range, or span timestamps suffer from clock skew.
- **Index:** Query reads from the wrong alias/index, rollover/retention excluded the index from search scope, or mapping/indexing errors occurred.
- **Tenant:** the query request lacks tenant context or uses a different tenant from where the data was written.

After this lesson, you can distinguish write acknowledgement from search visibility, verify traces by Trace ID, inspect refresh behavior and index aliases, reconcile time ranges, verify tenant routing, and handle mapping errors without placing unnecessary load on storage.

## Data Flow and Confirmation Milestones

Do not treat an “export succeeded” message as proof that a trace is searchable. Distinguish the following milestones:

| Milestone | What happened | What is not guaranteed |
|---|---|---|
| SDK export succeeded | SDK sent the batch to the OTLP endpoint and received a success response | Storage wrote the data or Query found the trace |
| Collector accepted request | OTLP receiver accepted the request | Downstream exporter persisted the data |
| Kafka producer acked | Broker acknowledged the record per producer/ack policy | Ingester consumed and wrote it to storage |
| Storage write acked | Backend accepted the write operation per write mode | Document is visible in the Search index |
| Index refresh completed | Document became searchable via Search | Query is reading the right index/tenant/time range |
| Query returned trace | Query service found the trace within query scope | Every span in the trace arrived or was saved |

```mermaid
flowchart LR
    A[OTel SDK] --> B[OTLP Receiver]
    B --> C[Collector pipeline]
    C --> D{Kafka buffer present?}
    D -->|Yes| E[Kafka topic]
    E --> F[Jaeger Ingester]
    D -->|No| G[Storage exporter]
    F --> H[(Trace storage)]
    G --> H
    H --> I[Index refresh / Search visibility]
    I --> J[Jaeger Query]
    J --> K[UI / Query API]
```

If the architecture uses Kafka, a trace may sit in the topic while the Ingester lags. If the storage exporter runs asynchronously, the pipeline may report success before bulk writes complete. If the backend is Elasticsearch/OpenSearch, an acknowledged bulk write still precedes when the document appears in Search.

## First Step: Verify by Trace ID

When you have a Trace ID from application logs or response context, try querying directly by ID before searching by service, operation, and time. This reduces the number of conditions that can filter out results.

```bash
curl --fail --silent --show-error \
  'https://jaeger.example.internal/api/traces/4bf92f3577b34da6a3ce929d0e0e4736'
```

Replace the hostname with your actual Query endpoint. If the deployment requires a base path, authentication, or tenant header, include them per your configuration. Use the exact Trace ID returned by the SDK or Jaeger; do not truncate it, insert hyphens, or confuse Span ID with Trace ID.

If lookup by Trace ID finds the trace while Search by service does not, focus on service, operation, time range, tag, and tenant filters. If neither direct lookup nor Search finds it, investigate the write pipeline, refresh behavior, indexes/aliases, and retention.

A trace can also arrive piecewise. Finding some spans via Trace ID lookup does not guarantee all spans arrived. Inspect span counts, start/end times, parent-child links, and participating services to determine whether spans are missing or merely excluded by Search filters.

## Distinguish Browser Refresh from Storage Index Refresh

The word “refresh” can refer to two completely different actions:

| Action | Effect | What it does not do |
|---|---|---|
| Refresh the Jaeger UI page | Re-runs the query from the browser | Does not force storage writes or index refreshes |
| Refresh an Elasticsearch/OpenSearch index | Publishes indexed changes so Search can see them | Does not recreate spans that were dropped or failed to write |

If a document was written yet the index has not refreshed, hitting browser refresh can keep returning empty results. The browser merely re-sends the query; when documents appear depends on storage refresh behavior.

### Elasticsearch/OpenSearch Is Near-Real-Time Search

Elasticsearch and OpenSearch decouple indexing a document from when that document becomes searchable. Documents first enter a buffer/translog; a refresh builds a searchable segment so Search sees the changes. In common default configurations, `index.refresh_interval` is about one second, though actual deployments may differ. Raising the refresh interval increases the wait before documents appear in Search.

Jaeger does not force a refresh after every span write because constant refreshes degrade indexing throughput and increase segment/merge overhead. Consequently, in `sync` write mode, spans can be acknowledged by storage up to roughly one refresh interval before appearing in Search. With OpenSearch, idle shards and `index.search.idle.after` can also affect refresh timing; the first Search after a shard goes idle may have to wait for a refresh.

Example checking an index's refresh interval:

```http
GET /jaeger-span-*/_settings?filter_path=*.settings.index.refresh_interval,*.settings.index.search.idle.after
```

Index names/prefixes above are examples. Use the actual pattern from your Jaeger storage config and inspect the active index receiving writes. Do not tune refresh intervals just to troubleshoot a single trace before verifying the write path and indexing load.

### When to Test a Manual Refresh?

In test environments or to verify a hypothesis, an authorized administrator can invoke a refresh on the relevant index:

```http
POST /jaeger-span-*/_refresh
```

If the trace appears right after this call, the issue likely involves search visibility/refresh timing. This is an expensive diagnostic operation; do not run it continuously or after every batch in production. Under heavy indexing workloads, frequent refreshes create many small segments and increase merge overhead.

Do not confuse `refresh` with `flush`. Refresh makes data searchable; flush relates to translog commits and durability. One operation does not substitute for the other.

## Verify Write Mode Before Concluding Data Was Written

Jaeger Elasticsearch/OpenSearch storage has `async` and `sync` write modes.

| Write mode | Behavior | Impact when traces are not found |
|---|---|---|
| `async` | Spans go into a client-side buffer; background workers send bulk writes. Pipeline may return before bulk writes finish | Check logs, bulk failure metrics, and buffer flushing; upstream may receive ACK even if storage writes fail later |
| `sync` | Batch waits for bulk write response; write errors return to the pipeline | If bulk ACK succeeded yet Search misses it, check refresh, index/alias, time, and tenant |

In Jaeger v2.23 documentation, `async` is the default for Elasticsearch storage. Async boosts throughput, but flush failures may only be logged or counted after the pipeline has moved on; upstream receives no error to retry. Sync waits for the bulk response and returns errors if spans fail to persist, though Search visibility still depends on the refresh interval.

For OpenSearch, Jaeger uses the same implementation as Elasticsearch for most write modes and poison-pill behavior. For Cassandra or other backends, do not mechanically apply Elasticsearch/OpenSearch refresh/index assumptions; check the semantics of that specific backend.

### If a Kafka Buffer Is Present

When the Collector writes to Kafka, an ACK from the Kafka producer only confirms the broker received the record per producer/replication settings. The Ingester still needs to consume, convert, and write it to storage. Check:

- The consumer group is active and partitions are assigned.
- Whether consumer lag is rising or draining.
- Whether the Ingester has decode errors, exporter retries, or storage rejections.
- Whether offsets have advanced past the record carrying the Trace ID.
- Whether storage write mode is `async` or `sync`.

If lag is climbing, locate the trace in the Kafka topic or run consumer diagnostics per runbooks; do not simply shorten refresh intervals or force index refreshes. An index refresh cannot surface a document the Ingester has not written yet.

## Check Time Ranges and Timestamps

The Jaeger Search API accepts `start` and `end` in Unix epoch microseconds (µs), not seconds or milliseconds. Passing the wrong unit aims queries far away from the actual data.

Example range from `2025-01-01T00:00:00Z` to `2025-01-01T01:00:00Z`:

```text
start = 1735689600000000
end   = 1735693200000000
```

Example Search API call:

```bash
curl --get 'https://jaeger.example.internal/api/traces' \
  --data-urlencode 'service=checkout-api' \
  --data-urlencode 'start=1735689600000000' \
  --data-urlencode 'end=1735693200000000' \
  --data-urlencode 'limit=20'
```

Check common mistakes:

| Mistake | Symptom | Fix |
|---|---|---|
| Unix seconds instead of microseconds | Timestamp has ~10 digits | Multiply epoch seconds by 1,000,000 |
| Unix milliseconds instead of microseconds | Timestamp has ~13 digits | Multiply epoch milliseconds by 1,000 |
| Wrong timezone | Query shifted by an exact number of hours | Convert input time to UTC before computing epoch |
| Reversed start/end | `start` greater than `end` | Check inputs and parameter ordering |
| Window too narrow | Trace started just outside boundary | Widen time range to test |
| Duration filter too tight | Trace ID lookup succeeds yet Search returns empty | Remove `minDuration`/`maxDuration`, then re-add incrementally |
| Service/operation mismatch | Broad search finds it yet specific filter misses | Verify actual `service.name` and span names |

### Clock Skew Between Services

Distributed traces span multiple processes or nodes. If clocks are out of sync, spans can carry timestamps earlier or later than when the request actually occurred. A narrow query window may exclude the trace or part of its spans.

Check NTP/chrony or time synchronization on nodes/container hosts. Compare timestamps on root spans, downstream spans, and logs. If a child span starts abnormally early before its parent, that can indicate clock skew or broken propagation/context. Never alter timestamps in storage to hide clock issues.

### Late-Arriving Traces

Spans may reach the Collector/Ingester after the request completes due to batching, retries, queues, or network delays. Use a time window wider than the request start time and try Trace ID lookup. If data appears only after several minutes, measure exporter queues, Kafka lag, retry backoff, and storage write latency to determine real delay.

## Check Indexes, Aliases, and Rollover

With Elasticsearch/OpenSearch, Jaeger stores spans in indexes according to its configured strategy. By default, daily time-based indexes are common; hourly layouts, manual rollover, or ILM can also be used. When using rollover, Jaeger writes through a write alias and Query reads through a read alias.

A trace may already be written yet unseen by Query if:

- The write alias points to a new index while the read alias has not been updated.
- A rollover job created an index without adding it to the read alias.
- The read alias excludes the new index or points only to older indexes.
- Query uses a different prefix/alias than the Collector.
- The index for the trace's date/hour does not exist or is closed.
- Retention/ILM/index cleaner deleted the index or removed it from the read alias.
- Incompatible index mappings caused specific documents to be rejected.

### Inspect Indexes and Aliases

```http
GET /_cat/indices/jaeger-span-*?v&s=index
GET /_cat/aliases/jaeger-span*?v
GET /_alias/jaeger-span-read
GET /_alias/jaeger-span-write
```

Names like `jaeger-span-*`, `jaeger-span-read`, and `jaeger-span-write` are common examples in Jaeger Elasticsearch rollover configurations. Real names vary with prefix and strategy. Inspect your Jaeger storage config rather than guessing aliases from examples.

In rollover mode, confirm:

1. The write alias points to the exact index currently receiving spans.
2. The read alias includes newly rolled-over indexes.
3. Index templates have expected mappings and settings.
4. Rollover jobs finished without stopping between index creation and alias updates.
5. Lookback/retention jobs do not drop indexes still needed for queries.

Jaeger uses the read alias for Query and the write alias for writes in rollover mode. A rollover job creating a new index without updating the read alias puts you in a state where data sits in the index yet Jaeger Search returns nothing.

### Check Retention

Primary storage typically has short TTL/retention to control costs. Older data may have been deleted by an index cleaner, ILM, or TTL. In rollover mode, a lookback job can remove older indexes from the read alias before the index cleaner deletes the data. Once a trace passes retention, Query cannot find it in primary storage.

Jaeger supports separate archive storage. Archive storage does not receive every trace automatically; users must explicitly save traces to archive via configured workflows. Do not assume traces leaving primary storage automatically exist in archive.

## Check Mapping Conflicts and Indexing Errors

Storage may reject a document even while other spans in the same bulk request succeed. For example, the same attribute key sent initially as a string and later as an object/number triggers an index mapping conflict.

With Elasticsearch `sync` write mode, Jaeger checks each item in `_bulk` responses and separates transient errors from terminal errors:

- `429` or unavailable nodes are typically transient errors that the pipeline can retry.
- Mapping/type conflicts can be terminal errors; retrying the same document will not fix the mapping.
- `poison_pill_handling: fail` (default in `sync` mode) fails the batch so the pipeline retries; the bad document can block subsequent documents.
- `poison_pill_handling: drop` logs and discards the bad document so the batch completes; this intentionally accepts span loss.
- A dead-letter pipeline is another option to divert rejected documents into separate handling.

In `async` mode, `poison_pill_handling` does not operate the same way as in `sync` mode; documents rejected by the backend are logged by the bulk buffer and not retried under that mechanism. Consequently, inspect storage logs and per-item bulk errors rather than solely watching OTLP receiver HTTP responses.

If the entire bulk request is rejected as oversized—such as HTTP 413—that is a request-level failure rather than a single mapping error. Check bulk sizes, span payloads, and the backend's `http.max_content_length` limit.

## Check Tenants and Query Scope

In multi-tenant environments, a single Query endpoint can apply tenant context via headers or a gateway/proxy. If data was written under tenant A while the UI/query sends tenant B, results can be empty even though documents exist.

Verify:

- Tenant IDs are attached on the ingest path per system conventions.
- The Query gateway sends the right tenant context for the active request.
- The tenant header uses the exact name and value configured for the deployment.
- UI, API clients, `curl`, and automation use matching tenant mappings.
- Storage routing/filters apply the same tenant on writes and reads.
- No proxy strips, overwrites, or injects the wrong tenant header.

Jaeger v2 includes multi-tenancy options in its Query extension. When enabled, a tenant header can scope requests; on certain endpoints like MCP, Jaeger 2.23 docs note `x-tenant` as the default header name. Verify the exact endpoint and running config; do not assume this default applies to every API or version without checking.

A tenant header selects a tenant; it does not prove the caller is authorized to access that tenant. Gateways/authenticators must still authenticate callers and authorize access. Never treat arbitrary client-supplied headers as proof of authorization.

### Distinguish Tenant Mismatch from Index Mismatch

If the same Trace ID is found when bypassing tenant filters or via an admin route, yet disappears under a tenant user, check tenant routing and authorization. If not found in any tenant, return to writes, refresh, time, and indexes. Never open cross-tenant permissions just to inspect one trace in production; use an audited operations account with proper authorization.

## Different Storage Backends Require Different Investigations

Jaeger supports multiple backends. Elasticsearch and OpenSearch rely on indexes, aliases, and refreshes; Cassandra is a key-value/wide-column store with different TTL and query semantics; experimental or remote storages have their own behaviors.

| Backend | When traces are missing, inspect first |
|---|---|
| Elasticsearch | Write mode, bulk responses, refresh interval, indexes/aliases, rollover, ILM, mappings |
| OpenSearch | Write mode similar to Jaeger Elasticsearch, refresh interval, indexes/aliases, shard health, and mappings |
| Cassandra | Write errors, consistency levels, TTL, partition/key lookups, and service/tag query behavior |
| ClickHouse or remote storage | Connector/exporter errors, schema, query implementation, backend replication/visibility |
| In-memory | Process restarts, instance routing, and max trace limits; data is not durable across restarts |

Never invoke `_refresh` on Cassandra or backends that do not support Elasticsearch/OpenSearch APIs. Do not apply index prefix, mapping, or alias assumptions to non-indexed storage backends.

## Ordered Isolation Workflow

Follow this order so you avoid changing storage before knowing which stage stopped the data:

1. **Record the Trace ID:** pull the ID from logs/context and verify its full format.
2. **Try Trace ID lookup:** call `/api/traces/{traceID}` with the right endpoint, auth, and tenant context.
3. **Widen the time range:** use UTC epoch microseconds; temporarily clear duration/tag filters.
4. **Check the ingest path:** confirm the Collector receives spans and the exporter reports no errors.
5. **If using Kafka:** check producer ACKs, consumer lag, partitions, and Ingester writes.
6. **Check write mode:** distinguish async buffer acceptance from sync storage ACK.
7. **Check storage visibility:** for Elasticsearch/OpenSearch, check `refresh_interval` and wait for a normal refresh cycle.
8. **Check indexes/aliases:** confirm the index receiving writes belongs to the index set Query reads.
9. **Check retention/mappings:** look for bulk item errors, rejected documents, ILM/cleaner, and TTL.
10. **Check tenant:** confirm ingest and Query share the same tenant context.
11. **Cross-check results:** compare Query API, UI, backend diagnostics, and a canary trace.
12. **Document root cause:** write failure, delay, wrong filter, index routing, retention, or tenant mismatch.

## Sample Queries and Diagnostic Commands

### Call the Trace ID Endpoint

```bash
curl --fail --silent --show-error \
  -H 'Authorization: Bearer <query-token>' \
  -H 'x-tenant: payments' \
  'https://jaeger.example.internal/api/traces/4bf92f3577b34da6a3ce929d0e0e4736'
```

The `x-tenant` header is illustrative; send it only if your deployment requires that exact header. The token is a placeholder—never record real credentials in shell history or runbooks.

### Search with a Wide Time Range

```bash
curl --get 'https://jaeger.example.internal/api/traces' \
  -H 'Authorization: Bearer <query-token>' \
  -H 'x-tenant: payments' \
  --data-urlencode 'service=checkout-api' \
  --data-urlencode 'start=1735686000000000' \
  --data-urlencode 'end=1735696800000000' \
  --data-urlencode 'limit=50'
```

The example uses a wider multi-hour window to test time boundaries. Adjust service, timestamps, and tenant to your environment. If Query returns results after dropping operation/tag/duration filters, add each condition back one at a time to find the mismatched filter.

### Check Storage Indexes and Refresh

```bash
curl --fail --silent --show-error \
  'https://opensearch.example.internal/_cat/indices/jaeger-span-*?v&s=index'

curl --fail --silent --show-error \
  'https://opensearch.example.internal/_cat/aliases/jaeger-span*?v'

curl --fail --silent --show-error \
  'https://opensearch.example.internal/jaeger-span-*/_settings?filter_path=*.settings.index.refresh_interval'
```

These commands apply only to Elasticsearch/OpenSearch and require appropriate permissions. In production, use internal endpoints, TLS, and credentials from a secret manager; never enable public access for diagnostic convenience.

### Check Logs of Jaeger Components

Look for signals such as:

- OTLP receiver rejected/refused requests.
- Exporter retries, full queues, or send failures.
- Kafka producer errors, consumer lag, or Ingester offset stalls.
- Elasticsearch/OpenSearch bulk item rejections, mapping conflicts, `429`, `413`, or unavailable shards.
- Index rollover/ILM/cleaner job failures.
- Query errors, timeouts, or tenant/auth rejections.

Correlate logs by timestamp and Trace ID if components log IDs. Never turn on full span payload logging in production because attributes may hold sensitive data and log volume will spike.

## Troubleshooting Table

| Symptom | Possible cause | Resolution |
|---|---|---|
| OTLP returns success yet trace is not searchable | Receiver ACK does not guarantee storage write/search visibility | Check pipeline, write mode, and storage logs |
| Trace appears after a brief pause | Index refresh interval | Wait for normal refresh; check interval if delay exceeds expectations |
| Browser refresh still hides trace | Storage index not refreshed or wrong query filters | Check backend refresh, do not just reload UI |
| Trace ID lookup finds it yet Search does not | Wrong service/operation/time/tag/duration filter | Clear filters and re-add one by one |
| Search shows only partial spans | Late spans, sampler, or one service failing export | Compare span tree, service exporters, and late arrivals |
| Trace appears only when widening time range | Wrong `start`/`end` units, timezone, or clock skew | Convert UTC to epoch microseconds and check NTP |
| Trace missing after Kafka ingest | Ingester has not consumed or storage write incomplete | Check consumer lag, offsets, and exporter errors |
| New index has docs yet Jaeger Search is empty | Read alias omits index or Query uses different prefix | Check read/write aliases and storage config |
| Old traces cannot be found | Retention/ILM/index cleaner deleted or detached index from read alias | Check retention and archive workflow |
| Some spans lost inside bulk | Mapping conflict or poison pill | Inspect per-item bulk errors; fix mapping or dead-letter per policy |
| Storage sync ACK succeeds yet Search is empty immediately | Index not yet refreshed | Wait for refresh interval or test in staging with refresh API |
| Trace missing only in active tenant | Different tenant context or stripped/overwritten header | Inspect tenant header and gateway routing |
| Query returns 401/403 | Auth/tenant policy denied request | Inspect identity, scopes, tenant allowlist, and proxy |
| OpenSearch queries slow after refresh | Overly frequent refreshes create tiny segments or merge pressure | Tune interval for throughput/visibility SLO |
| Cassandra cannot find by tag | Search capabilities differ from Elasticsearch/OpenSearch | Check backend-specific indexing and query semantics |

## Guided Exercises

### Exercise 1: Distinguish Write ACK from Search Visibility

1. Use a test Jaeger setup with Elasticsearch or OpenSearch.
2. Send a canary trace and save its Trace ID.
3. Record the OTLP response and storage write mode.
4. Call Trace ID lookup immediately after sending, then retry after one refresh cycle.
5. Compare results against `index.refresh_interval`.
6. Test `sync` and `async` modes in the lab if config permits; observe differences in ACKs and bulk errors.

### Exercise 2: Verify Time Ranges

1. Pick a known UTC timestamp.
2. Convert it to epoch microseconds.
3. Search with a narrow time range.
4. Retry using milliseconds in the lab to observe wrong results.
5. Widen the window and verify service/operation filters.

### Exercise 3: Inspect Aliases and Retention

1. List span indexes and aliases.
2. Identify the write alias and read alias.
3. Confirm the index holding canary data belongs to the read alias.
4. Check rollover/ILM/index cleaner schedules.
5. In staging, simulate a read alias missing an index and restore the proper alias.

### Exercise 4: Verify Tenant Context

1. Send a canary trace under test tenant A.
2. Query with tenant A and record results.
3. Query with tenant B or missing header in the test environment.
4. Confirm gateway/auth policies deny or scope data as designed.
5. Verify proxies do not overwrite tenant headers.

### Exercise 5: Handle Mapping Rejections

1. In staging, emit an attribute with inconsistent types across spans.
2. Observe bulk item rejections and Jaeger storage logs.
3. Inspect `sync` mode behavior and `poison_pill_handling`.
4. Fix the schema/mapping or route errors to a dead-letter pipeline per policy.
5. Confirm valid spans persist and appear in Jaeger.

**Expected outcome:** identify whether data stalled at writing, refresh, time filtering, index routing, retention, or tenant scoping; reproduce and remediate safely in an appropriate environment.

## Checklist Before Closing an Incident

- [ ] Saved the full Trace ID and request timestamp.
- [ ] Identified the storage backend and version/configuration.
- [ ] Distinguished SDK/receiver ACK, storage write ACK, and Search visibility.
- [ ] Checked Kafka lag if the architecture uses Kafka.
- [ ] Tested Trace ID lookup before tweaking multiple Search filters.
- [ ] `start`/`end` use UTC Unix epoch microseconds.
- [ ] Checked clock synchronization and late span delays.
- [ ] Checked refresh intervals on Elasticsearch/OpenSearch if applicable.
- [ ] Checked `async`/`sync` write modes and bulk errors.
- [ ] Read alias includes the index receiving data.
- [ ] Rollover, ILM, index cleaner, and retention did not drop needed data.
- [ ] Mapping conflicts, poison pills, and HTTP 413 were examined.
- [ ] Queries use the right tenant context and access permissions.
- [ ] Tenant header is not treated as proof of caller authentication.
- [ ] Forced refreshes are not run continuously in production.
- [ ] Confirmed a canary trace is queryable again and recorded visibility delay.
- [ ] Updated runbooks/alerts if visibility delays or wrong index routing recur.

## Key Principles

“Written” and “found” are two different states. First verify the Trace ID and ingest path; next check write acknowledgements, refresh visibility, time ranges, indexes/aliases, retention, and tenant context. With Elasticsearch/OpenSearch, Jaeger can receive a bulk ACK before index refreshes make documents searchable; in `async` mode, the pipeline can even return before bulk writes finish. Wrong microsecond queries, new indexes omitted from read aliases, or mismatched tenant headers can all make data look missing. Invoke manual refreshes only during controlled diagnostics; fix root causes at the right layer rather than retrying queries endlessly or forcing refreshes constantly.

## References

- [Jaeger v2 Elasticsearch Storage](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/) — write modes, durability vs. searchability, refresh intervals, poison pills, index aliases, rollover, and retention.
- [Jaeger v2 OpenSearch Storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/) — OpenSearch support and shared implementation details with Elasticsearch.
- [Jaeger v2 Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/) — storage backends, primary/archive, and retention.
- [Jaeger v2 Query APIs](https://www.jaegertracing.io/docs/2.23/apis/) — Search API and retrieving traces by Trace ID.
- [Jaeger v2 Securing Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/) — Query access, multi-tenancy, and tenant headers.
- [Jaeger FAQ](https://www.jaegertracing.io/docs/2.23/faq/) — storage backend differences and why Search may not return expected results.
- [OpenSearch Refresh Index API](https://docs.opensearch.org/latest/api-reference/index-apis/refresh/) — refresh behavior and guidance against frequent forced refreshes.
- [OpenSearch Index Settings](https://docs.opensearch.org/latest/install-and-configure/configuring-opensearch/index-settings/) — `index.refresh_interval` and shard refresh behavior.
