# vBuckets, Data Partitioning, and Key-Based Request Routing in Couchbase

> **Chapter:** Couchbase Foundations  
> **Module:** `SPRING_DATA_COUCHBASE` — building the data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; connecting partitioning to collection design, CAS, TTL, transactions, consistency, and reactive APIs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **vBucket**, **bucket**, **Data node**, **active vBucket**, and **replica vBucket**.
2. Trace how a document ID maps to a partition and then to a Data node to serve a key-value (KV) operation.
3. Understand the role of the SDK's **cluster configuration / vBucket map** during cluster rebalance or failover.
4. Explain why a document ID does not need to change when moved between nodes.
5. Distinguish the KV path by ID from the SQL++ path by attribute, and identify the exact layer causing slowdowns.
6. Recognize hot keys, replica lag, timeouts, ambiguous retries, and durability requirements.
7. Apply this knowledge to synchronous or reactive Spring Data Couchbase without manually writing partitioning logic.

## 2. From Document to Logical Partition

Couchbase stores documents in **bucket → scope → collection → document**. For instance, document `order::1001` may live in the `commerce.sales.orders` collection.

~~~text
Bucket: commerce
└── Scope: sales
    └── Collection: orders
        ├── order::1001
        ├── order::1002
        └── order::1003
~~~

Even though a collection has a single logical name, its documents do not reside on a single machine. The **Data Service** distributes a bucket's data across multiple Data nodes using logical partitions called **vBuckets** (*virtual buckets*).

~~~mermaid
flowchart TD
    B["Bucket commerce"]
    V0["vBucket V0"]
    V1["vBucket V1"]
    V2["vBucket V2"]
    V3["vBucket V3"]
    A["Data node A"]
    C["Data node B"]
    D["Data node C"]
    B --> V0
    B --> V1
    B --> V2
    B --> V3
    V0 --> A
    V1 --> C
    V2 --> D
    V3 --> A
~~~

*Only four vBuckets are shown for illustration; the actual count and distribution are managed by Couchbase.*

| Concept | Role | What Not to Confuse It With |
|---|---|---|
| **Bucket** | High-level data/resource space | Not a single Data node |
| **Scope** | Logical domain grouping of collections | Does not have its own separate physical partitioning |
| **Collection** | Keyspace for storing/querying documents | Not forced to stay on one node |
| **Document ID** | Document identifier within a collection | Not the vBucket ID |
| **vBucket** | Logical partition holding a slice of bucket data | Not created manually by applications |
| **Active vBucket** | Copy currently serving standard KV operations | Not synonymous with all replica copies |
| **Replica vBucket** | Partition copy on another node | Not an independent backup |
| **Data node** | Machine running the Data Service, holding many partitions | Not determined by ID prefixes |

**A single vBucket can hold documents from multiple collections within the same bucket.** Collections define the document namespace; vBuckets solve data distribution and routing. The full path of a record still consists of **bucket, scope, collection, and document ID**.

## 3. Why Does Couchbase Use vBuckets?

Suppose an application manually mapped each document directly to a server:

~~~text
order::1001 → server-1
order::1002 → server-2
~~~

When servers are added or removed, keys must relocate; applications risk holding stale routing logic.

vBuckets introduce an indirection layer:

~~~text
Document ID → partition function → vBucket → active Data node
~~~

When a cluster adds or removes Data nodes, Couchbase can move vBuckets instead of requiring applications to change document IDs. This indirection enables:

- **Horizontal scaling:** spreads active vBuckets and KV load across multiple Data nodes.
- **Data balancing:** moves partitions to rebalance storage capacity and compute resources.
- **Fault recovery:** an eligible replica can be promoted to active during failover.
- **Targeted routing:** the SDK sends KV requests directly to the node holding the active vBucket rather than broadcasting to all Data nodes.

The number of vBuckets in a bucket is managed by Couchbase; a typical Couchbase bucket has many vBuckets (commonly described as 1,024 partitions in standard deployments). **Do not hard-code this number in your application** or assume every bucket type/version uses the exact same configuration.

## 4. How Couchbase Determines Where a Document Lives

### 4.1. From Document Key to vBucket

When calling `get("order::1001")`, the Couchbase Java SDK uses the **key** and protocol-supported partitioning metadata to compute the operation's vBucket. The SDK consults the bucket's **vBucket map** to see which node owns the active copy.

Conceptually, you can picture this pseudocode:

~~~text
vBucketId = partitionFunction(documentKey, bucketConfiguration)
dataNode = clusterMap.activeOwner[vBucketId]
sendKvRequest(dataNode, collection, documentKey)
~~~

The snippet above only illustrates **conceptual logic**, not actual API functions. Do not replace it with `String.hashCode() % nodeCount` or an arbitrary hash; routing algorithms and protocols are managed by the Couchbase SDK.

Besides the document ID, the SDK also handles **bucket, scope, and collection** information, including collection metadata required by the protocol. Two collections can use identical IDs while remaining two separate documents. Never guess document placement from collection names or ID prefixes.

### 4.2. Lifecycle of a KV Operation

~~~mermaid
sequenceDiagram
    participant A as Spring Data Application
    participant S as Couchbase SDK
    participant M as vBucket map
    participant D as Active Data node
    A->>S: findById("order::1001")
    S->>M: Compute vBucket + look up node
    M-->>S: vBucket Vx → Data node B
    S->>D: KV Get(keyspace, ID)
    D-->>S: JSON body + CAS
    S-->>A: OrderDocument
~~~

The SDK fetches and updates the cluster configuration on bootstrap/connect and whenever topology changes. It is designed to manage protocol-level routing and retries so the business layer does not need to know the physical storage location of a document.

### 4.3. Key Prefixes Are Not Physical Grouping

These IDs:

~~~text
tenant::42::order::1001
tenant::42::order::1002
tenant::42::order::1003
~~~

do not automatically land in the same vBucket or on the same node. The key-based partition function can scatter documents even when they share a common prefix. Therefore:

- Prefixes are helpful for **naming conventions**, not a tool to co-locate data on the same server.
- To filter by tenant, status, or timestamp, use **JSON fields + SQL++ + appropriate indexes**.
- Do not rely on lexicographical ID order to scan "all latest orders."
- A heavily accessed **hot key** can still create a bottleneck on its active vBucket/node.

## 5. The vBucket Map and Routing During Topology Changes

The **cluster map** describes services and current active/replica vBucket locations. When initializing a connection, the SDK uses seed addresses to bootstrap, discover nodes, and receive the configuration. A seed address is a **starting point**, not a single Data node serving all KV operations.

Consider a hypothetical map:

| Sample vBucket | Active Owner | Replica Owner |
|---|---|---|
| `V0` | A | B |
| `V1` | B | C |
| `V2` | C | A |
| `V3` | A | C |
| `V4` | B | A |
| `V5` | C | B |

This is an **instructional table**, not the real vBucket count or distribution algorithm. Suppose `order::1001` maps to `V4`; the SDK routes KV requests to B. If the cluster moves active `V4` to C, the document ID remains `order::1001`. Only the owner map changes.

### 5.1. Stale Configuration and `NOT_MY_VBUCKET` Responses

During a rebalance or failover:

~~~text
Old map: V4 → node B
New map: V4 → node C
SDK sends request to B using old map
B may respond with NOT_MY_VBUCKET
SDK refreshes configuration and retries per policy
Subsequent request is routed to C
~~~

**`NOT_MY_VBUCKET` (NMVB)** can occur when the client's map lags behind the cluster. It is a partition-ownership signal, **not an indication that the document was deleted**.

The official SDK includes topology-refresh and retry mechanisms. Applications still need deadlines, idempotency, and final error handling; do not catch NMVB and build an infinite retry loop in business logic.

### 5.2. Bootstrap/Routing Errors

If the SDK can reach the seed node but cannot reach other Data nodes, KV requests may time out. Check DNS, TLS, firewalls, published/advertised addresses, and connectivity to **all required services/nodes**, especially behind NAT, Kubernetes, containers, or private networks.

## 6. Active and Replica vBuckets

In a bucket configured with data replicas, each active vBucket can have one or more **replica vBuckets** distributed across other Data nodes, depending on node count, capacity, and cluster policy.

~~~text
vBucket X
  active  → Data node A
  replica → Data node B

vBucket Y
  active  → Data node B
  replica → Data node C
~~~

### 6.1. Active Serves Standard KV Operations

`get`, `insert`, `upsert`, `replace`, and `remove` normally target the **active owner**. Most Spring Data code does not need to know where replicas reside.

Having replicas does not mean `get(id)` automatically load-balances across active and replica copies. If an application wants to read from replicas, it must use the corresponding API and accept its consistency constraints.

### 6.2. Replica Reads Can Return Stale Data

Java SDK APIs such as `getAnyReplica`/`getAllReplicas` (where supported by the SDK version) can return results from replicas, and replicas may lag behind the active copy.

| Operation | Typical Read Path | Notes |
|---|---|---|
| `collection.get(id)` | Active vBucket | Standard KV path for a single ID |
| `collection.getAnyReplica(id)` | An available active/replica copy per API | May return stale data |
| `collection.getAllReplicas(id)` | Available copies per API | May reflect different freshness levels |
| SQL++ query | Query + Index, possibly Fetch from Data | Affected by scan consistency and index lag |

Do not use replica reads for payment workflows or operations requiring read-your-own-writes without explicit freshness validation and handling rules.

### 6.3. Do Not Confuse Replica Types

- **Data replica:** vBucket copy supporting Data Service failover/recovery.
- **Index replica:** copy of a Global Secondary Index supporting SQL++ availability.
- **Backup:** an independent data copy for recovering from accidental deletes, bad writes, or major disasters.

Data replicas **do not** replace index replicas or backups. If the Query/Index Service lacks fault tolerance, SQL++ can still become unavailable even while KV keeps working.

## 7. Rebalance: Moving Partitions Between Nodes

**Rebalance** is the process of redistributing vBuckets/services when adding, removing, or rearranging nodes in a cluster. For the Data Service, it can move both active and replica vBuckets.

~~~text
Before: active V4 on node B
After:  active V4 on node C

Document ID unchanged: order::1001
Bucket/scope/collection unchanged: commerce.sales.orders
SDK uses updated map to route KV requests to C
~~~

During rebalance, the cluster transfers data and coordinates state updates; this consumes CPU, memory, disk, and network bandwidth and can temporarily increase latency/timeouts. Impact depends on live traffic and cluster health.

Monitor:

1. Cluster rebalance progress and status.
2. Disk and memory capacity on existing and newly added Data nodes.
3. KV p95/p99 latency, timeouts, retries, and topology update errors.
4. Concurrent index builds, data imports, or heavy batch jobs.
5. Replica/durability constraints while vBuckets are migrating.

**Adding a Query-only node** can increase SQL++ throughput without directly adding Data nodes holding vBuckets. Do not equate "adding a node to the cluster" with "data vBuckets are now distributed onto the new node"; verify which services each node runs.

## 8. Failover and Active Owner Changes on Node Failure

Suppose vBucket `V4` has its active copy on node B and a replica on node A. When B becomes unavailable, the cluster can perform a **failover** and promote an eligible replica to active, depending on data state, configuration, safety conditions, and operational policy.

~~~mermaid
flowchart TD
    K["Document ID → vBucket V4"]
    B["Node B: active V4"]
    A["Node A: replica V4"]
    F["Node B fails / failover"]
    P["Eligible replica promoted to active"]
    M["New cluster map"]
    S["SDK updates owner and reroutes"]
    K --> B
    B --> F
    A --> P
    F --> P
    P --> M
    M --> S
~~~

Do not assume failover is **automatic, instantaneous, zero-downtime, or lossless** in every scenario. Having sufficient valid replicas, enough nodes, quorum/system prerequisites, and proper failover settings is critical.

| Operation | Primary Goal | What to Monitor |
|---|---|---|
| **Failover** | Transfer ownership when a node can no longer serve safely | Replica freshness, availability, RPO/RTO |
| **Rebalance** | Adjust vBucket/service distribution | Migration cost, duration, and added load |
| **Recovery** | Return a node/data to operational state | Data resync, capacity, replica placement |
| **Backup/restore** | Recover from an independent copy | Data completeness and restorability |

For critical writes, merely having replicas does not guarantee a write was synchronously replicated before returning success. Understand mutation **durability semantics** and test against business requirements.

## 9. Durability, Timeouts, and Retries

### 9.1. Synchronous Durability

In supported Couchbase versions, mutation operations can request synchronous durability levels:

| Level | General Meaning |
|---|---|
| Default (no extra synchronous durability) | Acknowledged under standard write semantics; may not satisfy advanced replication/persistence guarantees |
| `MAJORITY` | Replicated to a majority of nodes involved in the durability mechanism |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Replicated to a majority and persisted on the active node |
| `PERSIST_TO_MAJORITY` | Persisted to a majority as required by the durability mechanism |

Durability strengthens mutation guarantees in appropriate failure scenarios, at the cost of additional coordination and potential latency. It does not replace **transactions, backups, or idempotency**, and depends on bucket type, replicas, and version.

### 9.2. A Timeout Does Not Prove a Write Failed

Imagine an API:

~~~text
POST /orders
  → sends insert(order::1001)
  → server commits write, but response is lost on the network
  → client observes timeout
~~~

If the client generates a new ID on every retry, it may create two orders for one request. If the client reuses the same ID and retries `insert`, a duplicate-key response helps determine state and return the proper business result.

Distinguish:

- Retrying **KV reads** is usually easier to manage than retrying operations with write side effects.
- For **ambiguous mutations**, verify state using the document ID/idempotency key before re-executing the action.
- The SDK applies transport/routing retry policies; the business layer must enforce its own retry/idempotency semantics.
- Never turn every failure into an unbounded retry loop; set deadlines, attempt caps, and metrics.

### 9.3. CAS and Document IDs

CAS is Couchbase-managed version metadata used to detect **concurrent overwrites on a single document**. It is distinct from the vBucket ID:

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;
import com.couchbase.client.java.kv.GetResult;

GetResult current = orders.get("order::1001");
orders.replace(
    "order::1001",
    current.contentAsObject().put("status", "SHIPPED"),
    replaceOptions().cas(current.cas())
);
~~~

If the document was modified after the read, CAS no longer matches and the operation is rejected. CAS does not indicate which Data node/vBucket holds the document, and a single CAS does not provide multi-document atomicity.

## 10. Distinguishing KV Routing from SQL++ Routing

This distinction is crucial when building a data access layer with Spring Data Couchbase.

~~~mermaid
flowchart LR
    A["Spring Data / Couchbase SDK"]
    D["Data Service<br/>active vBucket"]
    Q["Query Service<br/>SQL++"]
    I["Index Service<br/>GSI"]
    A -->|"get / insert / replace by ID"| D
    A -->|"query by attribute"| Q
    Q -->|"index scan"| I
    Q -->|"Fetch document when needed"| D
~~~

### 10.1. KV by ID

~~~java
OrderDocument found = orderRepository.findById("order::1001")
        .orElseThrow();
~~~

A typical `findById` operation uses KV straight to the active vBucket. It needs neither a primary index nor a GSI.

### 10.2. SQL++ by Field

~~~sql
SELECT META(o).id AS id, o.status, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = "PAID"
ORDER BY o.createdAt DESC;
~~~

This query goes through the Query Service; it typically requires the Index Service and an appropriate secondary index, such as:

~~~sql
CREATE INDEX ix_orders_tenant_status_created
ON `commerce`.`sales`.`orders`(
    tenantId, status, createdAt DESC
);
~~~

**Adding Data nodes can boost KV capacity**, but it will not fix a SQL++ query missing an index. Conversely, adding Index nodes does not necessarily speed up `get(id)`. To analyze SQL++ queries, use `EXPLAIN` and inspect the query plan.

GSI updates can lag behind KV mutations. Thus, a query using default scan consistency might not see a newly written document yet; depending on requirements, use `request_plus`/mutation state where supported, or perform a KV read if the ID is known. This is an index freshness issue, not necessarily a vBucket routing error.

## 11. Spring Data Couchbase and vBuckets

### 11.1. Entity Mapping

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String status;
    private Long total;

    // Constructors/getters/setters omitted.
}
~~~

`@Scope` and `@Collection` specify the keyspace in Spring Data versions that support them. `@Id` identifies the document ID; `@Version` typically maps to CAS optimistic locking. **No annotation pins a document to node A or node B.**

### 11.2. Synchronous Repository

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status);
}
~~~

- `findById(id)`, `save(entity)`, and `deleteById(id)` are ID-based operations (typically using KV; exact semantics follow the framework).
- `findByTenantIdAndStatus(...)` is an attribute-based derived query (typically using SQL++ and a GSI).
- When tuning, inspect the actual SQL++ generated by Spring Data; some mappings add an entity discriminator predicate such as `_class`.

### 11.3. `CouchbaseTemplate`

`CouchbaseTemplate` provides entity operations with finer control. Even when calling template APIs instead of repositories, **the Couchbase SDK still handles** key partitioning and Data node selection for KV operations. When the template executes SQL++, performance also depends on the Query/Index Services.

Cluster connections should be managed and reused across the Spring Boot application lifecycle rather than creating a new cluster connection per request.

### 11.4. Reactive Repository

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    Flux<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status);
}
~~~

~~~java
reactor.core.publisher.Mono<OrderDocument> result =
        reactiveOrderRepository.findById("order::1001");
~~~

Reactive APIs change asynchronous I/O handling and pipeline composition, **not the vBucket routing algorithm**. High concurrency can boost throughput, but also amplifies load on Data nodes and hot keys if concurrency limits, deadlines, and backpressure are not properly bounded.

## 12. Hot Keys, Hot vBuckets, and Load Skew

### 12.1. Hot Keys

A `product::homepage` document read 100,000 times per second will continue routing to the active owner of its vBucket under normal KV reads. Adding Data nodes **does not automatically split a hot document across multiple active owners**.

Options to evaluate:

- Cache at the application/CDN layer if data permits bounded staleness.
- Optimize document size and network call frequency.
- Consider replica reads if business rules tolerate slightly staler data.
- For high-write counters, design **sharded counters** and periodic aggregation where appropriate.
- Apply rate limiting/concurrency caps when endpoints face traffic spikes.

### 12.2. Hot vBuckets Are Not Always Caused by One Key

A vBucket may happen to hold many large documents, a cluster of frequently accessed keys, or skewed tenant traffic. Equal active vBucket counts across nodes **do not guarantee equal CPU, memory, and disk I/O**.

Monitor actual load per node, collection, and operation, and account for client behavior. Never assume load is balanced just by counting nodes.

### 12.3. Does a Tenant ID Pin Data to the Same Node?

IDs like `tenant::42::order::1001` prevent collisions and keep naming consistent. However, the `tenant::42` prefix **is not a directive placing all tenant 42 documents on the same node**.

To query a tenant's orders, store `tenantId` in JSON and create a GSI matching your query pattern. If a special tenant requires physical resource isolation, evaluate separate buckets, scopes/collections, RBAC, and topology—not just key prefixes.

## 13. Troubleshooting at the Right Layer

| Symptom | Where to Check | Verification Steps |
|---|---|---|
| KV timeouts rise when adding a Data node | Rebalance, Data CPU/disk/network, SDK retries | Correlate timing, p95/p99 latency, and vBucket migration progress |
| Repeated `NOT_MY_VBUCKET` | SDK configuration, routing/advertised addresses | Check map refresh and network connectivity between client and all Data nodes |
| Specific IDs are noticeably slow | Hot key, overloaded vBucket/node | Inspect request distribution, document body size, and caching |
| Replica read returns stale state | Replica lag / replica read semantics | Check consistency requirements; switch read path if needed |
| `get(id)` is fast, SQL++ is very slow | Query/Index Service, GSI, scan/sort | Run `EXPLAIN`, measure query latency separately |
| Newly written doc missing in SQL++ | GSI lag; scan consistency | Use KV or `request_plus` as appropriate |
| Timeout after mutation; retry creates duplicate | Missing idempotency | Use deterministic IDs; check state after ambiguous outcomes |
| Errors when a node drops | Replicas/failover/durability, network | Check cluster health and RPO/RTO targets |
| SDK sees seed node but not remaining nodes | Firewall, DNS, TLS, routing | Verify node addresses advertised by the cluster |
| `DocumentNotFound` for a known ID | Wrong keyspace/ID, TTL, or deleted data | Verify bucket/scope/collection before blaming vBuckets |

Recommended diagnostic flow:

1. Determine whether this is **KV by ID** or **SQL++ by field**.
2. Verify bucket, scope, collection, ID, RBAC, and TTL.
3. Check whether the cluster is undergoing rebalance, failover, network changes, or node failure.
4. Confirm the SDK can reach every required Data node and refresh topology.
5. Measure CPU, memory, disk, network, and latency per Data node.
6. Compare failing IDs against other IDs to spot hot keys/vBuckets.
7. Tune retries, deadlines, resources, or access patterns based on evidence; re-verify SLOs.

## 14. Practice Exercises

### Exercise A — Path by Document ID

An application calls `repository.findById("order::1001")`. The document belongs to an active vBucket on node B.

1. Does the request need the Query/Index Service?
2. If you add a Query node, does the active vBucket automatically move?
3. Must the document ID change if the active vBucket moves to C?

**Hint:** KV paths to the Data Service do not need a GSI; adding a Query-only node does not add Data capacity; the ID stays unchanged.

### Exercise B — SDK Using a Stale Map

During rebalance, vBucket `V4` moves from B to C. The SDK still sends a request to B using its stale map.

1. What response may occur?
2. Which component refreshes the cluster map and retries?
3. Should business code manually hash the ID to pick C?

**Hint:** `NOT_MY_VBUCKET`; the SDK manages topology, while the application manages timeouts and retry semantics.

### Exercise C — Comparing Active and Replica

A document just transitioned `NEW → PAID`. Immediately afterward, `get(id)` returns `PAID`, whereas a replica read might still return `NEW`. Explain why and recommend the proper read path for payment confirmation.

### Exercise D — Adding Nodes Still Feels Slow

A cluster has six Data nodes, and a single `product::homepage` document generates extreme load. Why might adding a seventh Data node fail to help? Propose a caching and rate-limiting strategy, and describe the consistency risk of using replica reads.

### Exercise E — Safe Retries

An application creates an order document and hits a timeout after sending `insert`. Compare two retry strategies: generating a new ID vs. reusing the original ID/idempotency key. Propose how to handle a duplicate-document error after a retry.

### Exercise F — KV vs. SQL++

API A reads an order by ID; API B filters by `tenantId` and `status`. Identify the roles of the Data/Query/Index Services, the required index types, and appropriate metrics for each API.

## 15. Implementation Checklist

- [ ] Use a supported SDK/Spring Data version and let the SDK manage the vBucket map and routing.
- [ ] Define the exact bucket/scope/collection and document ID.
- [ ] Never hash document IDs or pick Data nodes manually in business code.
- [ ] Verify DNS, TLS, firewalls, and connectivity to all nodes/services the SDK needs.
- [ ] Use KV for ID-based lookups; use SQL++ and GSIs for attribute-based queries.
- [ ] Design stable document IDs and idempotency for creation operations.
- [ ] Configure replicas and durability according to business fault-tolerance goals.
- [ ] Never assume replica reads have the same freshness as active reads.
- [ ] Understand the differences among failover, rebalance, recovery, and backup.
- [ ] Monitor p95/p99 KV latency, timeouts, NMVB/retries, node resources, and rebalance state.
- [ ] Investigate hot keys/hot vBuckets when load is skewed instead of blindly adding nodes.
- [ ] Distinguish CAS, scan consistency, and transactions from partitioning logic.
- [ ] For reactive flows, bound concurrency and backpressure under high request volume.

## 16. Summary

**vBuckets are logical partitions that let Couchbase map document IDs to Data nodes while still allowing data to move as the cluster changes.** The SDK computes the vBucket from the key, consults the cluster map for the active owner, and routes KV requests directly. When rebalance or failover moves a vBucket, document IDs stay unchanged and the SDK updates its routing information.

In **Spring Data Couchbase**, repositories, `CouchbaseTemplate`, and reactive APIs all rely on this Couchbase SDK partitioning mechanism. Understanding vBuckets is especially helpful when diagnosing post-failover errors, timeouts during rebalance, hot keys, and the difference between ID-based KV operations and attribute-based SQL++ queries.
