# Cluster, Node, Datacenter, and Rack in Apache Cassandra

Apache Cassandra is a distributed NoSQL database following a *peer-to-peer* model: data is split into multiple **partitions**, distributed across **nodes**, and replicated so the system continues serving traffic when some machines or infrastructure zones fail. When using **Spring Data Cassandra**, applications interact through entity mapping, repositories, `CassandraTemplate`, or CQL, yet query speed, fault tolerance, and consistency level still depend on how Cassandra organizes the cluster.

This lesson focuses on four foundational concepts: **cluster, node, datacenter, and rack**. From there, we will see why the partition key, replication factor, consistency level, and Spring driver configuration are directly tied to deployment architecture.

## 1. Four Organizational Tiers of a Cassandra System

| Concept | Meaning | Key Takeaway |
| --- | --- | --- |
| **Cluster** | A collection of Cassandra nodes participating in a single distributed system, sharing topology and schema information. | A cluster can span multiple datacenters; there is no central node owning all data. |
| **Node** | A Cassandra process/instance, typically running on a machine or VM/container, storing local data and communicating with other nodes. | A node holds token ranges and assigned replicas; any suitable node can act as **coordinator** for a CQL request. |
| **Datacenter (DC)** | A group of nodes assigned the same DC name in Cassandra to reflect deployment boundaries and replication policies. | It can correspond to a geographic region, a physical datacenter, or an infrastructure group; the DC name is a **logical** name in Cassandra. |
| **Rack** | A group of nodes within a DC assigned the same rack name, representing a smaller failure domain than a DC. | It can map to a physical rack, an availability zone, or an independent network/power group, depending on operations. |

The hierarchical relationship is typically visualized as follows:

```mermaid
flowchart TB
    APP["Spring Data Cassandra Application"] --> DRIVER["Java driver: prefers dc_hcm"]
    subgraph CLUSTER["A Cassandra Cluster"]
        subgraph HCM["Datacenter dc_hcm"]
            H1["Node H1 · rack_1"]
            H2["Node H2 · rack_2"]
            H3["Node H3 · rack_3"]
        end
        subgraph HN["Datacenter dc_hn"]
            N1["Node N1 · rack_1"]
            N2["Node N2 · rack_2"]
            N3["Node N3 · rack_3"]
        end
    end
    DRIVER -->|"CQL connection to coordinator"|H1
```

The diagram is an example of **one cluster with two DCs, each having three nodes across three logical racks**. The arrows illustrate where the client sends requests; they do not represent all internal replication flows. In practice, each rack can contain multiple nodes and each node typically owns multiple token ranges.

### Cluster Without a Fixed Primary Node

Unlike traditional primary/replica architectures, Cassandra does not force all operations through a single server. The node receiving a request from the driver acts as the **coordinator** for that request: identifying the relevant replicas, forwarding/collecting results, and responding to the client. The next query may use a different node as coordinator.

Nodes exchange membership and state information via **gossip**. A **seed node** is merely an initial contact point to help a new node discover the cluster; a seed is **not** a master, nor do seed nodes hold exclusive control over schema, reads, or writes. When adding or replacing nodes, data must be transferred through streaming; gossip only propagates state metadata, not full data.

## 2. What Does a Node Store and Where Are Partitions Placed?

Each Cassandra node has its own memory, CPU, network, and disk. Written data typically flows through the **commit log** and **memtable**, then gets persisted as **SSTables**; compaction, repair, and read/write operations all consume node resources. No single node has a "whole-data" view as a shared storage volume.

For a table with a partition key, Cassandra determines data placement through a conceptual chain:

1. Extract the **partition key** from the record or query.
2. Use a **partitioner** (commonly `Murmur3Partitioner`) to hash the key value into a **token**.
3. Locate the token's position in the token space (a *ring* is the visual model).
4. Select the **replica nodes** according to the **keyspace**'s replication strategy, the replica count per DC, and the topology/rack layout.

For example, an orders table has `customer_id` as its partition key. Orders for the same customer belong to the same logical partition, stored on the nodes holding replicas of that partition. Queries filtering accurately by `customer_id` can be routed to the appropriate replicas; queries missing the partition key typically force Cassandra to work over a much broader scope and may not be efficiently supported.

```sql
CREATE TABLE commerce.orders_by_customer (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    total decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

-- Fetch recent orders for a customer.
SELECT created_at, order_id, total
FROM commerce.orders_by_customer
WHERE customer_id = 11111111-1111-1111-1111-111111111111
LIMIT 20;
```

In the example above, `customer_id` determines the **partition**; `created_at` and `order_id` are **clustering columns**, determining the ordering of rows *within* the partition. They do not create new partitions on their own. Partition key design must balance load distribution and query patterns; a customer with too many records can create an overly large partition, in which case splitting by time bucket or an intentional composite partition key should be considered.

### Token Range, Vnode, and Replica Are Distinct Concepts

- **Token range** is an interval in the hash space that a node is responsible for according to token assignment.
- **Virtual node (vnode)** allows one node to own multiple tokens/ranges instead of just one contiguous segment on the ring; this aids data distribution and rebalancing during topology changes.
- **Replica** is a copy of a **partition** on a node. The number and placement of replicas are governed by the replication policy, not simply by the number of token ranges.

Therefore, "which node holds a partition?" cannot be answered from the DC or rack name alone: you need the partition key, token map, and the keyspace's replication strategy.

## 3. How Do Datacenter and Rack Determine Fault Tolerance?

A **datacenter** is a key boundary in the replication strategy and in client node selection. Names like `dc_hcm` and `dc_hn` in the example are logical names configured by the administrator; a machine does not automatically become a DC just because it is physically in Ho Chi Minh City or Hanoi. Cassandra uses topology information provided by the **snitch** to know which DC/rack each node belongs to.

A **rack** is a unit describing shared failure risk within a DC. If nodes are placed on the same power supply or the same availability zone yet declared as multiple independent racks, Cassandra may distribute replicas based on a mistaken view of fault tolerance. Conversely, putting nodes in separate failure domains into the same rack forfeits the benefits of rack awareness.

With `NetworkTopologyStrategy`, Cassandra attempts to spread replicas across different racks **within each DC** when topology permits. For instance, a DC with three nodes across three racks and RF = 3 can hold the three replicas of a partition on three separate racks. When fewer racks than RF exist, replicas must still be placed on available nodes; you cannot expect RF independent failure domains.

**Note:** Replication factor (RF) is the number of **copies of each partition within one DC** under `NetworkTopologyStrategy`, not the number of copies per rack. Nor is a rack equivalent to a node.

### Configuring Per-DC Replication

```sql
CREATE KEYSPACE commerce
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_hcm': 3,
    'dc_hn': 3
}
AND durable_writes = true;
```

The CQL above means: for **each partition** in keyspace `commerce`, Cassandra aims to maintain **3 replicas in `dc_hcm`** and **3 replicas in `dc_hn`**. This is a *keyspace-level* setting; any two tables in the same keyspace share that replication policy. DC names in CQL must **match exactly** the DC names reported by the nodes.

To realize this configuration soundly, each DC needs enough nodes and appropriate rack distribution. RF = 3 with only two nodes in a DC does not yield three independent copies across three machines; additional replicas also consume disk space and network bandwidth. Replication increases fault tolerance, but does not replace backups, snapshots, or recovery procedures for accidental data deletion.

## 4. How Does a Write/Read Operation Traverse the Cluster?

Suppose Spring Data Cassandra connects to `dc_hcm` and accesses a partition with RF = 3 in each DC:

```mermaid
sequenceDiagram
    participant A as Spring Application
    participant C as Coordinator at dc_hcm
    participant R1 as Replica HCM 1
    participant R2 as Replica HCM 2
    participant R3 as Replica HCM 3
    A->>C: Write partition P (LOCAL_QUORUM)
    C->>R1: Send mutation
    C->>R2: Send mutation
    C->>R3: Send mutation
    R1-->>C: ACK
    R2-->>C: ACK
    C-->>A: Succeeds once 2 ACKs arrive from dc_hcm
    Note over C,R3: Remaining replica and other DC are synchronized via replication
```

This is an **illustrative** flow to explain how many responses must be awaited; the actual dispatch schedule is determined by the coordinator, and replicas in the other DC are also part of the replication plan. Returning "success" under `LOCAL_QUORUM` does **not** guarantee that at that exact instant every replica in both DCs has received the same data.

For a **read** operation, the driver selects an appropriate coordinator; the coordinator contacts the required replicas according to the consistency level, reconciles versions/timestamps when needed, and returns the result. Replicas can temporarily diverge during network or node failures; mechanisms such as repair help restore synchronization. Cassandra does not provide the same multi-partition transactional semantics as a traditional RDBMS.

### How Consistency Levels Relate to DCs

| Consistency level | Response requirement, seen from the RF = 3 per DC example | Trade-off |
| --- | --- | --- |
| `LOCAL_ONE` | One replica in the local DC responds. | Low latency and minimal replica requirement; a read may miss the latest write if a replica lags behind. |
| `LOCAL_QUORUM` | Requires a majority of replicas **in the local DC**: `floor(3/2) + 1 = 2`. | Balances availability and consistency within one DC. |
| `QUORUM` | Requires a majority across the **total number of replicas** of all involved DCs; with total RF = 6, this is 4. | May require responses over cross-DC links, increasing latency. |
| `EACH_QUORUM` | **On writes**, requires a quorum in **each DC**; in the example, 2 ACKs from every DC. | Tightens write acknowledgment across DCs; not used as a standard read consistency choice. |
| `ALL` | Requires responses from all replicas. | Sensitive to losing a single replica, easily reducing availability. |

With RF = 3 in a DC, a `LOCAL_QUORUM` read and a `LOCAL_QUORUM` write have overlapping replica sets because `2 + 2 > 3`. This helps reads observe acknowledged writes within that DC under Cassandra's consistency model. However, **quorum does not imply linearizability**, nor does it automatically resolve all concurrent write conflicts; Cassandra typically resolves versions by timestamp. Requirements that condition updates such as "write only if not already existing" call for evaluating lightweight transactions (LWT) and their cost.

### Failure Scenarios

If `dc_hcm` has three replicas and **one replica becomes unreachable**, `LOCAL_QUORUM` queries can generally still complete via the remaining two replicas. If **two replicas** in that DC stop responding, `LOCAL_QUORUM` in `dc_hcm` will fail even if `dc_hn` still has all three nodes up. To continue serving from `dc_hn`, the application needs a way to route traffic/re-establish connections to that DC and use an appropriate consistency level. One should not assume failover happens completely automatically at every layer.

In particular, `LOCAL_QUORUM` in `dc_hcm` and `LOCAL_QUORUM` in `dc_hn` rely on **two different local replica sets**. A write just acknowledged in one DC has not necessarily appeared immediately in the other DC. If the use case requires write confirmation in both DCs before returning a result, you must evaluate suitable consistency levels alongside their latency and availability costs.

## 5. How Does a Spring Data Cassandra Application See the Topology?

Spring Data Cassandra provides table-mapping APIs, `CassandraRepository`, `CassandraTemplate`, and a CQL access layer. Underneath, the **Java driver** manages connections, topology metadata, coordinator selection, and load-balancing policies. Hence, configuring the **local datacenter** in the driver is critical when a cluster spans multiple DCs.

Example **Spring Boot 3.x** application configuration:

```yaml
spring:
  cassandra:
    contact-points: 10.0.1.11:9042,10.0.1.12:9042
    local-datacenter: dc_hcm
    keyspace-name: commerce
```

The IPs are illustrative only. `contact-points` are initial connection endpoints for the driver to discover the cluster—they are **not** a complete list of nodes or "masters." `local-datacenter` must match the exact DC name advertised by Cassandra; the driver can prioritize coordinators in that DC to avoid unnecessary cross-region round-trips. Depending on the Spring Boot/driver version, property names and advanced configuration styles may vary; always verify against the version in use.

The application can set the consistency level per operation requirement (for example, `LOCAL_QUORUM` reads/writes for data requiring high freshness). This is a per-request or driver-profile choice—it does not arise automatically just from using `CassandraRepository` or `CassandraTemplate`.

**Responsibility Boundaries:**

| Layer | Key Responsibilities |
| --- | --- |
| **CQL schema/keyspace** | Partition key, clustering columns, `NetworkTopologyStrategy`, RF per DC. |
| **Cassandra cluster** | Actual nodes holding token ranges/replicas, DC/rack topology, membership state, repair/streaming. |
| **Java driver / Spring Boot** | Contact points, local DC, coordinator selection, timeout/retry policies, and request consistency. |
| **Spring Data Cassandra** | Entity mapping, repositories, templates, translating application operations into appropriate CQL. |

Syntactically valid entity mapping cannot rescue a query hitting the wrong partition key; conversely, a query-driven schema paired with proper local DC configuration avoids many full scans and cross-region latency penalties.

## 6. Verifying Topology During Deployment and Troubleshooting

The following commands are meant for a Cassandra environment where you have observability access; they help verify the assumptions discussed in this lesson:

```bash
# Check nodes by datacenter, rack, and Up/Down status.
nodetool status

# View cluster info and related configuration.
nodetool describecluster
```

```sql
-- Run in cqlsh to check the DC/rack name of the connected node.
SELECT data_center, rack, host_id
FROM system.local;

-- Check the actual replication strategy and RF of the keyspace.
SELECT keyspace_name, replication
FROM system_schema.keyspaces
WHERE keyspace_name = 'commerce';
```

When reading `nodetool status`, distinguish between **node Up/Down** and **ring join/leave state** (Normal, Joining, Leaving, Moving). A node in `UN` state usually means *Up/Normal*, which does not guarantee that every query to that node is fast or that data has been fully repaired.

When inspecting a new cluster or diagnosing high latency, ask in turn:

1. Do the datacenter and rack names reported by nodes match actual failure domains? Are any nodes misconfigured with the wrong snitch/topology?
2. Is the per-DC RF less than or equal to the expected healthy node count, and is the rack spread sufficiently independent?
3. Does the Spring driver declare the correct `local-datacenter` and send traffic to the intended coordinators?
4. Which consistency level do critical operations use? Are they accidentally requiring cross-DC quorum on a latency-sensitive query path?
5. Does the partition key distribute traffic evenly? A "hot partition" can overload the same group of replicas even when the cluster has plenty of idle nodes.
6. After node replacements, RF changes, or prolonged outages, have **repair** plans and data maintenance been executed? Hinted handoff only assists with short-term outage recovery and does not replace anti-entropy repair.

| Symptom | Likely Topology Relation | Verification Direction |
| --- | --- | --- |
| Queries from one region are very slow | Coordinator/replicas in a distant DC, cross-DC network links, or overly strict consistency. | Check driver local DC, coordinator address, consistency type, and RTT. |
| Losing one rack causes widespread query errors | Replicas concentrated in the same failure domain, unsuitable RF or rack mapping. | Cross-check `nodetool status`, snitch, and keyspace replication. |
| New node added but disk usage remains unbalanced | Streaming/bootstrapping incomplete, skewed token distribution or partition sizes. | Check node status, streaming progress, and data distribution. |
| Some read values are inconsistent | Replicas out of sync, incomplete repairs, or conflicting concurrent writes. | Check consistency, timestamps, replica health, and repair schedule. |

## 7. Synthesis Scenario

An e-commerce system runs in two DCs, `dc_hcm` and `dc_hn`, each with three nodes across three separate racks. Keyspace `commerce` uses `NetworkTopologyStrategy` with RF = 3 in each DC. The Ho Chi Minh City sales service runs Spring Data Cassandra, declares `local-datacenter: dc_hcm`, and writes with `LOCAL_QUORUM`.

- **Customer places an order:** the driver sends the CQL operation to an appropriate coordinator in `dc_hcm`; the coordinator coordinates the replicas of the partition identified by `customer_id`. Once two ACKs arrive from `dc_hcm` replicas, the write can return success.
- **One `dc_hcm` node goes down:** if the two required replicas still respond, `LOCAL_QUORUM` still succeeds; the system must handle the failed node and afterward ensure data synchronization.
- **All of `dc_hcm` loses connectivity:** an application configured solely to serve from `dc_hcm` does not automatically gain full capability to serve from `dc_hn`. Traffic/driver region-failover plans and evaluation of replicated data must be designed in advance.
- **Querying all orders in the system without `customer_id`:** having many nodes in a cluster does not turn this query into an efficient operation. With Cassandra, you need a table/data pipeline tailored to that query pattern or a suitable analytics system.

**Self-check:** (1) How does a seed node differ from a coordinator? (2) With RF = 3, how many replicas must respond in the local DC for `LOCAL_QUORUM`? (3) What is the benefit of placing three replicas across three logical racks rather than in the same failure domain? (4) Why does the driver need to know the local DC? (5) Why can't you determine replica placement from a single node's name alone?

**Suggested answers:** (1) Seeds assist initial cluster discovery; coordinators handle individual requests. (2) Two. (3) Reduces the risk of losing multiple replicas simultaneously when one rack/infrastructure zone fails. (4) To prioritize local connections and coordinators, controlling cross-DC latency. (5) You need the partition key/token map along with the replication strategy and topology.

Once you understand the **cluster → datacenter → rack → node** hierarchy, you can connect query-driven table design to replica placement, request consistency, and how Spring Data Cassandra actually interacts with a distributed data system.
