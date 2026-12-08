# Wait for Active Shards and the Limits of Write Guarantees

## 1. The Problem: When Is a Write Request Considered Ready?

An order-processing application sends an order document to Elasticsearch. The API returns success, yet a shard replica might be restarting or still unassigned. The application needs to understand what that response actually guarantees: the primary received the data, how many copies were ready, whether replicas have finished processing, and whether the document is immediately searchable.

Elasticsearch provides the `wait_for_active_shards` parameter to control how many shard copies must be active before a write operation begins. This parameter raises the availability threshold required prior to the operation, but it is not a promise that every configured copy will always succeed or that data cannot be lost under any failure.

To understand its limits accurately, distinguish four concepts:

- **Active shard copies**: the number of primary/replica copies that are active before the write operation starts.
- **Write acknowledgement**: the point at which Elasticsearch confirms the write operation has completed according to the replication model.
- **Translog durability**: the point at which the operation is fsynced and committed to the transaction log on the relevant shard copies.
- **Search visibility**: the point at which the document appears in search results after a refresh.

This lesson belongs to the **Correctness** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers full-text document indexing and search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backup, and Java or Spring Data Elasticsearch integration. This topic helps applications accurately interpret write responses in a distributed environment, especially when nodes or shards fail.

After completing this lesson, you will be able to configure `wait_for_active_shards`, explain primary/replica ordering, read the `_shards` section of a response, distinguish acknowledgement from refresh and durability, handle timeouts, and design appropriate retries.

## 2. Primary Shards and Replica Shards

Each index is divided into one or more primary shards. Each primary shard can have replica shards to increase read capacity and provide fault tolerance when a node fails.

Example of an index with one primary and one replica:

```text
Index: orders
Replication group for shard 0:
  node-a: primary shard 0
  node-b: replica shard 0
```

These two copies form a replication group. With one primary and one replica, the total number of configured shard copies is two.

If the index sets `number_of_replicas: 2`, each primary shard has two replicas for a total of three copies:

```text
Replication group for shard 0:
  node-a: primary shard 0
  node-b: replica shard 0
  node-c: replica shard 0
```

Only one shard copy can be allocated on a single node. Therefore, if three active copies are needed for a replication group, the cluster must have enough eligible nodes to hold them while satisfying allocation rules, awareness attributes, and resource limits.

Replicas are not independent backups. Replicas help the cluster keep operating when a node is lost, but accidental deletes or bad updates are still replicated to all copies. Snapshots are required for data backup and restore.

## 3. Document Write Flow in Elasticsearch

A write request typically passes through these stages:

1. **Coordinating**: the node receiving the request computes routing, usually from the document ID, to determine the replication group.
2. **Primary**: the request is forwarded to the primary shard. The primary validates the operation, mapping, and data.
3. **Replica**: the primary sends the operation to the replicas currently in the in-sync copies set.
4. **Acknowledgement**: the primary responds to the client once the replication model has finished processing the operation.

```mermaid
flowchart TD
    A["Client sends write request"] --> B["Coordinating node determines shard"]
    B --> C["Primary shard validates and executes"]
    C --> D["Send operation to in-sync replicas"]
    D --> E{"In-sync copies respond?"}
    E -->|All succeed| F["Primary acknowledges success"]
    E -->|Replica fails| G["Ask master to remove failed copy from in-sync set"]
    G --> H["Cluster state confirms change"]
    H --> F
    F --> I["Response sent to client"]
```

This flow explains why a write request can be acknowledged even when a replica fails: the failed replica must be removed from the in-sync set before the primary acknowledges, ensuring the cluster does not treat a copy missing the operation as eligible for promotion to primary.

The **in-sync copies** set consists of the shard copies that Elasticsearch guarantees have processed all acknowledged index/delete operations. The primary must replicate operations to every copy currently in this set.

## 4. What Does `wait_for_active_shards` Check?

`wait_for_active_shards` sets a condition on how many shard copies must be active **before the write operation starts**.

By default, the value is `1`, meaning only the primary shard needs to be active. Replicas can be inactive and the request is still allowed to start.

If configured with `wait_for_active_shards=all`, Elasticsearch waits for all configured shard copies of each involved shard to be active before starting the write operation.

Example index with:

- `number_of_replicas: 1`
- Two total shard copies: one primary and one replica.

Then:

| Value | Condition before writing |
|---|---|
| `1` | Primary active. |
| `2` | Two copies active: primary and replica. |
| `all` | Equivalent to `2` in this configuration. |

If the index has two replicas, there are three total copies. `wait_for_active_shards=2` requires two active copies, of which the primary must be active to process the write; `all` requires all three copies.

Valid values are `all` or a positive integer not exceeding the total configured copies, i.e., `number_of_replicas + 1`. Values greater than total copies or negative numbers are rejected.

## 5. Default Configuration and Scope

You can set the default condition for write requests on an index via an index setting:

```http
PUT /orders/_settings
{
  "index.write.wait_for_active_shards": "all"
}
```

The `index.write.wait_for_active_shards` setting can be updated dynamically. It affects the default `wait_for_active_shards` value for subsequent write operations on the index.

A specific request can override this setting:

```http
PUT /orders/_doc/order-1001?wait_for_active_shards=1
{
  "order_id": "order-1001",
  "status": "created"
}
```

In this example, the request requires one active copy even though the index default may be set to `all`.

Choose a default policy aligned with the index's requirements, and override it per request only with clear justification. If every request picks its own value, the application can easily end up with inconsistent guarantees.

## 6. Example: Creating an Index and Writing with `all`

Create a test index with one primary and one replica:

```http
PUT /orders-write-lab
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
      "customer_id": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Check shard status:

```http
GET /_cat/shards/orders-write-lab?v
```

If both primary and replica are active, send a write request requiring both copies:

```http
PUT /orders-write-lab/_doc/order-1001?wait_for_active_shards=all&timeout=30s
{
  "order_id": "order-1001",
  "customer_id": "customer-42",
  "amount": 1250000,
  "status": "created",
  "created_at": "2026-11-29T10:15:00Z"
}
```

If two copies are not yet active, the request waits until the condition is met or the timeout expires. Once the condition is satisfied, the write operation begins.

`wait_for_active_shards=all` can reduce write availability when a replica is unavailable. This is a trade-off between requiring sufficient copies before writing and continuing to accept writes while the cluster is recovering.

## 7. What Happens When a Replica Is Not Active?

Suppose an index has one primary and one replica, but the replica is in the `UNASSIGNED` state:

```text
orders-write-lab:
  shard 0 primary: STARTED
  shard 0 replica: UNASSIGNED
```

Requests behave differently:

- `wait_for_active_shards=1`: the primary condition is met; the write can start.
- `wait_for_active_shards=2` or `all`: the condition is not met; the write must wait.
- If the replica is allocated and becomes active before the timeout, the request proceeds.
- If insufficient copies become active before the timeout, the request ends with the corresponding timeout/availability error.

Setting `all` does not add nodes, does not force Elasticsearch to bypass allocation deciders, and does not make a replica start on its own. If the cluster lacks nodes, hits a disk watermark, has shard allocation disabled, or has awareness constraints, the condition may never be satisfied.

You can use the Cluster Health API to wait for shard status:

```http
GET /_cluster/health/orders-write-lab?wait_for_active_shards=all&timeout=30s
```

This is a health-check/wait request, not a write request. It is useful for verifying readiness before running an ingest pipeline or job.

## 8. The Active Condition Is Not the Final Confirmed Copy Count

This is the most important takeaway of this lesson.

`wait_for_active_shards` checks active status before the write starts. Once the write has started, replication can fail on one or more replicas.

Elasticsearch does not keep a failed replica in the in-sync set and still acknowledge as though that copy received the operation. Instead, the primary asks the master to remove the failed replica from the in-sync set. Once that change is confirmed, the primary can acknowledge the operation.

Therefore, even when a request uses `wait_for_active_shards=all`, that does not mean the response always proves every configured replica successfully wrote the data during the operation. The `all` condition is only checked before the write.

If you need to confirm how many shard copies actually processed the operation, read `_shards` in the response and cross-check cluster state afterward.

## 9. In-Sync Copies and How Elasticsearch Protects Consistency

Elasticsearch maintains the set of in-sync copies in the cluster state. This set represents the copies that have processed every acknowledged operation.

Suppose initially:

```text
in-sync copies = {primary-0, replica-0}
```

When the primary receives an operation:

1. The primary executes the operation.
2. The primary sends the operation to the replica.
3. The replica disconnects or returns an error before completing.
4. The primary asks the master to remove the replica from the in-sync set.
5. The master confirms the change.
6. The primary acknowledges the operation.
7. Elasticsearch can trigger recovery to rebuild a valid replica.

After removing the failed copy:

```text
in-sync copies = {primary-0}
```

The cluster now has only one good copy. Subsequent writes can continue if the primary is active and the `wait_for_active_shards` condition is met. However, redundancy is reduced until the replica is recovered.

If the primary is lost during this period, the cluster must not promote an old replica that was removed from the in-sync set as the new primary. That protects the correctness of acknowledged data, though it does not protect against the physical loss of the sole remaining copy.

## 10. Reading the Write Request Response

A successful index response may contain:

```json
{
  "_index": "orders-write-lab",
  "_id": "order-1001",
  "_version": 1,
  "result": "created",
  "_seq_no": 0,
  "_primary_term": 1,
  "_shards": {
    "total": 2,
    "successful": 2,
    "failed": 0
  }
}
```

Fields to inspect:

| Field | Meaning |
|---|---|
| `result` | Operation outcome such as `created` or `updated`. |
| `_version` | Document version. |
| `_seq_no` | Sequence number assigned by the primary to the operation. |
| `_primary_term` | Primary term of the primary that executed the operation. |
| `_shards.total` | Number of shard copies the operation was expected to run on. |
| `_shards.successful` | Number of shard copies that succeeded. |
| `_shards.failed` | Number of shard copies that failed. |
| `_shards.failures` | Replication error details, if any. |

Do not check only the HTTP status. For a single write request, inspect `result`, `_shards`, and the error body. For a bulk request, also check every individual item.

If `successful` is less than `total` or `failed` is greater than 0, investigate the replica failure and allocation state. Do not assume that the configured number of copies in the index is the number of copies that processed the operation.

## 11. What Does `timeout` Mean?

The `timeout` parameter controls how long the request waits for steps such as:

- Automatic index creation.
- Dynamic mapping updates.
- Waiting for enough active shard copies.

The Index API currently defaults to a `1m` timeout; actual wall-clock time can be longer when multiple waiting steps occur sequentially. You can specify a request-level timeout:

```http
PUT /orders-write-lab/_doc/order-1002?wait_for_active_shards=all&timeout=45s
{
  "order_id": "order-1002",
  "status": "created"
}
```

A timeout while waiting for active shards means the pre-write condition was not met within the allowed time. This differs from a write that executed on the server while the client failed to receive the response due to a network timeout or client timeout.

Distinguish these cases:

| Scenario | Meaning |
|---|---|
| Insufficient active copies before the write starts | Request waits; on timeout, the operation was not started under that condition. |
| Write started, primary or replica failed | Elasticsearch handles it per the replication failure model; inspect response and shard status. |
| Client disconnects before receiving response | Outcome may be unknown to the client; the operation may have been executed. |
| Client timeout shorter than Elasticsearch timeout | Client may stop waiting while the server is still processing the request. |

Do not retry blindly after a timeout of unknown stage. Design idempotency using deterministic document IDs, `create`, external versioning, or optimistic concurrency appropriate to your business logic.

## 12. Write Acknowledgement and Translog Durability

A write acknowledgement does not mean data only resides in RAM. Elasticsearch uses a transaction log called the **translog** to recover operations not yet included in a Lucene commit point.

Overview of the flow:

1. The shard executes the operation in the internal Lucene index.
2. The operation is written to the translog.
3. The translog is fsynced and committed according to the durability mode.
4. During shard recovery after a failure, Elasticsearch can replay operations in the translog not yet included in a Lucene commit.

By default, `index.translog.durability` is `request`. In this mode, Elasticsearch reports success for index, update, delete, or bulk requests only after the translog is fsynced and committed on the primary and allocated replicas.

This increases the durability of acknowledged writes against process, JVM, OS, or hardware crashes compared to holding operations only in memory.

However, translog durability still does not replace backups. If all copies of the data are lost or storage is corrupted beyond recovery, a snapshot or source of truth is required to restore.

## 13. Comparing `translog.durability=request` vs. `async`

| Setting | Behavior | Limitation |
|---|---|---|
| `request` | Fsyncs and commits translog after every write request; the default. | Incurs higher I/O cost and latency. |
| `async` | Fsyncs and commits in the background on `index.translog.sync_interval`, default 5 seconds. | If a node crashes before the next sync, acknowledged operations since the last sync can be lost. |

Inspect the setting:

```http
GET /orders-write-lab/_settings?include_defaults=true&filter_path=*.settings.index.translog
```

Example of changing durability:

```http
PUT /orders-write-lab/_settings
{
  "index.translog.durability": "request"
}
```

Do not switch to `async` merely to reduce latency without evaluating acceptable data loss. For orders, payments, or audit data, the default `request` mode is usually the right starting point.

`index.translog.sync_interval` controls the fsync interval in async mode. It does not cause `wait_for_active_shards` to check more replicas and does not change refresh behavior.

## 14. Durability Does Not Equal Search Visibility

Elasticsearch is a near-real-time system. After a write is acknowledged, the document is not guaranteed to appear immediately in search results because refresh runs on its own schedule.

The `refresh` parameter has three options:

| Value | Behavior |
|---|---|
| `false` | Default; performs no refresh action for the request. The document becomes visible after a subsequent refresh. |
| `wait_for` | Waits for a refresh to make the request's changes visible in search. |
| `true` | Explicitly refreshes the affected shard immediately after the operation. |

Example of waiting for a document to appear in search:

```http
PUT /orders-write-lab/_doc/order-1003?wait_for_active_shards=all&refresh=wait_for
{
  "order_id": "order-1003",
  "status": "created"
}
```

`refresh=wait_for` does not require more replicas and does not increase the number of copies that processed the write. It only controls search visibility.

Avoid using `refresh=true` for all production requests. Frequent forced refreshes can create many small segments, increasing indexing, search, and merge overhead. If synchronous visibility is needed, consider `refresh=wait_for` or batching multiple operations into a single bulk request.

## 15. Bulk Requests Are Not Atomic Transactions

The Bulk API batches multiple operations into one request to reduce network overhead and boost throughput. However, items are processed independently. Some items can succeed while others fail.

Example:

```http
POST /_bulk?wait_for_active_shards=all
{"index":{"_index":"orders-write-lab","_id":"order-2001"}}
{"order_id":"order-2001","status":"created"}
{"create":{"_index":"orders-write-lab","_id":"order-2002"}}
{"order_id":"order-2002","status":"created"}
{"update":{"_index":"orders-write-lab","_id":"missing-order"}}
{"doc":{"status":"paid"}}
```

A Bulk response can return HTTP 200 while containing:

- `errors: true` if one or more items failed.
- `items` containing results in the exact order sent.
- `status` and `error` on each failed item.
- `_shards` for each index/update/delete operation.

Therefore, an HTTP 200 from the Bulk API does not mean every item succeeded. The application must inspect `errors` and each element of `items`, then retry only items that are safe to retry.

`wait_for_active_shards` in Bulk applies the active shard copies precondition to the relevant operations, but it does not turn the entire bulk request into a transaction. There is no rollback of succeeded items simply because another item failed.

## 16. Hands-On Scenario: Primary Active, Replica Not Active

Suppose an index has one primary and one replica. Currently only the primary is active in the cluster.

### Step 1: Check shard status

```http
GET /_cat/shards/orders-write-lab?v
```

Confirm the primary is `STARTED` and the replica is not active.

### Step 2: Write with the default value

```http
PUT /orders-write-lab/_doc/order-default
{
  "order_id": "order-default",
  "status": "created"
}
```

The default is `wait_for_active_shards=1`. Since the primary is active, the write can start. An inactive replica does not block the pre-write condition.

### Step 3: Write with `all`

```http
PUT /orders-write-lab/_doc/order-all?wait_for_active_shards=all&timeout=15s
{
  "order_id": "order-all",
  "status": "created"
}
```

The request must wait for the replica to become active. If the replica does not become active within the allowed time, the request times out in the waiting phase.

### Step 4: Recover the replica

Restore the node or allocation condition according to cluster operational procedures. Once the replica becomes active, resend a request with a deterministic ID and verify the result.

Do not intentionally stop a production node just to test this example. Use a lab or staging cluster, and do not modify allocation settings on a shared environment without an operational plan.

## 17. Designing Retries and Idempotency

In a distributed system, a client can lose its connection after Elasticsearch has executed the write but before receiving the response. In that situation, the client cannot tell for sure whether the operation succeeded.

Ways to reduce risk when retrying:

- **Deterministic document IDs**: use the order ID or event ID from the source system instead of generating a new random ID on each retry.
- **Create semantics**: use `_create` or `op_type=create` if a document may only be created once; retrying after success returns a conflict, allowing you to inspect the existing document.
- **External versioning**: use a version from the source database to prevent stale updates from overwriting newer data.
- **Optimistic concurrency**: use `if_seq_no` and `if_primary_term` when updating based on a previously read document version.
- **Retry with backoff**: for transient errors such as 429 or shard unavailable, use exponential backoff and cap retry attempts.
- **Outcome reconciliation**: when the response is ambiguous, read the document by ID or reconcile against the source of truth before replaying business actions.

Do not use `POST /index/_doc` with auto-generated IDs if retries might resend the same event multiple times without an idempotency key. Each retry could create a new document.

## 18. What `wait_for_active_shards` Does Not Guarantee

`wait_for_active_shards=all` does NOT mean:

1. All copies are guaranteed to complete replication successfully during the operation.
2. No node or copy can fail after the active precondition is checked.
3. The write is an atomic transaction across multiple documents or shards.
4. The document immediately appears in search.
5. Data is protected against simultaneous physical loss of all copies.
6. Recoverable backups exist.
7. The client will always receive a response if the network or client times out.
8. A Bulk request will succeed in full if one item fails.

It is a shard-status check before starting the write. It reduces the chance of beginning writes when too few copies are ready, but it does not eliminate all risks of a distributed system.

## 19. Choosing `wait_for_active_shards` by Business Requirement

| Data type | Starting point to consider | Reason |
|---|---|---|
| High-volume logs/telemetry | `1` or workload-appropriate setting | Prioritizes continuing ingest while replicas recover; relies on shipper buffering and retries. |
| Product catalog | `1` or `all` depending on update needs and topology | Balances write availability with replica readiness. |
| Orders | Evaluate `all` alongside default `request` translog durability | Business data requiring high protection and reconciliation capability. |
| Audit/security events | Evaluate `all`, durability, and snapshot/backup | Requires data preservation and recovery history. |
| Bulk backfill | Choose based on node count and actual shard state | `all` can block an entire batch when one replica is not active. |

There is no single right value for every index. The decision should be based on:

- Business RPO and RTO.
- Number of copies and number of nodes available to hold shard copies.
- Latency tolerance when a replica is slow.
- Client-side retry and buffering mechanisms.
- Translog durability.
- Snapshots and restore procedures.
- Shard distribution across racks/availability zones.

Setting `all` on every index can halt writes during replica recovery. Setting `1` on every index allows writes when only the primary is active. Choose the level that fits the consequences of rejecting writes versus writing with fewer copies.

## 20. Monitoring Shard Health and the Write Path

Diagnostic APIs:

Check cluster health:

```http
GET /_cluster/health/orders-write-lab
```

Check shard placement:

```http
GET /_cat/shards/orders-write-lab?v
```

Check allocation explanation when a shard is unassigned:

```http
POST /_cluster/allocation/explain
{
  "index": "orders-write-lab",
  "shard": 0,
  "primary": false
}
```

Check index settings:

```http
GET /orders-write-lab/_settings?include_defaults=true&filter_path=*.settings.index.number_of_replicas,*.settings.index.write.wait_for_active_shards,*.settings.index.translog
```

When monitoring write requests, observe:

- Request timeout rate while waiting for active shards.
- Active/unassigned shard copy counts.
- Replication time and indexing latency.
- `_shards.successful`, `_shards.failed`, and replica errors.
- Translog sync and disk latency.
- Recovery duration when nodes return.
- Bulk item failures and application retry queues.

A slow primary shard or a slow replica in the in-sync set can raise write latency. Because the primary waits for in-sync copies to process the operation, a slow replica also affects the write speed of the replication group.

## 21. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Writes wait a long time with `all` | One or more replicas are not active. | Check CAT shards, cluster health, and allocation explain. |
| Request times out before writing | Active copies precondition not met. | Restore allocation, adjust timeout, or choose an active threshold aligned with business needs. |
| `wait_for_active_shards` exceeds copy count | Value exceeds `number_of_replicas + 1`. | Check settings and use a valid value. |
| Cluster has enough nodes but replica stays unassigned | Disk watermark, awareness, allocation filtering, or shard limit. | Read allocation explain and address the specific cause. |
| Used `all` but response shows replication failure | A replica may have failed after the pre-check. | Read `_shards`, inspect the in-sync set and recovery. |
| Response succeeds but search does not see document | Refresh has not occurred yet. | Wait for refresh or use `refresh=wait_for` when genuinely needed. |
| Bulk returns HTTP 200 with failed documents | Bulk processes each item independently. | Check `errors`, `items`, and retry only appropriate items. |
| Client times out yet document exists | Server may have completed the write before the response was lost. | Use deterministic IDs and reconcile before retrying. |
| Write latency increases when a replica is slow | Primary waits for in-sync replicas to finish. | Check the replica's node/network/disk and shard load. |
| Acknowledged writes lost on crash in async mode | Translog was not fsynced since the last sync interval. | Re-evaluate `index.translog.durability`; use `request` if stronger guarantees are needed. |
| Unable to tolerate fault after replica removed from in-sync set | Only one good copy remains. | Recover the replica promptly, ensure node distribution, and maintain snapshots. |

## 22. Pre-Deployment Checklist

| Check | Question to answer |
|---|---|
| Replication topology | How many copies does each shard have and which nodes/zones hold them? |
| Active shard threshold | Should you use `1`, a specific number, or `all`, and why? |
| Timeout | Is the request timeout sufficient for recovery and dynamic mapping? |
| Replication response | Does the application inspect `_shards` and per-item errors? |
| Durability | Is `index.translog.durability` set to `request` or `async`? |
| Search visibility | Is `refresh=wait_for` genuinely required? |
| Retry | Do IDs and versions make retries idempotent? |
| Bulk | Does the application check `errors` and each item in `items`? |
| Backup | Are snapshots configured and have restores been tested? |
| Monitoring | Are there alerts for unassigned replicas, timeouts, and write latency? |

## 23. Practice Exercises

**Exercise 1 — Default value.** An index has one primary and one replica. If `wait_for_active_shards` is omitted, what is the default condition?

*Answer:* `1`; only the primary shard needs to be active before the write starts.

**Exercise 2 — The `all` value.** An index has two replicas. How many active copies does `wait_for_active_shards=all` correspond to?

*Answer:* Three copies: one primary and two replicas.

**Exercise 3 — Unassigned replica.** Primary is active, replica is unassigned. Can a request with `wait_for_active_shards=1` start?

*Answer:* Yes, because the primary is active and the required threshold is one copy.

**Exercise 4 — Timeout.** Under the same state above, a request uses `wait_for_active_shards=all&timeout=10s`. What happens if the replica does not become active within 10 seconds?

*Answer:* The request waits for the active copies condition and times out before the write starts.

**Exercise 5 — Replica fails after pre-check.** Why does `wait_for_active_shards=all` still not guarantee every replica is written successfully?

*Answer:* The active condition is checked before the write. A replica can still fail afterward; Elasticsearch handles this by removing the failed shard copy from the in-sync set before acknowledging.

**Exercise 6 — In-sync set.** Why does Elasticsearch need to remove a failed replica from the in-sync set before acknowledging a write?

*Answer:* So that a replica missing the operation is not treated as a valid copy eligible to be promoted to primary.

**Exercise 7 — Durability.** What is the default value of `index.translog.durability`?

*Answer:* `request`; the translog is fsynced and committed after each write request on the primary and allocated replicas before reporting success.

**Exercise 8 — Refresh.** Does `refresh=wait_for` increase the number of active shard copies?

*Answer:* No. It only waits for changes to become visible in search after a refresh.

**Exercise 9 — Bulk.** Bulk returns HTTP 200 and `errors=true`. Can you conclude all operations succeeded?

*Answer:* No. You must inspect every element in `items` to determine which operations succeeded and which failed.

**Exercise 10 — Retry.** A client times out while writing `order-1001` and does not know whether the server executed it. How do you reduce the risk of creating duplicate records?

*Answer:* Use a deterministic document ID or create semantics, then reconcile the document before retrying. Also design versioning/OCC if concurrent updates exist.

## 24. References

- [Elastic — Index API: Active shards](https://www.elastic.co/docs/api/elasticsearch/v8/operation/operation-index): `wait_for_active_shards` values, timeout, response, and pre-check limits.
- [Elastic — Reading and writing documents](https://www.elastic.co/docs/deploy-manage/distributed-architecture/reading-and-writing-documents): coordinating, primary, replica, in-sync copies, and failure handling.
- [Elastic — Translog settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog): `request` vs. `async`, fsync, recovery, and durability.
- [Elastic — The refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter): distinguishing refresh from write acknowledgement.
- [Elastic — Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk): per-item results, per-operation errors, and bulk response.
- [Elastic — Cluster health API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-health): monitoring active shard counts and cluster status.
- [Elastic — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control): sequence numbers and primary terms for controlling concurrent updates.

**Remember:** `wait_for_active_shards=all` is a precondition on the number of active shard copies before a write begins. It is not a quorum, and it does not replace replication acknowledgement, translog durability, refresh, or snapshots. Read `_shards` in the response, check in-sync copies on replica failures, use `request` durability when stronger default durability is needed, and design retries with IDs/versions to handle ambiguous responses.
