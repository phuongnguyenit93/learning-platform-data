# Refresh Interval, Replicas, and Initial Data Load Trade-offs

This lesson belongs to the **Indexing and Storage Optimization** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches how to use Elasticsearch for indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. It also covers hands-on shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration.

When loading a large volume of documents for the first time, Elasticsearch must simultaneously process writes, create segments, refresh search visibility, and synchronize shard copies. Two settings commonly considered to speed up this phase are `index.refresh_interval` and `index.number_of_replicas`. Both can be changed dynamically, but their impacts differ: the refresh interval controls how quickly new writes appear in search results; replicas control the number of data copies and the resources dedicated to fault tolerance and query serving.

## Objectives

After this lesson, you will be able to:

- Explain why successfully written documents do not immediately appear in search results.
- Choose an appropriate refresh interval balancing indexing speed and data freshness.
- Evaluate the benefits and risks of temporarily reducing replicas during a bulk load.
- Design a procedure for changing settings before, during, and after a large data load.
- Inspect shard state and verify data searchability after restoring settings.

## 1. What Happens When Elasticsearch Writes a Document?

Elasticsearch is a *near real-time* search system. A successful write operation does not mean the document immediately appears in search results. To understand why, distinguish three activities:

- **Indexing:** Elasticsearch processes the document on the primary shard and active replica shards. Data is added to Lucene's indexing structures; the operation is also written to the transaction log (translog) to support recovery.
- **Refresh:** Elasticsearch creates and opens new Lucene segments/searchers so recently written changes become queryable. This is the step that makes documents visible to search.
- **Flush:** Elasticsearch performs a Lucene commit and rotates the translog. Flush relates to commit and translog management; it is not an operation you call after every document to make data appear in search.

Overview flow:

```mermaid
flowchart TD
    A[Bulk or Index request] --> B[Primary shard processes]
    B --> C[Translog and indexing structures]
    B --> D[Replica shards process copy]
    C --> E[Refresh opens new segments and searcher]
    D --> E
    E --> F[Documents become visible in search]
    C --> G[Flush creates Lucene commit and rotates translog]
```

Refresh and flush serve two different purposes. Increasing the refresh interval does not turn off translog writes or disable write request durability guarantees. Likewise, calling refresh does not replace flush.

Under normal conditions, Elasticsearch refreshes periodically on its own. A common configured value for `index.refresh_interval` is `1s`; automatic refresh behavior can be optimized based on search activity and varies across versions. Always check the index's actual settings instead of relying solely on an assumed default.

## 2. Tuning the Refresh Interval

`index.refresh_interval` specifies the interval between automatic refreshes for an index.

| Setting | Behavior | When Appropriate |
|---|---|---|
| `1s` | Data typically appears in search quickly | Indexes with high freshness requirements |
| `30s` | Batches more writes between refreshes | Bulk loads that still need periodic searchability |
| `-1` | Disables automatic refresh | Offline data loads that can wait until the end before being searched |

For example, increasing the refresh cycle of the `catalog` index to 30 seconds:

```http
PUT /catalog/_settings
{
  "index": {
    "refresh_interval": "30s"
  }
}
```

During a data load where searching can wait until completion, automatic refresh can be disabled:

```http
PUT /catalog/_settings
{
  "index": {
    "refresh_interval": "-1"
  }
}
```

Once loading finishes, trigger a single refresh to make written documents visible to search:

```http
POST /catalog/_refresh
```

Then restore a cycle suited to operational requirements:

```http
PUT /catalog/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}
```

These settings can be updated dynamically. When modifying them on an index actively serving traffic, account for users seeing new data with greater delay while the refresh interval is extended.

### Per-request refresh

Write APIs support a `refresh` parameter with common options:

- `refresh=false`: does not request an immediate refresh; this is the default for most write operations.
- `refresh=true`: forces a refresh of the affected shards before the request completes. Frequent use can generate many small segments and degrade throughput.
- `refresh=wait_for`: waits for the next scheduled refresh to make the request's data searchable, rather than forcing an immediate refresh.

Example:

```http
POST /catalog/_bulk?refresh=wait_for
{ "index": { "_id": "p-100" } }
{ "name": "Keyboard", "category": "accessories" }
```

`wait_for` is useful when an application needs confirmation that data is searchable before continuing a business step. However, it increases request wait time. If `refresh_interval: -1` is set, requests waiting for a refresh may continue waiting until an explicit refresh occurs. Avoid appending `refresh=true` to every request just to eliminate visibility delay.

### Refresh interval trade-offs

Frequent refreshes make new data appear in search quickly, but they also force Elasticsearch to create and open segments more often. Having many small segments forces the system to spend extra work managing and merging segments. During a heavy write phase, this overhead competes for CPU, I/O, and resources with indexing itself.

Extending the interval or disabling automatic refresh can improve bulk load speed by reducing the number of refreshes during ingestion. In return, new data will not be searchable until the next refresh. This is a trade-off on visibility latency, not a trade-off that reduces the durability of written data.

## 3. Adjusting the Number of Replicas

Every index has primary shards and may have one or more replica shards per primary. Replicas maintain copies of data on other nodes according to shard allocation rules, allowing the system to keep serving if a node fails and increasing read query capacity.

The `index.number_of_replicas` setting specifies the number of replicas per primary shard. For example, setting one replica:

```http
PUT /catalog/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}
```

During a bulk load, every shard copy also has to process write operations and consume CPU, memory, disk, and network resources. Temporarily setting replicas to `0` can reduce replication work running concurrently with indexing:

```http
PUT /catalog/_settings
{
  "index": {
    "number_of_replicas": 0
  }
}
```

This approach is appropriate only when the system can tolerate a period where the index has no redundant copies. If a node holding a primary shard fails during that window, the shard may become unavailable and data risks being lost if the on-node copy cannot be recovered. Evaluate snapshots, the original data source, and reloadability before choosing this option.

Once loading finishes, restore the desired replica count:

```http
PUT /catalog/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}
```

Elasticsearch will allocate and recover replicas from the primary shards. This process takes time, network bandwidth, and disk I/O; it does not finish instantaneously. Therefore, reducing replicas during loading effectively **defers most of the replica creation work to a later phase**, rather than eliminating the storage and synchronization cost of those copies.

### Replica trade-offs

| Replicas | Write Cost | Fault Tolerance | Read Serving Capacity |
|---|---|---|---|
| `0` | Less concurrent replication work | No redundant replicas | No copies to share read load |
| `1` | Primary and one replica both process writes | One redundant copy if allocated properly | Search can be served from primary or replica |
| `2+` | More replication work and storage space | Additional redundant copies | More shard copies available to serve search |

The right replica count depends on node count, availability requirements, read traffic, and storage capacity. Setting replicas greater than 0 in a single-node cluster prevents replicas from being allocated; the index may stay `yellow` even though primaries are active. Health status must be interpreted alongside actual cluster topology.

## 4. Optimization Workflow for Initial Data Loads

Suppose you need to build the `catalog` index from a large data source, and the application can accept data becoming searchable only after the bulk load completes. A practical workflow consists of the following steps.

### Step 1: Verify preconditions before loading

Confirm the cluster is stable, disk space is sufficient, and the mapping and primary shard count are finalized. Determine how long the system can accept having no replicas on the index. If the data is critical or hard to regenerate, prepare a snapshot or verify that the source data can be reloaded.

Do not reduce replicas when the cluster is already missing nodes, has failed shards, or is recovering data. Doing so further weakens fault tolerance.

### Step 2: Apply temporary settings

If search is not needed during loading, combine disabling automatic refresh with temporarily reducing replicas:

```http
PUT /catalog/_settings
{
  "index": {
    "refresh_interval": "-1",
    "number_of_replicas": 0
  }
}
```

If you still need to inspect search results during ingest, use a longer interval such as `30s`, and consider retaining replicas according to system availability requirements.

### Step 3: Load using the Bulk API

Send documents in batches via the Bulk API. Choose batch size based on observed throughput, document size, heap, CPU, and I/O. Check per-item errors in bulk responses; a successful HTTP request does not mean every item in the batch was written.

During this phase, avoid forcing a refresh after every batch unless there is a clear business requirement. Monitor indexing throughput, write rejections, heap, disk usage, and merge activity to recognize when the system starts overloading.

### Step 4: Restore settings and make data searchable

Once all batches are processed and you have confirmed no failed items remain to reload, restore the refresh interval and replica count:

```http
PUT /catalog/_settings
{
  "index": {
    "refresh_interval": "1s",
    "number_of_replicas": 1
  }
}
```

If you need to confirm immediately that the data is searchable, call refresh:

```http
POST /catalog/_refresh
```

Restoring replicas triggers allocation and recovery. Monitor until shard copies reach the desired state. In a multi-node cluster eligible for allocation, you can wait for `green` status:

```http
GET /_cluster/health/catalog?wait_for_status=green&timeout=10m
```

In a single-node cluster or a topology unable to allocate replicas, waiting for `green` will fail whenever replicas exceed 0. In that case, check why shards are unassigned and evaluate health against the cluster configuration; do not treat a timeout alone as evidence that the bulk load data failed.

### Step 5: Post-load verification

Use inspection APIs to confirm shard counts, replica states, and searchability:

```http
GET /_cat/indices/catalog?v
GET /_cat/shards/catalog?v
GET /_cluster/health/catalog
GET /catalog/_count
GET /catalog/_search
```

Compare the document count against the data source or successful bulk item count, and run several queries representative of the application. If counts do not match, check per-item errors, rejected documents, duplicate IDs, and overwrite logic before concluding that refresh or replicas caused the discrepancy.

## 5. Choosing Configurations by Workload Type

| Workload | Refresh Interval | Replicas | Reason |
|---|---|---|---|
| Interactive search index needing fast freshness | Short, typically around `1s` | Per HA and read load requirements | Minimizes data visibility latency |
| Periodic import where search is still needed during run | Longer, e.g., `30s` | Usually retained per availability policy | Reduces refreshes while maintaining copies |
| Building a new index from regenerable data; search starts after import | Can use `-1` during load | Can temporarily set `0` if risk is acceptable | Defers refresh and replica recovery until afterward |
| Production system requiring continuous availability | Adjust cautiously per SLA | Maintain required replica count | Avoids any window without redundancy |

There is no single optimal configuration for every cluster. If bulk load time drops but subsequent replica recovery takes a long time, total time until the index is ready may still barely improve. Measure total load time, replica recovery time, and the point when the system meets its search SLA again.

For production systems, a lower-risk option can be increasing the refresh interval within controlled bounds while keeping replicas intact. If building a new index in parallel is feasible, a safer deployment workflow is often loading into the new index, verifying data and shards, and then switching the alias to the new index. Alias cutover must be designed around the application's write path to avoid missing data generated during the switch.

## 6. Common Operational Mistakes

- **Confusing refresh with flush:** refresh makes new changes searchable; flush manages Lucene commits and the translog. Calling flush repeatedly is not a substitute for proper refresh configuration.
- **Leaving `refresh_interval: -1` after import:** new data may continue not appearing in search. Restore the operational interval and refresh when needed.
- **Forgetting to restore replicas:** the index may keep running without redundant copies. Restore the setting to the replica policy and monitor recovery.
- **Reducing replicas without evaluating risk:** losing a node holding a primary during a zero-replica window can make shards unavailable and cause data loss if stored data cannot be recovered.
- **Forcing refreshes too frequently:** many small refreshes increase segment count and merge overhead, which can cancel out the gains of bulk indexing.
- **Waiting for `green` in a cluster without enough nodes:** a replica cannot reside on the same node as its primary. Inspect topology and unassigned shard reasons before judging results.
- **Checking only the Bulk API HTTP status:** a bulk response can contain failed items. Always inspect the `errors` field and per-item results.

## 7. Hands-On Exercise

Create a test index and load a dataset large enough to observe differences. Perform two runs with the same mapping, dataset, and equivalent cluster conditions:

1. Run A uses a short refresh interval and one replica.
2. Run B uses a long refresh interval or `-1`; temporarily set replicas to `0` only if the test environment permits.
3. Record bulk load duration, failed item count, indexing throughput, and cluster resources.
4. Restore settings after Run B, measure replica recovery time, and note when search returns full data.
5. Compare total elapsed time from import start until the index is ready to serve the application.

Answer these questions:

- If a document was written successfully but has not yet appeared in search, which step has not occurred yet?
- When changing the refresh interval from `1s` to `30s`, in which direction do visibility latency and indexing overhead move?
- What costs does setting replicas to `0` reduce during bulk load? What work arises when setting replicas back?
- Why cannot `green` status be used as the sole pass condition for every cluster?
- For critical production data, what preparations are needed before temporarily reducing replicas?

## 8. Pre-Completion Checklist for Bulk Loads

- [ ] Verified mapping, primary shards, and disk capacity.
- [ ] Evaluated the acceptable duration for reducing or disabling replicas.
- [ ] Chosen a refresh interval matching search requirements during loading.
- [ ] Checked per-item errors from the Bulk API.
- [ ] Restored refresh interval and replica count to operational policy.
- [ ] Refreshed the index if immediate search visibility confirmation is needed.
- [ ] Monitored shard allocation and replica recovery.
- [ ] Reconciled document counts and ran representative verification queries.

Refresh interval and replicas are two useful levers for initial indexing. The right decision balances throughput, time-to-searchability, fault tolerance, and post-load recovery time. Measure the entire workflow before applying temporary settings to production workloads.
