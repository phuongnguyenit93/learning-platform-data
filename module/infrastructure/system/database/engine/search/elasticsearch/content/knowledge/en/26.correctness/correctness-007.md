# Replica Promotion, Primary Term, and Recovery After Node Failure

## 1. The Correctness Problem When a Data Node Fails

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch distributes documents across primary and replica shards to scale storage and search while maintaining availability. When a data node stops unexpectedly, the shard copies on that node can no longer serve requests. The cluster must decide which copy may continue as primary, how to handle in-flight write operations, and how to rebuild replicas to restore redundancy.

This is not merely a role-switching exercise. If an outdated copy is mistakenly chosen as primary, recent write operations can be lost or overwritten. If the old node rejoins after the cluster has promoted another replica, the two copies must not freely continue accepting writes as two independent primaries. Elasticsearch uses the cluster state, in-sync allocation IDs, primary terms, sequence numbers, and checkpoints to govern write authority and per-shard history.

This lesson explains the process from the moment a node leaves the cluster to replica promotion, shard recovery, and returning a new replica to an in-sync state.

After completing this lesson, you will be able to:

1. Distinguish primary shards, replica shards, and shard allocations.
2. Explain in-sync allocation IDs and why they determine which copy can be promoted.
3. Describe primary promotion and the role of the primary term.
4. Distinguish sequence numbers, local checkpoints, and global checkpoints.
5. Understand how Elasticsearch handles in-flight writes when a primary or replica fails.
6. Distinguish `wait_for_active_shards` from replication acknowledgment.
7. Describe peer recovery via operation-based and file-based recovery.
8. Explain delayed allocation, allocation awareness, and conditions that block shard recovery.
9. Use Cluster Health, CAT Shards, Allocation Explain, and Recovery APIs for investigation.
10. Establish safe procedures for primary loss, replica loss, or total loss of in-sync copies.

## 2. Primary and Replica Within a Shard Group

### 2.1. Each Shard Has One Active Primary Holding Write Authority

An index is split into primary shards. Each primary shard can have zero or more replica copies. Copies belonging to the same shard group hold the same logical document history, even though Lucene segments and files on individual nodes may differ due to independent merges.

- **Primary shard**: receives write operations first, assigns sequence numbers, and coordinates operation replication.
- **Replica shard**: receives operations from the primary, applies the same history, and can serve search/read requests.
- **Shard copy**: a physical copy of a shard on a node.
- **Shard allocation**: the decision of which node holds a shard copy and whether it serves as primary or replica.

Elasticsearch never places a primary and replica of the same shard on the same node. This prevents a single node failure from wiping out all copies of that shard.

Example of an index with one primary and two replicas:

```mermaid
flowchart LR
    subgraph N1["Data node A"]
      P["Shard 0 · Primary"]
    end
    subgraph N2["Data node B"]
      R1["Shard 0 · Replica 1"]
    end
    subgraph N3["Data node C"]
      R2["Shard 0 · Replica 2"]
    end
    P -->|"replicate operations"| R1
    P -->|"replicate operations"| R2
```

When the primary receives an operation, it assigns a sequence number and forwards the operation to the replicas participating in the replication group. Replicas do not invent an independent write history. The primary is the coordinator for the shard group.

### 2.2. Role of the Master Node

Master-eligible nodes participate in electing an elected master. The elected master manages the cluster state, including node membership, shard routing, primary/replica assignments, and metadata such as primary terms and in-sync allocation IDs.

When a data node leaves the cluster:

1. The cluster detects that the node is no longer participating.
2. The elected master updates the cluster state and marks shard copies on that node as no longer active.
3. For shards whose primary was lost, the master selects an eligible replica to promote if an in-sync copy exists.
4. For lost replicas, the master may delay creating replacement replicas for a configured period.
5. When the node returns or a new node joins, shard allocation and recovery proceed.

Master election and primary promotion are distinct events. If a master node fails while the data node holding a primary shard remains healthy, the cluster can elect a new master without changing that shard's primary. The primary term increments only when a primary shard is reassigned/promoted according to Elasticsearch rules.

### 2.3. Cluster Health After an Incident

| Health | Shard state | Meaning |
| --- | --- | --- |
| `green` | All primaries and replicas are assigned | The cluster has all configured copies. |
| `yellow` | All primaries are assigned, some replicas are unassigned | Primary data remains servable, but fault tolerance is reduced. |
| `red` | At least one primary is unassigned | Part of the data is unavailable for certain read/write operations. |

`yellow` does not mean documents were lost. It indicates the cluster currently lacks the full configured number of shard copies. `red` means at least one primary shard is inactive; search and indexing on affected shards may fail.

## 3. In-Sync Allocation IDs: Safety Precondition for Promotion

### 3.1. Allocation IDs Identify Each Shard Copy

Each shard copy has its own allocation ID. The elected master maintains the set of **in-sync allocation IDs** in the cluster state for every shard. This set represents the shard copies considered eligible to continue the shard's write history.

In-sync allocation IDs are internal metadata managed by Elasticsearch. Operators must never manually edit this list to force a node to become primary.

When the master needs to assign a shard copy as primary using existing data on disk, it checks whether that copy's allocation ID is in the current in-sync set. This prevents an outdated copy—previously removed from the in-sync set—from becoming primary merely because its node came back online.

### 3.2. Why Must Stale Copies Be Marked Out of Sync?

Suppose a shard has its primary on node A and replica on node B, both in-sync. Node A fails; B is promoted to primary and continues accepting writes. Data on node A's disk is now missing operations written after A left the cluster.

If A returns and were allowed to become primary solely because it has a valid shard store, recent operations written on B could vanish from the shard history. Therefore, Elasticsearch uses the cluster state to track which copies remain in the in-sync set; an invalid stale copy must recover from the current primary before serving again as a replica.

### 3.3. Safe Promotion Scenario

Suppose:

| Moment | Node A | Node B | Primary term |
| --- | --- | --- | --- |
| Normal | Primary, in-sync | Replica, in-sync | 7 |
| A leaves cluster | Unavailable | Active replica | 7 |
| B is promoted | Unavailable | New primary | 8 |
| A returns | Stale copy, needs recovery | Current primary | 8 |
| Recovery finishes | New replica, in-sync | Primary | 8 |

Numbers are illustrative only. The primary term is a monotonically increasing per-shard number, not a cluster-wide or index-wide version.

### 3.4. When No In-Sync Copy Remains

If all nodes holding in-sync copies of a shard are lost, Elasticsearch cannot safely pick an old or empty copy as primary while preserving write history. The shard can remain unassigned with allocation status `no_valid_shard_copy`.

Options:

1. Recover a node that held an in-sync copy and let Elasticsearch inspect the shard store.
2. If the node cannot return, restore the index from an appropriate snapshot.
3. Only after accepting the risk of data loss, consider force-allocating a stale primary.
4. Allocating an empty primary is a last resort, as it initializes an empty shard and discards the old shard's data.

Never mechanically run `allocate_stale_primary` or `allocate_empty_primary` just to fix `red` status. Both commands can cause data loss and require explicit `accept_data_loss` confirmation.

## 4. Primary Promotion and Primary Term

### 4.1. Primary Term Is the Shard's Write-Authority Generation

**Primary term** is the generation number of the primary shard. When a primary is assigned after a full cluster restart or a replica is promoted to primary, the shard's term increments. Every operation processed by a primary is tagged with the primary term at the time it executed.

Primary terms distinguish operations from an old primary versus the current primary. When a replica is promoted, the new term is higher than the old term. This prevents stale operations from a previous primary from overwriting newer history.

Primary terms:

- Are tracked in index/cluster state metadata.
- Increment per shard when a primary is assigned/promoted.
- Are returned in certain write/get API responses under `_primary_term`.
- Are used alongside sequence numbers for optimistic concurrency control.
- Are neither document versions nor sequence numbers.

### 4.2. Sequence Numbers Locate Operations in Shard History

Every index, update, or delete operation is assigned a sequence number by the primary shard. Sequence numbers advance along the shard's operation history, enabling Elasticsearch to identify newer operations and synchronize replicas.

Example response of an index command:

```http
PUT /products/_doc/p-100
{
  "name": "Mechanical keyboard",
  "price": 120
}
```

Response may include:

```json
{
  "_index": "products",
  "_id": "p-100",
  "_version": 1,
  "_seq_no": 42,
  "_primary_term": 3,
  "result": "created",
  "_shards": {
    "total": 2,
    "successful": 2,
    "failed": 0
  }
}
```

`42` and `3` are illustrative examples, not fixed values. The sequence number identifies the operation's position in history; the primary term identifies the primary generation that created the operation.

### 4.3. Comparing Primary Term, Sequence Number, and Document Version

| Concept | Scope | Purpose |
| --- | --- | --- |
| Primary term | One shard | Distinguishes primary generations and operations created by each generation. |
| Sequence number | One shard's operation history | Orders operations and synchronizes shard copies. |
| `_version` | One document | Internal document versioning across edits/deletes. |
| Allocation ID | One shard copy | Identifies a shard copy and tracks membership in the in-sync set. |

Do not compare `_version` across two different documents to infer shard operation ordering. Likewise, do not treat primary term as an index-wide version number.

### 4.4. Optimistic Concurrency Control

Clients can read a document, capture `_seq_no` and `_primary_term`, and send an update that succeeds only if the document has not changed since that read:

```http
GET /products/_doc/p-100
```

Suppose the response returns `_seq_no: 42` and `_primary_term: 3`. The client sends:

```http
PUT /products/_doc/p-100?if_seq_no=42&if_primary_term=3
{
  "name": "Mechanical keyboard",
  "price": 110,
  "status": "discounted"
}
```

If the document was updated by another client, the old condition pair no longer matches and Elasticsearch returns `409 version_conflict_engine_exception`. The client must re-read the document and decide how to merge changes.

When search needs this metadata, add `seq_no_primary_term=true` so each hit returns sequence number and primary term:

```http
GET /products/_search?seq_no_primary_term=true
{
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

Optimistic concurrency control does not replace replication. It protects a client's update from overwriting a newer version of the document.

## 5. Local Checkpoint and Global Checkpoint

### 5.1. Local Checkpoint

Operations on a shard receive sequence numbers. Because requests execute concurrently, operations can complete out of sequence-number order. Therefore, knowing only the highest sequence number seen is insufficient to conclude all prior history has been applied.

**Local checkpoint** is the highest sequence number for which a shard copy has completely processed all operations with sequence numbers less than or equal to it. If a copy has processed operations 10, 11, and 13 while 12 is still missing, the local checkpoint remains 11 even though the max sequence number seen is 13.

### 5.2. Global Checkpoint

**Global checkpoint** is the sequence number boundary through which all shard copies currently in the replication group have completely processed operations. The primary tracks each copy's local checkpoint to advance the global checkpoint.

The global checkpoint tells Elasticsearch which portion of history is confirmed across active in-sync shard copies and which portion might still be missing on a copy. Operations newer than the global checkpoint may need to be replayed or reconciled when a shard copy recovers from a failure.

Illustrative example:

| Shard copy | Local checkpoint |
| --- | ---: |
| Primary A | 105 |
| Replica B | 103 |
| Replica C | 104 |
| Global checkpoint | 103 |

Here, every copy has processed contiguously up through sequence number 103. The primary has moved further ahead, yet cannot advance the global checkpoint past 103 because Replica B has not acknowledged subsequent operations.

### 5.3. Global Checkpoint Is Not Max Sequence Number

Distinguish:

- `max_seq_no`: highest sequence number assigned/observed on a shard copy.
- `local_checkpoint`: contiguous boundary processed by one shard copy.
- `global_checkpoint`: contiguous boundary processed by all copies in the replication group.

An operation with a high sequence number may exist on the primary before all replicas have applied it. Hence, `max_seq_no` is not proof that the operation is safe on every copy.

Operations beyond the global checkpoint may not yet be confirmed across all in-sync shard copies. If the primary fails at this moment, Elasticsearch must reconcile history during promotion/recovery; clients also must not infer the outcome of a timed-out request solely from max sequence numbers.

### 5.4. Checkpoints and Recovery

When a replica rejoins, Elasticsearch compares the replica's history and checkpoint against the current primary. If the missing operations are still retained in replayable history, the system can sync just the missing operations rather than copying all shard data.

If sufficient history cannot be replayed, recovery falls back to file-based syncing. Global checkpoints help determine safe boundaries of operation history; retention leases and soft deletes help preserve needed operations for recovery over an appropriate window.

## 6. Write Operations When a Replica or Primary Fails

### 6.1. Basic Write Flow

A write operation broadly goes through these steps:

1. The coordinating node routes the request to the primary shard.
2. The primary validates the operation, assigns a sequence number, and applies it.
3. The primary sends the operation to the relevant replica shard copies.
4. Replicas apply the operation and report results/checkpoints back to the primary.
5. Elasticsearch aggregates replication results and returns the response to the client.

Actual execution handles retries, concurrency, shard failures, and cluster-state updates. Do not think of sending operations to replicas as a simple per-request synchronous RPC.

### 6.2. Primary Fails Mid-Write

If the primary fails mid-write, the client may receive a timeout or error even though the operation was applied on one or more shard copies. After promotion, operation history and sequence numbers enable Elasticsearch to reconcile shard copy states.

Applications must not assume a timed-out request failed to write. For retryable operations, design business-layer idempotency—such as deterministic document IDs, external event IDs, or state checks before resending.

When retrying document creation with the same ID, use the Create API to avoid overwriting an existing document. For conditional updates, use optimistic concurrency control.

### 6.3. Replica Fails Mid-Write

The primary can continue serving when a replica fails, after the cluster updates the replication group state and removes the failed copy from the in-sync set per Elasticsearch's mechanism. That replica must later recover from the current primary before rejoining the in-sync set.

Write responses include `_shards` reporting successful and failed shard copies. Read `successful`, `failed`, and `failures`; checking only HTTP status can miss important replication signals.

### 6.4. `wait_for_active_shards` Does Not Guarantee Final Replication

`wait_for_active_shards` specifies how many shard copies must be active before a write starts:

| Value | Meaning |
| --- | --- |
| `1` (default) | Only the primary must be active before starting. |
| `2` | Primary and at least one replica must be active before starting. |
| `all` | All configured shard copies must be active before starting. |

Example:

```http
PUT /orders/_doc/order-500?wait_for_active_shards=all
{
  "status": "paid",
  "amount": 125.5
}
```

Setting `wait_for_active_shards=all` makes the request wait if not enough shard copies are active. But this condition is checked before the operation begins; a replica can still fail while replication is underway. The `_shards` section of the response reports how many copies actually succeeded or failed.

Therefore:

- `wait_for_active_shards` is an availability precondition before writing.
- `_shards` is the replication outcome of the operation.
- Primary terms and sequence numbers preserve correct operation history.
- Replica count does not replace snapshot backups.

## 7. Peer Recovery: Bringing a Shard Copy Back In-Sync

### 7.1. When Does Peer Recovery Run?

Peer recovery syncs data from the current primary shard to a new or existing shard copy. Elasticsearch runs peer recovery automatically when:

- Rebuilding a shard copy lost after a node failure.
- Creating a new replica.
- Relocating a shard copy to another node for rebalancing or to satisfy allocation settings.

The recovery source is the current primary shard. Target replicas do not arbitrarily pull data from another copy to establish new history.

### 7.2. Operation-Based Recovery

If the primary still retains the needed operation history and the target can align checkpoints, Elasticsearch can replay missing operations. This avoids transferring entire Lucene segments when most data on the target is already intact.

Soft deletes and retention leases keep operation history around for a window to support such recovery flows. Whether operation-based recovery can be used depends on shard state, retained history, and source/target alignment.

### 7.3. File-Based Recovery

If retained operation history is insufficient for the target to catch up to the primary, Elasticsearch must sync files from the primary. Shard copies are independent Lucene indices; their segment files can differ due to merges even when logical documents are identical.

File-based recovery may include:

1. Comparing file lists between source and target.
2. Transferring needed files to the target.
3. Verifying index files.
4. Syncing and replaying any remaining translog operations.
5. Completing recovery and transitioning the shard copy to `started`/in-sync.

Actual recovery may combine methods suitable to existing data. Do not assume every recovery copies the entire shard or solely replays operations.

### 7.4. Monitoring Recovery Progress

List active and completed recoveries:

```http
GET /_cat/recovery?v=true&active_only=true
```

View detailed recovery status for an index:

```http
GET /orders/_recovery?human=true&detailed=true
```

Useful fields (depending on API/version):

- `type`: recovery source, such as `peer` or `snapshot`.
- `stage`: recovery phase.
- `source` and `target`: participating nodes.
- `files`: files needed/copied.
- `translog`: operations needed/replayed.
- `bytes`: bytes transferred.
- `time`: recovery duration.

Recovery runs in the background. While recovery proceeds, the cluster continues serving search and writes, though CPU, disk I/O, and network bandwidth are shared with normal traffic.

### 7.5. Recovery Bandwidth Limits

`indices.recovery.max_bytes_per_sec` caps total inbound/outbound recovery traffic per node. Current documentation lists a default of `40mb` (40 MiB/s) for most nodes; dedicated cold/frozen nodes have defaults scaled by memory capacity.

Do not blindly raise recovery bandwidth whenever recovery feels slow. Higher transfer rates compete with indexing/search for network, disk, and CPU, potentially destabilizing the cluster. First inspect:

- Disk latency and utilization.
- Network throughput and packet loss.
- Number of concurrent recoveries.
- Shard sizes and volume of files/operations to recover.
- Active ingest/search workloads.

Expert settings such as `indices.recovery.max_concurrent_file_chunks` or `indices.recovery.max_concurrent_operations` should be carefully benchmarked before modification.

## 8. Delayed Allocation When a Node Leaves the Cluster

### 8.1. Why Not Immediately Rebuild Every Replica?

When a node disconnects briefly, Elasticsearch balances two goals:

- Restoring fault tolerance by creating replacement replicas.
- Avoiding heavy shard transfers if the old node had only a brief disconnect and is about to return.

Hence, Elasticsearch supports **delayed allocation** for replica shards left unassigned when a node departs. The current default is one minute via `index.unassigned.node_left.delayed_timeout`.

Important distinction: delayed allocation only delays creating replacement replicas. It does NOT delay promoting an in-sync replica to primary when the current primary is lost.

### 8.2. Timeline When a Primary Node Leaves the Cluster

Suppose primary shard is on node A and replica is on node B:

1. Node A leaves the cluster.
2. The elected master detects A is no longer active.
3. The replica on B is promoted to primary if it is an in-sync copy.
4. The lost copy from A is marked unassigned.
5. Elasticsearch waits through the delayed allocation period before building a replacement replica elsewhere.
6. If A returns before the timeout expires, A's existing shard copy can be reused and synced to the current state.
7. If A does not return in time, the cluster begins recovering a new replica on an eligible node.

During the wait window, the cluster is typically `yellow` because primaries are active while replicas are missing.

### 8.3. Configuring Delayed Timeout

Inspect the index setting:

```http
GET /orders/_settings?flat_settings=true&include_defaults=true
```

Set the wait timeout for an index:

```http
PUT /orders/_settings
{
  "index.unassigned.node_left.delayed_timeout": "5m"
}
```

This setting is dynamic. Increase it only when nodes experience frequent short-lived disconnects and immediate shard rebuilds generate excessive network/disk traffic. If a node is permanently removed, a long delay merely keeps the cluster `yellow` longer.

Do not confuse delayed allocation with delayed primary promotion. If a primary shard fails and an in-sync replica exists, the replica is promoted as soon as the cluster state updates.

### 8.4. When the Old Node Returns

The returning node does not automatically reclaim the primary role just because its data directory still exists. The cluster verifies routing metadata, allocation IDs, and shard history. If the old copy is no longer in-sync, Elasticsearch recovers it from the current primary.

If the old node's shard copy remains compatible and no replacement copy has been built yet, Elasticsearch can leverage existing files to reduce transfer volume. If data is stale, peer recovery brings it in line with the primary's history.

## 9. Diagnosing Shards After a Node Failure

### 9.1. Start with Cluster Health

```http
GET /_cluster/health?filter_path=status,*_shards,delayed_unassigned_shards
```

Check:

- `status`: `green`, `yellow`, or `red`.
- `active_primary_shards`: active primaries.
- `active_shards`: total active shard copies.
- `unassigned_shards`: unassigned shards.
- `delayed_unassigned_shards`: shards waiting on delayed allocation.
- `initializing_shards` and `relocating_shards`: recovery/relocation progress.

Cluster health gives an overall impact summary, but does not fully explain why a shard remains unassigned.

### 9.2. Identify Which Shards Are Unassigned

```http
GET /_cat/shards?v=true&h=index,shard,prirep,state,node,unassigned.reason&s=state
```

Key columns:

| Column | Meaning |
| --- | --- |
| `index` | Index containing the shard. |
| `shard` | Shard number. |
| `prirep` | `p` for primary, `r` for replica. |
| `state` | `STARTED`, `INITIALIZING`, `RELOCATING`, or `UNASSIGNED`. |
| `node` | Node currently holding the shard copy. |
| `unassigned.reason` | Reason the shard became unassigned, e.g., `NODE_LEFT` or `ALLOCATION_FAILED`. |

If a primary is unassigned, that shard's data cannot serve normally. If only replicas are unassigned, the primary still serves, but fault tolerance is reduced.

### 9.3. Use Cluster Allocation Explain

This API explains why a shard is or is not assigned:

```http
GET /_cluster/allocation/explain
{
  "index": "orders",
  "shard": 0,
  "primary": false
}
```

For a primary, set `primary` to `true`. The response reports:

- `can_allocate`: `yes`, `no`, `throttled`, `allocation_delayed`, or `no_valid_shard_copy`.
- `allocate_explanation`: high-level explanation.
- `unassigned_info`: reason and timestamp when the shard became unassigned.
- `node_allocation_decisions`: per-node decisions.
- `deciders`: specific rules that accepted/rejected nodes, such as disk thresholds, filters, awareness, or max retries.

Allocation Explain requires appropriate cluster privileges, typically including `monitor` and `manage`. Grant permissions according to operational need rather than using superuser credentials in routine applications.

### 9.4. Inspect Allocation Settings and Disk

```http
GET /_cluster/settings?flat_settings=true&include_defaults=true
GET /orders/_settings?flat_settings=true&include_defaults=true
GET /_cat/allocation?v=true&h=node,shards,disk.*
```

Common causes:

- Not enough data nodes in the tier to place primary and replica on separate nodes.
- Allocation filtering or awareness requires a node/zone that no longer exists.
- Disk watermarks block nodes from accepting new shards.
- Node hit shard count or recovery concurrency limits.
- Shard recovery repeatedly fails due to files, plugins, analyzers, or corrupted data.
- Index is closed or has conflicting allocation settings.

Do not raise disk watermarks to force shard allocation when disks are full. Free or expand storage capacity first, then re-evaluate allocation decisions.

### 9.5. Monitor Recovery

```http
GET /_cat/recovery?v=true&active_only=true
GET /orders/_recovery?human=true&detailed=true
```

If recovery stalls, inspect `stage`, file counts, bytes, translog operations, and elapsed time. Distinguish recovery waiting on allocation/throttling from recovery actively failing.

## 10. Safe Shard Recovery

### 10.1. Fix the Root Cause Before Forcing Allocation

Recommended investigation flow:

1. Identify whether a primary or replica is unassigned.
2. Check if the departed node is restarting or experiencing a transient network partition.
3. Verify whether any in-sync copy is still running.
4. Run Allocation Explain to identify the decider blocking allocation.
5. Fix the root cause: node health, disk, network, allocation filter, awareness, or plugin/configuration.
6. Monitor automatic recovery.
7. Retry allocation only after the root cause is fixed.

### 10.2. Retry Allocation After Fixing Errors

Elasticsearch caps consecutive retries for a failed shard allocation. The current default is 5 via `index.allocation.max_retries`. Once exceeded, the cluster stops retrying to avoid infinite loops.

After resolving the root cause, trigger a retry:

```http
POST /_cluster/reroute?retry_failed=true
```

This API requires cluster admin privileges. Run it only after reading Allocation Explain and confirming the cause is fixed; otherwise the shard will fail again.

### 10.3. When No In-Sync Copy Exists: Prefer Snapshots

If Allocation Explain reports `no_valid_shard_copy`, verify whether every node that might hold an in-sync copy has rejoined the cluster. An offline node may still hold the needed data.

If no in-sync copy can be recovered:

1. Locate the most recent snapshot containing the index/shard.
2. Check snapshot repository and snapshot status.
3. Restore to the target index following a tested procedure.
4. Verify mappings, settings, aliases, and document counts after restore.

Snapshots are backups independent of replicas. Replicas protect against certain node failures; snapshots recover from logical errors, accidental deletes, corruption, or losing all shard copies.

### 10.4. Force Allocate Stale Primary

If no in-sync copy remains and no snapshot is available or usable, you may consider force-allocating a stale primary. This selects an outdated shard store and accepts losing operations that copy never received:

```http
POST /_cluster/reroute
{
  "commands": [
    {
      "allocate_stale_primary": {
        "index": "orders",
        "shard": 0,
        "node": "data-node-2",
        "accept_data_loss": true
      }
    }
  ]
}
```

This is a syntax illustration to understand the API, not a command to run in routine labs. Perform it only after confirming neither in-sync copies nor snapshots can be recovered, carefully verifying the chosen shard/node, and obtaining data-owner approval for data loss.

### 10.5. Allocate Empty Primary

Allocate empty primary creates a blank primary shard when no recoverable copy exists:

```http
POST /_cluster/reroute
{
  "commands": [
    {
      "allocate_empty_primary": {
        "index": "orders",
        "shard": 0,
        "node": "data-node-2",
        "accept_data_loss": true
      }
    }
  ]
}
```

This erases all prior data in that shard. Use it only when the business accepts an empty shard and has a plan to re-ingest from an authoritative source. Never run it just to turn a cluster from red to green cosmetically.

### 10.6. Never Manually Delete Shard Data Directories

Do not manually delete shard directories, Lucene files, or translogs to force Elasticsearch to rebuild a new replica. That can destroy the sole remaining copy holding recoverable data. Always use supported allocation/recovery APIs and snapshot restores.

## 11. REST API Lab: Observing Replica Promotion

This lab requires a test cluster with at least three data nodes so primary and replica sit on different nodes, leaving a third node for replacement replica creation. Do not perform node-stopping steps on production.

### Step 1 — Check Cluster and Nodes

```http
GET /
GET /_cluster/health
GET /_cat/nodes?v=true&h=name,ip,node.role
```

Confirm the cluster is `green`, has at least three data nodes, and has no pre-existing allocation issues. Record node names to track which holds the primary and which holds the replica.

### Step 2 — Create an Index with One Replica

Create the index only if the lab name does not already exist. If it does, pick another name and use it consistently across all requests.

```http
PUT /replica_promotion_lab_007?wait_for_active_shards=all
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 1,
    "index.write.wait_for_active_shards": "all",
    "index.unassigned.node_left.delayed_timeout": "1m"
  },
  "mappings": {
    "properties": {
      "event_id": {
        "type": "keyword"
      },
      "message": {
        "type": "text"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Wait until both primary and replica are active. Then check allocation:

```http
GET /_cat/shards/replica_promotion_lab_007?v=true&h=index,shard,prirep,state,node
```

Note which node holds the primary and which holds the replica. The two shard copies must reside on different nodes.

### Step 3 — Index a Document and Record Sequence Number / Term

```http
PUT /replica_promotion_lab_007/_doc/event-1?wait_for_active_shards=all&refresh=wait_for
{
  "event_id": "event-1",
  "message": "Write before node failure",
  "created_at": "2026-11-29T10:00:00Z"
}
```

Save `_seq_no`, `_primary_term`, and `_shards` from the response. Read the document back:

```http
GET /replica_promotion_lab_007/_doc/event-1
```

Also check shard allocation to identify the current primary node. Do not infer a shard's current primary term solely from an old document; `_primary_term` on a GET document reflects the latest operation that modified that document.

### Step 4 — Simulate Primary Node Loss

Use your lab environment tooling to stop the exact data node holding the primary. Stop only the lab node identified in Step 3. Do not delete its data path and do not simultaneously stop the node holding the replica.

Wait for the cluster to detect the departure, then inspect:

```http
GET /_cluster/health?level=shards
GET /_cat/shards/replica_promotion_lab_007?v=true&h=index,shard,prirep,state,node,unassigned.reason
```

Expected outcome:

- The replica on the surviving node is promoted to primary.
- The shard's primary term increments.
- The lost copy on the stopped node transitions to unassigned.
- The cluster may be `yellow` while waiting on delayed allocation.

### Step 5 — Write an Operation After Promotion

While only the primary is active, index a new document requiring only the primary:

```http
PUT /replica_promotion_lab_007/_doc/event-2?wait_for_active_shards=1&refresh=wait_for
{
  "event_id": "event-2",
  "message": "Write after replica promotion",
  "created_at": "2026-11-29T10:05:00Z"
}
```

Compare `_primary_term` in the response against the term saved in Step 3. The new operation must carry the new primary term. Read both documents back to verify the current primary serves the data:

```http
GET /replica_promotion_lab_007/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "event_id": "asc"
    }
  ]
}
```

While the index has only one active shard copy, a request requiring `wait_for_active_shards=all` will wait or time out because the replica has not yet recovered. Contrast this with `wait_for_active_shards=1`.

### Step 6 — Test Optimistic Concurrency Control

After promotion, read `event-1` to get the current sequence number and primary term of that specific document:

```http
GET /replica_promotion_lab_007/_doc/event-1
```

Use the returned values in a conditional update. Note that `_primary_term` returned by GET is the term of the last operation that modified the document; if the document was not modified after promotion, it may still be the old term. This is the correct behavior for optimistic concurrency control:

```http
POST /replica_promotion_lab_007/_update/event-1?if_seq_no=42&if_primary_term=2
{
  "doc": {
    "message": "Updated by the promoted primary"
  }
}
```

Replace `42` and `2` with the actual values from your lab GET response. Once the update succeeds, try resending the exact old condition pair. The second request must conflict because the document changed after the prior read.

### Step 7 — Restart the Old Node and Observe Recovery

Use your lab tooling to restart the stopped node. Monitor:

```http
GET /_cluster/health?level=shards
GET /_cat/shards/replica_promotion_lab_007?v=true&h=index,shard,prirep,state,node,unassigned.reason
GET /_cat/recovery?v=true&active_only=true
GET /replica_promotion_lab_007/_recovery?human=true&detailed=true
```

The old node must not automatically reclaim the primary role. Its shard copy must sync with the current primary and become an in-sync replica. Once recovery finishes, the cluster returns to `green` if all configured shard copies are active.

### Step 8 — Verify Data and Clean Up Lab

Re-read `event-1` and `event-2`, verifying the updated content and their corresponding sequence numbers and primary terms.

Delete the index only after confirming it is the exact lab index:

```http
DELETE /replica_promotion_lab_007
```

Do not delete node data directories or shard files to wrap up the lab.

## 12. Common Errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Cluster `yellow` after node leaves | Replica copy lost and delayed/unassigned | Check `delayed_unassigned_shards`, node recovery, and allocation explain. |
| Cluster `red` after node leaves | Primary has no in-sync copy eligible for promotion | Check all nodes holding shard copies; restore from snapshot if no in-sync copy can return. |
| Replica remains unassigned after timeout | Disk watermark, allocation filter, awareness, missing node, or recovery failure | Read Allocation Explain and fix the blocking decider. |
| Node still has data on disk yet cluster will not promote it | Its allocation ID is no longer in the in-sync set | Do not edit cluster metadata manually; recover an in-sync copy or restore snapshot. |
| Cluster `green` yet a timed-out operation is missing | Client failed to handle ambiguous request outcome/idempotency | Check document by ID/event ID and design safe retries. |

## 13. Post-Node-Failure Operational Checklist

### Correctness and Promotion

1. Did the lost primary have an active in-sync replica to promote?
2. Did the shard's primary term increment after promotion?
3. Did any old copy rejoin that is no longer in-sync?
4. Do new operations carry valid sequence numbers and primary terms?
5. Do clients handle timeouts/unknown outcomes with idempotent retries?
6. Do conditional updates use the right `if_seq_no` and `if_primary_term`?

### Allocation and Recovery

1. Is cluster health `green`, `yellow`, or `red`?
2. Are any primary or replica shards unassigned?
3. Is delayed allocation waiting for the old node to return?
4. Does Allocation Explain pinpoint any blocking decider?
5. Are disk watermarks, allocation awareness/filters, and tier capacities appropriate?
6. Is recovery running via operation-based, file-based, or snapshot-based paths?
7. Is recovery throughput impacting search/indexing workloads?
8. After recovery, is the replica back in-sync and has the cluster reached target health?

### Data Recoverability

1. Do critical primary shards have at least one replica?
2. Are replicas placed in separate failure domains (nodes/racks/zones)?
3. Does the snapshot repository have recent backups with tested restores?
4. Does the `no_valid_shard_copy` procedure prioritize node recovery or snapshots?
5. Does force-allocating a stale/empty primary require explicit data-loss sign-off?

## 14. Reinforcement Exercises

1. **Replica promotion:** create an index with one primary and one replica, stop the primary node in a lab cluster, and verify the replica is promoted.
2. **Primary term:** write documents before and after promotion, compare `_primary_term`, and explain why the term changed.
3. **Sequence number:** update a document multiple times, observe `_seq_no`, and explain operation ordering.
4. **Optimistic concurrency:** send two updates with the same `if_seq_no`/`if_primary_term` pair; explain why the second conflicts.
5. **Global checkpoint:** cause a replica to lag behind the primary in a test workload, compare local/global checkpoints, and explain the synchronized operation boundary.
6. **`wait_for_active_shards`:** test values `1` and `all` when a replica is unassigned. Record the difference between the precondition and replication outcome.
7. **Delayed allocation:** adjust `node_left.delayed_timeout` in the lab, observe `delayed_unassigned_shards`, and see what happens when the old node returns.
8. **Peer recovery:** monitor CAT Recovery and the Index Recovery API; identify which files or operations are synced.
9. **Allocation Explain:** create a case where a replica cannot allocate due to insufficient nodes or an allocation filter; find the specific decider and fix the cause.
10. **No valid shard copy:** describe the workflow for recovering the old node, restoring a snapshot, and the last-resort criteria for considering stale/empty primary allocation.
11. **Failure-domain design:** design allocation awareness across three availability zones and explain behavior when one zone is lost.
12. **Incident runbook:** write a node-failure runbook covering detection, promotion, health checks, recovery, data verification, and incident closure.

**Completion criteria:** the learner can explain why only an in-sync copy can be promoted, distinguish primary terms from sequence numbers and checkpoints, monitor recovery and delayed allocation, diagnose unassigned shards with Allocation Explain, and select proper recovery paths without arbitrarily forcing stale data as primary.

## 15. Official References

- [Elastic — Shard allocation, relocation, and recovery](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery)
- [Elastic — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elastic — Index recovery settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/index-recovery-settings)
- [Elastic — Explain the shard allocations API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-allocation-explain)
- [Elastic — Reroute the cluster API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-reroute)
- [Elastic — Red or yellow cluster health status](https://www.elastic.co/docs/troubleshoot/elasticsearch/red-yellow-cluster-status)
- [Elastic — Diagnose unassigned shards](https://www.elastic.co/docs/troubleshoot/elasticsearch/diagnose-unassigned-shards)
- [Elastic — Create a document and wait for active shards](https://www.elastic.co/docs/api/elasticsearch/operation/operation-create)
- [Elastic — Tracking in-sync shard copies](https://www.elastic.co/blog/tracking-in-sync-shard-copies)

Primary promotion, in-sync allocation IDs, primary terms, checkpoints, and recovery work together internally. Exact setting names, API responses, and recovery details may vary across Elasticsearch versions. Always verify documentation for your running version, test procedures on a lab cluster, and maintain verified snapshot restores.
