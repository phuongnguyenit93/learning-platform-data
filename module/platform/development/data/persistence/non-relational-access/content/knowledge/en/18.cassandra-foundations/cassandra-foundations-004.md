# Replication and Choosing Consistency Levels for Reads or Writes

## 1. Why Does Cassandra Replicate Data?

Suppose a Java service writes an order event to Cassandra for customer lookups. If data resided on only one server, an outage on that machine would block reads and disk failure could lose data. In Cassandra, a partition's data is **replicated across multiple nodes** according to keyspace configuration. The application can also specify how many replicas must confirm a read or write before the coordinator returns a result.

It is essential to separate two decisions:

1. **Replication factor (RF):** how many copies of each partition exist per the cluster/datacenter placement policy?
2. **Consistency level (CL):** for a specific operation, how many replicas must satisfy the condition for the operation to succeed?

These are **not the same parameter**. RF=3 does not mean every write automatically waits for three replicas; writing at `ONE` differs from `LOCAL_QUORUM` or `ALL`. Likewise, setting RF=3 does not make every read return the latest state if the application reads at `ONE`.

In the **Cassandra Foundations** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, the goal is building Java applications that access NoSQL document, key–value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j—evaluating drivers, read/write models, indexes, consistency, transactions, scaling, and error handling. This lesson focuses on Cassandra and the decisions surrounding replicas, consistency levels, latency, and availability.

After this lesson, you will be able to:

- Describe the roles of **partition key, token, replica, coordinator, datacenter, and rack**.
- Configure keyspace replication with `NetworkTopologyStrategy` and explain per-datacenter RF.
- Distinguish `ONE`, `LOCAL_ONE`, `QUORUM`, `LOCAL_QUORUM`, `EACH_QUORUM`, `ALL`, `ANY`, and `SERIAL/LOCAL_SERIAL`.
- Calculate quorum and explain the overlap condition `R + W > RF`, **including the limits of that formula**.
- Select read/write consistency for interactive APIs, analytics projections, multi-datacenter access, and conditional writes.
- Use Cassandra Java Driver 4.x with prepared statements, per-request CL configuration, and timeout/unknown-outcome handling.
- Design tests for node loss, slow replicas, data repair, late-arriving events, and performance trade-offs.

> **Guiding principle:** Replication governs **where data can live**; consistency level governs **each operation's confirmation threshold**. Together they form a spectrum of trade-offs, not a binary "strong consistency" toggle.

## 2. Cassandra Does Not Operate Like a Traditional Primary–Replica Database

### 2.1. Partition Keys and Replica Placement

In Cassandra, data is distributed by **partition key**. The partition key is hashed into a token by the cluster's partitioner; the replication strategy and topology information select the nodes responsible for holding replicas of that partition.

Example table querying events by customer and day:

~~~sql
CREATE TABLE order_events_by_day (
    tenant_id uuid,
    customer_id uuid,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_day),
        event_time, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC, event_id DESC
);
~~~

The partition key is `(tenant_id, customer_id, bucket_day)`. Events for the same customer on the same bucket day belong to one **logical partition**; `event_time` and `event_id` are clustering columns controlling ordering within the partition.

**Note:** This example only covers distribution/read modeling. If a customer generates too many events per day, a daily bucket can still be too large; hourly buckets or controlled sharding may be needed. RF cannot fix an oversized partition design.

### 2.2. Coordinator and Replicas

Any eligible node contacted by the client can act as the **coordinator** for a request. The coordinator identifies which replicas to contact based on partition key, replication strategy, and CL, then orchestrates the read/write. The coordinator node is **not by default a sole data-owning primary**.

~~~mermaid
flowchart LR
    J["Java service\nCassandra Driver"]
    C["Coordinator node"]
    R1["Replica A"]
    R2["Replica B"]
    R3["Replica C"]
    J -->|"SELECT / INSERT"| C
    C -->|"Read/write"| R1
    C -->|"Read/write"| R2
    C -->|"Read/write"| R3
    R1 -.->|"ACK / response"| C
    R2 -.->|"ACK / response"| C
    R3 -.->|"ACK / response"| C
    C -->|"CL met → reply"| J
~~~

This diagram shows RF=3 **within one datacenter**, which does not mean every operation waits for all three. At `LOCAL_QUORUM` with RF=3 in the local datacenter, only **2 eligible replicas** need to succeed; the remaining replica may still be pending or lagging when the client gets its response.

### 2.3. Datacenter, Rack, and Failure Domains

In Cassandra, a **datacenter (DC)** is a group of nodes configured for topology purposes; a **rack** spreads replicas across failure domains. A configured rack might represent servers sharing a power bus, an availability zone, or another failure domain depending on architecture.

~~~mermaid
flowchart TB
    K["Keyspace commerce\nNetworkTopologyStrategy\nDC1 RF=3, DC2 RF=3"]
    subgraph D1["DC1 — site A"]
      A1["Rack 1 / replica A1"]
      A2["Rack 2 / replica A2"]
      A3["Rack 3 / replica A3"]
    end
    subgraph D2["DC2 — site B"]
      B1["Rack 1 / replica B1"]
      B2["Rack 2 / replica B2"]
      B3["Rack 3 / replica B3"]
    end
    K --> A1
    K --> A2
    K --> A3
    K --> B1
    K --> B2
    K --> B3
~~~

With RF=3 per DC in this example, a partition has **3 replicas in DC1 and 3 in DC2** if the cluster is configured and placed accordingly. Physical racks/nodes must be sufficient to realize the desired placement strategy. Putting every replica in the same failure domain undermines replication benefits.

Do not equate a Cassandra "DC" with a country or a "rack" with a literal physical server cabinet: these are **topology labels** managed by the cluster that must reflect real failure domains.

## 3. Replication Factor Is Declared on the Keyspace

### 3.1. Single-Datacenter Example

~~~sql
CREATE KEYSPACE commerce
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;
~~~

**Explanation:**

- `commerce` is the keyspace containing business tables.
- `NetworkTopologyStrategy` assigns replica counts per datacenter, suitable when topology/racks are understood.
- `'dc1': 3` means RF=3 **in the datacenter named exactly `dc1`**. This is not a manual per-row copy mechanism; it applies the keyspace's replication strategy to partitions.
- `durable_writes = true` uses the commit log to support write durability per configuration; it does **not** replace backups, replica repair, or proper CL selection.

The name `dc1` is only an example; real deployments must match the **exact datacenter names provided by Cassandra topology**. Do not copy this verbatim if your real cluster uses `datacenter1` or another name.

### 3.2. Two-Datacenter Example

~~~sql
CREATE KEYSPACE commerce_geo
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
}
AND durable_writes = true;
~~~

Here:

- **Local RF of DC1 = 3**, local RF of DC2 = 3.
- **Total keyspace RF = 6** across the declared datacenters.
- `LOCAL_QUORUM` in DC1 is calculated against the 3 replicas **in DC1**, not 6.
- Cluster-wide `QUORUM` is calculated against the **total RF of 6**, making quorum 4.
- `EACH_QUORUM` for writes requires quorum in **every DC** (2 from DC1 **and** 2 from DC2 in this example).

When scaling across DCs, asymmetric replication factors can be valid—for instance DC1 RF=3 and DC2 RF=2. Never assume all DCs share the same RF just because sample configs do.

### 3.3. Verifying Keyspaces and Topology in Operations

Example CQL metadata check:

~~~sql
SELECT keyspace_name, replication, durable_writes
FROM system_schema.keyspaces
WHERE keyspace_name = 'commerce_geo';
~~~

For replica placement and node health, operators use topology/status tools appropriate for their Cassandra version and permissions, cross-checking cluster metadata. Never rely solely on a client `SELECT` to assert all replicas are healthy or spread cleanly across racks.

### 3.4. Changing RF Does Not Immediately Finish Replicating

Increasing RF from 2 to 3 updates keyspace configuration, but getting data onto new replicas requires operational procedures such as repair/streaming and verification according to Cassandra version/strategy. Never assume new replicas **immediately** hold full history simply because `ALTER KEYSPACE` succeeded.

Decreasing RF also impacts data, capacity, consistency, availability, and rollback. You need a capacity plan, placement checks, repair, backups, monitoring, and a transition window.

**Avoid using `SimpleStrategy` out of habit for multi-datacenter production**: when distribution across DCs/racks is needed, use a topology-aware strategy with verified configuration.

## 4. Consistency Level: How Many Responses Does the Coordinator Need?

Consistency level is the **confirmation condition** set per operation (or defaulted via session/profile). Common Cassandra levels:

| CL | For a partition with suitable RF | Typical usage | Risks / limits |
|---|---|---|---|
| `ONE` | One eligible replica | Reads/writes prioritizing latency and availability | Reads may hit a lagging replica |
| `LOCAL_ONE` | One replica in local DC | Fast reads, stale tolerance acceptable | No guarantee of seeing writes just acked in another DC |
| `TWO` | Two eligible replicas | Only where RF/topology and SLA fit | Fixed count; does not adapt when RF changes |
| `THREE` | Three eligible replicas | Special cases, matching configs | Hard to keep as long-term default if RF changes |
| `QUORUM` | Majority of **total RF** replicas | Reads/writes needing overlap across entire keyspace | Multi-DC can add WAN latency or cross-DC dependency |
| `LOCAL_QUORUM` | Majority of replicas in **coordinator's DC** | Common pattern for region/DC-local APIs | Separate DCs' quorums may **not overlap** |
| `EACH_QUORUM` | For **writes**, quorum in **every configured DC** | Writes requiring broad per-DC confirmation | Slower / less available; not a typical read CL |
| `ALL` | All required replicas respond | Scenarios needing highest confirmation threshold | A single unresponsive replica fails the request |
| `ANY` | For **writes**, may succeed via hints when target replicas are unavailable | Tolerating data-loss/unavailability risk in specialized pipelines | Invalid for reads; ACK does not mean target replicas received data |
| `SERIAL` | Serial consistency protocol for **LWT** across full scope | Conditional writes | Not a `QUORUM` substitute for regular reads/writes |
| `LOCAL_SERIAL` | Serial LWT protocol scoped to local DC | Conditional operations with local consistency scope | Does not promise global multi-DC uniqueness without shared arbitration |

Table descriptions assume normal **full replicas** and a Cassandra version supporting those levels. Specialized features and topologies introduce extra rules; verify on your real deployment.

### 4.1. `ONE` and `LOCAL_ONE`

With RF=3 in a single DC:

~~~text
Write at ONE:
  Replica A: ACK
  Replica B: not received yet / slow
  Replica C: not received yet / slow
  Coordinator can acknowledge once A meets the condition.

Read at ONE:
  If a request reads from B before B updates,
  it can return the older version.
~~~

`LOCAL_ONE` constrains the responding replica to the local DC. In multi-DC setups, this avoids WAN hops on reads, at the expense of potentially reading stale data from local replicas—especially for writes accepted in another DC.

Do not conclude "`ONE` is never durable": a record on one replica may already be in its commit log per configuration and still replicate asynchronously. The issue is that **acknowledgment requires only one replica**, giving lower fault tolerance and read freshness than multi-response levels.

### 4.2. `QUORUM` and `LOCAL_QUORUM`

With total RF=3, quorum is:

\[
Q = \left\lfloor \frac{RF}{2} \right\rfloor + 1
  = \left\lfloor \frac{3}{2} \right\rfloor + 1 = 2.
\]

Writing at `LOCAL_QUORUM` in a DC with RF=3 requires two replicas in that DC to acknowledge. Reading at `LOCAL_QUORUM` likewise requires a local quorum to respond per Cassandra's read and reconciliation path.

With total RF=6 across two DCs, global `QUORUM` is 4, whereas `LOCAL_QUORUM` in an RF=3 DC remains 2. **The word "QUORUM" does not wait on the same number of replicas or network hops across both configurations.**

### 4.3. `ALL` Does Not Mean Linearizable Transactions

`ALL` requires every required replica to respond before the operation succeeds. That raises the confirmation bar, but leaves the system fragile to a single slow or offline replica.

`ALL` **does not resolve** concurrent writes, timestamp-based conflicts, cross-partition side effects, idempotency, or transactions with MongoDB/Redis/Neo4j. Never treat `ALL` as a "serializable transaction" just because it waits for all replicas.

### 4.4. `ANY` and Hinted Handoff: An Exception to Understand

With write CL `ANY`, Cassandra can accept a write via a **hint** even when no target replica responds, provided the coordinator/mechanism can store the hint per configuration. This can increase write acceptance during transient replica outages.

However:

- `ANY` is **not a read consistency level**.
- An `ANY` write may be acknowledged **before any target replica stores the record** normally; an immediate read may not see it.
- Hints have time, size, and operational limits; coordinator loss, disk failure, or dropped hints can lose unforwarded writes.
- `ANY` is unsafe for financial writes, inventory, or critical identities.

For normal applications, prefer `LOCAL_ONE` or `LOCAL_QUORUM` over using `ANY` just to boost ACK rates without a matching RPO policy.

## 5. What Steps Do Reads and Writes Go Through?

### 5.1. Write Path: Commit Log, Memtable, Replica ACK

A typical write path can be summarized as:

~~~mermaid
sequenceDiagram
    participant A as Java Driver
    participant C as Coordinator
    participant R1 as Replica 1
    participant R2 as Replica 2
    participant R3 as Replica 3
    A->>C: INSERT at LOCAL_QUORUM
    par Send to replicas
        C->>R1: Mutation
        C->>R2: Mutation
        C->>R3: Mutation
    end
    R1->>R1: Commit log / memtable
    R2->>R2: Commit log / memtable
    R1-->>C: ACK
    R2-->>C: ACK
    C-->>A: Success (2/3 meets CL)
    Note over R3: Replica 3 may be slow or disconnected
~~~

Each replica executes the write through Cassandra's storage path (e.g., commit log and memtable before flushing to SSTables; durability behavior depends on configuration). The coordinator returns success once **enough responses meet CL**, not necessarily when every replica finishes.

**Distinguish three concepts:**

1. **Write acknowledged:** enough replicas per CL confirmed.
2. **Persisted/durable:** crash survival still depends on commit log, sync policy, storage hardware, replication, and backups.
3. **Converged:** all replicas eventually hold identical data after replication/repair and Cassandra conflict resolution.

These three are not identical. RF=3 + CL=ONE does not prove all three replicas are synchronized when HTTP returns 201.

### 5.2. Read Path: Contacting Replicas and Reconciling Data

On the read path, the coordinator selects eligible replicas per CL and topology, exchanges data/digests, and reconciles differing versions received. `QUORUM` increases the likelihood of observing writes completed at an appropriate quorum.

If two replicas return different values, Cassandra uses metadata like timestamps and tombstones to resolve the result per its semantics; certain scenarios trigger read repair depending on version/configuration.

**Important:** reading at a high CL **does not** automatically guarantee every replica is completely repaired after every query. **Read repair, anti-entropy repair, and hinted handoff** serve different purposes with distinct limits; they do not replace scheduled operational repairs.

### 5.3. Why Can a Read Return Stale Data?

~~~text
RF=3, W=ONE, R=ONE

Replica A: Order(status=PAID, timestamp=108)  <- received write
Replica B: Order(status=PENDING, timestamp=101)
Replica C: Order(status=PENDING, timestamp=101)

Read ONE routed to B -> returns PENDING.
Read ONE routed to A -> returns PAID.
~~~

Two different results can appear back-to-back without "the Java driver inventing a bug." That is the trade-off for needing only one replica per operation. To reduce this, align CL, DC architecture, and read paths **with write consistency**, rather than raising SELECT CL in isolation.

## 6. Quorum Formulas and Overlap Conditions

### 6.1. Quorum for RF=3, RF=5, and RF=6

Given `N` full replicas within the **same eligible replica set**, majority quorum is:

\[
Q(N) = \left\lfloor \frac{N}{2} \right\rfloor + 1.
\]

| RF | `Q(RF)` | Unresponsive replicas tolerated while quorum remains (within that set) |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 6 | 4 | 2 |

**RF=2 cannot tolerate losing a single replica for `QUORUM` reads/writes**, because quorum of 2 is 2. Raising RF without recalculating CL can alter application load and latency unexpectedly.

### 6.2. The `R + W > RF` Condition

If a partition has **N replicas in the same scope**, a write is confirmed by at least `W` replicas, and a read reconciles at least `R` replicas:

\[
R + W > N
\]

then the two confirming replica sets **must overlap by at least one node**.

Example with RF=3:

| Write `W` | Read `R` | `R+W` | Guaranteed overlap? | Practical expectation |
|---:|---:|---:|---|---|
| 1 | 1 | 2 | No | Stale reads possible |
| 1 | 2 | 3 | No | Can still miss the write on the single replica |
| 2 | 1 | 3 | No | Read ONE may pick the lagging replica |
| 2 | 2 | 4 | Yes | Quorum-intersection foundation for completed writes |
| 3 | 1 | 4 | Yes | Any read from a replica that finished the write can observe it |

With RF=5, you might use `W=3, R=3` for overlap (3+3=6>5), or `W=1, R=5` if brittle read availability is acceptable. This is **set arithmetic**, not a guarantee of complete consistency semantics.

### 6.3. When Can the Formula Not Be Applied Blindly?

Commonly overlooked conditions:

1. **Same replica set:** writing `LOCAL_QUORUM` in DC1 and reading `LOCAL_QUORUM` in DC2 touches **two disjoint replica sets**. "2+2>3" applies **per DC**, not across DCs.
2. **Completed write:** a write timeout may have reached only some replicas; never count it as a confirmed `W=2`.
3. **No concurrent writes / clock anomalies:** Cassandra resolves many conflicts via timestamps and tombstones; overlap **does not automatically impose a global linear order** on concurrent mutations.
4. **Repairs, failures, and topology:** long-offline replicas, node replacements, RF changes, missing repairs, or TTL deletions affect visibility/recovery.
5. **Consistency scope:** conditional writes/LWTs use their own protocol; regular read/write CLs do not substitute for compare-and-set.

Therefore, the accurate statement is: **quorum overlap provides an important foundation so reads can observe quorum-accepted writes within a matching scope**, rather than concluding "RF3 + QUORUM = a serializable database for every workload."

### 6.4. Read-Your-Writes and Monotonic Reads Are Not Automatic Everywhere

If a client writes at `LOCAL_QUORUM` in DC1, then reads `LOCAL_QUORUM` in DC1 without competing mutations or clock anomalies, the two local quorums overlap. This supports **read-your-writes**.

However, if the second request routes to DC2, data may not have replicated there yet; `LOCAL_QUORUM` in DC2 does not guarantee immediately seeing a DC1 write. If clients jump across DCs or require "non-regressing reads," consider sticky session routing, source versions/sequences, or a verified read barrier.

**Consistency level is not a session token:** the same CL name across two requests does not prove they observe the same version under every failure scenario.

## 7. Single vs. Multi-Datacenter: Choosing Locality Intentionally

### 7.1. Single DC, RF=3

Suppose all Java APIs and Cassandra nodes live in DC1:

- Ephemeral data like telemetry/dashboards tolerant of lag: consider `LOCAL_ONE` for reads, `LOCAL_ONE` or `LOCAL_QUORUM` for writes depending on RPO/SLA.
- Write paths needing stronger visibility guarantees: commonly `LOCAL_QUORUM` for both writes and reads in the same DC.
- Rare operations needing all replicas: `ALL` raises confirmation thresholds at the cost of availability; avoid making it the default "just to be safe."

Exact choices also depend on node count, racks, network latency, partition size, workload, and true read-your-writes needs.

### 7.2. Two DCs, RF3 Each

~~~text
DC1: A1 A2 A3  (RF=3)
DC2: B1 B2 B3  (RF=3)

LOCAL_QUORUM in DC1 -> requires 2 of {A1,A2,A3}
LOCAL_QUORUM in DC2 -> requires 2 of {B1,B2,B3}
Global QUORUM       -> requires 4 of 6 total
EACH_QUORUM (write) -> requires 2 in DC1 and 2 in DC2
ALL                 -> requires all 6
~~~

Comparison:

| Requirement | CL to consider | Impact |
|---|---|---|
| API mainly serves DC1 users, writing/reading in DC1 | `LOCAL_QUORUM` | No need to wait for DC2 quorum to succeed; DC2 copy may lag |
| API serves both DCs needing cross-DC confirmation | Global `QUORUM` or another strong policy | May traverse WAN; latency and availability depend on topology |
| Writes must reach quorum in **each DC** before ACK | `EACH_QUORUM` for writes | Stricter multi-DC confirmation, sensitive to single-DC outage |
| Reads prioritize latency in DC2 even if stale | `LOCAL_ONE` | Cheaper, does not satisfy cross-DC RYW by default |
| All replicas must ACK the operation | `ALL` | One failed replica can fail the operation |

**Important:** Global `QUORUM` only guarantees **total replica count** responds, not necessarily a quorum in **each DC**. `EACH_QUORUM` is used on writes when per-DC quorums are needed. Keep these two distinct rather than treating them as synonyms.

### 7.3. Driver Local Datacenter and Network Paths

In Java applications, configure the driver's local datacenter so coordinator/host selection and locality preferences align with deployment. `LOCAL_QUORUM` is evaluated relative to the **handling coordinator's DC**, so topology and connection settings cannot be treated casually.

Initialization example (specific contact points, authentication, TLS, and configs supplied by deployment):

~~~java
import com.datastax.oss.driver.api.core.CqlSession;

public final class CassandraBootstrap {
    public static CqlSession openDc1Session() {
        // Assumes application config provides contact points,
        // credentials, TLS, and keyspace as needed.
        return CqlSession.builder()
                .withLocalDatacenter("dc1")
                .build();
    }
}
~~~

**Never** create a new session per HTTP request: `CqlSession` manages connections, metadata, and load balancing, so it should be shared across the application lifecycle and closed on shutdown. Connecting to the wrong DC or misconfiguring local DC can cause errors, add WAN latency, or hit unintended hosts.

## 8. Consistency Levels and Orthogonal Criteria

### 8.1. Consistency, Durability, and Availability Are Three Axes

| Axis | Question | Example |
|---|---|---|
| **Operation consistency** | When the client gets an ACK, how many replicas responded? Where do reads go? | `LOCAL_ONE` vs. `LOCAL_QUORUM` |
| **Durability** | On power loss/crash after ACK, how much data could be lost? | Commit log, sync, replicas, backups, RPO |
| **Availability** | On node/DC loss, can requests still meet CL within deadline? | RF3 + quorum tolerates one unresponsive replica in DC |
| **Latency** | How long does waiting for quorum and network take? | LOCAL vs. cross-DC quorum, slow replicas |
| **Convergence/repair** | How are diverging replicas reconciled? | Repair, hints, read repair per version |

Raising consistency levels can reduce stale-read probability in many workloads, yet it can also increase latency and cause requests to fail CL when replicas lag. Raising RF increases storage and network overhead as well.

### 8.2. RF3 + LOCAL_QUORUM Under Node Loss

With DC1 at RF=3 and node A2 down:

~~~text
Replica A1: online
Replica A2: down
Replica A3: online

LOCAL_QUORUM = 2
If A1 and A3 respond -> reads/writes can succeed.
If A3 also goes down -> only A1 left -> insufficient for quorum.
~~~

"Two replicas online" is only a **count** condition; actual requests can still time out due to latency, overload, network partitions, disk errors, or slow nodes. Conversely, `LOCAL_ONE` can keep succeeding with one replica in the DC, accepting weaker guarantees.

### 8.3. RF1 and RF2 Also Carry Consequences

- **RF=1:** `LOCAL_QUORUM` is 1; cannot lose the partition's owning node and continue normal reads/writes. Raising CL cannot conjure missing replicas.
- **RF=2:** quorum is 2; a single offline replica causes quorum operations to fail.
- **RF=3:** quorum is 2; usually the baseline balanced choice in a DC when topology and storage allow.

Never pick RF just to look good on a "consistency" checklist. RF affects storage (roughly one copy per replica), replication traffic, repair, recovery, rack count, and cluster operations.

## 9. Consistency Is Not Transactions or Concurrent-Write Serialization

### 9.1. Cassandra Uses Timestamps to Reconcile Many Conflicts

For many regular write operations, Cassandra uses timestamps and conflict-resolution rules (commonly described as **last-write-wins by timestamp**, alongside tombstone rules and tie-breakers).

~~~text
Writer A writes status=PAID      with timestamp=100
Writer B writes status=CANCELLED with timestamp=101

After replicas converge, mutation timestamp=101 typically wins
per storage semantics, not because request B reached the coordinator first.
~~~

If client/server clocks drift or applications supply manual timestamps, a "business-stale" mutation with a higher timestamp can overwrite a newer value. Reading/writing at `QUORUM` does not understand state-machine logic like `PENDING → PAID → SHIPPED` or prevent invalid transitions.

**A request confirmed at QUORUM is not a serializable multi-partition transaction.** For critical invariants, use suitable models and primitives such as conditional writes/LWTs on well-designed keys or another authoritative store.

### 9.2. LWT: `IF NOT EXISTS` Differs from Regular Writes

For an identifier that may only be claimed once, Cassandra supports **lightweight transactions (LWT)** backed by a consensus protocol for conditional updates within their supported scope.

~~~sql
CREATE TABLE username_claims (
    tenant_id uuid,
    username_canonical text,
    user_id uuid,
    request_id uuid,
    PRIMARY KEY ((tenant_id, username_canonical))
);

INSERT INTO username_claims (
    tenant_id, username_canonical, user_id, request_id
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
~~~

One contender receives `[applied]=true`, while competing contenders may receive `false` or errors/timeouts requiring reconciliation. Simply **reading to check "not present" and then INSERTing** does not protect uniqueness.

### 9.3. Two Consistency Levels in One LWT

A conditional write involves two settings:

1. **Regular consistency level**, e.g., `LOCAL_QUORUM`, for the regular read/write phase of the operation.
2. **Serial consistency level**, e.g., `SERIAL` or `LOCAL_SERIAL`, for the LWT consensus/serial phase.

`SERIAL` and `LOCAL_SERIAL` do not "upgrade every INSERT/SELECT to serializable" without appropriate conditional operations. In multi-DC setups, `LOCAL_SERIAL` restricts consensus locally per implemented semantics; it **does not by default guarantee instant global uniqueness** if two DCs independently write to the same key.

When constraints must be global, select a shared arbitration scope and verified LWT/topology configuration, or another locking/ownership mechanism. Never simply enable `LOCAL_QUORUM` in two regions and claim "each username has one global owner."

### 9.4. LWT Does Not Automatically Create Multi-Partition Transactions

A successful claim in `username_claims` does not ensure `users_by_id` in another partition commits atomically like an ACID transaction. If the claim succeeds and the worker crashes before creating the profile, you need recovery, idempotency, compensation, and reconciliation.

**Never delete a claim unconditionally on timeout:** another request may have proceeded and used that claim. Any release must be guarded by owner, version, or proper condition checks.

## 10. Java Driver 4.x: Setting Consistency Level per Operation

In Java applications, CL does not need to be hardcoded globally across the entire service. Reading history pages, appending events, and claiming unique keys have different requirements. The driver provides defaults via execution profiles and per-statement overrides.

### 10.1. Preparing Tables and Partition Queries

Assume the application created `commerce.order_events_by_day` from Section 2 with `NetworkTopologyStrategy` and RF=3 in the local DC. Events are identified by a stable primary key:

~~~text
Partition: (tenant_id, customer_id, bucket_day)
Clustering: (event_time, event_id)
~~~

`event_id` distinguishes two events at the same timestamp and helps identify events on retry. It **does not automatically make every request idempotent** if the same event mints a new `event_id` on each resend. Producers must preserve event IDs across retries.

### 10.2. Repository Reads/Writes with Explicit CL

Example using **Java 17 + Apache Cassandra Java Driver 4.x**:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public final class CassandraEventRepository {
    public record Event(
            UUID tenantId,
            UUID customerId,
            LocalDate bucketDay,
            Instant eventTime,
            UUID eventId,
            String eventType,
            String payload
    ) {}

    public record EventRow(
            Instant eventTime,
            UUID eventId,
            String eventType,
            String payload
    ) {}

    private final CqlSession session;
    private final PreparedStatement write;
    private final PreparedStatement read;

    public CassandraEventRepository(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.write = session.prepare(
                "INSERT INTO commerce.order_events_by_day " +
                "(tenant_id, customer_id, bucket_day, " +
                "event_time, event_id, event_type, payload) " +
                "VALUES (?, ?, ?, ?, ?, ?, ?)");

        this.read = session.prepare(
                "SELECT event_time, event_id, event_type, payload " +
                "FROM commerce.order_events_by_day " +
                "WHERE tenant_id = ? AND customer_id = ? " +
                "AND bucket_day = ? " +
                "AND event_time >= ? AND event_time < ? " +
                "LIMIT 50");
    }

    public void appendAtLocalQuorum(Event event) {
        Objects.requireNonNull(event);
        // tenantId has already been authenticated/authorized in the service layer.
        var statement = write.bind(
                event.tenantId(),
                event.customerId(),
                event.bucketDay(),
                event.eventTime(),
                event.eventId(),
                event.eventType(),
                event.payload()
        ).setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM);

        session.execute(statement);
    }

    public List<EventRow> readOneDay(
            UUID authenticatedTenantId,
            UUID customerId,
            Instant fromInclusive,
            Instant toExclusive,
            boolean needQuorumRead
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(fromInclusive);
        Objects.requireNonNull(toExclusive);

        if (!fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("invalid time range");
        }
        LocalDate firstDay = fromInclusive.atZone(ZoneOffset.UTC)
                .toLocalDate();
        LocalDate lastDay = toExclusive.minusNanos(1)
                .atZone(ZoneOffset.UTC).toLocalDate();
        if (!firstDay.equals(lastDay)) {
            throw new IllegalArgumentException(
                    "one query must fit one UTC bucket day");
        }

        var cl = needQuorumRead
                ? DefaultConsistencyLevel.LOCAL_QUORUM
                : DefaultConsistencyLevel.LOCAL_ONE;

        var statement = read.bind(
                authenticatedTenantId,
                customerId,
                firstDay,
                fromInclusive,
                toExclusive
        ).setConsistencyLevel(cl)
         .setPageSize(50);

        ResultSet result = session.execute(statement);
        List<EventRow> rows = new ArrayList<>();
        for (Row row : result) {
            rows.add(new EventRow(
                    row.getInstant("event_time"),
                    row.getUuid("event_id"),
                    row.getString("event_type"),
                    row.getString("payload")));
        }
        return rows;
    }
}
~~~

Key decisions:

- `CqlSession` is **shared** across the application lifecycle; prepared statements are created once and reused rather than prepared per request.
- `appendAtLocalQuorum` picks `LOCAL_QUORUM` because the example requires local-DC quorum acknowledgment. It does not promise instant sync to every other DC.
- `readOneDay` shows how an endpoint might choose `LOCAL_ONE` when eventual consistency is acceptable or `LOCAL_QUORUM` when stronger local confirmation is required. Never let clients freely raise or lower CL if doing so violates security, SLAs, or business rules.
- `bucketDay` is computed in UTC from event time. The reader queries a single bucket to prevent unexpected cross-partition scans; multi-day reads require splitting buckets and merging paginated results.
- `LIMIT 50` caps rows per query, but does not cap an oversized `payload` or total partitions in a broader API. Add payload size bounds, query windows, deadlines, and memory budgets.
- The example uses **regular reads/writes** and does not attach `SERIAL` to unconditional `INSERT`s.

**On data correctness:** If this event table derives from a MongoDB outbox, Cassandra is a rebuildable projection; the service should define checkpoints/lag and how unarrived recent data is handled. If Cassandra is the source of origin for events, durability, repair, backup, and failure handling must be stricter. CL alone does not define the store's architectural role.

### 10.3. Defaults and Execution Profiles

For systems with multiple read/write paths, you can:

- Use a dashboard read profile with `LOCAL_ONE` and tight deadlines.
- Use an event-write and interactive-read profile with `LOCAL_QUORUM`.
- Use a dedicated profile for LWTs with controlled regular and serial CLs.
- Allow per-statement overrides when the business contract explicitly demands it.

Do not force the strongest CL across the entire app "to play it safe" if it slows non-critical reporting queries waiting on quorum. Conversely, never drop everything to `ONE` just for faster benchmarks while sacrificing read-your-writes or data safety.

In production code, the driver also has request timeouts, retry policies, load balancing, speculative execution, and connection settings. Those options must match the **idempotency of each operation**; CL cannot be treated as the sole quality-of-service knob.

### 10.4. Java Conditional Write with Two CLs

For `username_claims` created in Section 9:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import java.util.UUID;

public final class CassandraUsernameClaim {
    private final CqlSession session;
    private final PreparedStatement claim;

    public CassandraUsernameClaim(CqlSession session) {
        this.session = session;
        this.claim = session.prepare(
                "INSERT INTO commerce.username_claims " +
                "(tenant_id, username_canonical, user_id, request_id) " +
                "VALUES (?, ?, ?, ?) IF NOT EXISTS");
    }

    public boolean tryClaim(
            UUID tenantId,
            String canonicalUsername,
            UUID userId,
            UUID requestId
    ) {
        var stmt = claim.bind(
                tenantId, canonicalUsername, userId, requestId)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_SERIAL);

        return session.execute(stmt).wasApplied();
    }
}
~~~

This illustrates **arbitration scoped to `LOCAL_SERIAL`**. Never use it as a global uniqueness guarantee when clients in two independent DCs claim the same username simultaneously; verify global-scope needs, `SERIAL` protocols, and topology.

`wasApplied()=false` does not by itself tell you whether it was a **replay** of the same request or a different contender. Query the current owner by authoritative key, compare request ID/fingerprint, and classify the business conflict. If `execute` times out, you do not know whether the claim applied; never turn that exception into `false`.

## 11. Timeouts and Writes with Unknown Outcomes

### 11.1. A Write May Succeed Even When the Client Misses the ACK

~~~mermaid
sequenceDiagram
    participant A as Java API
    participant C as Coordinator
    participant R1 as Replica A
    participant R2 as Replica B
    participant R3 as Replica C
    A->>C: INSERT CL=LOCAL_QUORUM
    C->>R1: Mutation
    C->>R2: Mutation
    R1-->>C: ACK
    R2-->>C: ACK
    Note over C: Quorum reached
    C--xA: Response lost / client timeout
    A->>A: Outcome UNKNOWN
    Note over A,R3: Retries must rely on designed keys/idempotency
~~~

Similarly, when the coordinator dispatches a mutation but fails to collect enough ACKs before the deadline, some replicas may already have written it. `WriteTimeout` does not mean "no replica received the data." Never respond with "write definitely failed with zero effect" simply because the client timed out.

### 11.2. Common Error Types

| Error type | General situation | Handling approach |
|---|---|---|
| `UnavailableException` | Not enough replicas considered available to satisfy CL before normal execution | Shed load, check nodes/topology/CL; report unavailable rather than silently downgrading CL on critical ops |
| `ReadTimeoutException` | Not enough valid responses within timeout | May perform bounded read retry if caller has budget; inspect lag and replica health |
| `WriteTimeoutException` | Not enough ACKs on time | **Unknown write outcome**; reconcile by event/request ID before emitting new effects |
| `ReadFailureException` | Replicas reported failures processing read | Investigate operationally; apply retry policy carefully |
| `WriteFailureException` | Replicas reported failures during write | Do not assume all mutations rolled back; verify state and retry safely |
| `NoNodeAvailableException` or connection errors | Driver could not select/connect to eligible host | Circuit-break and fail over per design; never treat as "no data" |

Exact exception class names depend on driver and version. Focus on **error semantics**, especially distinguishing "no row exists" from "could not verify row because cluster is unavailable."

### 11.3. Safe Retries Require Idempotency

For an event whose primary key is determined by `tenantId, customerId, bucketDay, eventTime, eventId` with a fixed payload, re-inserting the same key can be idempotent under your contract. Still check mutation timestamps, TTL, concurrent writes, and external side effects outside Cassandra.

Operations that **must never** be retried blindly:

- Counter updates such as `UPDATE ... SET count = count + 1` on Cassandra counters.
- Minting a fresh random ID on each retry, turning one event into multiple rows.
- LWT `IF NOT EXISTS` without checking current owner to interpret false vs. timeout.
- Sending emails or charging external payments inside a retry loop/callback.
- Writes with TTL where retries shift the expiration window if absolute expiry is required.

With the Java Driver's retry policy, only mark statements `idempotent` when replay is **genuinely** safe under business semantics. Do not call `setIdempotent(true)` everywhere just to unlock speculative execution or automatic retries.

### 11.4. "Downgrading Consistency to Save the Request" Changes the Contract

Suppose a payment API promises `LOCAL_QUORUM` reads/writes for specific visibility guarantees. When a replica fails, the service silently switches to `LOCAL_ONE` without telling the caller. Subsequent requests may see stale versions.

Changing CL during failures must be an **explicit business decision** (e.g., dashboards permitting stale data). For financial state, permissions, or confirmed orders, it is usually better to return a temporary error or mark `PENDING` until reconciled than to silently weaken consistency.

## 12. Hinted Handoff, Read Repair, and Anti-Entropy Repair

### 12.1. Hinted Handoff Helps Deliver Missed Mutations

If a replica temporarily misses a mutation, Cassandra can store a **hint** to replay when the replica returns, subject to policy/configuration.

~~~text
t0: RF=3, replicas A and B write, C is temporarily down.
t1: Write LOCAL_QUORUM ACKs via A+B.
t2: C comes back; hints can help forward missed data.
~~~

However:

- Hints have time, storage, and replay limits.
- A replica may stay down too long or hints/data may be lost.
- Hints do not resolve all divergence caused by topology changes, TTL, deletions, or other failures.
- **Hinted handoff does not replace repair**, and certainly does not replace backups.

### 12.2. Read Repair Addresses Divergence Observed on the Read Path

In certain situations, Cassandra detects inconsistent replicas during reads and triggers read-path repair depending on version, configuration, and table settings. For instance, Cassandra 4.x has configurable read-repair behaviors, yet you must never assume every replica of every partition is checked and fixed by routine `SELECT`s.

If the application only reads a few hot partitions, most partitions will never be touched by read repair. To ensure convergence across the entire dataset, plan **anti-entropy repair**.

### 12.3. Anti-Entropy Repair Is Part of Operations

Repair proactively compares and synchronizes data across replicas within appropriate token/keyspace/table ranges, fixing divergence that hints and reads leave behind.

Operations should:

1. Schedule and monitor repairs sized for dataset volume, topology, and product requirements.
2. Throttle repair load so read/write p95/p99 stays within SLA.
3. Verify newly replaced/added nodes, RF increases, topology changes, or nodes recovering from long downtime.
4. Track failures, progress, divergence, and I/O/network consumption.
5. Coordinate with deletions/tombstones/`gc_grace_seconds` to prevent deleted data resurrection from stale replicas.

Repair is **not a backup**. If all three replicas deleted the same row by mistake, repair cannot restore an intentionally deleted row. Maintain backups/PITR as supported by deployment.

### 12.4. Tombstones and the Risk of Data Resurrection

Deletes/TTLs in Cassandra typically involve **tombstones** so replicas agree an item was deleted. If tombstones are garbage-collected too early while a long-down replica still holds the old record, that old value can propagate back and become "resurrected" (zombie) data under certain conditions.

`gc_grace_seconds` and repair policies must be planned together. Never set grace periods to 0 just to shrink tombstone disk usage without understanding topology, repairs, and event sources. High CL on certain requests **does not eliminate** risks from mismanaged tombstones and repairs.

## 13. Process for Selecting Consistency Levels from Business Requirements

Instead of asking "which CL is strongest?", answer four groups of questions:

1. **Is this data authoritative or a projection?** If Cassandra holds a projection of MongoDB events, lag and rebuilds may be acceptable. If Cassandra is the sole origin, RPO/backups must be strict.
2. **How fresh must reads be?** A dashboard tolerating seconds of lag differs from an API that must immediately reflect a newly committed status.
3. **What is the DC scope?** Do requests stay within one DC, or can clients hop regions immediately after writing?
4. **What downtime is tolerable?** When a node or DC fails, return unavailable temporarily or serve clearly marked stale data?

### 13.1. Starting Selection Matrix

| Workload | Suggested **starting point to evaluate**, not rigid rule | What to verify |
|---|---|---|
| Lag-tolerant telemetry/dashboards | Write `LOCAL_ONE` or `LOCAL_QUORUM`; read `LOCAL_ONE` | Loss window, late writes, repair/lag, buckets and TTL |
| Single-DC origin event lookup | Write `LOCAL_QUORUM`; read `LOCAL_QUORUM` | In-DC RYW, p99 latency, node failure |
| Outbox-derived projection | Write `LOCAL_QUORUM` or SLA-matched level; read `LOCAL_ONE` if stale allowed | Checkpoints, rebuild, idempotency, stale indicator |
| Writes needing per-DC quorum ACK | `EACH_QUORUM` for writes | WAN latency and single-DC outage handling |
| Multi-DC read immediately after write | Shared quorum/scope or read barrier/session routing | Whether DC1 write must be visible in DC2 before ACK |
| Unique-claim conditional write | LWT `IF NOT EXISTS` with appropriate serial/regular CL | Global/local serial scope, timeouts, duplicates/owner |
| Payment workloads with multi-entity invariants | Cannot rely on Cassandra CL alone | Independent transaction/idempotency/authority design |

"Suggested" in the table means a **baseline for benchmarking and requirement verification**, not a universal default for every cluster. RF, DC counts, network latencies, repair cadence, and write rates must all be checked first.

### 13.2. Choose Read CL and Write CL Together

A common mistake is writing at `ONE` for speed, then bumping one endpoint's read to `QUORUM` expecting to "automatically see every successful write immediately."

With RF3, `W=1` and `R=2` sum to 3—**no guaranteed overlap**. If a write has not replicated far enough yet, a read quorum can still miss it. Design W/R pairs and their operational scopes together.

### 13.3. Separate Read Paths by Contract

A service can expose distinct contracts:

~~~text
GET /events/recent        -> eventual consistency allowed, LOCAL_ONE
GET /events/confirmed     -> stronger read guarantee, LOCAL_QUORUM
GET /events/after-write   -> LOCAL_QUORUM same DC + checkpoint/version
GET /events/cross-region  -> requires dedicated cross-region data path
~~~

Avoid exposing arbitrary `consistencyLevel=ANY|ONE|ALL` toggles directly to users; it impacts cost, freshness, and availability. If a "fresh" endpoint is offered, its contract must specify both guarantees and failure responses when guarantees cannot be met.

## 14. Benchmarking Performance and Observing Consistency

### 14.1. Metrics You Need

| Metric group | Questions |
|---|---|
| Read/write latency p50/p95/p99 by CL | Does `LOCAL_QUORUM` breach latency SLAs when a replica is slow? |
| Read/write timeouts/failures/unavailables by CL | Are replicas missing or coordinators overloaded? |
| Node/DC health, rack status | Do failure domains still leave enough replicas for quorum? |
| Pending hints, hint delivery/drops | Which replicas missed writes and are they catching up? |
| Repair success/failure, repair backlog | Is data converging per operational policy? |
| Commit log/disk space, GC, compaction | Is CL success hiding an I/O bottleneck? |
| Tombstone warnings, partition sizes | Are TTL/deletes and partition design slowing reads? |
| Driver in-flight requests, pool saturation, retries | Does client latency stem from queues/network or servers? |
| Cross-DC traffic/replication delay | Does inter-region write visibility meet SLAs? |
| Unknown write outcomes and reconciliations | Are retries creating duplicate events or dropping events? |

Never use tokens, raw primary keys, or customer IDs as unbounded-cardinality metric labels. Sanitized trace/correlation IDs, operation names, and CL suffice for most performance analysis.

### 14.2. Benchmark on the Same Workload and Topology

A fair comparison between `LOCAL_ONE` and `LOCAL_QUORUM` should:

1. Hold dataset, RF, table/index schemas, partition sizes, client concurrency, and background load constant.
2. Measure both **latency** and **stale-read rate / freshness**, not just throughput.
3. Test both with all nodes healthy and with one replica degraded or down.
4. Run traffic alongside active compaction, repair, and large partitions.
5. Test real network links for multi-DC; simulated WAN latency in unit tests rarely captures real behavior.

Never extrapolate CL behavior on a 10-row RF1 single-node dev box to a multi-rack RF3 production cluster.

## 15. Testing Consistency and Faults

### 15.1. Test Matrix

| Scenario | Setup | Outcome to verify |
|---|---|---|
| RF3/ONE | Write at ONE, read ONE from another replica before convergence | Stale reads observable per model; app never promises unconditional RYW |
| RF3/LOCAL_QUORUM | Quorum read+write in same DC, no concurrent writes | ACKed writes observed within expected scope on real cluster |
| One replica lost | RF3 DC, one replica unresponsive | `LOCAL_QUORUM` still succeeds with two healthy replicas |
| Two replicas lost | RF3 DC, only one replica left | `LOCAL_QUORUM` fails CL; app returns error cleanly without silent CL downgrade |
| RF2/QUORUM | RF2, one replica down | Quorum unattainable; confirm quorum of 2 |
| Two-DC local quorum | Write in DC1, immediately read in DC2 | May not yet be visible; never apply single-DC quorum math globally |
| EACH_QUORUM write | DC1 and DC2 RF3, one DC disrupted | Affected DC lacks quorum; write fails |
| Global QUORUM | Two DCs RF3, requires 4 ACKs | Measure cross-DC latency and reaction when remote DC lags |
| Post-write timeout | Drop response after quorum writes | Client records UNKNOWN, reconciles via eventId/requestId |
| Same-event-ID retry | Replay insert with identical primary key/payload | Does not create two logical events or duplicate side effects |
| Competing LWT contenders | Concurrent claims on same `(tenantId, username)` | Never allows two winners within appropriate serial consensus scope |
| Concurrent writes, different timestamps | Two writers hit same cell | Result follows timestamp semantics, not HTTP arrival order |
| Long-down replica | Stop replica past hint window, then restart | Scheduled repair converges data rather than expecting hints forever |
| TTL/delete/tombstones | Delete while replica offline long-term | No zombie data under verified repair/grace policy |
| RF/topology change | Raise RF or add racks/nodes | Historical data syncs properly via ops steps, not metadata alone |

### 15.2. Integration Tests Over Driver Mocks

Unit tests can verify Java code sets `LOCAL_QUORUM` or `LOCAL_ONE` on statements, validates buckets, and controls retry flags. However, **mocking `CqlSession` never proves real quorum** or fault tolerance.

To test replication properly:

- Use a test Cassandra cluster with enough nodes/racks/DCs to simulate your actual topology and RF.
- Actively inject latency or kill one or more replicas and measure responses and actual ACKs with appropriate tools.
- Execute writes and reads across CLs and DCs, inspecting replica contents after recovery.
- Verify failovers, client timeouts, prepared-statement retries, and result consistency.
- Separate correctness/consistency tests from performance benchmarks; a resource-starved test cluster does not replace production capacity testing.

**Never kill nodes, alter RF, or run heavy repairs on production just to demonstrate examples from this lesson.** Those belong in test environments and approved operational plans.

## 16. Case-Study Exercises with Guided Answers

### Exercise 1 — Calculating Quorum for RF=5

A datacenter has RF=5. How many replicas must respond for `LOCAL_QUORUM` reads and writes? If two replicas go down, is it still available?

**Guided answer:** `floor(5/2)+1=3`. With three healthy replicas remaining, quorum **can** be reached if they respond within the deadline. Losing one more leaves two, failing quorum CL.

### Exercise 2 — Why Is W=1, R=2 Insufficient for RF3?

An application writes at `ONE`, immediately reads at `QUORUM`, and expects to always see its write. Identify two non-overlapping replica sets.

**Guided answer:** The write may be confirmed solely by A, while the read queries B and C; `W+R=1+2=3` is not greater than RF=3. Overlap is not guaranteed. Achieving that guarantee requires stronger W/R pairing and clearer scope, typically quorum for both writes and reads.

### Exercise 3 — LOCAL_QUORUM Across Two Datacenters

Both DC1 and DC2 have RF3. The API writes `LOCAL_QUORUM` in DC1, and the user immediately hits the app in DC2 reading at `LOCAL_QUORUM`. Is seeing the new value guaranteed?

**Guided answer:** No. DC1 quorum and DC2 quorum are disjoint replica sets; replication may lag. You need sticky routing, version markers, a global quorum strategy, or a sync mechanism matching your SLA.

### Exercise 4 — Write Timeout and Retry

Java sends event `E-19` at `LOCAL_QUORUM` and hits a timeout. The API generates a new `eventId` and retries. What can go wrong?

**Guided answer:** The initial request may already have written to one or enough replicas with the ACK lost. A new ID creates a second row. Keep event IDs/request IDs stable, use a ledger/reconciliation/idempotency, and distinguish unknown outcomes from definite failures.

### Exercise 5 — Why Is `ALL` Insufficient to Guard State Transitions?

Two workers concurrently write `status=PAID` and `status=CANCELLED` to an order, each using `ALL`, with different timestamps. Does `ALL` prevent an invalid transition?

**Guided answer:** No. `ALL` raises the replica ACK threshold; it does not enforce business transition rules or transaction ordering. Cassandra uses timestamp semantics; validating state/version before updating requires LWT or another coordinator/authority model.

### Exercise 6 — Does Hinted Handoff Replace Repair?

Replica C stays offline past the hint expiration window and then rejoins. Will a single `ONE` read ensure all data on C recovers?

**Guided answer:** No. Hints and read repair have strict limits; scheduled anti-entropy repair, tombstone/`gc_grace_seconds` management, and real data verification are required.

### Exercise 7 — RF=2 and Fault Tolerance

A team chooses RF2 because "quorum 2 means needing two nodes, faster than RF3." If one node is lost, how likely is the application to satisfy `QUORUM`?

**Guided answer:** With RF2, quorum is 2, so losing one node breaks quorum. RF3 has quorum=2 and typically survives one offline replica within a DC if the others stay healthy; evaluate capacity and failure domains accordingly.

### Exercise 8 — Does LWT Solve Every Invariant?

A service claims a username with `IF NOT EXISTS` and then writes the user profile into another partition. The claim succeeds, but the process crashes before writing the profile. Can we claim an atomic two-table transaction occurred?

**Guided answer:** No. LWT guards the conditional write within its supported scope; two partitions do not commit atomically together. You need sagas, recovery, idempotency, and reconciliation for orphaned claims.

### Exercise 9 — Choosing CL for an API with Two SLAs

A dashboard tolerates 10-second data lag, whereas an endpoint immediately following event submission must read back that event in DC1. Should you set `LOCAL_ONE` across all requests?

**Guided answer:** Not necessarily. The dashboard can use `LOCAL_ONE` if stale reads are acceptable and update paths exist. The endpoint needing RYW likely requires `LOCAL_QUORUM` for both reads and writes in the same DC paired with event/version markers and no competing anomalies. Measure SLAs/latency and verify empirically.

## 17. Java/Cassandra Design Checklist

1. **Partition key:** Which key distributes the data? Do all contenders for the same logical record hit the same partition/key?
2. **RF:** How many full replicas exist per DC, and are there enough racks/failure domains for true isolation?
3. **Strategy:** Does the keyspace use `NetworkTopologyStrategy` matching actual DC names and topology?
4. **Write CL:** Does the operation need one replica, local DC quorum, global quorum, or per-DC quorum? Does the RPO contract permit it?
5. **Read CL:** Was read CL chosen alongside write CL and matching DC scope? Does the API promise RYW or monotonic reads?
6. **Quorum math:** Did you check `R+W>RF` over the **exact same replica set**, keeping in mind it does not guarantee linearizability under concurrent writes/clock skew?
7. **Multi-DC:** If users switch regions after writing, is there verified sticky routing, a version barrier, or cross-DC confirmation?
8. **LWT:** For unique claims/CAS, are you using `IF NOT EXISTS` or proper conditions, setting both regular and serial CL, and handling `wasApplied=false`/timeouts cleanly?
9. **Retries:** Do events carry stable event/request IDs? Are counters, TTLs, or external side effects protected from duplicate execution after timeouts?
10. **Durability:** Are `durable_writes`, commit log, replication, backups, restore, and RPO/RTO kept conceptually separate from CL?
11. **Repair:** Are hinted handoff, read repair, anti-entropy repair, topology changes, and tombstone grace periods covered in operational plans?
12. **Performance:** Did you benchmark p95/p99 per CL, degraded-replica load, cross-DC WAN, compaction/repair, and timeouts?
13. **Authorization:** Are tenant and record scopes enforced at the API and CQL layers? Consistency never replaces authorization.
14. **Monitoring:** Can you detect unmet quorum, hint backlogs, failed repairs, data divergence, and unknown write outcomes?

**Conclusion:** Cassandra distributes data by partition and replicates per keyspace replication factor, while **consistency level sets the per-operation read/write confirmation threshold**. With RF3 in one DC, `LOCAL_QUORUM` requires two replicas; with two RF3 DCs, global `QUORUM` requires four replicas while `LOCAL_QUORUM` needs two in the coordinator's DC. The `R+W>RF` formula explains overlap but does not automatically yield linearizable transactions, block concurrent overwrites, or guarantee cross-DC read-your-writes. A Java application must align CL with business requirements, configure driver topology properly, preserve idempotency across timeouts, and back everything with operational repair, backups, and fault tests—only then does replication become an operable, consistent design.
