# Distinguishing Single-Node Configuration from Multi-Node Clusters in Cassandra

When developing applications with **Spring Data Cassandra**, you can run Apache Cassandra on a single node on your personal machine or connect to a cluster of multiple nodes in test and production environments. CQL syntax, entity mapping, repositories, and `CassandraTemplate` remain fundamentally the same, yet **how they are configured and what operational guarantees hold change significantly**: whether data is replicated, which node failures the system survives, how clients discover topology, and which consistency levels are genuinely available.

This lesson belongs to the **Environment** chapter of the `SPRING_DATA_CASSANDRA` module. The goal is to accurately distinguish single-node and multi-node configurations, configure keyspaces and the driver properly, inspect running clusters, and avoid false assumptions when moving an application from development to a distributed cluster.

## 1. Concepts That Must Not Be Confused

| Concept | Meaning | Example |
|---|---|---|
| **Node** | A Cassandra process with its own local data, commit log, memtables, and SSTables | One VM running one Cassandra process |
| **Cluster** | A group of Cassandra nodes collaborating to store and serve data | Cluster `orders-prod` consisting of three nodes |
| **Datacenter (DC)** | A named logical group of nodes; replication and certain consistency levels are defined per DC | `dc1`, `dc2` |
| **Rack** | A group of nodes representing a failure domain within a DC, guiding replica placement | `rack1`, `rack2`, `rack3` |
| **Partition** | A unit of data identified by a partition key; placement is determined by token and topology | Customer X's events in November |
| **Replica** | A node holding a copy of a partition; each partition may have multiple replicas | RF=3: up to three copies per placement strategy |
| **Replication factor (RF)** | Number of replicas configured for a keyspace, usually per DC | `{'dc1': 3}` |
| **Consistency level (CL)** | Number/scope of replica responses required for a read or write operation | `LOCAL_ONE`, `LOCAL_QUORUM` |
| **Seed node** | Contact point helping nodes discover the cluster via gossip at startup | `10.20.0.11` and `10.20.0.12` |
| **Contact point** | Cassandra address used by the driver for initial connection and topology discovery | `10.20.0.11:9042` |

A cluster **can consist of just a single node**. Therefore, the phrase "Cassandra cluster" does not automatically imply the system survives losing a machine. Conversely, having three nodes does not automatically give every partition three replicas: **RF must be configured in the keyspace**, and also depends on available nodes and the replication strategy.

Nodes joining the same cluster must agree on cluster identity and structure properties; individual nodes have their own addresses and storage paths. Any node can act as **coordinator** when receiving a request from the driver, then forwarding operations to the replicas responsible for that partition.

## 2. Quick Comparison: Single-Node vs. Multi-Node

| Aspect | Single Node for Learning/Dev | Three-Node Cluster in One DC |
|---|---|---|
| Number of Cassandra processes | 1 | 3 |
| Typical purpose | Running CQL, entities/repositories, learning schemas | Testing replication, node failures, routing, CL, load |
| Illustrative RF in `dc1` | 1 | 3 |
| Availability if one node stops | No node left to serve data | May continue serving under an appropriate CL |
| Copy count when illustrative RF applies | 1 | 3, typically across three distinct nodes |
| Client connection | Can use a single contact point | Should configure multiple reachable contact points |
| Topology metadata | One node, one logical DC/rack | Multiple nodes, possibly multiple racks or DCs |
| Distributed fault testing | Limited | Can simulate node disconnects, missing replicas |
| Operational cost | Low | Higher: networking, disk, repair, compaction, monitoring |
| Production suitability | Generally unsuitable as an HA system | Provides an HA foundation, yet still requires proper config and operations |

**RF and CL are not magic switches that automatically create availability.** A single node at RF=1 has no backup copy for failover. Three nodes at RF=3 with proper topology allow certain operations to keep succeeding when one node is lost, though exact limits depend on CL, replica health, DC, and failure type.

## 3. Request Path in Both Environments

Cassandra uses the same client/server model and CQL in both environments, though the network hops differ.

```mermaid
flowchart LR
  subgraph ONE["Single-Node Environment"]
    A["Spring Data Cassandra"] --> B["Driver"]
    B --> C["Node A: coordinator + replica"]
  end
```

In a single-node configuration with RF=1, the process receiving the request also holds the partition's sole replica. Data still passes through the commit log, memtable, and SSTables; there is no other node to keep serving if this node stops.

```mermaid
flowchart LR
  APP["Spring Data Cassandra"] --> DRIVER["Cassandra driver"]
  DRIVER --> COORD["Node A: coordinator"]
  COORD --> R1["Replica A"]
  COORD --> R2["Replica B"]
  COORD --> R3["Replica C"]
  R1 --> ACK["Sufficient ACKs per CL"]
  R2 --> ACK
  R3 --> ACK
  ACK --> DRIVER
```

In a multi-node cluster, the **coordinator** receives the CQL and locates replicas from the partition key's token, topology, and keyspace settings. One replica may coincide with the coordinator node; the diagram separates roles for clarity. The coordinator only needs enough responses **per the requested CL**, rather than waiting on every replica for every CL.

If the exact same `repository.save(event)` call runs on both setups, Java code may stay unchanged. Yet the number of replicas written, risk when a node fails, and cross-node coordination latency can all differ.

## 4. Single-Node Setup: Enough to Learn, Not a Full Distributed Simulation

The goal of a single-node environment is creating a Cassandra instance reachable via CQL, using an RF=1 keyspace, and verifying Spring Boot connects cleanly.

Example configuration **highlighting key parameters** in `cassandra.yaml` when running directly on a dev machine:

```yaml
cluster_name: 'cassandra-local'
listen_address: 127.0.0.1
rpc_address: 127.0.0.1
native_transport_port: 9042

seed_provider:
  - class_name: org.apache.cassandra.locator.SimpleSeedProvider
    parameters:
      - seeds: "127.0.0.1"
```

The lines above are **an excerpt**, not a complete `cassandra.yaml`. Parameter names and snitch/rack mechanisms can vary by release; preserve the remaining defaults appropriate for your installed version. When running Docker, Kubernetes, or VMs with separate network interfaces, `127.0.0.1` cannot be used for inter-node communication.

With a snitch reading DC/rack info from a file, e.g., `cassandra-rackdc.properties`:

```properties
dc=dc1
rack=rack1
```

The name `dc1` matters because it must match the DC name in the keyspace replication configuration and the driver's `local-datacenter`.

### Creating a Single-Node Keyspace

For a learning environment, an example using **NetworkTopologyStrategy** with one replica in `dc1`:

```sql
CREATE KEYSPACE IF NOT EXISTS shop_dev
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
}
AND durable_writes = true;
```

Then:

```sql
USE shop_dev;

CREATE TABLE events_by_customer_day (
    customer_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((customer_id, bucket_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

In this environment, `LOCAL_ONE` is an appropriate CL for learning reads/writes. `LOCAL_QUORUM` with RF=1 also requires only **one** replica in the DC, since majority of one is one; it **does not turn data into multiple copies**. Similarly, CL `ALL` with RF=1 is still just one response. Hence, you cannot evaluate multi-node fault tolerance simply by changing CL in a single-node environment.

Some older guides use `SimpleStrategy` for local keyspaces. When learning DC-aware replication and preparing to transition to clusters, `NetworkTopologyStrategy` with `dc1: 1` makes the distinction clearer. For multi-DC production, use a DC/rack-aware replication strategy matched to topology.

## 5. Multi-Node Setup: Shared Cluster Identity, Distinct Node Addresses

Suppose we deploy **three nodes within the same datacenter `dc1`**:

| Node | Illustrative Internal IP | Datacenter | Logical Rack |
|---|---|---|---|
| A | `10.20.0.11` | `dc1` | `rack1` |
| B | `10.20.0.12` | `dc1` | `rack2` |
| C | `10.20.0.13` | `dc1` | `rack3` |

The addresses in this example are **not real infrastructure addresses**. Racks only improve fault tolerance when rack names reflect genuinely independent failure domains; assigning three different rack names to three VMs sharing one physical single point of failure adds zero resilience.

Each node has its own configuration yet shares the **same `cluster_name`** and an appropriate seed list. Example for Node A:

```yaml
# Excerpt from Node A's cassandra.yaml
cluster_name: 'shop-cluster'
listen_address: 10.20.0.11
rpc_address: 0.0.0.0
broadcast_rpc_address: 10.20.0.11
native_transport_port: 9042

seed_provider:
  - class_name: org.apache.cassandra.locator.SimpleSeedProvider
    parameters:
      - seeds: "10.20.0.11,10.20.0.12"
```

On nodes B and C, set `listen_address` to **that node's own IP**; `broadcast_rpc_address` must also be an address reachable by clients on the deployment network. Do not copy Node A's `listen_address` blindly onto every machine. When `rpc_address` is `0.0.0.0`, Cassandra needs an explicit client-facing address rather than `0.0.0.0`; `broadcast_rpc_address` provides the address reachable from outside the node.

In each node's `cassandra-rackdc.properties` when using the corresponding snitch:

```properties
# Node A
dc=dc1
rack=rack1
```

```properties
# Node B
dc=dc1
rack=rack2
```

```properties
# Node C
dc=dc1
rack=rack3
```

Ensure the snitch/topology mechanism configured in your Cassandra release matches how DC/rack values are supplied. On installations using `GossipingPropertyFileSnitch`, DC/rack are declared via files as above. The `endpoint_snitch` setting belongs to server-side Cassandra configuration, not the application's `spring.cassandra.*` properties.

### What Do Seed Nodes Actually Do?

Seeds are **contact points when a node joins or rejoins the cluster**; seeds help nodes discover other members via gossip. A seed is **not** a "primary/master node," does not hold all data, and does not handle every query. Cassandra does not operate with a single master for mutations.

Pick a few stable, reachable seed addresses; every node needs an appropriate seed config for the topology. If all seeds are unreachable in certain startup situations, a new node may fail to discover the cluster even while existing nodes continue serving data.

**Do not confuse Cassandra seeds with driver contact points:**

- Seeds are **server-to-server** configuration for cluster discovery.
- Contact points are **client-to-server** configuration for initial Cassandra driver connection.
- Both are initial bootstrap addresses, not an exhaustive list of "every node allowed to store data."

Inter-node connectivity also depends on internal network ports, firewalls, routing, DNS resolution, security, and advertise/broadcast addresses. The standard CQL port is **9042**; internode traffic typically uses other ports depending on version and config. Do not open only the client port and assume the cluster can communicate fully.

## 6. Keyspace Determines Replication, Not Node Count Alone

With three nodes in the same DC, create an illustrative production keyspace:

```sql
CREATE KEYSPACE IF NOT EXISTS shop_prod
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;
```

`'dc1': 3` specifies **replication factor 3 in `dc1`**. When topology provides three eligible nodes, Cassandra picks three replicas for each partition via token and placement algorithms. It does **not** mean a write waits for three ACKs: ACK count depends on each request's consistency level.

Cases to distinguish:

| Nodes in `dc1` | Configured RF | Practical Reality |
|---:|---:|---|
| 1 | 1 | One copy, no node-level failover |
| 3 | 1 | Each partition typically has one replica; extra nodes exist, yet data lacks replication |
| 3 | 2 | Each partition has two replicas; `LOCAL_QUORUM` requires 2 responses |
| 3 | 3 | Each partition has three replicas; `LOCAL_QUORUM` requires 2 responses |
| 3 | Greater than 3 | Not enough nodes for desired RF; cannot create required independent copies |

RF also affects capacity. If RF=3 on exactly three nodes, overall each node stores a copy of most data for every partition in that DC. **You cannot conclude that three nodes at RF=3 yield triple the usable data capacity of one node at RF=1**; replication consumes additional disk, write bandwidth, repair, and compaction resources.

When scaling out node count while keeping RF=3, replica data rebalances across the larger node set according to tokens and topology. Adding nodes does not automatically raise RF; changing RF does not automatically change node count.

### Do Not Use the Wrong RF for a Single-Node Environment

If you take a `{'dc1': 3}` keyspace into an environment with only one node, three independent replicas cannot exist. CLs requiring multiple replica responses may fail or lack enough live replicas. Match the keyspace to your environment and verify real replication instead of copying deployment schemas without considering topology.

## 7. Consistency Level: Same CQL Statement, Different ACK Counts

With RF=3 in **one DC**, consider common write levels:

| CL | Illustrative Ack Condition | When One Replica Goes Down |
|---|---|---|
| `LOCAL_ONE` | At least one replica in local DC responds | Usually still succeeds if an eligible replica is up |
| `LOCAL_QUORUM` | Majority of replicas in local DC: **2/3** | Can still succeed with two live replicas |
| `ALL` | Requires all required replicas: **3/3** in this example | Cannot complete successfully if a required replica is unavailable |

These numbers apply only under **RF=3, single DC, properly placed replicas**. When RF or topology changes, required response counts change accordingly. For example, RF=2 has quorum 2; RF=1 has quorum 1.

In `cqlsh`, you can illustrate a session using:

```sql
CONSISTENCY LOCAL_QUORUM;

SELECT *
FROM shop_prod.events_by_customer_day
WHERE customer_id = ?
  AND bucket_day = ?
LIMIT 20;
```

`CONSISTENCY` in `cqlsh` is a client-tool command setting CL for subsequent statements; it is **not** a clause of the `SELECT` statement and does not set a cluster-wide CL. When testing directly in `cqlsh`, replace `?` with real literals; in applications, `?` is a placeholder for bind parameters.

For a partition with RF=3, combining **`LOCAL_QUORUM` reads and `LOCAL_QUORUM` writes** guarantees overlapping replica sets within the DC when normal assumptions hold. However, it still does not provide multi-partition ACID transactions, eliminate timestamp conflicts, or replace repair when a replica misses updates.

**A client call timing out does not prove the mutation was not written.** Moving from single-node to multi-node demands clear design for retries, idempotency, timeout policies, and network latency. In particular, avoid generating a new ID on every retry of a business event, which can create duplicate records.

## 8. From Single Datacenter to Multiple Datacenters

"Single-node vs. multi-node" is a different axis from "single-DC vs. multi-DC." A cluster can have three nodes in `dc1`, or two DCs with three nodes each.

Example keyspace for **two DCs**, each at RF=3:

```sql
CREATE KEYSPACE IF NOT EXISTS shop_multi_dc
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
}
AND durable_writes = true;
```

The table below summarizes the high-level effect:

| Setting | Consequence |
|---|---|
| `dc1: 3` | Three copies in DC1 when enough nodes exist |
| `dc2: 3` | Three copies in DC2 when enough nodes exist |
| `LOCAL_ONE` in DC1 | Acknowledged by one replica in DC1 per operation semantics |
| `LOCAL_QUORUM` in DC1 | Requires quorum in DC1, without necessarily waiting for DC2 quorum |
| `EACH_QUORUM` | Write CL requiring quorum in every configured DC; evaluate availability targets and cross-DC latency |

Do not blindly choose `ALL` across multiple DCs because latency and availability become tied to cross-region links. `LOCAL_*` is often worth considering so routine requests do not wait on a distant DC, though final choice depends on consistency, durability, fault-tolerance, and recovery requirements.

**The driver must know the application's local datacenter.** An app running in `dc1` should not arbitrarily declare `dc2` just because the first contact point happens to sit in DC2. Local DC governs routing policies and `LOCAL_*` CL semantics.

## 9. Spring Data Cassandra Configuration: Application Code Barely Changes

Spring Data Cassandra uses the Cassandra Java Driver to connect and send CQL. In Spring Boot 3.x, properties typically use the `spring.cassandra.*` prefix. On older Spring Boot versions, properties may live under `spring.data.cassandra.*`; check the exact running dependencies.

### 9.1. Single-Node Environment — Example `application-dev.yml`

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: shop_dev
```

The app connects to local Cassandra on the native CQL port. `local-datacenter: dc1` must match the DC reported by Cassandra. Do not infer DC merely from the profile name `dev`; even a single node has an actual DC name.

### 9.2. Three-Node Environment — Example `application-prod.yml`

```yaml
spring:
  cassandra:
    contact-points: 10.20.0.11,10.20.0.12,10.20.0.13
    port: 9042
    local-datacenter: dc1
    keyspace-name: shop_prod
```

The contact-point list gives the driver multiple choices for **initial connection and cluster discovery**. Once topology is learned, the driver connects and routes to appropriate nodes using load-balancing policies and token metadata. Contact points are **not** instructions to write once to each IP.

In practice, use stable DNS names, platform-appropriate discovery, and authentication/TLS settings. Server-advertised addresses must be reachable from the client's network; an internal-only container address can let the app discover nodes yet fail subsequent connections.

### 9.3. Same Mapping and Repository

The `events_by_customer_day` schema can be identical in dev and production. Minimal Java entity:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class CustomerDayEventKey implements Serializable {
    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "bucket_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Add constructor, getters/setters, equals/hashCode.
}
```

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_customer_day")
public class CustomerDayEvent {
    @PrimaryKey
    private CustomerDayEventKey key;

    @Column("event_type")
    private String eventType;

    // Add constructor, getters/setters.
}
```

Declaring `@Column("event_type")` makes the CQL column mapping explicit and independent of naming strategies. Key classes need `equals/hashCode` implemented; each `public` class goes in its corresponding Java file.

The repository can remain identical:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CustomerDayEventRepository
        extends CassandraRepository<CustomerDayEvent, CustomerDayEventKey> {
}
```

```java
repository.save(event); // Uses the exact same call in both dev and prod.
```

Differences lie in **keyspace, topology, RF, CL, security, timeouts, retries, and monitoring**, not in rewriting `repository.save()` into a loop writing to three nodes.

The same reasoning applies to `CassandraTemplate` or direct CQL. You do not create three `CassandraTemplate` instances to write three replicas in the same cluster; the coordinator and Cassandra handle replication per keyspace.

## 10. Controlling Consistency at the Driver/Statement Level

Listing three contact points **does not automatically set CL to `LOCAL_QUORUM`**. If a workload needs a specific consistency level, configure the driver or statement accordingly.

Example CQL statement with Java Driver 4.x:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "INSERT INTO shop_prod.events_by_customer_day " +
        "(customer_id, bucket_day, occurred_at, event_id, event_type) " +
        "VALUES (?, ?, ?, ?, ?)")
    .addPositionalValues(customerId, bucketDay, occurredAt, eventId, eventType)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

session.execute(statement);
```

`session` is a configured, lifecycle-managed `CqlSession`; input variables are provided by the application. The snippet illustrates **specifying CL on a single statement**, without opening a separate connection loop per replica. When using repositories or `CassandraTemplate`, understand the effective CL applied by the driver or use the corresponding configuration/request API.

CL choice must match RF. If code requiring `LOCAL_QUORUM` moves from `shop_prod` (RF=3) to `shop_dev` (RF=1), required ACKs drop from two to one; **same CL name, different physical replication level**. To test quorum failure paths, you need sufficient nodes and an appropriate RF.

## 11. Scaling from Single-Node to Multi-Node Is More Than Changing an IP List

Moving production to multiple nodes is an **infrastructure and storage model** change, not merely swapping `contact-points` in a config file.

High-level workflow:

1. **Design topology:** pick node counts per DC/rack, estimate load, disk capacity, and real failure domains.
2. **Establish networking and cluster identity:** each node gets its own `listen_address`, shared cluster name, sensible seeds, consistent DC/rack, and required network links.
3. **Join the cluster properly:** new nodes must bootstrap/stream data properly; do not treat starting a process on a new IP as already holding full replicas.
4. **Verify membership:** run `nodetool status` and confirm nodes are normal and topology matches expectations.
5. **Configure keyspace RF:** define replica counts per DC; if changing RF, run required sync/repair workflows per version and ops strategy.
6. **Verify the driver:** update contact points, local DC, routing, auth, and client reachability to advertised addresses.
7. **Load and fault testing:** run real queries, measure latency, and test node-loss/network-split cases at target CLs.

If real data already lives on one node and you want to scale in place, follow proper node-addition, bootstrap, and RF-change procedures. If building a fresh cluster, use a controlled data-migration process. **Never manually copy one node's data directory onto new nodes as "replicas"** expecting topology to sync itself.

Changing keyspace replication is a cluster-wide data configuration change. When increasing RF, new replicas may need historical data via repair/streaming; running `ALTER KEYSPACE` while skipping data sync can leave new replicas missing older data.

## 12. How to Inspect Nodes, DC, Rack, and Replication

Use Cassandra admin tools to inspect actual topology instead of reading only application config files.

### 12.1. Inspecting Nodes in the Cluster

On a machine authorized to run `nodetool`:

```bash
nodetool status
```

Output usually includes DC, status such as `UN` (*Up/Normal*), node address, tokens, rack, and related details. A node showing `UN` proves the cluster sees it as up/normal at that moment, **not that all replicas are synced and every query is healthy**.

You can also inspect cluster info:

```bash
nodetool describecluster
```

Across Cassandra versions, some output fields may differ; avoid writing automation brittlely tied to unstable tool text formatting.

### 12.2. Inspecting Node DC Info via CQL

```sql
SELECT cluster_name, data_center, rack
FROM system.local;
```

If the client is configured with `local-datacenter: dc1` while the node reports `datacenter1`, re-check topology and driver configuration. Do not solve it by randomly changing client DC in production without understanding replica placement strategy.

### 12.3. Inspecting Keyspace Replication

In `cqlsh`:

```sql
DESCRIBE KEYSPACE shop_prod;
```

Or query CQL metadata:

```sql
SELECT keyspace_name, replication
FROM system_schema.keyspaces
WHERE keyspace_name = 'shop_prod';
```

Compare **three things**: actual active nodes in the DC, declared keyspace RF, and application read/write CL. Checking only one of the three invites wrong conclusions about fault tolerance.

## 13. Common Configuration Errors and Symptoms

| Symptom | Causes to Check | How to Verify / Fix |
|---|---|---|
| Works locally, fails to connect in production | Unreachable contact point, port 9042 blocked, wrong TLS/auth | Check client connectivity, networking, security settings, and driver logs |
| Driver connects to one node then errors on queries | Advertised node address unreachable from client | Check `broadcast_rpc_address`/DNS and topology metadata |
| New node never appears in `nodetool status` | Wrong seeds, internode networking, cluster name, or DC/rack; bootstrap failure | Inspect startup logs, inter-node connectivity, and gossip config |
| `UnavailableException` when using `LOCAL_QUORUM` | Not enough healthy replicas for RF/CL | Cross-check keyspace RF, replica health, and datacenter |
| `WriteTimeout`/`ReadTimeout` | Slow replica or network, too-short timeout, overloaded resources | Inspect latency, CPU, disk, compaction, pending tasks, network |
| Losing one node makes data unreadable | RF=1 or CL requires more replicas than remain alive | Check RF/CL; design fault tolerance around business requirements |
| Node added yet load stays unbalanced | Token/partition distribution, bootstrap, or hot-key workload | Inspect tokens, ownership, partition sizes, per-node load |
| Three nodes visible yet data lacks three copies | Keyspace still at RF=1 or sync incomplete | Inspect `system_schema.keyspaces` and repair/streaming progress |

A particularly common mistake is **counting contact points as replicas**. For instance, putting three addresses in `application-prod.yml` while creating an RF=1 keyspace: the driver knows three nodes, yet **each partition still has only one replica per RF**. Likewise, a node can act as coordinator for a partition without holding a replica of that partition itself.

### Difference Between Single-Node Failure and Whole-DC Failure

With RF=3 in a three-node DC, losing one node usually still permits `LOCAL_QUORUM` requests to complete. If the entire DC goes down and replicas exist only in that DC, clients cannot read data from another DC that doesn't hold copies. Resilience against **node**, **rack**, and **datacenter** failures are distinct goals requiring corresponding topology and replication choices.

Even a multi-DC system can lose availability if an overly strict CL requires responses from a downed DC. Availability design must weigh **per-DC RF, CL, client placement, and failure-domain assumptions**.

## 14. Performance: Why More Nodes Don't Automatically Speed Up Every Query

Adding nodes increases concurrency and lowers per-machine load when data is well distributed. However, it does not guarantee lower latency for every individual query:

- **Network hops:** the coordinator may have to forward requests to other replicas and wait for responses.
- **Higher CL:** more ACKs strengthen guarantees yet can raise wait times compared to `LOCAL_ONE`.
- **Replication:** writing extra copies increases network, disk, and compaction work.
- **Repair and streaming:** background resources are needed to keep replicas converged and rebalance data.
- **Hot partitions:** if the partition key funnels most traffic into one partition, adding nodes does not split that partition into multiple keys.
- **Tombstones and wide partitions:** still make reads expensive regardless of cluster size.

For example, an event-tracking table using:

```sql
PRIMARY KEY ((customer_id, bucket_day), occurred_at, event_id)
```

If one customer generates millions of events per day, the `customer_id + bucket_day` partition can become huge or hot. Scaling from one to three nodes **does not change how partitions are keyed**. You must redesign buckets/sharding around query patterns, manage TTLs, and monitor key distributions.

For paging, the driver fetches pages using Cassandra paging state; choose reasonable page sizes and avoid loading an entire partition into application memory. Each page still traverses coordinators/replicas in the current topology, so watch load and latency rather than only checking whether a query works locally.

## 15. Controlled Experiments to Understand the Differences

A helpful lab uses the same `events_by_customer_day` table across two independent environments.

### Lab A — Single Node

1. Start a single-node Cassandra instance and verify `nodetool status` shows one `UN` node.
2. Create `shop_dev` with `NetworkTopologyStrategy`, `dc1: 1`.
3. Configure `spring.cassandra.contact-points` to that node and `local-datacenter: dc1`.
4. Write a few events via repository; read back by `customer_id + bucket_day`.
5. Stop the node. Observe the app has nowhere to send requests; restart it and verify data persisted on durable storage.

### Lab B — Three Nodes

1. Start three nodes, ensure matching cluster name and DC/rack info, and verify all three show `UN`.
2. Create `shop_prod` with `dc1: 3`; write/read the same event sample.
3. Configure an appropriate CL such as `LOCAL_QUORUM`, and measure latency and behavior.
4. **In the lab environment**, pause one node; verify `LOCAL_QUORUM` statements still succeed while two replicas remain alive.
5. Test CL `ALL` to observe the full-replica requirement when one node is unavailable.
6. Restore the node, and observe membership and appropriate sync/repair before declaring the cluster healthy again.

**Do not run node-shutdown experiments in production.** If the lab runs Cassandra in containers, allocate adequate CPU/RAM/disk and stable container networking; resource starvation creates artificial timeouts that can mislead learners into confusing overload with consistency behavior.

### Expected Observations

| Observation | Single-Node RF=1 | Three-Node RF=3 |
|---|---|---|
| `repository.save()` works when healthy | Yes | Yes |
| Can confirm `LOCAL_QUORUM` when one node is lost | No backup replica | Yes, if two eligible replicas remain |
| When stopping the only node | No node left to serve | Not applicable |
| When stopping one of three nodes | Not applicable | Reads/writes may continue depending on CL and health |
| Must consider repair/streaming across replicas | No other replica to repair the same partition | Yes |
| Need to monitor inter-node networking | Low | High |

## 16. Checklist Before Moving an Application to a Multi-Node Cluster

1. **Verified real nodes?** `nodetool status` reflects expected node counts, DCs, racks, and states.
2. **Cluster name and gossip right?** Nodes use valid internode addresses, reachable seeds, without confusing seeds and contact points.
3. **Keyspace RF right?** Replica counts in each DC fit node counts and fault-tolerance goals.
4. **CL aligned with RF and SLA?** Understand actual ACK counts, node/DC failure cases, and timeout possibilities.
5. **Can the driver route properly?** `local-datacenter`, contact points, broadcast addresses, and TLS/auth are valid.
6. **Schema supports query-driven design?** Partition keys distribute load, clustering supports queries, no reliance on `ALLOW FILTERING` for primary read paths.
7. **Retry and idempotency strategy in place?** Handle timeouts without creating duplicate business records.
8. **Scaling and recovery plan ready?** Bootstrap, RF changes, repair, backup/restore, and rolling maintenance verified for your version.
9. **Monitoring active?** p95/p99 latency, node health, pending tasks, streaming, compaction, tombstones, disk, network.
10. **Faults tested in lab?** At minimum, test losing one node under the active CL and observe real outcomes.

Remember: a **single node** validates CQL, entity mapping, repositories, and `CassandraTemplate` at low cost; a **multi-node cluster** adds replication and fault tolerance only when **topology, keyspace RF, consistency levels, driver configuration, and operational procedures** are properly established. Moving from local to production is not just swapping connection IPs, but re-verifying the data and performance guarantees the application relies on.
