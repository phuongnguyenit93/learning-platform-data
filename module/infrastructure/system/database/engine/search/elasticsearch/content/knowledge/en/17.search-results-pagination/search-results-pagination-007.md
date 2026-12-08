# Scroll for batch data processing and selection criteria

## 1. Objectives and context

This lesson belongs to the **Search Results and Pagination** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Elasticsearch supports document search, Query DSL, full-text relevance, aggregations, and paginated result APIs. When you need to read hundreds of thousands or millions of documents for exports, syncing to another system, batch jobs, or background processing, regular `from`/`size` pagination is no longer suitable.

The **Scroll API** maintains a search context to read subsequent batches of the same search. It suits batch data processing workflows that need to traverse a large result set chunk by chunk. However, scroll holds resources on the cluster and is not the default choice for interactive user pagination.

After this lesson, you can:

1. Explain search contexts and how the Scroll API maintains state across batches.
2. Initialize a scroll, fetch subsequent batches, use the latest scroll ID, and clear the context.
3. Choose `size`, `scroll keep_alive`, and sort suited to the workload.
4. Use `_doc` sort for scanning data without relevance ranking.
5. Split a large scan into multiple slices for controlled parallel processing.
6. Design exports with retries, idempotency, checkpoints, and per-batch error handling.
7. Understand snapshot semantics: data changes after a scroll starts do not automatically appear in the same session.
8. Compare scroll with `from/size`, `search_after` + Point in Time (PIT), `_reindex`, and the Bulk API.
9. Integrate scroll with the Elasticsearch Java API Client and Spring Data Elasticsearch.
10. Monitor search contexts, avoid holding resources too long, and pick the right tool for the goal.

> **Principle:** Scroll is meant for reading a large dataset sequentially in batches. For user-facing deep pagination or search flows needing stable sorting, prefer `PIT + search_after`. When simply moving data from one Elasticsearch index to another, consider `_reindex` before writing a custom scroll + bulk pipeline.

## 2. Why not use from/size for large datasets?

The Search API supports pagination via `from` and `size`:

~~~http
GET /catalog-export/_search
{
  "from": 0,
  "size": 20,
  "query": {
    "match_all": {}
  }
}
~~~

The next page can use `from: 20`, `size: 20`. This is simple for search UIs, but as pages go deeper, each shard must hold and process more hits so the coordinator can pick the exact slice to return.

For example, page 5,000 with 20 hits per page requires an offset around 99,980. Across many shards and concurrent requests, memory, CPU, and sorting costs can escalate considerably.

Elasticsearch usually caps `from + size` via `index.max_result_window`, commonly defaulting to 10,000. Raising this limit merely to allow deep offsets drives up resource costs without solving the fundamental problem.

### 2.1. When is from/size still suitable?

- Shallow pagination: the first page and several subsequent pages.
- Users need to jump to specific pages and total page count is meaningful.
- Small result sets, simple queries, and latency within SLO.
- UIs with capped pagination depth.

Do not turn the deep result window into a massive number just so one endpoint can load all data. For exports or batches, pick an appropriate sequential read API.

## 3. Scroll API and search context

### 3.1. What is a search context?

When starting a search request with the `scroll` parameter, Elasticsearch creates a search context on the relevant shards. This context holds the state needed for subsequent requests to read consecutive batches of the same search.

Visualize it as:

~~~mermaid
flowchart TD
    START["Initial search + scroll=1m"] --> CTX["Create search context on shards"]
    CTX --> B1["Return batch 1 + scroll_id"]
    B1 --> NEXT1["POST /_search/scroll"]
    NEXT1 --> B2["Return batch 2 + new scroll_id"]
    B2 --> NEXT2["POST /_search/scroll"]
    NEXT2 --> B3["Return batch 3"]
    B3 --> END["No hits left"]
    END --> CLEAR["Clear scroll context"]
~~~

Scroll is not simply passing larger offsets on every request. The client uses a scroll ID to tell Elasticsearch to keep reading from the preserved state.

### 3.2. Snapshot semantics

A scroll session scans data according to the search state at the time the search context was created:

- Documents added after the scroll starts generally do not appear in that session.
- Updates after start time do not automatically switch the session to the new version; the session may continue seeing the document state from the old snapshot.
- Documents deleted after start time may still appear in the session's results.
- To see newer changes, start another search/scroll session.

This helps exports that need a stable view throughout reading. However, scroll is not a database transaction and does not lock writers. Nor does it automatically sync changes occurring while the batch job runs.

### 3.3. A scroll ID is a continuation token, not a durable checkpoint

The scroll ID is an opaque value issued by Elasticsearch. Clients should not decode, fabricate, or infer position from it.

Each scroll response may return a new `_scroll_id`. Always use the latest ID for the next request and for clearing. Do not treat a scroll ID as a long-term checkpoint to persist and restart jobs hours/days later or across cluster restarts.

If a job needs durable recovery after failures, design an independent business checkpoint—such as a stable sort key with PIT + `search_after`, or a partitioning strategy by time/ID. With scroll, the simple and safe approach is usually a controlled partition restart paired with idempotent writes at the destination.

## 4. Initializing a scroll and reading the first batch

### 4.1. Initial search request

Example reading all documents in an export index in batches of 1,000:

~~~http
POST /catalog-export/_search?scroll=2m
{
  "size": 1000,
  "sort": ["_doc"],
  "track_total_hits": false,
  "query": {
    "match_all": {}
  }
}
~~~

Explanation:

- `scroll=2m` requests keeping the search context alive for two minutes from the request; subsequent scroll requests can extend the retention time.
- `size: 1000` is the number of hits requested per batch search response, not the total documents for the whole job.
- `sort: ["_doc"]` uses Lucene's internal order for fast scanning when relevance ordering is unnecessary.
- `track_total_hits: false` skips counting exact total hits if the job just reads until an empty batch.
- `match_all` retrieves all documents; production jobs usually add queries/filters to scope the exact dataset to export.

If relevance ordering is needed, query scoring and default score sorting can be used, though that typically costs more. For exports without business ordering requirements, `_doc` is a good choice.

### 4.2. Initial response

Illustrative response:

~~~json
{
  "_scroll_id": "DXF1ZXJ5QW5kRmV0Y2gBAAAAAAAA...",
  "took": 18,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 3,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "hits": [
      {
        "_index": "catalog-export",
        "_id": "P001",
        "_source": {
          "product_id": "P001",
          "name": "Tai nghe Bluetooth"
        },
        "sort": [123]
      }
    ]
  }
}
~~~

The scroll ID and response values in the example are illustrative. Actual hit counts in responses follow Search API semantics and shard topology; do not extrapolate the document count of a small example as a rule for every cluster.

Responses with `timed_out: true` or `_shards.failed > 0` must be treated as incomplete batches per job policy; do not silently mark a partition as exported.

## 5. Fetching the next batch

Use the latest `_scroll_id` from the response:

~~~http
POST /_search/scroll
{
  "scroll": "2m",
  "scroll_id": "DXF1ZXJ5QW5kRmV0Y2gBAAAAAAAA..."
}
~~~

Each response returns the next batch and may return a new scroll ID. Workflow:

1. Send the initial search request.
2. Save the current `_scroll_id`.
3. Process all hits in the batch.
4. Send the next scroll request with the latest ID.
5. Update the ID from the new response.
6. Repeat until `hits.hits` is empty.
7. Clear the scroll context in `finally` or an equivalent cleanup block.

**Do not stop simply because a batch has fewer hits than `size`.** Shard distribution and remaining document counts can make a batch smaller than the requested size. The standard termination condition is a response with zero hits.

### 5.1. Example request sequence

~~~text
Initial search:
  scroll=2m, size=1000
  -> hits batch 1, scroll_id=A

Scroll request:
  scroll=2m, scroll_id=A
  -> hits batch 2, scroll_id=B

Scroll request:
  scroll=2m, scroll_id=B
  -> hits batch 3, scroll_id=C

Scroll request:
  scroll=2m, scroll_id=C
  -> hits=[]

Clear:
  scroll_id=C
~~~

This example illustrates rotating IDs. The client must take the real ID from each response, never incrementing or reusing an old ID when a response supplies a new one.

## 6. Ending and releasing the scroll context

Scroll contexts hold resources on data nodes. When a job completes, is cancelled, or errors out, release the context as soon as possible.

### 6.1. Clearing a scroll context

~~~http
DELETE /_search/scroll
{
  "scroll_id": [
    "DXF1ZXJ5QW5kRmV0Y2gBAAAAAAAA..."
  ]
}
~~~

Multiple scroll IDs can be cleared in a single request depending on the API version. When slicing, each slice has its own scroll ID and must be cleaned up.

### 6.2. Do not rely on timeouts instead of cleanup

If a client does not send another request within the configured `scroll` duration, the context can expire and Elasticsearch frees it automatically. However, do not intentionally leave thousands of contexts sitting until timeout:

- Retained resources can increase heap pressure and file handle usage.
- Old segments may have to be retained while referenced by contexts.
- Too many contexts increase search management overhead.
- Mid-run job failures can leave contexts lingering until expiration.

Use `try/finally`, shutdown hooks, or worker/scheduler cleanup mechanisms.

### 6.3. Monitoring open search contexts

You can observe search contexts at the node level:

~~~http
GET /_nodes/stats/indices/search
~~~

Check the `indices.search.open_contexts` metric across nodes. Monitor before, during, and after batch jobs to spot contexts held too long. Metric field names/formats can vary by version; use the Node Stats API matching your running cluster.

## 7. Choosing scroll keep_alive and batch size

Two critical parameters are context retention duration and hits per batch.

### 7.1. Keep alive is not total job duration

`scroll=2m` does not mean the entire job must finish in two minutes. It sets how long the context is held after one request; each time the client sends the next scroll request with a new duration, the context is extended accordingly.

Pick a `keep_alive` long enough to process one batch and send the next request:

- If batch processing takes 5 seconds, a 1-minute keep alive may suffice.
- If writing a batch to the target system takes 90 seconds, a 1-minute keep alive can cause context expiration.
- Setting keep alive too long may hold resources unnecessarily when a worker hangs.

Measure batch processing time at P95/P99 and add a reasonable buffer. Do not pick excessively long durations to mask a bottlenecked pipeline.

### 7.2. Batch size too small

- Many request round trips.
- Increased HTTP and coordination overhead.
- Low throughput when each batch holds few documents.
- Longer job runtime due to repeated fixed overhead.

### 7.3. Batch size too large

- Large response payloads, increasing client memory usage.
- Sink writes may take too long, causing scroll context expiration.
- Increased heap/network pressure and GC.
- Retrying a large batch can be expensive.
- A single huge document or complex mapping makes batches take longer than expected.

### 7.4. How to choose batch size

Start with a moderate value (e.g., 500–1,000 hits per batch in a lab) and measure:

- Response size in bytes.
- Time to fetch a batch.
- Time to process and write to the sink.
- Worker heap/memory usage.
- Network throughput.
- Cluster search latency serving live users.
- Bulk rejections and errors from the target system.

Step up or down incrementally. No single batch size is optimal for every document: 1,000 tiny documents can be lighter than 100 documents carrying large payloads.

## 8. Using _doc sort when ranking is unnecessary

Scroll is typically used to traverse all data, not to return results ordered by relevance. When score ordering is unnecessary, specify:

~~~http
POST /catalog-export/_search?scroll=1m
{
  "size": 1000,
  "sort": ["_doc"],
  "query": {
    "match_all": {}
  }
}
~~~

`_doc` is an internal order optimized for scroll scans. Do not treat it as a stable business order across runs or across index rebuilds.

If the export requires ordering by `created_at`, `event_id`, or a business key, specify the sort and tie-breaker explicitly. Complex sorting can consume extra CPU and memory; benchmark before running on large indices.

### 8.1. Skip computing scores when scores are unneeded

For exports, relevance ranking is usually unnecessary. Use `match_all` or filter queries in filter context, paired with `_doc` sort. If the query phase only filters documents, avoid computing BM25 for an order the sink ignores.

### 8.2. Do not use _doc as a checkpoint

Internal order can change during segment merges, reindexing, or index updates. If resuming across independent sessions is required, use an ordered business key and explicit checkpoint strategy—never persist `_doc` positions expecting subsequent runs to resume at the exact spot.

## 9. Slicing: splitting a scroll into parallel streams

For very large indices, sliced scroll can split the work into independent partitions. Each slice has its own scroll context and scroll ID.

### 9.1. Example: slice 0 of 4 slices

~~~http
POST /catalog-export/_search?scroll=2m
{
  "size": 1000,
  "sort": ["_doc"],
  "slice": {
    "id": 0,
    "max": 4
  },
  "query": {
    "match_all": {}
  }
}
~~~

The remaining workers use `id` 1, 2, and 3 respectively with the same `max: 4`. Each worker runs its own scroll loop, tracks its own scroll ID, and clears its own context.

### 9.2. Benefits and costs

| Benefits | Costs / risks |
|---|---|
| Can read and process multiple partitions in parallel | More search contexts |
| Increases throughput when the cluster has spare capacity | Increases search/bulk load and network traffic |
| One failed slice can retry independently if sink is idempotent | Must manage per-slice state |
| Can utilize multiple shards/nodes | Slices may not be perfectly balanced |

### 9.3. Choosing the slice count

Start near the number of primary shards or the worker count the cluster can serve, then benchmark. Adding slices does not guarantee linear throughput gains. Too many slices can increase contexts, CPU, queues, network traffic, and contention with production searches.

Do not run multiple independent jobs scanning the entire index concurrently when one job can be split into controlled slices.

### 9.4. Slice independence

Each slice requires:

- An initial search request with `slice.id` and `slice.max`.
- Its own scroll ID.
- A worker responsible for batch processing and checkpointing.
- Separate cleanup upon completion or failure.

Never pass slice 0's scroll ID to slice 1. If one slice fails, do not mark the overall job complete while other slices are still running or failed.

## 10. Error handling, retries, and idempotency

Scroll is usually part of a multi-step pipeline: reading Elasticsearch, transforming documents, and writing to a database, object storage, queue, or another index. Reliability depends on batch handling.

### 10.1. Errors while fetching batches

Possible errors:

- Scroll context expired.
- Node disconnected or shard unavailable.
- Request timeout.
- Search response contains shard failures.
- Client used an old or invalid scroll ID.
- Cluster restarted or context was cleared.

Do not retry indefinitely with the same scroll ID. Once a context is gone, decide whether to restart the partition or move to a mechanism with more durable checkpoints.

### 10.2. Errors while writing to the sink

For example, a worker reads a batch of 500 documents, writes 350, and then fails. Retrying the entire batch may re-write the first 350 documents.

Design an idempotent sink:

- Use Elasticsearch `_id` or a stable business key as the key.
- Upsert by version/sequence when needed.
- Enforce unique constraints in databases.
- Record event IDs for deduplication.
- Commit checkpoints only after the batch is durably processed.
- If the sink supports transactions, write data and checkpoint within the same transaction boundary.

Scroll IDs do not provide exactly-once delivery to target systems. In practice, design **at-least-once + idempotent sink**, or a recoverable checkpoint mechanism.

### 10.3. Do not store scroll IDs as long-term checkpoints

Scroll IDs are bound to cluster search contexts. They can expire, be cleared, or be lost during node/cluster incidents. Do not save them in a job table to restart the next day assuming the cursor remains valid.

Durable checkpoints should be:

- Partition keys (tenant, date, ID range).
- Business watermarks.
- Stable sort keys.
- Short-lived PIT IDs if using PIT/`search_after`.
- Committed batch/partition numbers in the sink.

With scroll, when a context is lost, restart the partition and let the idempotent sink reprocess previously written data.

### 10.4. Handling shard failures and timeouts

If a response has `timed_out: true` or `_shards.failed > 0`, do not automatically treat the batch as complete. Log with correlation/job ID, shard failure reason, index, slice, and batch number. Decide whether to retry or quarantine based on error type.

Do not log full sensitive documents. Scroll IDs should also be treated as operational tokens with restricted sharing.

## 11. Scroll and Bulk API in export/import pipelines

Scroll is a **read** mechanism. The Bulk API is a **multi-operation write** mechanism. Both APIs are commonly combined in pipelines:

~~~mermaid
flowchart LR
    SRC["Elasticsearch source"] --> SCROLL["Scroll reader"]
    SCROLL --> BATCH["Batch buffer"]
    BATCH --> TRANSFORM["Validate / transform"]
    TRANSFORM --> BULK["Bulk writer"]
    BULK --> DEST["Elasticsearch destination"]
    BULK --> CHECK["Persist checkpoint"]
    CHECK --> SCROLL
~~~

Example:

1. Scroll reads 500–1,000 documents.
2. Worker validates and transforms.
3. Worker builds a Bulk request with `index`, `create`, `update`, or `delete` per business rules.
4. Check each item's response because Bulk HTTP 200 can still contain item errors.
5. Checkpoint the batch only after the sink succeeds per policy.
6. Continue scrolling the next batch.

### 11.1. Bulk HTTP 200 does not mean every item succeeded

Bulk responses have an `errors` field and an `items` list. Inspect the status/error of every item. Separate transient errors (429, certain 5xx) from data/mapping errors that cannot succeed when retried as-is.

### 11.2. When both source and destination are Elasticsearch

If you simply need to move documents from one index to another, consider `_reindex`:

~~~http
POST /_reindex
{
  "source": {
    "index": "catalog-v1"
  },
  "dest": {
    "index": "catalog-v2"
  }
}
~~~

`_reindex` is a server-side API combining source reading and destination writing, supporting queries, scripts, pipelines, slicing, and throttling. It typically requires less orchestration code than building a custom scroll + bulk pipeline.

Write custom scroll + bulk when you need to:

- Write to non-Elasticsearch systems.
- Apply complex application-level business logic or transformations.
- Write to multiple different sinks.
- Enforce custom controls, quarantine, and checkpoints.
- Integrate with an event bus or database.

## 12. Comparing pagination and data-reading strategies

| Mechanism | Suitable cases | Advantages | Limitations |
|---|---|---|---|
| `from/size` | Shallow pagination, page jumping | Simple, widely supported | Deep offsets consume resources, capped by result window |
| Scroll | Batch exporting/scanning large sets | Reads batches from a stable search context | Holds contexts, needs cleanup, unsuitable for interactive UI pagination |
| `search_after` | Sorted deep pagination | No large offsets, cursor based on sort values | Needs stable sort; does not preserve a snapshot by itself |
| `PIT + search_after` | Deep pagination needing a consistent snapshot | Keeps data view stable and sort-based cursor | Also holds context; must close PIT and manage `keep_alive` |
| `_reindex` | Copying one Elasticsearch index to another | Server-side, supports filters/scripts/pipelines | Writes only to Elasticsearch destinations; does not replace custom exports |
| Bulk API | Writing many documents | Good batch write throughput | Not a read/pagination API |

### 12.1. Scroll vs. PIT + search_after

Scroll maintains a search context and uses scroll IDs to fetch subsequent batches. PIT + `search_after` holds a snapshot via PIT while the client sends the last hit's sort values to get the next page.

For UIs requiring deep pagination, PIT + `search_after` is generally recommended over scroll. For sequential batch-reading jobs, scroll remains useful if contexts, batch size, and cleanup are properly controlled.

### 12.2. PIT + search_after example

Open PIT:

~~~http
POST /catalog-export/_pit?keep_alive=1m
~~~

The response returns a PIT ID. Use that ID in searches:

~~~http
POST /_search
{
  "size": 500,
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "1m"
  },
  "sort": [
    { "created_at": "asc" },
    { "_shard_doc": "asc" }
  ],
  "query": {
    "match_all": {}
  }
}
~~~

Take the `sort` array from the last hit of the response and send those exact values in `search_after` on the next request:

~~~http
POST /_search
{
  "size": 500,
  "pit": {
    "id": "<LATEST_PIT_ID>",
    "keep_alive": "1m"
  },
  "sort": [
    { "created_at": "asc" },
    { "_shard_doc": "asc" }
  ],
  "search_after": [
    "2026-11-29T10:00:00Z",
    4294967298
  ],
  "query": {
    "match_all": {}
  }
}
~~~

The values in `search_after` are illustrative; replace them with the real `sort` array of the last hit while preserving data types. If the response supplies a new PIT ID, use the latest ID for the next request.

Close PIT when finished:

~~~http
DELETE /_pit
{
  "id": "<LATEST_PIT_ID>"
}
~~~

PIT also retains search context resources. Set `keep_alive` long enough for the interval between pages, update the PIT ID from responses, and close upon completion.

## 13. Designing a reliable export job

A large export job should have explicit state rather than being just a loop calling scroll.

### 13.1. Suggested state machine

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running
    Running --> ProcessingBatch
    ProcessingBatch --> Running: Sink commit succeeded
    ProcessingBatch --> RetryableFailure: Transient error
    RetryableFailure --> Running: Retry partition
    ProcessingBatch --> Failed: Unrecoverable error
    Running --> Completed: No hits left, all slices done
    Failed --> Restarted: Controlled partition restart
    Restarted --> Running
    Completed --> [*]
~~~

### 13.2. Metadata to persist

| Field | Purpose |
|---|---|
| `job_id` | Identifies the export run |
| `source_index`/alias | Records data source |
| `query_hash` or query version | Identifies exact export criteria |
| `started_at` | Start timestamp |
| `slice_id`, `slice_max` | Tracks parallel partitions |
| `batch_number` | Tracks progress |
| `read_count` | Number of documents read |
| `write_success_count` | Number of documents written successfully to sink |
| `write_failure_count` | Number of failed documents |
| `checkpoint` | Committed business milestone |
| `status` | Created/Running/Failed/Completed |
| `error_summary` | Categorized error, without storing sensitive payloads |

Do not store scroll IDs as long-term recovery checkpoints. You can hold them temporarily in worker memory or secret-protected job runtime state to continue an active session; if the session is lost, restart from durable partitions/checkpoints.

### 13.3. Idempotency and version ordering

If the source can change during an export, clarify the objective:

- Export a snapshot at start time.
- Export all changes up to a watermark.
- Continuously sync from a source of truth.

Scroll only provides a read-time snapshot search context. To sync changes arising afterward, combine outbox/CDC/event logs with watermarks and handle creates/updates/deletes. Do not treat a single scroll scan as a CDC mechanism.

## 14. Java integration with Elasticsearch Java API Client

The example below uses the Java API Client. Builder/API names can change across dependency versions; verify your project version before copying.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.ScrollResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

import java.io.IOException;
import java.util.List;
import java.util.function.Consumer;

public class CatalogScrollExporter {
    private final ElasticsearchClient client;

    public CatalogScrollExporter(ElasticsearchClient client) {
        this.client = client;
    }

    public void export(Consumer<Hit<ProductDocument>> sink)
            throws IOException {
        String scrollId = null;

        try {
            SearchResponse<ProductDocument> first = client.search(s -> s
                .index("catalog-export")
                .size(500)
                .sort(sort -> sort.field(field -> field.field("_doc")))
                .query(q -> q.matchAll(m -> m))
                .scroll(t -> t.time("2m")),
                ProductDocument.class
            );

            scrollId = first.scrollId();
            List<Hit<ProductDocument>> hits = first.hits().hits();

            while (!hits.isEmpty()) {
                for (Hit<ProductDocument> hit : hits) {
                    sink.accept(hit);
                }

                String currentScrollId = scrollId;
                ScrollResponse<ProductDocument> next = client.scroll(s -> s
                    .scrollId(currentScrollId)
                    .scroll(t -> t.time("2m")),
                    ProductDocument.class
                );

                scrollId = next.scrollId();
                hits = next.hits().hits();
            }
        } finally {
            if (scrollId != null) {
                String idToClear = scrollId;
                client.clearScroll(c -> c.scrollId(idToClear));
            }
        }
    }
}
~~~

The loop uses the same `List<Hit<ProductDocument>>` type for the initial batch and subsequent batches, allowing continuous processing until the scroll response is empty. `scrollId` is always updated from the latest response and the final ID is cleared in `finally`.

### 14.1. Java handling rules

- Never let exceptions while writing to the sink skip scroll cleanup.
- Handle response timeouts and shard failures before checkpointing.
- Sinks should be idempotent by `hit.id()` or business key.
- Do not persist scroll IDs in a database as long-lived resume tokens.
- Bound worker/slice counts and batch sizes via configuration.
- Never log sensitive `_source` or full scroll IDs.
- Use timeouts and cancellation for controlled job termination.

## 15. Spring Data Elasticsearch integration

Spring Data Elasticsearch provides abstractions to read results via streams/scroll depending on version. Some APIs return a `SearchHitsIterator`, which must be closed to release resources.

Structural example:

~~~java
Query query = Query.findAll();
query.setPageable(PageRequest.of(0, 500));

SearchHitsIterator<ProductDocument> iterator =
    operations.searchForStream(
        query,
        ProductDocument.class,
        IndexCoordinates.of("catalog-export")
    );

try {
    while (iterator.hasNext()) {
        SearchHit<ProductDocument> hit = iterator.next();
        exportSink.accept(hit.getId(), hit.getContent());
    }
} finally {
    iterator.close();
}
~~~

API names, scroll time configuration, and iterator behavior depend on the Spring Data Elasticsearch version. Check documentation for your exact version; if slicing, scroll IDs, metrics, and granular cleanup are needed, the Java API Client/REST API may offer clearer control.

Do not hold iterators open inside user HTTP requests. Run them in background workers/jobs with timeouts, cancellation, and cleanup.

## 16. Security and operations

Scroll jobs can read massive volumes of data, so access and observability must be restricted:

- Grant read permissions only on the exact indices/aliases to export.
- Construct tenant/owner filters from the authenticated security context.
- Never allow clients to arbitrarily pick indices or queries to export the entire cluster.
- Protect scroll IDs and API keys; never write them to public logs.
- Limit concurrent jobs, batch sizes, slice counts, and `keep_alive`.
- Monitor open contexts, heap, file handles, disk, CPU, and search latency.
- Cancel jobs and clear contexts when workers shut down.
- Check response timeouts/shard failures before marking a batch complete.
- Set retention policies on exported files and audit logs per data policy.

### 16.1. When the cluster is under load

If search latency rises, CPU/heap is high, or the search thread pool experiences rejections:

1. Reduce batch size or slice count.
2. Reduce concurrent jobs.
3. Add worker-side pauses/backpressure if the sink or cluster is saturated.
4. Schedule jobs off-peak if possible.
5. Pause jobs when SLOs are breached.
6. Inspect open scroll contexts and clear unneeded ones.

Increasing `keep_alive` does not resolve CPU bottlenecks or bulk rejections. It only changes how long contexts are retained.

## 17. Common errors and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Using large `from` to export millions of documents | Wastes resources and exceeds result window | Use scroll or PIT + `search_after` |
| Using scroll for UI pagination | Holds contexts across user actions | Use PIT + `search_after` |
| Forgetting to pass the latest scroll ID | Next request uses stale cursor or fails | Update ID from every response |
| Stopping when batch has fewer hits than `size` | May skip the final batch | Continue until `hits` is empty |
| Failing to clear scroll | Context holds resources until timeout | Cleanup in `finally` |
| Choosing too short `keep_alive` | Context expires while sink processes slowly | Measure batch processing P95/P99 and add buffer |
| Choosing too long `keep_alive` | Holds contexts long after worker crashes | Choose just enough and clear proactively |
| Batch size too large | Heap/GC/network pressure | Tune to payload size and sink speed |
| Too many slices | Increases contexts and CPU contention | Benchmark slice counts under control |
| Treating `_doc` sort as business ordering | Results lack stable order across runs | Use sort fields and business checkpoints |
| Treating scroll ID as a durable checkpoint | Cannot resume after context expires | Use partitions/checkpoints or PIT + `search_after` |
| Retrying batch with non-idempotent sink | Duplicate writes or bad overwrites | Idempotency key, versions, unique constraints |
| Ignoring Bulk item errors | Marks batch successful despite failed items | Inspect every item and classify retries |
| Ignoring shard failures | Incomplete export data | Handle timeouts/failures as incomplete batches |
| Assuming scroll syncs new data | Misses updates/deletes after snapshot | Combine CDC/outbox and watermarks |
| Letting multiple jobs scan whole index simultaneously | Unnecessary load | Slicing/partitioning and concurrency limits |

## 18. API selection criteria

Use the following questions to pick the right mechanism:

| Requirement | Choice |
|---|---|
| Shallow UI pagination | `from/size` |
| Deep user pagination needing a consistent snapshot | PIT + `search_after` |
| Sequential batch reading of hundreds of thousands or millions of documents | Scroll |
| Export needing durable sorting/checkpointing across sessions | PIT + `search_after` with stable sort keys or partitioning by business key |
| Moving an Elasticsearch index to a new index | `_reindex` |
| Bulk writing into Elasticsearch | Bulk API |
| Continuous change synchronization | Outbox/CDC/event logs, not scroll alone |
| Relevance ranking | Query DSL and scoring; scroll is not a new ranking mechanism |

### 18.1. Decision rules

1. **Shallow UI pagination:** start with `from/size`.
2. **Deep UI pagination:** use PIT + `search_after` with stable sorting and a tie-breaker.
3. **Batch scanning one snapshot:** use scroll if the job can finish within managed context lifetimes and includes cleanup.
4. **Exports needing durable resume:** partition/checkpoint by business keys; consider PIT + `search_after`.
5. **Elasticsearch-to-Elasticsearch copying:** evaluate `_reindex` first.
6. **Continuous sync:** use CDC/outbox and watermarks; scroll only handles initial snapshot backfill.
7. **In all cases:** measure latency, memory, throughput, shard failures, and data completeness on representative workloads.

## 19. Practice exercises

### Exercise 1 — Writing a scroll loop

Create an index with 5,000 documents. Send an initial search request with `scroll=1m`, `size=500`, `sort: ["_doc"]`. Write a client reading until an empty batch, printing each batch's document count, and clearing the scroll in `finally`.

### Exercise 2 — Testing keep_alive

Run the same job with `keep_alive` of 10 seconds, 30 seconds, and 2 minutes. Add simulated processing time between batches. Observe when the context expires and explain why `keep_alive` must be based on batch processing time.

### Exercise 3 — Tuning batch size

Compare batch sizes of 100, 500, 1,000, and 5,000 documents. Record payload bytes, client memory, throughput, P95 batch processing time, and cluster search latency.

### Exercise 4 — Slicing

Create an index with multiple primary shards. Run 4 slices with IDs 0–3. Cross-check unique ID totals and document counts against a non-sliced scan. Observe load as slice counts increase.

### Exercise 5 — Handling sink errors

Simulate a sink writing part of a batch and then failing. Retry the batch and prove data is not duplicated thanks to idempotency keys/unique constraints. Commit checkpoints only after durable sink processing.

### Exercise 6 — Comparing scroll and PIT + search_after

On the same dataset and stable sort, read all documents with scroll and with PIT + `search_after`. Compare client complexity, resource lifetimes, checkpoint capability, and worker restart handling.

### Exercise 7 — Exporting to a new index

Write a scroll + Bulk pipeline to transform documents before writing to a destination index. Check Bulk `errors` and per-item responses. Compare with `_reindex` using a script/pipeline.

### Exercise 8 — Designing a production job

Design a per-tenant, per-date export job with job ID, slices, batch numbers, retries, cancellation, metrics, auditing, and retention. Explain how to guarantee tenant filters are enforced by the backend.

### Exercise 9 — Choosing an API by requirement

Provide choices and rationale for these scenarios:
- Users viewing pages 1–5.
- Users needing to reach page 2,000.
- A data warehouse needing a snapshot export of 20 million documents.
- Rebuilding index v2 from index v1.
- Syncing all changes throughout the day.
- Writing 100,000 documents into an index.

## 20. Key points to remember

- **Scroll** maintains a search context to read results sequentially in batches; it is not offset pagination.
- Scroll IDs are opaque tokens; always use the latest ID and clear upon completion.
- `scroll keep_alive` is how long the context must be kept between requests, not total job duration.
- Keep reading until an empty batch; do not stop merely because a batch has fewer hits than `size`.
- `size` controls the batch; actual payload also depends on shard count and document size.
- `_doc` sort fits scans that do not require relevance or business ordering.
- Sliced scroll creates multiple independent contexts; increasing slices must accompany benchmarks and concurrency limits.
- Scroll reads a snapshot at start time and does not replace CDC/outbox for capturing new changes.
- Scroll IDs are not durable checkpoints; use idempotent sinks and business checkpoints.
- The Bulk API is a write mechanism; inspect per-item errors even on HTTP 200.
- For deep UI pagination, prefer PIT + `search_after`; for copying indices, consider `_reindex`.
- Always clean up contexts, monitor open contexts, and stop/backpressure when the cluster breaches SLOs.

In Elasticsearch, picking the right pagination API depends on **data-reading goal, consistency, resumability, and resource budget**. Scroll is very helpful for controlled batch scans; PIT + `search_after` is better suited to deep pagination; `_reindex` handles server-side index transfers; and Bulk serves batch writes.
