# Replicas, Failover, and Rebalancing in a Couchbase Cluster

> **Chapter:** Couchbase Foundations  
> **Context:** `SPRING_DATA_COUCHBASE` — building the Couchbase data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; understanding how infrastructure impacts TTL, CAS, transactions, indexes, write durability, consistency, and reactive APIs.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **data replicas**, **index replicas**, **XDCR**, and **backups**; identify the exact failure classes each mechanism addresses.
2. Explain **active** and **replica** vBuckets, eligibility conditions for takeover when a Data node fails, and replica freshness limitations.
3. Distinguish **failover**, **recovery**, and **rebalance**; understand the workflow of restoring a failed node back to a healthy topology.
4. Evaluate differences among planned failover, emergency failover, and automatic failover configurations.
5. Choose **durability** requirements, retry/idempotency rules, and consistent read strategies when write operations may be interrupted.
6. Connect cluster behavior to **Spring Data Couchbase**: `save`, `findById`, SQL++ repository queries, `@Version`, `CouchbaseTemplate`, and reactive APIs.
7. Plan standby capacity, system monitoring, and drills for single-node unavailability.

## 2. Why Do We Need Replicas and Failover Mechanisms?

A Couchbase cluster typically runs across multiple nodes. To provide stable service during hardware or network failures, Couchbase can maintain **data replicas** on other Data nodes. When a Data node can no longer serve requests, the cluster can transfer ownership of the affected data partitions to eligible replicas.

This supports **high availability**, though three distinct goals must be separated:

| Goal | Question | Related Mechanisms |
|---|---|---|
| **Availability** | When a node fails, can the application continue serving requests? | Replicas, failover, multiple nodes per service, SDK routing |
| **Durability** | Which failures will an acknowledged write survive? | Durability levels, replication/persistence state |
| **Recoverability** | After accidental deletion, logic corruption, or major disasters, can data be restored? | Backup/restore, DR plan, optionally XDCR |

Creating replicas alone does not satisfy all three goals. For example, if an application accidentally deletes an order, that deletion is replicated to the replicas as well. **Replicas are not an undo history.**

Consider a concrete problem:

> An e-commerce system must tolerate the failure of one Data node while continuing to look up orders by ID, query paid orders, and prevent duplicate writes during client retries.

We must evaluate at least **data replicas, Query/Index Service availability, durability, and retry semantics**. Understanding each layer helps design exact solutions without treating one mechanism as a cure-all.

## 3. Technical Foundation: Active and Replica vBuckets

Couchbase splits a bucket's data into **vBuckets**, i.e., logical partitions. At any moment, a vBucket has one **active** copy primarily responsible for KV operations and optionally one or more **replicas** depending on bucket configuration and cluster state.

Illustrative example of a three-Data-node cluster (A, B, C) with one data replica:

| Sample vBucket | Active | Replica |
|---|---|---|
| `V0` | A | B |
| `V1` | B | C |
| `V2` | C | A |
| `V3` | A | C |
| `V4` | B | A |
| `V5` | C | B |

**Names V0–V5 are illustrative only**, not actual vBucket counts or maps returned by Couchbase. A real Data node holds many active and replica vBuckets distributed according to the cluster topology.

~~~mermaid
flowchart LR
    subgraph A["Data node A"]
        A0["V0 active"]
        A2["V2 replica"]
    end
    subgraph B["Data node B"]
        B0["V0 replica"]
        B1["V1 active"]
    end
    subgraph C["Data node C"]
        C1["V1 replica"]
        C2["V2 active"]
    end
    A0 -->|"Data replication"| B0
    B1 -->|"Data replication"| C1
    C2 -->|"Data replication"| A2
~~~

Document `order::1001` in `commerce.sales.orders` is mapped by the SDK to a vBucket based on its key. When the SDK calls `get("order::1001")`, it uses the **vBucket map** to route to the Data node holding the active copy. A collection is a logical namespace; the application does not manually choose which node stores a document.

### How Do Active and Replica Differ?

- **Active vBucket:** receives and serves standard KV operations for documents in that partition.
- **Replica vBucket:** receives replicated mutations to support availability and recovery, subject to replication/durability conditions.
- **SDK cluster map:** maps each vBucket to its current active node, allowing clients to redirect traffic when partition ownership changes.

Data replicas are maintained by internal mutation replication (mechanisms such as DCP depending on role and version). By default, do not assume replicas are **always instantaneously synchronized** with the active copy at every moment. Therefore, fault tolerance and potential data loss depend on replication status and per-mutation durability requirements.

## 4. Four Mechanisms Often Grouped Together as "Replication"

| Mechanism | Data Scope / Effect | Helps With | Does Not Solve by Itself |
|---|---|---|---|
| **Data replica** | vBucket copies within the cluster | Data node loss, data failover when eligible copies exist | Backups; logic bugs; SQL++ queries if Query/Index Services fail |
| **Index replica** | Copies of Global Secondary Indexes (GSIs) | Improves index availability when an Index node fails | Backing up document bodies or handling Data Service outages |
| **XDCR** | Cross Datacenter Replication between buckets/clusters per config | Replicating data across clusters/regions, supporting DR strategies | Cross-cluster transactions; zero data loss in all scenarios; historical point-in-time backups |
| **Backup/restore** | Independent stored snapshots with restore procedures | Accidental deletes, logic bugs, widespread data loss, point-in-time recovery | Serving live online queries immediately when a node crashes |

### 4.1. Data Replicas Are Bucket-Scoped

The number of data replicas is configured per bucket and must align with available Data nodes/failure domains. **Replicas of one bucket do not protect another bucket**; each bucket has its own configuration.

Because active and replica partitions must be properly placed, you cannot conclude a bucket survives arbitrary node losses solely from the configured replica count. Always verify actual placement, capacity, server groups, and cluster health.

### 4.2. Index Replicas Are Not Data Replicas

For attribute-based queries, the Query Service typically relies on GSIs managed by the Index Service. A cluster with sufficient data replicas but only a single GSI copy on one Index node still risks **KV working while SQL++ fails** if that index becomes unavailable.

When SQL++ high availability is needed, consider **Query node** count, **GSI** replicas, and Index Service capacity requirements. Indexes can be created with replica settings suited to your server/version; for instance, `num_replica` in index creation options generally requires enough available Index nodes.

### 4.3. XDCR and Backups Are Not Intra-Cluster HA

XDCR primarily handles cross-cluster replication according to configured topology and policies. It is typically asynchronous and subject to lag, conflict resolution, and environment constraints. Replicating data to another cluster **does not automatically fail over applications to the DR cluster**; you need application routing, DNS, credentials, and consistency checks for regional failover.

Backups provide independent recovery points and therefore must undergo restore drills, access protection, and retention policies. A mature architecture often combines **replicas + backups**, adding **XDCR** when cross-cluster DR is required.

## 5. What Is Failover?

**Failover** is the process of removing an unhealthy or non-serving node from its active responsibilities so the cluster can continue operating on remaining nodes. For the Data Service, the cluster can **promote** eligible replica vBuckets to become the new active copies when conditions are met.

For example, before a failure:

~~~text
Document ID: order::1001
vBucket: V4 (illustrative)
Active:  node B
Replica: node A
~~~

When B fails, a successful failover leads to:

~~~text
New active for V4: node A
Cluster map is updated
SDK routes get("order::1001") to A
Document ID and keyspace remain unchanged
~~~

~~~mermaid
sequenceDiagram
    participant App as Spring Data / API
    participant SDK as Couchbase SDK
    participant B as Node B (old active)
    participant A as Node A (replica)
    participant C as Cluster management
    App->>SDK: get(order::1001)
    SDK->>B: KV Get using old map
    Note over B: Node B unavailable
    SDK-->>App: May timeout/transient error
    C->>A: Failover and promote vBucket when eligible
    C-->>SDK: New cluster configuration
    App->>SDK: Controlled retry
    SDK->>A: KV Get using new map
    A-->>SDK: JSON + metadata
    SDK-->>App: OrderDocument
~~~

The diagram does not imply all steps happen instantaneously. Real incidents can involve a brief interruption, request timeouts, or *ambiguous mutation outcomes*.

### Failover Does Not Automatically Mean Zero Data Loss

If a mutation was acknowledged by the active node without meeting required durability guarantees, the promoted replica might lack the latest change. **RPO/RTO** (acceptable data loss and recovery time) must be explicitly defined and validated via configuration, durability, monitoring, and drills.

Failover differs from simply restarting a process. Especially during network partitions, deciding which node holds active ownership must go through cluster management to avoid split-brain owners and inconsistent data.

## 6. Failover Modes and When They Apply

Couchbase provides administrator-driven and automated failover mechanisms, with exact details and preconditions depending on version.

| Mode | Context | What to Verify |
|---|---|---|
| **Graceful failover** | Proactively removing a healthy node on a planned schedule | Safe ownership transfer/migration capability, replica status, completion time |
| **Hard failover** | Node has crashed or can no longer serve normally | Eligible replicas, risk of unreplicated mutations, remaining post-failure capacity |
| **Automatic failover** | Cluster configured to detect failure conditions and trigger failover when thresholds are met | Trigger conditions, limits, quorum/safety checks, avoiding false failovers on network blips |
| **Manual failover** | Operator decides to act after inspection | Failure evidence, cluster health, data impact, and recovery plan |

**Graceful** expresses controlled node departure while the node is still healthy and supported by the service; **hard** is for situations that cannot wait for a coordinated handoff. Automatic/manual describe **who triggers it**, so these are not directly interchangeable pairs.

Availability conditions and task interfaces vary by service type, Couchbase Server/Capella version, and configuration. Never blindly apply Data Service procedures to every other service.

### Things to Avoid During Failover

- Do not declare a node "dead" just because one client cannot connect; check DNS, networking, authentication, advertised addresses, and cluster health.
- Do not hard-failover multiple nodes at once without checking replicas, quorum, and remaining capacity.
- Do not assume automatic failover will trigger in every situation; safety guards can intentionally block it.
- Do not treat an SDK timeout as proof that a transaction/mutation definitely failed.
- Do not forget to restore redundancy levels once the cluster is serving again.

## 7. After Failover: Recovery and Rebalance

Failover restores service on the remaining nodes, but the cluster may now have **missing replicas or unbalanced partitions**. Recovery and/or rebalance usually follow.

### 7.1. What Is Recovery?

**Recovery** is the process of reintegrating a failed-over node or replacement node into the cluster consistent with the new state. Depending on service type, data state, and version, Couchbase may offer options such as:

- **Delta recovery:** reuses existing data on the node when eligible to reduce the amount of data that must be resynchronized.
- **Full recovery:** restores by fully resynchronizing the required data through the cluster's recovery mechanism.

Not every node or failure scenario qualifies for delta recovery. Specific safety rules and eligibility must be checked through cluster management; never choose an option solely because it sounds "faster."

### 7.2. What Is Rebalance?

**Rebalance** redistributes data/vBuckets and associated service resources across the current topology. Common scenarios include:

1. **Adding a Data node:** distributes a share of active/replica vBuckets to the new node.
2. **Planned Data node removal:** migrates partitions off the departing node so it can leave the cluster cleanly.
3. **Post-failover/recovery:** redistributes partitions and rebuilds desired replica counts when eligible nodes exist.
4. **Topology changes for other services:** for example, the Index Service has its own index resource distribution workflow.

~~~mermaid
flowchart TD
    S["3-Data-node cluster"]
    F["Node B failover"]
    P["Eligible replica promoted"]
    H["Cluster serves on remaining nodes"]
    N["Add/restore node and plan recovery"]
    R["Rebalance"]
    V["Verify placement, replicas, health, and load"]
    S --> F
    F --> P
    P --> H
    H --> N
    N --> R
    R --> V
~~~

Note: **failover, recovery, and rebalance are three distinct actions**. Failover happens first, while rebalance may occur after infrastructure issues are repaired. A node newly added to a cluster does not hold target partitions until rebalance completes.

### 7.3. What Changes in the SDK?

The SDK maintains topology/vBucket map configuration. When an active owner changes, an in-flight request may hit the old node and receive responses like `NOT_MY_VBUCKET` or errors/timeouts depending on circumstances. The official SDK refreshes configuration and retries according to policy.

The application **does not need to change document IDs, recompute hashes, or maintain its own key-to-server table**. What it does need is proper timeout management, idempotency, and business state checks when a mutation returns an ambiguous outcome.

## 8. Rebalance Has Real Cost and Can Impact Performance

Moving partitions is real work. Couchbase transfers data over the network, reads/writes disk, and coordinates active/replica state transitions. Consequently, during rebalance:

- Data node CPU, memory, disk I/O, and network utilization can rise.
- KV p95/p99 latency, timeouts, and retries may increase under heavy load.
- Indexes/queries can be affected if Index nodes are changing concurrently or the cluster lacks headroom.
- Heavy workloads such as imports, backups, index builds, or batch mutations can compete for resources.

Rebalance **is not a backup** and does not optimize bad SQL++ queries. A poorly designed index will still cause slow queries even after the Data Service is cleanly balanced.

### 8.1. Capacity Planning for Single-Node Loss

Suppose a cluster has three Data nodes and is designed to tolerate one node failure. You must answer:

- If one node fails, do the remaining two nodes have **enough RAM, disk, CPU, and network bandwidth** to keep serving?
- Are replicas distributed across independent nodes/failure domains?
- Do Query/Index Services have enough live instances and spare capacity?
- What is the latency SLA under load while one node is down? Are rate limits or load-shedding mechanisms in place?
- When rebuilding replicas, does the cluster still have enough free disk/memory headroom for data transfer?

There is no universal "20% buffer is always enough" rule for every workload. Measure **N-1 capacity** on representative datasets, especially with hot keys and heavy index maintenance.

### 8.2. Failure Domains: Node, Rack, Availability Zone

If active and replica copies sit on two nodes that share the same power supply or network switch, both can fail together. Where your platform supports **server groups / placement awareness**, configure replica distribution across appropriate failure domains.

A three-node setup running on the same physical host or backing disk does not truly tolerate host/rack failure. Inspect actual infrastructure architecture instead of just counting Couchbase processes.

## 9. Durability: How Strongly Is a "Successful Write" Guaranteed?

Default replication may propagate mutations asynchronously relative to the acknowledgment returned to the application. When stronger guarantees are required, Couchbase supports **synchronous durability** levels for mutations, depending on bucket type, server, and SDK.

| Level | General Meaning | Operational Impact |
|---|---|---|
| No extra synchronous durability requested | Acknowledged under default semantics | Lower latency, but may not meet strict replication/persistence targets |
| `MAJORITY` | Must be replicated to a majority of involved data members per durability rules | May wait longer for replication |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Replicated to a majority and persisted on the active node | Increases storage I/O constraints |
| `PERSIST_TO_MAJORITY` | Persisted across a majority per supported durability semantics | Potentially higher cost/latency |

These levels are **not absolute guarantees** against every catastrophic disaster or logic bug; verify against configuration, replica count, failure domains, and test results.

### 9.1. Java SDK Example Requesting Durability

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

String orderId = "tenant::42::order::1001";
JsonObject body = JsonObject.create()
        .put("tenantId", "42")
        .put("status", "NEW")
        .put("total", 1490000);

orders.insert(
        orderId,
        body,
        insertOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

Here `orders` is a `Collection` pointing to `commerce.sales.orders`. This example uses the **Java SDK** directly to demonstrate durability; when using Spring Data repositories or templates, check your exact framework version's API and configuration to pass the desired policy.

Using `insert` with a deterministic ID detects duplicates, which helps during client retries. However, this single operation does not automatically become a multi-document transaction.

### 9.2. CAS Is Different from Durability

**CAS** is a version token used to detect concurrent updates on a single document:

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

var old = orders.get(orderId);
var nextBody = old.contentAsObject().put("status", "PAID");

orders.replace(
        orderId,
        nextBody,
        replaceOptions()
                .cas(old.cas())
                .durability(DurabilityLevel.MAJORITY)
);
~~~

In this example:

- `cas(old.cas())` protects against overwriting if another mutation occurred concurrently.
- `durability(MAJORITY)` specifies the durability requirement for the accepted mutation.
- The two mechanisms mitigate **two completely different risks**.

CAS does not guarantee data was persisted/replicated, and durability does not replace validating business state transitions before changing `NEW → PAID`.

## 10. Ambiguous Write Outcomes and Safe Retries

During node failover or network disruptions, an application may experience a timeout even when the request reached the server. Three outcomes are possible:

~~~text
Case A: request was never executed
Case B: mutation succeeded, but the response was lost
Case C: mutation was interrupted during ownership change; outcome unknown
~~~

**A timeout does not mean "definitely not written."** If an order-creation API retries by generating a new random ID, a single business request can create two orders.

### Designing Idempotency

Suppose a client sends `Idempotency-Key: checkout-abc`. The application maps it to a deterministic business ID, for example:

~~~text
tenant::42::checkout::checkout-abc
~~~

After `insert` returns a timeout or duplicate error:

1. Read back the document using the deterministic ID.
2. Verify whether the stored payload and processing state match the original request.
3. Return the stored result or advance the workflow using conditional steps.
4. If the payload does not match, return a conflict error instead of silently overwriting.

For multi-document payment workflows, a **transaction** or an idempotent/saga business pattern is more appropriate than a single KV call.

The SDK includes retry logic for certain network/routing errors, but **the application remains responsible for business semantics**. Never put an infinite retry loop in a controller just because a failover occurred.

## 11. Read Paths After Failover: KV, Replica Reads, and SQL++

### 11.1. KV by Document ID

~~~java
OrderDocument order = orderRepository
        .findById("tenant::42::order::1001")
        .orElseThrow();
~~~

This corresponds to a standard `get(id)`: the SDK locates the active vBucket to read from the **Data Service**. When failover shifts ownership, the SDK refreshes its map and can retry. Losing a Data node can still cause brief errors/timeouts during the transition window.

### 11.2. Replica Reads Do Not Share Default Semantics

Some SDK APIs allow `getAnyReplica(id)` or `getAllReplicas(id)`. Because replicas may lag behind the active copy, returned data **can be stale**. Replica reads are useful when business logic accepts freshness trade-offs; never use them casually for payment confirmation or balance checks.

### 11.3. SQL++ Needs Both the Query and Index Services

~~~sql
SELECT META(o).id AS orderId, o.status, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "42"
  AND o.status = "PAID";
~~~

This path typically requires the Query Service, a GSI in the Index Service, and possibly document Fetches from the Data Service. **Data replicas do not automatically replace index replicas.**

Right after a KV mutation, GSIs may still be catching up. Query results therefore depend on **scan consistency**. For read-after-write flows, use KV by ID or configure `request_plus`/mutation state where supported by your API. Stronger scan consistency can increase latency when indexes are lagging.

All of these concerns are separate from how a document ID routes via the vBucket map.

## 12. Direct Connection to Spring Data Couchbase

Spring Data Couchbase maps Java objects to documents and provides access via `CouchbaseRepository` and `CouchbaseTemplate`. The framework does not replace cluster HA responsibilities; runtime behavior still depends on the SDK, service configuration, and application lifecycle.

### 12.1. Entity Mapping and Optimistic Locking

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

    // Constructors and getters/setters omitted to focus on mapping.
}
~~~

`@Id` maps the document ID; `@Version` typically leverages CAS for optimistic locking. When failover happens, **entities do not change annotations to pick a new node**. The SDK manages the cluster map, while business code handles errors/timeouts, CAS conflicts, and idempotency.

### 12.2. ID-Based vs. Attribute-Based Repositories

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status);
}
~~~

- `findById(id)` typically uses KV to the active Data vBucket.
- `save(order)` typically performs a KV mutation; exact durability behavior depends on API/configuration.
- `findByTenantIdAndStatus(...)` typically generates SQL++ and requires an appropriate GSI.
- Spring Data may add an entity discriminator predicate (such as `_class`) to queries, so design indexes from the actual executed SQL++.

If KV continues working while attribute-based repository queries fail, check **Query/Index Service availability and indexes** before blaming Data replicas.

### 12.3. `CouchbaseTemplate` and Reactive APIs

`CouchbaseTemplate` provides entity operations with deeper control. Similarly, `ReactiveCouchbaseRepository` and reactive templates rely on the exact same SDK and cluster topology as synchronous APIs.

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    Flux<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status);
}
~~~

Reactive APIs enable higher I/O concurrency, but they do not make failovers "invisible" or automatically guarantee mutation completion. When retrying reactive streams, set bounded limits, distinguish read vs. write operations, and avoid re-executing non-idempotent mutations on resubscribe.

**Important observation:** Reactor/Spring-level retries re-subscribe to the source publisher. For a pipeline with side effects, `retryWhen` does not automatically know whether the previous mutation was already processed by the server.

### 12.4. Application Connection Configuration

Applications must connect to the cluster using a valid endpoint/connection string and a supported Couchbase SDK. In practice:

- Reuse the Spring Boot-managed cluster connection; avoid creating a new connection per HTTP request.
- Ensure the SDK can reach all nodes/services in the topology, including after failover.
- Use TLS and a secrets manager or protected environment variables for credentials.
- Configure KV/query timeouts, retries, and logging aligned with SLOs; track ambiguous errors.
- Never hard-code a single Data node as the sole host for all documents.

A connection string listing only a single seed node cannot guarantee bootstrap if that seed node is down. Use appropriate endpoints/DNS or multiple seeds suited to your environment and deployment guidelines.

## 13. Operational Scenario: Losing One of Three Data Nodes

Assume:

- A cluster has three Data nodes: A, B, and C.
- Bucket `commerce` has one data replica.
- The Query Service runs on at least two nodes and critical GSIs have appropriate replicas.
- The application uses Spring Data Couchbase to write and query orders.

### Normal State

~~~text
A/B/C: active and replica vBuckets distributed
Query: more than one instance available
Index: critical GSIs have replicas where feasible
Application: KV + SQL++ healthy
~~~

### Node B Fails

Active vBuckets hosted on B are impacted. The cluster detects the failure, evaluates failover criteria, and may promote replicas on A and C. During transition:

- Some `findById` calls may temporarily time out.
- In-flight mutations may return ambiguous outcomes.
- SQL++ queries may be affected by the missing Data node or reduced Query/Index capacity if B ran multiple services.
- Once owners update, the SDK routes requests to the new active nodes.
- A and C experience higher load.

### After Service Is Restored

The cluster may still lack target replica counts and standby headroom. Operators need to:

1. Verify data integrity and cluster health across surviving nodes.
2. Check GSI replicas and the Query Service, not just active vBucket counts.
3. Repair or replace node B and choose the appropriate recovery option.
4. Run rebalance to redistribute data/resources and restore redundancy.
5. Validate the application under representative load: KV, SQL++, mutation durability, and latency.
6. Reconcile ambiguous mutations against business IDs instead of blindly replaying writes.

**A two-node cluster surviving a failover no longer necessarily tolerates losing another node.** The system is only fully back to target HA posture once capacity, replicas, and critical services are restored and verified.

## 14. Runbook for Planned and Unplanned Failover

### 14.1. Planned Node Removal

Before maintenance:

1. Confirm the target node/services, current replica health, and cluster placement.
2. Check current traffic, capacity headroom, and expected impact.
3. Choose graceful failover or remove/rebalance mechanisms appropriate to your server/version.
4. Monitor progress and errors; avoid running unnecessary heavy jobs concurrently.
5. Verify active ownership, indexes, query endpoints, and application stability.
6. Proceed to the next upgrade/maintenance step only after post-transition checks pass.

Never hard-failover a healthy node merely to finish maintenance faster.

### 14.2. Sudden Node Loss

When an alert fires:

1. Isolate the scope: node crash, network partition, storage failure, or client routing?
2. Inspect cluster health and remaining available data/index replicas.
3. Determine whether automatic failover occurred or was blocked by safety guards.
4. Assess RPO/RTO, incident severity, and consistency of critical mutations.
5. If manual intervention is required, follow rehearsed procedures and official environment rules.
6. Once service stabilizes, plan recovery/rebalance, backup verification, and postmortem.

**Never run node removal, cluster reset, or forced failover commands before assessing impact.** This lesson provides a decision workflow; exact CLI/API syntax varies across Couchbase Server/Capella and versions, so no single fixed command applies everywhere.

### 14.3. Sample Incident Decision Matrix

| Question | If the Answer Is "No" | Consequence |
|---|---|---|
| Are valid data replicas available? | Unlikely to safely promote new actives | Investigate data/recovery options before destructive actions |
| Do surviving nodes have sufficient resources? | Service may degrade or cascade-fail | Shed load / add capacity per runbook |
| Does Query Service still have live endpoints? | SQL++ may be unavailable | Restore Query capacity/routing |
| Do critical GSIs have live replicas? | Queries may fail or degrade severely | Restore/rebuild indexes per plan |
| Do mutations use IDs/idempotency? | Retries risk creating duplicate records | Add business state verification |
| Are restore-tested backups available? | Hard to recover from logic corruption or major loss | Prioritize independent recovery capability |

## 15. Metrics and Alerts to Monitor

Do not look only for a "green" cluster badge. Continuously measure both **infrastructure health** and **application behavior**:

| Group | Suggested Metrics | Why It Matters |
|---|---|---|
| Topology | Node/service status; failover events; rebalance progress | Detects churn and incomplete transitions |
| Data redundancy | Active/replica vBucket placement; replica status | Reflects true bucket fault tolerance |
| Data resources | CPU, RAM, disk usage/I/O, network, queues | Spots resource exhaustion after failover |
| KV API | Request rate, p50/p95/p99, timeouts, retries, ambiguous outcomes | Measures service quality and mutation risk |
| Query Service | Query latency, timeouts, concurrent requests | Separates SQL++ issues from KV issues |
| Index Service | Index availability, replicas, index lag / backlog | Tracks query freshness and capacity |
| Durability | Durability failures/timeouts; replication health | Confirms critical writes meet durability goals |
| DR | Backup success, restore drills, XDCR lag (if used) | Ensures recovery paths beyond intra-cluster HA |

Metric names and monitoring APIs differ across Couchbase Server, Capella, and SDK versions. Before setting alert thresholds, verify whether a metric represents an **instantaneous gauge**, a **rate**, or a **latency histogram**.

### Application-Level Observable SLOs

A useful dashboard separates:

~~~text
Order API
  - KV read by ID: p95, p99, error/timeout
  - KV create/replace: p95, ambiguous outcomes
  - SQL++ list orders: p95, query timeout, index scan
  - Business duplicates/conflicts: insert duplicate, CAS conflict
~~~

Low latency during steady-state normal operation does not prove HA readiness. Measure **during failover**, **while running one node down**, and **during recovery rebalance**.

## 16. Drills and Design Validation

Controlled chaos/failover drills should run in a **staging environment or via approved procedures**, recording baselines and success criteria:

| Test | Action | What to Verify |
|---|---|---|
| Lose one Data node | Simulate failure via the environment's testing mechanism | Failover meets criteria; KV recovers; no duplicate business entities |
| Lose a Query node | Stop one Query instance in staging | SQL++ continues serving via remaining nodes |
| Lose an Index node | Simulate an unavailable Index node | Index replicas serve queries; critical queries do not suffer prolonged outages |
| Rebalance after adding a node | Add a Data node and rebalance | vBucket distribution, latency, and post-transfer capacity |
| Ambiguous mutation | Inject controlled disconnect between write and response | Retries preserve ID/idempotency without duplicates |
| CAS conflict | Two requests update the same document concurrently | One request is rejected or handled via conflict logic |
| Restore drill | Restore a dataset from backup | Data, indexes, permissions, and app work in the restored environment |

No drill guarantees 100% immunity to every failure mode; re-test whenever topology, data scale, SDK versions, or durability policies change.

## 17. Self-Assessment Exercises

### Exercise A — What Do Replicas Protect Against?

Bucket `commerce` has one data replica. A Data node fails, and the replica remains intact. An operator says: "We don't need backups anymore because we have replicas."

**Counter-argument:** replicas preserve availability during node failures, but accidental deletions, logic corruption, or cluster-wide disasters still require backup/restore and DR plans.

### Exercise B — KV Works While SQL++ Fails

After losing an Index node, `repository.findById(id)` still returns documents, whereas `repository.findByTenantIdAndStatus(...)` fails.

**Explanation:** `findById` typically uses Data Service/KV; derived queries typically use SQL++ and GSIs. Check Query Service, Index Service, index replicas, and the generated SQL++ before adding more Data replicas.

### Exercise C — Post-Failover Consistency

An application calls `insert(orderId, ...)` and receives a timeout. Immediately retrying with a new random ID creates two orders. Redesign the order-creation flow to be **idempotent per request** and describe how to verify an ambiguous mutation.

### Exercise D — Capacity Headroom

A three-Data-node cluster with one data replica runs normally near disk capacity. Can you safely claim it tolerates losing a node and rebalancing?

**Hint:** no; you must evaluate disk/memory capacity, placement, write rate, index services, and post-failover data transfer headroom. Configuring replicas does not replace capacity planning.

### Exercise E — Failover and Recovery

Order and explain these steps: node B fails, eligible replicas promote to active, SDK refreshes map, replacement node joins, rebalance restores distribution and replica counts.

### Exercise F — Spring Data + CAS + Durability

An entity uses `@Id` and `@Version`. Business rules forbid overwriting order status on concurrent requests and require minimizing data loss after node failure. Identify which mechanism handles **concurrency**, which handles **durability**, and why neither replaces multi-document transactions or idempotency.

## 18. Implementation Checklist

- [ ] Define RPO, RTO, and availability targets for KV, SQL++, and critical workflows.
- [ ] Configure **data replicas** per bucket; verify active/replica placement and failure domains.
- [ ] Provision sufficient **Query/Index availability** and create index replicas for essential queries.
- [ ] Maintain independent **backup/restore** and a drill schedule; evaluate XDCR when cross-cluster DR is needed.
- [ ] Measure service capacity under load with one Data node down (**N-1 capacity**).
- [ ] Distinguish failover, recovery, and rebalance; maintain runbooks for each.
- [ ] Verify automatic failover settings and limits on your deployed version.
- [ ] Set appropriate durability levels for critical mutations.
- [ ] Handle timeouts/ambiguous writes using deterministic IDs/idempotency and state checks.
- [ ] Use CAS optimistic locking for concurrent updates and transactions for multi-document workflows where appropriate.
- [ ] Distinguish ID-based KV operations from attribute-based SQL++ queries and scan consistency.
- [ ] Monitor replica health, failover/rebalance progress, SDK retries, p95/p99 KV/query latency, and index lag.
- [ ] For reactive repositories, control `retryWhen`, concurrency, and resubscribes with side effects.
- [ ] After an incident, restore capacity and replicas before declaring HA posture fully recovered.

## 19. Conclusion

**Data replicas give a Couchbase cluster the foundation to keep serving when a Data node fails; failover transfers partitions to surviving owners; recovery and rebalance restore topology and target redundancy.** These three operational groups serve distinct phases of an incident. To keep SQL++ queries running, you also need Query/Index Services and appropriate index replicas; to recover from logic errors or catastrophic loss, you need independent backup/restore.

In **Spring Data Couchbase**, repositories, `CouchbaseTemplate`, and reactive APIs rely on the Couchbase SDK to track the cluster map and route to active vBuckets. The application's job is to uphold business semantics: stable document IDs, idempotent retries, CAS conflict protection, RPO-aligned durability, and appropriate scan consistency. Combining sound software design with monitoring, capacity planning, and failover drills yields a system that is both fast and genuinely resilient.
