# Immutable Segments and Document Lifecycle Inside Lucene

**Chapter:** Lucene and Storage  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Learning Context:** Elasticsearch indexes and searches documents using Apache Lucene structures. Understanding the segment lifecycle helps explain the behavior of mappings, analyzers, Query DSL, relevance scoring, aggregations, and vector search, while supporting query optimization, shard planning, storage management, monitoring, and integration with Java/Spring Data Elasticsearch applications.

## 1. Lesson Objectives

An application sends `PUT /articles/_doc/42` successfully, yet an immediate search does not find the document. A few minutes later, the document is updated multiple times and Elasticsearch reports a large `docs.deleted` count even though users never deleted any records. After running for a while, the segment count drops, disk usage changes, and query latency shifts.

All of these phenomena share one architectural root cause: **Lucene organizes indexed data into nearly immutable segments**, while Elasticsearch coordinates writes, search visibility, updates/deletes, and segment merges.

After this lesson, learners will be able to:

1. Explain the relationship between an Elasticsearch index, shard, Lucene index, and segment.
2. Describe the basic contents of a segment and why new writes do not directly mutate old inverted indices.
3. Distinguish between write acknowledgment, reading a document by ID, and document visibility in `_search`.
4. Explain logical updates/deletes, marking documents invalid, soft deletes, and space reclamation during merges.
5. Distinguish `refresh`, `flush`, and `merge`, along with their effects on search, durability, and resources.
6. Observe the segment lifecycle via REST APIs without assuming a fixed segment count.
7. Connect segment architecture to indexing latency, search, BM25, snapshots, shard configuration, and operational decisions.

## 2. What Is a Segment and What Does “Immutable” Mean?

Conceptually, each **Lucene segment** is a set of index structures created from a group of documents at a point in time. Each segment contains a term dictionary, posting lists, data for reading/sorting/aggregations, and other structures depending on the indexed fields.

Once a segment is created, Lucene **does not continuously rewrite old segments' posting lists to insert new tokens into place**. Instead, new data is indexed into buffers and new segments. Segments can later be **merged** into larger segments.

Here, “immutable” must be understood accurately:

- **Most index structures of a segment are written in a write-once style**: postings, the term dictionary, and many underlying structures are not rewritten in place whenever a new document arrives.
- **Document liveness status can change**: Lucene tracks deleted or superseded documents via metadata/bitsets such as `live docs`; certain auxiliary data like `doc values` updates have their own mechanisms. Therefore, you should not assume “every byte related to a segment can never change”.
- **New segments replace old segment sets after a merge**: Lucene writes new segment files and publishes the active segment set; old files can only be reclaimed once no open reader, snapshot, or reference-holding mechanism still needs them.
- **A searcher sees a point-in-time set of segments**: an earlier open reader can continue seeing an older state while a new reader after a refresh sees updated data.

### The Hierarchy to Remember

~~~mermaid
flowchart TD
    C["Elasticsearch cluster"] --> I["Elasticsearch index: articles"]
    I --> P["Primary shard 0"]
    I --> P2["Primary shard 1"]
    P --> L["Shard's Lucene index"]
    L --> S1["Segment A"]
    L --> S2["Segment B"]
    L --> S3["Segment C"]
    P2 --> L2["Another Lucene index"]
    L2 --> S4["Segment D"]
    L2 --> S5["Segment E"]
~~~

An Elasticsearch index can have multiple primary shards; each shard operates on a Lucene index and its set of segments. Replica shards hold copies of data for availability and queries; actual file/segment layouts may differ depending on replication mechanisms and versions. **Do not equate “one Elasticsearch index = one Lucene segment”.**

| Unit | Role | Can There Be More Than One? |
|---|---|---|
| Elasticsearch index | Namespace and configuration/mapping for a collection of documents | A cluster has many indices |
| Primary shard | Data partition of an index; participates in writes and searches | An index can have multiple primaries |
| Lucene index in a shard | Manages readers, writers, and the segment set | Each shard copy usually has one Lucene index |
| Segment | Set of relatively immutable index files/structures | A Lucene index usually contains multiple segments |
| Lucene document | Internal indexing unit; one Elasticsearch document can generate multiple Lucene documents with `nested` types | A segment contains many documents |

## 3. What Is Inside a Segment?

A JSON document is not stored and searched as a single raw JSON string. The mapping determines which fields are indexed and which structures to use; analyzers process full-text fields before writing into Lucene.

Suppose an application sends:

~~~json
{
  "title": "Tối ưu tìm kiếm Elasticsearch",
  "category": "search",
  "published_at": "2026-10-10T08:00:00Z",
  "views": 120
}
~~~

With `title` as `text`, `category` as `keyword`, `published_at` as `date`, and `views` as numeric, the structures typically involved include:

| Lucene Structure | Purpose | Usage Example in Elasticsearch |
|---|---|---|
| Term dictionary | List of indexed terms for a field | Term lookup, word lookup in analyzed text |
| Posting lists | Relates terms to documents; may include frequencies and positions | `match`, `multi_match`, phrase queries, BM25 |
| Norms | Scoring metadata, such as encoded field length | BM25 and certain similarity models |
| Doc values | Column-oriented representation of fields, suited for per-document access | Sorting, aggregations, scripts; usually enabled by default for `keyword`, numbers, dates |
| Stored fields | Field data stored for retrieval, not necessarily used for search | Data used to reconstruct/read `_source` or explicitly stored fields |
| Points / BKD tree | Indexes suitable numeric, date, and coordinate data | `range`, geo/numeric queries |
| Vector structures | Storage/approximate search over vectors depending on configuration and version | kNN, semantic search |
| Live-docs/deletion metadata | Tracks which documents are still visible as current | Excluding deleted/superseded documents |

Not every field has every structure. For example, `text` usually builds postings; `keyword` typically combines indexing suitable for exact queries with `doc_values` for aggregations/sorting. Certain mapping configurations can disable `index` or `doc_values`, changing which operations are supported.

### Inverted Index Example

Suppose an analyzer turns two titles into the following tokens:

- Document A: `["toi", "uu", "tim", "kiem"]`
- Document B: `["tim", "kiem", "elasticsearch"]`

Part of the inverted index can be pictured as:

| Term | Illustrative Posting List |
|---|---|
| `toi` | A |
| `uu` | A |
| `tim` | A, B |
| `kiem` | A, B |
| `elasticsearch` | B |

In practice, Lucene manages internal numeric IDs and may also store frequencies, positions, and offsets. The list above only illustrates the concept. For Vietnamese text, **tokenization must be verified using `_analyze`**; do not assume the default analyzer produces the exact tokens shown here.

### Lucene Doc ID Differs from Elasticsearch `_id`

Lucene uses an **internal doc ID scoped to each segment/reader** to reference data. These doc IDs can change after a merge or when opening a new reader; they are not stable business keys. Elasticsearch provides `_id` for application API calls and metadata fields for coordinating updates.

Therefore, when syncing data from MySQL/PostgreSQL using Java or Spring Data Elasticsearch, use a **stable business ID** as `_id` or the appropriate mapping key; do not store Lucene's internal doc ID as a long-term reference.

## 4. Lifecycle of a New Document: From HTTP Request to Search

To understand near real-time behavior, separate **write acknowledgment**, **data durability**, and **search visibility**.

~~~mermaid
flowchart TD
    A["Index API / Bulk API"] --> B["Mapping and analyzer"]
    B --> C["IndexWriter / in-memory indexing buffer"]
    A --> T["Translog: for operation recovery"]
    C --> D["Create new segment when needed"]
    D --> R["Refresh: open new searcher/reader"]
    R --> Q["Query DSL sees new document"]
    D --> K["Lucene commit / Elasticsearch flush"]
    K --> F["Committed segment set and managed translog"]
    D --> M["Background merge"]
    M --> N["Larger segments, fewer segments"]
    N --> R
~~~

This is a conceptual diagram. Actual execution order depends on the shard engine, version, threads, and runtime timing. In particular, a refresh can allow readers to see data from buffers or new segments **without requiring a durable Lucene commit at the exact same time**.

### Step 1 — Elasticsearch Receives the Write Operation

Example:

~~~http
PUT /articles/_doc/article-42
{
  "title": "Giải thích immutable segment",
  "category": "search",
  "status": "published"
}
~~~

Elasticsearch routes the operation to the primary shard based on `_id` and routing, validates the mapping and payload, and performs indexing. Under typical operational settings, the translog records the operation for crash recovery and maintains durability according to `index.translog.durability`. Replicas also participate in the write path according to the replication mechanism.

**Do not equate** the API returning `result: "created"` with the document being immediately visible in `_search` queries.

### Step 2 — Lucene Builds Search Structures

For full-text fields, the analyzer converts strings into tokens; Lucene builds postings, norms, and corresponding structures in memory buffers. When conditions are met, the buffered data is written into one or more new segments. Existing segments do not have to be reopened to insert individual new postings directly.

Before a refresh occurs, newly written data may remain invisible to the searcher currently serving queries.

### Step 3 — Refresh Allows Searchers to See New Data

**Refresh** opens/updates a searcher based on the latest index state. Once refresh completes, changes effective at the time of refresh become **searchable** for subsequent queries.

~~~http
POST /articles/_refresh
~~~

Refresh serves **search visibility**; it is not a backup mechanism and does not guarantee that all changes are part of a durable Lucene commit. It incurs the cost of creating readers and related resources, so forcing refresh continuously can create many small segments and increase merge overhead.

**Reading by ID vs. searching:** `GET /articles/_doc/article-42` supports near-instant reads by default via Elasticsearch's real-time GET mechanism, whereas `_search` requires a refresh to see new changes. Use each API for its intended purpose.

### Step 4 — Searchers Operate on a Snapshot of Segments

A Query DSL search executes against the current searchers/readers on the shards. A reader serving an in-flight request can hold references to an older set of segments while a refresh opens a new reader. Therefore, **two queries run moments apart may observe two different segment generations**.

This also explains why you should not infer search state solely from the timestamp when an HTTP write returned. When a “write-then-search-immediately” sequence is needed, consider `refresh=wait_for` or reading by ID, depending on requirements and load.

## 5. Updates Inside Lucene: Logical Deletion Then Adding a New Version

An Elasticsearch update does not simply patch a few bytes of postings inside an old segment.

Example:

~~~http
PUT /articles/_doc/article-42
{
  "title": "Giải thích segment bất biến và merge",
  "category": "search",
  "status": "published"
}
~~~

At the indexing layer, the old version is typically **marked as no longer live**, while the new version is added as a new Lucene document. After a refresh, new searchers see only the current version; before refresh, older searchers may continue seeing the previous version.

~~~mermaid
flowchart LR
    A["Segment A: live doc V1"] --> U["Update same Elasticsearch _id"]
    U --> D["V1 excluded from current results"]
    U --> B["Buffer / Segment B: new doc V2"]
    B --> R["Refresh"]
    D --> R
    R --> S["New searcher sees V2"]
    D --> M["Later merge"]
    B --> M
    M --> N["New segment keeps only required documents"]
~~~

With the `_update` API, Elasticsearch can read the current content, apply a script/partial document, and reindex the document according to the operation's semantics. No-op handling, low-level doc values updates, or engine optimizations can differ by version and field type; **do not assume an Elasticsearch JSON update always performs an in-place modification inside a segment**.

### Avoiding Lost Updates from Concurrent Writes

Two writers updating `article-42` concurrently can overwrite each other's changes without coordination. Elasticsearch provides optimistic concurrency control based on `_seq_no` and `_primary_term`, or appropriate version conditions. For example, after reading the required metadata values:

~~~http
PUT /articles/_doc/article-42?if_seq_no=8&if_primary_term=1
{
  "title": "Segment và kiểm soát cập nhật đồng thời",
  "category": "search",
  "status": "published"
}
~~~

The numbers `8` and `1` are **illustrative placeholder values**; you must obtain them from an actual response before sending a conditional request. If the document has changed, the server can return a conflict error rather than silently accepting an overwrite.

### Why Do Updates Increase the “Deleted” Document Count?

An Elasticsearch document updated 20 times can leave multiple Lucene versions across segments before merges clean up superseded versions. Thus `docs.deleted` is a Lucene index metric and **does not equal the number of `DELETE` operations issued by users**.

The divergence is even larger with `nested` types, because one JSON document can generate multiple internal Lucene documents. Do not compare `docs.count` in Lucene statistics directly with business record counts without understanding the mapping.

## 6. Deletes: Disappearing from Search Does Not Mean Disk Space Is Reclaimed

~~~http
DELETE /articles/_doc/article-42
~~~

When deleting, Elasticsearch records the deletion state through the engine's mechanisms and associated Lucene operations. After a refresh, the deleted document version will no longer be returned by new searchers. However:

- Data belonging to the deleted document may still remain in old segments.
- Disk usage does not necessarily drop immediately after HTTP `DELETE` or `_refresh`.
- An open reader may retain references to old segment files until its work finishes.
- **Merging** is usually the opportunity to build new segments containing only documents that still need to be kept, gradually reclaiming space from removed documents.

### Hard Delete, Live Docs, Soft Delete, and Retention

Distinguish these conceptual layers:

| Concept | Meaning |
|---|---|
| Logical deletion | The document no longer appears as a current document to new searchers |
| Live docs | State in Lucene indicating which documents are still considered live within an index set/reader |
| Soft deletes | A Lucene/Elasticsearch mechanism that can retain historical versions in a non-normally visible form to support recovery, replication, and policy-based retention |
| Physical reclamation | Old files are freed after a merge and after any remaining references needing them have closed |
| Translog/operation history | Operation log supporting recovery, replication, or history tracking; not a searchable copy of all segments |

Modern Elasticsearch uses operation history tracking, retention leases, and soft deletes in many contexts. Details of keeping/purging history vary by version, settings, and replication state. Do not conclude that “a single force merge guarantees wiping every trace of a deleted document”, because retention, snapshots, replicas, and backups behave differently.

If data must be erased for security or compliance reasons, you must examine the **entire data lifecycle**: primary indices, replicas, snapshots, logs, business copies, retention policies, and backup expiration windows.

## 7. Merge: Combining Many Small Segments into Fewer Large Ones

Under continuous writes, the number of segments grows. Searches must perform work across relevant segments, while many small segments increase metadata, file handles, and coordination overhead.

**Segment merge** generally follows this idea:

1. Select a group of segments according to the merge policy.
2. Read the data still retained under current rules.
3. Write a new merged segment from the old group's data.
4. Publish the new segment in the active index view.
5. Once nothing still needs the old segments, release the appropriate old files.

~~~mermaid
flowchart LR
    subgraph BEFORE["Before merge"]
      A["Segment A: 4 docs, 1 deleted"]
      B["Segment B: 3 docs"]
      C["Segment C: 5 docs, 2 deleted"]
    end
    A --> M["Merge policy / scheduler"]
    B --> M
    C --> M
    M --> D["Segment D: 9 retained docs"]
~~~

Illustrative figures: 4 + 3 + 5 = 12 initial Lucene documents; 3 of them are logically deleted, so only 9 documents may remain if no additional retention keeps history. Real systems have several reasons not to discard every historical version immediately.

### What Does Merging Improve?

- It can reduce the number of segments a searcher has to manage.
- It can remove documents no longer needed in the merged segments, reclaiming disk space.
- It can improve data layout for sequential reads and reduce the overhead of managing many small files.
- It can also update index statistics related to deleted documents, slightly affecting scores for certain queries.

### What Resources Does Merging Consume?

Merging is a **read-and-rewrite** operation. It consumes I/O, CPU, memory, and temporary disk space, and can contend for resources with indexing and search. While old and new segments coexist, disk usage can **increase before it decreases**.

Elasticsearch/Lucene includes merge policies and background task throttling. You should not pursue “as few segments as possible” at all costs; the right count depends on shard size, write rate, search workload, and storage capacity.

### Force Merge Is Not Routine Maintenance for Actively Written Indices

Elasticsearch provides a force merge API:

~~~http
POST /articles_archive/_forcemerge?max_num_segments=1
~~~

**This is only a syntax example; do not run it on indices actively receiving writes as a default routine.** Force merge can create huge segments, consume heavy I/O and temporary disk space, and interfere with normal merging if the index continues receiving heavy writes. The command is better suited for indices that have **transitioned to a read-only / no-more-writes state** (such as certain stages in historical data lifecycles), after verifying actual need and planning disk capacity.

Do not force merge merely to treat the symptom of high `docs.deleted` while an index is continuously updated; first analyze retention, update rate, and background merge status.

## 8. Refresh, Flush, and Merge Do Not Replace One Another

These are three Lucene-related operations addressing **three different goals**.

| Mechanism | Primary Goal | What Usually Happens | What **Not** to Infer |
|---|---|---|---|
| **Refresh** | Make new changes searchable | Opens new searcher/reader; creates or publishes new index data as needed | Not a backup or durable Lucene commit |
| **Flush** | Establish a durable commit point and manage translog | Elasticsearch performs a Lucene commit and creates/rotates the translog generation per engine mechanics | Not a way to force purging all deleted documents |
| **Merge** | Consolidate segments and clean up records no longer needed | Writes merged segment, replaces old segments when possible | Does not guarantee new data is immediately searchable in place of refresh |

### Refresh

~~~http
POST /articles/_refresh
~~~

Usually runs automatically according to the index refresh policy; automatic behavior can be affected by settings and search activity. Calling it manually after every write can reduce throughput due to many small segments and refresh overhead.

When write-then-search is needed, `refresh=wait_for` is generally a more balanced option than `refresh=true`, **provided the index actually has a running refresh mechanism**. `wait_for` waits for a suitable refresh until the data becomes visible; it does not necessarily trigger an immediate refresh itself. If periodic refresh is disabled, waiting requests can stall until another actor triggers a refresh.

~~~http
PUT /articles/_doc/article-43?refresh=wait_for
{
  "title": "Refresh và segment",
  "category": "search"
}
~~~

### Flush

~~~http
POST /articles/_flush
~~~

Elasticsearch flushes proactively when needed; operators typically **do not need to call flush after requests**. The translog and durability policy participate in ensuring recoverability between commits. A write acknowledgment, a refresh, a flush, and a snapshot carry four distinct semantics.

### Merge

Merging is primarily background work driven by policy. It is **not** an operation that reindexes from source data, nor does it automatically guarantee every query runs faster. If there are too many segments, diagnose why: write rate, overly frequent refreshes, overly small shards, resource pressure, configuration, and merge health.

## 9. A Timeline from Create to Update to Delete

Imagine an index has been created and does not yet contain document ID `article-42`:

| Time | Action | Realtime GET by ID | Latest Open Searcher | Observable Segment State |
|---|---|---|---|---|
| T0 | Nothing written | Not found | Not found | Segments may be empty |
| T1 | Index V1 succeeds, **not refreshed** | Usually returns V1 | May still not see V1 | New data in buffer/segment not yet published to search |
| T2 | Refresh | Returns V1 | Sees V1 | New searcher sees updated segment set |
| T3 | Index V2 with same `_id`, **not refreshed** | Usually returns V2 | May still see V1 | V1 is no longer current per new write; old reader holds old snapshot |
| T4 | Refresh | Returns V2 | Sees V2, not V1 | V1 is excluded from current result set |
| T5 | Delete V2, **not refreshed** | Returns not found | May still see V2 | Deletion not yet visible to old reader |
| T6 | Refresh | Returns not found | Document not found | Old versions may still occupy disk space |
| T7 | Background merge when eligible | Not found | Not found | New segment may omit deleted versions and free old files |

**Caveat on determinism:** Actual segment counts, file write timings, and merge timings are non-deterministic. Cells saying “may” reflect scenarios where no automatic refresh has intervened. Production systems have automatic refreshes, so results between two commands can differ from the table if executed slowly.

### Search Operates on a Time-Bounded Snapshot

An open searcher gives each read operation a consistent index state within its reader's scope, but if an application paginates across multiple regular requests without managing context, result sets can shift because refreshes occur in between.

For deep pagination requiring a stable snapshot within a search session, **point in time (PIT)** combined with `search_after` is the technique to learn. PIT holds references to necessary index resources; keeping a PIT open too long can prevent old segments from being reclaimed and increase disk and file descriptor pressure.

This directly connects the immutable segment concept to real-world search behavior.

## 10. Lab: Observing the Segment Lifecycle with REST APIs

Run **only in a development environment**. Commands use Kibana Dev Tools syntax. The `lucene_segment_lab` index is dedicated to this practice lab; do not run delete commands on production/business indices.

### Step 1 — Create an Index with an Explicit Mapping

To clearly observe when search visibility changes, the lab **disables periodic refresh** and invokes refresh manually. Configuring one primary shard and zero replicas is strictly for a single-node lab.

~~~http
PUT /lucene_segment_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "-1"
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "published_at": { "type": "date" }
    }
  }
}
~~~

With `refresh_interval=-1`, do not use `refresh=wait_for` in the lab when no other process actively triggers refresh, because the request could wait indefinitely. Disabling refresh here is for observation, **not a recommended setting for real-time search systems**.

### Step 2 — Index V1 and Compare Realtime GET with Search

~~~http
PUT /lucene_segment_lab/_doc/doc-1
{
  "title": "Lucene tạo segment bất biến",
  "category": "storage",
  "published_at": "2026-11-01T00:00:00Z"
}

GET /lucene_segment_lab/_doc/doc-1

GET /lucene_segment_lab/_search
{
  "query": { "match_all": {} }
}
~~~

Observation: the write response succeeds; GET by ID can return the new document via real-time mode; the unrefreshed search is expected not to see the document yet. If another actor in the environment triggers a refresh, check settings and refresh timing before concluding.

Next:

~~~http
POST /lucene_segment_lab/_refresh

GET /lucene_segment_lab/_search
{
  "query": { "match": { "title": "Lucene" } }
}
~~~

At this point the query can find V1. `refresh` changed search visibility without requiring a manual `flush`.

### Step 3 — Observe Segments

~~~http
GET /lucene_segment_lab/_segments
GET /_cat/segments/lucene_segment_lab?v
GET /lucene_segment_lab/_stats/docs,segments,refresh,flush,merges
~~~

Inspect the fields available in your running version's response:

- Segment names and generations; number of Lucene documents inside, number of documents marked deleted.
- Segment size and commit/search status (if displayed by the API/version).
- `docs`, `segments`, `refresh`, `flush`, and `merges` statistics; some values may be aggregated per shard or node.

Do not expect exactly one segment after one index command: background optimizations, buffer flush timing, and previously open readers can change the count.

### Step 4 — Update the Same ID and Inspect Both Versions

~~~http
PUT /lucene_segment_lab/_doc/doc-1
{
  "title": "Lucene tạo segment mới sau cập nhật",
  "category": "storage",
  "published_at": "2026-11-02T00:00:00Z"
}

GET /lucene_segment_lab/_doc/doc-1

GET /lucene_segment_lab/_search
{
  "query": { "match_all": {} }
}

POST /lucene_segment_lab/_refresh

GET /lucene_segment_lab/_search
{
  "query": { "match_all": {} }
}
~~~

Before refresh, GET by ID typically reflects V2 while search may still see V1. After refresh, search sees V2. Check `_segments` and `_stats` again; you may see the old document marked deleted, though exact counts depend on merges and engine behavior.

### Step 5 — Delete, Refresh, and Observe Reclamation

~~~http
DELETE /lucene_segment_lab/_doc/doc-1
GET /lucene_segment_lab/_doc/doc-1

POST /lucene_segment_lab/_refresh

GET /lucene_segment_lab/_search
{
  "query": { "match_all": {} }
}

GET /lucene_segment_lab/_segments
GET /lucene_segment_lab/_stats/docs,segments,merges
~~~

After refresh, search is expected to return zero hits. Do not require segment size to drop to 0 or `docs.deleted` to immediately increase/decrease by a fixed amount, as merges can run in the background and history retention also depends on the version.

### Step 6 — Compare Refresh and Flush

~~~http
POST /lucene_segment_lab/_flush
GET /lucene_segment_lab/_stats/flush,segments
~~~

Inspect the flush and segment metrics. The flush command lets you observe commit points/translog management; it **does not create a new live document version**, nor does it replace merging for reclaiming deleted docs.

### Step 7 — Clean Up the Lab Index

~~~http
DELETE /lucene_segment_lab
~~~

Run this only when the lab index was created separately and holds no data you need to keep. If you want to test `force merge`, use another test index that has stopped receiving writes and has sufficient disk headroom, measuring before/after state; do not include force merge in the default lab steps.

## 11. How Do Segments Affect Performance?

### 11.1. Many Small Segments

When `refresh` runs too frequently or ingestion sends many small batches, the system can create many small segments. Search must maintain structures and access many segments; Lucene may perform extra work managing postings, metadata, and caches.

Effects worth monitoring:

- Cost of opening/holding searchers and file descriptors.
- Heap and memory associated with metadata, distinct from total segment size on disk.
- Search latency as segment count grows.
- I/O and CPU spent on continuous merging.

There is no single “ideal” segment threshold for every workload. A 10 GB search shard with rare updates behaves differently from a small shard receiving 100,000 updates/minute.

### 11.2. Frequent Updates and Deleted Docs

Systems that frequently update article status, inventory, logs, or documents generate more Lucene versions and increase merge demand. If `docs.deleted` grows rapidly:

1. Determine the update/delete rate per index and per shard.
2. Distinguish live `_count` from Lucene document counts and deleted docs.
3. Check merge activity and disk/CPU/I/O pressure.
4. Check whether PITs, scrolls, snapshots, or readers referencing old segments remain open unusually long.
5. Review refresh policies and ingest batching before making deep configuration changes.

A high deleted-doc ratio at a given moment is not automatically an incident; it can be a normal characteristic of an update-heavy workload.

### 11.3. Merges and Tail Latency

Background merges can compete for resources with running queries. If disk is nearly full or CPU/I/O is saturated, p95/p99 response times can spike even when Query DSL queries have not changed.

To optimize, measure simultaneously:

| Metric Group | Question to Answer |
|---|---|
| `indices.segments` and segment count per shard | Are segments growing abnormally? |
| `docs.count`, `docs.deleted` | Are there heavy logical updates/deletes or history retention? |
| `indices.merges.current`, time, size, throttling | Are merges busy or throttled? |
| `indices.refresh` | Is refresh too frequent relative to throughput? |
| Disk usage and disk watermarks | Is there enough space for new segments during merges? |
| Heap/GC, CPU, I/O, file descriptors | Which resource is actually the bottleneck? |
| Search p50/p95/p99, indexing rate, rejections | How are segments impacting user experience and write intake? |

Detailed metric names and structures vary by API/version and monitoring tool. The table uses metric groups to guide investigation rather than prescribing an invariant JSON schema.

### 11.4. Relationship with BM25 and Relevance

BM25 uses term and field-length statistics to compute relevance. As documents are added, deleted, and segments are merged, index statistics can change per Lucene mechanics; the `_score` of a hit can fluctuate even when that hit's content has not changed.

Do not interpret every `_score` fluctuation as a bug. Evaluate relevance using **rankings and representative query sets**, while knowing how shards, analyzers, queries, and data change. In distributed Elasticsearch, statistical differences between shards can also affect scoring; DFS calculation is a separate topic.

### 11.5. Relationship with Aggregations and Vector Search

Aggregations on `keyword`, numbers, or dates typically rely on column-oriented structures like `doc_values`; keyword searches use postings, while vector search uses vector-appropriate structures and neighbor-search algorithms. All are still affected by segment count, searcher opening, and merges, though **the degree and type of cost differ**.

For example, merging vector segments can be more compute-intensive than merging simple index structures, depending on storage technology/version. Therefore, when tuning hybrid search systems, measure search latency, indexing throughput, merge load, and disk usage separately.

## 12. Connecting Segments to Durability, Replicas, and Snapshots

### 12.1. Translog Serves Recovery; Segments Serve Search

An acknowledged write may not yet have a new Lucene commit. The translog lets Elasticsearch replay operations according to the durability policy; refresh makes data searchable; flush commits and manages the translog. These three mechanisms work together to provide durability and near real-time search.

In operations, understand RPO/RTO and durability under your exact configuration. Never use `_refresh` in place of snapshots or treat `_flush` as a backup.

### 12.2. Each Shard Has Its Own Lifecycle

Primaries and replicas can serve searches in the same index, but readers, refreshes, segments, and merges are coordinated per shard copy state and replication mechanism. Visibility timing, shard recovery, and resource usage can differ across copies.

Therefore, when investigating a slow node or a shard with many segments, inspect **per-shard statistics**, not just cluster-wide totals.

### 12.3. Snapshots Must Account for Segment References

Elasticsearch snapshots protect index data in a repository via the system's snapshot mechanism, leveraging relatively immutable segments for efficient storage in many scenarios. However, snapshots have their own process and consistency points, and restore capability must be verified. Do not assume a snapshot is just “copying the Lucene data directory while the node is running”.

Directly copying the data directory of a running node is not a safe recommended backup method. Use the snapshot API and restore workflow compatible with your Elasticsearch version, security configuration, and retention policy.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “An Elasticsearch index is one segment file” | An index has multiple shards; each shard has multiple segments |
| “Immutable means documents cannot be deleted” | Logical deletions are recorded; old postings do not need immediate rewriting |
| “Updates modify data directly inside old segments” | For Elasticsearch document updates, the old version is typically excluded and a new version is indexed |
| “If PUT succeeds, search sees it immediately” | Search sees changes after an appropriate refresh |
| “Refresh is the same as flush” | Refresh serves visibility; flush serves Lucene commit/translog |
| “Deleting frees disk space instantly” | Physical reclamation also depends on merges, references, and retention |
| “`docs.deleted` is the number of documents users intentionally deleted” | Updates and `nested` documents can also create deleted Lucene docs |
| “Force merge as much as possible” | Force merge is very resource-intensive and usually unsuitable for actively written indices |
| “Not seeing segment counts change means the API is broken” | Refresh/merge/flush processes run asynchronously and depend on version |
| “Lucene doc IDs can be used as business keys” | Internal doc IDs can change across readers/merges; use stable Elasticsearch `_id`s |
| “Snapshots can be replaced by copying the index directory” | Backup/restore requires APIs and procedures supported by Elasticsearch |

## 14. Self-Check Questions and Applied Exercises

1. Why does writing into new segments simplify Lucene's indexing work and support multiple concurrent readers?
2. A document `_id=42` is updated five times. Must there always be exactly five deleted documents in Lucene statistics? What conditions make the result differ?
3. After a `PUT` succeeds, why can a real-time `GET` and `_search` return different results?
4. How does refresh affect readers/searchers? Why can calling refresh after every document create merge pressure?
5. What does flush do with commits and the translog? Why does flush not replace refresh or snapshots?
6. Why can merging cause disk usage to rise temporarily before falling?
7. Why can a long-lived PIT delay reclamation of old segments?
8. When `docs.deleted` rises rapidly while `_count` stays stable, which metrics and business causes will you inspect?
9. Why should you not use Lucene doc IDs to sync documents from a relational database?
10. If a Spring Data Elasticsearch service must update an article and immediately search by keyword, how should refresh/read policies be designed?
11. An index has 20 small shards, each with many segments. Will increasing heap always fix the problem? Outline a measurement plan before tuning.
12. Why must keeping logically deleted versions and completely purging data from snapshots be evaluated separately?

### Case Study Exercise

A product search system has **1 million products**, with frequent price and inventory updates. After deploying a new sync feature, the operations team observes:

- `docs.deleted` grows rapidly while the product count does not increase.
- Segment count and merge time increase.
- Search p95 rises during hours with heavy product synchronization.
- Disk usage decreases slowly even after deleting some products.

Write a short report answering: (a) which Lucene mechanism can explain each phenomenon; (b) which metrics should be collected before concluding; (c) when to tune refresh/bulk/concurrency versus when to review the data model and update rate; (d) why continuous force merging should be avoided while products are still updating; (e) propose a before/after verification test for optimization.

**Completion Criteria:** Learners can accurately recount the lifecycle of a document from ingest to search, update, delete, and merge; inspect `_segments`/`_stats` APIs independently; distinguish refresh, flush, and merge; and explain at least one performance or recovery consequence grounded in segment architecture rather than HTTP request counts alone.
