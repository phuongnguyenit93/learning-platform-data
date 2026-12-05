# Reading from Replicas, Repairing Discrepancies, and the Impact of Repair

> **Chapter:** Consistency  
> **Technologies:** Apache Cassandra, CQL, Spring Data Cassandra, `CassandraRepository`, `CassandraTemplate`, and the Java driver.  
> **Focus:** how the coordinator reads data from replicas, detects digest mismatches, performs reconciliation and read repair; distinguishing read repair from anti-entropy repair, while evaluating consistency, cost, tombstones, TTL, and operational impact.

## 1. Scenario: same device, yet two reads return two values

An IoT platform stores device state across three replicas in the same datacenter:

~~~text
Replication factor (RF) = 3

Replica A: battery_percent = 68
Replica B: battery_percent = 68
Replica C: battery_percent = 72  (has not received the new write)
~~~

The application just wrote battery value `68`, yet some subsequent GET requests still return `72`. The cause may lie in which replica was chosen, consistency level, a replica missing the mutation, a write that timed out after a partial write, or a synchronization issue.

Questions to answer:

1. How many replicas can the coordinator query per read?
2. If results from replicas differ, which data does Cassandra choose?
3. Does **read repair** fix every replica, and does it slow down GETs?
4. How does **anti-entropy repair** using Merkle trees differ from read repair?
5. When data was deleted via TTL/tombstone, can mistimed discrepancy repair cause old data to reappear?

In Spring Data Cassandra, repositories, templates, and the driver only provide APIs to execute queries. It is the **Cassandra server, replication strategy, and consistency policy** that decide which replicas are read and repaired.

## 2. Learning objectives

After reading this lesson, you will be able to:

- Distinguish **replica**, **coordinator**, **partition key**, **RF**, **CL**, **full read**, and **digest read**.
- Explain why `LOCAL_ONE` can observe older values than `LOCAL_QUORUM`.
- Describe digest mismatch, reconciliation by mutation timestamp/tombstone, and read repair.
- Compare `read_repair = 'BLOCKING'` and `'NONE'` since Cassandra 4.0 along with the trade-off between monotonic quorum reads and partition-level write atomicity.
- Distinguish **read repair**, **hinted handoff**, and **anti-entropy repair**.
- Explain how incremental/full repair compares token ranges via Merkle trees and synchronizes data via streaming.
- Understand the relationship among repair interval, `gc_grace_seconds`, TTL, and zombie data.
- Set appropriate CL in Spring Data repositories/Java driver and build tests on a multi-replica cluster.
- Propose ways to monitor repair without overloading the cluster.

**Key takeaway:** a successful read does not prove the entire cluster is synchronized, and a scheduled repair job does not prove it completed across every token range.

## 3. Example schema and where data is replicated

Suppose there are three nodes in datacenter `dc1`. The keyspace below is only a sample; run it only if your cluster has a matching topology:

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS telemetry.device_state_by_id (
    tenant_id       uuid,
    device_id       uuid,
    battery_percent int,
    firmware        text,
    updated_at      timestamp,
    PRIMARY KEY ((tenant_id), device_id)
);
~~~

Datacenter names must match the real server. `NetworkTopologyStrategy` distributes replicas across configured datacenters; `RF=3` means the relevant data is replicated across three replicas in that datacenter in this example.

For the table above:

- `tenant_id` is the partition key.
- `device_id` is the clustering column, locating a row within the tenant's partition.
- Columns `battery_percent`, `firmware`, and `updated_at` hold row data.

This is a **simple model to explain replication**. For a tenant with millions of devices, partitioning solely by `tenant_id` can grow huge. Production must design partition keys around access patterns and realistic partition sizes rather than copying demo schemas unconditionally.

Query reading one row:

~~~sql
SELECT battery_percent, firmware, updated_at
FROM telemetry.device_state_by_id
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222;
~~~

Whether the API uses `findById`, `@Query`, or `CqlSession`, Cassandra routes the query by partition key and executes the read at the configured CL.

## 4. Replicas are not necessarily identical at every moment

During a normal write, the coordinator sends the mutation to the relevant replicas. However, distributed systems encounter situations such as:

- A node goes temporarily offline or loses connectivity.
- One replica receives a mutation while another has not received it yet.
- A write request times out after a subset of replicas wrote.
- Hints are no longer retained or have not yet been replayed.
- A node recovers after prolonged downtime.
- Updates/deletes/TTLs leave some replicas with newer cells/tombstones.
- Data is lost or corrupted on one node and needs resynchronization.
- Concurrent writers write cells with different mutation timestamps.

Cassandra uses multiple mechanisms to help replicas converge: read repair on reads, hinted handoff for missed writes, and anti-entropy repair across token ranges.

The key question is not "do replicas ever diverge?" but **how fresh the user needs data to be, and whether the system has mechanisms and monitoring to fix prolonged divergence**.

## 5. Consistency level: one, quorum, and all replicas

With RF=3 in the same datacenter:

| CL | Responses required in example | Operational meaning |
| --- | --- | --- |
| `ONE` | 1 replica | Fewer replicas involved; risk of stale reads |
| `LOCAL_ONE` | 1 local replica | Reads in the datacenter near the application |
| `TWO` | 2 replicas | Explicit count |
| `QUORUM` | 2 replicas | Majority of the replica set under QUORUM scope |
| `LOCAL_QUORUM` | 2/3 local replicas | Majority within the local datacenter |
| `ALL` | All 3 | Difficult to satisfy when one replica fails or slows down |

Quorum for RF=3:

~~~text
quorum = floor(RF / 2) + 1
       = floor(3 / 2) + 1
       = 2
~~~

With `LOCAL_QUORUM` write and `LOCAL_QUORUM` read, both operations require two local replicas to acknowledge. Under stable RF, without conflicting concurrent writes, and with properly managed timestamps:

~~~text
W + R > RF

W=2, R=2, RF=3
2 + 2 = 4 > 3
~~~

The read replica set and the write-acknowledging replica set share at least one overlapping replica. This supports reading a write that completed at quorum.

**Warning:** the overlap formula does not turn Cassandra into a SQL transaction. With multiple datacenters, `QUORUM` and `LOCAL_QUORUM` have different scopes; a timed-out write may have applied partially; timestamps/tombstones and concurrent writes must still be analyzed.

## 6. Coordinator, full-data read, and digest read

A GET request at a CL requiring multiple replicas typically follows this simplified flow:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Coord as Coordinator
    participant A as Replica A
    participant B as Replica B
    App->>Coord: SELECT, CL=LOCAL_QUORUM
    Coord->>A: Full-data read
    Coord->>B: Digest read
    A-->>Coord: Row data
    B-->>Coord: Digest/hash
    Note over Coord: Compare hashes
    Coord-->>App: Return data if matched and CL satisfied
~~~

In a normal read path, the coordinator requests **full data** from one replica and digests from the other replicas to compare without transmitting full data multiple times. It computes the digest of the full data and compares it with the returned digests.

If digests match, the coordinator can return the result once CL is met. If digests differ, it fetches additional full data, reconciles, and may perform read repair.

Depending on Cassandra version, dynamic snitch, speculative retry, and topology, the coordinator may contact different replicas. The diagram depicts the core mechanism, not a guaranteed RPC sequence across all clusters.

At `ONE`/`LOCAL_ONE`, a single replica returning full data satisfies CL; ordinarily no extra digests are fetched for comparison, so a `ONE` read does not automatically detect divergence across all replicas.

## 7. Digest mismatch and reconciliation

Suppose two replicas return differing states:

~~~text
Replica A:
  battery_percent = 68, write timestamp t2
  firmware        = 1.2.3, write timestamp t1

Replica B:
  battery_percent = 72, write timestamp t1
  firmware        = 1.2.4, write timestamp t3

t3 > t2 > t1
~~~

The coordinator does not simply pick the entire row from "the newest node." Cassandra reconciles data by mutation/cell timestamps, tombstones, TTLs, and conflict-resolution rules.

Merged result in this example:

~~~text
battery_percent = 68   (t2 beats t1)
firmware        = 1.2.4 (t3 beats t1)
~~~

A tombstone with an appropriate timestamp can beat an older value. You cannot conclude "the node with more columns is right" or "the last replica to answer has the latest value."

**Distinguish domain `updated_at` from Cassandra writetime:** an application-stored timestamp column does not resolve cell conflicts. If clients set custom write timestamps, clock skew or inconsistent timestamp policies can cause values to converge differently than users expect.

## 8. Read repair: fixing replicas during reads

When digests mismatch, the coordinator can request full data from the other replica, compare versions, and send mutations to repair lagging copies within the scope of the query.

~~~mermaid
sequenceDiagram
    participant App as Client
    participant Coord as Coordinator
    participant A as A (battery=68)
    participant B as B (battery=72)
    App->>Coord: SELECT, LOCAL_QUORUM
    Coord->>A: Full-data read
    Coord->>B: Digest read
    A-->>Coord: battery=68
    B-->>Coord: Different digest
    Coord->>B: Full-data read
    B-->>Coord: battery=72
    Note over Coord: Reconcile by timestamp
    Coord->>B: Repair mutation battery=68
    B-->>Coord: Ack
    Coord-->>App: battery=68
~~~

In `BLOCKING` mode in Cassandra 4.0+, read repair executes in the foreground and the read waits for sufficient repair acknowledgments per CL before returning the result.

However, repairing through a single read has **limited scope**:

- Only replicas queried/contacted per the request and repair mechanism have a chance to be repaired.
- Only the rows/cells touched by that query are examined.
- Replica C, which did not participate in the read quorum, may still hold an older copy.
- Partitions that are never read are never repaired this way.

Read repair improves convergence for **hot, actively read data**, but does not replace cluster-wide anti-entropy repair.

## 9. Why can LOCAL_ONE return stale data?

Suppose:

~~~text
Replica A: 68
Replica B: 68
Replica C: 72

GET #1 at LOCAL_ONE picks A -> 68
GET #2 at LOCAL_ONE picks C -> 72
~~~

Two GETs can look as if data "reverted" to an older value, because only one replica is needed to answer and there is no digest comparison across replicas in a normal read.

This does **not** mean `LOCAL_ONE` is always stale. A healthy cluster may have all replicas synchronized and returning identical results. The issue is that the consistency level does not require verifying multiple replicas on a read, so the API must not promise freshness it does not guarantee.

Freshness-tolerant data can use `LOCAL_ONE` to cut cost/latency. For workflows needing confirmation of a just-completed write before proceeding, choose read/write CLs matching requirements and test latency/availability.

## 10. Table option read_repair: BLOCKING and NONE

Starting in **Apache Cassandra 4.0**, the `read_repair` table option has two key values:

| Mode | Mechanism | Property provided | Trade-off |
| --- | --- | --- | --- |
| `BLOCKING` | When read repair triggers, the coordinator waits for repair writes to reach CL before returning | **Monotonic quorum reads** | Reads can slow down when replicas diverge or lag; does not preserve partition-level write atomicity in the documented scenario |
| `NONE` | Coordinator reconciles versions to return the result without issuing repair mutations for that read | **Partition-level write atomicity** per documentation | Does not provide monotonic quorum reads in the same sense |

Per Cassandra 4.x/5.x documentation, `BLOCKING` is the default. Cassandra 3.x had older read-repair behavior and configuration—**do not** apply 4.x table options to 3.x without checking version compatibility.

Schema example:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.read_repair_demo (
    id uuid PRIMARY KEY,
    status text
) WITH read_repair = 'BLOCKING';
~~~

Example changing policy after evaluation (only in authorized environments):

~~~sql
ALTER TABLE telemetry.read_repair_demo
WITH read_repair = 'NONE';
~~~

Do not bulk-switch tables to `NONE` just to make p99 look nicer. That changes consistency properties the application may rely on.

## 11. Monotonic quorum reads: two reads do not go "backward" in the protected scenario

Example:

~~~text
RF=3. A, B, C initially all hold v1.

Write v2 times out:
  A received v2
  B and C still hold v1

Read quorum #1 picks A and B:
  Digest mismatch.
  Reconciles to v2.
  With BLOCKING, read repair pushes v2 to B to meet quorum.
  Client observes v2.

Read quorum #2 picks B and C:
  B already has v2.
  In this scenario, the client does not revert to v1.
~~~

This is the meaning of monotonic quorum reads described in the documentation. With `read_repair='NONE'`, the coordinator could return v2 on Read #1 without repairing B; the next read hitting B+C could return v1 in some situations.

Monotonic quorum reads **do not equal full linearizability**. New concurrent writes, unusual client timestamps, or multiple partitions still require separate handling.

## 12. Atomicity when writing multiple rows in one partition

Cassandra aims to provide partition-level write atomicity for certain mutation/batch types. However, read repair only acts on the data **being SELECTed**.

Suppose a mutation/batch modifies two clustering rows in the same partition:

~~~sql
BEGIN UNLOGGED BATCH
  INSERT INTO telemetry.events_by_device_day
    (tenant_id, device_id, event_day, event_time, event_id, event_type)
  VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11-25', '2026-11-25T08:00:00Z',
    33333333-3333-4333-8333-333333333333, 'STARTED'
  );
  INSERT INTO telemetry.events_by_device_day
    (tenant_id, device_id, event_day, event_time, event_id, event_type)
  VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11-25', '2026-11-25T08:01:00Z',
    44444444-4444-4444-8444-444444444444, 'COMPLETED'
  );
APPLY BATCH;
~~~

If the write propagated incompletely across replicas and a read queries only one clustering row, blocking read repair can repair the read row without repairing the other row. Per Cassandra documentation, that creates a trade-off between monotonic quorum reads and partition-level write atomicity.

`NONE` is used when the application must preserve write atomicity in this context. It **is not a tool for multi-partition/multi-table transactions**; a Cassandra batch is not equivalent to a SQL transaction.

## 13. How does read repair differ from anti-entropy repair?

| Criterion | Read repair | Anti-entropy repair |
| --- | --- | --- |
| Trigger | A read query encounters differing replicas | Scheduled/auto-repair or operator invocation |
| Scope | Replicas and rows/cells along the read path | Token ranges, across many partitions |
| Comparison method | Read digests/full data | Merkle trees over the repaired data |
| Repair method | Mutation sent to participating replicas needing repair | Streaming/reconciling differing data between replicas |
| Cost | Adds read latency when blocking | CPU, disk I/O, network, compaction during repair |
| Covers cold data? | No, unless read | Yes, when the corresponding range is repaired |
| Replace each other? | No | No |

A dashboard reading a hot partition every minute helps repair touched portions of data, yet never touches millions of cold partitions. Thus, **recent successful reads do not mean all replicas are consistent**.

## 14. Anti-entropy repair: Merkle trees and streaming

Anti-entropy repair is the process of comparing data across replicas owning the same token ranges:

~~~mermaid
flowchart TD
    A["Schedule repair for node/keyspace/token ranges"] --> B["Replicas build Merkle trees"]
    B --> C{"Hashes show mismatch?"}
    C -->|No| D["Range needs no further sync"]
    C -->|Yes| E["Identify diverged data ranges"]
    E --> F["Stream data needing sync"]
    F --> G["Update replicas in repair scope"]
    D --> H["Record results/metrics"]
    G --> H
~~~

A **Merkle tree** is a hierarchical hash structure used to pinpoint differing data ranges without transferring every row just to compare. Cassandra then streams only the needed differences.

Repair consumes resources because it reads data/SSTables, hashes, transfers data, writes data, and can trigger compaction. Although it runs online, schedule it so nodes are not overloaded or starved of I/O for live API traffic.

**A successful repair of one token range does not guarantee all token ranges and all datacenters were checked.** Orchestration and tracking of completed coverage are required.

## 15. Hinted handoff is best-effort, not a replacement for repair

When replica C is offline during a write:

~~~text
Client -> Coordinator
            |-> A: write succeeded
            |-> B: write succeeded
            |-> C: unreachable
~~~

With RF=3 and write CL `LOCAL_QUORUM`, A+B satisfy acknowledgment. Cassandra has **hinted handoff**: a node can retain hint data for mutations C missed and attempt replay when C returns.

However, hints have time and capacity limits, may not be recorded or replayed completely, and never scan all data to fix long-standing divergence.

Therefore:

- Hints help close consistency gaps after brief outages.
- Read repair fixes discrepancies encountered along read paths.
- Anti-entropy repair synchronizes data across token ranges, including rarely or never read partitions.

**Never write a runbook saying "hints are enabled so repair is unnecessary."** Monitor hint delivery and still maintain an appropriate repair schedule.

## 16. Incremental repair and full repair

Apache Cassandra has two main repair modes:

| Repair type | Data compared | Advantage | Limitation |
| --- | --- | --- | --- |
| **Incremental** | Data not yet marked repaired since the last incremental repair | Cuts workload when run regularly | Does not re-verify all data already marked repaired |
| **Full** | All data in the selected token ranges | Detects discrepancies even in older data | Typically higher CPU/I/O/network and duration |

Example commands for authorized environments only:

~~~bash
# Incremental repair (default in modern versions):
nodetool repair telemetry

# Full repair:
nodetool repair --full telemetry
~~~

An incremental repair can finish quickly because it handles newer data, yet that does not prove old already-repaired SSTables have no corruption or loss. Periodic full repairs still matter depending on workload and policy.

**Do not run commands in production solely from lesson examples.** Operators must verify version, topology, storage, concurrency, and maintenance windows.

## 17. nodetool repair on one node is not cluster-wide repair

Running repair on one node processes token ranges owned/replicated by that node per the flags used. It **does not automatically repair all token ranges across all datacenters**.

Example with `-pr`/`--partitioner-range`:

~~~bash
# Only primary ranges of the target node:
nodetool repair -pr telemetry

# Full repair on the node's primary ranges:
nodetool repair --full -pr telemetry
~~~

A cluster-wide repair plan coordinates `-pr` across each required node/DC to avoid duplicate work while covering all ranges. Consult official docs for your exact version, especially regarding incremental repair, transient replication, or auto-repair features.

Never just check "does a weekly repair cron run?"—verify **which nodes, token ranges, keyspaces/tables, and whether runs actually succeeded**.

## 18. Preview, validate, and metrics in repair

Depending on the Cassandra version, `nodetool repair` provides options such as:

~~~bash
# Build/compare Merkle trees to estimate streaming
# without actually streaming data:
nodetool repair --preview telemetry

# Validate consistency of already-repaired data
# within supported feature scope:
nodetool repair --validate telemetry
~~~

Do not treat preview as an exact measurement of runtime or actual bytes streamed. Validation has its own check scope and does not replace full repair when resolving older data divergence.

Important metric groups:

- Repair sessions and token ranges: completed, pending, failed, retried.
- Merkle tree generation time, streaming bytes, and network throughput.
- CPU, disk IOPS, read/write latency, and disk headroom.
- Pending compactions and SSTables per partition.
- p50/p95/p99 of online traffic during repair windows.
- Node unavailable events, dropped requests, and timeouts.
- Timestamp of the **most recent successful repair** across required scopes.

If repairs stall or fail, have a runbook to stop/retry within proper scope rather than spawning even more concurrent repair sessions.

## 19. Tombstones and the risk of deleted data reappearing

Cassandra does not immediately erase data on all replicas upon `DELETE`. It writes a **tombstone** so replicas that missed the delete can still reconcile later.

Suppose:

~~~text
Initially:
  A: firmware=1.2.3
  B: firmware=1.2.3
  C: firmware=1.2.3

C goes offline, client deletes firmware:
  A: DELETE tombstone at t2
  B: DELETE tombstone at t2
  C: old value at t1
~~~

If C returns soon enough, hints/repair propagate the tombstone to C. Yet if A and B have already **purged the tombstone** while C still holds the old value, a later repair risks bringing the old value back: **zombie data / tombstone resurrection**.

That is why `gc_grace_seconds` and anti-entropy repair schedules must be evaluated **together**. Do not lower tombstone retention just to save disk space while ignoring long-offline nodes.

## 20. gc_grace_seconds and tombstone cleanup conditions

Cassandra has the `gc_grace_seconds` table option. Documentation commonly notes a default of **864,000 seconds (10 days)**.

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.retention_demo (
    device_id uuid PRIMARY KEY,
    description text
) WITH gc_grace_seconds = 864000;
~~~

The grace period protects deletion records during windows when a replica might be absent. Once grace expires, tombstones **become eligible** for cleanup if compaction and safety conditions are met; deletion markers do not vanish at second 864,001 on the dot.

Risk timeline example:

~~~text
Day 0: C goes offline
Day 1: DELETE recorded on A/B, C keeps old data
Days 2-9: Token range not fully repaired
Day 11+: Tombstones on A/B become eligible for purge
Day 12: C comes back; old data risks reappearing
~~~

Repair guidance recommends repairing at least often enough so **the grace period never expires on unsynchronized data**. Exact schedules depend on RF, maximum downtime, compaction strategy, operational capacity, and admin exceptions.

Do not apply advice like "set `gc_grace_seconds=0` to cut tombstones" in production without thorough analysis. Special workloads may use different policies, but that is an advanced operational decision.

## 21. TTL does not mean data vanishes immediately from SSTables

Example event expiring after seven days:

~~~sql
INSERT INTO telemetry.events_by_device_day (
    tenant_id, device_id, event_day,
    event_time, event_id, event_type
) VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11-25',
    '2026-11-25T08:00:00Z',
    33333333-3333-4333-8333-333333333333,
    'TEMPERATURE'
) USING TTL 604800;
~~~

Once TTL expires, data is considered no longer live; Cassandra must process expired data/tombstones in storage and compaction. Do not expect every byte to be physically erased at exactly 7 days.

Separate clearly:

| Concept | Purpose |
| --- | --- |
| **TTL** | Defines the time-to-live of written data |
| **Tombstone** | Marks deleted/expired data per Cassandra semantics |
| **gc_grace_seconds** | Preserves delete synchronization across a grace window |
| **Compaction** | Merges SSTables and can purge eligible expired data |
| **Repair** | Synchronizes replicas across token ranges |

For time-series data with frequent TTLs, `TimeWindowCompactionStrategy` can be evaluated per workload, though it does not replace repair or tombstone-protection policies.

## 22. Why do read repair and repair jobs raise latency?

Both kinds of repair consume resources:

| Activity | Primary cost | Symptom |
| --- | --- | --- |
| Full-data read | SSTable reads, network payload | Higher latency when a replica lags |
| Digest read | Hashing/CPU and network | Minor overhead to compare versions |
| Digest mismatch | Extra full-data fetch, reconciliation | Occasional unusually slow requests |
| Blocking read repair | Repair mutation + waiting for ACKs | Higher p99 when replicas are unstable |
| Merkle tree build | Reading data, hashing/CPU | Competes with online reads for resources |
| Repair data streaming | Network, disk I/O | Higher load and compaction backlog |
| Multiple concurrent repair sessions | CPU, disk, network, threads | Timeouts/retries and stretched completion times |

When p99 spikes, do not immediately blame "repair": a query missing its partition key, heavy tombstone scans, packet loss, or a hot partition can look identical. Cross-check query IDs, read CL, read-repair events/tracing, streaming metrics, and compaction timing.

Do not disable anti-entropy repair indefinitely just to lower load. Tune schedules, concurrency, scope, and I/O budgets via observable runbooks.

## 23. Configuring consistency in Spring Data Cassandra

With a repository:

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceStateRepository
        extends CassandraRepository<DeviceState, DeviceStateKey> {
}
~~~

`DeviceState` and `DeviceStateKey` must be defined with `@Table`, `@PrimaryKeyClass`, and `@PrimaryKeyColumn` matching the schema in section 3.

To specify consistency on a query method:

~~~java
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.repository.Consistency;
import org.springframework.data.cassandra.repository.Query;

public interface DeviceStateRepository
        extends CassandraRepository<DeviceState, DeviceStateKey> {

    @Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)
    @Query("SELECT * FROM device_state_by_id "
         + "WHERE tenant_id = ?0 AND device_id = ?1")
    DeviceState findAtLocalQuorum(UUID tenantId, UUID deviceId);
}
~~~

This annotation applies to **that specific method**. Do not infer from it that inherited `save` or `findById` also automatically use `LOCAL_QUORUM`. If uniform consistency is needed across reads and writes, inspect driver, repository, template, and per-operation policies.

Similarly, replacing `@Query` with `CassandraTemplate` does not make the server perform extra repairs; it only changes how the client builds and sends the statement.

## 24. Java driver: statement-level consistency

When the application needs explicit CL control on a statement:

~~~java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class DeviceBatteryLookup {
    private final CqlSession session;
    private final PreparedStatement select;

    public DeviceBatteryLookup(CqlSession session) {
        this.session = session;
        this.select = session.prepare(
            "SELECT battery_percent "
          + "FROM telemetry.device_state_by_id "
          + "WHERE tenant_id = ? AND device_id = ?");
    }

    public Integer find(UUID tenantId, UUID deviceId) {
        Row row = session.execute(
            select.bind(tenantId, deviceId)
                  .setConsistencyLevel(
                      DefaultConsistencyLevel.LOCAL_QUORUM))
            .one();

        if (row == null || row.isNull("battery_percent")) {
            return null;
        }
        return row.getInt("battery_percent");
    }
}
~~~

`setConsistencyLevel` selects the replica response requirement for that read. It does not change replication factor, tables, or repair schedules.

The example returns `null` both when no row exists and when `battery_percent` is null. In production APIs, if those two states differ in business meaning, use an explicit return type such as `Optional<DeviceState>` or a DTO instead of conflating them accidentally.

## 25. Distinguishing empty results, stale values, and infrastructure errors

A Cassandra read can:

1. Return the latest correct value within the configured consistency scope.
2. Return a stale value because replicas have not converged at a weaker CL.
3. Return empty because the row truly does not exist, was deleted, or expired via TTL.
4. Throw a timeout/unavailable/network/schema error.

**Do not catch all exceptions and return `Optional.empty()`:**

~~~java
// Anti-pattern: hiding Cassandra failures as nonexistent data.
try {
    return repository.findById(key);
} catch (RuntimeException ignored) {
    return java.util.Optional.empty();
}
~~~

If a read at `LOCAL_QUORUM` lacks enough responses, that is an availability/timeout issue, not evidence the row does not exist. The API layer must classify errors, log with correlation IDs, observe metrics, and retry safely.

CL cannot fix a broken access pattern: `SELECT ... WHERE event_type = ? ALLOW FILTERING` on a device/day table can still perform a huge scan even at `LOCAL_QUORUM`.

## 26. Testing read repair differs from ordinary repository tests

### Testing mapping and CQL

A single-node Cassandra Testcontainer usually suffices to verify:

- Entity/primary key mapping and `@Query` syntax.
- Partition-key reads/writes, UTC/day bucketing, and timestamp precision.
- `Optional.empty()` when a row does not exist.
- Basic TTL behavior, pagination, and projections.
- Migration-created schema structure.

However, **a single-node RF=1 setup cannot prove read repair across three replicas**.

### Testing convergence on a multi-replica test cluster

A controlled integration/chaos test should:

1. Provision an RF=3 cluster in a test datacenter.
2. Write an initial value and verify replicas are healthy.
3. Simulate one unreachable replica using an appropriate test tool.
4. Send a write at the configured CL, recording success/timeout and timestamps.
5. Read at `LOCAL_ONE` and `LOCAL_QUORUM`, tracking values, latency, and tracing.
6. Verify read repair on mismatch, comparing `BLOCKING` and `NONE`.
7. Run anti-entropy repair in the test cluster and verify data convergence.
8. Safely test `DELETE`/TTL, offline-node, and grace-period scenarios.

Do not force a test to always observe stale data from one specific node: coordinator selection and timing can vary outcomes. Tests should verify **guaranteed properties** and metrics rather than relying on brittle timing assumptions.

**Never run node-down, network-partition, or forced-repair drills in production** just to demonstrate a lesson.

## 27. Checklist for operating token-range repairs

A sustainable process should include:

1. Record versions, nodes/DCs, RF, keyspaces/tables, and token ranges to repair.
2. Check tolerable downtime, retention, TTL, tombstones, and `gc_grace_seconds`.
3. Decide on frequent incremental repairs and periodic full repairs per policy and server version.
4. Schedule coverage across all required nodes/datacenters; consider `-pr`.
5. Enforce CPU/I/O/network/concurrency limits and disk headroom.
6. Monitor Merkle tree builds, streaming bytes, pending tasks, and compaction.
7. Verify **repairs actually succeeded**, not merely that jobs started.
8. Handle nodes returning after long downtime via dedicated repair/rebuild runbooks.
9. Audit tables with heavy deletes/TTLs or critical business data.
10. Evaluate API p95/p99 impact and adjust schedules if needed.

Some newer versions include auto-repair or orchestration tools. Verify whether they are enabled and cover all token ranges; do not run overlapping manual repairs that add load when orchestration already handles them.

## 28. Common mistakes and fixes

| Symptom | Misconception | Remediation |
| --- | --- | --- |
| Two `LOCAL_ONE` reads return two values | "Spring Data cache is broken" | Check RF, CL, replica state, timestamps |
| `LOCAL_QUORUM` read returns the new version | "All replicas are updated" | Another replica may not have joined the read |
| `read_repair='NONE'` returns the new version | "Replicas were repaired" | `NONE` only reconciles the read; sends no repair mutations |
| `BLOCKING` raises p99 | "Turning off repair is the fix" | Measure mismatches/replica lag and consistency trade-offs |
| Hinted handoff is enabled | "No need for anti-entropy repair" | Hints are best-effort; repair schedules are still needed |
| Ran repair on one node | "Repaired the entire cluster" | Verify covered ranges/nodes/DCs |
| Incremental repair runs regularly | "Full repair is never needed" | Full repair catches discrepancies in older data |
| Lowered `gc_grace_seconds` | "Tombstones no longer matter" | Risk of zombie data when a replica misses a `DELETE` |
| TTL expired | "Disk space is freed right away" | Tombstones and compaction still apply |
| `SELECT` missing partition key is slow | "Higher consistency makes it faster" | Design tables for queries |
| Caught timeout and returned empty | "No data exists" | Surface infrastructure errors properly |
| RF=1 test is green | "RF=3 read repair is tested" | Needs an isolated multi-replica environment |

## 29. Practice exercises

### Exercise A — Calculating quorum

A datacenter has RF=3. A write succeeds at `LOCAL_QUORUM`, followed by a read at `LOCAL_QUORUM`. Compute W and R, verify `W+R>RF`, and list the conditions required to reason about freshness.

**Hint:** `2+2>3` ensures the two replica sets intersect; do not extrapolate this to a multi-partition ACID transaction.

### Exercise B — Digest mismatch

Replica A holds `battery=68` at t2, and B holds `battery=72` at t1, with `t2 > t1`. Diagram the full read / digest read, extra full-data fetch, and repair under `BLOCKING`.

### Exercise C — Monotonic quorum reads

A write v2 reaches only A and then times out. Read quorum #1 (A+B) sees v2; what can Read quorum #2 (B+C) see under `BLOCKING` vs. `NONE`? Explain read repair's role across quorums.

### Exercise D — Partition-level write atomicity

A batch updates two clustering rows in the same partition. Why can a read repair targeting only one row trade off write atomicity? When would you consider `read_repair = 'NONE'`?

### Exercise E — Hints do not replace repair

Replica C is offline for 12 hours while hints are enabled. Explain why verifying repair completion is still necessary, and list metrics to check before letting C serve normal reads.

### Exercise F — Tombstone resurrection

A node stays offline for 12 days and misses a `DELETE`, while `gc_grace_seconds = 864000`. Sketch the timeline and explain why deleted data can reappear after compaction and repair.

### Exercise G — Incremental vs. full

Compare incremental and full repair, give an example of losing an already-repaired SSTable, and explain why periodic full repairs remain valuable.

### Exercise H — Spring Data CL

Write a repository method with `@Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)` and an equivalent prepared statement using `setConsistencyLevel`. Why must you not assume inherited `save` also uses `LOCAL_QUORUM`?

### Exercise I — Repair and performance

During a repair window, read p99 jumps from 40ms to 250ms. Name at least 8 metrics to compare to tell apart mismatch/read repair, streaming, compaction, hot partitions, and query filtering.

### Exercise J — RF=3 testing

Design a multi-replica test: introduce controlled divergence, compare `LOCAL_ONE` vs. `LOCAL_QUORUM` and `BLOCKING` vs. `NONE`, then run anti-entropy repair. Explain why single-node RF=1 Cassandra cannot verify these mechanisms.

**Passing criteria:** the learner can explain full/digest reads, reconciliation, read repair and its repair scope, distinguish anti-entropy/hints, understand `BLOCKING`/`NONE`, set appropriate CL, and outline a repair schedule protecting tombstones/TTL.

## 30. Checklist before finalizing consistency and repair policies

- [ ] RF and replication strategy match datacenter topology?
- [ ] Read/write paths via Spring Data/driver have finalized and documented CLs?
- [ ] Understood that `LOCAL_ONE` does not necessarily compare digests across multiple replicas?
- [ ] Distinguished digest mismatch, cell reconciliation, and replica repair via read repair?
- [ ] Chosen `BLOCKING` or `NONE` on Cassandra 4.0+ tables per business invariants?
- [ ] Understood monotonic quorum reads and the partition-level write atomicity trade-off?
- [ ] Scheduled anti-entropy repair covering all nodes/DCs/token ranges?
- [ ] Planned incremental and full repairs suited to the server version?
- [ ] Treated hints as best-effort only, never a replacement for repair?
- [ ] Evaluated `gc_grace_seconds`, TTL, and repair intervals together?
- [ ] Verified successful repair completions rather than merely scheduled runs?
- [ ] Tracked p95/p99, mismatches, streaming, compaction, and timeout metrics?
- [ ] Ensured unavailable/timeout errors are not turned into empty results?
- [ ] Used isolated multi-replica tests rather than relying solely on RF=1?
- [ ] Reviewed all `nodetool repair` and table option changes with operators?

## References

- [Apache Cassandra — Read Repair](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/read_repair.html): full/digest reads, mismatches, `BLOCKING`/`NONE`, monotonic quorum reads, and write atomicity.
- [Apache Cassandra 4.1 — Read Repair](https://cassandra.apache.org/doc/4.1/cassandra/operating/read_repair.html): behavior scope documented for the 4.1 branch.
- [Apache Cassandra — Repair](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/repair.html): incremental/full repair, Merkle trees, and `nodetool`.
- [Apache Cassandra — Tombstones](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/tombstones.html): `gc_grace_seconds`, compaction, and zombie data.
- [Apache Cassandra — Dynamo Architecture](https://cassandra.apache.org/doc/stable/cassandra/architecture/dynamo.html): hinted handoff, read repair, and anti-entropy.
- [Apache Cassandra — Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html): table options, replication, and `read_repair`.
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): `@Query`, consistency, and repositories.
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): mapping/query operations.
- [Java Driver 4 — Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/): prepared/bound statements and consistency levels.
