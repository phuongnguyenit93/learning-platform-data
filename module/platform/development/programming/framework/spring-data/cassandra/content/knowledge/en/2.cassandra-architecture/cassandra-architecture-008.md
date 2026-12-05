# Hint, Read Repair, and Anti-Entropy Repair in Apache Cassandra

Apache Cassandra stores multiple copies (**replicas**) of each partition across different nodes. Replication allows applications to continue reading and writing when a node fails, yet introduces a core challenge: **how do replicas converge back to consistency after missing a write?**

This lesson in the **Cassandra Architecture** chapter of **Spring Data Cassandra** focuses on three complementary mechanisms: **hinted handoff (hints)**, **read repair**, and **anti-entropy repair**. Understanding them helps you pick consistency levels, design partition keys, reason about reads through `CassandraRepository`/`CassandraTemplate`, and operate a cluster without confusing "write succeeded" with "every replica is synchronized."

## 1. Why Can Replicas Diverge?

Consider a cluster with one datacenter `dc1` and three nodes `A`, `B`, `C`; the keyspace sets **replication factor (RF) = 3**. A partition `customer_id = K` has three copies across all three nodes. The Spring application sends an update changing customer status from `basic` to `premium` at consistency `LOCAL_QUORUM`.

In a DC with RF = 3, `LOCAL_QUORUM` requires **2 successful responses** from replicas in that DC. If `C` temporarily loses connectivity, the coordinator can still receive ACKs from `A` and `B` and report write success to the application. Afterward, the data may sit in this state:

| Replica | Known Value | Status |
| --- | --- | --- |
| `A` | `premium` | Received write |
| `B` | `premium` | Received write |
| `C` | `basic` | Disconnected; missed update |

This is temporary **replica divergence**, not necessarily a bug in Spring Data Cassandra. Cassandra provides mechanisms to resolve this divergence at different points in time.

```mermaid
flowchart LR
    APP["Spring Data Cassandra"] --> COORD["Coordinator"]
    COORD -->|"Write v2 / ACK"| A["Replica A: v2"]
    COORD -->|"Write v2 / ACK"| B["Replica B: v2"]
    COORD -.->|"Undelivered while node failed"| C["Replica C: v1"]
    COORD -->|"LOCAL_QUORUM met"| ACK["Application receives success"]
```

**Distinguish two questions:**

- **Consistency level:** how many replicas must respond for *one* read/write request to be accepted?
- **Replica repair:** after divergence occurs between replicas, how does the system *detect and fix* it?

Consistency level governs response conditions for an individual request; it does not replace ongoing data synchronization.

## 2. Hinted Handoff: Storing Missed Writes

### What Is a Hint?

A **hint** is a temporary record describing a mutation intended for a replica that failed to receive a write. When the coordinator cannot deliver the mutation to that replica, Cassandra **may** store a hint (if the feature is enabled and configuration limits are met). When the replica returns, surviving hints can be **replayed** to deliver the missed mutations.

Typical flow:

1. Client sends a write for partition `K`; coordinator identifies `A`, `B`, `C` as replicas.
2. `A` and `B` write successfully; `C` is unreachable.
3. Cassandra may store a hint targeting `C`; the request returns success if the consistency level is satisfied—here `LOCAL_QUORUM`.
4. When `C` comes back online and can accept traffic, the system replays eligible hints.
5. `C` applies mutations following Cassandra's data/timestamp rules, converging toward the other replicas.

```mermaid
sequenceDiagram
    participant App as Spring application
    participant Q as Coordinator
    participant A as Replica A
    participant B as Replica B
    participant C as Replica C (failing)
    App->>Q: UPDATE customer K (LOCAL_QUORUM)
    Q->>A: Mutation v2
    Q->>B: Mutation v2
    Q--xC: Failed to deliver mutation
    A-->>Q: ACK
    B-->>Q: ACK
    Note over Q: May store hint for C
    Q-->>App: Success: 2/3 ACKs
    Note over C: C comes back online
    Q-->>C: Replay hint when eligible
    Note over C: Apply mutation by timestamp
```

**Key point:** Hinted handoff is an aid for recovering from **short-term outages**, not an infinitely durable write log. Not every failed or timed-out write guarantees a hint is created, stored, or successfully replayed.

### Operational Limits to Understand

- Hints are retained for a **configurable time window**, typically controlled via `max_hint_window` in `cassandra.yaml`. If a replica stays down too long, Cassandra may stop storing new hints for it; missed mutations will then require other repair mechanisms.
- The system may throttle/disable hinted handoff, exclude certain DCs, or lack disk/memory resources to store hints; exact behavior depends on cluster version and configuration.
- Hints do not replace **replication factor**, **backups**, or **anti-entropy repair**; nor does a hint prove the target replica has caught up when the client receives an ACK.
- During replay, the system still applies value/timestamp reconciliation and tombstones; a hint never blindly "overwrites newer data with old data."
- Hints and consistency levels are independent concepts. For example, `LOCAL_QUORUM` still **fails** if fewer than two replicas acknowledge, even if the coordinator stored a hint. Consistency level `ANY` can accept a write based on a hint in some cases, at the cost of very weak read visibility; `ANY` does not apply to reads.

### When Is Hinted Handoff Useful?

A replica restarting a few minutes after maintenance or a brief network blip has a good chance of catching up missed mutations via hints. Conversely, a node absent for days, suffering disk data loss, or removed/replaced requires proper recovery/repair procedures. **Never build a recovery strategy relying solely on hint replay.**

## 3. Read Repair: Detecting Divergence on Reads

**Read repair** resolves replica discrepancies while serving **read queries**. During a read contacting multiple replicas, Cassandra can compare data payloads or **digests** (content checksums) across responses. If a mismatch is detected, the coordinator fetches the necessary data to reconcile the result and sends corrective mutations to stale replicas when appropriate.

Continuing the scenario above:

1. `C` is back online but still holds `basic` (v1).
2. The application reads partition `K` at `LOCAL_QUORUM`; the coordinator may contact `B` (v2) and `C` (v1).
3. Comparing responses detects a disagreement; Cassandra selects the valid data using reconciliation rules (including timestamps/tombstones).
4. The client receives the value satisfying the requested consistency; under blocking read repair modes, updating the stale replica is part of completing the read.

```mermaid
flowchart LR
    R["Read K at LOCAL_QUORUM"] --> Q["Coordinator compares responses/digests"]
    B["Replica B: v2"] --> Q
    C["Replica C: v1"] --> Q
    Q -->|"Mismatch detected"| V["Reconcile, select authoritative version"]
    V -->|"Read repair when triggered"| C
    V --> OUT["Return result to client"]
```

### How Do Reads at `ONE` and `QUORUM` Differ?

- With `ONE` or `LOCAL_ONE`, a normal query may contact only one replica. If that replica is stale, the application can read stale data; **never assume** every `ONE` query compares replicas to fix divergence.
- With `QUORUM` or `LOCAL_QUORUM`, multiple replica responses are evaluated, raising the chance of catching inconsistencies within the queried replica set. With RF = 3 in a single DC, `LOCAL_QUORUM` writes and `LOCAL_QUORUM` reads each require two replicas, so their response sets overlap (`2 + 2 > 3`).
- Quorum overlap supports read/write consistency within its guarantees; **it does not mean general linearizability**, nor does it automatically eliminate concurrent write conflicts, timestamp issues, or cross-DC failover edge cases.

### `read_repair = 'BLOCKING'` and `'NONE'`

In **Apache Cassandra 4.x and later**, the `read_repair` table option controls read repair behavior:

```sql
-- Example for Cassandra 4.x+; keyspace name is illustrative only.
CREATE TABLE commerce.customer_status (
    customer_id uuid PRIMARY KEY,
    membership text,
    updated_at timestamp
) WITH read_repair = 'BLOCKING';
```

| Value | Core Meaning | Trade-offs to Consider |
| --- | --- | --- |
| `BLOCKING` | When read repair is triggered, the coordinator waits for the required repair confirmations before finishing the read. | Supports **monotonic quorum reads**, though it can increase read latency when replicas diverge. |
| `NONE` | Does not perform blocking read repair on the read path. | Preserves partition-level write atomicity for certain batch write patterns, but forfeits monotonic quorum reads from blocking read repair. |

In Cassandra 4.x, `BLOCKING` is the default. Older Cassandra versions used different read-repair options/mechanics; do not apply this property blindly across every version.

**Advanced trade-off:** If a batch updates multiple rows within the *same partition*, a query reading only a subset of rows under `BLOCKING` may repair the read slice first while another part of the partition remains behind; this is why Cassandra allows prioritizing **partition-level write atomicity** via `NONE` in specific workloads. That choice should be grounded in data semantics and application requirements—never switch to `NONE` by default just to avoid latency.

**Limitation of read repair:** it only touches data that reads actually hit and detect discrepancies on. A cold partition rarely accessed by reads might never be repaired by read traffic alone. Therefore, **read repair does not replace anti-entropy repair**.

## 4. Anti-Entropy Repair: Proactively Reconciling Data Across Replicas

**Anti-entropy repair** is a **proactive** data reconciliation process across replicas sharing ownership of token ranges. Instead of waiting for an application read to hit a specific partition, repair operates over a chosen data scope, identifies differences, and synchronizes them.

Conceptually:

1. Identify the keyspace, tables, and token ranges to repair.
2. Participating nodes validate data for the same range, typically using comparison structures like **Merkle trees** to pinpoint divergent segments.
3. Data versions and tombstones are compared under Cassandra's reconciliation rules.
4. Missing or divergent data is synchronized by transferring data between replicas (**streaming** within repair).
5. Completion is recorded; operators monitor outcomes, errors, and ensure every needed range was covered.

```mermaid
flowchart TD
    S["Start repair for token range"] --> M["Compare replicas using Merkle tree / relevant data"]
    M --> D{"Any discrepancy?"}
    D -->|"No"| OK["Range consistent per repair session"]
    D -->|"Yes"| T["Synchronize divergent data"]
    T --> F["Complete and record result"]
```

Repair incurs significant **CPU, disk I/O, network, and time** costs, especially on large datasets or with many participating replicas. On multi-DC clusters, weigh inter-DC bandwidth and repair scope to avoid overly impacting live traffic.

### Full Repair vs. Incremental Repair

| Mode | Conceptual Scope | When to Consider |
| --- | --- | --- |
| **Full repair** | Reconciles all data in the selected range, not limited to data marked unrepaired. | When a comprehensive sweep or recovery from serious divergence is needed; typically heavier on resources. |
| **Incremental repair** | Tracks repaired/unrepaired state on SSTables and repair sessions to avoid re-checking already-repaired data in future runs. | Reduces repeated work, but requires consistent operation, monitoring failed sessions, and understanding version-specific mechanics. |

Incremental repair implementation has changed across Cassandra releases. Never mix full/incremental repair casually, wipe repair state, or alter repair schedules without checking documentation for your exact cluster version.

### Operational Command Example

```bash
# Check healthy nodes/racks/DCs before running repair.
nodetool status

# Example full repair of table customer_status in keyspace commerce.
# Run only per operational schedule, monitoring load and token range scope.
nodetool repair --full commerce customer_status
```

The command above **does not mean** running it once on any node repairs every range across the entire cluster. Actual scope depends on the executing node, token ranges, DCs, and flags passed. Covering the whole cluster requires a **repair schedule across all ranges/nodes**, avoiding redundant work and verifying successful sessions. In production, rely on scheduling/monitoring tools and runbooks tailored to your Cassandra version.

## 5. Tombstones and `gc_grace_seconds`: Why Does Repair Have a Deadline?

In Cassandra, a `DELETE` or expired TTL write does not immediately purge records from every SSTable. Cassandra can write a **tombstone** marking data as deleted. Tombstones are retained for a period so replicas that were offline learn that older data is **no longer valid**.

Each table has a `gc_grace_seconds` setting (commonly defaulting to **864,000 seconds = 10 days** in many versions). Once the grace period passes and cleanup conditions are met, compaction may drop the tombstone.

**Dangerous scenario:**

1. `A` and `B` receive the tombstone deleting `customer_id = K`; `C` is down and still holds the old record.
2. `C` stays offline long enough to miss hints and has not been synced by repair.
3. On the remaining replicas, the tombstone becomes eligible for eviction after the grace period.
4. `C` rejoins with its old value; without any tombstone left to suppress it, deleted data can **reappear** (*zombie data*).

To mitigate this risk, ensure **all relevant replicas/token ranges are repaired frequently enough** relative to `gc_grace_seconds` and node uptime. If a replica stays disconnected longer than the grace period, do not casually rejoin it and wait for hints; it may require rebuild/replace workflows per your Cassandra version's recovery runbook.

Never lower `gc_grace_seconds` arbitrarily to save disk space: this parameter is tied directly to delete correctness. Conversely, raising it extends tombstone retention and can hurt read and compaction performance. Tuning it requires evaluating data volume, TTLs, repair schedules, and outage tolerances.

## 6. Comparing the Three Mechanisms

| Perspective | Hinted handoff | Read repair | Anti-entropy repair |
| --- | --- | --- | --- |
| **Trigger** | During/after a write when a replica misses a mutation and a hint is accepted. | During a read with enough info to detect replica mismatch. | Triggered/scheduled repair operations. |
| **Scope** | Mutations with stored hints for target replicas. | Data touched by the read request. | Data in the selected token ranges/tables. |
| **Requires application reads?** | No. | Yes. | No. |
| **Failure addressed** | Short disconnections, a few missed writes. | Discrepancies encountered on the read path. | Persistent divergence, including cold data or missed hints. |
| **Limitations** | Hint window, resources, and replay state. | Does not scan the whole cluster; can add latency. | Resource-intensive; must cover ranges and finish on schedule. |
| **Replaces backups?** | No. | No. | No. |

These three mechanisms **complement each other**; none alone guarantees all copies stay instantaneously identical. Requests still need appropriate consistency levels, and maintenance still requires scheduled repairs and monitoring.

## 7. Connecting Spring Data Cassandra and Application Design

Spring Data Cassandra implements entity mapping, repositories, and `CassandraTemplate` atop the **Java driver**. Hints and repairs run inside the **Cassandra cluster**; a Spring application does not need (and should not build) retry loops reading/writing the same row repeatedly just to repair replicas.

Even so, application-side decisions shape how divergence is observed:

- **Read/write consistency levels:** `LOCAL_ONE` may lower latency at higher risk of reading lagging replicas; `LOCAL_QUORUM` fits cases needing overlap between read and write replica sets within a DC.
- **Local datacenter:** the driver should configure the preferred DC accurately to avoid unnecessary cross-DC hops.
- **Query-driven table design:** ensure explicit partition keys; read repair only fixes queried data, so keyless queries are not a valid way to "scan-heal" an entire table.
- **Paging:** when paging through results, replica state can change between pages; paging state does not create a multi-request snapshot.
- **Timeouts/retries:** a timeout does not prove a write failed; the coordinator or some replicas may have already persisted the data. For non-idempotent flows, design retries carefully to avoid duplicate business effects.

Spring Boot 3.x example connecting to the local DC:

```yaml
spring:
  cassandra:
    contact-points: 10.1.0.11:9042,10.1.0.12:9042
    local-datacenter: dc1
    keyspace-name: commerce
```

Example driver-level CQL call setting consistency per request (depending on project policy, defaults can be set via a driver profile):

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.UUID;

public void loadStatus(CqlSession session, UUID customerId) {
    SimpleStatement query = SimpleStatement.builder(
            "SELECT membership FROM commerce.customer_status WHERE customer_id = ?")
        .addPositionalValue(customerId)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .build();

    session.execute(query);
}
```

This is a **Java driver** example underneath Spring Data to illustrate per-request consistency. In real application code, `CassandraRepository` or `CassandraTemplate` can still be the primary API; consistency should be configured via driver settings or query mechanisms suited to your Spring Data version.

### Operational Checklist When Seeing "Fresh Then Stale" Data

1. **Verify RF/CL:** how many replicas does the keyspace maintain per DC, and which consistency level are requests actually using?
2. **Inspect topology:** are all read/write nodes `Up/Normal`, has any node recently rejoined, or was one disconnected for a long period?
3. **Assess hints:** did a replica miss writes, and did its downtime exceed the hint window?
4. **Assess read repair:** are requests contacting enough replicas to catch mismatches, and is the table on `BLOCKING` or `NONE` (if supported by your version)?
5. **Assess anti-entropy repair:** are all ranges covered on schedule, did recent repair sessions succeed or fail, and how close is the gap to `gc_grace_seconds`?
6. **Review the application:** partition keys, timestamps, TTLs, retries, and latency can make data appear erratic even when replicas behave as designed.

Monitor metrics covering read/write latency, hint backlog/replay, node status, repair failures, and I/O. Exact metric names and command syntax vary across Cassandra versions and monitoring stacks, so check documentation for your running cluster.

## 8. Scenario Exercise

**Context:** Cluster `dc1` has RF = 3. At 10:00, node `C` loses network connectivity. At 10:02, a client writes status `premium` at `LOCAL_QUORUM`; `A` and `B` ACK. At 10:05, `C` reconnects without having received all mutations yet. At 10:06, another client reads the customer's status. Two days later, the system still holds millions of rarely read partitions.

**Questions:**

1. Why can the 10:02 write succeed even though `C` did not update?
2. If the 10:06 read at `LOCAL_ONE` hits `C`, what can happen?
3. If reading at `LOCAL_QUORUM` across `B` and `C`, what role does read repair play?
4. Are hints enough to guarantee all cold partitions are consistent after two days?
5. If those partitions contain deleted data, which setting deserves special attention?

**Suggested answers:** (1) Because RF = 3 and `LOCAL_QUORUM` needs two ACKs in the DC. (2) It may return `basic` if `C` still holds stale data. (3) It can detect the mismatch, reconcile timestamps/tombstones, and repair `C` per read-repair settings. (4) No; an anti-entropy repair schedule covering all ranges is required. (5) `gc_grace_seconds`, the repair schedule, and recovery procedures for prolonged offline replicas.

When working with Cassandra through Spring Data, remember: **hints target short-term missed-write recovery; read repair fixes discrepancies discovered on reads; anti-entropy repair proactively reconciles replica data**. Combining all three with proper partition keys, suitable consistency, and maintenance schedules forms the foundation of a reliable distributed data system.
