# Checkpoints, Operation History, and Shard Synchronization

Elasticsearch keeps copies of each shard synchronized using an ordered history of operations. Every write operation on the primary is assigned a **sequence number**; the **primary term** identifies the primary generation that created it. On each shard copy, the **local checkpoint** indicates up to which sequence number all preceding operations have been processed contiguously. The **global checkpoint** represents the boundary processed by every shard copy currently in the in-sync set. Together, these markers enable Elasticsearch to detect lagging copies, select operations to replay, and prevent an outdated copy from becoming primary.

This lesson belongs to the **Correctness** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Its topics span the primary/replica write path, sequence numbers, primary terms, local/global checkpoints, translog, soft deletes, retention leases, peer recovery, and optimistic concurrency control. It also distinguishes durability, refresh, flush, and Lucene commit—related concepts with distinct purposes.

Checkpoints are tracked **per shard**. When an index has multiple primary shards, each shard maintains its own sequence numbers and checkpoints. Never add or compare checkpoints across two different shards as if they shared an index-wide counter.

## 1. Why Operation History and Checkpoints Are Needed

An Elasticsearch index is divided into primary shards, each of which can have one or more replica copies. Copies in the same replication group must maintain identical write histories so any in-sync copy chosen to serve reads or promoted to primary has consistent data.

Simply comparing document counts or segment sizes cannot tell Elasticsearch exactly which operations a copy has processed. For instance, two replicas could have the same document count while one is missing an update and the other is missing a delete; document counts match yet contents diverge.

Elasticsearch tracks history using metadata including:

- `seq_no`: operation order within a single shard's history.
- `primary_term`: primary generation that produced the operation.
- `max_seq_no`: highest sequence number assigned on a shard copy.
- `local_checkpoint`: highest sequence number for which all operations from the start of history through that point have been processed on the shard copy.
- `global_checkpoint`: highest sequence number processed across all shard copies in the in-sync set.
- `history_uuid`: identifier of the shard's operation history, confirming copies refer to the same history.

With these markers, Elasticsearch can identify which replicas are caught up, which portions of history need replaying, and when file-based recovery is required.

## 2. Primary, Replicas, and In-Sync Copies

Each shard replication group has one active primary and zero or more replicas. The primary receives and coordinates index/update/delete operations; replicas maintain copies for fault tolerance and read scaling.

### 2.1. Basic Write Flow

An index operation proceeds through these steps:

1. The coordinating node determines the target shard via routing, usually from `_id`.
2. The request is forwarded to the shard's primary.
3. The primary validates and executes the operation, assigning a sequence number.
4. The primary sends the operation to replicas in the **in-sync set**.
5. Each replica executes the operation on its local copy and responds.
6. The primary acknowledges success only after in-sync copies succeed, or after a failed copy is removed from the in-sync set via cluster coordination.

Diagram:
~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Coordinating node
    participant P as Primary shard
    participant R1 as Replica 1
    participant R2 as Replica 2
    C->>N: Index request
    N->>P: Route to primary
    P->>P: Validate, assign seq_no
    par Replicate in parallel
        P->>R1: Apply operation
        R1-->>P: Ack + local checkpoint
    and
        P->>R2: Apply operation
        R2-->>P: Ack + local checkpoint
    end
    P-->>N: Acknowledge operation
    N-->>C: Success response
~~~

The primary does not send operations to every replica that ever existed. It sends them to shard copies currently recognized as in-sync by the cluster. A disconnected replica can be removed from the in-sync set once the cluster manager confirms the change; Elasticsearch then initializes a replacement replica to restore the desired copy count.

### 2.2. What Is the In-Sync Set?

The in-sync set is the list of allocation IDs of shard copies recognized by the cluster as eligible to participate in a consistent history. The primary must maintain the guarantee that any operation acknowledged to the client has been processed by every copy in this list.

When a replica fails to process an operation, the primary asks the cluster manager to remove that copy from the in-sync set. Only after removal is confirmed can the primary complete the acknowledgement. This prevents Elasticsearch from acknowledging a write while a copy still considered in-sync lacks that write.

### 2.3. What Happens When the Primary Fails?

If the primary fails, the cluster manager can promote an in-sync replica to be the new primary. The promoted replica continues shard history under a new primary term. The old primary is barred from continuing writes as a valid primary; requests coming from a demoted primary are rejected.

If only a primary copy remains with no replicas, the cluster can still accept writes. However, only one physical copy of the data exists; a disk failure or node loss can cause data loss. Replicas improve fault tolerance but do not replace snapshot backups.

## 3. Sequence Number and Primary Term

Every operation that modifies data on a shard is assigned a sequence number by the primary. Sequence numbers increment along the shard's history, establishing operation order even when requests execute concurrently or arrive at replicas out of order.

The primary term is a generation counter for the primary. When a new primary is promoted, the term increments. Combining `seq_no` and `primary_term` distinguishes operations across different primary generations.

### 3.1. Sequence Number

Example of a shard receiving operations:

| Operation | Sequence number |
| --- | ---: |
| Create document A | 40 |
| Update document B | 41 |
| Delete document C | 42 |
| Create document D | 43 |

Sequence numbers are scoped to **one shard**, not a cluster-wide counter. Two operations with `seq_no = 43` on two different shards are not the same operation.

Sequence numbers are issued by the primary. Replicas apply operations carrying that sequence number rather than generating independent sequence numbers for the same operation.

### 3.2. Primary Term

Suppose a primary initially operates under term 5. After the primary node fails, an in-sync replica is promoted and the term increments to 6. New operations coordinated by the new primary carry term 6.

The new term separates the old primary's history from the new primary's history. An isolated old primary may briefly remain running, but replicas reject operations arriving from a demoted primary.

### 3.3. Both Values in the Response

The Index API returns metadata such as:

~~~json
{
  "_index": "orders",
  "_id": "order-100",
  "_version": 3,
  "_seq_no": 43,
  "_primary_term": 6,
  "result": "updated",
  "_shards": {
    "total": 2,
    "successful": 2,
    "failed": 0
  }
}
~~~

- `_seq_no` identifies the operation's position in shard history.
- `_primary_term` identifies the primary generation that created the operation.
- `_version` is document-level versioning metadata; it does not replace sequence number and primary term for optimistic concurrency control.
- `_shards` reports the replication result of the request.

## 4. Local Checkpoint

The local checkpoint is the highest sequence number for which a shard copy has **completely processed every operation from the start of history up through that sequence number**. It is not simply the highest sequence number the copy has ever seen.

### 4.1. Why Must Checkpoints Be Contiguous?

A replica can receive operations concurrently. For example, a replica processes sequence numbers 51, 52, and 54, but has not yet received or completed 53. `max_seq_no` may be 54, yet `local_checkpoint` stays at 52 because a gap remains in history.

Once operation 53 finishes, the local checkpoint jumps from 52 to 54.

Example:

| Time | Processed `seq_no`s | `max_seq_no` | `local_checkpoint` |
| --- | --- | ---: | ---: |
| T0 | 50, 51, 52 | 52 | 52 |
| T1 | 50, 51, 52, 54 | 54 | 52 |
| T2 | 50, 51, 52, 53, 54 | 54 | 54 |

Local checkpoint expresses continuity of history, not merely the latest operation that arrived.

### 4.2. Example Across Primary and Replicas

Suppose a primary and two replicas have the following state:

| Shard copy | `max_seq_no` | `local_checkpoint` | Interpretation |
| --- | ---: | ---: | --- |
| Primary | 108 | 108 | Contiguously processed through 108 |
| Replica A | 108 | 108 | Caught up with primary |
| Replica B | 108 | 106 | Has seen 108 but is still missing operation 107 |

Replica B has `max_seq_no` equal to the primary yet still lags behind because its local checkpoint is lower. This is why comparing `max_seq_no` alone is insufficient to assess synchronization.

### 4.3. Checkpoints Are Not Refreshes

Local checkpoints track operations processed in shard history. They do not indicate whether documents are searchable via the Search API. Search visibility depends on refresh. An operation can be processed and advance the checkpoint while still absent from search responses until the next refresh.

## 5. Global Checkpoint

The global checkpoint is the highest sequence number that **every shard copy in the in-sync set** has completely processed. The primary computes this marker from the local checkpoints of in-sync copies and propagates it to replicas.

If the local checkpoints of in-sync copies are 108, 108, and 106, the global checkpoint cannot exceed 106.

### 5.1. Global Checkpoint Calculation Example

| Shard copy | `local_checkpoint` |
| --- | ---: |
| Primary | 108 |
| Replica A | 108 |
| Replica B | 106 |
| Global checkpoint | **106** |

Once Replica B finishes all missing operations and raises its local checkpoint to 108, the global checkpoint can advance to 108.

### 5.2. Significance of the Global Checkpoint

The global checkpoint marks the boundary processed by all active in-sync copies. Operations past this boundary may still be replicating or may require inspection during failover. Operations at or below the boundary have been processed across the entire in-sync set at the time the checkpoint was established.

The global checkpoint helps:

- Identify the portion of history confirmed safe across in-sync copies.
- Bound the operation history needed for replica recovery.
- Track synchronization progress between primary and replicas.
- Support sequence-number-based recovery and replication.

The global checkpoint is **not** a Lucene commit, a refresh checkpoint, or a snapshot backup. It reflects operation-history progress across shard copies.

### 5.3. When a Replica Is Removed from the In-Sync Set

The global checkpoint is computed over the current in-sync set. If a replica cannot keep up and is removed from the in-sync set by the cluster manager, it no longer holds back the global checkpoint. Elasticsearch will then need to build or recover a replica to restore the configured copy count.

Therefore, when examining global checkpoints, view them alongside shard status and allocation. Do not conclude data is lost solely because a replica is temporarily unassigned; check the primary, in-sync copies, and recovery state.

## 6. Operation History, Soft Deletes, and Retention Leases

Elasticsearch needs to retain enough operation history so a lagging replica can catch up without copying all shard data from scratch. This relies on sequence numbers, soft deletes, and retention leases.

### 6.1. Operation History

Operation history is the sequence of operations applied to a shard: index, update, delete, and internal operations needed to preserve history. Each operation carries a sequence number and primary term.

History is not kept forever. Once operations are safe and no consumer still needs to replay them, Elasticsearch can prune older history via retention and merge policies.

### 6.2. Soft Deletes

Soft deletes preserve tombstones of delete/update operations in Lucene history rather than immediately discarding all replication metadata. This lets replicas or followers retrieve missed operations while history remains retained.

In modern Elasticsearch, soft deletes are enabled by default on new indices. They underpin operation-history-based peer recovery and cross-cluster replication. Never disable soft deletes without understanding the features that depend on them.

### 6.3. Retention Leases

A retention lease is a commitment to retain operation history from a given sequence number for a period so a consumer can catch up. Replica recovery and cross-cluster replication use retention leases to prevent merges from purging needed history.

`index.soft_deletes.retention_lease.period` sets the maximum lifetime of a lease before expiration, typically defaulting to 12 hours. This is a lease expiration period, not a document retention policy or translog lifetime.

If a consumer stays offline too long, the lease expires and older history can be pruned during merges. Elasticsearch may then need to fall back to file-based recovery instead of replaying operation history. With cross-cluster replication, if the leader no longer retains needed operations, the follower may need to be recreated per recovery guidelines.

### 6.4. Global Checkpoints and Retention Are Distinct

The global checkpoint identifies operations processed across in-sync copies. A retention lease can require retaining a segment of history so slow replicas or followers can still read it. Thus, an operation below the global checkpoint can still be retained via soft deletes because of an active retention lease.

Do not interpret the global checkpoint as "all older operations have been purged" or retention leases as "all documents are preserved forever." These are operation-history metadata and retention controls, not business-data retention policies.

## 7. Replica Synchronization and Shard Recovery

When a new replica is created, a node rejoins the cluster, or a shard relocates, Elasticsearch must bring the target shard copy into a consistent state with the primary.

There are two primary recovery paths:

1. **Operation-based recovery**: replays operations retained in history starting from where the replica left off.
2. **File-based recovery**: copies required segment/data files from the source shard copy, then catches up on newly arriving operations.

### 7.1. Operation-Based Recovery

When the primary still holds the needed history and the target can establish a continuation point, Elasticsearch sends only the missing operations. This typically transfers far less data when a replica is only briefly behind.

### 7.2. File-Based Recovery

If history is no longer sufficient, Elasticsearch must copy Lucene files from the source shard copy. Once required files are transferred, recovery applies operations that occurred during copying to catch up.

File-based recovery generally transfers more data but still brings the shard copy to the correct state. Speed depends on shard size, disk throughput, network, recovery throttling, and cluster load.

### 7.3. Recovery Is More Than Copying Files

During recovery, Elasticsearch must maintain consistency across:

- Committed Lucene data.
- Operations in the translog.
- Sequence numbers and local checkpoints.
- Global checkpoints.
- History/retention leases when using operation-based recovery.

Once recovery completes, the new shard copy transitions to `started` and can serve search and indexing per its assigned role.

## 8. Translog and Durability

The translog is the transaction log of each shard copy. Index and delete operations are written to the translog so they can be recovered if a process or node fails before they are included in a Lucene commit.

### 8.1. Why Is the Translog Needed?

Lucene commits are relatively expensive operations. Elasticsearch does not perform a Lucene commit for every individual document. The translog logs recent operations so that on node restart, Elasticsearch can replay logged operations not yet captured in the last Lucene commit.

Translog and operation history are related but distinct:

- The translog is a local recovery log for a shard copy.
- Operation history/soft deletes support synchronization and recovery across shard copies.
- Lucene segments/commits are the committed search data structures.

### 8.2. `index.translog.durability`

By default, `index.translog.durability` is `request`:

- Elasticsearch fsyncs and commits the translog for write requests.
- With replication, translog writes are confirmed on the primary and allocated/in-sync replicas along the write path.
- A request is acknowledged only after the required durability and replication conditions finish.

If set to `index.translog.durability: async`, the translog is fsynced periodically every `index.translog.sync_interval` rather than per request. Operations recently acknowledged to the client can be lost if the node or OS crashes before the next sync.

`async` trades durability for higher throughput. Use it only when the business accepts losing a window of recent writes and can rebuild data from another source.

### 8.3. Translog Settings

Inspect configuration:

~~~http
GET /orders/_settings?include_defaults=true&filter_path=*.settings.index.translog.*
~~~

Common settings:

| Setting | Role |
| --- | --- |
| `index.translog.durability` | `request` or `async` |
| `index.translog.sync_interval` | Fsync interval in `async` mode; typically defaults to 5 seconds |
| `index.translog.flush_threshold_size` | Translog size threshold that triggers Elasticsearch to flush |

Do not arbitrarily raise translog thresholds to "retain history longer." Large translogs lengthen recovery times; operation history and retention leases have their own mechanisms.

## 9. Refresh, Flush, Fsync, and Lucene Commit

These operations are frequently confused because all relate to newly written data. They solve different problems.

| Mechanism | Goal | What it does not guarantee |
| --- | --- | --- |
| Refresh | Makes new changes searchable via the Search API | Not a Lucene commit or snapshot |
| Translog fsync | Ensures translog is persisted to storage per durability settings | Does not make documents appear immediately in search |
| Flush | Creates a Lucene commit and starts a new translog generation | Does not replace refresh semantics |
| Lucene commit | Writes a Lucene commit point for segment recovery | Does not equate to snapshot backup |

### 9.1. Refresh

Refresh opens a new reader on processed Lucene data so the Search API sees new documents. Elasticsearch refreshes indices being searched periodically by default; the interval depends on settings and activity.

An index request can use:

~~~http
PUT /orders/_doc/100?refresh=wait_for
Content-Type: application/json

{
  "status": "paid",
  "amount": 250000
}
~~~

`refresh=wait_for` waits for the next refresh to make the document searchable before returning the response. It does not mean the client is requesting a per-request Lucene commit.

### 9.2. Flush

Flush performs a Lucene commit and starts a new translog generation. Elasticsearch flushes automatically using heuristics to bound translog size and recovery replay time. A manual Flush API exists, though applications rarely need to call it:

~~~http
POST /orders/_flush
~~~

Do not call flush after every document. Frequent flushes add I/O and commit overhead without being an optimal way to improve search visibility.

### 9.3. Fsync Translog

Fsync instructs the OS to push translog data to storage according to the durability policy. With `request`, it is part of write acknowledgement. With `async`, fsyncs are batched periodically, creating a data-loss window on crashes.

### 9.4. Three Independent Questions

When verifying a write, separate three questions:

1. **Is it acknowledged and durable?** Check translog durability and the write response.
2. **Is it searchable?** Check refresh semantics.
3. **Have replicas caught up?** Check in-sync copies, checkpoints, and shard state.

A "yes" to one does not automatically imply "yes" to the other two.

## 10. Reading Data and Consistency

Elasticsearch follows a near-real-time search model. A search request can be served by either the primary or an active replica of each shard. Under normal operation, in-sync copies hold identical history aside from operations currently in flight during replication.

### 10.1. Search May See a Write Before Acknowledgement

The primary executes the operation locally before waiting on replicas. A concurrent search hitting the primary can read the document after local execution but before the write response reaches the client. This is a consequence of concurrency, not proof that replicas have synchronized.

### 10.2. Search vs. GET by ID

Search relies on refresh and may not yet show newly written documents. GET by ID is real-time by default and can read recent changes from the shard even before a refresh. The two APIs have different visibility semantics.

### 10.3. Replica Selection

The coordinating node selects one active shard copy for each shard involved in a search. By default, Elasticsearch uses adaptive replica selection to pick the best copy based on load and latency. Searches do not always hit the primary.

### 10.4. Checking Partial Results

Search can return HTTP 200 even when one or more shards failed and the result is only partial. Inspect:

- `timed_out`.
- `_shards.total`.
- `_shards.successful`.
- `_shards.failed`.
- `_shards.failures` array, if present.

If an application requires complete results, checking only HTTP status is insufficient. Handle shard failures according to business policy.

### 10.5. `wait_for_active_shards`

`wait_for_active_shards` specifies how many shard copies must be active before a write operation begins:

~~~http
PUT /orders/_doc/100?wait_for_active_shards=all
Content-Type: application/json

{
  "status": "created"
}
~~~

The default is `1`, meaning the primary must be active. `all` requires the primary and all configured replicas to be active before starting the write; requests can time out if replicas are not yet allocated.

This is a precondition before writing runs. It does not replace replication acknowledgement, translog durability, or refresh. Active-copy checks occur before the operation begins; a replica can still fail immediately after that check, so this setting reduces risk without completely eliminating the chance of writing with fewer copies than expected. If search must see the document right after writing, add appropriate refresh semantics.

### 10.6. Cluster Health

- `green`: all primary and replica shards are allocated.
- `yellow`: all primary shards are allocated, but some replicas are unassigned.
- `red`: at least one primary shard is unassigned.

Yellow does not automatically mean the primary lost data; it indicates the cluster lacks all configured shard copies. Red can leave part of the data unavailable. Always inspect allocation and recovery rather than looking only at health color.

## 11. Optimistic Concurrency Control

Sequence numbers and primary terms are also used to prevent one client from overwriting another client's newer changes. This mechanism is called **optimistic concurrency control (OCC)**.

### 11.1. The Lost Update Problem

Suppose two clients read the same document in `pending` state:

1. Client A reads the document and prepares to change `status` to `paid`.
2. Client B also reads the document and prepares to change `status` to `cancelled`.
3. A writes first.
4. B writes later with stale data and inadvertently overwrites A's change.

Without checking the read version, the later operation can erase the earlier operation's changes.

### 11.2. Reading Sequence Number and Primary Term

The GET API returns `_seq_no` and `_primary_term`:

~~~http
GET /orders/_doc/order-100
~~~

Example response:

~~~json
{
  "_index": "orders",
  "_id": "order-100",
  "_seq_no": 43,
  "_primary_term": 6,
  "found": true,
  "_source": {
    "status": "pending",
    "amount": 250000
  }
}
~~~

The Search API can also return these two fields on each hit using `seq_no_primary_term=true`.

### 11.3. Conditional Writes

The client updates only if the document is still at the sequence number and primary term it read:

~~~http
POST /orders/_update/order-100?if_seq_no=43&if_primary_term=6
Content-Type: application/json

{
  "doc": {
    "status": "paid"
  }
}
~~~

If another client updated the document in the meantime, the sequence number no longer matches and Elasticsearch returns HTTP 409 version conflict. The client must re-read the data, reapply business logic to the new state, and retry within retry limits.

### 11.4. OCC Is Not a Replication Checkpoint

- OCC controls conflicts when multiple clients modify the same document.
- Local/global checkpoints track history progress across shard copies.
- Primary terms protect history when primaries change.
- Refresh determines when the Search API sees changes.

Do not use `_version` or custom timestamps instead of OCC with `if_seq_no` and `if_primary_term` when protecting concurrent updates.

## 12. Observing Checkpoints and Shard State

Elasticsearch provides APIs to inspect sequence numbers, shard state, recovery, and translog. When investigating a slow replica, examine multiple sources together rather than relying on a single number.

### 12.1. CAT Shards

To inspect each shard copy's status:

~~~http
GET /_cat/shards/orders?v&h=index,shard,prirep,state,node,seq_no.max,seq_no.local_checkpoint,seq_no.global_checkpoint
~~~

Key columns:

| Column | Meaning |
| --- | --- |
| `prirep` | `p` for primary, `r` for replica |
| `state` | Shard copy state |
| `node` | Node holding the shard copy |
| `seq_no.max` | Highest sequence number assigned/seen |
| `seq_no.local_checkpoint` | Contiguous marker processed on the shard copy |
| `seq_no.global_checkpoint` | Global marker of the replication group |

CAT APIs are designed for human operators in terminals or Kibana Dev Tools. For applications needing structured data, use the Stats/Recovery APIs instead of parsing CAT output.

### 12.2. Per-Shard Index Stats

~~~http
GET /orders/_stats?level=shards
~~~

The response includes statistics by index, primary/total, and individual shard copies. You can narrow the output:

~~~http
GET /orders/_stats?level=shards&filter_path=indices.*.shards.*.seq_no,indices.*.shards.*.translog
~~~

Compare `seq_no.max`, `local_checkpoint`, and `global_checkpoint` between primary and replicas. Values can shift during active writes; sample again during a quiet window if investigating lag.

### 12.3. Recovery API

~~~http
GET /orders/_recovery?human=true
~~~

This API reports ongoing or most recent recoveries for currently existing shard copies. For data streams, it reports on backing indices. It lets you inspect:

- Recovery type and source/target nodes.
- File bytes recovered.
- Translog operations replayed.
- Recovery duration and status.

Recovery info is not an infinite history; the API reflects only recoveries tracked in cluster state for currently existing shard copies.

### 12.4. CAT Recovery

~~~http
GET /_cat/recovery/orders?v
~~~

CAT recovery is convenient for quickly scanning progress during operations. For monitoring systems or applications, use the structured Recovery API.

### 12.5. Translog Stats

~~~http
GET /_nodes/stats/indices/translog
~~~

Or view index stats:

~~~http
GET /orders/_stats?level=shards
~~~

Monitor translog operations, size, uncommitted operations, and sync times. A large translog increases recovery work; check indexing rate, flushes, disk, and node pressure before adjusting settings.

### 12.6. Cluster Health and Allocation

~~~http
GET /_cluster/health/orders?level=shards
~~~

If a replica is unassigned or recovery is stuck, inspect allocation reasons:

~~~http
POST /_cluster/allocation/explain
Content-Type: application/json

{
  "index": "orders",
  "shard": 0,
  "primary": false
}
~~~

Allocation explain distinguishes missing nodes, disk watermarks, allocation filters, awareness rules, or shard store errors. Never force-allocate a stale copy as primary just to turn the cluster green.

## 13. Analyzing Failure Scenarios

### 13.1. Replica Has `max_seq_no` Equal to Primary but Lower Local Checkpoint

This happens when operations arrive out of order. The replica has seen the newest sequence number, yet an intermediate sequence number is still incomplete. The local checkpoint cannot advance past the gap.

Inspect:

- Primary and replica local checkpoints.
- Global checkpoint.
- Recovery state.
- Indexing/recovery thread pools and network/disk pressure.

Never compare only `max_seq_no`.

### 13.2. Global Checkpoint Stalls

The global checkpoint stalls when an in-sync copy has not finished processing earlier operations. Check whether the replica is `INITIALIZING`, I/O-bound, hitting mapping/operation errors, or experiencing a network partition.

If the replica cannot recover, Elasticsearch may need to remove it from the in-sync set per cluster coordination rules. Do not manually alter allocation metadata or delete shard data paths to force checkpoints forward.

### 13.3. Unassigned Replica and Yellow Cluster

Yellow usually means primaries are active while one or more replicas are unallocated. Check:

1. `GET /_cluster/health/orders?level=shards`.
2. `GET /_cat/shards/orders?v`.
3. `POST /_cluster/allocation/explain` for the unassigned shard.
4. Disk watermarks, node count, allocation awareness, and recovery logs.

If there is only one data node while an index has one replica, the replica cannot be allocated onto the same node as the primary; `yellow` is expected for that setup.

### 13.4. Search Returns HTTP 200 Yet Misses Shard Results

The Search API can return partial results. Check `timed_out`, `_shards.failed`, and `_shards.failures`. If complete results are required by business logic, the application must treat partial responses as incomplete and apply an appropriate retry or failure policy.

### 13.5. Write Acknowledged Yet Search Does Not Find the Document

This is typically the difference between durability and visibility. The write may have been processed and the translog synced, while a refresh has not occurred yet. Use `refresh=wait_for` when waiting for search visibility is required; do not use flush as a substitute for refresh.

### 13.6. Replica Recovery Transfers Large Volumes of Data

If the needed history is no longer available within soft deletes/retention windows, Elasticsearch may fall back to file-based recovery. Inspect the recovery API, shard sizes, retention leases, disk throughput, and network. Do not increase retention leases indefinitely without accounting for disk usage and merge overhead.

### 13.7. HTTP 409 When Using OCC

Another client modified the document after your read. Re-read the document, check whether the change affects your logic, and re-apply the operation against the new state. Never automatically retry with the old `if_seq_no` and `if_primary_term`, as they remain invalid.

## 14. Lab: Observing Sequence Numbers and Checkpoints

This lab creates an index with one primary and one replica. To observe two shard copies across two nodes, the cluster needs at least two data nodes capable of holding two copies. With only one node, the replica remains unassigned and the cluster stays `yellow`; you can set `number_of_replicas: 0` to practice with the primary first.

### Step 1. Create the Index

~~~http
PUT /checkpoint-lab
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "amount": {
        "type": "long"
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
~~~

### Step 2. Index Several Documents

~~~http
POST /checkpoint-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"order-1"}}
{"order_id":"order-1","status":"pending","amount":100000,"updated_at":"2026-11-29T10:00:00Z"}
{"index":{"_id":"order-2"}}
{"order_id":"order-2","status":"paid","amount":250000,"updated_at":"2026-11-29T10:01:00Z"}
{"index":{"_id":"order-3"}}
{"order_id":"order-3","status":"cancelled","amount":75000,"updated_at":"2026-11-29T10:02:00Z"}
~~~

Record `_seq_no` and `_primary_term` from each item's response. Sequence numbers for all three documents belong to the same shard because the lab index has only one primary shard.

### Step 3. Observe Primary and Replica

~~~http
GET /_cat/shards/checkpoint-lab?v&h=index,shard,prirep,state,node,seq_no.max,seq_no.local_checkpoint,seq_no.global_checkpoint
~~~

When both copies have caught up, the local checkpoints of primary and replica generally match, and the global checkpoint does not exceed their common contiguous boundary. New writes can cause metrics to shift between observations.

### Step 4. Inspect Index Stats

~~~http
GET /checkpoint-lab/_stats?level=shards
~~~

Find the `seq_no` and `translog` sections for each shard copy. Compare `max_seq_no`, `local_checkpoint`, and `global_checkpoint`.

### Step 5. Search with Concurrency Metadata

~~~http
GET /checkpoint-lab/_search?seq_no_primary_term=true
Content-Type: application/json

{
  "query": {
    "match_all": {}
  }
}
~~~

Each hit includes `_seq_no` and `_primary_term`. Compare this metadata against the index results from Step 2.

### Step 6. Compare Realtime GET and Search

~~~http
GET /checkpoint-lab/_doc/order-1
~~~

Then search:

~~~http
GET /checkpoint-lab/_search
Content-Type: application/json

{
  "query": {
    "term": {
      "order_id": "order-1"
    }
  }
}
~~~

GET by ID is real-time; Search depends on refresh. Since the lab used `refresh=wait_for`, the documents were made searchable before the bulk request returned.

### Step 7. Observe Recovery and Translog

~~~http
GET /checkpoint-lab/_recovery?human=true
~~~

~~~http
GET /checkpoint-lab/_settings?include_defaults=true&filter_path=*.settings.index.translog.*
~~~

Record recovery type, translog size, and durability setting. Do not alter durability merely for experimentation on clusters holding important data.

### Step 8. Test OCC

Read the document:

~~~http
GET /checkpoint-lab/_doc/order-1
~~~

Capture `_seq_no` and `_primary_term` from the response, then pass them in an update:

~~~http
POST /checkpoint-lab/_update/order-1?if_seq_no=SEQ_NO&if_primary_term=PRIMARY_TERM
Content-Type: application/json

{
  "doc": {
    "status": "paid"
  }
}
~~~

Send the old request again with the same sequence number and primary term. The second request must receive a version conflict because the document changed. Re-read the document, capture the new metadata, and decide the next operation.

### Step 9. Check Shard State Afterward

~~~http
GET /_cluster/health/checkpoint-lab?level=shards
~~~

~~~http
GET /_cat/shards/checkpoint-lab?v
~~~

If the cluster has two data nodes and the replica is active, health will be `green`. If only one node exists, the replica is unassigned and `yellow` is expected for this lab setup.

## 15. Practice Analyzing Synchronization Scenarios

The tables below show hypothetical values to practice reading checkpoints; they are not fixed Elasticsearch outputs.

### Scenario A: Replica Processes All Operations in Order

| Copy | `max_seq_no` | `local_checkpoint` |
| --- | ---: | ---: |
| Primary | 200 | 200 |
| Replica A | 200 | 200 |
| Global checkpoint | — | **200** |

All in-sync copies have contiguously processed through 200. No history gaps exist within that range.

### Scenario B: Replica Receives Operations Out of Order

| Copy | `max_seq_no` | `local_checkpoint` |
| --- | ---: | ---: |
| Primary | 205 | 205 |
| Replica A | 205 | 203 |
| Global checkpoint | — | **203** |

Replica A has seen sequence number 205 but is missing 204. The replica's local checkpoint stays at 203; the global checkpoint cannot exceed 203.

### Scenario C: Replica Removed from the In-Sync Set

| Copy | State | `local_checkpoint` |
| --- | --- | ---: |
| Primary | In-sync | 210 |
| Replica A | In-sync | 210 |
| Replica B | Removed from in-sync set | 190 |
| Global checkpoint | — | **210** |

The global checkpoint is computed over the current in-sync set. Replica B no longer participates once its removal is confirmed by the cluster manager. That replica must recover before returning to an in-sync state.

### Scenario D: Replica Offline Long Enough That History Is Gone

The replica returns after a long outage. If its retention lease expired and needed operations were merged out of history, operation-based recovery may no longer be possible. Elasticsearch will use file-based recovery to sync data from the source shard copy.

## 16. Operational and Optimization Principles

- Keep replica counts aligned with availability requirements and data node count.
- Monitor cluster health, unassigned shards, and recovery state; a slow replica raises write latency because the primary waits for in-sync copies to process operations.
- Keep the default `request` translog durability unless there is an explicit trade-off requirement.
- Use `async` only when the business accepts a write-loss window and can regenerate data.
- Do not manually flush after every write; let Elasticsearch manage flushes.
- Use `refresh=wait_for` for flows requiring immediate search visibility, avoiding forced refreshes under heavy load.
- Monitor local/global checkpoints to spot replica lag, always reading them alongside shard state and recovery metrics.
- Keep mappings consistent across index generations so replicas do not fail while applying operations.
- Never directly modify node data paths or cluster metadata to "fix" checkpoints.
- Use snapshot repositories for backups; replicas and checkpoints do not replace backups.
- Use OCC for documents updated concurrently by multiple clients.
- For cross-cluster replication, monitor follower lag, retention leases, and operation-history retention on the leader.

## 17. Common Mistakes

| Misconception or bad practice | Consequence | Correct understanding / fix |
| --- | --- | --- |
| Treating `max_seq_no` as a contiguous checkpoint | Misses missing intermediate sequence numbers | Compare `local_checkpoint` |
| Treating global checkpoint as primary's `max_seq_no` | Misjudges replication progress | Global checkpoint depends on all in-sync copies |
| Comparing checkpoints across two different shards | Wrong conclusions since each shard has its own history | Compare primary/replicas within the same replication group |
| Treating primary term as document version | Uses wrong metadata for OCC | Pair `if_seq_no` and `if_primary_term` |
| Treating global checkpoint as a Lucene commit | Misunderstands durability and history retention | Distinguish checkpoints from translog and commits |
| Treating refresh as fsync | Confuses search visibility with durability | Refresh opens readers; fsync persists translog to storage |
| Calling flush to make documents searchable immediately | Adds overhead without solving the right problem | Use refresh semantics |
| Assuming HTTP 200 search means all shards succeeded | Silently accepts partial results | Check `_shards.failed` and `timed_out` |
| Treating `wait_for_active_shards=all` as read-after-write | Confuses precondition with refresh | Use refresh when search visibility is needed |
| Disabling soft deletes to save disk space | Breaks history-dependent recovery/CCR | Keep soft deletes enabled by default |
| Increasing retention leases indefinitely | Increases history retention and merge overhead | Size periods according to realistic recovery/follower downtime |
| Retrying OCC with the stale token | Keeps receiving 409 | Re-read and build a new operation from current state |
| Looking only at cluster health color | Misses allocation root causes | Use CAT shards and allocation explain |
| Treating replicas as backups | Loses both primary and replica on storage-domain failure | Create and test scheduled snapshots |

## 18. Correctness Verification Checklist

When designing or investigating replication:

- [ ] Identified the primary shard and replicas belonging to the same replication group.
- [ ] Distinguished `seq_no`, `primary_term`, `max_seq_no`, `local_checkpoint`, and `global_checkpoint`.
- [ ] Compared checkpoints only within the same shard, never across shards.
- [ ] Checked the in-sync set and allocation state.
- [ ] Inspected `_shards` in both write responses and search responses.
- [ ] Checked `timed_out` and partial search failures.
- [ ] Distinguished refresh, translog fsync, flush, and Lucene commits.
- [ ] Understood the impact of `index.translog.durability`.
- [ ] Checked soft deletes and retention leases when recovery requires operation history.
- [ ] Checked the Recovery API if a replica is initializing or recovering.
- [ ] Used OCC for concurrent updates where needed.
- [ ] Understood `wait_for_active_shards` as a pre-write precondition.
- [ ] Used snapshots for backups and disaster recovery.
- [ ] Configured alerts for unassigned shards, recovery duration, and replica lag.

## 19. Self-Check Exercises

1. Why does Elasticsearch need sequence numbers rather than relying solely on document counts to check replicas?
2. Are sequence numbers cluster-wide or per-shard?
3. Under what circumstances does the primary term change?
4. How does `local_checkpoint` differ from `max_seq_no`?
5. Why does a replica's local checkpoint remain at 52 if it received sequence number 54 while still missing 53?
6. Which shard copies determine the global checkpoint?
7. When a replica is removed from the in-sync set, how can the global checkpoint change?
8. Is the global checkpoint equivalent to a Lucene commit?
9. How do soft deletes and retention leases support operation-based recovery?
10. When must Elasticsearch use file-based recovery?
11. What purpose does the translog serve, and how does it differ from operation history?
12. Compare `index.translog.durability=request` vs. `async`.
13. Distinguish refresh, flush, fsync, and Lucene commit.
14. Why might the Search API miss a document even after the write was acknowledged?
15. What does `wait_for_active_shards=all` guarantee and what does it not guarantee?
16. Why can an HTTP 200 search still be a partial result?
17. How does OCC prevent lost updates?
18. When receiving HTTP 409 from OCC, how should a client respond?
19. A replica has `max_seq_no` equal to the primary yet a lower local checkpoint. Which APIs would you inspect?
20. Design a dashboard tracking checkpoint lag, shard recovery, translog, and cluster health for a critical index.

## 20. Summary

Elasticsearch maintains correctness across shard copies using sequence numbers, primary terms, the in-sync set, and checkpoints. Sequence numbers order operations within a shard's history; primary terms identify primary generations. The local checkpoint marks the contiguous boundary processed on a single shard copy, while the global checkpoint marks the boundary processed across all in-sync copies.

Operation history, soft deletes, and retention leases let lagging replicas catch up by replaying operations when sufficient history remains. If history is gone, Elasticsearch falls back to copying data files via file-based recovery. The translog supports local write recovery; default `request` durability fsyncs the translog before acknowledgement. Refresh governs search visibility, flush creates Lucene commits and new translog generations, and snapshots provide true backups.

In operations, always read checkpoints alongside shard status, recovery, and cluster health; inspect partial results; use OCC to prevent lost updates; and never conflate active-shard preconditions, durability, and refresh. Understanding these boundaries helps you diagnose replica lag, failover, and recovery without corrupting data history.

### References

- [Elasticsearch – Reading and writing documents](https://www.elastic.co/docs/deploy-manage/distributed-architecture/reading-and-writing-documents)
- [Elasticsearch – Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elasticsearch – Translog settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog)
- [Elasticsearch – Flush API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-flush)
- [Elasticsearch – Shard allocation, relocation, and recovery](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery)
- [Elasticsearch – Index recovery API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-recovery)
- [Elasticsearch – CAT shards API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-shards)
- [Elasticsearch – History retention settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/history-retention)
- [Elasticsearch – General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules)
- [Elasticsearch – Cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication)
