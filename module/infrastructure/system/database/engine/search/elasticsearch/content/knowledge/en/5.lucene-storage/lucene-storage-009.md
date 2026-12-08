# Observing the Impact of Refresh and Merge Through Experiments

## 1. Objectives and Context

**Elasticsearch** uses **Apache Lucene** to store search structures inside each shard. When a document is written, it does not necessarily appear immediately in `_search` results; after a **refresh**, new changes become searchable. Over time, writes and refreshes produce many **Lucene segments**; Lucene runs **segment merges** to consolidate segments, improve search structures, and reclaim space from deleted or superseded documents.

This hands-on lab belongs to the **Lucene and Storage** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Directly observing refresh and merge builds foundational intuition for indexing, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, and query optimization. It also helps prevent choosing poor `refresh_interval` values, forcing refreshes per request, or running force merges indiscriminately during shard operations. These REST API commands can be invoked directly via `curl` or from Java/Spring Data Elasticsearch.

After this lesson, you will be able to:

1. Separate **write acknowledgment**, **GET by ID**, **search visibility**, **Lucene commit**, and **durability**.
2. Observe document visibility latency before/after `_refresh` through repeatable steps.
3. Observe changes in `segments.count`, `refresh.total`, `merges.total`, segment size, and deleted document counts.
4. Contrast **frequent refreshes** against **batched writes followed by refresh**, identifying effects on write speed, segment count, and merge cost.
5. Try `_forcemerge` under controlled conditions to distinguish **automatic merging** from **manual force merging**.
6. Propose a refresh configuration suited to a real-world application's indexing throughput and visibility latency requirements.

> **Experiment Prerequisites:** Run on a self-managed Elasticsearch or Elastic Cloud Hosted cluster, using a dedicated lab index where you have permission to create/delete and monitor. Never run `_forcemerge` on production indices still receiving writes. Elastic Cloud Serverless supports the refresh concept with different setting/API limits and **does not provide the Force Merge API**.

## 2. The Nature of Refresh, Flush, and Merge

### 2.1. A Simplified Write Lifecycle

~~~mermaid
flowchart TD
    A["App sends Index / Bulk API"] --> B["Shard accepts write operation"]
    B --> C["Indexing buffer + translog"]
    C --> D["Refresh opens searcher on new data"]
    D --> E["New segments become searchable"]
    E --> F["Many small segments accumulate over time"]
    F --> G["Lucene background merge"]
    G --> H["Fewer larger segments, partial tombstone/deletes reclaimed"]
    C -. "Flush / Lucene commit" .-> I["Commit point, translog can be cleaned up as appropriate"]
~~~

The diagram shows only the conceptual flow; writing, refreshing, flushing, and merging are executed by Elasticsearch/Lucene with substantial concurrency and version-dependent details. What matters is that **each stage solves a different problem**.

| Mechanism | Primary Goal | Observable Impact | Should Not Be Confused With |
|---|---|---|---|
| **Successful index request** | Accept and process the write per configured ack/durability rules | Returns `201` or `200`; GET by ID can usually see the new version | All searches already seeing the data |
| **Refresh** | Make recent changes searchable | Search/`_count` sees new documents; `refresh.total` increments; segments may appear | A flush/commit guaranteeing durability |
| **Flush** | Create a Lucene commit and manage translog lifecycle | `flush`, `translog`, and committed segment status change | A prerequisite for documents to be searchable |
| **Merge** | Combine segments and drop non-live data when eligible | Segment count can drop; `merges.total` increments; `docs.deleted` can drop | Something to call manually after every write |
| **Force merge** | Request active consolidation on a shard | Sharply reduces segment count; can trigger heavy I/O and temp disk usage | An arbitrary speedup tool for actively written indices |

**Refresh is the search-visibility event.** **Flush** relates to commits/translog. **Merge** reshapes segment structure. The three can happen close together without being synonymous.

### 2.2. GET by ID and Search View Data Through Different Mechanisms

Suppose we just wrote `PUT /orders/_doc/42`:

- `GET /orders/_doc/42` defaults to **real-time GET**: it can read the new version before a refresh.
- `POST /orders/_search` and `GET /orders/_count` run against the searchable index state, so they may not see the new version before a refresh.
- `GET /orders/_doc/42?realtime=false` uses a non-real-time read; before a refresh, it can reflect the older searchable snapshot.

This is why an application may report “write succeeded, GET sees the document, yet a `match` query still returns nothing”. That behavior is normal **near real-time** behavior—not necessarily a broken shard, slow replication, or a buggy Query DSL query.

### 2.3. A Segment Is Not a Shard

A **primary shard** is a logical Lucene index and can hold **multiple segments**. Replica shards store corresponding replicated data. A segment contains search structures such as the inverted index, doc values, or document storage/recovery data; details depend on mapping and Lucene features.

~~~text
Index: lab_refresh_merge_009
└── Shard 0 (primary)
    ├── Segment _0  (older documents)
    ├── Segment _1  (subsequent write and refresh batch)
    ├── Segment _2  (subsequent write and refresh batch)
    └── ... background merge may combine some segments
~~~

A refresh **can** create or expose new segments, yet there is no strict one-to-one mapping between **number of refreshes** and **number of segments**. Lucene also merges segments in the background. Therefore, read actual metrics instead of guessing from the number of commands sent.

## 3. Observation Tools and How to Read Metrics

Use the following endpoints during the lab:

| API | Data to Inspect | Purpose |
|---|---|---|
| `GET /{index}/_count` | `count` | See how many documents are searchable |
| `GET /{index}/_doc/{id}` | `found`, `_source` | Contrast real-time GET against search |
| `POST /{index}/_refresh` | HTTP status, `_shards` | Explicitly make new data searchable |
| `GET /{index}/_stats/refresh,merge,segments,docs` | `refresh.total`, `merges.total`, `segments.count`, `docs.count`, `docs.deleted` | Track changes across each phase |
| `GET /{index}/_segments` | Segment name, `num_docs`, `deleted_docs`, `size_in_bytes`, `committed`, `search` | Inspect Lucene segment details |
| `GET /_cat/segments/{index}` | `segment`, `docs.count`, `docs.deleted`, `size`, `searchable` | Quick terminal inspection |
| `POST /{index}/_forcemerge` | Completion/error of request | Verify manual merging on a write-stopped index |

**Permission note:** monitoring APIs, especially `_segments` and `_cat/segments`, require `monitor` or equivalent privileges; CAT segments may require cluster-monitoring privileges. CAT APIs are designed for human terminal reading; for automated metric collection, prefer JSON APIs.

### 3.1. Statistics Fields Commonly Misread

In `_stats`, you typically see:

~~~json
{
  "indices": {
    "lab_refresh_merge_009": {
      "primaries": {
        "docs": { "count": 126, "deleted": 75 },
        "refresh": { "total": 10, "total_time_in_millis": 14 },
        "merges": { "total": 2, "total_time_in_millis": 23 },
        "segments": { "count": 5 }
      }
    }
  }
}
~~~

**All numbers are purely illustrative**, not guaranteed lab outputs.

- `primaries` covers **primary shards only**; `total` usually sums primaries and replicas. If replicas exist, do not mix the two scopes.
- `docs.count` is the count of non-deleted Lucene documents across segments, which need not match business document counts when mappings use `nested` or special structures.
- `docs.deleted` is the count of Lucene documents marked deleted and not yet reclaimed across the measured segments. This figure **can differ** from DELETE call counts due to updates, soft deletes, merges, and internal mechanics.
- `refresh.total` and `merges.total` are **counters**; compute deltas between two checkpoints over the same measurement scope. Counters can reset if a shard relocates or the service restarts.
- `segments.count` is a **point-in-time gauge**, not a counter. It can rise and fall when background merges run; it need not increment by exactly one after each refresh.
- `merges.current` (when present) shows active merges; `merges.total` reflects completed merge operations under current stats.

### 3.2. Measurement Checklist

At each milestone, record:

| Milestone | `_count` | `refresh.total` | `segments.count` | `merges.total` | `docs.deleted` | Notes |
|---|---:|---:|---:|---:|---:|---|
| T0: index just created | | | | | | Baseline |
| T1: write finished, before refresh | | | | | | GET vs. search |
| T2: `_refresh` called | | | | | | New doc searchable |
| T3: 8 batches written, refresh after each | | | | | | Observe segments |
| T4: partial document delete | | | | | | Tombstones/deletes |
| T5: force merge after stopping writes | | | | | | Segment/deleted reduction |
| T6: index cleanup | | | | | | Excluded from comparison |

When numbers differ from expectations, record plausible causes: background merges, spontaneous refreshes, API limits, measurement timing, shard state, and version. Never “fudge” measurements to match illustrative tables.

## 4. Preparing the Lab Environment

This lab uses **Bash + curl**. For Windows PowerShell, adapt environment variable and loop syntax or run inside Git Bash/WSL. Commands assume `curl` supports `--fail-with-body`.

All examples use a **dedicated lab index**. You do not need to disable Elasticsearch security, alter cluster-wide settings, or stop nodes.

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_refresh_merge_009"
~~~

Use an API key with **least-privilege permissions** for creating indices, writing/reading, updating index settings, reading stats, and force merging within the lab environment. Never commit real keys into source code, Git, screenshots, shared logs, or submissions.

### 4.1. Create One Primary Shard and Disable Periodic Refresh

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "refresh_interval": "-1"
    },
    "mappings": {
      "properties": {
        "message": { "type": "text" },
        "kind":    { "type": "keyword" },
        "value":   { "type": "long" }
      }
    }
  }'
~~~

**Why this configuration?**

- **One primary shard**: avoids variance from multi-shard distribution and simplifies tracking `primaries`.
- **Zero replicas**: avoids duplicating segments across copies and eliminates noise. This is strictly a test setup, unsuitable for production requiring fault tolerance.
- **`refresh_interval: "-1"`**: disables **periodic refresh** to make before/after `_refresh` comparisons clear. It does not forbid every other refresh trigger, so pre-refresh results can still differ if another cluster trigger fires.
- **Explicit mapping**: prevents dynamic mapping from altering data structures mid-experiment.

**Caution with `refresh=wait_for`:** when `refresh_interval=-1`, a request with `refresh=wait_for` can wait indefinitely if nothing else triggers a refresh. In this lab, use `refresh=false` on writes and call `_refresh` explicitly at measurement points.

Do not delete an already-existing index of the same name just to rerun the lab. If the index exists, pause and check or choose another controlled lab name.

### 4.2. Measure Baseline T0

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_stats/refresh,merge,segments,docs?filter_path=indices.*.primaries.refresh,indices.*.primaries.merges,indices.*.primaries.segments,indices.*.primaries.docs" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_segments?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Record baseline **T0**. Right after index creation, segment count may be 0, while counters might already hold non-zero initial values from system tasks; measuring **deltas** relative to T0 is more reliable than assuming all metrics start at 0.

## 5. Experiment A — Write Succeeds Yet Search Does Not See It Yet

### Step A1. Write a Document Without Forcing Refresh

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/seed-1?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "message": "Document chua refresh",
    "kind": "seed",
    "value": 1
  }'
~~~

Expected output includes `result: "created"` confirming success. Yet at the moment the response arrives, search is **not required** to see the document.

### Step A2. Compare GET by ID and `_count`

~~~bash
# Real-time GET: likely sees the document immediately
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_doc/seed-1?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

# Search visibility: may not see it yet before refresh
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

# Non-real-time read to contrast with default GET
curl -i --silent --show-error \
  "$ES_URL/$INDEX/_doc/seed-1?realtime=false" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

**Typical expectations when no other refresh has occurred:**

| Test | Result |
|---|---|
| PUT document | Succeeded |
| Real-time GET `/_doc/seed-1` | `found: true` |
| `_count` | `count: 0` |
| Non-real-time GET `realtime=false` | May return `found: false` |

Elasticsearch has other refresh mechanisms besides periodic scheduling; therefore, if `_count` already shows 1, check whether a request used `refresh=true`, `_refresh`, or background activity triggered a refresh. Never claim `refresh_interval=-1` guarantees search will never see data.

### Step A3. Call the Refresh API

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_stats/refresh,merge,segments,docs?filter_path=indices.*.primaries.refresh,indices.*.primaries.merges,indices.*.primaries.segments,indices.*.primaries.docs" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Expected after a successful refresh: `_count` equals **1** (assuming no other operations), and `refresh.total` increases relative to T0. `segments.count` usually gains a segment containing the document; however, do not treat one-refresh-equals-one-segment as an exact rule.

### Mini-Conclusion from Experiment A

**Visibility is not durability.** Refresh makes new data searchable; durability depends on write acknowledgment, translog, replication, and system configuration. Do not use `_refresh` in place of backups, flush, or data protection mechanisms. Seeing the new version via GET before refresh does not prove every query type will see it.

## 6. Experiment B — Multiple Refreshes and Segment Count

The goal is to run **8 write batches**, 25 documents each, calling refresh after every batch. If small batches are continually refreshed, Lucene can produce many small segments. Background merges may run concurrently and reduce the segment count.

### Step B1. Ingest 200 Documents via the Bulk API

The Bash example below generates NDJSON on **standard input**, avoiding temporary files. `--data-binary @-` preserves newlines, including the trailing newline required by the Bulk API.

~~~bash
for batch in $(seq 1 8); do
  if [ "$batch" -ge 6 ]; then
    kind="obsolete"
  else
    kind="active"
  fi

  {
    for i in $(seq 1 25); do
      doc_id=$((batch * 1000 + i))
      printf '{"index":{"_id":"%s"}}\n' "$doc_id"
      printf '{"message":"Segment lab batch %s item %s","kind":"%s","value":%s}\n' \
        "$batch" "$i" "$kind" "$i"
    done
  } | curl --fail-with-body --silent --show-error \
    -X POST "$ES_URL/$INDEX/_bulk?refresh=false&filter_path=errors,took,items.*.error" \
    -H "Authorization: ApiKey $ES_API_KEY" \
    -H "Content-Type: application/x-ndjson" \
    --data-binary @-

  curl --fail-with-body --silent --show-error \
    -X POST "$ES_URL/$INDEX/_refresh" \
    -H "Authorization: ApiKey $ES_API_KEY"

  curl --fail-with-body --silent --show-error \
    "$ES_URL/$INDEX/_stats/refresh,merge,segments,docs?filter_path=indices.*.primaries.refresh,indices.*.primaries.merges,indices.*.primaries.segments,indices.*.primaries.docs" \
    -H "Authorization: ApiKey $ES_API_KEY"
done
~~~

**Check the output of every Bulk request**: if `errors=true`, investigate every failed item before assuming all data was written. The URL uses `filter_path` to shorten responses, but for diagnosis, rerun on lab data with the full response. Do not blindly proceed with analysis when a Bulk batch reports errors.

Expected outcome if all succeed: after 8 batches plus 1 seed document, `_count` is **201**. Since the lab has no nested documents and no other writes, 201 is the exact count at that point.

### Step B2. Inspect Segment Details

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_cat/segments?v=true&h=index,shard,prirep,segment,docs.count,docs.deleted,size,committed,searchable" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_segments?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

In `_cat/segments`, observe names like `_0`, `_1`, `_a` (varying by version and write activity); each name represents one segment. In `_segments`, inspect:

- `num_docs`: number of live Lucene documents in the segment.
- `deleted_docs`: number of documents marked deleted in the segment.
- `size_in_bytes`: byte size of the segment.
- `committed`: whether the segment belongs to a synced Lucene commit.
- `search`: whether the segment is ready to serve search queries.

**`committed` and `search` are two distinct attributes.** A segment can be searchable before it is committed under Lucene/Elasticsearch mechanics. This clearly illustrates **refresh ≠ flush**.

### Step B3. How to Interpret the Metrics

After each batch:

1. `refresh.total` usually increases because you called refresh.
2. `segments.count` may rise if new segments are created.
3. `merges.total` can increase at any time if background merging triggers.
4. If `segments.count` stops growing monotonically or drops on an iteration, that can reflect **background merging**—not evidence that refresh stopped working.
5. If `_count` hits 201 while segment count is only 2–3, there is no contradiction: **one segment holds many documents**.

With a small 200-document dataset, Lucene may not need much merging; `merges.total` may remain 0. Do not inflate data unboundedly just to “force” a merge. Inspecting `_segments` and the upcoming force-merge step is sufficient to verify the concepts.

## 7. Experiment C — Deleting Documents and Observing Unreclaimed Data

Lucene normally does not mutate an already-written segment in place. When a document is deleted or superseded, the old version is marked non-live via the engine's mechanisms; physical disk space may only be reclaimed when segments merge.

### Step C1. Delete the `kind=obsolete` Group

In Experiment B, batches 6–8 tagged `kind=obsolete`: **75 documents** in total. Use the Delete By Query API with an exact filter:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_delete_by_query?refresh=true&wait_for_completion=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "term": {
        "kind": "obsolete"
      }
    }
  }'
~~~

Inspect `deleted`, `failures`, `version_conflicts`, and shard/response details. If errors or conflicts appear, investigate before proceeding; do not assume complete deletion from HTTP 200 alone.

### Step C2. Measure Before/After

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_stats/refresh,merge,segments,docs?filter_path=indices.*.primaries.refresh,indices.*.primaries.merges,indices.*.primaries.segments,indices.*.primaries.docs" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_cat/segments?v=true&h=index,shard,segment,docs.count,docs.deleted,size,searchable" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

If 201 documents were written and 75 were deleted, `_count` drops to **126**. The `docs.deleted` column can rise because Lucene keeps deletion markers until an eligible merge; however, it **does not have to equal 75** and may even be 0 if background merging already reclaimed them. Some versions use soft deletes and internal metadata, making counts differ from business document counts.

**Key takeaway:** the drop in **searchable** document count can happen **before** disk space is reclaimed. Never use instantaneous directory/index size to conclude whether deletions succeeded or failed.

## 8. Experiment D — Force Merge Once Writes Stop

Elasticsearch merges segments automatically per Lucene's policy; normally applications **do not** call the Force Merge API. To illustrate segment changes clearly, we trigger a force merge **strictly on the write-stopped lab index**.

### Step D1. Block New Writes

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_settings" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "index": {
      "blocks.write": true
    }
  }'
~~~

The write block applies only to the **lab index**. Verify no other pipeline or user is writing to the index. Setting a write block prevents accidental writes while demonstrating force merge; it does not lock the entire cluster.

### Step D2. Merge Down to at Most One Segment per Shard

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_forcemerge?max_num_segments=1&wait_for_completion=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

With a single primary shard and zero replicas, the target is consolidating that shard's segments into **at most one segment** upon completion. `wait_for_completion=true` returns once the job finishes; on large indices, this can consume heavy I/O and time.

**Operational warning:** force merge only indices that have stopped receiving writes; on large indices, the operation can require **very large temporary disk space** (for force merging down to 1 segment, up to roughly three times the shard size), create huge segments, and hinder subsequent merging. Never run a cluster-wide wildcard force merge as routine “cleanup”. If your service does not support this API, **skip step D** and rely on automatic background merge metrics.

### Step D3. Re-measure

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_stats/refresh,merge,segments,docs?filter_path=indices.*.primaries.refresh,indices.*.primaries.merges,indices.*.primaries.segments,indices.*.primaries.docs" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_cat/segments?v=true&h=index,shard,segment,docs.count,docs.deleted,size,committed,searchable" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

**Qualitative** expectations:

- `segments.count` decreases if there were multiple segments beforehand; after force merge it may be 1.
- `merges.total` increases **if a merge actually occurred**; if the index already had one clean segment, no new merge operation is guaranteed.
- `docs.deleted` usually drops as merging reclaims data marked deleted.
- `_count` remains **126** assuming no errors or new writes. Merging neither “recovers” nor “deletes” business documents.
- Index size can vary non-monotonically during and right after merging while old and new files coexist briefly.

**Do not treat force-merge results as representative of background merge speed in production.** Manual force merge changes operating conditions and can leave very few segments, whereas production must sustain continuous writes.

## 9. Experiment E — Comparing Refresh Policies

Experiments A–D demonstrated visibility and segment changes. To evaluate **performance impact**, compare identical workloads under two modes. Never measure just one request and extrapolate real throughput.

### 9.1. Scenarios to Compare

| Scenario | Execution | Expected Impact |
|---|---|---|
| A: Continuous refresh | Many small batches; call `_refresh` or `refresh=true` per batch | Documents become searchable sooner, but creates heavy refresh work and small segments |
| B: Batched refresh | Ingest same total documents via Bulk API with `refresh=false` and `refresh_interval=-1`; refresh only after finishing all batches | Usually better ingest performance, fewer refreshes; documents remain unsearchable until refresh |
| C: Realistic periodic refresh | Suitable `refresh_interval` (e.g., `1s` in Stack or `5s` in Serverless); default Bulk without forcing refresh | Balances freshness and resource cost for write/search rates |

**Fair benchmark design:** create two fresh lab indices with identical mappings and shard counts; ingest the exact same dataset with matching batch count, document size, concurrency, and client host. Run A on one index and B on the other. Repeat enough times and swap order, since caches, JIT, and background work can make the first run slower.

### 9.2. Which Metrics Should You Collect?

| Metric | Unit | Meaning |
|---|---|---|
| Indexing throughput | documents/sec | How many documents are written per second |
| Write latency | p50, p95, p99 ms | Application-side latency, including refresh wait if enabled |
| Visibility latency | ms from write until document appears in search | Measures data freshness via Query DSL |
| `refresh.total` delta | count | Refresh intensity |
| `segments.count` | segments at checkpoint | Lucene fragmentation at measurement time |
| `merges.total` delta | count | Completed merge operations |
| `merges.total_time_in_millis` delta | ms | Cumulative time spent merging during measurement window |
| CPU/I/O/disk | %, bytes/sec, bytes | Actual resource cost |
| Search p95/p99 | ms | Effect of segment count and resource contention on queries |

Template results table to **fill in after running**, not pre-populated measurements:

| Scenario | Docs/sec | Visibility p95 | `Δrefresh.total` | Final Segments | `Δmerges.total` | Search p95 |
|---|---:|---:|---:|---:|---:|---:|
| A: refresh after each batch | … | … | … | … | … | … |
| B: single refresh after all batches | … | … | … | … | … | … |
| C: periodic refresh | … | … | … | … | … | … |

**Claim to verify:** overly frequent refreshes can increase small-segment counts, search costs, and merge work. Still, results also depend on batch size, data volume, analyzers, mappings, JVM/heap, storage, concurrent load, caching, and merge policy. No single `refresh_interval` is optimal for every workload.

### 9.3. Pitfalls of `refresh=wait_for`

Index/Update/Delete/Bulk APIs support the `refresh` parameter:

- **`refresh=false`**: default; requests no dedicated refresh action for the call.
- **`refresh=true`**: requests an immediate refresh of affected shards after the operation; typically resource-intensive if used per document.
- **`refresh=wait_for`**: waits until a refresh makes the changes visible; normally **does not force an immediate refresh**, so it may raise latency while saving work compared to `true` when periodic refresh is active.

If `index.refresh_interval=-1` and no other requests trigger refreshes, **`refresh=wait_for` can wait a very long time or indefinitely**. This is a common lab configuration mistake. When optimizing bulk writes, use Bulk and pick an intentional refresh strategy.

## 10. Why Are Flush and Translog Not Prerequisites for Search Visibility?

Lucene/Elasticsearch distinguish two concepts that are easily conflated:

1. **Refresh** reopens searchers so changes become searchable in near real-time.
2. **Flush** relates to Lucene commits and translog management; data in uncommitted segments can still be protected by the translog according to the configured durability mode.

Inspecting `_segments`:

~~~json
{
  "num_committed_segments": 1,
  "num_search_segments": 2,
  "segments": {
    "_0": {
      "committed": true,
      "search": true,
      "num_docs": 50,
      "deleted_docs": 0
    },
    "_1": {
      "committed": false,
      "search": true,
      "num_docs": 25,
      "deleted_docs": 0
    }
  }
}
~~~

The JSON above **illustrates structure**, not a full verbatim output copy. It shows that a segment can be **searchable** while **not yet committed**. Hence:

- Do not force **flush** after every write to “make data appear in search”.
- Do not infer data is “not durable” solely from `committed=false`; translog/durability mechanisms exist.
- Do not infer how many translog operations exist from `segments.count`.
- To evaluate data-loss risk, examine durability/replica settings, infrastructure, response handling, and backup strategy—not a single refresh.

In production environments, shard recovery, snapshots, and replication are distinct operational topics; running `_refresh`, `_flush`, or `_forcemerge` **does not replace snapshots/backups**.

## 11. Connections to Mappings, Query DSL, Aggregations, and Vector Search

### 11.1. Mappings and Analyzers Affect Refresh/Merge Costs

When documents contain `text` fields, Lucene stores terms, posting lists, and related structures for full-text queries. Mappings can also create doc values, stored fields, or structures for specialized indices/vectors. Consequently, write cost, segment size, and merge time depend on the **actual schema**, not just document count.

For example, two indices with 100,000 documents each can have vastly different sizes and merge times if one holds only `keyword` and integers while the other holds long text, nested objects, multiple analyzers, or vectors.

### 11.2. Query DSL and Aggregations See the Post-Refresh Snapshot

After PUTting a document with `message="bluetooth headphones"`, the query:

~~~http
POST /lab_refresh_merge_009/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "message": "bluetooth"
    }
  }
}
~~~

requires the document to have become **searchable**. Likewise, a **terms aggregation** or `_count` need not reflect the latest write before a refresh. This is an aspect of **read-after-write via search**, not evidence of a broken analyzer or relevance bug.

### 11.3. Vector Search Also Depends on Lucene Visibility

For vector fields, vector data and kNN index structures have distinct write/merge costs. Do not use segment/merge figures from a simple text lab to estimate vector index costs. When moving to vector search, re-measure with the exact **embedding dimensionality, indexing method, vector count, filter selectivity, and query concurrency**.

## 12. Operational Tuning: Choosing Refresh Interval by SLA

| Application Need | Starting Point to Evaluate | What Must Be Measured |
|---|---|---|
| Interactive search after product updates | Default periodic refresh and consider `wait_for` on flows strictly needing immediate read | Price/inventory visibility lag, search/index p95 |
| Continuous log ingestion, a few seconds of lag acceptable | Larger refresh interval when appropriate | Throughput, search p95, segment count, heap/I/O |
| Initial load of millions of documents | Temporarily set `refresh_interval=-1`, Bulk in batches, then restore setting | Total load time, disk, merge cost, post-load queryability |
| Hourly/daily analytics | Focus on throughput and lifecycle | Batch duration, recovery speed, resources |
| Read-only index after rollover | Let background merge finish or consider force merge if supported and beneficial | Temp disk, segment count, merge cost, search performance |
| Elasticsearch Serverless | Respect minimum refresh interval and allowed APIs | Usage/cost, data freshness, service limits |

Per Elastic documentation, `index.refresh_interval` defaults in **Elastic Stack** typically to **`1s`** (with search-idle shard optimization when not explicitly set), whereas **Elastic Cloud Serverless** typically defaults to **`5s`** and positive intervals below 5 seconds are unsupported. Both models can support `-1` to disable scheduled refreshes, though other refresh triggers still exist. Check the exact version and deployment type you run.

If you temporarily change refresh interval for bulk loading, **restore the setting afterward**. For example, on a lab index still accepting writes without a write block:

~~~http
PUT /your-index/_settings
Content-Type: application/json

{
  "index": {
    "refresh_interval": "1s"
  }
}
~~~

Replace `"1s"` with a value appropriate for your deployment and business requirements. In Elasticsearch Serverless, respect the 5-second minimum. Do not blindly reset to 1 second across every environment.

## 13. Common Troubleshooting Issues During Experiments

| Symptom | Possible Explanation | How to Check / Resolve |
|---|---|---|
| PUT succeeds, GET sees doc, search misses it | Not yet refreshed | Compare real-time GET, `_count`; call `_refresh` on lab index |
| `refresh_interval=-1` yet search still sees data | Another trigger caused a refresh | Check refresh stats, `refresh=true` requests, system activity |
| `refresh=wait_for` hangs | No active/periodic refresh | Check interval; in lab call `_refresh` from another request |
| Segment count does not grow after each refresh | Segment may not be created or already merged | Check `_segments`, `merges.total`, and timing |
| Segment count drops without calling force merge | Lucene background merge | Inspect merge counters and I/O metrics |
| `docs.deleted` does not equal deleted doc count | Soft deletes, automatic merges, updates, and internal Lucene counts | Use `_count` for searchable doc count; check `_segments` |
| Disk does not drop immediately after delete | Old segments still hold data, merge has not reclaimed or is writing new segments | Measure after system stabilizes; never force-merge production |
| `_forcemerge` rejected | Missing privileges, unsupported service, or unsuitable index state | Check permissions, deployment type, and index state |
| Bulk API returns 200 yet documents are missing | Individual item errors in Bulk response | Inspect `errors` and `items[*].status/error` |
| `merges.total` drops unexpectedly | Shard relocated/stats reset or measurement scope changed | Check allocation, primary/total scope, timing, and node |
| Every benchmark run gives different numbers | Caches, background merges, disk, network, varying load | Repeat runs, fix workload, report percentiles and environment |

## 14. Lab Cleanup and Safety Check

At this point the index still has `index.blocks.write=true` from the force-merge step. You do not need to remove the write block if deleting **only the lab index**; however, verify the index name before deleting.

~~~bash
# Confirm lab index name before running delete
printf 'Lab index: %s\n' "$INDEX"

# Only delete the index created by this lab when no longer needed
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

`DELETE /{index}` removes the entire index and all documents inside it, so never run it on business indices. If you want to keep lab results for further study, skip cleanup and note that the index remains write-blocked.

## 15. Self-Check Questions

1. Why can GET by `_id` return the newest version while `_search` does not yet see it?
2. How do `refresh`, `flush`, and `merge` differ in purpose and observable metrics?
3. Why does `refresh_interval=-1` make experiments easier to control yet **does not strictly guarantee** search will never see new data?
4. When `refresh_interval=-1`, why can `refresh=wait_for` wait indefinitely?
5. After 8 batches with 8 refreshes, why does the segment count not necessarily equal 8?
6. What is `docs.deleted`? Why can it differ from the number of documents just deleted by `_delete_by_query`?
7. With 126 live documents remaining after deletion, is force merge allowed to change `_count`?
8. Why should you not routinely force merge every production index actively receiving writes?
9. Outline a fair benchmark comparing a write stream using `refresh=true` against a Bulk stream using `refresh=false`.
10. Which refresh strategy would you choose for an e-commerce app needing fast product search while ingesting thousands of price updates per second?

## 16. Official References

- [Elasticsearch — Refresh API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-refresh): function, synchronicity, and cost of refresh.
- [Elasticsearch — Refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter): comparing `false`, `true`, `wait_for`, and segment impact.
- [Elasticsearch — General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules): `index.refresh_interval` and limits across deployment types.
- [Elasticsearch — Index statistics](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-stats): docs, refresh, merge, segments metrics, and primaries/total scopes.
- [Elasticsearch — Index segments](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-segments): inspect individual Lucene segments, `committed`, and `search`.
- [Elasticsearch — CAT segments](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-segments): inspect segments in the terminal.
- [Elasticsearch — Force merge API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-forcemerge): impact and limits when merging write-stopped indices.
- [Elasticsearch — Tune for indexing speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed): applying refresh interval and Bulk in ingestion workloads.

**Remember:** **refresh** determines when changes become searchable; **merge** consolidates Lucene segments and can reclaim deleted data; **flush** handles commits/translog and differs from both. Verify with `_count`, `_segments`, and `_stats` deltas, and measure throughput/latency on representative workloads before tuning production systems.
