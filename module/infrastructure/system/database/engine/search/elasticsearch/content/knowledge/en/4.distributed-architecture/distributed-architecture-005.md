# Write request path from coordinating node to primary and replicas in Elasticsearch

When an application sends a command to create or update a document, Elasticsearch does not simply write JSON to a single server. The cluster must identify the shard owning the document, forward the request to the current **primary shard**, replicate the operation to **replica shards**, and return the result to the client. Understanding this flow explains why a request can be slow, why a write can still succeed when a replica fails, and why a freshly written document may not immediately appear in `_search`.

This lesson is part of the **Distributed Architecture** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The broader module covers full-text indexing and search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard management, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. This lesson focuses on **a single document write request** in the distributed architecture; other concepts are referenced as needed to understand the write path.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish the coordinating node, primary shard, replica shard, and the role of cluster-manager/master-eligible nodes.
2. Describe the steps from client request, shard routing, primary processing, and replication through to the response.
3. Explain `_routing`, `_seq_no`, `_primary_term`, `_shards`, and `wait_for_active_shards`.
4. Distinguish **write acknowledgement**, **durability**, and **search visibility**.
5. Analyze behavior when a replica is slow, unavailable, or when the cluster elects a new primary.
6. Inspect the write path via REST APIs and recognize common errors when calling from Java/Spring Data Elasticsearch.

## 2. Roles of nodes and shards in a write request

An **index** is divided into a number of **primary shards**. Each primary shard can have **replica shard** copies. Shards are the unit of storage and data distribution; a physical shard is an independent Lucene index. Under normal cluster health, each shard group has one active primary and the configured number of replicas.

| Component | Role in the write path |
|---|---|
| **Client** | Sends `index`, `create`, `update`, `delete`, or `bulk` requests via HTTP/SDK. |
| **Coordinating node** | Receives the request, determines the target shard from routing/cluster state, forwards to the primary, collects results, and returns the response. Every node receiving requests can coordinate; nodes can also be configured as coordinating-only. |
| **Primary shard** | Authoritative copy accepting write operations for the shard group, performing the local write and coordinating replication to replicas in the in-sync set. |
| **Replica shard** | Copy of the primary that receives and applies write operations forwarded from the primary; besides data redundancy, it can also serve read queries. |
| **Cluster-manager / master-eligible node** | Manages cluster state, shard allocation, and primary promotion when needed; not required to sit on the data path of every write request. |

**A primary shard is not the same as the coordinating node**, nor is it the cluster-manager node. A data node can hold the primary for one shard while holding a replica for another shard. Being "primary" is a role of a **shard copy**, which can shift to another copy after failover.

Example index `orders_write_demo` with 2 primary shards and 1 replica per primary on a 3-data-node cluster:

```text
                      Index: orders_write_demo
                 number_of_shards:   2
                 number_of_replicas: 1

          NODE A                 NODE B                 NODE C
    +----------------+    +----------------+    +----------------+
    | shard 0 (P)    |    | shard 0 (R)    |    | shard 1 (P)    |
    |                |    |                |    | shard 1 (R)    |
    +----------------+    +----------------+    +----------------+

             Shard group 0: primary 0 + replica 0
             Shard group 1: primary 1 + replica 1
```

The diagram shows one possible allocation, not a guarantee that Elasticsearch always places shards identically. Replicas of the same shard group cannot reside on the same node as their primary; depending on node count, allocation policies, and cluster state, some replicas may remain unassigned.

## 3. End-to-end path of a write request

Suppose an application sends:

```http
PUT /orders_write_demo/_doc/order-1001
{
  "customer_id": "customer-18",
  "status": "new",
  "total_vnd": 2450000,
  "created_at": "2026-11-29T09:00:00Z"
}
```

The request has `_id = order-1001`. Logically, the process proceeds as follows:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant N as Coordinating node
    participant P as Primary shard
    participant R as Replica shard
    participant M as Cluster manager
    C->>N: PUT /index/_doc/id (JSON)
    Note over N: Determine index, routing, and target shard
    N->>P: Forward write operation to current primary
    Note over P: Validate + assign seq_no/primary_term<br/>Apply local write, write translog
    P->>R: Forward operation to in-sync copies
    Note over R: Apply operation, write translog
    R-->>P: Complete / report error
    opt Replica fails or primary changes
        P->>M: Report failed copy, update in-sync set
    end
    P-->>N: Write result and shard copy stats
    N-->>C: HTTP response
```

**Note:** the simplified diagram illustrates one primary and one replica. In practice there may be multiple replicas, parallel messages, multiple cluster-state checks, and error/recovery branches. Do not treat the message sequence in the diagram as an immutable wire protocol across all Elasticsearch versions.

### Step 1 — Coordinating node receives the request

The node receiving the HTTP request validates input as appropriate (index, ID, routing, permissions, request type) and consults its current **cluster state** to identify the target shard group. If this node does not hold the target primary, it forwards the request internally to the node holding the primary.

The coordinating node is not a "central write disk" holding every document: data is processed on the chosen shard. Multi-document write requests (like `_bulk`) can be split by target shard and dispatched to their respective primaries.

### Step 2 — Primary validates and applies the operation locally

The current primary is the authoritative point for write operations on the shard group. For index/create/update/delete, the primary validates operational preconditions, versions, required metadata/permissions, and handles conflicts if any. Specifically:

- Elasticsearch assigns a **sequence number** (`_seq_no`) to the document mutation and attaches the **primary term** (`_primary_term`) of the current primary epoch.
- The primary applies the change to its local engine/index and records it in the **transaction log** (*translog*) according to durability policy.
- The primary forwards the resolved operation to copies in the **in-sync replicas** set so they apply the exact same change.

`_seq_no` is a logical operation order assigned by the primary, useful for recovery and concurrency control. `_primary_term` increments when a new primary is assigned and helps distinguish operations from the current primary versus an old primary. Do not treat `_seq_no` as a "document sequence number in the index" or sort business search results by it.

### Step 3 — Replicas apply the operation from the primary

Each replica receives the operation details (including relevant sequence/primary term metadata), applies the change to its local engine, and writes to its translog as configured. Replicas **do not independently decide new write contents** from separate HTTP requests; the primary coordinates the version of that write operation.

If all participating copies operate normally, they report completion back to the primary. If a replica is slow or encounters an error, the primary/cluster triggers failure handling, potentially removing the failed copy from the **in-sync** set via a cluster state update before considering it no longer required for synchronizing that operation.

Important point: an *assigned* replica is not guaranteed to stay caught up at every instant, and "configured with 1 replica" does not mean that copy is currently active or acknowledged every write.

### Step 4 — Primary responds, coordinating node returns the result

In a normal successful write flow, the primary waits for **in-sync** copies to finish processing or have replication failures handled, then sends the result back to the coordinating node. The coordinating node returns the HTTP response to the client, including fields such as `_id`, `result`, `_seq_no`, `_primary_term`, and `_shards` statistics.

If no replica is active yet the write precondition is satisfied, the request can still **be acknowledged as successful by the primary**. You cannot infer "two durable copies exist" solely from an HTTP 201/200 status; inspect cluster state, replication targets, and result statistics.

## 4. Shard routing: which primary receives the document?

For an index with multiple primary shards, Elasticsearch must pick **one deterministic shard group** for the same document. By default, routing uses `_id`; if custom `_routing` is provided, routing uses that value instead. Elasticsearch maps the routing value via a hash function and the index's shard configuration to pick the shard.

To visualize intuitively:

```text
PUT /orders_write_demo/_doc/order-1001
                |
                v
          routing value
          (default: _id)
                |
                v
       hash + shard mapping
                |
                v
      target primary shard: 0 or 1
```

**Do not compute shards manually using a simplistic `hash(_id) % number_of_shards` formula across all setups.** Elasticsearch has internal routing logic that can involve `number_of_routing_shards` and routing partitions. The key takeaway at this stage is that the same routing value and same index configuration consistently route to the same logical shard group.

Example of custom routing to co-locate data for the same customer in one shard group:

```http
PUT /orders_write_demo/_doc/order-1002?routing=customer-18
{
  "customer_id": "customer-18",
  "status": "new",
  "total_vnd": 3200000,
  "created_at": "2026-11-29T09:01:00Z"
}
```

After indexing with custom routing, subsequent ID-based reads, updates, or deletes on that document must also supply the **same routing value**. Without routing, the client may target the wrong shard and assume the document does not exist; in some cases it could even create a duplicate document with the same `_id` on another shard. Therefore, custom routing is a design commitment that must stay consistent from document creation through deletion.

> Routing does not create tenant data isolation by itself. Authorization must be enforced via index design, permissions, and a trusted application layer, never by relying on an arbitrary routing value supplied by a client.

## 5. Hands-on: checking shard allocation and sending write requests

Commands in this section use Elasticsearch REST APIs (e.g., via Kibana Dev Tools). Use a **test cluster** with at least two data nodes to easily observe active primaries and replicas. On a single-data-node cluster, a replica of the same shard group cannot be placed alongside its primary on that node.

### 5.1. Create an index with 2 primaries and 1 replica

```http
PUT /orders_write_demo
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "customer_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "total_vnd": { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
```

`number_of_shards: 2` creates two shard groups, each with one primary; `number_of_replicas: 1` requests one additional replica per group. Thus, once all copies are allocated, the index has **2 primaries + 2 replicas = 4 shard copies**. Copy count is not document count; each document belongs to one shard group while being stored across copies of that group.

Check cluster health and shard placement:

```http
GET /_cluster/health/orders_write_demo?pretty

GET /_cat/shards/orders_write_demo?v=true&h=index,shard,prirep,state,node
```

A sample `_cat/shards` interpretation might look like:

```text
index              shard prirep state   node
orders_write_demo  0     p      STARTED node-a
orders_write_demo  0     r      STARTED node-b
orders_write_demo  1     p      STARTED node-c
orders_write_demo  1     r      STARTED node-b
```

`p` indicates primary and `r` indicates replica. **Actual placement and `STARTED` shard counts may differ** depending on cluster allocation. If health is `yellow`, primaries are generally active while at least one replica is unassigned; full replica redundancy cannot be assumed yet.

### 5.2. Write a document to the index

```http
PUT /orders_write_demo/_doc/order-1001?refresh=false
{
  "customer_id": "customer-18",
  "status": "new",
  "total_vnd": 2450000,
  "created_at": "2026-11-29T09:00:00Z"
}
```

An **illustrative** response on a healthy cluster with a primary and one in-sync replica:

```json
{
  "_index": "orders_write_demo",
  "_id": "order-1001",
  "_version": 1,
  "result": "created",
  "_shards": {
    "total": 2,
    "successful": 2,
    "failed": 0
  },
  "_seq_no": 0,
  "_primary_term": 1
}
```

`_seq_no`, `_primary_term`, `_version`, and `_shards` depend on runtime state. Do not assume responses will always match the example verbatim.

| Property | Meaning |
|---|---|
| `result` | `created`, `updated`, `deleted`, or corresponding outcome type. |
| `_shards.total` | Number of shard copies the write operation expected to execute on within this response scope. |
| `_shards.successful` | Number of shard copies where the write succeeded. |
| `_shards.failed` | Number of shard copies recorded as failed; check failure details if any. |
| `_seq_no` | Sequence number of the operation on the primary shard. |
| `_primary_term` | Primary term associated with the operation in the current primary epoch. |

**Note on HTTP status:** HTTP `201` typically corresponds to creating a new document. A response with `_shards.successful: 1` can still represent a successful write if the primary is active and replication handling meets current conditions. Applications should define durability/redundancy requirements explicitly rather than inferring them from a single field.

### 5.3. Observe the newly written document

```http
GET /orders_write_demo/_doc/order-1001

GET /orders_write_demo/_search
{
  "query": {
    "term": {
      "status": "new"
    }
  }
}
```

`GET /_doc/id` is **realtime GET** by default, able to see newly written documents without waiting for a refresh. In contrast, `_search` follows **near real-time search**, seeing only changes that have been refreshed and exposed to searchers. Because the write request above used `refresh=false`, GET by ID may find the document while SEARCH does not yet see it. This **does not prove a replica lost data**.

## 6. With one primary, how do replicas acknowledge writes?

A common mistake is thinking "configuring one replica forces both copies to be active before every write is processed." In reality, distinguish three things:

1. **Write start precondition:** whether enough **active shard copies** exist at the pre-operation check.
2. **Replication mechanism:** the primary executes and sends the operation to in-sync replicas, handling failed copies when necessary.
3. **Observable outcome:** the `_shards` response and cluster state after the operation.

The `wait_for_active_shards` parameter specifies the **minimum active condition before starting the write**:

| Value | Practical meaning |
|---|---|
| `1` | Common default: requires an active primary, does not require a replica to be active before starting. |
| `2` | Waits for at least 2 active shard copies (typically primary + one replica for the example index). |
| `all` | Waits for all configured shard copies to be active before starting the operation. |

Example requiring both primary and replica to be active before starting the write:

```http
PUT /orders_write_demo/_doc/order-1003?wait_for_active_shards=all&timeout=30s
{
  "customer_id": "customer-20",
  "status": "new",
  "total_vnd": 870000,
  "created_at": "2026-11-29T09:02:00Z"
}
```

If the replica is still not active when the timeout expires, the operation can fail due to insufficient active shard copies. In an index with two copies per shard group (primary + one replica), `all` waits for both copies of the **target shard**.

**Important limitation:** `wait_for_active_shards=all` **does not guarantee** all replicas will finish writing cleanly or that data is durably backed up long-term. It is a **pre-execution check**; a replica can still fail after the check passes. High-durability requirements demand understanding replication, translog, cluster operations, and snapshots together.

### 6.1. What if a replica fails during a write?

Handling typically involves:

1. The primary has already applied the operation locally.
2. When forwarding to the replica, the operation fails on the replica or the copy is no longer eligible to remain in sync.
3. The primary requests handling of the failed replica via the cluster-state/in-sync allocation mechanism; the copy is removed from the in-sync set if replication cannot be confirmed.
4. The client may receive a successful response **if write acknowledgement conditions are still satisfied**, even though cluster redundancy has dropped.
5. The cluster will recover or reallocate a replica when resources and allocation rules permit.

Therefore, monitor `_shards`, cluster health, shard allocation, and operational alerts. `green` means all primaries and replicas are allocated; `yellow` typically means primaries are present but at least one replica is missing; `red` means a primary is inactive. Status reflects current allocation, not proof that data is backed up.

## 7. Write acknowledgement, durability, and search visibility: three separate concepts

This is the most confusing part when an application writes and immediately searches.

| Concept | Question answered | Related factors |
|---|---|---|
| **Write acknowledgement** | Did Elasticsearch return a successful response for the request? | Primary/replica processing, response, `_shards` |
| **Durability** | To what guarantee level can data be recovered after a crash? | Translog, `index.translog.durability`, in-sync copies, failure model |
| **Search visibility** | Can `_search` see the change yet? | Refresh and searcher per shard copy |

### 7.1. Translog and durability

Write operations are recorded by Elasticsearch in the **translog** to support crash recovery before all changes are committed to Lucene segments. The typical policy is `index.translog.durability: request`: Elasticsearch syncs the translog appropriately before acknowledging operations per engine mechanics. An `async` setting can reduce fsync overhead in some workloads, at the cost of a window where acknowledged writes could be lost in a crash.

Replication provides redundancy when a node/shard fails, but does not replace snapshots, restorable backups, or disaster recovery plans. Never treat multiple replicas as an immutable backup: accidental deletes or erroneous updates also replicate to replicas.

### 7.2. Refresh and near real-time search

After a successful index call:

- **Realtime GET by ID** can usually return the new document before a refresh.
- **Search** relies on refreshed searchers and thus may not see updates immediately.
- **Refresh** exposes recent changes for searching, which is not the same as a translog fsync or snapshot.
- **Flush** pertains to Lucene commits and the translog lifecycle, not a command to make queries see fresh writes.

For example, to wait until a change becomes searchable in tests or low-write workflows:

```http
PUT /orders_write_demo/_doc/order-1004?refresh=wait_for
{
  "customer_id": "customer-21",
  "status": "new",
  "total_vnd": 1270000,
  "created_at": "2026-11-29T09:03:00Z"
}
```

`refresh=wait_for` waits for a suitable refresh to make the change searchable before returning the response. `refresh=true` forces an immediate refresh on the involved shards, which can be expensive if used on every write; `refresh=false` does not actively trigger a refresh. Latency also depends on `index.refresh_interval` and system load. In heavy write pipelines, choose an appropriate refresh strategy rather than forcing a refresh per document.

### 7.3. Why should these layers never be conflated?

If `PUT /_doc/id` returns 201 yet `_search` immediately afterward misses it, check refresh/visibility before concluding data was lost. Conversely, if a replica is inactive, seeing a newly written document in search **does not prove** the cluster has full replica redundancy. And a `green` cluster does not eliminate the need to verify snapshots and restore capability.

## 8. Primary changes and preventing stale primaries from misbehaving

In a distributed cluster, a primary can lose connectivity, die, or be replaced. Elasticsearch must ensure only a valid primary can coordinate new writes, preventing two nodes from both acting as primary.

Foundational concepts:

- **In-sync allocation IDs:** the set of copies recognized by the cluster as sufficiently up-to-date to serve as valid candidates during recovery/primary promotion. Copies that fall behind must undergo recovery before rejoining.
- **Primary term:** increments whenever a new primary is assigned. It helps detect stale operations from an earlier primary and supports fencing.
- **Sequence number:** identifies operation order in shard history, aiding change tracking and recovery.
- **Local/global checkpoint:** tracks contiguous operations processed according to rules per shard copy and across related copies, supporting recovery and retention.

Simple scenario:

```text
Before failure:
  Shard 0: node A = Primary (term 3)
           node B = Replica

Node A becomes unavailable
  Cluster updates primary assignment
  Node B becomes Primary (term 4)

After failover:
  New requests -> node B (Primary, term 4)
  Operations from old primary must be detected/fenced
  Replacement replica may need to resync from new primary
```

This is a conceptual model. In practice, clients and coordinating nodes may encounter cluster state updates, retries, or forwarding depending on conditions. Never assume every mid-flight error resolves as success on Elasticsearch; a client timeout can occur **after the operation was already applied**, so clients cannot always tell whether a timed-out request failed or succeeded.

### 8.1. Designing retries and idempotency

On unreliable networks, a client may miss a response even after the primary applied the operation. Uncontrolled retries can cause side effects or overwrite newer data.

Common options:

1. **Use deterministic `_id`:** rewriting the same ID with the same payload avoids creating duplicate documents with different IDs, though it still carries overwrite semantics; it does not automatically make every workflow idempotent.
2. **Use `op_type=create` or `_create` when unique creation is required:** retrying after creation succeeds returns a 409 conflict instead of overwriting an existing document.
3. **Use optimistic concurrency control (OCC):** `if_seq_no` and `if_primary_term` reject updates based on stale document versions.
4. **Distinguish retryable errors from business errors:** do not endlessly retry 409 conflicts, 400 mapping errors, or 403 permission denials.

Example fetching the current version of a document:

```http
GET /orders_write_demo/_doc/order-1001
```

From the GET response, the application extracts the current `_seq_no` and `_primary_term`, then updates only if they have not changed:

```http
PUT /orders_write_demo/_doc/order-1001?if_seq_no=<SEQ_NO>&if_primary_term=<PRIMARY_TERM>
{
  "customer_id": "customer-18",
  "status": "paid",
  "total_vnd": 2450000,
  "created_at": "2026-11-29T09:00:00Z"
}
```

The two angle-bracketed values are **placeholders to replace with the numbers returned by GET**. If another client modified the document in between, Elasticsearch returns `409 version_conflict_engine_exception`. The application must then re-read the document and decide whether to reapply its change.

## 9. Update, delete, and Bulk also go through the primary

### 9.1. Update document

```http
POST /orders_write_demo/_update/order-1001
{
  "doc": {
    "status": "paid"
  }
}
```

An ID-based update routes to the document's primary. There, Elasticsearch reads the current version, applies the change, and reindexes the document according to update mechanics; the mutation is then replicated to replicas. Under concurrent writes, updates can hit version conflicts; `retry_on_conflict` is available when retries are explicitly acceptable, though it should not mask business logic bugs.

### 9.2. Delete document

```http
DELETE /orders_write_demo/_doc/order-1001
```

Deletes also route to the shard group, execute on the primary, and replicate to replicas. The deletion is recorded in operation history and sync mechanisms; how Lucene reclaims physical disk space means data does not necessarily vanish from disk the instant the HTTP response succeeds.

### 9.3. Bulk indexing

`_bulk` improves efficiency when sending many operations; the coordinating node groups items by target shard, so a single bulk request can touch **multiple primaries**.

```http
POST /_bulk
{"index":{"_index":"orders_write_demo","_id":"order-2001"}}
{"customer_id":"customer-30","status":"new","total_vnd":1500000,"created_at":"2026-11-29T10:00:00Z"}
{"index":{"_index":"orders_write_demo","_id":"order-2002"}}
{"customer_id":"customer-31","status":"new","total_vnd":2100000,"created_at":"2026-11-29T10:01:00Z"}
```

Bulk uses **NDJSON**: one action/metadata line, one source line for actions requiring a source; HTTP requests must end with an appropriate newline and use Content-Type `application/x-ndjson`. In Kibana Dev Tools, the snippet above shows the logical payload; with curl or SDKs, set the body and headers strictly per NDJSON rules.

**A bulk HTTP 200 response does not guarantee every item succeeded.** Inspect `errors` at the response level and each item's status/error. When retrying, prefer resending only retryable failed items, combined with `_id` and appropriate concurrency controls to avoid unintended side effects.

## 10. Observing write failures and latency

Under load, write latency can originate at several points: queues/write thread pools, request coordination, routing, waiting for active shards, mapping/analyzer processing, local primary execution, translog I/O, slow replicas, internal networking, or forced refreshes.

| Symptom | Likely area | What to check |
|---|---|---|
| `unavailable_shards_exception` | Primary not active or `wait_for_active_shards` unmet | Cluster health, allocation, replica count, and timeout |
| `429 Too Many Requests` / rejection | System overload or admission/queue limits | Write thread pool, indexing pressure, bulk rate, backoff |
| `409 version_conflict_engine_exception` | Document modified between read and write, or duplicate ID on create | OCC, `op_type=create`, retry strategy |
| `400 mapper_parsing_exception` | Payload incompatible with mapping | Field types and JSON structure |
| `401/403` | Authentication or authorization | Credentials, roles/index privileges |
| `503` or timeout | Cluster/shard unavailable, overloaded, or network failure | Shard states, node logs, thread pools, allocation |
| Write succeeded but `_search` misses it | Not yet refreshed | Compare realtime GET vs. search, check refresh interval |
| `_shards.successful` lower than expected | Replica inactive or failed copy | Inspect `_shards`, cluster health, allocation/recovery |

Helpful observation APIs:

```http
GET /_cluster/health/orders_write_demo?pretty

GET /_cat/shards/orders_write_demo?v=true&h=index,shard,prirep,state,node

GET /_cat/thread_pool/write?v=true&h=node_name,name,active,queue,rejected

GET /orders_write_demo/_stats/indexing,translog,refresh?pretty
```

*CAT APIs* are designed for human inspection; automated monitoring should prefer corresponding JSON APIs and dashboards/telemetry to track metrics consistently over time.

### 10.1. Common bottlenecks

- **Hot shard:** many documents sharing the same routing concentrate on one primary; load stays unbalanced even with many nodes.
- **Replica on a slow node:** slow replication and disk I/O can stretch write duration.
- **Oversized bulk requests:** raise peak memory, queues, rejections, or request hold time; tune batch size and concurrency by measuring.
- **Forcing refresh on every request:** incurs segment/searcher overhead at high throughput; pick visibility policies per business need.
- **Adding replicas without sufficient resources:** replication consumes CPU, network, and storage; it is never a free copy.

Do not assume adding nodes solves every bottleneck: if all writes funnel into **one shard group**, that shard's primary remains the authoritative processing point. Evaluate routing strategy, primary count, and load distribution from index design onward.

## 11. Connection to Java and Spring Data Elasticsearch

Java/Spring Data applications typically see only APIs like `index` or `save`, yet every call still obeys Elasticsearch's **coordinating node → primary shard → replica** flow. The SDK handles protocol, serialization, and transport; it does not replace routing, acknowledgement, refresh, or concurrency rules.

Illustrative Java API Client example (assuming an appropriately configured `ElasticsearchClient client`):

```java
import co.elastic.clients.elasticsearch.core.IndexResponse;
import java.util.Map;

Map<String, Object> order = Map.of(
    "customer_id", "customer-40",
    "status", "new",
    "total_vnd", 1750000,
    "created_at", "2026-11-29T10:02:00Z"
);

IndexResponse response = client.index(i -> i
    .index("orders_write_demo")
    .id("order-3001")
    .document(order)
);

System.out.println(response.result());
System.out.println(response.id());
```

If custom routing is used, set the matching routing on write requests and all subsequent ID-based requests. For "must be immediately searchable after write" requirements, explicitly design the refresh policy (e.g., waiting for refresh only on flows that require it), rather than treating an `index` response as proof that `_search` already sees the data.

When a client times out or loses connection, decide retries based on whether the request could have completed server-side, operation idempotency, and OCC conditions. For bulk operations, inspect **every item's** result.

## 12. Verifiable hands-on exercises

### Exercise 1 — Trace a document's path

Create `orders_write_demo` as shown, call `_cat/shards`, and map shard groups 0 and 1 onto the actual nodes. Send a PUT with a fixed `_id`. Explain why only one primary shard processes the document even though the index has two primaries.

**Expected outcome:** distinguish "number of primaries in the index" from "number of primaries handling a single document write."

### Exercise 2 — Analyze the response when a replica is missing

In a **controlled test cluster**, compare a `STARTED` replica against an unassigned replica. Write a document with default settings and with `wait_for_active_shards=all&timeout=30s`. Record the HTTP status, `_shards`, and cluster health.

**Expected outcome:** explain why one active primary can be enough to start a write by default, whereas `all` is a pre-operation check. Never simulate failures on a production cluster or delete real data for tests.

### Exercise 3 — Compare realtime GET and near real-time search

Write a document with `refresh=false`; call `GET /_doc/id` then `_search`. Next, test `refresh=wait_for` on another document and check search after the response returns.

**Expected outcome:** observe the visibility delay while explaining why refresh is not synonymous with replication or backup.

### Exercise 4 — Intentional update conflict

Read a document to retrieve `_seq_no` and `_primary_term`. Perform an update that modifies the document, then attempt a write using the **old** seq_no/term pair.

**Expected outcome:** the second request returns 409; explain how OCC prevents overwriting based on stale state.

### Exercise 5 — Bulk and per-item analysis

Send a bulk request containing two valid documents and one document intentionally using the wrong type for `total_vnd` in a test environment. Inspect `errors`, per-item statuses, and how many documents succeeded.

**Expected outcome:** understand that bulk can partially succeed even with an overall HTTP 200 status, and retry only appropriate failed items.

## 13. Review questions

1. Why does the coordinating node not necessarily store the primary of the document whose write request it receives?
2. For an index with 2 primaries and 1 replica, how many shard groups receive a single document write? Under healthy conditions, how many copies does that group have?
3. Which shard does `_routing` affect? What happens if routing is wrong during an ID-based read?
4. Why is `wait_for_active_shards=all` not equivalent to "every replica has durably persisted the write"?
5. What roles do `_seq_no` and `_primary_term` play in OCC and failover?
6. Why can `GET /_doc/id` see a document while `_search` does not yet see it?
7. When a replica is failing, under what conditions can a write response still succeed?
8. Why must you still check `errors` and individual items when bulk returns HTTP 200?
9. When should you use `op_type=create`, when do you need OCC, and when can a retry cause an overwrite?
10. Why do replicas not replace snapshots/backups?

## 14. Knowledge summary

For a document write operation, the **coordinating node** receives the request and routes it to the **primary shard** of the appropriate shard group. The **primary** processes the change, assigns ordering metadata, writes locally, and forwards the operation to **in-sync replicas**. Once processing and any replication error handling finish, the result returns through the coordinating node to the client.

When analyzing a write request, ask three separate questions: **was the request acknowledged**, **to what extent is the change protected against failures**, and **can search queries see the change yet**. From here, you can continue into recovery, shard allocation, translog, refresh, replication, concurrency control, and indexing throughput tuning. These concepts apply equally when using Java or Spring Data Elasticsearch: the write API call may look simple, yet reliability depends on how the cluster operates and how the application handles responses.
