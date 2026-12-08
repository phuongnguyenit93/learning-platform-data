# Indexing Buffer, Translog, and Write Recovery Mechanisms

## 1. The Problem: Are Write Success, Searchability, and Crash Survival the Same?

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we use Elasticsearch to index documents, perform full-text search with analyzers and Query DSL, compute relevance scores, run aggregations, perform vector search, and connect from Java or Spring Data Elasticsearch. All of those capabilities rely on how Elasticsearch turns a write request into Lucene data and recovers operations that have not yet reached a **Lucene commit** during a failure.

Suppose an application sends an order document and receives HTTP `201 Created`. Immediately afterward, a `_search` query does not yet see the order, whereas `GET /index/_doc/id` already sees it. If the node restarts, the data is still present. All three observations can be true simultaneously because Elasticsearch separates distinct concepts:

- **Write acknowledgment:** the write request has been processed successfully according to the current replication mechanism and durability settings.
- **Search visibility:** changes have been exposed to the search engine via `refresh`.
- **Durability:** data is durable enough to recover from failure scenarios covered by the system's guarantees; by default, this involves `fsync` of the translog.

**Objective:** after this lesson, learners can explain the roles of the **indexing buffer**, **transaction log (translog)**, **refresh**, **flush/Lucene commit**, and a shard's recovery path; read relevant metrics; and practice APIs within a dedicated lab index without touching data files directly.

## 2. From REST API to Lucene: Where Does a Write Go?

An Elasticsearch index consists of **primary shards** and, depending on configuration, **replica shards**. Each shard is an independent Lucene index. Upon receiving an `index` request, Elasticsearch routes the document to the appropriate primary shard; the primary processes the operation and coordinates replication to relevant replicas.

At each shard copy handling writes, there are two key components:

1. **Lucene indexing buffer:** holds newly created indexing structures in memory. From here, Elasticsearch/Lucene can write data out into **segments**.
2. **Translog:** records operation history needed to recover changes not yet protected by the most recent Lucene commit. `index`, `update`, and `delete` operations all affect this process.

```mermaid
flowchart TD
    A["Client: PUT /_doc/id"] --> B["Elasticsearch routes to primary shard"]
    B --> C["Process operation in Lucene"]
    C --> D["Indexing buffer<br/>(in-RAM indexing data)"]
    C --> E["Translog<br/>(operations for recovery)"]
    B --> R["Forward operation to replica shards<br/>(if present)"]
    E --> F["fsync/commit translog<br/>per durability"]
    R --> RF["Replica processes and acknowledges<br/>per replication mechanism"]
    F --> G["Success response<br/>when write conditions are met"]
    RF --> G
    D --> H["refresh: create/open segment<br/>for searcher"]
    H --> I["Search sees changes"]
    H --> J["flush: Lucene commit<br/>and new translog generation"]
    E -. "Replay if not yet committed" .-> K["Shard recovery on restart"]
    J --> K
```

The diagram emphasizes logical relationships and **does not represent strict sequential order**: writing to the translog, Lucene processing, and replication occur within an internal pipeline. `refresh` and `flush` are separate mechanisms from completing a write request.

Typical workflow:

1. Client sends a write request, e.g., `PUT /orders/_doc/42`.
2. Elasticsearch determines the document's primary shard. The primary processes the operation in Lucene, assigns necessary sequence metadata, and writes to the translog.
3. Assigned replicas participate in processing the operation. With the default setting `index.translog.durability=request`, Elasticsearch reports success only after the translog has been `fsync`ed and committed as required on the primary and assigned replicas per the write's requirements.
4. A `refresh` exposes recent changes to `_search` by creating/opening searchable segments.
5. A `flush` performs a Lucene commit and rolls over to a new translog generation. After a failure, valid operations not yet in a Lucene commit are recovered via the translog if records remain intact.

**Remember:** replicas improve shard availability and fault tolerance; the translog recovers operations not yet in a Lucene commit. They complement each other but do not replace backups.

## 3. Indexing Buffer: Memory Reserved for Indexing

Elasticsearch uses the **indexing buffer** to temporarily hold documents being indexed before writing them into segments. When the buffer fills up or a trigger such as `refresh` occurs, Lucene can write the index structures out to segment files. Segments are generally treated by Lucene as immutable once created; subsequent updates or deletes are represented through associated structures and new segments rather than editing individual bytes in old segments.

### 3.1. The Buffer Belongs to the Node and Is Shared Across Shards

Typical settings:

| Setting | Scope | Meaning |
| --- | --- | --- |
| `indices.memory.index_buffer_size` | Node, static | Portion of heap allocated to the node's indexing buffer, shared across shards; default is typically **10% of JVM heap**. |
| `indices.memory.min_index_buffer_size` | Node, static | Minimum threshold when the buffer is specified as a percentage; documented by Elastic as **48 MB** by default. |
| `indices.memory.max_index_buffer_size` | Node, static | Optional upper cap when using a percentage; no hard cap by default under this setting. |

These settings belong to **data node** configuration and typically require a node restart when changed; they are **not** per-index settings configured via `PUT /{index}/_settings`.

Illustrative example: a node with a 4 GiB JVM heap and a 10% buffer ratio has a total indexing buffer budget of around 410 MiB, shared among actively indexing shards. This is a **node-wide budget**, meaning each shard does not receive 410 MiB. Actual allocation depends on shard activity and Elasticsearch's resource management.

### 3.2. What Happens When the Buffer Fills Up?

- Lucene must free buffer space by writing indexing structures out into segments.
- Writing segments incurs CPU/I/O cost. Heavy write volume can be bottlenecked by CPU, disk speed, heap, number of active shards, or memory reserved for other tasks.
- A newly written segment **does not mean** a durable Lucene commit exists or that every searcher sees it yet.
- Making the buffer overly large does not guarantee higher throughput: shard count, refresh frequency, and merge pressure can become the real bottlenecks.

Do not confuse the **indexing buffer** with the OS **filesystem page cache**: the buffer is indexing memory used by Elasticsearch/Lucene, whereas the page cache holds file data cached by the operating system. Also do not confuse it with **request buffers**, **network buffers**, or write thread pool queues.

## 4. Translog: Operation Log Ensuring Recovery Between Lucene Commits

A Lucene commit is a durable consistency point of a Lucene index. Calling commit after **every** write operation would be significantly expensive. Therefore, Elasticsearch records operations in the translog so it can recover acknowledged changes that have not yet appeared in the latest Lucene commit.

The translog is organized into **generations** (log file generations). When a shard recovers from its latest valid commit, Elasticsearch uses the needed operation history in the translog to bring the shard up to the acknowledged state. Retaining or deleting old generations depends on recovery requirements and operation history, not simply “every refresh deletes the translog”.

### 4.1. Durability Configuration

| `index.translog.durability` | When Is the Translog Synced to Durable Storage? | Consequence |
| --- | --- | --- |
| `request` — **default** | `fsync` and commit translog when completing each write request per replication mechanics | Reduces loss of acknowledged writes on shard crash, provided synced data persists and storage operates properly. |
| `async` | Synced periodically per `index.translog.sync_interval`, without waiting on every request | Can lose **acknowledged writes** since the last sync if a failure occurs. |

`index.translog.sync_interval` typically defaults to **5 seconds** and does not accept values below **100 ms**. This is the translog sync interval, **not** the interval at which Elasticsearch performs `refresh`, and **not** a Lucene `flush` schedule.

**Scenario example:** an application writes a transaction at time T and receives `201`. With `request` durability, Elasticsearch has performed the required translog sync before acknowledging. If switched to `async` and power is lost before the next sync, that acknowledged transaction can be lost upon recovery. Never choose `async` for critical data just to boost benchmarks without evaluating data-loss risk.

### 4.2. How Does `fsync` Differ from `flush`?

Two easily confused terms:

- **`fsync` translog:** asks the OS/storage layer to sync written log data so it can be used for recovery, subject to the filesystem and device contract. Executed per `request` or on the `async` schedule.
- **Elasticsearch `flush`:** performs a **Lucene commit**, persisting a consistent point of the Lucene index and starting a new translog generation. Automatic flushing runs when needed, such as to bound the amount of log to replay; manual calls via `POST /{index}/_flush` are rarely needed in normal operations.

A request already `fsync`ed to the translog may **not yet** be part of a Lucene commit. That is precisely why Elasticsearch replays the translog during recovery.

### 4.3. What the Translog Does Not Guarantee

The translog is **not**:

- A snapshot for recovering after deleting an index or losing all shard copies.
- A business audit log keeping every document version forever.
- A mechanism enabling `_search` to immediately read new documents without refresh.
- Something you can manually copy or edit to recreate an index on another machine.

The translog resides within the shard's data storage, so corruption or loss of shard/translog files across all copies can still cause data loss. When consistent backups are needed, use **Elasticsearch snapshot/restore**—never copy the data directory directly while the node is running.

## 5. Refresh, Flush, Commit, and Merge: Four Operations to Keep Distinct

| Operation | Goal | Related to Search Visibility? | Related to Durability? |
| --- | --- | --- | --- |
| **Refresh** | Expose recent changes to searchers via segments | **Yes**: changes become searchable | **Not** a Lucene commit guaranteeing durability. |
| **Translog `fsync`** | Sync the operation log | Does not directly open segments to searchers | **Yes**: durability mechanism for uncommitted operations. |
| **Flush** | Create a Lucene commit and start a new translog generation | Should not be used as an active API to control visibility | **Yes**: creates a durable point for the Lucene index. |
| **Merge** | Combine segments, reduce segment count, and clean up deleted structures where appropriate | Not a signal for making a new request searchable | Segment organization/cleanup work; does not replace translog/commit/snapshot. |

### 5.1. Why Does `GET /_doc/id` See Changes Before `_search`?

Elasticsearch's get-by-ID API is designed as a **real-time GET** by default. It can return newly written documents based on the current write state and translog even before a refresh occurs. By contrast, `_search` uses segments already visible to a searcher; new changes usually require a refresh to appear in results.

`refresh` options on write APIs:

- `refresh=false` — default: requests no special refresh for this call; search may see the change later.
- `refresh=true` — explicitly refreshes affected shards after the operation; increases segment-opening work and should not be overused per document.
- `refresh=wait_for` — waits until a refresh makes the operation searchable; normally does not force an immediate refresh itself, so it may wait a long time if periodic refresh is disabled.

In Elastic Stack environments, periodic refresh typically defaults to around **1 second**, with optimizations for idle shards. Defaults/limits can differ in Elastic Serverless and across versions; check actual settings rather than assuming a fixed interval.

### 5.2. Why Does `refresh` Not Replace `flush`?

After a refresh, a segment may have been written to files and opened for search, yet not be part of the **Lucene commit** point Elasticsearch uses to start a shard after a crash. If the process stops abruptly, operations not yet in a commit may need to be replayed from the translog—even documents that were previously searchable.

After a flush, Lucene has a newer commit point; the volume of operations needing replay typically shrinks. However, Elasticsearch may retain some operation history for other recovery/replication needs and only purges translog files when no longer needed.

### 5.3. Why Is `force merge` Not a Cure-All?

Lucene creates multiple segments during writes and runs background merges. Forcing a merge while an index is still heavily written can increase I/O and CPU without fixing translog, shard allocation, or backup issues. This operation must be evaluated against the data lifecycle and is generally better suited for indices with little or no remaining write traffic.

## 6. How Does Elasticsearch Recover Write Operations After a Failure?

Consider **local shard recovery** when shard data on disk remains intact:

```mermaid
flowchart TD
    A["Shard begins recovery"] --> B["Read latest valid Lucene commit"]
    B --> C["Open segments belonging to commit"]
    C --> D["Determine operation history still needing replay"]
    D --> E["Replay valid operations from translog"]
    E --> F["Restore shard/index state"]
    F --> G["Shard becomes ready per lifecycle steps"]
```

More precisely, a shard goes through checkpoint verification, operation ordering, and replica state handling. The diagram focuses on the **recovery branch from the local data path** to explain the translog's role.

### 6.1. When a Process or Node Crashes

1. Elasticsearch identifies the latest valid Lucene commit and reads its associated segment structures.
2. It determines which operations are still needed after the commit based on the translog and history metadata.
3. Safely recorded operations are replayed to restore the Lucene index state. Operations not guaranteed synced under `async` may be lost after a crash.
4. The shard completes remaining recovery steps before fully serving according to cluster state.

A **graceful** service stop may give Elasticsearch a chance to finish work and close shards cleanly; that is not proof the system is safe against **sudden power loss**. Never test by intentionally corrupting files inside the data directory.

### 6.2. What If the Primary Shard Is Lost While a Replica Remains?

Elasticsearch can promote a valid replica to continue serving and sync other copies. Operation coordination relies on mechanisms such as **sequence numbers**, **primary terms**, **local/global checkpoints**, and in-sync copy tracking. During replica recovery, Elasticsearch may sync via operation history or segment file transfer, depending on available history and shard state.

Do not conclude that “having a translog is all you need to recover any replica”: Elasticsearch's replication architecture is more nuanced. If both the primary and valid replicas lose data, or a storage failure corrupts all copies, an external recovery source is required.

### 6.3. Cases to Distinguish

| Scenario | Expectations and Limits |
| --- | --- |
| Write succeeds with `request`, process crashes, local data path intact | Operations not yet in a Lucene commit can be recovered from the synced translog. |
| Write succeeds with `async`, node loses power suddenly before sync interval | Risk of losing acknowledged operations not yet synced. |
| Document visible in `_search`, before Lucene commit | **Searchable** does not automatically mean Lucene-committed; translog may still be needed for recovery. |
| Flush completed, valid local shard | Newer Lucene commit reduces operations to replay; does not protect against index deletion or disk loss. |
| One shard copy corrupted, valid copy remains | Cluster can recover via replica/recovery protocol, depending on state and sync mechanism. |
| All shard copies lost or entire index deleted | Requires snapshot/restore or original data source; do not expect the translog to survive. |

## 7. Hands-On Practice via REST API in a Dedicated Index

Let's observe the differences between **write success**, **real-time GET**, **search visibility**, **flush**, and **translog statistics**. This lab uses the index `lab_lucene_translog_003`; do not call delete APIs on application indices.

### 7.1. Preparation and Tooling Notes

The command blocks below use **Kibana Dev Tools Console** syntax (method, path, JSON body) and also describe standard HTTP requests you can send with any REST client. When using a REST client directly, configure the base URL, authentication, and HTTP body for your node.

Example:

```bash
# Connection check only; curl prompts for the elastic account password.
# Use curl.exe instead of curl if PowerShell aliases curl.
curl -u elastic http://127.0.0.1:9200
```

In real environments using HTTPS, use the proper URL and trusted CA. Do not disable TLS verification just to make commands run faster, and never place real passwords into code examples or repositories.

### 7.2. Create an Index and Intentionally Disable Periodic Refresh for the Lab

```http
PUT /lab_lucene_translog_003
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "-1",
    "index.translog.durability": "request"
  },
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "customer": { "type": "text" },
      "amount": { "type": "double" },
      "status": { "type": "keyword" }
    }
  }
}
```

The index has one shard and zero replicas for easier observation. `refresh_interval=-1` disables **periodic refresh**; use this only in short labs. This setting does not strictly forbid all refreshes from other sources in Elasticsearch. `index.translog.durability=request` is the default and is declared explicitly so learners can observe its meaning.

### 7.3. Write a Document, Compare GET and Search

```http
PUT /lab_lucene_translog_003/_doc/order-1001?refresh=false
{
  "order_id": "order-1001",
  "customer": "Nguyen An",
  "amount": 125000,
  "status": "new"
}

GET /lab_lucene_translog_003/_doc/order-1001

GET /lab_lucene_translog_003/_search
{
  "query": {
    "term": {
      "order_id": "order-1001"
    }
  }
}
```

Observe:

- The write request returns `result: "created"` if the ID did not yet exist in the index.
- Real-time GET normally returns `found: true` immediately.
- `_search` **may not yet** return the document because no refresh has occurred. This is a point to understand, not a rigid assertion: Elasticsearch still has other triggers that can cause a refresh even when periodic refresh is disabled.

### 7.4. Trigger Refresh Manually, Then Search Again

```http
POST /lab_lucene_translog_003/_refresh

GET /lab_lucene_translog_003/_search
{
  "query": {
    "term": {
      "order_id": "order-1001"
    }
  }
}
```

Once `_refresh` succeeds and the shard is ready, the search result should include the newly written document. Using `refresh=true` on individual requests can also achieve quick visibility, but increases refresh work, especially when writing many documents.

### 7.5. Read Statistics Before and After Flush

```http
GET /lab_lucene_translog_003/_stats/translog,refresh,flush,segments?human=true

POST /lab_lucene_translog_003/_flush

GET /lab_lucene_translog_003/_stats/translog,refresh,flush,segments?human=true
```

Under `indices.lab_lucene_translog_003.primaries` or `total`, pay attention to these groups:

| Metric Group | Observation |
| --- | --- |
| `translog.operations`, `translog.size_in_bytes` | Number of operations and translog size currently accounted for. |
| `translog.uncommitted_operations`, `translog.uncommitted_size_in_bytes` if present | Operations/size not yet part of the current commit. |
| `refresh.total`, `refresh.total_time_in_millis` | Recorded refresh count and total refresh time. |
| `flush.total`, `flush.total_time_in_millis` | Flush count and total flush time. |
| `segments.count` | Number of segments accounted for in the shard. |

Numbers change based on observation timing, version, and background tasks. **Do not** expect all translog counts to drop to 0 after `_flush`: Elasticsearch can retain generations for other requirements. Do not infer durability from a single `segments.count` reading.

You can inspect effective settings:

```http
GET /lab_lucene_translog_003/_settings?include_defaults=true
```

The response can be fairly long; look for `refresh_interval` and `translog.durability` inside the index settings.

### 7.6. Restore Automatic Refresh and Clean Up Lab Data

```http
PUT /lab_lucene_translog_003/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}
```

The `1s` value here serves a self-managed Elasticsearch lab; if using Serverless or other versions/configurations, restore the platform's appropriate default instead of applying it mechanically.

Once you are **certain** `lab_lucene_translog_003` contains only your practice data:

```http
DELETE /lab_lucene_translog_003
```

`DELETE /{index}` deletes the **entire index**, including documents and mappings. Do not use wildcards like `DELETE /*`; never delete Elasticsearch's data directory or Docker volume to clean up a lab. If rerunning the lab, recreate the index via step 7.2.

> Restarting a node by gracefully stopping a container after writing can demonstrate that data persists on storage, but it is **not a test simulating sudden power loss** and does not prove a specific durability setting protects against every failure mode. This lesson focuses on observing APIs, not intentionally crashing nodes or corrupting files.

## 8. Monitoring Performance and Alerts During Data Ingestion

When an application writes millions of documents, latency can stem from text analysis, indexing buffer limits, refresh/merge activity, translog I/O, or replicas keeping up with the primary. Examine multiple metrics together:

| Symptom | Reasonable Investigation Path |
| --- | --- |
| High `indexing_pressure` or rejected requests | Check write rate, batching, shard count, heap, node resources, and write thread pool. |
| Increasing `refresh` time, many small segments | Check `refresh_interval`, write frequency, and searcher cost; avoid continuously forcing `refresh=true`. |
| Slow `flush` or steadily growing translog | Check I/O pressure, disk health, write/commit rate, and shard recovery issues. |
| Long replay/recovery time | Check uncommitted operations, translog size, disk resources, and shard allocation state. |
| Search misses newly written doc while GET finds it | Check `refresh_interval` and request `refresh` parameter rather than assuming data loss. |
| Writes return `429` or timeouts | Check backpressure/rejections; use batching and controlled retries; retry with deterministic IDs when possible. |

Useful read-only APIs for investigation:

```http
GET /_nodes/stats/indices,fs,jvm,indexing_pressure?human=true

GET /lab_lucene_translog_003/_stats/indexing,translog,refresh,flush,merge,segments?human=true

GET /_cat/shards/lab_lucene_translog_003?v

GET /_cluster/health/lab_lucene_translog_003?pretty
```

Run these requests **before deleting the index** in step 7.6. Metric names and JSON structures can vary by version; check actual responses and API documentation for your running version.

## 9. Configuration Choices and Trade-Offs

| Choice | Potential Benefit | Trade-Off / Caveat |
| --- | --- | --- |
| Keep `index.translog.durability=request` | Safer for acknowledged writes | Requires syncing translog per request; depends on I/O and replication characteristics. |
| Choose `async` | Can reduce sync overhead for workloads tolerating data loss | Can lose even acknowledged writes on failure. |
| Increase `refresh_interval` during bulk ingest | Can reduce searcher-creation and small-segment overhead | Data becomes searchable later; unsuitable for instant-read needs. |
| Use `refresh=wait_for` on writes requiring read-after-write via search | Returns only after refresh exposes the write | Can increase latency; be especially careful if periodic refresh is disabled. |
| Increase node-level indexing buffer | Can help write-heavy workloads if the buffer is the bottleneck | Consumes more heap, impacts GC/other resources, must be measured; does not guarantee higher throughput. |
| Call `_flush` manually and repeatedly | Can reduce translog replay volume at a point in time | Costs I/O/CPU, usually unnecessary since Elasticsearch flushes automatically; does not make an index safer than snapshots. |

Do not apply a single configuration formula to every system. Batch size, ingest rate, text vs. vector data, shard/replica counts, heap, and disk type all shift the optimal point. In Java or Spring Data Elasticsearch, clients should send requests with stable IDs and use `refresh=wait_for` only where business logic truly requires queries to see data immediately—do not force refresh on every operation by default.

## 10. Common Misconceptions

**“HTTP 201 means `_search` must see it immediately.”** Incorrect. HTTP reports write completion; `refresh` controls search visibility. Real-time GET by ID usually sees writes sooner.

**“Refresh writes all data durably to disk.”** Incorrect. Refresh opens segments for search; durability of writes not yet in a Lucene commit depends on the translog and durability settings.

**“Flush is synonymous with translog fsync.”** Incorrect. Translog `fsync` and Elasticsearch `flush` operate at different levels; flush involves a Lucene commit and translog lifecycle rotation.

**“Having replicas means you can safely enable async without risking data loss.”** There is no general guarantee like that. Replicas also follow corresponding write and durability mechanics; multiple copies do not replace a snapshot/restore policy.

**“Translog operations after flush must be 0.”** No such rule exists. Generations can be retained for recovery and operation history; statistics change while the node operates.

**“You can copy translog files into another index.”** Incorrect and unsupported as a backup/migration strategy. Use snapshot/restore, reindex, or appropriate APIs.

## 11. Self-Check Exercises

1. **Explain the write path:** diagram the relationships among primary shard, indexing buffer, translog, refresh, and flush; identify which operation makes documents visible to `_search` and which marks a Lucene commit boundary.
2. **Distinguish two read paths:** after indexing with `refresh=false`, explain why `GET /_doc/id` can return the document while `_search` does not yet see it.
3. **Predict post-crash behavior:** suppose three operations have been acknowledged since the previous Lucene commit. Describe the risk difference between `durability=request` and `durability=async` if the node loses power before the background sync.
4. **Observe metrics:** write three more documents with fixed IDs into the lab index, and read `_stats/translog,refresh,flush` before and after `_refresh` and `_flush`. Explain why you cannot determine the exact number of operations requiring replay from a single reading of `segments.count`.
5. **Application design:** given a transaction-creation API requiring high safety and an analytics dashboard tolerating a few seconds of lag, select suitable durability, refresh, and replica policies; state risks and propose how to test them.

**Completion Criteria:** Learners do not equate acknowledgment with search visibility, can explain why the translog exists, understand replay from the latest Lucene commit, know how to read observation APIs, and never treat flush or copying the data directory as a substitute for snapshots.

## 12. Official Documentation for Reference

- [Elastic — Indexing buffer settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/indexing-buffer-settings)
- [Elastic — Translog settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog)
- [Elastic — The refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [Elastic — Flush API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-flush)
- [Elastic — General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules)
- [Elastic — Get index statistics API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-stats)
- [Elastic — Get document API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-get)

Details regarding default values, setting names, and statistics structures should be verified against your **running Elasticsearch version**, especially when moving between self-managed Elastic Stack and Elastic Cloud Serverless.
