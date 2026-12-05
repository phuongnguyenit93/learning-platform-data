# Creating a Keyspace with an Environment-Appropriate Replication Strategy

## Learning Objectives

After this lesson, you will be able to:

- Explain **keyspace**, **replication strategy**, **replication factor (RF)**, and how they relate to data centers, replicas, partitions, and consistency levels in Apache Cassandra.
- Choose sensible replication configurations for single-node local development, multi-node test environments, and single- or multi-data-center production clusters.
- Create, inspect, and alter a keyspace with CQL; recognize operational impacts when increasing RF or adding a data center.
- Connect a Spring Data Cassandra application to the right keyspace/data center, choose consistency levels according to business requirements, and verify fault tolerance.
- Spot configurations that appear valid yet cause availability loss, cross-region query drift, or high replication overhead.

This lesson belongs to **SPRING_DATA_CASSANDRA**: accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL queries. Once an application starts reading/writing data, **the keyspace is the first infrastructure decision** affecting how Cassandra places data replicas, availability, latency, and scalability. Query-driven table design, partition keys, and paging still need to be done right; a keyspace cannot fix an unsuitable table model on its own.

## 1. What Is a Keyspace?

In Cassandra, a **keyspace** is a namespace containing tables, user-defined types, and other schema objects. It also defines the data replication policy for tables belonging to that keyspace.

For example, an order-management application might use:

~~~text
Keyspace: order_service
├── orders_by_id
├── orders_by_customer_month
└── orders_by_store_day
~~~

When reading `order_service.orders_by_id`, Cassandra locates the partition based on the partition key, finds the nodes responsible for that token, and coordinates replicas according to the request's consistency level. The replication policy is dictated by the keyspace; how rows are grouped and ordered within a partition is dictated by the **table's primary key**.

Three commonly confused concepts:

| Concept | Question Answered | Example |
| --- | --- | --- |
| Table **Partition key** | Which key routes a partition's data? | `customer_id`, or `(customer_id, month_bucket)` |
| Keyspace **Replication strategy / RF** | To which nodes/data centers is a partition replicated, and how many copies? | `NetworkTopologyStrategy`, `dc1: 3` |
| Operation **Consistency level** | How many replicas must respond for the operation to succeed? | `LOCAL_ONE`, `LOCAL_QUORUM` |

> **Important:** Replicas in Cassandra are **physical copies of the same data** across multiple nodes. This differs from an application intentionally storing one order across multiple tables like `orders_by_id` and `orders_by_customer_month`. Replica replication does not automatically synchronize query-specific tables with one another.

### 1.1. What Happens When Writing a Partition?

Suppose a data center has three nodes and the keyspace uses RF = 3:

~~~mermaid
flowchart LR
    A[Spring Data Cassandra App] --> C[Cassandra Coordinator]
    C --> R1[Node A: replica]
    C --> R2[Node B: replica]
    C --> R3[Node C: replica]
~~~

Any node receiving the request can act as the coordinator; it does not have to be one of the partition's replicas. Cassandra identifies the replicas that need to receive the mutation. If the request sets `LOCAL_QUORUM`, in this RF = 3 example, the coordinator must receive successful responses from **at least two replicas in the local data center**. The third replica remains a replication target; the client receiving a success response does not mean every replica is already synchronized at that exact instant.

RF is the **target number of copies of each partition within the declared scope**, not the number of ways a partition is split, shard count, or the number of nodes a query must scan. A high RF does not automatically solve a hot partition or an oversized partition.

## 2. Two Replication Strategies to Know

### 2.1. `NetworkTopologyStrategy`: The Preferred Default Choice

`NetworkTopologyStrategy` lets you declare a **separate RF for each data center (DC)**. Cassandra distributes replicas with awareness of data center/rack topology, within the limits of the actual topology information provided by the cluster.

Example:

~~~sql
CREATE KEYSPACE IF NOT EXISTS order_service
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;
~~~

The statement above requests three replicas for every partition in `order_service` inside the DC named exactly `dc1`. This is appropriate when the DC has **at least three healthy nodes** and topology/racks are configured properly. With multiple DCs:

~~~sql
CREATE KEYSPACE IF NOT EXISTS order_service_prod
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
}
AND durable_writes = true;
~~~

Each partition now targets three replicas in `dc1` and three replicas in `dc2`: six copies total across the cluster, provided both DCs have enough nodes. `dc1` and `dc2` are **illustrative names only**; replace them with the real DC names reported by your cluster. Names could be `datacenter1`, `ap-southeast-1`, or another environment-specific value.

`NetworkTopologyStrategy` also works well during development with only one DC. That keeps syntax and configuration thinking consistent across local, staging, and production; you still must set RF based on the actual node count.

### 2.2. `SimpleStrategy`: Only for Limited Situations

`SimpleStrategy` assigns replicas without per-DC policies; it is unsuitable for multi-data-center clusters and should not be the usual production choice.

~~~sql
-- Example for recognizing syntax, not recommended for production.
CREATE KEYSPACE legacy_demo
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};
~~~

Even on a single-node local machine, you can use `NetworkTopologyStrategy` with RF = 1. Only consider `SimpleStrategy` for very limited exercises/test clusters when you understand its constraints; avoid carrying this sample configuration into production.

| Criterion | `NetworkTopologyStrategy` | `SimpleStrategy` |
| --- | --- | --- |
| Per-DC RF | Yes, specifies DC name and RF | No |
| DC/rack topology awareness | Yes, based on topology configuration | Not multi-DC aware |
| Single-node local | Works with RF = 1 | Usable, though unnecessary |
| Multi-DC production | Suitable, if properly designed and operated | Unsuitable |
| Adding a DC | Can add RF for the new DC; requires streaming data to new replicas | No mechanism to declare per-DC RF |

## 3. Choosing a Replication Factor by Environment

RF must align with the **actual number of nodes per DC**, fault-tolerance goals, traffic, and storage costs. You cannot write `RF = 3` and assume a single-node cluster now has three independent copies.

| Environment | Illustrative Topology | Initial Recommended Config | Meaning |
| --- | --- | --- | --- |
| Local learning | 1 node, DC `datacenter1` | `NetworkTopologyStrategy`, `datacenter1: 1` | Enough to run CQL and Spring Data; **no node fault tolerance** |
| CI/integration test | 1 isolated test node | RF = 1 | Fast, resource-light; not for proving HA |
| Production-like staging | 3 nodes in DC `dc1` | `dc1: 3` | Can test quorums, replicas, and single-node failure |
| Single-DC production | At least 3 eligible nodes in `dc1` | Commonly starts with `dc1: 3` | Common balance of availability, cost, and consistency |
| Two-DC production | Each DC has at least 3 eligible nodes | `dc1: 3`, `dc2: 3` | Data has replicas in both DCs; adds disk and network traffic |

These are **design examples**, not absolute rules. Actual RF also depends on racks, storage capacity, recovery objectives, cluster size, and SLAs. A DC needs enough suitable nodes/racks for the strategy to place replicas as desired. You cannot achieve rack-level fault dispersion simply by declaring RF if all nodes sit on the same physical failure domain.

### 3.1. Why Is RF = 3 Commonly Used?

With RF = 3 in a single DC, `LOCAL_QUORUM` requires:

\[
\left\lfloor\frac{RF}{2}\right\rfloor + 1
= \left\lfloor\frac{3}{2}\right\rfloor + 1 = 2
\]

That means quorum can still be met when one of the three replicas does not respond, **assuming all other factors remain healthy**. At the same time, each partition requires two extra copies compared to RF = 1, increasing storage, network, and write processing overhead. RF = 2 has `LOCAL_QUORUM = 2`, meaning both replicas must respond; it offers no single-replica fault tolerance at quorum level. This is one reason odd RFs like 3 are convenient for quorum design.

### 3.2. Do Not Overlook Storage Estimation

If a keyspace's compressed logical data takes roughly 500 GB, RF = 3 may require around **1.5 TB of replica data within the DC** before accounting for commit logs, compaction, snapshots, tombstones, indexes, data growth, and operational headroom. Two DCs each at RF = 3 store copies in both locations. Real figures must be measured from workload, schema, compression ratios, and operational policies; do not take RF multiplication as the final disk estimate.

Conversely, a low RF saves resources at the expense of availability and recoverability. Decide based on environment requirements, not merely remaining disk space.

## 4. Hands-On: Creating Keyspaces for Three Environments

### 4.1. Check the DC Before Writing CQL

On an authorized Cassandra node, inspect topology:

~~~bash
nodetool status
~~~

The output contains `Datacenter: ...` groups, node lists, `UN` (Up/Normal) status, and rack info. Use the **exact DC name** shown here in your keyspace definition and in the application's `spring.cassandra.local-datacenter`.

If `nodetool status` reports `Datacenter: datacenter1`, use `datacenter1` in CQL. Do not switch it to `dc1` just because an illustrative guide wrote `dc1`. If any node is Down, Joining, or data is unstable, check cluster health before modifying production topology/schema.

### 4.2. Single-Node Local

Assuming the local node is configured in DC `datacenter1`:

~~~sql
CREATE KEYSPACE IF NOT EXISTS order_service_dev
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'datacenter1': 1
}
AND durable_writes = true;

USE order_service_dev;

CREATE TABLE IF NOT EXISTS orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text,
    created_at timestamp
);
~~~

The `IF NOT EXISTS` clause prevents re-running creation statements from failing if the keyspace/table already exists. It **does not check whether the existing configuration matches what you wanted**. In real deployments, migrations or verification checks must compare current schema against expected schema.

In `cqlsh`, you can test:

~~~sql
INSERT INTO orders_by_id (order_id, customer_id, status, created_at)
VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    'NEW',
    '2026-01-15T09:00:00Z'
);

SELECT * FROM orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
~~~

The query uses the exact partition key `order_id`. If you want to query order history by customer, design a separate query-specific table with an appropriate partition key; increasing RF does not make `WHERE customer_id = ...` on this table an optimal query.

### 4.3. Three-Node Staging, Single DC

With three nodes in `dc1`:

~~~sql
CREATE KEYSPACE IF NOT EXISTS order_service_staging
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;
~~~

Staging should simulate the production characteristics the team needs to verify, especially RF, consistency, node failures, timeouts, and recovery. If staging actually has only one node, RF = 3 is no substitute for spinning up more nodes; use RF = 1 and document explicitly that this environment cannot test fault tolerance.

### 4.4. Two-DC Production

With two independent DCs, each having at least three qualifying nodes:

~~~sql
CREATE KEYSPACE IF NOT EXISTS order_service_prod
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
}
AND durable_writes = true;
~~~

This strategy instructs Cassandra to store data replicas in both DCs. You must also consider cross-DC traffic policies, recovery time, desired cross-region synchronization, and client request routing. **Having RF in DC2 does not mean every read in DC2 immediately sees writes just completed in DC1 when the client only requested `LOCAL_QUORUM` in DC1.**

### 4.5. How Should `durable_writes` Be Set?

`durable_writes = true` is the standard choice for business data: Cassandra uses its commit log for durable write paths according to its design. Setting `false` weakens recovery when a node crashes and is not a default performance tuning lever for critical services.

This parameter does **not** turn multiple CQL statements into a multi-table ACID transaction. Nor does it replace choosing consistency levels or building backups/recovery.

## 5. Coordinating RF with Consistency Level

**Replication factor** dictates the target number of replicas. **Consistency level (CL)** dictates how many responses are required per operation. The two settings complement each other, though they are not synonymous.

With `NetworkTopologyStrategy`, common levels include:

| Consistency Level | Response Condition in Normal Scenarios | Trade-offs |
| --- | --- | --- |
| `LOCAL_ONE` | One replica in the local DC | Lower latency and availability requirements; may read a stale replica |
| `LOCAL_QUORUM` | Majority of the keyspace's replicas in the local DC | Stronger guarantees for same-DC read/write paths, requiring more responses in return |
| `QUORUM` | Majority of replicas across all DCs participating in replication | May introduce cross-DC dependencies; must be computed against actual topology |
| `EACH_QUORUM` | For writes, quorum reached in **each DC** in the replication config | High cross-DC cost, reduces write availability if any DC is unresponsive |

`EACH_QUORUM` is primarily meaningful on the write path, not treated as a typical read level. Other CLs such as `ONE`, `TWO`, `THREE`, `ALL`, `SERIAL`, and `LOCAL_SERIAL` serve specific purposes; for lightweight transactions (LWT), serial consistency is configured separately from the operation's regular CL.

Example within an RF = 3 DC:

| Read CL | Write CL | Minimum Responses | What to Remember |
| --- | --- | --- | --- |
| `LOCAL_ONE` | `LOCAL_ONE` | 1 read, 1 write | Higher availability, but reads may hit stale replicas |
| `LOCAL_QUORUM` | `LOCAL_QUORUM` | 2 reads, 2 writes | The two response sets must overlap among three replicas, under appropriate assumptions |
| `LOCAL_QUORUM` | `LOCAL_ONE` | 2 reads, 1 write | Total does not exceed RF; no overlap guarantee from quorum math |
| `LOCAL_QUORUM` | `ALL` | 2 reads, 3 writes | Writes require all replicas, sensitive to any single-replica failure |

For a partition within one DC, the familiar rule is **R + W > RF** so that the set of replicas acknowledging writes overlaps with the set responding to reads. However, this is not an absolute "always reads the latest value" guarantee in every case: concurrent writes, mutation timestamps, errors/timeouts, topology changes, and replica repair/sync mechanisms also play a role. If the application requires compare-and-set updates against current values, study LWT (`IF ...`), business constraints, and retry idempotency.

### 5.1. Multi-DC: Where Do Reads/Writes Go?

Suppose the keyspace uses `dc1: 3`, `dc2: 3`:

1. A client in `dc1` writes with `LOCAL_QUORUM`: requires two replica acknowledgments **in dc1** to report success.
2. Replicas in `dc2` are still asynchronously replicated by Cassandra's cluster mechanism, but are outside the `dc1` client's local quorum requirement.
3. A client in `dc2` reads immediately afterward using `LOCAL_QUORUM`: do not assume it always observes the latest mutation from `dc1` at the exact moment the `dc1` write completed.
4. If the product requires strict cross-DC read-after-write guarantees, clearly define the consistency contract and design request routing and read/write paths accordingly, measure network latency, and test DC-disconnection cases.

RF does not solve "syncing two tables" or "cross-DC read-after-write" merely by bumping RF from 2 to 3. Specify the exact product requirements: which data tolerates lag, how much lag is acceptable, and whether availability or consistency takes priority when a DC goes down.

## 6. Verifying the Keyspace After Creation

### 6.1. Inspecting Replication Settings in the Schema

Run in `cqlsh`:

~~~sql
SELECT keyspace_name, replication, durable_writes
FROM system_schema.keyspaces
WHERE keyspace_name = 'order_service_prod';
~~~

Expected content shows `NetworkTopologyStrategy`, pairs `dc1: 3`, `dc2: 3`, and `durable_writes = true`. Map formatting/element ordering can vary across clients and Cassandra versions.

In `cqlsh`, you can also use the helper command:

~~~text
DESCRIBE KEYSPACE order_service_prod;
~~~

`DESCRIBE` is a `cqlsh` command, not a standard CQL query an application sends through the driver.

### 6.2. Checking Cluster Status and Testing Read/Write Paths

~~~bash
nodetool status
~~~

Verify the count of `UN` nodes per **individual DC**, racks, and topology against RF. `status = UN` is a necessary signal but **insufficient** to conclude all replicas are fully synchronized after increasing RF or adding a DC. Also inspect operational status, rebuild/repair progress, driver errors, and metrics relevant to your Cassandra version.

In `cqlsh`, try changing the **session** CL to test access paths:

~~~text
CONSISTENCY LOCAL_QUORUM;
~~~

Then execute partition-key queries on a test table and observe errors and latency. Do not infer that a single successful query proves fault tolerance: run controlled replica-failure scenarios, gather p95/p99 metrics, and verify recovery in an appropriate staging environment.

### 6.3. Checklist Before Letting Applications Use the Keyspace

- The DC name in the keyspace matches the exact DC name reported by the cluster.
- Each DC has enough healthy nodes for the planned RF; rack/failure-domain distribution meets deployment targets.
- Actual keyspace schema matches expected migrations, even when `IF NOT EXISTS` skipped creation.
- The driver's `local-datacenter` is configured to the DC the application prioritizes accessing.
- Read/write CLs are selected based on product requirements and tested under failure conditions.
- Storage capacity, bandwidth, observability, backups, and recovery procedures match the replica count.

## 7. Connecting Spring Data Cassandra to the Keyspace

Example Spring Boot application using Spring Data Cassandra, running close to nodes in `dc1`:

~~~yaml
spring:
  cassandra:
    contact-points:
      - cassandra-1.internal
      - cassandra-2.internal
      - cassandra-3.internal
    port: 9042
    local-datacenter: dc1
    keyspace-name: order_service_prod
    request:
      consistency: LOCAL_QUORUM
~~~

Property names follow modern Spring Boot conventions; when deploying, cross-check the exact Spring Boot/DataStax Java Driver versions in use, as driver configuration and defaults can differ. `contact-points` are initial cluster discovery entry points, not an exhaustive list of every replica, and **do not replace** keyspace replication configuration.

Explanation:

- `keyspace-name` is the keyspace used when querying unqualified table names. The keyspace should be provisioned and verified **before** the service starts serving requests.
- `local-datacenter` controls the driver's DC preference policy and `LOCAL_*` consistency levels. It must match the cluster's DC name, not be guessed from the application's cloud region name.
- `request.consistency` sets the default consistency level for driver operations unless overridden by statement-level configuration.
- The number of contact points does not determine RF. Having three contact points in the same DC with a keyspace at RF = 1 still gives each partition only one replica per the RF = 1 policy.

A repository can access a table in the configured keyspace:

~~~java
@Table("orders_by_id")
public class OrderById {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("status")
    private String status;

    // Constructors, getters, and setters...
}

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
~~~

Repositories support CRUD and entity mapping, though choosing **keyspace/RF/CL** is not governed by the `@Table` annotation. `CassandraTemplate` and CQL queries must also follow the same partitioning paths and cluster/driver consistency levels. With query-specific tables, the application remains responsible for updating data duplicated at the table level.

In production, use controlled migration/schema-provisioning mechanisms instead of letting every application instance auto-create or alter keyspaces at startup. If multiple applications connect to the same keyspace, clearly define schema ownership, who is authorized to change RF, and how changes roll out.

## 8. Changing RF or Adding a Data Center: Schema Changes Alone Are Not Enough

This is one of the most error-prone operational areas. Suppose a keyspace initially has only `dc1: 3`, and infrastructure later adds DC `dc2`:

~~~sql
ALTER KEYSPACE order_service_prod
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
};
~~~

The `ALTER KEYSPACE` statement updates the **declared replication policy**, but does not mean all historical data has immediately streamed to the new replicas. Increasing RF within a DC can also create new replicas requiring data synchronization.

### 8.1. Conceptual Safe Change Workflow

1. **Check pre-change prerequisites:** topology, node/rack counts, capacity, current load, schema state, backups, permissions, and fault-tolerance goals.
2. **Plan the new RF:** state clearly which DC increases RF or is added, application CLs, traffic routing paths, and success metrics.
3. **Apply schema changes under control:** run `ALTER KEYSPACE` through an approved operational workflow, avoiding overlapping automation runs.
4. **Stream historical data to new replicas:** run the rebuild/repair/streaming procedure appropriate to your Cassandra version, change type, and topology. Adding a new DC usually requires planning `nodetool rebuild`; increasing RF may require repair/synchronization per the deployed version's operations guide.
5. **Wait for synchronization to finish and verify:** inspect schema, nodes, data streams, errors, test data completeness, repair metrics, and latency.
6. **Update clients intentionally:** adjust local DC, CL, or traffic routing if required by architecture; test reads/writes in each DC before shifting primary traffic.

No single `nodetool` command fits every scaling scenario and every Cassandra version. Production operations must follow version-specific cluster runbooks to avoid saturating network links, compaction, and read/write paths. After reducing RF or decommissioning a DC, dedicated procedures are also required to assess data impact, resources, and recoverability.

### 8.2. Why You Shouldn't Use `CREATE KEYSPACE IF NOT EXISTS` to "Upgrade"

Suppose the keyspace currently has `dc1: 1`, and you re-run:

~~~sql
CREATE KEYSPACE IF NOT EXISTS order_service_prod
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};
~~~

The command can succeed without modifying the existing keyspace. Therefore, you must **inspect the current schema** and use `ALTER KEYSPACE` when you actually need to update an existing configuration. Similarly, changing RF in Spring Boot's `application.yml` has no effect if the application is not applying schema changes in Cassandra.

## 9. Common Errors and How to Diagnose Them

| Symptom | Causes to Check | How to Address |
| --- | --- | --- |
| `UnavailableException` writing with `LOCAL_QUORUM` | Too few replicas in local DC, unexpected RF/topology, or downed nodes | Inspect `nodetool status`, keyspace schema, and logs; restore replicas before deciding to lower CL |
| Configured `dc1: 3` on a single-node cluster | RF exceeds available nodes capable of holding independent replicas | Match RF to environment or provision enough nodes; do not mistake declared RF for achieved HA |
| `InvalidQueryException` or driver fails to target right DC | Wrong keyspace/DC name, uncreated schema, mismatched local DC config, or missing permissions | Compare `system_schema.keyspaces`, `nodetool status`, driver config, and auth logs |
| Reads in DC2 miss latest writes from DC1 | Local CL in two DCs does not automatically guarantee cross-DC read-after-write | Define consistency needs, request routing, and appropriate read/write strategies |
| Historical data incomplete on new replicas after RF bump | Required streaming/rebuild/repair has not completed | Follow proper runbook and verify data before shifting traffic |
| Slow writes/reads after increasing RF | Bandwidth, disk I/O, compaction, unstable replicas, or CL too high for infrastructure | Monitor p95/p99, timeouts, queues, node load, and capacity; tune based on measurements |
| Order appears out of sync between two tables | Application-level read models not updated in sync | Inspect table-sync mechanisms, retries, revisions, and reconciliation; increasing RF will not fix this |

> **Do not immediately lower consistency levels when hitting quorum errors just to make requests succeed.** Lowering CL can be a deliberate degradation policy, but only when the business understands whether stale reads or altered write durability are acceptable. Prioritize diagnosing nodes, network, topology, and RF first.

## 10. What to Monitor After Putting a Keyspace into Production?

A configuration that was right at creation time can become unsuitable as data and load grow. Metric groups to monitor:

| Group | What to Observe | Why |
| --- | --- | --- |
| Cluster health | Node up/down, rack/DC, schema, and streaming/repair operations | Determine whether enough replicas exist and the cluster is stable |
| Read/write latency | p50, p95, p99 by CL and DC | Evaluate the overhead of RF, CL, and network paths |
| Errors | Read/write timeouts, unavailable, retries, driver errors | Detect service degradation or misconfiguration |
| Capacity | Data on disk, compaction, snapshots, growth | Forecast RF-multiplied storage costs and avoid running out of disk |
| Partitioning | Partition size, hot partitions, tombstones | Catch table design problems that RF cannot fix |
| Multi-DC | Cross-DC bandwidth, replica lag, and failover drills | Validate recovery expectations and cross-region read/write behavior |

Checking `nodetool status` only at deployment time is insufficient. Verify the system under real production traffic, after schema changes, and during failure drills.

## 11. Practice Scenario: From Local to Production

An order-application team runs a single-node local Cassandra with DC `datacenter1`. Preparing for production, infrastructure provides six nodes across two DCs, three nodes per DC. The order-detail API must not return stale data after updates within the same region under healthy operation; the reporting screen can tolerate some lag.

**Step 1 — Choose the local keyspace:**

~~~sql
CREATE KEYSPACE IF NOT EXISTS order_service_dev
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'datacenter1': 1
}
AND durable_writes = true;
~~~

**Step 2 — Choose the production keyspace:**

~~~sql
CREATE KEYSPACE IF NOT EXISTS order_service_prod
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
}
AND durable_writes = true;
~~~

**Step 3 — Choose the access path:** Applications running in `dc1` prioritize `dc1` coordinators/replicas and can begin testing with `LOCAL_QUORUM` for critical read/write paths. A reporting application tolerant of stale data may consider a lower CL if SLAs allow it; the choice requires testing and a clear failure policy.

**Step 4 — Verify:** Compare schemas, confirm three healthy nodes per DC, run workloads at the planned CL, and simulate a single-replica failure in staging. If applications fail over between the two DCs, explicitly test observed consistency after cross-DC writes rather than assuming identical behavior to same-DC tests.

**Step 5 — Respect data boundaries:** With `orders_by_id` and `orders_by_customer_month`, maintain read models keyed by the partition keys each screen requires. An RF=3 keyspace protects replicas of **each table**, while keeping both tables updated when order status changes remains the responsibility of the application or a dedicated synchronization flow.

### Self-Check Questions

1. A local machine has one node in `datacenter1`. Why is declaring `NetworkTopologyStrategy` with `dc1: 3` wrong even if the CQL looks syntactically valid?
2. With RF = 3 in a single DC, how many replicas must respond for `LOCAL_QUORUM`? What about RF = 2?
3. Why is running `ALTER KEYSPACE` alone insufficient to ensure historical data appears on all new replicas after adding `dc2: 3`?
4. Does `IF NOT EXISTS` verify whether an existing keyspace has the same RF as the new `CREATE KEYSPACE` statement?
5. Do two APIs both reading with `LOCAL_QUORUM` in two different DCs automatically get cross-DC read-after-write guarantees?
6. Why can't a Spring Data Cassandra repository fix a query using the wrong partition key merely by increasing RF?

### Suggested Answers

1. RF exceeds the number of independent nodes and the DC name does not match actual topology; the configuration cannot create three independent replicas.
2. RF = 3 requires two responses; RF = 2 also requires two responses, so losing a single replica fails quorum.
3. A schema change does not automatically stream all historical data; an appropriate rebuild/repair/streaming workflow followed by verification is required.
4. No. `IF NOT EXISTS` skips creation if it already exists; inspect the schema and use `ALTER KEYSPACE` to change it.
5. No. A local quorum in one DC does not guarantee the local quorum in the other DC has observed the recent mutation yet.
6. RF controls partition replica placement; query efficiency depends on table and key design, not replica count.

## Conclusion

Creating a keyspace is the step that bridges application data requirements with Cassandra's physical topology. With **Spring Data Cassandra**, prefer `NetworkTopologyStrategy`, declare RF using **actual DC names** and real node counts, align consistency levels with SLAs, and verify schema and fault tolerance before putting repositories, `CassandraTemplate`, and CQL into service. Altering RF or adding a DC is **both a schema operation and a data-operations task**. Query-driven table design, bounded partitions, paging, and synchronization across multiple tables must still be handled at their respective layers.
