# How Do Refresh, Flush, and Commit Differ?

Elasticsearch indexes and searches documents using **Apache Lucene** structures, while simultaneously having to satisfy two not-entirely-identical requirements: **new documents should appear in search results soon** and **data must be recovered safely when a node crashes**. These two requirements lead to three easily confused concepts: **refresh**, **flush**, and **commit**.

In the **Lucene and Storage** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, understanding these three mechanisms helps explain the *near real-time* latency of Query DSL, the guarantees and limits of a successful write request, bulk indexing performance, shard recovery, and how to choose proper settings when Java or Spring Data Elasticsearch applications connect to a cluster. This knowledge is also useful when operating shards, working with aggregations, vector search, and designing backup policies.

## 1. Core Answer

- **Refresh:** exposes newly indexed changes to a new **searcher** so search queries can see them. Refresh does not require a durable **Lucene commit** to disk.
- **Commit (Lucene commit):** creates a **durable, consistent commit point on storage** for a Lucene index, comprising segments that can be used to reopen the index after a failure.
- **Flush (Elasticsearch flush):** instructs Elasticsearch to **perform a Lucene commit and start a new translog generation**, thereby reducing the volume of operations that must be replayed from the transaction log during recovery.

Thus, **refresh serves search visibility**, while **flush/commit relates to durable storage points and recovery**. Elasticsearch runs both refresh and flush automatically under appropriate conditions; most applications do not need to call them manually after every write.

| Question | Refresh | Lucene Commit | Elasticsearch Flush |
| --- | --- | --- | --- |
| Direct purpose | Make recent changes searchable | Create a durable, consistent point for the Lucene index | Persist uncommitted changes to Lucene and advance to a new translog generation |
| Typical work | Write/open new segments for the searcher; refresh the search view | Sync required Lucene files and write commit point | Perform Lucene commit, rotate translog generation |
| Guarantees `_search` sees new changes? | Yes, for changes included in the completed refresh | Not an API/mechanism used to promise search visibility | Should not be used instead of refresh to wait for search visibility |
| Prerequisite for write acknowledgment? | No | Each request is not required to trigger a Lucene commit | No |
| Cost if called too frequently | Many small segments, higher searcher-opening and search cost | Disk I/O and data synchronization | I/O, commit, translog management |
| Common controls | `POST /index/_refresh`; `refresh` parameter on write requests | Internal to Lucene; no equivalent `POST /index/_commit` | `POST /index/_flush` |

**One word “commit” has two contexts:** a *Lucene commit* is a commit point of indexed data; a *translog commit* in durability documentation refers to `fsync`ing and confirming the transaction log checkpoint. These two operations are **different** and must be distinguished when analyzing data-loss risk.

## 2. Related Storage Components

Before examining each operation, grasp the basic components:

| Component | Role | Relation to Refresh/Flush |
| --- | --- | --- |
| **Indexing buffer** | Holds changes currently being processed by Lucene in memory | Refresh can write buffer contents out into segments for search |
| **Lucene segment** | Index structure with postings, stored fields, doc values, and search data | New segments can be opened for search before a commit occurs |
| **Filesystem cache** | OS page cache for written/read files | Segments can be opened by a searcher from cache before being durably synced |
| **Lucene commit point** | List of files/segments forming a consistent Lucene state | Created by commit, enabling reopening the index |
| **Translog (transaction log)** | Records operations not yet secured in a Lucene commit | Can be replayed to recover after a crash; flush starts a new generation |
| **Searcher / reader** | Visible snapshot of data serving queries | Refresh opens a reader/searcher with new changes |

An Elasticsearch shard uses an underlying Lucene index and has a corresponding translog. **Primary shards** and **replica shards** are distributed shard copies across data nodes, each with its own write and recovery mechanisms. Implementation details can vary by version and storage technology, but the boundary between **search visibility**, **durability**, and **recovery** remains the right mental model.

### 2.1. Why Is the Translog Needed?

A Lucene commit is relatively expensive. If Elasticsearch had to execute a durable Lucene commit for every individual document, write throughput would suffer severely. Instead, Elasticsearch uses the **translog** to record operations not yet safely persisted in a Lucene commit.

When a node must recover a shard, it can load Lucene state from the **latest commit point** and **replay any valid operations still needed from the translog**. The translog reduces reliance on continuous Lucene commits.

Even so, the translog cannot be treated as a backup mechanism. The translog primarily serves durability and operational shard recovery; recovering from accidental deletion, logic bugs, or widespread disasters still requires **snapshots** and a tested restore procedure.

## 3. Refresh: From Written Document to Searchable Document

**Refresh** makes recent changes in one or more shards visible to **search**. At the Lucene layer, data can be written into segments and opened by a new searcher **without waiting for a full commit to disk**. This is the basis of **near real-time (NRT)** search.

Picture a newly written product document:

~~~text
PUT /products/_doc/p-42
       |
       v
Primary shard: update Lucene + write translog
       |
       +--> HTTP write succeeds (per durability/replication conditions)
       |
       +--> Not necessarily visible via _search yet
                         |
                    [REFRESH]
                         |
                         v
                Searcher sees the document
~~~

**A successful index request does not mean `_search` already sees the document the instant the response arrives.** The same holds for `update` and `delete`: search queries may continue seeing the previous state until an appropriate refresh finishes.

### 3.1. Configuring the Refresh Interval

The `index.refresh_interval` setting controls an index's background refresh cycle. On traditional Elastic Stack deployments, the default is typically **1 second** for shards receiving search activity; Elastic Cloud Serverless has a different default, typically **5 seconds**. When the setting is not explicitly set, shards that receive no search/get traffic for a period can be treated as **search idle** and optimized by skipping background refreshes until a new search arrives.

Example changing the interval to 30 seconds:

~~~http
PUT /products/_settings
Content-Type: application/json

{
  "index": {
    "refresh_interval": "30s"
  }
}
~~~

Increasing the interval can improve write throughput by reducing refreshes, at the trade-off of higher **search visibility latency**. Setting `index.refresh_interval: -1` disables **periodic** refresh, not every refresh mechanism: certain internal operations or manual calls can still trigger a refresh.

### 3.2. Three Ways to Control Refresh on Writes

The Index, Update, Delete, and Bulk APIs accept the `refresh` parameter:

| Parameter | Meaning | Use Case |
| --- | --- | --- |
| Default / `refresh=false` | Requests no special refresh action for this request | Normal writes, bulk indexing |
| `refresh=wait_for` | Waits until a refresh makes the request's changes searchable before responding | Workflows needing “write then immediately search” |
| `refresh=true` | Triggers an immediate refresh of affected shards after the operation | Testing or rare cases genuinely needing instant visibility |

~~~http
# Normal write
PUT /products/_doc/p-42?refresh=false
Content-Type: application/json

{
  "name": "Tai nghe Bluetooth",
  "category": "audio"
}

# Write and wait for data to become searchable
PUT /products/_doc/p-43?refresh=wait_for
Content-Type: application/json

{
  "name": "Loa di động",
  "category": "audio"
}
~~~

`refresh=wait_for` normally **waits for a refresh to happen** rather than forcing an immediate one like `refresh=true`. When periodic refresh is disabled or listener limits are hit, actual behavior can vary; check the relevant version's documentation and avoid letting application requests hang indefinitely.

Do not attach `refresh=true` to every request just to make a UI feel snappier: overly frequent refreshes create many small segments and degrade indexing, search, and merge performance. For normal workflows, use the default; choose `wait_for` only where business logic requires it.

### 3.3. Real-Time GET Is Not Search

Elasticsearch **GET by document ID** uses real-time reads by default and can fetch the latest version directly from in-flight write data/translog **even before a refresh**. Conversely, `_search` relies on refreshed searchers/segments.

Consequently, the following two observations **can both be true at the same time**:

~~~http
GET /products/_doc/p-42
# Can see the new document, even before refresh

GET /products/_search
# May not yet see the newly written document before refresh
~~~

This is not evidence of lost writes. Check refresh latency and which read API was used instead of immediately calling `_flush` or reindexing.

## 4. Lucene Commit: Consistent Storage Point for Recovery

A **Lucene commit** creates a durable state of a Lucene index with a consistent list of files/segments. Committing involves syncing the necessary files and writing a commit point, typically represented by metadata such as a `segments_N` file.

Before a commit, a searcher can see a segment via the filesystem cache, but that segment is not necessarily part of a durable commit point used to reopen the index after a crash. After a commit, the Lucene state described by the commit point can serve as a recovery baseline.

~~~text
Segment A (already in old commit)
Segment B (new, possibly already refreshed for search)
                  |
          [LUCENE COMMIT]
                  |
                  v
New commit point: A + B and consistent metadata
~~~

Points to avoid confusing:

- **Commit does not mean “every HTTP write API succeeded”.** Elasticsearch does not Lucene-commit after every request.
- **Commit does not mean “refresh”.** Refresh serves the searcher's view; commit serves a durable data checkpoint.
- **Commit does not mean “backup”.** A commit still lives in the same storage scope and shares the shard's failure domain; snapshots are the backup mechanism for recovery.
- **Commit does not mean segment merge.** Merging combines segments to optimize structure; it has a different mechanism and goal from commit.

### 4.1. Two Meanings of “Commit” in Elasticsearch Documentation

Documentation for `index.translog.durability` uses the phrase **fsync and commit the translog**. This refers to syncing/confirming operations in the **translog**, which differs from creating a **Lucene commit point** for indexed segment data.

Therefore:

| Phrase | Target | Effect |
| --- | --- | --- |
| **Translog fsync/commit** | Transaction log and related checkpoint | Makes operations written to the translog durable per durability configuration |
| **Lucene commit** | Segments/files of the Lucene index | Creates a durable, consistent point of indexed data |
| **Elasticsearch flush** | Combined operation on Lucene index and translog | Performs a Lucene commit and starts a new translog generation |

There is no general REST endpoint **`POST /products/_commit`** for applications to directly create a Lucene commit after each document. Elasticsearch manages commit points through internal flushing and the flush API.

## 5. Flush: Lucene Commit Plus Translog Lifecycle

In Elasticsearch, **flush** is the process of safely persisting uncommitted changes into a **Lucene commit** and starting a **new translog generation**. Once older translog generations are no longer needed for recovery/replication, Elasticsearch can delete them.

~~~mermaid
flowchart TD
    A["Write: Lucene indexing + translog"] --> B["Translog holds operations not yet in a Lucene commit"]
    B --> C["Elasticsearch FLUSH"]
    C --> D["New Lucene commit point"]
    C --> E["New translog generation"]
    D --> F["Recovery can start from new commit"]
    E --> G["Old generations cleaned up when no longer needed"]
~~~

If flushing never happened, the translog could accumulate a huge number of operations; when shard recovery is needed, Elasticsearch would have to replay a much larger history. Therefore, flush runs **automatically in the background** based on translog conditions and limits, balancing commit cost against recovery time.

### 5.1. Flush API

~~~http
# Request flushing a single index
POST /products/_flush

# Request flushing all accessible indices
POST /_flush
~~~

Manual flushing is rarely needed in normal applications. It can fit certain controlled maintenance or measurement workflows, but **should not be called after every index, bulk, or update call**: unnecessary I/O cost can degrade throughput.

`_flush` **is not an API to wait for data to appear in search results**. If your application's goal is “once written, queries must see it”, look into `refresh=wait_for` or `_refresh`.

### 5.2. Flush Does Not Replace Snapshots

Suppose an application accidentally deletes thousands of documents and then flushes. The new Lucene commit records those deletions; nothing brings accidentally deleted documents back just because a commit occurred. **Snapshots** are an independent backup/recovery mechanism that must be designed and tested for data retention requirements.

Replicas also do not replace backups: logical operation errors are replicated and appear on both primary and replicas.

## 6. Timeline When Writing a Document

Assume an index exists and an application writes document `p-7`. The diagram illustrates the logical progression, not a fixed system schedule:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant ES as Elasticsearch shard
    participant TL as Translog
    participant L as Lucene
    participant S as Searcher
    App->>ES: PUT /products/_doc/p-7
    ES->>L: Update index buffer
    ES->>TL: Write operation
    TL-->>ES: Durable per translog mode
    ES-->>App: Ack when conditions met
    Note over S: _search may not see p-7 yet
    ES->>L: Refresh: open new segment/searcher
    L-->>S: New view includes p-7
    Note over S: _search sees p-7
    ES->>L: Flush: create Lucene commit
    ES->>TL: Start new translog generation
    Note over ES,TL: Reduces operations to replay on recovery
~~~

Viewed by **milestones**:

| Milestone | What May Be True | What Cannot Yet Be Concluded |
| --- | --- | --- |
| T0: write not yet acked | Operation is in progress, may not yet be sufficiently persisted | No API success guarantee yet |
| T1: index API returns success | Operation met the request's write/durability/replication conditions | `_search` already sees it or a Lucene commit occurred |
| T2: refresh completes | New searcher sees refreshed changes | Data has a Lucene commit or translog can be discarded |
| T3: flush completes | New Lucene commit point created and translog advanced to new generation | Cluster has a snapshot or is safe from accidental deletes |

In practice, steps **can interleave** because Elasticsearch runs refreshes, flushes, merges, replication, and background tasks independently. Multiple refreshes before a single flush are normal; automatic flushes can happen without the application calling any API.

## 7. Durability: Why Can a Write Succeed Without a Lucene Commit?

Elasticsearch has its own **translog durability** mechanism. Key setting:

~~~yaml
index.translog.durability: request
~~~

Under the default **`request`** mode, Elasticsearch acknowledges a write request only after the translog has been **fsynced/committed** according to the conditions applicable to the primary and assigned replicas. This is why Elasticsearch can acknowledge requests **without needing a Lucene commit per request**.

The alternative mode is **`async`**:

~~~yaml
# Explanatory example, not a recommended default setting
index.translog.durability: async
~~~

With `async`, Elasticsearch syncs the translog periodically at `index.translog.sync_interval`. If a shard/node or system crashes before the next sync, operations that were **already acked can still be lost**. Consequently, consider this mode only when the business understands and accepts the trade-off in data-loss risk.

| Scenario | `durability=request` (default) | `durability=async` |
| --- | --- | --- |
| Write acked, not yet refreshed | Translog synced per request conditions; replayable on recovery | Operations may still be lost if translog was not yet synced |
| Refreshed, not yet flushed | Search sees it; recovery still relies on translog/commit point | Search visibility does not eliminate the risk of losing un-fsynced data |
| Flush succeeded | Lucene has a newer commit point, reducing translog history to replay | Lucene commit sets a checkpoint, but does not make async safe for subsequent requests |

**Note on guarantee scope:** durability still depends on the operating system, hardware, filesystem, replica placement, recovery procedures, and failure type. Do not interpret `durability=request` as an absolute guarantee against all physical data loss or application bugs.

## 8. Hands-On Practice via REST API

The lab below lets you observe the differences between write operations, search visibility, and flush. Run on a **test cluster**; do not modify settings on user-facing indices.

### Step 1. Create an Index with Background Refresh Disabled for Observation

~~~http
PUT /lab-refresh-flush
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "-1"
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" }
    }
  }
}
~~~

`number_of_replicas: 0` is solely for single-node practice. A shard copy with zero replicas **has no node fault tolerance**. `refresh_interval: -1` disables the background refresh cycle; it **does not strictly guarantee** that no other refresh will occur.

### Step 2. Write a Document and Read via Two APIs

~~~http
PUT /lab-refresh-flush/_doc/doc-1?refresh=false
Content-Type: application/json

{
  "title": "Lucene và Elasticsearch",
  "category": "search"
}

GET /lab-refresh-flush/_doc/doc-1

GET /lab-refresh-flush/_search
Content-Type: application/json

{
  "query": {
    "match_all": {}
  }
}
~~~

After the write succeeds, **GET by ID can see the document immediately**. `_search` **may not see it yet** before a refresh; lab output still depends on any system-triggered refreshes. This is an experiment in near real-time behavior, not a test guaranteed to return the same hit count in every environment.

### Step 3. Trigger Refresh Manually and Verify Search

~~~http
POST /lab-refresh-flush/_refresh

GET /lab-refresh-flush/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title": "Lucene"
    }
  }
}
~~~

Once refresh completes, the `match` query can return the newly written document, assuming no conflicting delete or update occurred. From this, conclude **refresh determines search visibility**, not that a Lucene commit has taken place.

### Step 4. Flush and Observe Statistics

~~~http
POST /lab-refresh-flush/_flush

GET /lab-refresh-flush/_stats/refresh,flush,translog

GET /_cat/segments/lab-refresh-flush?v
~~~

`_stats` lets you inspect refresh/flush/translog statistics for the index; CAT segments displays the managed segments. Counts and sizes can vary with background cluster activity. **Do not infer the existence or size of a commit point solely from the displayed segment count.**

### Step 5. Restore Normal Refresh

~~~http
PUT /lab-refresh-flush/_settings
Content-Type: application/json

{
  "index": {
    "refresh_interval": "1s"
  }
}
~~~

`1s` is an example for a typical Elastic Stack environment; Serverless or other versions may have different defaults and limits. If you no longer need the lab data, you can delete the test index after confirming the exact index name and finishing the exercises.

## 9. When Should You Tune Refresh and Flush?

| Need | Typically Suitable Decision | Reason |
| --- | --- | --- |
| High write rate, no immediate search needed | Keep `refresh=false`, use Bulk API and background refresh | Avoids unnecessary refresh operations |
| Write then search immediately in the same business flow | Consider `refresh=wait_for` where needed | Waits for search visibility without forcing frequent refreshes |
| Very large data import, minimal search | Consider raising refresh interval in a controlled way | Improves indexing throughput |
| Data must be visible immediately in a specific test | Call `_refresh` or `refresh=true` when truly needed | Makes test conditions explicit |
| Translog growing, need to understand recovery time | Inspect stats and automatic flush behavior | Flush manages commits/translog, not search visibility latency |
| Want to protect data against failures | Maintain proper durability, replicas, and snapshots | Refresh/flush alone do not replace a data safety plan |

**Do not optimize by calling manual flush repeatedly.** Elasticsearch already flushes automatically. If recovery is slow, check translog size, shard count, I/O, node resources, replicas, and restart causes; indiscriminate flushing adds overhead without solving the root cause.

**Do not shrink refresh interval excessively just to make the UI seem faster.** User-perceived latency also depends on application data sync, ingest pipelines, thread pools, queues, query latency, and caching. Measure p95/p99, indexing throughput, and resource consumption together.

## 10. Common Misconceptions

**Misconception 1: “If Index API returns HTTP 200/201, `_search` must see the document.”** Write acknowledgment and search visibility are two separate milestones. Check refresh.

**Misconception 2: “Call `_flush` to force documents to appear in search.”** Flush is for Lucene commit and translog. If an application needs search visibility, use an appropriate refresh mechanism.

**Misconception 3: “Refresh writes data durably to disk.”** Refresh can open segments from the filesystem cache without a full commit. Durability of operations not yet committed in Lucene depends on the translog and durability settings.

**Misconception 4: “Commit is an application call needed after every `PUT`.”** Lucene commits are managed by Elasticsearch; there is no application-level commit API analogous to an RDBMS transaction commit.

**Misconception 5: “`durability=async` is safe because the document was refreshed.”** Search visibility does not guarantee the translog has been fsynced; acknowledged operations can still be lost in a crash.

**Misconception 6: “Having Lucene commits/replicas means snapshots are unnecessary.”** A commit is only a local Lucene checkpoint; replicas replicate changes. Accidental deletes, logic errors, widespread disasters, or environment corruption still require a backup/restore plan.

**Misconception 7: “Refresh, flush, and merge are the same thing.”** Refresh updates the searcher; flush creates a Lucene commit and translog generation; merge combines segments to optimize structure. They can affect each other's I/O, but do not perform the same function.

## 11. Exercises and Assessment Scenarios

1. **Document `p-100` was acknowledged by the Index API, yet `_search` has not returned it.** Give at least two plausible reasons and explain why calling `_flush` is not the most direct fix.
2. **An application ingests millions of logs and does not need to search them for the first 20 seconds.** How would you trade off the refresh interval? Why must you still monitor search latency and CPU/heap?
3. **A node crashes after the write API acked, before refresh and before flush.** With `index.translog.durability=request`, which component does the system rely on to recover operations not yet in a Lucene commit?
4. **A node using `durability=async` crashes after a write is acked.** Why does the risk of losing operations not depend entirely on whether a refresh occurred?
5. **An engineer calls `POST /products/_flush` after every single write request.** State the performance harms and describe the mechanism Elasticsearch already uses to manage the translog.
6. **An index was just flushed successfully and then accidentally deleted.** Why are snapshots needed instead of expecting a “commit rollback” as in relational database transactions?

## 12. Cheat Sheet for Java/Spring Applications

When developing with the **Elasticsearch Java API Client** or **Spring Data Elasticsearch**, map each requirement to the right mechanism:

| Application Requirement | Mechanism to Look Into |
| --- | --- |
| Write documents and let search see them on the normal schedule | Default Index/Update/Delete/Bulk |
| Write then search within a test/UX flow | `refresh=wait_for`, or manual refresh when justified |
| Read a document immediately by ID | Real-time GET and API read semantics |
| Increase ingestion throughput | Bulk, refresh interval, shard/indexing settings, and performance benchmarking |
| Limit replay during shard recovery | Automatic flush, translog state, Lucene commit |
| Reduce crash data loss | Translog durability, replicas, and storage infrastructure |
| Recover from accidental deletion/data corruption | Periodically tested snapshot/restore |

**Mnemonic formula:**

> **Refresh = visible to search. Lucene commit = durable index checkpoint. Elasticsearch flush = Lucene commit + new translog generation.**

When these layers are understood accurately, tuning refresh intervals, analyzing recovery, and choosing write patterns in Java/Spring Data Elasticsearch become well-grounded decisions. That helps optimize indexing and query costs while preserving the system's data safety guarantees.

### References

- [Elastic Docs – Near real-time search](https://www.elastic.co/docs/manage-data/data-store/near-real-time-search): segment and refresh mechanisms.
- [Elastic Docs – Refresh an index](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-refresh): refresh API and impact on search visibility.
- [Elastic Docs – The refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter): distinguishing `false`, `true`, and `wait_for`.
- [Elastic Docs – Flush data streams or indices](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-flush): flush and translog cleanup.
- [Elastic Docs – Translog settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog): `request`/`async`, fsync, and recovery.
- [Elastic Docs – General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules): `index.refresh_interval` and search-idle behavior.
