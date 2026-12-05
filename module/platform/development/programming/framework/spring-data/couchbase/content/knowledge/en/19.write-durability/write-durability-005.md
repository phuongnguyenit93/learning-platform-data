# Replica Count Conditions and Cluster Configuration for Write Durability in Couchbase

> **Chapter:** Write Durability  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; coordinating buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive API choices to ensure performance, consistency, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **bucket-configured replica count**, **vBucket replica copies actually placed on Data nodes**, and **required majority** for Sync Writes.
2. State the conditions for Couchbase to satisfy `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, and `PERSIST_TO_MAJORITY` on each bucket type.
3. Explain why **a cluster with many nodes does not mean a document has many copies**, and why Query/Index nodes do not replace Data replicas.
4. Correctly use the current limits table: buckets can be configured with 0–3 replicas, yet **Sync Writes only support 0–2 replicas** in current Couchbase Server.
5. Analyze the impact of failover, missing replicas, rebalance, server groups, network/disk, and quorum conditions on write availability.
6. Distinguish **cluster minimum replica count** from **bucket minimum durability level**, avoiding treating them as the same attribute.
7. Verify topology, policies, and Spring Data/Java SDK applications before rolling out a new durability requirement.
8. Build fault-test scenarios, handle `ambiguous` write outcomes with idempotency, and collaborate effectively with DBA/SRE on RPO/RTO.

## 2. Problem: Order Writes Must Survive Node Failures

An `order-service` application uses Spring Data Couchbase, with keyspace:

~~~text
Bucket: commerce
Scope: sales
Collection: orders
Document ID: tenant::42::order::1001
~~~

Illustrative document:

~~~json
{
  "tenantId": "42",
  "status": "CONFIRMED",
  "total": 1490000,
  "currency": "VND",
  "schemaVersion": 1
}
~~~

Product specifies the requirement:

> After the API reports the order was successfully received, the data must have a basis to survive when a Data node fails within the chosen guarantee scope; if that level cannot be confirmed, the API must not pretend success.

A developer adds to the write call:

~~~java
insertOptions().durability(DurabilityLevel.MAJORITY)
~~~

However, this code **does not automatically resolve** infrastructure questions:

- How many replicas are configured on the `commerce` bucket?
- Are there enough **Data nodes** to place copies on distinct nodes?
- Are any replicas currently missing or failed over?
- Is the bucket **Couchbase** or **Ephemeral**; does the requested level require persistence?
- If one Data node fails, can the remaining operational copies form a majority?
- Could auto-failover remove the nodes holding newly committed copies?
- Does the bucket have a minimum durability or a guarantee-relaxing setting such as durability fallback?
- Can the SDK receive `ambiguous` on timeout even if the server already committed?

This is why the lesson focuses on **the infrastructure conditions that make durability actually feasible**, rather than merely repeating enum names.

## 3. Documents Are Written to the Active vBucket, Not Every Data Node

Couchbase partitions a bucket into **vBuckets**. Each vBucket has one **active** copy and, depending on configuration, **replica** copies. Copies are placed on different Data nodes for fault tolerance.

~~~mermaid
flowchart LR
    App["Spring Data / Java SDK"]
    Router["SDK cluster/vBucket map"]
    A["Data node A<br/>active V42"]
    B["Data node B<br/>replica V42"]
    C["Data node C<br/>replica V42"]
    Q["Query Service"]
    I["Index Service"]
    App --> Router
    Router -->|"KV mutation"| A
    A -->|"Replication"| B
    A -->|"Replication"| C
    App -.->|"SQL++"| Q
    Q -.-> I
~~~

The diagram illustrates **two replicas** of vBucket V42. Other vBuckets have their active on B or C; **there is no single cluster-wide "master node."**

Rules to remember:

- KV by `document ID` uses the **Data Service**, routing to the vBucket's active owner.
- A replica is a copy of a **vBucket**, not an independent full copy on every Data node.
- The Query Service and Index Service have different duties; adding a **Query-only node** does not add a Data replica.
- Index replicas and Data replicas are **two different configurations**. Having GSI replicas does not make `MAJORITY` easier to satisfy.
- The official SDK receives the cluster map and handles routing; applications should not compute target nodes manually from tenant prefixes.

### 3.1. Four questions to understand actual copy count

For a vBucket associated with orders, ask:

1. What `replicaNumber` does the bucket desire?
2. How many Data nodes in the cluster are currently eligible to place copies?
3. On which nodes are the active and each replica **actually placed and healthy**?
4. Do those nodes belong to different failure domains?

Looking only at "Replicas: 2" in bucket configuration while skipping questions 2–4 is insufficient for production durability.

## 4. Bucket Replica Count: Desired Value vs. Actual State

Current Couchbase Server allows configuring `replicaNumber` on a bucket as **0, 1, 2, or 3**. This value describes the number of replicas the system **wants to place**, not instant proof that all replicas already exist and are ready.

Couchbase Server REST API documentation notes an easily overlooked detail: if the requested replica count **exceeds placement capacity due to too few nodes**, the configuration change may still be accepted; the system creates as many copies as possible and adds the remaining copies when new nodes join.

| Desired configuration | Minimum Data nodes to place active + replicas on separate nodes | Must verify |
|---|---:|---|
| `replicaNumber=0` | 1 | No Data replica for vBuckets |
| `replicaNumber=1` | 2 | Active and replica on different nodes, replica healthy |
| `replicaNumber=2` | 3 | Active and two replicas on different nodes, sufficient resources |
| `replicaNumber=3` | 4 | Can use standard replication; **Sync Writes not supported** per current Server docs |

**Key distinction:** the system may accept `replicaNumber=2` when the cluster does not yet have three Data nodes, yet you must not assume three safe, always-ready copies exist. Check vBucket distribution, missing replicas, and rebalance status.

### 4.1. Three cluster nodes do not necessarily mean three Data nodes

Example:

~~~text
Node A: Data Service
Node B: Query Service
Node C: Index Service

Bucket commerce: replicaNumber = 2
~~~

The cluster has three nodes yet only **one Data node**. This topology does not have three copies per vBucket. To place 1 active and 2 Data replicas, **at least three eligible nodes running the Data Service** are needed.

### 4.2. One Data node running multiple services

A node running Data + Query/Index still counts as **one Data node**, not two or three copies across distinct failure domains. What matters is the number of **independent hosts** able to hold actives/replicas, not the number of services on a single host.

## 5. Majority Table and Current Sync Writes Limits

**Current Couchbase Server supports Sync Writes on buckets with up to two replicas.** Official documentation states:

| Configured replicas | Expected total active + replica copies | Data nodes needed for majority | Sync Writes support |
|---|---:|---:|---|
| **0** | 1 | **1** | Yes, but no protection if the sole Data node is completely lost |
| **1** | 2 | **2** | Yes |
| **2** | 3 | **2** | Yes |
| **3** | 4 | Not applicable | **Sync Writes not supported** |

Intuitively, majority with `N` members can be understood as:

~~~text
majority(N) = floor(N / 2) + 1
~~~

However, **do not apply this formula to infer that `3 replicas → 3/4 quorum` is a supported durable write configuration**. Current Couchbase Server limits Sync Writes to 0, 1, or 2 replicas. Attempting a Sync Write on a bucket with three replicas may return `EDurabilityImpossible`.

### 5.1. Why does 0 replicas still have "majority = 1"?

Because 1/1 is a mathematical majority. Yet when a vBucket's entire data resides on **one Data node**, reaching majority provides no replica to fail over to if that node is lost completely.

Therefore:

> **"Reaching majority" only provides fault-tolerance meaning when combined with actual topology/replicas.**

If the business requires surviving a Data node loss, never use a replica-less bucket just because `MAJORITY` returns success.

### 5.2. One replica: 2/2 condition

Suppose active is on A and replica is on B:

~~~text
vBucket V42: active A + replica B

Required MAJORITY = 2 copies.
A healthy, B healthy → can satisfy.
B unavailable → only A remains; 1/2 is not enough.
~~~

The application may still read/write certain regular KV operations, yet **`MAJORITY` durable writes for the affected vBucket cannot by default continue succeeding** while quorum is missing.

### 5.3. Two replicas: 2/3 condition

Suppose A is active, and B and C are replicas:

~~~text
vBucket V42: active A + replica B + replica C

Required MAJORITY = 2 copies.
A and B available, C temporarily down → can reach 2.
A and C available, B temporarily down → can reach 2.
Only A remains → not enough for 2.
~~~

This is a **logical quorum model**, not a promise that all operations will succeed after every failover. If active is lost, a replica must be promoted, and the cluster map and membership must update; the state of pending durable writes may differ.

### 5.4. What advantage do two replicas have over one?

With the same majority=2, two replicas leave **two out of three** copies available when one replica becomes unavailable. This improves the ability to satisfy quorum in some failure scenarios. In return:

- Requires at least **three Data nodes** for full placement.
- Increases disk/memory usage and replication traffic.
- Requires placement design across distinct failure domains.
- Still does not guarantee surviving the loss of **the two copies holding the majority** right after commit before the third catches up.

## 6. Background: Sync Writes Expose Only Committed Copies

Conceptually, a durable write has prepare, acknowledge, and commit stages. While a mutation is still pending and has not met required conditions, other clients must not observe it as committed.

~~~mermaid
sequenceDiagram
    participant App as order-service
    participant A as Active vBucket A
    participant B as Replica B
    App->>A: replace(orderId, MAJORITY)
    A->>B: Prepare/replicate pending mutation
    Note over A,B: Wait for majority per protocol
    B-->>A: Acknowledge
    Note over A,B: Conditions met and commit
    A-->>App: Successful MutationResult
~~~

While a durable write has not completed:

- Reading the document may see the **previous committed value**.
- Another mutation on the same key may encounter `SYNC_WRITE_IN_PROGRESS`.
- If timeout or failure prevents completion, the server has abort/rollback mechanisms per protocol.
- If the client loses connectivity at the uncertain moment, the outcome may be **ambiguous**.

Thus, do not "manually add polling to wait for replicas" in a Spring application. Use an **official `DurabilityLevel`** and handle errors properly.

## 7. Choosing a Bucket Type Compatible with the Level

Current Couchbase Server distinguishes **Couchbase buckets** (with persistence) and **Ephemeral buckets** (in-memory, without conventional persistence like Couchbase buckets).

| Bucket type | `NONE` | `MAJORITY` | `MAJORITY_AND_PERSIST_TO_ACTIVE` | `PERSIST_TO_MAJORITY` |
|---|---|---|---|---|
| **Couchbase** | Per default/policy | Supported when conditions met | Supported when conditions met | Supported when conditions met |
| **Ephemeral** | Per default/policy | Supported when conditions met | **Not supported because it requires disk persistence** | **Not supported because it requires disk persistence** |

This directly impacts environment design:

- Sessions/caches may fit Ephemeral in certain use cases if those data semantics are accepted.
- Orders/payments requiring persistence per strict RPO typically require a Couchbase bucket with suitable storage.
- Changing `DurabilityLevel` on the client alone **does not turn an Ephemeral bucket into a Couchbase bucket**.
- A bucket may have minimum durability; that level must also be valid for the bucket type.

Actual features, editions, and storage engines must be verified against the chosen Couchbase Server/Capella version.

## 8. Distinguishing Three Easily Confused Attributes

One dangerous configuration mistake is equating **replica count**, **replica minimum**, and **durability minimum**.

| Attribute | Scope | Meaning | Should NOT be confused with |
|---|---|---|---|
| `replicaNumber` | **Bucket** | Desired number of Data replicas per vBucket | Number of replicas actually placed/healthy |
| `minReplicasCount` | **Cluster policy** for creating new buckets | Minimum allowed replica setting **for buckets created after the policy change** | Forcing existing buckets to auto-increase replicas, or requiring Sync Writes |
| `durabilityMinLevel` | **Bucket** | Minimum durability level for mutations in the bucket | Minimum replica count or Data node count |

### 8.1. `minReplicasCount` can create a trap with Sync Writes

Couchbase Server has a minimum replica policy for new buckets, `minReplicasCount`, which can accept values within server-supported bounds. If an organization sets minimum replicas to **3** to increase replication for new buckets, then newly created three-replica buckets **cannot use Sync Writes** under current limits.

These are two separate decisions that must be coordinated: **more copies are not always compatible with the chosen durability mechanism**.

### 8.2. Cluster policy does not auto-modify existing buckets

Per REST docs, changing `minReplicasCount` affects **subsequently created buckets**; existing buckets are not automatically altered to match the new policy.

Example:

~~~text
Yesterday:
  bucket commerce already had replicaNumber=1

Today:
  cluster minReplicasCount=2

Result:
  commerce does not automatically change to replicaNumber=2.
  Newly created buckets must satisfy minimum=2.
~~~

### 8.3. Bucket policy does not create extra copies

If `durabilityMinLevel=persistToMajority` yet the bucket lacks replicas or disks cannot keep up, the policy does not "magically create" success conditions. Mutations may fail or time out. Actual topology, storage, and networking are required.

## 9. Minimum Durability and Effective Level

Couchbase Server allows setting minimum durability at the bucket; Java SDK mutations can also specify a level. **The server enforces the stronger level** between the client request and the bucket minimum when applicable.

| SDK / Spring Data request | Bucket minimum | Effective level to evaluate |
|---|---|---|
| `NONE` | `MAJORITY` | At least `MAJORITY` |
| `MAJORITY` | `NONE` | `MAJORITY` |
| `MAJORITY` | `PERSIST_TO_MAJORITY` | `PERSIST_TO_MAJORITY` |
| `PERSIST_TO_MAJORITY` | `MAJORITY` | `PERSIST_TO_MAJORITY` |

A stronger level does not replace replica conditions. **A bucket with 1 replica and only active healthy cannot reach 2/2 quorum** under normal conditions, even if a minimum level is set.

### 9.1. Why should bucket minimum levels be reviewed with applications?

A bucket may hold multiple collections shared across services:

~~~text
commerce
├── sales.orders      (business critical)
├── sales.sessions    (regenerable)
└── catalog.cache     (temporary)
~~~

If a strong minimum durability applies bucket-wide, session/cache mutations may also have to wait for that strong level. This can cause higher p99 latency and more write failures when replicas degrade. Conversely, relying solely on per-operation configuration risks a code path forgetting to pass the option and using a weaker level.

Deciding between **bucket minimum** and **per-operation** depends on data risk, service count, workloads, and code review processes.

## 10. When Do You Need at Least 2 or 3 Data Nodes?

### 10.1. Single Data-node lab

~~~text
Node A: Data Service
Bucket: replicaNumber=0
Durability: MAJORITY can reach 1/1 per supported semantics
~~~

Good for learning the API, yet **does not simulate surviving a Data node loss**. If the sole node/host is completely lost, there is no copy to promote.

### 10.2. Two Data-node lab

~~~text
Node A: Data Service
Node B: Data Service
Bucket: replicaNumber=1
Durability majority: 2/2
~~~

Provides a replica for failover, yet if A or B becomes unavailable for the relevant vBucket, durable writes requiring majority may be blocked. Also, **automatic failover has its own cluster conditions**; do not assume a two-node cluster auto-fails over like a three-node cluster.

### 10.3. Three Data-node lab

~~~text
Node A: Data Service
Node B: Data Service
Node C: Data Service
Bucket: replicaNumber=2
Durability majority: 2/3
~~~

Provides an extra copy compared to a one-replica setup, allowing quorum to be met when one copy becomes unavailable in certain scenarios. Still, in production note:

- Data nodes must have enough CPU, RAM, disk, and network to handle **N-1 load**.
- Active/replicas must be placed in appropriate failure domains.
- Auto-failover settings must not remove an entire majority holding newly committed mutations.
- Rebalance must finish after topology changes to restore distribution.
- Latency and error rates may rise during maintenance/failures.

### 10.4. One node with multiple services does not increase Data copies

For example, A runs Data+Query+Index, B runs Data+Index, and C runs Query only: the cluster has three nodes yet **two Data nodes**, so there are not three distinct Data hosts for 2 vBucket replicas. Check service assignments, not just node boxes on a dashboard.

## 11. Server Groups and Failure Domains

Placing active and replica on **different Data nodes** protects against single-node failure. Yet if both share the same rack or power source, a localized outage can knock out both.

Couchbase Server supports **Server Groups** to improve failure-domain awareness. Per documentation, active/replicas of the same vBucket can be placed across separate groups when properly configured.

~~~mermaid
flowchart LR
    App["App / SDK"]
    G1["Group / Zone A<br/>Data node A<br/>Active V42"]
    G2["Group / Zone B<br/>Data node B<br/>Replica V42"]
    G3["Group / Zone C<br/>Data node C<br/>Replica V42"]
    App --> G1
    G1 -->|"Replication"| G2
    G1 -->|"Replication"| G3
~~~

With 2 replicas, ideally have enough matching groups/failure domains to place **each copy in an independent location**, within supported features and topology.

### 11.1. Zone-aware replicas alone are not cross-region DR

Server Groups improve resilience against host/zone failures inside a single cluster, yet do not create **historical backups**, cross-region transactions, or zero-RPO DR. For losing an entire cluster zone or accidental deletion, you need backup/restore, cross-cluster replication/XDCR as supported, and drills.

### 11.2. Configuring groups does not change majority

Even if active/replicas span three zones, with 2 replicas the majority remains **2** per configuration. Server Groups affect **which independent failures can be tolerated**; they do not rewrite the quorum formula.

### 11.3. Sizing affects write durability

If one group has too few Data nodes, replica placement can create uneven CPU/memory/disk pressure and replication traffic. A `PERSIST_TO_MAJORITY` durable write must wait on storage at the required copies, so a bottleneck in a small group can drive up p99.

## 12. Check Data Replicas, Do Not Confuse Them with Index Replicas

The copy count relevant to durability is **the bucket's Data replicas**. Other concepts do not change the number of data copies participating in Sync Writes:

| Mechanism | Purpose | Counted toward Data durability majority? |
|---|---|---|
| Data vBucket replica | Replicates documents per vBucket | **Yes**, per semantics and state |
| GSI index replica | Protects secondary index availability | **No** |
| View index replica (if used) | Copy for the view index system | **No** |
| XDCR to another cluster | Asynchronous cross-cluster replication | **No** |
| Backup snapshot | Restores state from a saved point | **No** |
| Client retry | Retries operation after error | **No** |

For instance, a cluster with 1 Data replica and 2 index replicas still needs **2 Data copies** to satisfy `MAJORITY` on a 1-replica vBucket; index replicas cannot acknowledge mutations on behalf of Data nodes.

## 13. Changing Replica or Node Counts Requires Rebalance and Re-verification

Couchbase Server lets you modify a bucket's `replicaNumber`. Changing the desired copy count may require a **rebalance** to lay out or redistribute vBuckets.

Checklist items for change reviews:

1. Capture pre-change state: Data node list, server groups, bucket replica setting, vBucket availability.
2. Confirm sufficient nodes/capacity for the planned replica count.
3. Review bucket type, minimum durability, and the 3-replica Sync Writes conflict.
4. Pick a maintenance window and budget for data movement cost.
5. Execute following DBA/SRE runbooks; never improvise changes in production.
6. Monitor rebalance progress, active/replica vBuckets, KV p95/p99, and durability errors.
7. Once rebalance finishes, verify **actual copy counts** and failure-domain placement.
8. Run smoke/integration write tests at the required level and verify zero under-replicated vBuckets remain.

### 13.1. "Changing replica count succeeded" does not mean "all copies are healthy"

Per REST docs, when nodes are insufficient, Couchbase may place only the **maximum possible number of copies** and wait for more nodes. Checking an admin operation's response or UI setting is not enough. Verify the cluster map/replica status after rebalance.

### 13.2. Rebalance and durable writes

Couchbase continues serving operations during rebalance, yet in rare cases when an active vBucket moves right while a durable write is in flight, the client may receive an **ambiguous result**. The application must treat it as unverified rather than generating a new ID to retry.

## 14. Failover: Preserving the Majority Is the Goal

When an active node fails, the cluster can promote an eligible replica to active. This helps availability, yet durable write guarantees still depend on **which copies hold the mutation** and failover behavior.

### 14.1. A newly committed majority may not have reached the third replica yet

Example bucket with 2 replicas:

~~~text
A: active, has mutation M
B: replica, has mutation M
C: replica, has not received M yet

MAJORITY = 2 (A + B)
Client received durable write success.
~~~

If **both A and B** are failed over before C receives M, data can be lost even though M previously reached majority acknowledgment. Couchbase documentation describes this limitation; **majority protects against defined failures, not every sequence of multi-node failovers**.

### 14.2. Auto-failover and preserving majority

Couchbase Server Enterprise Edition provides auto-failover controls such as:

- `maxCount`: limits consecutive auto-failovers/nodes before admin intervention is required.
- `failoverPreserveDurabilityMajority`: prevents auto-failing over a Data node if doing so could lose durable write guarantees.

Per docs, the preserve-durable-writes setting applies specific restrictions to **Data nodes** and can be stricter about failover to protect data. Depending on policy, it may **temporarily reduce availability** by declining an unsafe failover.

### 14.3. Trade-off between availability and newly committed data

| Policy choice | Benefit | Risk/cost |
|---|---|---|
| Aggressively fail over faulty nodes | Can restore serving capability quickly | Failing over multiple majority-holding copies before replication finishes can lose mutations |
| Limit auto-failover | Preserves more mutation-holding copies | Some failed nodes remain un-failed-over automatically |
| Enable preserve durability majority | Prioritizes not losing copies holding durable writes | May block certain failovers needed for availability |
| Unreviewed manual failover | Allows emergency intervention | May accidentally remove the last copy holding recent mutations |

Never rely on one setting to claim "never lose data." Build concrete runbooks and drill failure scenarios.

## 15. When Majority Is Unavailable: Never Silently Downgrade Requirements

If the cluster cannot form a majority, a durable write may fail or yield an ambiguous outcome. Lowering the level in code as soon as an exception occurs changes the contract the API promised the business.

Current Couchbase Server provides a special bucket option `durabilityImpossibleFallback`, with REST API values such as `disabled` or `fallbackToActiveAck`. When fallback is enabled in supported cases, the server may report success based on active ack even when majority is unavailable.

### 15.1. Fallback is a degraded-guarantee state

Suppose a bucket has one replica; a node failover leaves majority unavailable. With fallback:

- The API may receive success when only active responds.
- However, writes reporting success now **no longer carry majority guarantees** as in normal operation.
- Transactions relying on durable writes also experience degraded guarantees.
- Treat this as a **data-risk change**, not simply flipping a switch to "fix availability."

Keep **disabled** by default unless organizational processes approve an exception with an RPO owner, alerts, a time limit, reconciliation, and a plan to turn it back off.

### 15.2. When can fallback NOT "save" operations?

If the vBucket's active owner is also unable to serve or the cluster lacks a valid Data Service route, you cannot assume fallback will make all operations succeed. It is an exceptional mechanism for majority conditions, **not a cure-all for infrastructure outages**.

## 16. Self-Managed Couchbase Server vs. Capella: Different Responsibilities, Same Requirements

Whether running **self-managed Couchbase Server** or **Couchbase Capella**, application logic must still specify durability requirements and handle errors. The main difference is **who configures and operates the cluster**.

| Task | Self-managed Server | Capella |
|---|---|---|
| Data node count and placement | DBA/SRE proactively designs and operates | Choose service-supported configuration/tier/deployment |
| Bucket replica count | DBA/SRE has permissions per version | Via tools/APIs/options exposed by deployment |
| Server Groups/failure domains | Operations configures per topology | Depends on HA model and service capabilities |
| Rebalance/failover | DBA/SRE executes per runbook | Provider manages many tasks; app still monitors impact |
| Durability per mutation | Java SDK/Spring Data code | Java SDK/Spring Data code |
| Minimum bucket durability | Admin-managed bucket policy | Per deployment features and permissions |
| Backup/RPO/RTO | Self-organized and drilled | Select supported policies; still must verify restores |

Do not assume every Capella deployment has identical replica counts, regions, HA features, or deep settings; verify what is **provided for your current tier**.

### 16.1. Key rule when switching environments

An application using `MAJORITY` on a self-managed 3-Data-node cluster with 2 replicas cannot simply swap the connection string to another deployment and assume **protection and failure-time write capability are equivalent**.

Verify bucket type, replica settings, placement/failure domains, minimum durability, Java SDK version, latency, and support matrix.

## 17. Spring Boot and Spring Data Couchbase: Configuring the Right Keyspace

Modern Spring Boot `application.yml` configuration example:

~~~yaml
spring:
  couchbase:
    connection-string: "${CB_CONNECTION_STRING}"
    username: "${CB_USERNAME}"
    password: "${CB_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${CB_BUCKET}"
~~~

In real configurations, placeholders are injected via environment variables or a secret manager. Never commit credentials in source code. For TLS endpoints, the scheme may be `couchbases://` per cluster/Capella config with an appropriate truststore.

### 17.1. Entity defaulting to majority

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document(durabilityLevel = DurabilityLevel.MAJORITY)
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

    // Constructor and accessors omitted.
}
~~~

### 17.2. Repository

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

~~~java
OrderDocument saved = orderRepository.save(order);
~~~

When the repository path uses entity metadata, `@Document(durabilityLevel = MAJORITY)` states the default requirement. **However, it does not change replica count** on the bucket and does not create Data nodes. Therefore:

- If the bucket has 0 replicas, majority is only 1 copy, providing no Data-node loss protection.
- If the bucket has 1 replica yet the node holding it is offline, majority writes may fail to complete.
- If the bucket has 3 replicas, Sync Writes are unsupported per current limits even though the annotation is valid Java.
- If the bucket has a stronger minimum durability, the server enforces that effective policy.

`@Version`/CAS serves to **detect writes based on stale versions**, not to confirm replication or persistence.

### 17.3. Do not "fix" by enabling durability on every query

`@Document(durabilityLevel = ...)` relates to **mutations**. SQL++ `findByStatus` goes through the Query/Index Service and has its own **scan consistency**. Never pick a durability level to fix index lag or missing GSI queries.

## 18. Java SDK: Mutations with DurabilityLevel

Below is a Java SDK 3.x example. Assume `orders` is a `com.couchbase.client.java.Collection` pointing to `commerce.sales.orders`.

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;

String orderId = "tenant::42::checkout::checkout-abc";
JsonObject body = JsonObject.create()
        .put("tenantId", "42")
        .put("status", "NEW")
        .put("total", 1490000);

MutationResult result = orders.insert(
        orderId,
        body,
        insertOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

Choosing `insert` over `upsert` is not because of durability, but for **create-only** semantics. If the document ID already exists, the application must verify whether it matches the previous business command.

### 18.1. Replace with CAS and active persistence

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;
import com.couchbase.client.core.msg.kv.DurabilityLevel;

var previous = orders.get(orderId);
var oldBody = previous.contentAsObject();

if (!"NEW".equals(oldBody.getString("status"))) {
    throw new IllegalStateException("Order is no longer in NEW status");
}

var next = oldBody.put("status", "PAID");

var saved = orders.replace(
        orderId,
        next,
        replaceOptions()
                .cas(previous.cas())
                .durability(DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE)
);
~~~

The snippet shows **CAS** and **durability** are two independent options:

- CAS checks that no other writer changed the order since it was read.
- Durability requires majority/persistence conditions per the level.
- Validation checks business invariants, which require fuller business logic in real applications.

### 18.2. Persistence across majority

~~~java
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

var checkpoint = JsonObject.create()
        .put("jobId", "close-day-2026-11-25")
        .put("state", "DONE");

orders.upsert(
        "checkpoint::close-day-2026-11-25",
        checkpoint,
        upsertOptions().durability(DurabilityLevel.PERSIST_TO_MAJORITY)
);
~~~

This example requires a supporting bucket type/storage engine and replica topology. `upsert` can replace an existing body, so use it for checkpoints when business logic permits; never use it carelessly for create-once.

### 18.3. Infrastructure conditions still govern success

Code with `PERSIST_TO_MAJORITY` cannot force replica disks to complete if:

- A replica is not placed on an active Data node.
- Storage does not support persistence levels.
- Replication networking is disrupted.
- The Data Service is overloaded or the cluster lacks majority.
- The bucket does not support Sync Writes with its current replica count.

In those cases the application must handle the error, rather than treating successful compilation as meeting RPO.

## 19. CouchbaseTemplate Override by Use Case

The Spring Data Couchbase fluent template supports specifying durability per operation in compatible versions:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public class CriticalOrderWriter {

    private final CouchbaseTemplate template;

    public CriticalOrderWriter(CouchbaseTemplate template) {
        this.template = template;
    }

    public OrderDocument persistCritical(OrderDocument order) {
        return template
                .upsertById(OrderDocument.class)
                .withDurability(DurabilityLevel.PERSIST_TO_MAJORITY)
                .one(order);
    }
}
~~~

Assuming the entity default is `MAJORITY`, this operation requests a different level. Even so:

- `upsertById` has create-or-replace semantics and does not prevent duplicates on its own.
- `withDurability` only adjusts the **current mutation** per the API; it does not alter bucket `replicaNumber`.
- Bucket minimum durability remains enforced.
- Available APIs/template methods depend on Spring Data version; verify dependencies and integration tests.

### 19.1. Where to set the policy?

| Strategy | When appropriate | Risk |
|---|---|---|
| `@Document(durabilityLevel=MAJORITY)` | Entity has a uniform default level | Direct SDK paths may bypass the annotation |
| Template `withDurability(...)` | Certain operations need a different level from default | Easy to forget overriding in one code path |
| Java SDK `*Options.durability(...)` | Need fine-grained per-operation KV control | Must keep mapping/CAS/TTL consistent with Spring Data |
| Bucket `durabilityMinLevel` | Want a blanket policy across clients sharing the bucket | Increases latency / lowers write availability for all workloads during degradation |

If the bucket minimum is raised to `PERSIST_TO_MAJORITY`, all mutations subject to that policy may wait for storage even if application code sends `NONE` or passes no option.

## 20. Reactive APIs Do Not Change Majority Conditions

With the reactive Java SDK, mutations still execute under the same levels:

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

import com.couchbase.client.java.kv.MutationResult;
import reactor.core.publisher.Mono;

Mono<MutationResult> pendingWrite = orders.reactive().insert(
        orderId,
        body,
        insertOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

Reactive avoids blocking threads while waiting for I/O. Yet it **does not make quorum easier to reach** when Data replicas are missing, nor does it make disks faster.

### 20.1. Dangerous resubscription with ambiguous outcomes

If `retryWhen` is used and a committed mutation's response is lost, Reactor may re-run the operation. When a new business ID is generated on each retry, two orders may be created.

Safety rules:

1. Generate a stable order ID/idempotency key before subscription.
2. Choose `insert` for create-only.
3. Classify duplicate, CAS conflict, durability impossible, and ambiguous timeout errors.
4. Bound concurrency, backoff, and retry budgets.
5. When outcomes are unclear, read/reconcile the document rather than generating a new ID.
6. Keep business workflow states explicit until the write can be confirmed.

`ReactiveCouchbaseRepository` and reactive templates also rely on the same Data Service and server-enforced durability conditions.

## 21. Classifying Errors When Replicas/Topology Fail to Satisfy

| Symptom | Possible cause | What developers should do | What DBA/SRE checks |
|---|---|---|---|
| `EDurabilityImpossible` on a 3-replica bucket | Sync Writes do not support 3 replicas per current docs | Re-evaluate topology/policy; do not retry infinitely | Bucket config and migration plan |
| Durability impossible/not available | Missing replicas, incompatible bucket, or level unmet | Return clear error, keep approved level | Replicas, storage, Data nodes, network |
| Timeout/ambiguous | Lost response, pending write, or node failover | ID/idempotency, reconciliation | Logs, failover/rebalance, durability timeouts |
| `SYNC_WRITE_IN_PROGRESS` | Key currently has a pending durable write | Conditional retry or return conflict | Contention/hot keys if prolonged |
| CAS mismatch | Another writer modified the document | Re-read, verify business state | Only if contention exceeds design |
| Default writes work, `MAJORITY` fails | Active is alive, yet quorum is insufficient | Do not auto-downgrade level | Replica health and quorum |
| `MAJORITY` fine, persist levels slow | Disk/persistence bottleneck | Measure p99, deadlines, retries | Disk I/O/storage engine/placement |
| `findById` works, SQL++ misses row | Index lag, filter, index status | Check scan consistency | Query/Index Service |
| Fewer copies than expected after failover | Under-replication or pending rebalance | Emit metrics, throttle traffic if policy requires | Recovery/rebalance and placement |

Exact exception names depend on Java SDK/Spring Data exception translation. Never write a catch-all converting all errors to success or retrying forever.

### 21.1. Why does a timeout not prove failure?

~~~mermaid
sequenceDiagram
    participant Client as order-service
    participant A as Active Data node
    participant B as Replica
    Client->>A: INSERT with MAJORITY
    A->>B: Replicate
    B-->>A: Majority condition reached
    Note over A,B: May have committed
    A--xClient: Response lost
    Note over Client: Timeout, state unclear
~~~

The server may commit while the client receives no response. If retrying with a new ID, duplicate risk arises. If the server has not committed, controlled retry may work; the client must handle **both possibilities**.

### 21.2. Idempotency for order creation APIs

~~~text
POST /orders
Idempotency-Key: checkout-abc

orderId = tenant::42::checkout::checkout-abc

Attempt 1: insert with MAJORITY -> ambiguous timeout
Attempt 2: do not generate a different orderId
           -> inspect document with the same ID
           -> if present, compare request fingerprint
           -> if unclear, controlled retry / reconciliation
~~~

If the workflow involves a payment gateway, gateway idempotency is needed per the service's capabilities. Couchbase durability does not automatically guarantee an external payment ran only once.

## 22. Read-Only Checks: What Config to Verify Before Writing Code?

Runtime applications do not need admin passwords; **DBA/SRE** or an appropriately authorized monitoring channel can retrieve config information to share with developers.

### 22.1. Data checklist to collect

| Component | Value to confirm | Reason |
|---|---|---|
| Bucket `commerce` | `bucketType` | Does it support persistence levels? |
| Bucket `commerce` | `replicaNumber` | 0, 1, 2, or 3 replicas? |
| Bucket `commerce` | `durabilityMinLevel` | Minimum level for all mutations |
| Bucket `commerce` | `durabilityImpossibleFallback` | Risk of downgraded success when quorum is lost? |
| Cluster | Number of nodes running Data Service | Enough hosts for active + replicas? |
| vBucket map/status | Active/replicas actually healthy | Is the bucket config fully realized? |
| Server Groups | Failure-domain placement | Could active and replica share the same risk? |
| Auto-failover | `maxCount` / `failoverPreserveDurabilityMajority` | Protected against removing the entire majority holding mutations? |
| Rebalance | Progress, errors, owner changes | Currently undergoing data movement? |
| Storage/network | Disk latency, utilization, inter-node reachability | Enough performance for persistence levels? |

### 22.2. REST endpoints for DBA/SRE reference

Configuration-reading endpoints for self-managed Couchbase Server (permissions and access depend on deployment):

~~~text
GET /pools/default/buckets/commerce
    -> bucket settings, replicaNumber, durabilityMinLevel...

GET /settings/dataService
    -> minReplicasCount (policy for new buckets)

GET /settings/autoFailover
    -> enabled, timeout, maxCount,
       failoverPreserveDurabilityMajority...
~~~

Never put admin passwords into code or logs. Specific endpoints/responses must be verified per version. On Capella you may need authorized managed consoles/APIs instead of self-managed admin REST endpoints.

### 22.3. Sample mock status report

~~~text
Cluster:
  Data nodes: A, B, C
  Server groups: Zone A, Zone B, Zone C

Bucket commerce:
  type: couchbase
  replicaNumber: 2
  minimum durability: majority
  actual active/replica placement: 3 copies for sampled vBuckets
  missing replica: 0 (in sampled check)
  fallback: disabled

Application:
  order-service write: MAJORITY
  critical settlement: PERSIST_TO_MAJORITY
  SDK/server compatible: verified in staging
~~~

These values are **examples**, not data read from a real system. Production reviews must inspect the entire bucket rather than sampling one vBucket and claiming all vBuckets are healthy.

## 23. RPO, RTO, and Write Availability: Requirements Must Be Explicit

Instead of saying "the cluster has many replicas so it's safe," describe scenarios:

| Goal | Question to answer |
|---|---|
| **RPO** | Under which failure, how many mutations already reported as success may be lost? |
| **RTO** | When a Data node fails, how soon does the write API recover? |
| **Write SLO** | What percentage of writes succeed at the proper durability level? |
| **Latency SLO** | What are KV mutation and HTTP API p95/p99? |
| **Failure domains** | Tolerate losing a host, rack/zone, or region? |
| **Ambiguous outcomes** | How is every unconfirmed request reconciled? |
| **DR** | How do backup/restore or XDCR handle cluster/site loss? |

### 23.1. Example staging acceptance criteria

A team selects a bucket with **2 replicas** and `MAJORITY` for orders. Acceptance tests might include:

1. When the cluster is healthy, order creation with a stable ID returns success per contract.
2. When one replica is unavailable, writes on vBuckets still having majority continue; where insufficient, errors are properly classified.
3. During failover, retries create zero duplicates.
4. After recovery/rebalance, active/replica counts match desired configuration.
5. No silent success at a weaker level occurs unless fallback was approved.
6. HTTP p95/p99 meets agreed SLOs or misses are documented with cause.
7. After restore/DR drills, critical data is reconciled against RPO.

This is a **sample acceptance criteria template**, not a technical guarantee for every Couchbase cluster.

## 24. Resources Must Be Sufficient to Sustain Replicas and Durability

Simply raising `replicaNumber` without budgeting RAM/disk/network can strain the system.

### 24.1. Data-driven sizing

With more replicas, the cluster must store and maintain more copies. This impacts:

- **Disk capacity:** copies across nodes, plus indexes, tombstones, compaction, and headroom.
- **RAM:** active/replica metadata, cache, and Data Service operations.
- **Network:** inter-Data-node replication.
- **Disk throughput:** persistence on active/replicas, especially `PERSIST_TO_MAJORITY`.
- **Recovery/rebalance:** more data moved.
- **Operational cost:** extra Data nodes and zones/hosts to separate failure domains.

Do not use a naive formula like "dataSize × (replicas+1)" as sole production sizing, because compression, metadata, indexes, disk headroom, churn, storage engines, and load alter actual needs.

### 24.2. N-1 capacity

If the goal is operating through a Data node loss, load-test under **authorized simulated node loss**:

- Can remaining Data nodes handle increased active ownership?
- Do eligible replicas remain after failover/rebalance?
- Do Query/Index Services bottleneck (if the app needs SQL++)?
- Does KV write p99 exceed deadlines?
- Is there replication backlog or under-replication?
- Upon node recovery and rebalance, does latency stabilize?

Factor this into **pre-incident capacity planning**, rather than waiting for production downtime to measure.

## 25. Test Matrix for Replica Counts and Failures

The following tests use an **approved test environment**—never hard-failover production just to learn.

| Test | Topology | Goal |
|---|---|---|
| 0 replicas + `MAJORITY` | 1 Data node | Understand majority=1 without failover copies |
| 1 replica + `MAJORITY` | 2 Data nodes | Understand 2/2 condition and errors when a replica is missing |
| 2 replicas + `MAJORITY` | 3 Data nodes | Understand 2/3 condition and impact when one replica is unavailable |
| 3 replicas + Sync Write | 4 Data nodes | Verify unsupported limit in current Server |
| Couchbase bucket + persist level | Disk/persistence supported | Verify level and latency |
| Ephemeral bucket + persist level | No matching persistence | Verify rejection of unsupported level |
| Bucket minimum stronger than SDK | SDK requests `NONE` | Cannot bypass policy |
| Change `replicaNumber` with too few nodes | Under-replicated deployment | Do not infer from config that all copies are placed |
| Rebalance during durable writes | Test cluster moving data | Classify ambiguous outcomes, zero duplicates |
| Fail over multiple Data nodes | Per controlled runbook | Understand risk of losing majority holding new mutations |
| Fallback enabled per test case | 1-replica test cluster | Measure guarantee degradation; do not treat as safe success |
| Reactive retry / dropped response | Mutation may have committed | One business command does not create two orders |
| Backup/restore | Restore to separate cluster | RPO/RTO and post-restore data |

### 25.1. Do not simulate failures solely by stopping the Java client

Stopping a client or shrinking HTTP timeouts primarily creates **caller-side failures**. It does not prove the cluster lost a replica. To test quorum, infrastructure conditions coordinated with DBA/SRE and vBucket distribution checks are required.

### 25.2. Do not use SQL++ as proof of persistence

A `SELECT WHERE status='PAID'` query may miss a new write due to GSI lag. Conversely, seeing a row does not prove majority persistence if the prior mutation did not request that level.

Keep **durability**, **KV visibility**, **GSI scan consistency**, and **backup/restore** distinct.

## 26. Case Study A — Three-Node Cluster Missing Data Replicas

**Context:** the dashboard shows three nodes:

~~~text
A: Data + Query
B: Query + Index
C: Index

commerce.replicaNumber = 2
App requests MAJORITY
~~~

A developer infers three nodes exist so active + 2 replicas are present. Yet only A runs the **Data Service**, so there are not three hosts to place all copies.

**Analysis and action:**

1. Check service assignments, not just node counts.
2. Inspect actual vBucket replica placement and under-replication alerts.
3. Plan additional Data nodes with sufficient capacity/failure domains alongside DBA/SRE.
4. Rebalance and verify actual replicas.
5. Re-run integration/failure tests on the proper topology.

**Lesson:** cluster node count and replica settings **do not substitute for placement proof**.

## 27. Case Study B — Single Replica Halts Durable Writes During Maintenance

**Context:** a bucket has one replica, active A and replica B for some vBuckets. Operations gracefully fails over B for maintenance while the app stays connected to A.

With majority=2/2, durable writes on vBuckets missing a replica cannot complete. Someone proposes enabling fallback.

Evaluation:

- If `durabilityImpossibleFallback=fallbackToActiveAck` is enabled, some writes may report success yet **do not achieve quorum**.
- If product promised orders are not lost after a node failure, fallback is inappropriate without risk sign-off.
- Teams can proactively plan capacity/topology, pause critical writes, or queue into a pre-designed independent durable system.
- Replicas must be restored and fallback disabled right after the approved exception window.

**Lesson:** node maintenance must account for **each vBucket's majority**, not just how many Data nodes remain up.

## 28. Case Study C — Two Replicas, Yet Failing Over Two Nodes Holding the Mutation

**Context:** a bucket has two replicas; mutation M is acknowledged on active A and replica B, but has not reached replica C yet. The API returns success under `MAJORITY`.

If both A and B fail over before C receives M, the surviving copy may lack the mutation. Couchbase documentation warns about this case; this is why auto-failover must be configured to preserve majority.

Evaluation approach:

1. Define the required guarantee scope: **single-node loss** or **near-simultaneous multi-node loss**?
2. Configure auto-failover policies, such as `maxCount` limits and/or `failoverPreserveDurabilityMajority` where supported by edition.
3. Configure failure domains so correlated faults are less likely to wipe out an entire majority.
4. Maintain backups/DR for failures beyond scope.
5. Drill authorized scenarios and measure RPO/RTO.

**Lesson:** reaching majority does not mean surviving every failover sequence, and failover policies can trade off availability to avoid losing newly committed data.

## 29. Practice Exercises

### Exercise A — Calculate majority

Bucket `commerce` has 0, 1, or 2 replicas. Determine the number of Data copies and copies needed for majority. With 3 replicas, why can you not just apply `floor(4/2)+1` and claim Sync Writes are supported?

### Exercise B — Actual node count

A cluster has four nodes, with only two running the Data Service. A bucket desires two replicas. Is there enough space to place three copies on three independent hosts? Which metrics prove it?

### Exercise C — Distinguish three configs

Explain `replicaNumber`, `minReplicasCount`, and `durabilityMinLevel`. Does enabling `minReplicasCount=2` today automatically increase replicas on existing buckets?

### Exercise D — Persistence and bucket type

An application requests `PERSIST_TO_MAJORITY` on an Ephemeral bucket. Why is this invalid? What must change in storage/bucket design rather than retrying?

### Exercise E — Failover

A `MAJORITY` write was just acknowledged on A and B in a two-replica bucket. C has not received the mutation, and A and B fail over. What risk occurs? Which auto-failover setting helps mitigate this in supported editions?

### Exercise F — Spring Data

An entity `@Document(durabilityLevel = MAJORITY)` is saved with `repository.save`. From that alone, can you infer node B is present and healthy? What must be checked in topology and bucket policy?

### Exercise G — Java SDK

Write `orders.insert(..., insertOptions().durability(MAJORITY))` and `orders.replace(..., replaceOptions().cas(...).durability(MAJORITY_AND_PERSIST_TO_ACTIVE))`. Explain which two problems CAS and durability solve.

### Exercise H — Error reaction

A mutation times out after active may have committed. Why is retrying with a new ID dangerous? Design an idempotency key, readback, and reconciliation.

### Exercise I — Performance

Under the same workload, compare p99 of `MAJORITY` vs. `PERSIST_TO_MAJORITY`. If persistence is slower, should you immediately lower the level? List the disk/network/replica and RPO data to inspect first.

### Exercise J — Multiple services sharing one bucket

Orders, caches, and sessions share a bucket with `durabilityMinLevel=persistToMajority`. Analyze the impact on p99 and cache/session availability. When should keyspaces or policies be separated?

### Exercise K — Server groups

One active and two replicas are placed on three Data nodes yet share the same rack/power supply. Does this protect well against a rack outage? Propose failure-domain placement and verify quotas.

### Exercise L — Change management

Design a plan to upgrade a bucket from one replica to two replicas: what to check before, during, and after rebalance; how to roll back; who holds decision authority; and which failure tests to run?

## 30. Pre-Production Checklist

- [ ] Confirm bucket replica count **and** number of eligible Data nodes for placement.
- [ ] Read actual vBucket distribution; do not trust `replicaNumber` alone.
- [ ] For Sync Writes per current Server docs, use only 0–2 replica buckets; avoid 3 replicas.
- [ ] Understand 1/1, 2/2, 2/3 majorities and write behavior when copies are missing.
- [ ] Never use majority with 0 replicas to promise survival of a full Data-node loss.
- [ ] Check bucket type: Couchbase vs. Ephemeral before picking persistence levels.
- [ ] Distinguish `minReplicasCount` (cluster policy for new buckets) from `durabilityMinLevel` (bucket policy).
- [ ] Cross-check client level and bucket minimum per effective-level rules.
- [ ] Check Server Groups/failure domains and active/replica placement on separate hosts.
- [ ] Ensure N-1 capacity, disk/network headroom, and under-replication monitoring.
- [ ] Ensure rebalance completes after node/replica count changes and verify results.
- [ ] Review auto-failover `maxCount`/`failoverPreserveDurabilityMajority` per edition and RPO.
- [ ] Do not enable `durabilityImpossibleFallback` to mask errors without approval.
- [ ] Use stable IDs, CAS, and idempotency for critical writes.
- [ ] Handle `ambiguous` via verification/reconciliation, never by retrying with a new ID.
- [ ] With Spring Data, verify `@Document` and template/SDK options actually taking effect.
- [ ] With reactive, bound concurrent durable writes and retry storms.
- [ ] Measure KV write p95/p99, failures, replica health, disk I/O, and business errors.
- [ ] Distinguish Data replicas from Index replicas, XDCR, and backups.
- [ ] Maintain restore/DR plans for accidental deletion, multi-node loss, or full-region loss.
- [ ] Test failure cases in authorized staging/test clusters; never hard-failover production to learn.

## 31. Summary

**Replica count conditions and cluster configuration are part of the write durability contract**, not just background details. In Couchbase, mutations go to the active vBucket and can replicate to Data replicas. Per current Server documentation, Sync Writes support buckets with **0, 1, or 2 replicas** with corresponding majorities of **1, 2, or 2**; buckets configured with **3 replicas do not support Sync Writes**.

A bucket with `replicaNumber=2` that lacks three Data nodes or has not finished rebalancing **does not automatically have three healthy copies**. Likewise, minimum durability does not create replicas, auto-failover does not protect against every fault sequence, and server groups do not replace backups/DR.

With **Spring Data Couchbase**, `@Document(durabilityLevel=...)`, `CouchbaseTemplate.withDurability(...)`, or Java SDK mutation options are only part of the picture. To truly achieve RPO and SLOs, verify **bucket type, actual replica placement, failure domains, quorum, disk/network, auto-failover, retries/idempotency, and ambiguous outcome reconciliation**. That turns "durable write" into a provable, measurable, and operable engineering contract.

## Official References

1. [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): 0/1/2-replica majority table, 3-replica limit, Sync Writes, failure scenarios, and failover protection.
2. [Couchbase Server — Creating and Editing Buckets (REST)](https://docs.couchbase.com/server/current/rest-api/rest-bucket-create.html): `replicaNumber`, `durabilityMinLevel`, `durabilityImpossibleFallback`, and warnings when nodes are insufficient for replicas.
3. [Couchbase Server — Setting a Replica-Minimum](https://docs.couchbase.com/server/current/rest-api/setting-minimum-replicas.html): `minReplicasCount` applied to new buckets.
4. [Couchbase Server — Server Group Awareness](https://docs.couchbase.com/server/current/learn/clusters-and-availability/groups.html): placement by failure domains.
5. [Couchbase Server — Cluster Manager](https://docs.couchbase.com/server/current/learn/clusters-and-availability/cluster-manager.html): vBucket map and active/replica placement.
6. [Couchbase Server — Auto-Failover Settings](https://docs.couchbase.com/server/current/rest-api/rest-cluster-autofailover-enable.html): `maxCount` and `failoverPreserveDurabilityMajority`.
7. [Couchbase Java SDK — Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `DurabilityLevel` in mutation options.
8. [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): entity defaults and `withDurability(...)`.

Node models, code, and latency figures in this lesson are educational examples. In production design, cross-check against your **actual Couchbase Server or Capella version, bucket type, edition, SDK, Spring Data version, and topology**.
