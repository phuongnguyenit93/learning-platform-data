# Replication Factor and Datacenter Replication Strategies

In Apache Cassandra, a partition's data does not reside on just a single node. Cassandra replicates partitions across multiple nodes so the system can continue reading and writing when part of the infrastructure fails. The **replication factor (RF)** defines the desired number of copies; the **replication strategy** defines how replica nodes are selected. When a cluster spans multiple datacenters (DCs), these two decisions directly govern availability, latency, consistency level, and operational cost.

This is foundational knowledge when using **Spring Data Cassandra** to map entities, access data through repositories or `CassandraTemplate`, and execute CQL queries. An application reads and writes through Spring APIs, yet replica placement belongs to **keyspace schemas and cluster configuration**, not entity annotations. Understanding that boundary helps you design query-driven tables, partition keys, paging, and consistency levels for distributed data.

## 1. Concepts to Distinguish

| Concept | Role | Common Misconception |
| --- | --- | --- |
| **Partition** | A group of rows sharing the same partition key, distributed by token. | A partition does not necessarily live on only one node. |
| **Replica** | A node storing a copy of a partition. | A replica is not a new record created by the application. |
| **Replication factor** | The *desired* number of replicas per partition within the scope defined by the strategy. | RF is not the total number of nodes in the cluster. |
| **Datacenter (DC)** | A group of nodes sharing the same DC name in Cassandra topology; can represent a region or failure domain. | A DC name alone does not guarantee geographic isolation if infrastructure is mislaid out. |
| **Rack** | A group of nodes belonging to a smaller failure domain inside a DC, provided by topology/snitch configuration. | Cassandra racks must reflect real failure domains for rack awareness to be useful. |
| **Coordinator** | A node receiving a client request and coordinating with replicas. | The coordinator does not have to be a node owning the data. |
| **Consistency level (CL)** | The number/scope of replica acknowledgements an operation must achieve before returning a result. | RF and CL are two distinct concepts. |

For example, a DC with six nodes and RF = 3: each partition is stored on **three eligible nodes** out of those six; not every partition appears on all six nodes. The cluster balances data by tokens across many partitions.

### From Partition Key to Replica Placement

General flow:

1. Cassandra hashes the **partition key** to find the partition's token.
2. The token distribution mechanism determines its corresponding position on the token ring.
3. The replication strategy selects replica nodes, factoring in DC/rack topology depending on the strategy.
4. On reads/writes, the coordinator contacts replicas suited to the chosen consistency level.

`RF = 3` does not mean three application writes. A single `INSERT` remains one logical request, which Cassandra distributes into physical copies. The **partition key** determines which partition concentrates on a given replica group; RF cannot fix an oversized or hot partition on its own.

## 2. Two Replication Strategies and Why Choose NetworkTopologyStrategy

### SimpleStrategy: Only for Simple Experiments

CQL example:

```sql
CREATE KEYSPACE lab_ks
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 3
};
```

`SimpleStrategy` picks replicas sequentially around the token ring, **without understanding DC and rack boundaries** in the way needed to ensure copies span failure domains. It is handy for simple lab environments, but unsuitable for production cluster design—especially across multiple DCs.

### NetworkTopologyStrategy: Configuring Per-DC RF

Example of a cluster with two DCs, `dc_hcm` and `dc_hn`:

```sql
CREATE KEYSPACE orders_ks
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc_hcm': 3,
  'dc_hn': 3
}
AND durable_writes = true;
```

What this configuration means:

- Each partition has **three desired replicas in `dc_hcm`** and **three desired replicas in `dc_hn`**: six replicas total across the cluster when the topology has enough nodes.
- Cassandra attempts to spread replicas across different racks **within each DC** when topology allows.
- Each DC can continue serving operations using appropriate `LOCAL_*` levels if the other DC experiences a network split, provided enough replicas remain up in the serving DC.
- All tables in `orders_ks` share this replication configuration. To apply a different policy to a group of tables, consider a **separate keyspace**.

```mermaid
flowchart TB
    P["Partition: customer_id = A"]
    H["DC dc_hcm — RF 3"]
    N["DC dc_hn — RF 3"]
    H1["Replica H1"]
    H2["Replica H2"]
    H3["Replica H3"]
    N1["Replica N1"]
    N2["Replica N2"]
    N3["Replica N3"]
    P --> H
    P --> N
    H --> H1
    H --> H2
    H --> H3
    N --> N1
    N --> N2
    N --> N3
```

*Diagram illustrates a single partition and does not depict all nodes/tokens. Six replicas must reside on six distinct nodes in the two-DC example.*

**DC names must match exactly the names recognized by Cassandra**, including case sensitivity. `dc_hcm` is an illustrative name; do not infer it from cloud region names or Spring config variables. Verify topology first via `nodetool status` or system tables like `system.local`. If a DC name is wrong, the policy may fail to place replicas in the DC operators expect.

### Why Does Rack Awareness Matter?

Suppose a DC has three physical racks and RF = 3. With `NetworkTopologyStrategy` and accurate topology/snitch configuration, Cassandra prefers placing replicas on distinct racks whenever possible. When one rack goes down, the remaining replicas can still satisfy `LOCAL_QUORUM`. Conversely, if all three nodes are assigned the same rack or topology is misconfigured, rack fault-tolerance guarantees become unreliable.

Actual distribution still depends on node count, rack count, token placement, and snitch setup. **RF configuration cannot substitute for provisioning infrastructure across enough failure domains.**

## 3. Calculating Replica Counts and Choosing an Appropriate RF

With `NetworkTopologyStrategy`, let:

- `RF_HCM`: desired number of replicas per partition in `dc_hcm`.
- `RF_HN`: desired number of replicas per partition in `dc_hn`.
- `RF_total = RF_HCM + RF_HN`: total desired copies across both DCs.

Examples:

| Topology | Replication | Replicas per Partition | Notes |
| --- | --- | --- | --- |
| One DC, three nodes | `{'dc_hcm': 1}` | 1 | No redundant copy if the node owning a partition fails. |
| One DC, three nodes | `{'dc_hcm': 2}` | 2 | `LOCAL_QUORUM` requires both replicas; cannot tolerate losing one replica at this CL. |
| One DC, at least three nodes | `{'dc_hcm': 3}` | 3 | `LOCAL_QUORUM` requires two; typically the baseline for single-DC production. |
| Two DCs, at least three nodes each | `{'dc_hcm': 3, 'dc_hn': 3}` | 6 | Each DC keeps enough copies to serve local quorum. |
| Two DCs, one DC has only one node | `{'dc_hcm': 3, 'dc_hn': 3}` | Cannot place 3 distinct replicas in the 1-node DC | Configured target RF exceeds what topology can satisfy; must add nodes or revise design. |

When choosing RF, answer simultaneously:

1. **Failure scope:** must the system survive losing one node, one rack, or an entire DC?
2. **CL level:** how many replica replies does the application require to confirm reads/writes?
3. **Actual node/rack count:** does each DC have enough distinct nodes and proper failure domains?
4. **Cost:** extra replicas increase storage footprint, replication traffic, streaming/repair load, and operational overhead.
5. **Latency and geography:** what bandwidth and latency budget exist between distant DCs?

Rough estimate: a 1 TB logical dataset with RF 3 in each of two DCs corresponds to about **6 TB of replica data before overhead**. Actual usage also depends on compression, compaction, tombstones, indexes, snapshots, and auxiliary structures. Do not treat 6 TB as the final disk capacity to purchase.

### RF Is Not Backup or Business-Level Sharding

Replication keeps multiple copies available when hardware fails; it also propagates accidental deletes and erroneous updates to replicas. Thus, **RF does not replace backups and recovery procedures**. Likewise, partitioning by token does not guarantee every business query is efficient: tables must still be modeled around queries and partition keys.

## 4. How Does RF Combine with Consistency Levels?

Cassandra allows choosing CL per read/write operation; CL does not have to be identical for every workload. In a DC with RF = 3:

\[
\text{local quorum} = \left\lfloor \frac{RF_{\text{local}}}{2} \right\rfloor + 1 = 2
\]

| RF in DC | Acknowledgements Needed for `LOCAL_QUORUM` | Replicas That Can Be Unresponsive While Still Meeting Quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

This table assumes replicas are spread across enough distinct nodes and describes the ability to reach quorum **for one partition**. Network failures, overload, coordinator issues, and non-replica errors can still cause requests to fail.

### Distinguishing Common CLs in a Multi-DC Cluster

Given `dc_hcm: 3` and `dc_hn: 3`:

| Consistency level | Typical Confirmation Requirement | Impact |
| --- | --- | --- |
| `ONE` | One replica responds, possibly across DCs depending on coordinator routing. | Usually low latency, but higher risk of reading stale state before replicas sync. |
| `LOCAL_ONE` | One replica **in the coordinator's DC** responds. | Favors local access; suits workloads accepting eventual consistency. |
| `LOCAL_QUORUM` | At least **2/3 replicas in the coordinator's DC** confirm. | Does not wait for a remote DC's quorum; commonly balances latency and fault tolerance. |
| `QUORUM` | At least **4/6 replicas cluster-wide** confirm. | May require confirmations from a remote DC; affected by WAN latency and inter-DC availability. |
| `EACH_QUORUM` | For **writes**: quorum in **each DC**, here 2 in HCM and 2 in HN. | Guarantees confirmation in every DC at the cost of WAN/remote-DC dependency; not used for standard reads. |
| `ALL` | All **6 replicas** confirm. | Highly sensitive to any failed or slow replica. |

**Note:** `LOCAL` is resolved relative to the **DC of the coordinator** handling the request. Applications should configure the Cassandra driver's local datacenter to match the DC they intend to hit; never interpret `LOCAL_QUORUM` as "always take quorum in HCM" for clients worldwide.

With a `LOCAL_QUORUM` operation in HCM, Cassandra still replicates writes asynchronously to eligible replicas in HN. However, **acknowledgement from HN's quorum is not required for the HCM request to succeed**. While inter-DC links are down or replication lags, a read in HN may observe different data.

### Example Observing Consistency Behavior

Suppose `RF_HCM = RF_HN = 3`:

1. Client A sends an `UPDATE` to a coordinator in HCM with `LOCAL_QUORUM`; two HCM replicas confirm.
2. HCM returns success to A even though HN has not received the write across enough replicas yet.
3. Client B immediately reads in HN with `LOCAL_QUORUM`.
4. If the write has not yet reached HN's quorum, B can read the old value.

Thus, **local quorum in each DC does not mean immediate visibility of new values in another DC**. If the use case requires both DCs to coordinate tightly when accepting a write, evaluate cross-DC CLs such as `EACH_QUORUM` for writes alongside appropriate read guarantees. In exchange, WAN or single-DC failures can directly affect availability.

For reads and writes within the **same DC**, the `LOCAL_QUORUM`/`LOCAL_QUORUM` pair creates overlap between confirming replica sets, reducing the chance of reading stale data. Still, Cassandra resolves conflicts using timestamps and eventual consistency mechanisms. Standard quorum **does not automatically provide transactions or linearizability** for arbitrary concurrent read/write patterns. Conditional operations require separate evaluation of **lightweight transactions (LWT)** and `SERIAL`/`LOCAL_SERIAL`.

## 5. Designing Clusters Around Business Goals

### Scenario A: Single DC, Tolerate One Node Failure

- Have at least three nodes and configure `NetworkTopologyStrategy` with RF = 3.
- Use `LOCAL_QUORUM` for data requiring quorum reads/writes within the DC.
- For a partition, two healthy replicas still satisfy quorum when one replica stops responding.
- Backups and repairs are still required through dedicated processes; RF = 3 does not protect against accidental deletion.

### Scenario B: Two Active-Active DCs

- Each DC has sufficient nodes/racks, and the keyspace specifies RF = 3 for **each** DC.
- HCM clients prefer HCM coordinators; HN clients prefer HN coordinators.
- `LOCAL_QUORUM` lets each DC continue serving more independently during WAN issues, while accepting the possibility of reading unconverged cross-DC data.
- If the same partition is updated concurrently in both DCs, proactively design conflict/idempotency rules, because timestamp resolution is not business-level reconciliation.

### Scenario C: Prioritize Write Confirmation Across Both DCs

- When a write may only be considered complete after reaching quorum in both DCs, consider `EACH_QUORUM` for **writes**.
- With RF = 3 in each DC, two replicas must reply in each DC.
- Inter-DC link issues or an unavailable second DC can cause writes to fail or time out even while the first DC is healthy.
- Do not pick the highest CL out of habit; tie it directly to latency SLAs and fault-tolerance requirements.

## 6. Step-by-Step CQL Deployment

### Step 1: Check Accurate Topology and DC Names

In an environment where you are permitted to inspect the cluster, run:

```bash
nodetool status
```

Inspect the `Datacenter` names in the output, node counts per DC, and node states. Status `UN` (Up/Normal) identifies a node operating normally, though it is not sole proof that data is synchronized or able to tolerate every fault.

You can check the DC/rack of the connected node:

```sql
SELECT data_center, rack
FROM system.local;
```

The `system` keyspace name in the query above is system metadata, not an application keyspace.

### Step 2: Create a Keyspace with Per-DC RF

```sql
CREATE KEYSPACE IF NOT EXISTS orders_ks
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc_hcm': 3,
  'dc_hn': 3
}
AND durable_writes = true;
```

Replace `dc_hcm`/`dc_hn` with actual names. The example assumes each DC has enough nodes to hold three replicas on distinct machines. `IF NOT EXISTS` **does not update** replication of an existing keyspace; modifying an existing keyspace requires a controlled `ALTER KEYSPACE`.

### Step 3: Create Tables Around Queries

Example requirement: *list the most recent orders for a customer*. Choose `customer_id` as the partition key and timestamp/ID fields as clustering keys:

```sql
USE orders_ks;

CREATE TABLE IF NOT EXISTS orders_by_customer (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
```

Example query:

```sql
SELECT customer_id, created_at, order_id, status, total_amount
FROM orders_by_customer
WHERE customer_id = 123e4567-e89b-12d3-a456-426614174000
LIMIT 20;
```

Because the query includes the partition key, Cassandra targets the right replica group. `LIMIT 20` caps rows in a single result, but **does not replace multi-page paging** or partition-size governance policies. If a single customer has millions of orders, consider bucketing partitions by month/year and adjusting the query accordingly. RF does not fix oversized partitions.

### Step 4: Choose Consistency for Operations

In `cqlsh`, you can set the interactive session CL:

```text
CONSISTENCY LOCAL_QUORUM;
```

The `CONSISTENCY` command here is a **cqlsh command**, not a CQL `CREATE`/`SELECT` statement, and does not impose CL on a Spring application. The application/driver must configure its own request consistency policy.

### Step 5: Verify Keyspace Replication

```sql
SELECT keyspace_name, replication
FROM system_schema.keyspaces
WHERE keyspace_name = 'orders_ks';
```

Verify that the strategy and RF values match topology. Beyond schema, check node health, inter-DC traffic, pending compaction/repairs, and actual data distribution. **A correct schema is not enough to conclude that every replica already holds historical data**, especially right after changing RF or adding a DC.

## 7. When and How Should RF Be Changed?

Suppose initially the system had only `dc_hcm` with RF = 3; after expanding with datacenter `dc_hn` and preparing appropriate topology, the keyspace must be updated:

```sql
ALTER KEYSPACE orders_ks
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc_hcm': 3,
  'dc_hn': 3
};
```

**An ALTER statement only updates the keyspace's replication configuration.** It does not mean historical data has been streamed and synced to the new replicas. Expanding a DC typically requires a dedicated operational plan: provisioning nodes in the right topology, bootstrapping/streaming or rebuilding per your Cassandra version's runbook, running repairs, and verifying data before shifting traffic. Increasing RF within an existing DC likewise requires planning how historical data reaches new replicas and checking repair status.

A practical sequence:

1. **Assess:** record current RF, CL, node/rack counts, total data size, link bandwidth, fault-tolerance requirements, and Cassandra version.
2. **Prepare topology:** add nodes/DC, configure snitch, and verify cluster status and actual DC names.
3. **Update schema:** run `ALTER KEYSPACE` with the calculated target RF.
4. **Synchronize data:** execute streaming/rebuild/repair steps matching how nodes or DCs were added and your deployment version; monitor throughput, errors, disk capacity, and convergence.
5. **Verify:** cross-check keyspace schema, replica placement, node states, sample data, and metrics before gradually shifting traffic or raising CL.
6. **Monitor post-change:** watch read/write timeouts, unavailable errors, p95/p99 latency, disk load, pending tasks, and inter-DC traffic.

When reducing RF or decommissioning a DC, evaluate redundancy loss separately along with safe decommission/cleanup procedures. Never run a single `ALTER` command and assume the operational transition is finished.

## 8. Where Does Spring Data Cassandra Sit?

In application architecture, Spring Data Cassandra maps objects to tables and supports repositories, `CassandraTemplate`, and CQL operations. **Replication is defined at the Cassandra keyspace level**, while the driver/request determines coordinator selection and CL for each operation.

Illustrative connection configuration for **Spring Boot 3.x**:

```yaml
spring:
  cassandra:
    contact-points:
      - cassandra-hcm-1.example.internal
      - cassandra-hcm-2.example.internal
    port: 9042
    local-datacenter: dc_hcm
    keyspace-name: orders_ks
    request:
      consistency: LOCAL_QUORUM
```

Property names and configuration capabilities depend on the specific Spring Boot and driver versions; verify against your project's version documentation. Hostnames shown here are illustrative only. `local-datacenter` must match Cassandra's topology; this property helps the driver route hosts/coordinators within the local DC. `request.consistency` sets the default request CL per the version's support mechanism. If one business flow needs a different CL, configure it on the statement or via driver/request options supported by Spring Data.

Application flow:

```mermaid
flowchart LR
    A["Business service"]
    B["Spring Data Cassandra: Repository / CassandraTemplate"]
    C["Cassandra Java driver: routing, CL, paging"]
    D["Coordinator in the DC closest to the application"]
    E["Replicas per keyspace RF"]
    A --> B --> C --> D --> E
```

Key points to remember:

- `@Table`, `@PrimaryKey`, and mapping annotations describe **tables/keys**, not RF configuration.
- Neither repositories nor `CassandraTemplate` can turn a table into RF = 3 if its keyspace only configures RF = 1.
- The driver uses `local-datacenter` to pick suitable hosts; consistency level is a per-request decision **distinct** from keyspace replica count.
- Driver/Spring Data paging queries across multiple pages, **without increasing replicas or altering CL**. Keep queries anchored on the partition key, avoiding fan-outs and unnecessary scans.
- When a request times out, never assume the write definitely failed: some replicas may have already applied it. The system must design retries and idempotency tailored to the operation type.

### Example Incident Analysis from the Spring Side

**Symptom:** A service in HCM using `LOCAL_QUORUM` receives `Unavailable` errors when only one Cassandra node in HCM is healthy. The keyspace declares `dc_hcm: 3` and `dc_hn: 3`.

**Explanation:** HCM requires at least **two local replicas** of the partition to satisfy `LOCAL_QUORUM`. Having three healthy replicas in HN cannot fulfill **HCM's local** quorum for this request.

**Verification steps:** check the status of replicas owning the partition, actual node/rack count in HCM, driver coordinator and DC settings, keyspace schema, network incidents, and timeout/unavailable metrics. Temporarily switching to `LOCAL_ONE` may restore availability at the cost of weaker confirmation guarantees; do so only if business rules allow and an operational response plan is in place.

## 9. Misconceptions That Lead to Flawed Designs

| Misconception | Accurate Understanding |
| --- | --- |
| "RF = 3 means the cluster only needs three nodes." | RF = 3 asks for up to three distinct replicas **within the specified DC**; topology must provide enough nodes and proper failure domains. |
| "Having two DCs means Cassandra automatically keeps three replicas per DC." | Only when `NetworkTopologyStrategy` explicitly configures that RF for each DC. |
| "Using `LOCAL_QUORUM` ensures both DCs always see identical data immediately." | Quorum is local only; the other DC may not yet have received all new updates. |
| "Higher RF always makes the system more consistent." | RF increases replica count; read/write confirmation guarantees still depend on CL and conflict handling. |
| "Setting `ALL` is always safest." | `ALL` requires every replica to answer, hurting availability during node or WAN issues and raising latency. |
| "Once `ALTER KEYSPACE` finishes, historical data is already in the new DC." | Updating schema and completing streaming/rebuild/repair are separate tasks. |
| "RF = 3 means we already have backups." | Logic bugs or accidental deletes propagate to all replicas; backups and restore capabilities remain essential. |
| "Just using a Spring repository makes queries fast." | You still need query-driven partition keys/tables, bounded partition sizes, and proper paging. |

## 10. Practice Exercises

**Exercise 1 — calculating quorum.** A cluster has `dc_a: 5` and `dc_b: 3`. Compute the required acknowledgements for `LOCAL_QUORUM` in each DC, cluster-wide `QUORUM`, and `EACH_QUORUM` on writes.

<details>
<summary>Suggested Answer</summary>

- DC A: `⌊5/2⌋ + 1 = 3`; DC B: `⌊3/2⌋ + 1 = 2`.
- Total RF = 8, so `QUORUM = ⌊8/2⌋ + 1 = 5`.
- `EACH_QUORUM` for writes: requires 3 confirmations in A **and** 2 confirmations in B.

</details>

**Exercise 2 — choosing a policy.** An application serves users across two regions. Each DC has at least three nodes; order placement must remain operational in a healthy DC if the WAN link temporarily drops. Choose a starting RF and CL, then identify one data risk.

<details>
<summary>Suggested Answer</summary>

- Use `NetworkTopologyStrategy` with RF = 3 in **each DC** and `LOCAL_QUORUM` as a starting point if the business accepts local consistency.
- Risk: writes confirmed in DC A might not immediately appear in DC B. You need idempotency/conflict-resolution rules for cross-DC operations; if writes must be confirmed in both DCs, evaluate different CLs and SLAs.

</details>

**Exercise 3 — reading configuration.** A keyspace has `{'class':'NetworkTopologyStrategy', 'dc_a':3, 'dc_b':2}`. DC B has two healthy replicas and uses `LOCAL_QUORUM`. If one replica in B fails, will requests from a DC B coordinator meet CL?

<details>
<summary>Suggested Answer</summary>

No. With RF B = 2, `LOCAL_QUORUM` requires both replicas to respond. RF = 2 cannot tolerate losing even one replica at local quorum CL. This is one reason RF = 3 is generally preferred over RF = 2 for fault tolerance when using quorum.

</details>

## 11. Pre-Production Design Checklist

- [ ] Confirm actual DC/rack names from Cassandra and verify topology/snitch settings.
- [ ] Use `NetworkTopologyStrategy` for production keyspaces; define RF explicitly per **each DC**.
- [ ] Ensure node counts, racks, storage capacity, and failure domains satisfy the target RF.
- [ ] Calculate quorum from the **DC's RF**, never confusing it with total node count.
- [ ] Choose CL based on latency, fault-tolerance conditions, consistency needs, and cross-DC business requirements.
- [ ] Design tables and partition keys around actual queries; manage large/hot partitions and paging.
- [ ] Verify keyspace replication in `system_schema.keyspaces` and Spring/driver local DC and CL configuration.
- [ ] Prepare streaming/repair plans when changing RF, and maintain backups/restores independent of replication.
- [ ] Monitor timeouts, unavailable errors, latency, disk usage, node health, and inter-DC replication traffic.

**Key Takeaway:** RF answers *"how many times is each partition copied, and in which DCs?"*; replication strategy answers *"where does Cassandra place replicas?"*; consistency level answers *"how many confirmations do reads/writes need before returning a result?"*. All three decisions must align with partition key design, business requirements, and real topology.
