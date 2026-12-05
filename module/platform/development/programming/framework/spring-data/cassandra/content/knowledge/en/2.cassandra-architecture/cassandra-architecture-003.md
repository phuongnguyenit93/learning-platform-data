# Coordinator and the Read/Write Request Path in Cassandra

## 1. Where Does the Coordinator Fit in Cassandra's Architecture?

In Apache Cassandra, nodes in a cluster are peers: an application can send a CQL request to any node capable of serving connections. **The node that receives a request and coordinates its execution is called the coordinator.** This is a *per-request* role, not a fixed server or a cluster-wide leader node.

When building an application with **Spring Data Cassandra**, a call from a repository, `CassandraTemplate`, or directly through the Java Driver ultimately travels along this distributed execution path. Understanding the coordinator explains why a seemingly simple CRUD operation can still involve multiple nodes, network hops, consistency levels, and timeouts.

Within the **Cassandra Architecture** chapter, it is important to distinguish four concepts:

| Concept | Role | Key Takeaway |
| --- | --- | --- |
| **Client/driver** | Sends CQL, manages connections, and can select nodes using the partition key | A *token-aware* driver usually tries to send requests to an appropriate replica to reduce network hops. |
| **Coordinator** | Receives requests, identifies relevant replicas, dispatches tasks, and collects responses | The coordinator may also be a replica, though it does not have to be. |
| **Replica** | A node storing a copy of a partition's data and performing local reads/writes | The number of replicas is determined by the replication strategy and replication factor (RF). |
| **Partition key/token** | Determines which replica set owns the partition | Do not confuse the partition key with clustering columns, which sort data *within the same partition*. |

A coordinator does not hold the entire table's data on its own. It uses topology and token ring metadata to identify which replicas are responsible for the corresponding partition. With `NetworkTopologyStrategy`, the replica set also depends on how data is distributed across datacenters (DCs).

```mermaid
flowchart LR
    A["Spring Data Cassandra Application"] --> B["Java Driver"]
    B --> C["Node selected as coordinator"]
    C -->|"Look up partition key and replica placement"| M["Token and topology metadata"]
    C -->|"Send request"| R1["Replica 1"]
    C -->|"Send request"| R2["Replica 2"]
    C -->|"Send request"| R3["Replica 3"]
    R1 -->|"Response"| C
    R2 -->|"Response"| C
    R3 -->|"Response"| C
    C -->|"Result or error"| B
```

The diagram illustrates a partition with **RF = 3**. Not every request waits for all three responses: the required count depends on the **consistency level (CL)** and operation type.

## 2. From Partition Key to Replica Set

Suppose a system stores orders by customer. The data typically read is "the 20 most recent orders for customer X," so the table is designed around that query:

```sql
-- Example with one DC named dc1, with enough nodes to configure RF = 3.
-- Replace dc1 with the actual DC name of your cluster.
CREATE KEYSPACE IF NOT EXISTS shop
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE TABLE IF NOT EXISTS shop.orders_by_customer (
  customer_id uuid,
  created_at timestamp,
  order_id uuid,
  total decimal,
  status text,
  PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

In this table:

- `customer_id` is the **partition key**. Cassandra hashes its value into a token to determine the partition's replica set.
- `created_at` and `order_id` are **clustering columns**. They define row ordering and uniqueness within the partition; `created_at DESC` enables reading newest orders first.
- Every row with the same `customer_id` belongs to the same logical partition; this benefits customer-scoped queries but also creates the risk of an **oversized partition** if a single customer accumulates an extremely high order volume.

A query tailored to this table is:

```sql
SELECT customer_id, created_at, order_id, total, status
FROM shop.orders_by_customer
WHERE customer_id = ?
LIMIT 20;
```

The primary path of the request begins when the driver determines or includes the routing key from `customer_id`. The coordinator uses token information and the replication strategy to locate replicas. **Token-aware routing is a driver optimization** and does not alter correctness: if a request arrives at a node that is not a replica, that node can still act as coordinator and forward the operation to the appropriate replicas.

> **Design rule:** Cassandra organizes data to answer known queries. If a query does not supply the partition key, the coordinator generally cannot route directly to a single partition. `ALLOW FILTERING` is not a general-purpose fix for lacking a query-driven data model.

## 3. The Write Path

Consider writing an order:

```sql
INSERT INTO shop.orders_by_customer
  (customer_id, created_at, order_id, total, status)
VALUES (?, ?, ?, ?, ?);
```

For a standard CQL write, the path is summarized as follows:

1. **The client sends the command to a coordinator.** The Java Driver picks a node per its load-balancing policy; if it recognizes the routing key, it can prioritize a nearby, suitable replica.
2. **The coordinator identifies the partition and replica set.** It derives the partition key from the write values, computes the token, and finds the responsible replicas in the current topology.
3. **The coordinator forwards the mutation to replicas.** With RF = 3, Cassandra aims to deliver the data to all three replicas, even though the consistency level may only require waiting for a subset of them.
4. **Each replica performs a local write.** On the normal write path, a replica appends the mutation to the **commit log** for crash recovery and updates the **memtable** in memory. The replica sends an acknowledgement once it completes its write requirement; it does not wait for the memtable to flush to an SSTable.
5. **The coordinator counts responses against the write CL.** Once enough replicas acknowledge, it returns success to the client. If the requirement is not met before the deadline, the client may receive a write timeout or unavailable error.
6. **Background work continues.** Memtables later flush to SSTables; compaction merges SSTables. When a replica is temporarily unavailable, *hinted handoff* may help replay missed mutations per configuration policy, but it does not replace consistency levels or repair.

```mermaid
sequenceDiagram
    participant A as Application/Driver
    participant C as Coordinator
    participant R1 as Replica A
    participant R2 as Replica B
    participant R3 as Replica C
    A->>C: INSERT (partition key, write CL)
    C->>R1: Mutation
    C->>R2: Mutation
    C->>R3: Mutation
    R1-->>C: ACK (commit log + memtable)
    R2-->>C: ACK (commit log + memtable)
    Note over C: Example CL=QUORUM, RF=3: 2 ACKs reached
    C-->>A: Success
    R3-->>C: ACK may arrive later
```

**Common misconception:** "Write succeeded at `QUORUM`" means the number of acknowledgements required by CL was met; it does not mean every replica updated simultaneously or that Cassandra executed a multi-partition transaction. Moreover, a write timeout **does not prove the write failed completely**: some replicas may have already applied the mutation before the client received the error.

### When a Replica Does Not Respond

Suppose RF = 3, replicas A and B respond, and C does not respond:

| Write CL | Outcome for This Scenario | Explanation |
| --- | --- | --- |
| `ONE` | Can succeed | Only one valid response is needed. |
| `QUORUM` | Can succeed | With RF = 3, quorum equals `floor(3/2) + 1 = 2`. |
| `ALL` | Fails requirement | Requires all three replicas to respond. |

If the coordinator sees too few live replicas to satisfy CL, the request can be rejected immediately with an **unavailable** error. If enough replicas were initially available but insufficient responses arrived in time, a **write timeout** may occur. Applications should distinguish these two cases during incident monitoring.

## 4. The Read Path

The read path is more complex than the write path because replicas may temporarily hold different versions of data.

1. **The client sends `SELECT` and a read CL.** The coordinator locates the partition from `customer_id`, then selects appropriate replicas, prioritizing locality and connection health.
2. **The coordinator requests data from replicas.** To avoid transferring multiple full data payloads, Cassandra can request a **full data response** from one replica and a **digest** (a summary hash used to check data agreement) from the others. Exact optimization details depend on version, consistency level, and cluster state.
3. **Replicas perform local reads.** Data may live in memtables, SSTables, or caches; when needed, a replica reconciles versions and tombstones according to Cassandra rules to construct the result.
4. **The coordinator checks CL and agreement.** If enough valid responses arrive and digests match, the coordinator returns the result. If digests mismatch, the coordinator must fetch additional data as needed to reconcile versions under Cassandra rules before completing; depending on configuration and version, **read repair** may be triggered.
5. **The client receives data or an error.** When CL cannot be met or a timeout occurs, the client receives an error instead of assuming one replica's data is trustworthy enough for the chosen consistency level.

```mermaid
sequenceDiagram
    participant A as Application/Driver
    participant C as Coordinator
    participant R1 as Replica A
    participant R2 as Replica B
    A->>C: SELECT ... WHERE customer_id = ? (CL=QUORUM)
    C->>R1: Request data
    C->>R2: Request digest
    R1-->>C: Data rows
    R2-->>C: Digest
    alt Digests match
        C-->>A: Read result
    else Digests differ
        C->>R2: Request data for reconciliation
        R2-->>C: Relevant data
        Note over C: Reconcile versions and handle repair if applicable
        C-->>A: Reconciled result
    end
```

The diagram depicts the common case **RF = 3, read CL = QUORUM**, where two responses suffice for quorum. It is an explanatory model, not a guarantee that Cassandra always sends those exact two request types in this sequence. Cassandra also has optimizations such as speculative retry and protections against reads truncated by tombstones or row limits.

### Why Can `ONE` Read Stale Data?

Suppose an earlier write succeeded at `ONE` on replica A while B had not yet updated. A subsequent read at `ONE` may be served by the coordinator from B and see the old version. When reads must observe acknowledged writes across overlapping replica sets, the system can use appropriate quorum read/write configurations, at the cost of higher latency and stricter availability requirements.

**Reading at quorum does not equal a global snapshot.** Cassandra resolves regular write conflicts via timestamps and reconciliation rules; concurrent writes, clock skew, tombstones, and multi-partition patterns still require careful design. For conditional operations like `IF NOT EXISTS` or compare-and-set, Cassandra uses **lightweight transactions (LWT)** with a consensus protocol and distinct consistency settings; that is a different execution path from the standard writes described here.

## 5. What Do Replication Factor and Consistency Level Govern?

**RF** specifies how many copies of a partition exist under the replication configuration. **CL** specifies how many matching replica responses a read or write needs before the coordinator may complete it. For a DC with RF = 3:

| CL | Minimum Responses in Example DC | Operational Characteristics |
| --- | ---: | --- |
| `ONE` | 1 | Usually better latency and availability, but prone to reading stale data when replicas lag. |
| `TWO` | 2 | Requires two replicas; applicable when RF is large enough. |
| `QUORUM` | 2 | More than half of the RF in the evaluated scope; commonly used to balance consistency and availability. |
| `LOCAL_ONE` | 1 in local DC | Targets only one replica in the local DC. |
| `LOCAL_QUORUM` | 2 in local DC | More than half of the **local DC**'s RF; suitable when an application operates within one DC of a multi-DC cluster. |
| `ALL` | 3 | Requires responses from all replicas; very sensitive to slow nodes or outages. |

In a multi-DC cluster, `QUORUM` is calculated over the total RF across the relevant DCs, whereas `LOCAL_QUORUM` is calculated over the local DC's RF. `EACH_QUORUM` has specific semantics for multi-DC writes and should not be conflated with `LOCAL_QUORUM`.

For the same RF replica set, the commonly cited condition is:

\[
R + W > RF
\]

Where `R` is the number of replicas acknowledging a read and `W` is the number acknowledging a write. With RF = 3, quorum read and quorum write give `R = W = 2`, so the two quorum sets **must overlap by at least one replica**. This is the basis for designing read-your-acknowledged-writes behavior, though it does not automatically make Cassandra linearizable for all operations. In particular, the formula only applies when considering **the same replica/DC scope**, and concurrent writes, timestamps, or network partitions must still be analyzed separately.

Practical examples:

- **Low-criticality catalog data tolerant of sync lag:** consider `LOCAL_ONE` for reads if SLA and business rules permit.
- **Order display page right after an update:** consider `LOCAL_QUORUM` reads and writes within a DC with an appropriate local RF; also evaluate retries and observability under concurrent writes.
- **Operations requiring uniqueness or conditional checks:** use LWT or redesign the data model as needed—do not expect `ALL` to provide cross-partition transactions.

## 6. Role of Spring Data Cassandra and the Java Driver

Spring Data Cassandra provides entity mapping, repositories, and `CassandraTemplate`; the Java Driver handles connecting and sending CQL to the cluster. **The coordinator is still a Cassandra node**, not a Java class inside the application.

The application-level path can be pictured as:

```text
Service / REST Controller
    -> Spring Data repository or CassandraTemplate
    -> CqlSession / Java Driver (routing, load balancing, paging, retry policy)
    -> Cassandra coordinator
    -> Partition replicas
```

The example below uses a Spring-configured `CqlSession` directly to illustrate setting **read consistency** on a statement. The same principle applies when selecting an execution profile or configuring statements executed by Spring Data:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public final class OrderQueryService {
    private final CqlSession session;

    public OrderQueryService(CqlSession session) {
        this.session = session;
    }

    public ResultSet latestOrders(UUID customerId) {
        SimpleStatement statement = SimpleStatement.newInstance(
                "SELECT customer_id, created_at, order_id, total, status "
                        + "FROM shop.orders_by_customer "
                        + "WHERE customer_id = ? LIMIT 20",
                customerId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setPageSize(20);

        return session.execute(statement);
    }
}
```

In this example, note:

1. `WHERE customer_id = ?` gives the driver and coordinator the basis to route by partition. If using a prepared statement, the driver can also leverage partition key metadata to pick coordinators more efficiently.
2. `LOCAL_QUORUM` controls the **number of responses** required from the local DC; it does not change the replication factor or where data is stored.
3. `setPageSize(20)` configures the driver's **fetch page size**. In this query, `LIMIT 20` also caps the total rows returned; for longer result sets, use the driver's paging state to fetch subsequent pages rather than simulating relational `OFFSET` pagination.
4. An entity with proper partition key and clustering columns still matters even when using a repository: mapping is only sound when it matches the primary key and real queries. Repositories cannot eliminate the cost of scanning multiple partitions.

In real applications, repeated reads/writes should generally use prepared statements or repositories/templates rather than building new statements on every call. Consistency levels should be chosen per business semantics and applied consistently via driver/execution-profile configuration or per-statement overrides when needed.

## 7. Timeouts, Retries, and Commonly Misunderstood Errors

Because the coordinator aggregates responses, errors seen by the client can originate from inter-node networking, slow replicas, overly heavy requests, or insufficient available replicas. Always examine errors alongside the CL and specific query.

| Symptom | What Might Be Happening? | Mitigation Direction |
| --- | --- | --- |
| `Unavailable` | Not enough replicas are considered available to reach CL. | Inspect nodes, topology, DC, and CL; do not blindly lower CL if business rules require the current consistency level. |
| `WriteTimeout` | Coordinator did not receive enough ACKs before the deadline, though part of the mutation may have been written. | Check metrics/traces; only retry safely when the operation is idempotent and the retry policy is appropriate. |
| `ReadTimeout` | Missing data/digests or insufficient qualifying responses within the timeout. | Inspect slow replicas, tombstones, large partitions, load, and CL; optimize table design for queries. |
| Reading stale values | Serving replica has not seen the latest write or concurrent writes occurred. | Verify read/write CL, ACK timing, timestamps, and DC scope; review business consistency requirements. |
| High latency despite few rows | Coordinator is handling a scatter-gather query, many tombstones, or an overly wide partition. | Capture traces/metrics, measure partition size, and query by partition key; fix schema before raising timeouts. |
| Varying latency for the same query | Different coordinator or replica chosen; different locality and load. | Check token-aware routing, DC-aware load balancing, load distribution, and replica health. |

**Retries must go hand in hand with idempotency.** For instance, re-writing the exact same values to the same primary key can be idempotent if there are no side effects and timestamp/TTL behavior is controlled; whereas `counter` updates, operations with side effects, or writes with changing timestamps require caution. Receiving a timeout does not permit unbounded automatic replays. For order workflows, design stable identifier keys and application-level deduplication when needed.

Beyond timeouts, periodic repair and tombstone management also matter: hinted handoff only covers temporary replica disconnections and has its own limits; it **does not guarantee** all replicas will converge without repair in every situation.

## 8. A Complete Scenario to Test Your Understanding

Suppose three replicas A, B, and C live in the same DC with RF = 3. The application writes order `O-42` into customer X's partition with write CL = `QUORUM`.

1. The driver sends the request to node B. B acts as **coordinator**, even though it is also a replica of partition X in this example.
2. B sends the mutation to A, B, and C. A and B write locally and respond; C is slow.
3. B returns success to the application because it reached **two ACKs**. C may receive the mutation later.
4. Immediately afterward, the application reads the order from another coordinator with read CL = `ONE`. If the selected replica still holds the old version, the application might not see the new order yet.
5. If reading with `QUORUM` within the same RF scope, at least two responses are required. That set of two replicas overlaps with the earlier successful write set. The coordinator inspects and reconciles the responses, giving it a stronger basis to return the current result under Cassandra's rules.
6. If C dies completely, quorum reads and writes **can still** succeed via A and B. `ALL` will fail to meet CL while C is absent.

Three system-design questions follow from this scenario:

- **Does the partition key route requests to the right replica group and avoid hotspots?** If not, redesign the table around query patterns or consider bucketing for fast-growing partitions.
- **Which CL is configured for reads and writes, and in which DC?** Check both driver execution profiles and any statements overriding CL.
- **If the coordinator returns a timeout, does the application know whether the request was partially applied?** Design retry handling, idempotency, and request tracking to avoid business discrepancies.

## 9. Production Deployment Checklist

- Choose partition keys based on the queries you must serve; check cardinality, token distribution, and partition size.
- Set RF according to actual topology, use `NetworkTopologyStrategy` in appropriate production environments, and explicitly configure the driver's local DC.
- Choose read/write CL according to business requirements, latency, and fault tolerance; verify DC scope rather than looking only at the CL name.
- Use token-aware and DC-aware driver configuration; monitor both coordinator and replica latencies.
- Bound read result sizes, use paging state for subsequent pages, and avoid unnecessary multi-partition scans.
- Monitor timeouts, dropped messages, read latency, write latency, tombstones, partition sizes, repairs, and node health.
- Distinguish regular writes, LWTs, batches, and multi-partition operations; never infer RDBMS-style transactions simply because a coordinator returned success.

**Connecting to Spring Data Cassandra:** Entity mapping and repositories make Cassandra access code maintainable, while the coordinator and replicas determine the actual execution path of every request. A reliable application combines **query-driven table design**, **well-chosen partition keys**, **intentional consistency levels**, **proper paging**, and **distributed performance observability**.
