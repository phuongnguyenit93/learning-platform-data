# Translog Durability, Acknowledgement, and Data Loss Scenarios

## 1. Goal and Context

This lesson belongs to the **Correctness** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. When an application sends an index, update, delete, or bulk request to Elasticsearch, the key question is not merely whether the request returned success. We need to know where the operation was written, which shard copies processed it, when the data was confirmed durable, when it becomes searchable, and what happens if a node or disk fails.

Elasticsearch uses a **translog** (transaction log) to protect recent operations after the latest Lucene commit. Each shard copy maintains its own translog. The primary shard coordinates writes and replication; replicas in the **in-sync copies** set must process the operation before the primary acknowledges success. The translog durability configuration determines whether Elasticsearch waits for fsync after every request or syncs periodically in the background.

This lesson focuses on the relationship between translog durability, write acknowledgement, replication, and failure windows that can cause data loss.

After completing this lesson, you will be able to:

1. Explain the role of the translog in shard writing and recovery.
2. Distinguish translog writes, fsync, Lucene commits, flushes, and refreshes.
3. Understand the two modes—**request** and **async**—of **index.translog.durability**.
4. Describe the write path through the coordinating node, primary, and in-sync replicas.
5. Interpret the acknowledgement alongside the **_shards** field in the response.
6. Distinguish **wait_for_active_shards** from replication acknowledgement.
7. Analyze node, replica, primary, disk, timeout, and total shard-copy loss failures.
8. Design idempotent retries when the client does not know whether a request was applied.
9. Use sequence numbers, primary terms, and optimistic concurrency control.
10. Set up monitoring, snapshots, recovery, and failure scenario testing.
11. Integrate write acknowledgements into Java/Spring Boot.

> **Principle:** For critical data, keep **index.translog.durability: request**, deploy replicas across independent failure domains, check per-item bulk results, design idempotent retries, and maintain off-cluster snapshots. Acknowledgement, searchability, and backups are three separate guarantees.

## 2. Data Layers Inside a Shard

To understand durability, separate the three components often lumped together as "written data".

- **Indexing buffer:** the memory area Elasticsearch/Lucene uses to accumulate changes before creating segments.
- **Lucene segments and commit point:** data is organized into immutable segments; a commit point identifies the set of segments belonging to the committed state of the shard.
- **Translog:** the shard's operation log, holding the operations needed to recover state after the most recent commit point.

When a document is indexed, Elasticsearch updates the internal Lucene state and appends the operation to the translog. Recent operations may not yet be in the latest Lucene commit point, yet they can still be recovered by replaying the translog.

~~~mermaid
flowchart TD
    WRITE["Index / Update / Delete"] --> PRIMARY["Primary shard"]
    PRIMARY --> LUCENE["Lucene indexing state"]
    PRIMARY --> TRANSLOG["Append operation to translog"]
    TRANSLOG --> SYNC{"Durability mode"}
    SYNC -->|request| FSYNC["Fsync after request"]
    SYNC -->|async| TIMER["Background sync interval"]
    FSYNC --> ACK["Acknowledgement after required copies"]
    TIMER --> ACK_ASYNC["Acknowledgement may precede fsync"]
    LUCENE --> REFRESH["Refresh: searchable segments"]
    LUCENE --> FLUSH["Flush: Lucene commit + new translog generation"]
    TRANSLOG --> RECOVERY["Replay after last commit during recovery"]
~~~

An operation can be acknowledged before it is included in a Lucene commit point. That does not mean the operation is lost: with proper translog durability, Elasticsearch can replay it when the shard recovers.

## 3. Translog Operates as a Write-Ahead Log

The translog is a per-shard-copy log. It records the index/delete/update operations required to bring a shard back to a consistent state after a restart.

General workflow:

1. The request is routed to the primary shard of the replication group.
2. The primary validates and executes the operation.
3. The operation is written to the shard copy's translog.
4. The operation is forwarded to replicas in the in-sync copies set.
5. Shard copies process the operation and sync the translog according to the durability setting.
6. Once the request's replication/durability conditions are satisfied, the primary returns an acknowledgement.
7. Later, a flush creates a new Lucene commit point and starts a new translog generation.
8. During recovery, Elasticsearch loads the latest Lucene commit point and replays the necessary operations from the translog.

The translog avoids performing a Lucene commit after every single document. Lucene commits are relatively expensive; the translog lets operations be recorded more cheaply and replayed when needed.

### 3.1. Each Shard Copy Has Its Own Translog

The primary and each replica maintain local data state, including that shard copy's translog. Replication transmits operations so copies apply the same changes.

Replicas do not simply receive a file copy of the primary's translog on every request. Each replica processes the operation on its own shard copy and maintains its corresponding translog.

### 3.2. Translog Is Not a Backup

The translog serves shard durability and recovery. It does not replace snapshots, is not an independent off-cluster archive, and cannot recover data if all shard copies are lost simultaneously.

If all copies of a shard are lost or storage is damaged beyond recovery, a snapshot or a replayable source of truth is required to restore data.

## 4. Fsync and What Durability Means

Writing bytes to a buffer or calling `write()` does not guarantee the data has reached the storage device. The operating system may keep data in the page cache. **fsync** instructs the OS to flush data and necessary metadata to storage according to filesystem semantics.

Elasticsearch considers the translog durably synced only after it is fsynced and committed by its mechanism. If the JVM, OS, or hardware halts before a sync, data residing only in unsynced buffers can be lost.

Distinguish these terms:

| Concept | Meaning |
|---|---|
| Write to buffer | Data has been passed to a process or filesystem buffer |
| Append translog | Operation has been written to the shard's transaction log |
| Fsync translog | Request to sync the translog down to storage |
| Translog commit | Completes committing the translog generation per Elasticsearch's mechanism |
| Lucene commit | Creates a commit point for Lucene segments |
| Refresh | Opens segments so search can see changes |

Fsync relies on the storage stack honoring its guarantees. A device or controller that reports completion while data still sits in volatile cache can undermine durability. Production designs require supported storage, an appropriate filesystem, and cache protection per platform requirements.

## 5. Two Modes of `index.translog.durability`

The **index.translog.durability** setting has two primary values:

| Mode | Sync behavior | Behavior on failure |
|---|---|---|
| **request** | Fsyncs and commits translog after every index, delete, update, or bulk request | Acknowledged operations are protected against typical crashes per storage fsync guarantees |
| **async** | Fsyncs and commits translog in the background at **index.translog.sync_interval** | Operations acknowledged after the last sync can be lost if a crash occurs before the next sync |

**request** is the default. With **async**, **index.translog.sync_interval** defaults to 5 seconds; values below 100 ms are not accepted per current setting documentation.

### 5.1. `request` Mode

With **request**, Elasticsearch returns success for index/delete/update/bulk requests only after the translog is fsynced and committed on the primary and relevant replicas per the replication mechanism.

Explicit configuration example:

~~~http
PUT /orders/_settings
{
  "index.translog.durability": "request"
}
~~~

This is the appropriate choice for orders, payments, workflow state, or any data where losing an acknowledged operation is unacceptable.

### 5.2. `async` Mode

With **async**, Elasticsearch acknowledges requests without waiting for a translog fsync per request. The translog is synced on a background schedule.

~~~http
PUT /telemetry/_settings
{
  "index.translog.durability": "async",
  "index.translog.sync_interval": "5s"
}
~~~

If a node or shard crashes before the next sync, operations acknowledged since the previous sync can be lost when the shard recovers.

**async** can reduce fsync overhead on heavy write workloads, in exchange for a data-loss window. Use it only when the business explicitly accepts that RPO, has a replayable data source, or has another recovery mechanism.

### 5.3. Do Not Infer Exact RPO Solely from `sync_interval`

With **sync_interval: 5s**, you can roughly picture the risk window as approximately the time since the last sync. However, do not treat 5 seconds as a strict guarantee that any failure loses at most 5 seconds of data. Actual sync timing, in-flight requests, node state, and storage all play a role.

If strict RPO is required, use **request** and validate against real storage and replication architecture.

## 6. Write Acknowledgement and the Replication Model

Each index operation is routed to the shard's replication group, typically based on the document ID. The coordinating node forwards the request to the primary shard.

The primary performs these steps:

1. Validate the operation and document.
2. Apply the operation on the primary.
3. Forward the operation to replicas in the in-sync copies set.
4. Wait for copies in that set to process and respond.
5. If a replica fails, the primary asks the master to remove that shard copy from the in-sync set; only after this change is confirmed can the primary acknowledge the operation without violating invariants.
6. Once conditions are met, the primary returns the result to the client.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R1 as In-sync replica 1
    participant R2 as In-sync replica 2
    participant M as Master
    C->>P: Index operation
    P->>P: Validate and apply
    P->>R1: Replicate operation
    P->>R2: Replicate operation
    R1-->>P: Applied
    R2-->>P: Applied
    P-->>C: Acknowledge
~~~

When a replica fails to respond, the flow adds a step to update the in-sync set:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R as Replica
    participant M as Master
    P->>R: Replicate operation
    R--xP: Failure / timeout
    P->>M: Remove failed copy from in-sync set
    M-->>P: Change acknowledged
    P-->>C: Acknowledge operation
    M->>M: Schedule replacement shard copy
~~~

Key takeaway: acknowledgement is based on the in-sync copies invariant; it does not mean every previously configured replica stayed online throughout the request lifecycle. A failed replica can be removed from the in-sync set before the operation is acknowledged, reducing redundancy until a replacement replica is built.

Elastic's documentation describes write acknowledgement after in-sync copies have processed an operation: <https://www.elastic.co/docs/deploy-manage/distributed-architecture/reading-and-writing-documents>.

## 7. Acknowledgement Does Not Mean Search Visibility

A write request can be acknowledged before the document appears in search results. This is normal behavior because Elasticsearch is a near-real-time search engine.

After a write:

- GET by ID can typically read the new state via real-time GET.
- Search sees the document only after a refresh.
- Acknowledgement confirms the write path and configured durability, not a refresh signal.

Example:

~~~http
PUT /orders/_doc/ORD-7001
{
  "status": "paid",
  "amount_minor": 250000
}
~~~

The request can return success while an immediate search does not yet find the document. If a use case needs search to see the data before the response returns:

~~~http
PUT /orders/_doc/ORD-7001?refresh=wait_for
{
  "status": "paid",
  "amount_minor": 250000
}
~~~

**refresh=wait_for** waits for a natural refresh to make changes visible to search. **refresh=true** forces an immediate refresh and can create many small segments, increasing indexing, search, and merge costs. Do not use `refresh=true` on every write just to feel that data is saved more safely.

## 8. Refresh, Flush, and Translog Sync Are Different

These three operations solve different problems:

| Mechanism | Purpose | Makes data searchable? | Creates Lucene commit point? | Syncs translog? |
|---|---|---:|---:|---:|
| Refresh | Opens new segments for search | Yes | No | Not its purpose |
| Flush | Lucene commit and starts a new translog generation | Flushed segments are searchable after refresh | Yes | Flush finalizes translog/Lucene state |
| Translog fsync | Ensures the operation log is synced to storage | No | No | Yes |

Refresh is not a backup and does not replace fsync. Flush does not need to be called manually after every request to ensure write acknowledgement; Elasticsearch flushes automatically using heuristics to bound translog size and recovery time. Manual flushes are rarely needed in normal operation.

Example Flush API call:

~~~http
POST /orders/_flush
~~~

Use this API only with a specific operational reason and a clear understanding of its impact. Do not call flush after every document or every bulk request.

References:
- <https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter>
- <https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-flush>

## 9. Reading the Write Response and Checking Acknowledgement

A successful index response typically contains these fields:

~~~json
{
  "_index": "orders",
  "_id": "ORD-7001",
  "_version": 1,
  "result": "created",
  "_shards": {
    "total": 2,
    "successful": 2,
    "failed": 0
  },
  "_seq_no": 1842,
  "_primary_term": 3
}
~~~

Meaning:

- **result**: whether the operation created, updated, or resulted in no change depending on API type.
- **_shards.total**: number of shard copies counted in the replication result.
- **_shards.successful**: number of shard copies that succeeded.
- **_shards.failed**: number of shard copies that reported failure.
- **_seq_no**: sequence number assigned by the primary to the operation.
- **_primary_term**: primary term distinguishing the primary generation.

Do not check only the HTTP status. For write responses, inspect `result`, `_shards`, and error details if present. For bulk, inspect every individual item as well.

### 9.1. Bulk Can Partially Succeed

The Bulk API can return HTTP 200 while some items fail. The top-level **errors** field indicates whether any item errored; each item has its own `status` and `error`.

~~~http
POST /orders/_bulk
{"index":{"_id":"ORD-7002"}}
{"status":"paid","amount_minor":100000}
{"index":{"_id":"ORD-7003"}}
{"status":"paid","amount_minor":"not-a-number"}
~~~

If the mapping for `amount_minor` requires a number, the second item can fail while the first succeeds. The application must read `errors` and each item response, then retry or send failed items to a dead-letter flow depending on the cause.

Abbreviated example response:

~~~json
{
  "took": 8,
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "ORD-7002",
        "status": 201
      }
    },
    {
      "index": {
        "_id": "ORD-7003",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field [amount_minor]"
        }
      }
    }
  ]
}
~~~

In the application, retry only items with transient errors. Items with mapping errors require fixing the data or mapping; resending the same payload will continue to fail.

### 9.2. Write Success with Shard Failure

During a replication failure, a response can contain shard failure details even though the primary processed the operation and handled the replica error by updating the in-sync set. Observe `_shards`, cluster health, and allocation to see current redundancy.

Do not infer that `result=created` means every configured replica received the operation.

## 10. `wait_for_active_shards` Is Not an Acknowledgement Policy

The **wait_for_active_shards** parameter specifies how many shard copies must be active before a write starts. The default is **1**, i.e., the primary shard.

Example requiring the primary and one replica to be active before starting:

~~~http
PUT /orders/_doc/ORD-7004?wait_for_active_shards=2
{
  "status": "paid",
  "amount_minor": 500000
}
~~~

You can use **wait_for_active_shards=all** to require all configured shard copies to be active before the request begins.

However, this is a precondition at start time. While the operation runs, a replica can still fail; Elasticsearch can remove that replica from the in-sync set after master confirmation and continue processing the write. Thus, `wait_for_active_shards=all` is not a distributed transaction and does not guarantee all replicas remain online throughout the request.

| Mechanism | Question it answers |
|---|---|
| `wait_for_active_shards` | Before starting, are enough shard copies active? |
| In-sync replication acknowledgement | Have the copies remaining in the in-sync set processed the operation? |
| `index.translog.durability` | Is the translog fsynced per request or periodically? |
| `refresh` | When does search see the changes? |

If an index has one replica, **wait_for_active_shards=2** requires both primary and replica active before writing. If a replica is inactive, the request waits until enough shards are available or times out.

API reference: <https://www.elastic.co/docs/api/elasticsearch/operation/operation-index>.

## 11. Data Loss Scenarios by Failure Window

The crucial distinction is whether the request was acknowledged, which durability mode is active, and how many shard copies remain.

| Scenario | `request` durability | `async` durability | What the client should do |
|---|---|---|---|
| JVM/OS crash before fsync | Request not acknowledged; operation outcome may be unknown to client | Unsynced operations can be lost even if request was acknowledged | Treat outcome as unknown if response was lost; retry idempotently |
| Node crash after acknowledgement | Operation fsynced as guaranteed on involved shard copies | Operations since the last sync can still be lost | Verify recovery and check data by ID |
| Primary lost during replication | Elasticsearch handles failover; response may time out or operation may be retried internally | Similar, plus the unsynced async window | Do not guess outcome from timeout; use an idempotency key |
| Replica lost | Replica can be removed from in-sync set after master confirms; redundancy drops | Same, plus async risk | Monitor shard allocation and recover replica |
| All shard copies lost | No replica to recover from; needs snapshot or external replay | May lose additional unsynced acknowledged writes | Restore from snapshot or source of truth |
| Storage does not honor fsync | Durability guarantees are weakened | Durability guarantees are weakened | Use a supported storage stack and test real failures |

### 11.1. Crash Before the Response Reaches the Client

A client timeout does not prove Elasticsearch did not write the document. Possibly:

- The request never reached the primary.
- The primary applied the operation but did not finish replicating.
- The operation was acknowledged internally, but the response was lost on the network.
- The client timed out while the server was still processing.

This is an **ambiguous outcome**: the application does not know for sure whether the operation was applied. Do not retry by generating a new random ID if doing so can create duplicate business events.

### 11.2. Losing the Primary After Acknowledgement

With `request` durability and an in-sync replica deployed on an independent node/storage, an acknowledged operation can be recovered from the replica if the primary is lost. The cluster elects/promotes an eligible shard copy and restores the replication group.

If the index has no replicas or the only replica sits in the same failure domain as the primary, tolerance against physical failures drops sharply.

### 11.3. Losing a Replica

The primary can continue serving writes after a failed shard copy is removed from the in-sync set per cluster procedure. However, until a replacement replica is built, the shard has fewer copies and is more vulnerable if another failure occurs.

### 11.4. Losing All Copies

`request` durability on the translog does not protect against losing all copies and storage simultaneously. For example, accidental index deletion, storage-wide corruption, operator error, or a regional disaster can exceed what replication protects against.

Maintain scheduled snapshots in an off-cluster repository and test restores. For critical data, keep the original event/database source so you can replay when appropriate.

## 12. Recovery After a Crash

When a shard restarts, Elasticsearch uses the latest Lucene commit point as a baseline, then replays the needed operations from the translog.

~~~mermaid
flowchart TD
    CRASH["Node / shard stopped"] --> STORE["Open last Lucene commit point"]
    STORE --> LOG["Read translog generations"]
    LOG --> REPLAY["Replay operations after commit"]
    REPLAY --> CHECK["Validate shard state"]
    CHECK --> READY["Shard becomes available"]
    CHECK --> FAIL["Corruption / unrecoverable copy"]
    FAIL --> REPLICA["Recover from another in-sync copy"]
    FAIL --> SNAPSHOT["Restore snapshot if no usable copy"]
~~~

If the translog is corrupted or fails checksum validation, Elasticsearch may refuse to allocate that shard copy and recover from another replica if available. Do not manually delete translog files, edit shard files on disk, or copy translog files between nodes to fix errors.

### 12.1. Replica Recovery

When a replica returns after being offline, Elasticsearch can sync operation history if retention/soft deletes and shard state permit; otherwise, it may need to perform file-based recovery. Retaining sufficient operation history makes recovery more efficient, though it does not replace an active replica.

### 12.2. Snapshot Recovery

A snapshot is a backup stored in an off-cluster repository. Snapshots can restore indices after accidental deletion or infrastructure loss; they can also back up cluster state and feature state depending on snapshot scope.

Snapshots have an RPO determined by their schedule. If the latest snapshot is an hour before an incident, changes after that snapshot may need to be replayed from another source. Do not treat snapshots as a replacement for `request` durability.

Documentation: <https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore>.

## 13. Safe Retries and Idempotency

When a client loses its connection after sending a write, the outcome can be unknown. Retrying is necessary for transient errors, yet unsafe retries can create duplicates or overwrite newer data.

### 13.1. Use Stable IDs for Events

If a business event has a unique ID, use that ID as the document ID:

~~~http
PUT /payments/_doc/payment-event-2026-000123
{
  "event_id": "payment-event-2026-000123",
  "payment_id": "PAY-9001",
  "status": "captured",
  "amount_minor": 250000
}
~~~

Retrying the same request targets the same document ID instead of creating a new document with a random ID. However, the Index API overwrites the entire document; retrying an old payload can overwrite newer changes if another writer exists. Choose semantics that fit the business logic.

### 13.2. Use `create` to Prevent Overwrites

If an event should only be created once, use the Create API:

~~~http
PUT /payments/_create/payment-event-2026-000123
{
  "event_id": "payment-event-2026-000123",
  "payment_id": "PAY-9001",
  "status": "captured"
}
~~~

The first creation succeeds. Retrying when the document already exists returns HTTP 409. The application can GET by ID and compare the event identity/payload to confirm it was a duplicate delivery of the same event.

Do not treat every 409 as success: a conflict could be caused by a different event using that ID.

### 13.3. Retrying by Error Type

| Error | Recommended action |
|---|---|
| 429 / transient overload | Retry with exponential backoff and jitter |
| 502/503/504 or network timeout | Outcome may be unknown; verify by ID then retry idempotently |
| 400 mapping/parsing | Do not retry the same payload; fix data or schema |
| 409 create conflict | GET by ID and verify event identity |
| 409 version conflict | Re-read state and apply business merge/retry |
| Authentication/authorization | Fix credentials/permissions; do not retry continuously |

Cap retry attempts and total deadline. Log event ID, request ID, and error type for reconciliation.

## 14. Sequence Number and Primary Term

Elasticsearch assigns **_seq_no** to each operation and **_primary_term** to the primary generation. These two values support optimistic concurrency control, helping prevent overwriting newer changes with a request based on stale state.

Example response:

~~~json
{
  "_id": "PAY-9001",
  "_seq_no": 362,
  "_primary_term": 2,
  "result": "updated"
}
~~~

The application reads the document, keeps `seq_no`/`primary_term`, and sends a conditional update:

~~~http
PUT /payments/_doc/PAY-9001?if_seq_no=362&if_primary_term=2
{
  "payment_id": "PAY-9001",
  "status": "settled",
  "amount_minor": 250000
}
~~~

If the document was modified after the read, Elasticsearch returns a version conflict instead of silently overwriting.

Distinguish the two purposes:

- **Idempotency key / document ID:** prevents applying the same business event multiple times.
- **`if_seq_no` + `if_primary_term`:** prevents lost updates when multiple writers modify the same document.

They complement each other rather than replacing one another.

Documentation: <https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control>.

## 15. Configuring and Checking Translog Durability

Read current settings along with defaults:

~~~http
GET /orders/_settings?include_defaults=true
~~~

Look for these properties:

- **index.translog.durability**
- **index.translog.sync_interval**
- **index.translog.flush_threshold_size**

Set durability to `request`:

~~~http
PUT /orders/_settings
{
  "index.translog.durability": "request"
}
~~~

If there is a business justification for using `async`, configure it explicitly and document the RPO:

~~~http
PUT /telemetry/_settings
{
  "index.translog.durability": "async",
  "index.translog.sync_interval": "5s"
}
~~~

These settings are dynamically updatable per index in Elasticsearch. Changing durability does not rewrite old data; it changes how subsequent write requests are synced.

Do not switch `request` to `async` solely for throughput without measuring the RPO impact, confirming a replay source, and getting sign-off from the data owner.

## 16. Designing Replicas and Failure Domains

Durability depends on both the translog and copy placement.

- Place primary and replicas on different nodes.
- For multi-rack/multi-zone clusters, use allocation awareness to spread shard copies across failure domains.
- Ensure nodes have enough disk, CPU, heap, and network capacity for recovery.
- Monitor yellow/red status and unassigned replicas.
- Do not assume increasing `number_of_replicas` is enough if replicas still live in the same risk domain.
- Test node loss and replica recovery before claiming an RPO/RTO.

An active replica protects against losing the primary node. But if all nodes in the same zone, rack, or storage backend fail, all copies can be lost together.

### 16.1. Cluster Health

- **Green:** primary and all replica shards are allocated.
- **Yellow:** primary shards are allocated, but some replicas are unassigned.
- **Red:** at least one primary shard is unassigned.

Yellow does not mean data was definitely lost, but redundancy is degraded. Red means part of the data cannot be served properly because a primary shard is unavailable; investigate and recover immediately.

## 17. Snapshots, Backups, and Source Replay

A data protection strategy has multiple layers:

| Layer | Protects against | Does not replace |
|---|---|---|
| Translog `request` | Typical node/shard-copy crashes via fsync | Off-cluster backups |
| Replicas | Loss of a node/shard copy while valid replicas remain | Loss of an entire failure domain |
| Snapshot repository | Accidental deletion, cluster failure, restoring to another cluster | Replaying events newer than the snapshot when low RPO is required |
| Source database/event log | Rebuilding data from the source system | Snapshotting configuration and full Elastic Stack state |

Use Snapshot Lifecycle Management (SLM) to schedule snapshots, set retention, and regularly test restores. Snapshots should reside on storage independent of the cluster being protected.

Define targets:
- **RPO:** maximum acceptable data loss over time.
- **RTO:** how quickly service must be restored.
- **Retention:** how many backup versions to keep.
- **Restore test:** who performs it, how often, and verification criteria.

Do not just verify that snapshot jobs report success. Restore into another environment and verify document counts, mappings, aliases, templates, and pipelines.

## 18. Monitoring and Diagnostics

Monitor durability, replication, and cluster status together.

### 18.1. Index Stats

~~~http
GET /orders/_stats/translog,flush,indexing?level=shards
~~~

Useful metrics groups:

- Translog operations and translog size.
- Flush count.
- Total flush time.
- Indexing operations and indexing time.
- Divergence between shard copies during incidents.

### 18.2. Cluster and Shard Allocation

~~~http
GET /_cluster/health/orders?level=shards
~~~

~~~http
GET /_cat/shards/orders?v
~~~

Use these APIs to check which nodes hold primary and replica shards, whether any shards are unassigned, and whether the cluster is green/yellow/red.

### 18.3. Recommended Alerts

- Prolonged unassigned replicas.
- Cluster transitioning to yellow/red.
- Rising write rejections, timeouts, or bulk item errors.
- Disk watermarks or nearly full disks.
- Unusual spikes in translog size or recovery time.
- Repeated node restarts or shard recoveries.
- Failed or overdue snapshots.
- Replica recovery failing to finish within SLA.

Do not alert solely on HTTP 5xx. An HTTP 200 bulk response can still contain item errors; monitor errors at the item level.

## 19. Performance and Trade-Offs

`request` durability adds fsync and replication acknowledgement overhead on the write path. `async` batches syncs periodically, which can improve throughput while opening a window of potential data loss.

Ways to optimize with minimal impact on durability:

- Use Bulk to group multiple documents into one request.
- Size batches appropriately, avoiding overly large bulk requests that pressure heap and network.
- Place replicas across independent failure domains with adequate resources.
- Keep `refresh_interval` aligned with search visibility needs; do not force refreshes after every write.
- Avoid frequent manual flushes.
- Use connection pooling and backoff retries in clients.
- Measure P50/P95/P99 write latency, throughput, fsync/flush times, and replication lag under realistic load.
- Separate indices with different durability SLAs when business domains genuinely differ.

Do not choose `async` simply because a micro-benchmark looks faster. Run benchmarks with failure tests, production-like workloads, and written RPO sign-off.

## 20. Java API Client Integration

Example of sending an index request and inspecting returned metadata:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexResponse;

public class OrderWriteService {
    private final ElasticsearchClient client;

    public OrderWriteService(ElasticsearchClient client) {
        this.client = client;
    }

    public WriteReceipt index(OrderDocument order) throws Exception {
        IndexResponse response = client.index(request -> request
            .index("orders")
            .id(order.id())
            .document(order)
        );

        int failedCopies = response.shards().failed();

        if (failedCopies > 0) {
            // Record replication status and alert per policy.
            // Do not assume the operation was not applied.
        }

        return new WriteReceipt(
            response.id(),
            response.result().jsonValue(),
            response.seqNo(),
            response.primaryTerm(),
            response.shards().successful(),
            failedCopies
        );
    }

    public record WriteReceipt(
        String id,
        String result,
        long sequenceNumber,
        long primaryTerm,
        int successfulCopies,
        int failedCopies
    ) {}
}
~~~

Response types and builders may vary slightly across **elasticsearch-java** versions; use your project's exact dependency version. During integration, persist enough of the document ID, `seq_no`, `primary_term`, and shard response details for reconciliation.

### 20.1. Waiting for Active Shard Copies

Illustrative REST API:

~~~http
PUT /orders/_doc/ORD-8001?wait_for_active_shards=2
{
  "status": "paid"
}
~~~

If your Java API Client version exposes `waitForActiveShards`, configure it in the request builder accordingly. Check the generated API of your current dependency instead of assuming all versions share identical method signatures.

### 20.2. Bulk Response

For bulk requests, check `errors()` first, then iterate through each item to inspect status, ID, and error. Do not treat an HTTP-level bulk success as meaning all documents were indexed.

## 21. Designing Retries in Spring Boot

A production service should separate sending writes from retry decisions:

1. Generate a stable business event ID.
2. Use that ID as the document ID or idempotency key.
3. Send the request with an appropriate timeout.
4. If a response arrives, save `result` and `seq_no`/`primary_term`.
5. On timeout/network reset, mark the outcome as unknown.
6. Use GET by ID or create semantics to determine whether the event already exists.
7. Retry transient errors with exponential backoff and jitter.
8. Route data or mapping errors to a dead-letter flow.
9. Emit metrics for success, duplicate, conflict, unknown outcome, and exhausted retries.

Pseudo-code:

~~~java
public WriteOutcome writeWithRetry(OrderEvent event) {
    String documentId = event.eventId();

    try {
        return createEvent(documentId, event);
    } catch (DuplicateDocumentException duplicate) {
        return verifyExistingEvent(documentId, event);
    } catch (TimeoutException | IOException uncertain) {
        return verifyThenRetry(documentId, event);
    }
}
~~~

This structure is illustrative; exact exception types depend on the HTTP transport and Java API Client version. `verifyExistingEvent` must compare both the event ID and business content, not merely check whether the document exists.

### 21.1. Retry Does Not Mean Exactly-Once

The network can drop the response after the server has applied the operation. The client cannot infer commit state solely from missing a response.

Business-level exactly-once is usually built using:
- Stable IDs / idempotency keys.
- Create or conditional updates.
- Duplicate verification.
- Optimistic concurrency control.
- Outbox/inbox or an event log in the source system.
- Reconciliation workflows for unknown states.

## 22. Testing Failure Scenarios

Do not test data loss by killing production nodes. Use a lab environment with snapshots/seed data and repeatable scenarios.

| Test | How to perform in lab | What to observe |
|---|---|---|
| Normal node restart | Restart a node holding shards | Shard recovery and translog replay |
| Primary node loss | Stop the node holding the primary | Promotion, request retries, cluster health |
| Replica node loss | Stop a replica node | In-sync set, shard allocation, redundancy |
| Network timeout | Introduce controlled network throttling or drops | Ambiguous outcome, ID-based retry |
| Bulk partial failure | Send one item with bad mapping | `errors` and per-item responses |
| `async` durability window | Run continuous writes and stop a lab node before sync | Operations may be acknowledged yet lost |
| Snapshot restore | Take a snapshot and restore to a lab index/cluster | RPO, document count, mapping, and aliases |

### 22.1. Comparing GET and Search

After indexing a document without a refresh:

- GET by ID can return the new document immediately.
- Search may not yet see the document.
- After a refresh, Search sees the document.

This test proves visibility differs from durability. Do not conclude a document was not saved simply because search does not show it yet.

### 22.2. Verifying Data After Recovery

Use deterministic IDs to reconcile:
- Source event count.
- Elasticsearch document count.
- Missing or duplicate event IDs.
- Latest sequence/version.
- Bulk item failures and remaining retry queue items.

Record timestamps of requests, responses, timeouts, and node failures to reconstruct the timeline.

## 23. Common Mistakes

| Misconception | Consequence | Correct understanding |
|---|---|---|
| HTTP 200 means all bulk items succeeded | Failed documents go unnoticed | Check `errors` and every item |
| Acknowledged means Search sees it immediately | Falsely reporting data as missing | Refresh controls search visibility |
| Refresh equals fsync | Misjudging durability | Refresh opens segments; translog fsync is separate |
| Flushing after every write is safer | Adds overhead and cost | Use `request` durability; let Elasticsearch manage flushes |
| `wait_for_active_shards=all` is a transaction | Assuming all replicas stay alive during the write | It is a pre-request precondition |
| Having replicas prevents any data loss | Ignoring correlated failures and total copy loss | Add failure domains and snapshots |
| `async` only slightly alters latency | Failing to account for possible loss of acknowledged writes | Require explicit RPO acceptance and replay source |
| Timeout means write failed | Retries create duplicates | Treat outcome as unknown and verify by ID |
| Retrying PUT is always safe | Old payloads can overwrite newer versions | Use stable IDs, OCC, or create semantics |
| `seq_no` replaces an idempotency key | Fails to block duplicate business events | OCC and idempotency solve different problems |
| Snapshots replace the translog | Missing changes after the snapshot | Snapshots are scheduled backups; translog is recovery log |
| Replicas in the same rack are safe enough | One rack failure can lose all copies | Spread across failure domains |

## 24. Recommended Operational Workflow

When designing an index with correctness requirements:

1. **Classify data:** distinguish replayable data, critical data, and zero-loss-tolerance data.
2. **Set RPO/RTO:** align targets with the business owner.
3. **Choose durability:** default to `request` for critical data; use `async` only when a loss window is acceptable.
4. **Design replicas:** distribute primary and replicas across independent failure domains.
5. **Choose active-shard precondition:** decide whether to wait for one or more shard copies before writing.
6. **Design IDs and retries:** deterministic IDs, create semantics, or OCC as appropriate.
7. **Handle bulk:** inspect every item and separate data errors from transient errors.
8. **Configure refresh:** wait for search visibility only when the use case requires it.
9. **Configure snapshots:** off-cluster repository, retention, and restore tests.
10. **Monitor:** shard health, translog, flushes, indexing latency, rejected writes, and snapshot status.
11. **Practice failure drills:** node loss, timeouts, replica failures, recovery, and reconciliation.

## 25. Practice Exercises

### Exercise 1 — Inspecting Translog Settings

Create a lab index and read settings with `include_defaults=true`. Record `durability`, `sync_interval`, and `flush_threshold_size`.

### Exercise 2 — Comparing `request` and `async`

Run the same workload under both configurations. Measure throughput and P95 write latency. In the lab, test restarting a node at different moments and reconcile acknowledged operations.

### Exercise 3 — Acknowledgement and Replicas

Create an index with one replica. Send writes while both copies are active, then shut down the replica in the lab. Observe responses, `_shards`, in-sync copies, and cluster health.

### Exercise 4 — `wait_for_active_shards`

Test `wait_for_active_shards=1`, `2`, and `all` when the replica is active vs. unassigned. Record request waiting, timeouts, and precondition limits.

### Exercise 5 — Refresh and GET

Index a document without refreshing. Compare GET by ID and search; then test `refresh=wait_for` and manual refresh.

### Exercise 6 — Bulk Partial Failure

Send a bulk request containing valid documents and a document with invalid mapping. Write a client that checks top-level `errors` and each item response.

### Exercise 7 — Idempotent Retry

Simulate a timeout after sending a request. Retry the same event ID using create semantics; handle `409` with GET and payload comparison.

### Exercise 8 — Optimistic Concurrency

Read `seq_no`/`primary_term`, then update the document from two clients. Verify the request using the stale token receives a version conflict.

### Exercise 9 — Snapshot and Restore

Take a snapshot, delete the lab index, and restore it. Verify document count, mapping, aliases, templates, and restore duration.

### Exercise 10 — Failure Drill

Write a runbook for primary loss, replica loss, network timeout, and all shard copies unavailable. Each scenario must specify how to determine acknowledged data, recovery steps, and reconciliation.

## 26. Key Takeaways

- The translog records operations needed to recover a shard after the latest Lucene commit point.
- Each shard copy has its own translog.
- Translog fsync is the durability milestone; appending to a buffer does not mean data has been synced to storage.
- `index.translog.durability=request` is the default and waits for fsync/commit after every write request.
- `async` syncs on `index.translog.sync_interval`; operations acknowledged since the last sync can be lost on crash.
- Default `sync_interval` is 5 seconds; do not treat it as an exact RPO across all failures.
- Write acknowledgement relies on the primary and in-sync copies; a failed replica can be removed from the in-sync set after master confirmation.
- `wait_for_active_shards` checks the number of active shard copies before the write starts.
- Acknowledgement does not mean the document is searchable; refresh controls search visibility.
- Flush creates a Lucene commit point and a new translog generation; normally let Elasticsearch manage it automatically.
- Bulk can return HTTP 200 while some items fail.
- Timeouts can produce an ambiguous outcome; use stable IDs and idempotent retries.
- `if_seq_no` with `if_primary_term` protects concurrent updates; they do not replace idempotency keys.
- Replicas provide node fault tolerance; off-cluster snapshots enable recovery when all shard copies are lost.
- Monitoring should cover shard health, translog, flush, write errors, timeouts, recovery, and snapshots.
- Correctness combines durability, replication, retries, backups, and reconciliation.

The translog protects recent operations in a shard's lifecycle; acknowledgement defines when Elasticsearch confirms writes under its replication and durability policy; refresh determines when search sees changes. Understanding each milestone separately and testing failure windows helps applications prevent data loss, duplicate events, and wrong conclusions after request timeouts.

## 27. References

- [Translog settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog)
- [Reading and writing documents](https://www.elastic.co/docs/deploy-manage/distributed-architecture/reading-and-writing-documents)
- [The refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [Flush API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-flush)
- [Index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [Create API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-create)
- [Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [Index settings API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-put-settings)
