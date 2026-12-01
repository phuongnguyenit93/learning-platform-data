# Stopping Nodes, Restarting, and Monitoring Data Recovery

## 1. Opening Scenario: The Service Is Green, but Is the Data Right Again?

A Java application writes orders into a three-node NoSQL cluster with inter-node replication. During a test, the application continuously creates orders and logs every operation. The operations team stops the node acting as primary/leader, waits for the cluster to elect a new leader, and then restarts the stopped node.

The dashboard reports:

```text
10:00:00  Background load: 500 requests/s
10:00:10  Node N1 stopped
10:00:12  Application sees timeouts
10:00:18  New leader accepts writes
10:00:35  Node N1 starts up
10:00:43  Node N1 reports process healthy
10:01:10  Replica catch-up complete
```

If you only see `N1 healthy` and nearly identical document counts and declare **PASS**, you might miss:

- An acknowledged write disappeared after failover due to mismatched durability settings.
- A timed-out write actually committed, yet the client retried with a different ID and created a duplicate order.
- The node came back in `RUNNING` state while still lagging in replication, causing reads routed through it to return stale data.
- A deleted record was improperly resurrected due to log/tombstone/repair issues.
- CDC, caches, or Search read models remained out of sync for minutes after the database stabilized.
- The cluster already had a new leader, yet the Java app cached the old address and kept timing out.
- Data is intact, yet downtime exceeded the SLO/RTO.

**Stopping and restarting nodes does not merely check whether the database comes back up.** It is an integrated test of fault tolerance, write durability, consistency models, replica recovery, driver retries, and end-to-end observability.

This lesson belongs to **NoSQL Database → Fault and Load Testing**, guiding you through designing and running controlled, measurable experiments with crisp PASS/FAIL criteria and zero harm to production data.

---

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish graceful process stop, force kill, host reboot, network isolation, and disk loss.
2. Identify fault domains: process, container, VM, node, zone, rack, and region.
3. State accurate guarantees for acknowledged writes, durability, quorum, and read consistency.
4. Design baselines, workloads, fault injection, recovery observation, and verification.
5. Track operations that definitely succeeded, definitely failed, and have **unknown outcomes**.
6. Separate **read/write availability recovery time** from **full data convergence time**.
7. Interpret signals for elections, leader promotion, replica lag, repair, log replay, and shard allocation.
8. Test MongoDB replica sets/sharded clusters, Cassandra, Redis Sentinel/Cluster, and Elasticsearch/OpenSearch; understand limits for managed DynamoDB.
9. Build a Java workload/test harness with stable operation IDs, deadlines, and outcome logging.
10. Reconcile record-level data, versions, deletes/tombstones, business invariants, and CDC projections.
11. Distinguish real bugs from stale reads permitted under the consistency contract.
12. Evaluate N−1 capacity, retry storms, split-brain, crash loops, and multi-fault recovery.
13. Produce technical reports, runbooks, safety checklists, and release gates.

## 3. Core Vocabulary Before Testing

| Term | Meaning |
|---|---|
| **Node** | A process/machine/container participating in data storage or coordination |
| **Replica** | A copy of data for a partition/shard |
| **Primary/leader** | The node assigned to coordinate writes or consensus in certain architectures |
| **Follower/secondary** | A node receiving replication from the primary/leader per product protocol |
| **Quorum** | A sufficient set of votes/replicas according to the protocol |
| **Failover** | Shifting serving responsibility to another node when the previous one fails |
| **Recovery** | Restoring the process, data, and valid operational role |
| **Catch-up** | A replica catching up to the cluster's state/log |
| **Repair/anti-entropy** | Synchronizing and reconciling replica divergence via distributed mechanisms |
| **RPO** | Acceptable data loss relative to a recovery point |
| **RTO** | Target time to restore service after an incident |
| **Unknown write outcome** | Client cannot tell whether a write committed or not |
| **Fault injection** | Intentionally inducing faults within an approved environment and conditions |

Note: **Cassandra does not use a single primary for all operations** like a MongoDB replica set; DynamoDB is a managed service so customers cannot shut down physical data nodes. Tests must fit the actual architecture rather than forcing every product into a "leader dies → new leader" model.

## 4. What Questions Must the Test Answer?

A useful test must yield concrete answers:

```text
Q1. Does losing one node interrupt writes? For how long?
Q2. Do writes ACKed before the fault survive recovery?
Q3. Are timed-out writes handled without business duplication?
Q4. Does the system serve stale data or violate access scope?
Q5. Does the returning node catch up/repair to the right state?
Q6. Does traffic reroute automatically and return to steady state?
Q7. Do data projections and background tasks converge?
Q8. Can the cluster handle ongoing load with one node down?
Q9. Is manual intervention or node rebuild required?
Q10. Which RPO/RTO/SLOs and business invariants were met?
```

**Never define PASS solely as `process running` or `HTTP 200`.**

## 5. Designing the Fault Model: Not All "Node Stops" Are Equal

| Fault | Characteristics | How It Can Be Triggered |
|---|---|---|
| Graceful stop | Process can flush, close connections, and step down | Supported shutdown path |
| Force kill/crash | Process terminates abruptly without normal cleanup | Process kill in test environment |
| Host reboot | OS/network/storage interrupted together | Reboot a test VM |
| Network isolation | Node keeps running but cannot talk to peers | Network-layer fault injection |
| Storage unavailable | Process may stay alive while reads/writes fail | Volume fault in sandbox |
| Slow disk / high latency | Node operates very slowly | I/O latency injection |
| Long GC pause | Node becomes unresponsive long enough, then recovers | Appropriate stress/fault injection |
| Node flapping | Repeatedly drops and returns | Repeated controlled restarts |
| Zone failure | Multiple nodes in a shared failure domain go down | Multi-zone staging topology |

### 5.1. `docker stop` Differs from Force Kill

Stopping a container may send a termination signal for graceful shutdown before forcefully killing it after a timeout. Force kill models a crash more closely, yet filesystem/volume data may remain intact. **Disk loss** is a different fault: restarting does not restore lost bytes automatically.

### 5.2. Network Loss Differs from Process Loss

A network-isolated node may still believe it is serving traffic. Consensus/fencing protocols must stop two leaders from accepting writes against the contract. A network partition test cannot be inferred from `kill -9` alone.

### 5.3. Never Run Destructive Tests Without Blast-Radius Guards

Every stop/start command in this lesson is illustrative. Execute only on **approved staging, test, or chaos environments**, never unapproved in production.

## 6. Start with the Fault Model, Not the Command

Example test contract:

```yaml
experimentId: nosql-node-stop-restart-01
environment: isolated-staging
fault:
  targetRole: replica-set-primary
  action: force-process-stop
  durationSeconds: 30
  maxAffectedNodes: 1
workload:
  readRps: 300
  writeRps: 100
  writeIdempotency: stable-operation-id
expected:
  noLossOfAckedDurableWrites: true
  noDuplicateBusinessOrders: true
  maxWriteUnavailabilitySeconds: 25
  maxReplicaCatchUpSeconds: 180
  crossTenantExposure: 0
abort:
  backupSourceUnavailable: true
  unexpectedSecondNodeUnhealthy: true
  dataIntegrityAlarm: true
```

This manifest is **illustrative**, not a ready-to-run config for any specific chaos tool. Durations and load values are examples; real criteria must derive from your SLOs, replication/durability settings, and capacity tests.

## 7. Safety Preconditions Before Fault Injection

1. Identify the exact cluster ID, environment, and owner approval.
2. Confirm the test does not point at production data/credentials.
3. Verify the exact node currently holding the target role.
4. Check baseline replication health, quorum, disk headroom, and cluster membership.
5. Verify snapshot/backup/restore plans if data loss is possible.
6. Create an isolated test tenant/namespace removable after the test.
7. Prepare a workload that generates stable operation IDs.
8. Synchronize log/metric timestamps and trace IDs.
9. Pause noisy background jobs if required by test objectives.
10. Establish abort conditions, stop authority, and escalation paths.
11. Ensure an observer is monitoring during risky fault injections.
12. Avoid breaking a second fault domain if the configuration cannot tolerate it.

### 7.1. Do Not Judge Node Health from One Signal

`READY`, a process PID, or an open TCP port are weak signals. Add replication/topology checks, read/write probes, log positions, and data verification.

### 7.2. Do Not Ignore N−1 Capacity

If a cluster already runs at 90–95% utilization, losing one node can cause prolonged overload even if the replication protocol works properly. Tests must distinguish **insufficient capacity** from **broken replication**.

## 8. Experiment Lifecycle Diagram

```mermaid
flowchart TD
    A["Prepare topology, data, and oracle"] --> B["Baseline: run load + record ACK/latency"]
    B --> C["Inject fault on target node/fault domain"]
    C --> D["Observe errors, election, quorum, retries"]
    D --> E["Restore node / network"]
    E --> F["Observe log replay, replica catch-up, and rebalance"]
    F --> G["Reconcile data at source and projections"]
    G --> H{"Invariants and SLO met?"}
    H -->|Yes| I["PASS with evidence"]
    H -->|No| J["FAIL/BLOCKED + triage + replay"]
```

Include at least five timestamps:

```text
T0: baseline started
T1: fault injected
T2: service eligible to accept writes again
T3: node restarted
T4: replica/dataset meets recovery criteria
T5: application/projections reach business-ready
```

Do not conflate `T2`, `T4`, and `T5`.

## 9. Creating a Reproducible Baseline

Before stopping a node, record normal data and load characteristics:

- Number of nodes/replicas/shards and their roles.
- Replication factor, write/read concern, or consistency level.
- Node-to-node latency, disk IOPS, CPU, memory, GC.
- Client connection pool, retry policy, and request timeouts.
- Offered, sent, acknowledged, and completed throughput.
- p50/p95/p99 latency and error rates.
- Replica lag, log positions, backlogs, and index/shard health.
- Counts and logical checksums of test records per tenant.
- TTL/expiring data and background jobs.
- Peak load at which the system still meets SLOs.

### 9.1. Record Topology Roles Instead of Only Hostnames

`node-1` may start as primary and later become secondary. Reports should track roles over time:

```text
Before T1: N1 primary, N2 secondary, N3 secondary
After T1: N1 down, N2 primary, N3 secondary
After T3: N1 secondary, N2 primary, N3 secondary
```

Actual roles depend on the engine and election. Never assume a restarted node automatically resumes as primary.

## 10. Creating Test Records and Sentinel Data

An illustrative record:

```json
{
  "_id": "test-run-554|T-A|op-001001",
  "tenantId": "T-A",
  "runId": "test-run-554",
  "operationId": "op-001001",
  "payloadDigest": "digest-of-canonical-payload",
  "sourceVersion": 1,
  "createdAt": "2026-11-14T10:00:00Z"
}
```

Include:

- Records created **before** the fault.
- Records created **immediately before**, **during**, and **after** the fault.
- Records updated across consecutive versions.
- Deleted/tombstoned records.
- Records with TTL if the system uses TTL.
- Records distributed across multiple shards/partitions rather than one range.
- At least two tenants to verify isolation.
- Multi-record business operations where required by the domain.

### 10.1. Record Stable Identifiers

If retrying a create generates a new `_id`, you cannot tell whether duplicates came from the backend or from two client intents. Use a **stable operation ID** per business intent.

## 11. Client-Side Ledger: Independent Evidence of Outcomes

Do not rely solely on the final database state to infer what "should have happened." The test harness must log independently:

```json
{
  "runId": "test-run-554",
  "operationId": "op-001001",
  "tenantId": "T-A",
  "action": "CREATE_ORDER",
  "targetKey": "T-A|O-001001",
  "attempt": 1,
  "requestSentAt": "2026-11-14T10:00:09.200Z",
  "responseAt": "2026-11-14T10:00:09.245Z",
  "outcome": "ACKNOWLEDGED",
  "durabilityClass": "configured-majority-journaled",
  "expectedPayloadDigest": "..."
}
```

### 11.1. Three Minimum Outcome Classes

- **ACKNOWLEDGED:** driver/API confirmed completion under the configured write concern/durability contract.
- **DEFINITIVELY_REJECTED:** operation is known not to have applied due to a clear semantic error, e.g., pre-send validation failure or proven conditional failure.
- **UNKNOWN:** timeout, connection loss, or error that neither proves nor disproves commit.

### 11.2. Do Not Classify Every Exception as FAILED

```text
Server commits write
    -> response lost
Client receives timeout
```

The outcome is **UNKNOWN**, not a confirmed failure. The harness must reconcile the operation ID against the authoritative source so retries do not create new side effects.

### 11.3. Ensure the Ledger Survives the Fault

If the ledger lives only in RAM inside the killed container, you lose the oracle. Persist it on separate storage/namespace or a durable external observer, using consistent timestamp formats.

## 12. What You Can Expect from Acknowledged Writes

No single "ACK means never lost" rule holds across every NoSQL engine.

| Component | Must Be Defined Before Testing |
|---|---|
| Write concern | How many replicas/commit participants must acknowledge? |
| Journal/WAL | Is ACK returned before or after data is durable per config? |
| Quorum | Which set must participate? Local or multi-region? |
| Replica failover | Can uncommitted/unreplicated tails roll back? |
| Commit protocol | Do transactions provide multi-record atomicity? |
| Client retries | Does the driver auto-retry, and under what conditions? |
| Replication lag | How stale can a follower read be? |

**Only mark `NO_LOSS_REQUIRED` for write classes actually protected by the engine configuration under the tested fault model.** For weaker settings, verify the system obeys its allowed RPO/loss contract rather than imposing impossible assumptions.

## 13. Quorum and Node-Loss Tolerance

A consensus group with \(N=3\) voting members typically requires a majority:

\[
majority = \lfloor N/2\rfloor + 1 = 2
\]

If one voter goes down and two voters can communicate, elections and commits can continue per protocol.

However:

- Two unreachable members can break quorum.
- Data-bearing and voting members are not always identical.
- An arbiter holds an election vote without storing a data copy.
- Each product configures elections, reads, and writes differently.
- A healthy quorum does not guarantee fast queries or zero brief unavailability.

### 13.1. Do Not Apply One Generic Formula Across All Engines

Cassandra `RF=3, CL=QUORUM` defines per-operation replica participation, unlike a replica set's majority election. Redis Sentinel voting to promote a master differs from durable write acknowledgement. Always follow the specific product's semantics.

## 14. Failover Time Is Not Data Convergence Time

Example:

```text
T1  N1 drops
T2  N2 elected primary
T3  Java clients succeed writing through N2
T4  N1 restarts
T5  N1 finishes applying replication log
T6  Secondary reads confirmed at matching state
T7  CDC/Search/cache reach convergence criteria
```

Distinct measurements:

\[
T_{\text{write-recovery}} = T3 - T1
\]

\[
T_{\text{replica-catchup}} = T5 - T4
\]

\[
T_{\text{business-ready}} = T7 - T1
\]

Do not report "RTO=3 seconds" just because a health endpoint came back at `T2` while the app still cannot read or write accurately.

### 14.1. Measure RTO by Service Definition

If the contract only requires API writes, `T3` may suffice. If it requires Search and reporting, measure up to `T7`. SLO contracts must define the exact endpoint.

## 15. Testing by Node and Role Matrix

| Scenario | What to Observe | Data Checkpoints |
|---|---|---|
| Graceful stop follower | Does quorum hold? Lag on remaining followers? | Zero loss of contract-protected ACKed writes |
| Force kill follower | Where do reads route? | Stopped replica catches up accurately on restart |
| Stop primary/leader | Election/failover; write gap | No double-writes or contract-violating rollbacks |
| Stop node holding shard replica | Allocation/routing/read availability | Range coverage, shard recovery |
| Restart old node after promotion | Is the old leader fenced? | Rejects stale writes |
| Lose two nodes in 3-node group | Is quorum lost? | Refuses unsafe writes, no split-brain |
| Minority network partition | Minority-side behavior | No commits violating consistency policy |
| Node flapping | Election storms and client reconnects | No missing or duplicated effects |
| Full cluster restart | Durability and WAL replay | Valid state, no ACK loss outside policy |
| Degraded disk then restart | Errors/failover/repair | Distinguish disk corruption from network faults |

### 15.1. Do Not Push Beyond Tolerance Without Safeguards

Actions like stopping two voters simultaneously, restarting the whole cluster, or corrupting disks can cause unrecoverable loss if unsupported by the setup. Run only with authorization, dedicated environments, backups, and runbooks.

## 16. Standardizing Phases in Every Test Case

Each test case should specify:

```text
GIVEN
  Cluster healthy, baseline data verified
  CL/write concern/replication config pinned

WHEN
  Inject fault on target node at defined time

THEN DURING FAULT
  Availability/errors/latency stay within contract bounds
  Zero violations of absolute invariants

WHEN RESTORED
  Restart node, wait for membership and data catch-up

THEN AFTER
  Verify acknowledged writes, deletes, dedup, consistency
  Verify business effects and RPO/RTO
```

Include preconditions, abort conditions, and expected resource impact for each workload type.

## 17. Test Load Must Fit: Not Just One GET per Second

A realistic workload mix might contain:

```text
60% point reads
20% conditional updates
10% insert-only
 5% delete/soft delete
 5% bounded range queries
```

Ratios depend on your product. Keep a **continuous background flow** running across `T1`/`T4` rather than pausing traffic before killing the node and resuming afterward.

### 17.1. Open-Loop vs. Closed-Loop

A closed-loop load generator waits for each response before sending the next request, causing offered load to drop right when the system slows down. If production receives independent arrivals, test with scheduled arrivals to avoid **coordinated omission**.

### 17.2. Track Both Offered and Achieved Load

```text
planned_attempts
sent_attempts
acknowledged_success
definitive_errors
unknown_outcomes
retries
timeouts
in_flight
queue_wait
```

Do not look solely at completed QPS, because when a node drops, QPS can fall simply because clients hang.

## 18. Running Low-Load and N−1 Load Tests

Run two test groups:

1. **Correctness at low load:** makes it easy to separate ordering/durability bugs from overload.
2. **Correctness + performance at N−1 target load:** proves that with one node absent, remaining nodes retain enough capacity to meet SLOs.

Baseline example:

```text
3 nodes, healthy: 1,500 successful RPS
1 node down: test target 1,000 offered RPS
```

Do not mechanically assume N−1 capacity equals \(2/3\) of healthy capacity. Hot partitions, leader duties, replication I/O, shard placement, compaction, and latency can shift nonlinearly.

## 19. Observability: Measure Across Multiple Layers

```mermaid
flowchart LR
    G["Load generator: intended operations"] --> A["Java API: outcome/latency/retry"]
    A --> D["NoSQL driver: topology/pool/timeout"]
    D --> C["Database cluster: election/replication/log"]
    C --> R["Recovery verifier: authoritative reads"]
    C --> X["CDC/Search/cache: convergence"]
    G --> L["Independent operation ledger"]
    R --> L
    X --> L
```

Looking only at DB node metrics misses application bugs. Looking only at HTTP misses whether the database actually committed.

## 20. Suggested Metrics During Incidents

| Group | Observations |
|---|---|
| Availability | Good requests per second, error rate, failed/unknown outcomes |
| Tail latency | p50/p95/p99, counts breaching SLO |
| Topology | Primary/leader, member states, quorum, elections |
| Replication | Lag, applied/durable positions, pending bytes/entries |
| Recovery | Log replay progress, replica catch-up, repair/streaming |
| Storage | Disk read/write latency, free space, WAL/commitlog age |
| Client | Connection pool active/pending, server selection, reconnects |
| Workload | Offered/sent/achieved load, queue age, retries |
| Correctness | Missing ACKed IDs, duplicates, version regressions |
| Data lifecycle | Delete/tombstone/TTL mismatches |
| Derived | CDC backlog age, search version lag, cache staleness |
| Resources | CPU, heap/GC, I/O, throttling, network |
| Control | Injection time, restore time, config/experiment ID |

Metric names here are conceptual; real products and SDKs expose different exporters.

### 20.1. Zero Lag Does Not Mean All Data Is Correct

Lag metrics can be mismeasured or metadata unrefreshed; verify record-level state, versions, and domain invariants to prove correctness.

## 21. Clocks and Event Timestamps

A test typically collects timestamps from:

- Java client hosts.
- Database nodes.
- Orchestrators.
- Monitoring stacks.
- Brokers/consumers.

Clocks can skew. Therefore:

- Use UTC timestamps to correlate logs.
- Note clock offset/uncertainty when analyzing millisecond differences.
- Use monotonic clocks for elapsed durations on the same host.
- Record event IDs/log sequence positions to establish ordering.
- Never use a document's `createdAt` to prove two shards committed in the same order.

A claim of "written before kill" is reliable only when you know the actual ACK timestamp, not merely when the request was sent.

## 22. Java: Recording Duration with a Monotonic Clock

```java
import java.time.Instant;

public final class TimingExample {
    static void observe(Operation action) throws Exception {
        Instant startedUtc = Instant.now();
        long startedNanos = System.nanoTime();

        try {
            action.run();
        } finally {
            long elapsedNanos =
                System.nanoTime() - startedNanos;

            System.out.println(
                "start=" + startedUtc
                + ", elapsedNanos=" + elapsedNanos);
        }
    }

    @FunctionalInterface
    interface Operation {
        void run() throws Exception;
    }
}
```

`System.nanoTime()` measures elapsed time **within one JVM**—never use it to compare absolute timestamps across two machines. `Instant.now()` captures UTC milestones, though it is subject to wall-clock adjustments.

## 23. Java: Three-State Operation Ledger Pattern

```java
import java.time.Instant;

enum WriteOutcome {
    ACKNOWLEDGED,
    DEFINITIVELY_REJECTED,
    UNKNOWN
}

record WriteObservation(
    String runId,
    String operationId,
    String tenantId,
    String targetKey,
    int attempt,
    Instant startedAt,
    Instant finishedAt,
    WriteOutcome outcome,
    String evidenceClass
) {}
```

An adapter might classify outcomes as:

```java
try {
    repository.createIfAbsent(stableKey, payload);
    ledger.append(acknowledged(...));
} catch (KnownDuplicateIntentException e) {
    ledger.append(definitivelyRejected(...));
} catch (Exception ambiguous) {
    ledger.append(unknown(...));
}
```

**This is pseudocode:** `repository`, `ledger`, helpers, and exceptions must be implemented for your backend. Never catch *every* exception as `UNKNOWN` in real code: pre-send validation, authz denials, and conditional conflicts have distinct classifications. The key rule is **never force a post-send error into definitely failed** unless the protocol proves it.

## 24. Java: Retries Must Preserve Business Intent

A create with a stable operation ID:

```text
operationId = tenant-A:create-order:req-9001
targetKey   = tenant-A|O9001
```

During retries:

```text
Attempt 1 -> timeout (UNKNOWN)
Attempt 2 -> duplicate key / existing record
```

Do not blindly treat attempt 2 as a business failure. Perform an authoritative lookup:

- Does the record match `operationId`?
- Does the payload fingerprint match?
- Does the tenant match?
- If the operation already committed, did its effect appear only once?
- Were downstream side effects deduplicated?

### 24.1. Retry Storms Worsen Failures

Right after an election, many clients may retry simultaneously. Use bounded retries, exponential backoff, jitter, and an overall deadline; avoid hammering a recovering backend with thousands of fresh attempts.

### 24.2. Never Lower Consistency Just to Boost HTTP 200 Rates

If the business contract requires majority commits, never downgrade to `w:1`/`CL:ONE` just to pass an availability test. Separate business correctness from performance SLOs, and report `FAIL` if the system cannot meet SLOs under the promised config.

## 25. Milestones for Availability and Recovery

Example definitions:

```text
faultAt             = 10:00:10.000
firstBadWindow      = 10:00:10.250
newPrimaryElected   = 10:00:15.000
firstWriteSuccess   = 10:00:16.500
steadyWritesAt      = 10:00:18.000
nodeRestarted       = 10:00:40.000
replicaCaughtUp     = 10:01:00.000
projectionsCaughtUp = 10:01:15.000
```

You can report:

```text
First-write recovery from fault = 6.5 s
Steady write recovery           = 8.0 s
Replica catch-up after restart  = 20 s
End-to-end convergence          = 65 s
```

### 25.1. One Successful Write Does Not Prove Steady Recovery

Right after an election, one request may succeed while 95% of others still time out. Require a **stability window**: e.g., sufficient throughput and error rate below threshold continuously for 30 seconds.

### 25.2. When the Service Has No Writes

If the workload is read-only, you cannot measure write recovery. When reporting read/write SLAs, the test must exercise both operation types.

## 26. MongoDB: Replica Set Mechanics for Stop/Restart

In a MongoDB replica set, one primary accepts writes, secondaries replicate operations, and elections promote a new primary when conditions hold.

Checks should inspect:

- Membership/voting configuration.
- Primary and secondary roles.
- Write concern (`w`, `majority`, journaling) and read concern.
- Read preference (primary/secondary).
- Driver server selection timeout.
- Oplog window/replication lag.
- Election timeout/priority/term.
- Multi-document transactions, if used in the test.
- Indexes, unique constraints, and shard routing in sharded clusters.

Never expect failover from a standalone MongoDB instance. It can restart from its data/journal, but has no secondary to take over.

## 27. MongoDB: Baseline and Observing Topology

In an **authorized test environment**, example diagnostic commands:

```javascript
rs.status()
db.hello()
```

Useful fields:

```text
members[].stateStr
term / election-related state
optime and optimeDate
health
replication lag
```

Field names and access depend on version/role. In sharded deployments, also inspect each shard replica set and the config server replica set—not just a `mongos` router.

### 27.1. Server Selection in Java

The MongoDB Java driver performs topology discovery and server selection. When the primary drops, exceptions may include server selection timeouts, network exceptions, or transient transaction errors. Record **exception class, selected server, and duration** in controlled diagnostics.

### 27.2. Do Not Run `rs.stepDown()` and Call It a Crash

A controlled step-down is a **planned leadership transfer**, unlike killing a process or losing power. Test both separately rather than treating one as a substitute for the other.

## 28. MongoDB: Testing Acknowledged Writes with Proper Write Concern

Java Sync Driver example:

```java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> safeWrites =
    collection.withWriteConcern(
        WriteConcern.MAJORITY.withJournal(true)
    );

safeWrites.insertOne(
    new Document("_id", stableOperationId)
        .append("runId", runId)
        .append("tenantId", trustedTenant)
        .append("payloadDigest", expectedDigest)
);
```

This example expresses the intent to require majority acknowledgement and journaling; **actual durability guarantees depend on MongoDB version, storage engine, replica configuration, and journal/replication semantics**. Setting `WriteConcern` does not replace verifying real cluster config or validating the failure model.

### 28.1. A Test Scenario

1. Seed 1,000 stable IDs and log ACK outcomes.
2. Keep running continuous writes.
3. Force stop the primary in the staging replica set.
4. Record election duration and errors.
5. Wait for the driver to discover the new primary.
6. Restart the old node.
7. Wait for it to reach `SECONDARY` and meet catch-up criteria.
8. Authoritatively read back every operation ID ACKed before the fault.
9. Reconcile unique operation IDs, payloads, and versions.
10. Resolve `UNKNOWN` outcomes via lookup; never count duplicate retries as lost writes.

### 28.2. Avoid Overclaiming

If a test uses `w:1`, a write ACKed by the old primary may not have reached a majority before failover depending on timing. Never apply a majority `no-loss` oracle to `w:1` writes and blame the backend.

## 29. MongoDB: Rollbacks, Oplog, and Old Node State

An old primary may have accepted operations not yet in the majority-preserved history. After an election, the returning node may need to roll back/reconcile operations outside the common history per protocol.

Record:

```text
Write concern of each attempt
Election term / operation log position
Operations acknowledged before fault
Operations with unknown outcome
Rollback indicators/logs
Replica applied/durable positions
```

### 29.1. Never Copy an Old Primary's Data Directory Over the New Primary

Doing so can reintroduce divergent history. Follow official replication/recovery protocols rather than treating the newest file timestamp as authoritative.

### 29.2. Oplog Window and Catch-Up

If a node stays down too long and falls outside the oplog window, it may require an initial sync/rebuild. Distinguish **normal catch-up** from **full resynchronization**, measuring time, storage, and network cost.

## 30. Multi-Shard MongoDB: One Shard Failing Over Does Not Prove Cluster-Wide Correctness

A sharded MongoDB deployment may include:

```text
Shard S1 replica set
Shard S2 replica set
Config server replica set
Mongos routers
```

Stopping S1's primary impacts operations targeting S1 while writes to S2 continue. However, a cross-shard transaction may encounter transient errors or ambiguous commit outcomes.

### 30.1. Test Paths Separately

- Single-document writes on shard S1.
- Single-document writes on shard S2.
- Cross-shard aggregations.
- Multi-shard transactions if used by the app.
- Change stream resume/replay after failover.
- Balancer/chunk migrations, if enabled concurrently.

### 30.2. Transaction Commit Timeouts

A `commitTransaction` timeout does not prove an abort. Tests must apply transaction-protocol retry/lookup handling rather than starting a brand-new transaction and causing double business effects.

## 31. Cassandra: Node Loss Without a Fixed Primary

Cassandra distributes partitions across a token ring per replication factor; any coordinator can route to replicas. There is no fixed per-partition leader like a primary/secondary replica set.

RF=3 scenario:

```text
Token range R replicated on N1, N2, N3
N1 becomes unavailable
Client writes with consistency LOCAL_QUORUM
```

If enough eligible replicas remain reachable, the operation can succeed; otherwise, it may raise unavailable or write-timeout errors. **Outcomes depend on consistency level, datacenter, and operation type.**

### 31.1. Do Not Equate "Node Down, Cluster Up" with Guaranteed Reads/Writes

Different partitions have different replica placements, and different CLs require more replicas or multiple DCs. Test specific token ranges and consistency levels.

## 32. Cassandra: Observation and Recovery Tools

Common diagnostic commands in test environments:

```text
nodetool status
nodetool netstats
nodetool tpstats
nodetool compactionstats
```

Observe:

- Node `UN`/`DN` status from the cluster's view.
- Pending streaming/repair.
- Thread pool backlogs and dropped messages.
- Compaction pressure.
- Hints/commitlog/GC metrics and logs.
- Read/write latency and timeout rates.

### 32.1. `UN` Does Not Prove Data Convergence

A node returning to `UP/NORMAL` signals membership, not that all replica data is identical. Hints, anti-entropy repair, tombstones, and missed writes must be verified against retention/repair protocols.

### 32.2. Do Not Run `nodetool repair` Ad Hoc

Repair consumes substantial CPU, disk, and network; proper invocation varies by version and topology. In tests, any mandatory repair must be modeled as its own phase with budgets and metrics.

## 33. Cassandra: Testing CL and Data After Node Restart

Create operation groups:

```text
Group A: Writes at LOCAL_QUORUM
Group B: Writes at ONE
Group C: Conditional writes/LWT if applicable
```

Stop a replica during active writes and read back using appropriate CLs.

### 33.1. Do Not Compare Group A and B as the Same Durability Class

`ONE` and `LOCAL_QUORUM` provide different guarantees. Count a missing write as a violation only if protected under that group's fault model and contract.

### 33.2. Hints and Anti-Entropy

Hinted handoff helps returning replicas catch up, yet does not fully replace repair—especially after extended downtime, expired hint TTLs, or tombstone/GC-grace interactions. Check your version's documentation.

### 33.3. Timestamp Conflicts

Cassandra uses write timestamps to resolve cell values. A later-arriving write with an older timestamp may lose. If a test assumes "the last write in a Java loop always wins" while ignoring timestamps, it can draw false conclusions.

## 34. Cassandra: Deletes and Tombstone Resurrection

A sensitive scenario:

```text
T0: N1, N2, N3 all hold record K
T1: N3 goes down
T2: N1, N2 receive delete/tombstone for K
T3: Time passes, compaction/GC runs
T4: N3 returns holding stale data
```

If operations violate retention/repair windows and tombstones are no longer present to suppress the stale copy, deleted data can reappear under certain conditions.

### 34.1. Tests Must Include Delete Cases

Do not only insert data and assert presence. Test:

- Deletes before node down.
- Deletes while node is down.
- Early vs. late restarts relative to retention windows.
- TTL expirations.
- Repair/hints behavior per product policy.
- Reads across appropriate replicas and consistency levels.

### 34.2. Do Not Arbitrarily Exceed `gc_grace_seconds`

This is a failure mode to study in a controlled lab, never a reason to let production nodes stay down past safe limits.

## 35. Redis: One Node Dying Has Very Different Consequences

Distinguish architectures:

- **Redis standalone:** one process dies, restarts from RDB/AOF depending on persistence.
- **Redis Sentinel:** failover can promote a replica via Sentinel quorum.
- **Redis Cluster:** multiple masters own hash slots, with replicas and slot routing.
- **Managed Redis:** node failure and promotion are provider-managed; fault APIs vary.

### 35.1. Async Replication Risks Recent Data

Redis replication is typically asynchronous. A write ACKed by the old master may not have reached the promoted replica. **Never assume replication + Sentinel = zero data loss.**

### 35.2. RDB and AOF Differ

RDB takes scheduled/policy snapshots; AOF logs operations with configurable flush/sync policies. Post-crash RPO depends on mode and durability settings. Tests must document config and expected loss for each.

## 36. Redis: Observing Master Failover and Restart

Common diagnostic commands:

```text
INFO replication
INFO persistence
ROLE
INFO stats
LATENCY LATEST
```

For Redis Cluster:

```text
CLUSTER INFO
CLUSTER NODES
```

Monitor:

- Master/replica roles.
- Replication offsets/lag.
- Failover events/Sentinel decisions.
- Reconnection/redirection (`MOVED`, `ASK` in cluster mode).
- AOF rewrite/persistence state.
- Key counts, TTL/evictions.
- Client errors/timeouts and pool reconnects.

### 36.1. `WAIT` Is Not a Zero-Loss Promise

Redis provides commands to wait for replication acknowledgements from replicas; this **does not turn Redis replication into a consensus durability guarantee across every failover**. Verify exact persistence/ACK semantics and failure models.

### 36.2. Testing TTL

If a key had a 30-second TTL before the fault, account for elapsed wall-clock time after restart. Do not assert the key lasts forever, and do not mistake policy-compliant expiration for data loss.

## 37. Elasticsearch/OpenSearch: Shard Failover and Index Recovery

In Elasticsearch/OpenSearch, indexes have primary and replica shards. When a node drops, the cluster may promote replicas and relocate shards via cluster allocation logic.

Observe:

```text
cluster health: green/yellow/red
shard assignments
unassigned/initializing/relocating shards
recovery progress
primary shard changes
translog/segment recovery
indexing/search errors and latency
```

Common diagnostics (on an authorized test cluster):

```http
GET /_cluster/health
GET /_cat/shards?v
GET /_cat/recovery?v
GET /_cluster/allocation/explain
```

### 37.1. `green` Does Not Equal Business Correctness

Green cluster health reports shard allocation per engine semantics; it does not guarantee:

- Zero CDC projection lag.
- Zero duplicate business events.
- All source documents at the latest version.
- Tenant-accurate search results.
- Source-to-index synchronization.

### 37.2. Search Visibility Differs from Write Acknowledgement

An ACKed document write may not appear in `_search` before a refresh, even though get-by-ID semantics differ. Tests must define freshness deadlines, refresh policies, and recovery expectations.

## 38. Search: Testing Primary Promotion and Stale Projections

Scenario:

```text
MongoDB authoritative Orders
  -> Outbox/CDC
  -> OpenSearch order_index
```

When an OpenSearch data node drops:

1. The authoritative Order API may keep accepting writes normally.
2. The search index may become temporarily unavailable/yellow.
3. Consumers may retry writes and accumulate backlog.
4. Shard recovery completes.
5. The search projection must catch up to source event versions.

**Never use post-failover Search document count as the sole oracle.** Reconcile `sourceVersion`, keys, deletes, and query semantics against the source.

### 38.1. Recovery Overload

Shard recovery and relocation consume network, disk, and CPU. Measure p99 and throttling even after the node comes back up—never test only on an idle cluster.

## 39. DynamoDB: Managed Service Tested at the Application Boundary

DynamoDB customers have no API to `kill` an underlying storage node. Thus "node stop" goals must be replaced by **simulating failures the application can encounter**, such as:

- AWS SDK client network timeouts.
- Throttling or transient service errors in permitted environments.
- Unreachable regional endpoint via a client-side fault proxy.
- Application traffic failover/rerouting between regions per architecture design.
- PITR/restore drills or service availability tests.
- Global Tables convergence and conflict policies for multi-region setups.

### 39.1. Never Claim You Tested AWS Data-Node Failure

Blocking network traffic on the Java side only proves client behavior when an endpoint is unreachable; it does not test DynamoDB's internal storage failover.

### 39.2. Verify Business Outcomes

Test stable idempotency keys, conditional writes, API-scoped transactions, `ConsumedCapacity`/throttling, retry budgets, and authoritative lookups after timeouts. Global Tables have their own consistency/conflict rules—never assume multi-region linearizability.

## 40. Couchbase and Neo4j: Test According to Real Cluster Mechanics

**Couchbase:** KV data has replicas, distinct services, and version-specific failover/rebalance/durability mechanisms. Losing a data node differs from losing a query/search node; tests must account for service placement, bucket/collection replication, and client topology refresh.

**Neo4j clustered deployments:** certain topologies use consensus leadership for database writes. Inspect elections/quorum, commit log recovery, catch-up, routing drivers, and primary/secondary roles per version. Never infer full write recovery merely from an open `bolt` socket.

For both, follow documented backup/failover/repair procedures; never copy raw data files from an old node into a running cluster.

## 41. Test Both the Source of Truth and Derived Data

A NoSQL system may include:

```text
Source Orders
  + DynamoDB idempotency
  + Kafka outbox
  + Redis cache
  + OpenSearch search index
  + Analytics warehouse
```

Even once the source recovers, the entire system may not yet have converged.

### 41.1. Track Data Lineage

Every derived record should carry:

```text
tenantId
sourceRecordId
sourceVersion / event sequence
schemaVersion
eventId
projectionUpdatedAt
```

Exact fields depend on the engine.

### 41.2. Verify Convergence After Recovery

- Zero projections missing source events up to the target watermark.
- Old events never overwrite newer versions.
- Caches never serve stale state outside TTL/freshness contracts.
- Deletes/tombstones propagate completely.
- Duplicate event deliveries create no duplicate side effects.
- Replication recovery does not re-execute payments or emails.

## 42. Read Consistency: Do Not Confuse Stale Reads with Data Loss

A weak read from a secondary/replica may return an older version before the follower catches up.

Example:

```text
Primary committed Order v11
Secondary N3 applied through v10
Application reads N3 -> v10
```

This may comply with configured **eventual consistency**, even if it fails a read-your-writes requirement.

### 42.1. Two Types of Reads in Tests

- **User-path reads:** use the exact consistency/read preference of the production API to measure user experience and staleness windows.
- **Authoritative verification reads:** use the consistency path required to adjudicate committed data under contract.

### 42.2. Do Not Just Sleep 1 Second and Check

Use bounded polling against target watermarks/source versions alongside lag metrics. If the deadline expires, log `FAIL`/convergence violation instead of sleeping until things turn green.

### 42.3. Never Excuse Access Violations as Eventual Consistency

Tenant B data appearing in Tenant A's response is an isolation breach, not an "allowed stale read."

## 43. Version Ordering: Old Updates Must Not Overwrite New Ones

Test:

```text
T0: N3 down
T1: Order K updated to version 11
T2: Order K updated to version 12
T3: N3 back
T4: N3 and projections converge
```

Postconditions:

```text
authoritative(K).sourceVersion >= 12
N3, once caught up, does not regress to version 11
derived(K) eventually reflects version 12
```

If the engine relies on timestamp-based LWW, document the version/timestamp authority; `sourceVersion` is just an application field unless enforced.

### 43.1. Concurrent Updates

Two writers may update from the same base version. If lost updates must be prevented, use CAS/conditional updates/LWT/transactions per backend. Node recovery does not fix application race conditions.

## 44. Deletes While a Node Is Down: Harder Than Inserts

Timeline:

```text
Before failure: record X exists on 3 replicas
During failure: X deleted while N3 unavailable
After failure: N3 rejoins with stale X
```

Tests must verify:

- Deleted records do not reappear in violation of policy.
- Tombstones/replication state suffice for synchronization.
- TTL behavior aligns with elapsed time.
- Search/cache purged X.
- Consumer replay does not recreate X from old events.
- Access/PII deletion obligations hold.

Never assert `count(records)` alone; one resurrected old record and one lost new record can cancel out in total counts.

## 45. Record Counts Are a Starting Point, Not Final Proof

Scenario:

```text
Before fault: 10,000 records
After recovery: 10,000 records
```

Yet simultaneously:

- 10 valid records were lost.
- 10 other records were duplicated.
- 5 records got assigned to the wrong tenant.
- Some amounts changed.
- A deleted Order reappeared.
- Versions regressed without changing the total count.

### 45.1. Identity-Based Reconciliation

For the verified set of committed operations:

\[
ExpectedIds_{\text{committed}} \subseteq ActualIds
\]

within the recovery window and retention policy.

Also verify:

```text
No unexpected duplicates
No unauthorized extra records
No cross-tenant ownership
Correct payload per operation
Correct version/transition
```

### 45.2. Grouped Counts

Reconcile by tenant, shard/partition, data type, time bucket, status, and `schemaVersion`. Global totals can mask group-level drift.

## 46. Canonical Hashes and Content Reconciliation

To compare before/after state across different serializations, construct a **canonical domain representation**:

```text
OrderCanonical = {
  tenantId,
  orderId,
  amountMinor,
  currency,
  status,
  version,
  orderedLineItems
}
```

Compute a stable digest such as SHA-256 after normalizing:

- Field ordering.
- UTF-8 encoding.
- Decimal/numeric formatting.
- `null` vs. absent fields.
- Timestamp precision.
- Significant vs. insignificant array ordering.
- Authorized projection fields.

### 46.1. Never Compare Raw JSON to Claim Corruption

Differing field orders or serializers produce different hashes for equivalent domain state. Always record the **canonicalization version**.

### 46.2. Keep Sensitive Per-Record Hashes Private

Hashes of low-entropy data can be guessed; keep reports restricted or use keyed HMACs per threat model.

## 47. Verifying Business Invariants Across Stop/Restart

| Domain | Invariant |
|---|---|
| Orders | One operation ID creates at most one Order |
| Inventory | No overselling; reserved amounts stay exact |
| Payments | Zero double charges after retries/replays |
| Ledger | Debits/credits conserve value per protocol |
| Bookings | No two active reservations for the same slot |
| Users | Revoked memberships do not reappear against policy |
| Tenants | Zero cross-tenant reads or writes |
| Event-driven | Committed state has matching events/projections per contract |
| Deletes | Deleted data does not resurrect |
| Counts/sums | Group aggregates match expected snapshots and timelines |

### 47.1. Invariants Must Respect the Recovery Point

If `RPO > 0` is accepted for unprotected writes, do not mechanically compare the target against the latest write a client merely attempted. Use the ACKed/durable set and appropriate recovery point.

### 47.2. External Systems Need Reconciliation

A payment already charged by a provider when a database restores an older state cannot be resolved solely by restarting a node. Business replay tests must use provider idempotency keys/ledgers and compensation protocols.

## 48. Three-Set Data Verification Model

Classify operations into:

```text
A = ACKNOWLEDGED under tested durability contract
U = UNKNOWN outcome
R = DEFINITIVELY_REJECTED
```

After recovery:

- For A: verify exact persistence per tested RPO/consistency contract.
- For U: query authoritative state/operation ledger to classify committed vs. uncommitted—never guess.
- For R: verify zero side effects violating rejection semantics.
- Across all groups: zero duplicate business effects or cross-tenant writes.

### 48.1. Do Not Claim "Lost Acknowledged Write" Without Proof

Record exact write concern, ACK boundary, key, payload, version, topology, and recovery point. A client starting a request does not mean the backend ACKed it.

### 48.2. Never Silently Omit Unknowns from Reports

Report unresolved `UNKNOWN` counts and resolution times explicitly. A test cannot claim correctness `PASS` while outcomes remain unreconciled against policy.

## 49. Java: Verifier Based on Expected Operation IDs

Illustrative skeleton:

```java
import java.util.List;
import java.util.Map;

record ExpectedWrite(
    String operationId,
    String tenantId,
    String expectedDigest
) {}

interface AuthoritativeReader {
    Map<String, Object> findByOperationId(
        String tenantId, String operationId);
}

public final class RecoveryVerifier {
    public static void verifyAcked(
            List<ExpectedWrite> expected,
            AuthoritativeReader reader) {
        for (ExpectedWrite write : expected) {
            Map<String, Object> actual = reader.findByOperationId(
                write.tenantId(),
                write.operationId());

            if (actual == null) {
                throw new AssertionError(
                    "Missing ACKed operation: "
                        + write.operationId());
            }

            if (!write.tenantId().equals(
                    actual.get("tenantId"))) {
                throw new AssertionError(
                    "Tenant mismatch");
            }

            if (!write.expectedDigest().equals(
                    actual.get("payloadDigest"))) {
                throw new AssertionError(
                    "Payload mismatch");
            }
        }
    }
}
```

This assumes `AuthoritativeReader` uses a verified read path and semantics, the source ledger is intact, and `expected` contains **only the right write class**. It does not yet check duplicates, tombstones, TTL, or multi-record transactions—extend it for real domains.

## 50. Client Reconnection and Connection Pools After Failover

When an old node drops, the driver may still hold:

- Connections to the dead node.
- Stale DNS entries.
- Cached topology.
- Open sessions/transactions.
- Requests queued on the pool.

Check:

```text
Do new requests discover healthy nodes?
Does the pool evict broken connections?
How long does server selection take?
Is there a retry storm or unbounded queue?
When the node returns, does traffic rebalance properly?
Does the driver reuse stale sessions?
```

### 50.1. DB Health and App Health Differ

The new DB may be ready while a Java pod keeps failing because a circuit breaker stays open too long or DNS caches have not refreshed. Measure **client-observed availability**, not just cluster state.

### 50.2. Never Configure Infinite Retries

Bound attempts, deadlines, and in-flight counts; enforce idempotency where needed. Retrying "until it succeeds" triggers amplification and hides `UNKNOWN` outcomes.

## 51. Circuit Breakers, Bulkheads, and Load Shedding

During a primary election, a service may receive thousands of requests. Rather than queueing endlessly:

- Cap in-flight requests.
- Use bounded queues and max wait times.
- Configure circuit breakers with recovery probes.
- Apply exponential backoff + jitter.
- Throttle background report/export traffic.
- Isolate critical writes from reporting jobs.
- Track explicit rejection counts.

### 51.1. Rate Limiting Does Not Prove Durability

Protecting the backend under overload gives it room to recover, yet you still must verify correctness for acknowledged operations.

### 51.2. Do Not Halt Secondary Tasks That Break Business Workflows

If a critical job must run to complete a ledger, maintenance throttling must respect dependencies. Plan explicit workload classes instead of shedding blindly.

## 52. Node Flapping: Testing Repeated Recovery

A node restarts three times in succession:

```text
N1 down -> up -> down -> up -> down -> up
```

Risks:

- Election storms.
- Replicas repeatedly switching sync sources.
- Premature readiness probes.
- Connection pools churning connections.
- CDC consumers replaying duplicates.
- Growing log retention/backlogs.
- Autoscalers/orchestrators triggering restart loops.
- Old node repeatedly joining and leaving quorum.

### 52.1. Expectations

- Zero split-brain or durability invariant violations.
- Liveness/availability recovers per contract.
- No resource leaks accumulate across cycles.
- Replication backlog eventually drains.
- Side effects do not multiply with restart count.

## 53. Split-Brain and Network Partitions

A network fault may split the cluster into:

```text
Partition A: N1
Partition B: N2, N3
```

In a 3-voter majority consensus group, side B maintains quorum while side A must reject or avoid committing contract-violating writes.

### 53.1. What the Test Must Prove

- Only the protocol-authorized side commits writes.
- Old leader is fenced once isolated from quorum.
- After reconnection, divergent uncommitted writes are handled per protocol rather than merged blindly.
- Clients on the minority side receive appropriate timeouts/denials.
- Two authoritative data sources are never both publicly writable post-partition.

### 53.2. Do Not Apply the Same Conclusion to Cassandra/Redis/Managed Services

Systems with eventual consistency and conflict resolution may accept writes on multiple sides under specific constraints. Base tests on the actual consistency level and conflict policy rather than applying Raft rules to every NoSQL store.

## 54. Full Cluster Restart and Startup Ordering

Stopping the whole cluster differs from stopping one node. On restart:

- Quorum/elections or membership bootstrap must complete.
- WAL/commitlogs/translogs may replay.
- Metadata/config services have startup dependencies.
- Network identities/hostnames may change.
- Storage volumes must reattach to the right node/identity.
- Some nodes may need catch-up transfers.
- All applications must wait for **logical readiness**, not just an open TCP port.

### 54.1. Data Directories Are Not Toys

Never manually copy or edit data directories to "fix" startup errors. Use supported restore/repair/recovery tools and preserve evidence when corruption appears.

### 54.2. Test with Backups and Rollback

Run full-cluster restarts only in a lab or approved maintenance workflow with reproducible data and a restore plan.

## 55. Adding Disk Faults: Distinct from Process Crashes

If a node restarts with a corrupted or unavailable volume:

```text
process cannot read WAL
checkpoint corrupted
SSTable/segment file missing
disk full
permission denied
encryption key unavailable
```

This is no longer a simple "stop/restart." Verify:

- Can the engine boot from local durable state?
- Is corruption detected explicitly?
- Can the replica resync/rebuild from peers?
- Are enough quorum/copies left to recover the partition?
- Are integrity/checksums preserved?
- Are snapshots/backups and restore procedures required?

**Never mask database corruption by deleting failing files at random.**

## 56. Recovery Must Not Drop or Duplicate Side Effects

An API might execute:

```text
1. Reserve inventory in DB
2. Send email / call payment provider
3. Node dies
4. API retries
```

Without idempotency or an outbox, emails or payments can execute twice even though final DB records look right.

### 56.1. Verify the Complete Operation

Tests must reconcile:

- Exactly one reservation per intent.
- Exactly one payment charge in the provider ledger.
- Stable event IDs.
- Consumers deduplicating repeated deliveries.
- Accurate saga/compensation logic when a step fails to complete.
- No new Order created solely due to a timeout.

## 57. Sample Test Matrix by Fault and Durability

| Test ID | Fault | Workload | Invariant to Preserve |
|---|---|---|---|
| F01 | Stop follower gracefully | Read + write | Valid ACKed writes survive |
| F02 | Kill follower | Writes, deletes | Catch-up and tombstones accurate |
| F03 | Kill primary | Conditional creates | No duplicates/loss of protected writes |
| F04 | Primary step-down | Transactions | Driver retries and commit outcomes accurate |
| F05 | Kill node holding hot shard | Read-heavy | Bounded latency/errors, recovery |
| F06 | Restart node after long lag | Writes/TTL | Catch-up/rebuild policy works |
| F07 | Network minority partition | Concurrent writes | No protocol-violating commits |
| F08 | Node flapping | Mixed writes + retries | No duplicate side effects |
| F09 | Stop during bulk export | Long read | Cursor cleanup, resume/restart |
| F10 | Stop during CDC streaming | Source + Search | No lost projection events |
| F11 | Node loss at N−1 load | Mixed workload | Load stays within SLO |
| F12 | Full cluster restart | Durable baseline | Data restored per RPO |
| F13 | Disk corruption simulation | Reads/writes | Detect/rebuild without silent corruption |
| F14 | Region endpoint unavailable | Managed/client fault | Application fallback policy works |
| F15 | Delete while replica offline | Tombstones/TTL | Deleted data does not resurrect |

Each row must specify exact product config, node placement, startup criteria, and expected recovery window.

## 58. Expressing PASS/FAIL with Measurable Criteria

An illustrative release gate:

```yaml
releaseGate:
  operationLedgerComplete: true
  acknowledgedDurableWriteLoss: 0
  unexplainedDuplicateBusinessEffects: 0
  crossTenantDataExposure: 0
  unauthorizedVersionRegression: 0
  forbiddenDeleteResurrection: 0
  unresolvedUnknownOutcomes: 0
  writeRecoverySecondsMax: 30
  replicaCatchUpSecondsMax: 180
  searchConvergenceSecondsMax: 240
  errorBudgetWithinSLO: true
  noManualUnsafeRepairRequired: true
```

These thresholds are **examples**, not universal limits for MongoDB/Cassandra/Redis. Workloads offering only eventual guarantees must tailor criteria to their official contract rather than borrowing another system's durability level.

### 58.1. Correctness Must Be a Hard Blocker

Meeting p99 while losing majority-acknowledged writes is a `FAIL` under that contract. Conversely, intact data with overly slow recovery can also fail availability/SLOs.

### 58.2. Do Not Declare PASS with Incomplete Observation

If failover finishes before the verifier has scanned all protected IDs, mark the run `INCOMPLETE/BLOCKED` rather than assuming unchecked IDs have zero errors.

## 59. Illustrative Post-Run Report

```markdown
# Fault experiment: kill primary and restart

## Scope
- Run ID:
- Product/version/deployment:
- Cluster/region/namespace:
- Node and role:
- Replication/write concern/CL:
- Load profile:
- Approval and rollback owner:

## Timeline
- Baseline started:
- Fault injected:
- Election/quorum restored:
- First successful write:
- Steady write service:
- Node restarted:
- Replica catch-up:
- Derived stores caught up:

## Workload outcomes
| Class | Count |
| --- | ---: |
| Planned requests | |
| Sent attempts | |
| ACKed successful writes | |
| Definitively rejected | |
| Unknown outcomes | |
| Retried attempts | |

## Correctness
- Expected protected IDs:
- Missing IDs:
- Duplicated business effects:
- Unexpected extra IDs:
- Payload/version mismatches:
- Delete resurrection:
- Cross-tenant violations:
- Unresolved outcomes:

## Reliability
- p50/p95/p99:
- Max error-window:
- Write unavailability:
- Replica recovery:
- Business-ready time:
- CPU/IO/GC/replication backlog:

## Decision
- PASS / FAIL / BLOCKED:
- Evidence references:
- Deviations:
- Required remediation:
- Rerun conditions:
```

Never copy raw PII or credentials into reports. Use controlled references, aggregates, and appropriate access scopes.

## 60. Runbook: Primary Stops and Application Cannot Resume Writes

1. Verify fault scope and check whether a second node is unhealthy.
2. Check cluster membership, quorum, and election state.
3. Check node roles, leader term, and health.
4. Check driver topology discovery and server selection errors.
5. Check DNS/network/TLS/connection pools.
6. Verify write concern/CL and retry classification.
7. Check request queues and circuit breakers.
8. Avoid unleashing blind retries onto a weakened cluster.
9. Identify whether any ACKed or `UNKNOWN` writes need reconciliation.
10. Restore the node via supported procedures; never force a stale leader.
11. Wait for steady write success, not just one lucky write.
12. Verify data invariants and RPO/RTO before closing.

## 61. Runbook: Node Restarted but Replication Is Not Catching Up

1. Confirm the node holds the right role and membership.
2. Check source replica/log position, gap, and backlog.
3. Check whether log/oplog/commitlog retention is still sufficient.
4. Inspect network throughput/latency, disk IOPS, CPU, and GC.
5. Check shard/token ownership, streaming, rebalancing, and repair.
6. Verify storage capacity, checksums, and version compatibility.
7. Never treat `UP` status as caught-up.
8. If full resync is needed, follow product docs and capacity budgets.
9. Measure catch-up/rebuild duration and impact on foreground p99.
10. Reconcile records, deletes, and versions once complete.
11. Investigate why failover/catch-up exceeded the recovery window.

## 62. Runbook: An Acknowledged Write Is Reported Missing

1. Preserve evidence and pause the experiment or risky writes.
2. Verify `operationId`, tenant, payload digest, and target key.
3. Confirm it was genuinely ACKed rather than merely sent; inspect the ledger.
4. Verify the write concern/CL/journal config used for that operation.
5. Inspect primary elections, rollback logs, and commit/replica positions.
6. Use an authoritative read matching the consistency contract, not a stale follower.
7. Check whether the record was legitimately deleted/TTL-expired/compacted.
8. Check whether the client retried under a different key.
9. Inspect data across all relevant shards/ranges.
10. If genuinely lost in breach of durability guarantees, classify as an incident and escalate.
11. Reconcile business state and side effects; avoid ad hoc compensating inserts.
12. Fix code/config/protocol and add a fault-injection regression test.

## 63. Runbook: Node Returns and Stale Data Appears

1. Identify the authoritative source of truth and recovery watermark.
2. Check replica lag, read preference, and consistency level.
3. Check TTL/tombstone/delete propagation.
4. Check for stale event replay or old-version writes.
5. Check cache namespaces and invalidation.
6. Check Search/analytics index `sourceVersion`.
7. Do not flush the entire cluster's cache before scoping the issue.
8. If resurrection occurred, identify the retention/repair/restore root cause.
9. Apply version/tombstone guards and supported repair/rebuild procedures.
10. Verify tenant isolation and any impacted personal data.
11. Re-run tests covering deletes while a node is offline.
12. Document the incident, SLO/convergence impact, and prevention steps.

## 64. Common Pitfalls

| Anti-pattern | Why It Is Wrong | Better Approach |
|---|---|---|
| `process running` = recovered | Replica may still lag | Check log positions and data |
| `cluster green` = data is right | Reflects engine health only | Verify business invariants |
| Stopping a node without a baseline | No reference to compare against | Seed data and measure first |
| Not logging acknowledged operation IDs | Cannot tell what was lost | Keep a durable ledger |
| Every timeout = write failed | Commit may have succeeded | Classify `UNKNOWN` + lookup |
| Blindly retrying increments/payments | Creates duplicate side effects | Use stable operation IDs |
| Stopping a follower and claiming primary failover test | Different fault | Target the actual role |
| Step-down = crash | Graceful role handoff differs from kill | Separate test cases |
| Stopping host = disk loss | Storage may survive intact | Simulate the actual fault |
| Measuring CPU only | Misses elections, lag, errors | Multi-layer observability |
| Measuring successful QPS only | Hides dropped/rejected attempts | Track offered vs. achieved |
| Looking only at successful p99 | Timeouts excluded from distribution | Use good-event SLOs |
| Using `sleep(1s)` to wait for consistency | Flaky | Version-based polling |
| Reading a stale replica as authoritative | False data-loss alarms | Use proper read concern |
| Weakening write concern to pass | Changes correctness contract | Keep settings and report fail |
| Skipping delete tests | Tombstone resurrection bugs | Include deletes/TTL |
| Equal record counts suffice | Missing and extra records cancel out | Check keys/versions/digests |
| Skipping multi-tenant tests | Cross-tenant leaks go unnoticed | Enforce per-tenant invariants |
| Testing one shard and extrapolating to whole cluster | Insufficient coverage | Cover partitions |
| Redis Sentinel = zero loss | Async replication | Verify persistence/failover |
| Cassandra `UN` = repaired | Hints/repair may still be pending | Run convergence checks |
| Search green = CDC caught up | Projection differs from source | Compare events/`sourceVersion` |
| DynamoDB client proxy fault = storage node failure | Does not test internal nodes | State exact test scope |
| Unlimited retries | Storm during failover | Budgets + jitter |
| Load testing healthy clusters only | N−1 may collapse | Test node loss under load |
| No abort guards | Blast radius can spread | Enforce approved blast radius |
| Overwriting cluster with old data dir | Divergent/corrupt history | Use vendor recovery protocols |
| Measuring RTO at node boot | App is not serving yet | Measure user-visible readiness |
| Forgetting log retention while offline | Node cannot catch up incrementally | Size retention headroom |
| Running ad hoc chaos in production | Real outage risk | Isolated/approved environments |

## 65. Pre-Execution Checklist

- [ ] Written approval exists for environment, fault, and duration.
- [ ] Zero unapproved production impact.
- [ ] Topology, replication factor, roles, and quorum are documented.
- [ ] Backup/recovery plan and abort owner are assigned.
- [ ] Target node identity and role are verified.
- [ ] Baseline read/write/replication metrics are captured.
- [ ] Test data carries stable `runId`/`tenantId`/`operationId`.
- [ ] Independent ledger logs `ACK`/`UNKNOWN`/`REJECTED` and payload digests.
- [ ] Consistency/write concern/journaling settings are documented.
- [ ] Verifier has an authoritative source read path.
- [ ] Negative tests cover deletes/TTL/concurrent mutations.
- [ ] Alerts and monitoring cover elections/replication/recovery.
- [ ] Offered, sent, and achieved load are measured.
- [ ] Rate/concurrency limits and retry budgets are enforced.
- [ ] RPO/RTO and recovery gates are defined.
- [ ] Timeouts exist for replica catch-up and projection convergence.
- [ ] Zero secrets/PII written to test logs.
- [ ] Workload generator is not the bottleneck.
- [ ] `PASS`/`FAIL`/`BLOCKED` criteria are defined.
- [ ] Cleanup is scoped strictly to the test namespace.
- [ ] Escalation runbook exists for data integrity failures.

## 66. Hands-On Exercises

### Exercise 1 — Healthy Process with Replica Lag

Node N3 restarts cleanly and its TCP port opens, yet replication lag is 30 seconds.

**Question:** Should data recovery be marked complete?

**Hint:** Not yet; inspect log positions and data convergence.

### Exercise 2 — ACK vs. Request Sent

Client sends 100 writes: 90 receive ACKs, 10 time out.

**Question:** Can you report that 10 writes definitely failed?

**Hint:** No; the 10 `UNKNOWN` outcomes require lookup.

### Exercise 3 — Three-Voter Quorum

A group has 3 voters and loses 1 voter.

**Question:** Can majority still be reached if 2 nodes communicate?

**Hint:** Yes, majority is 2; actual outcome still depends on config and availability.

### Exercise 4 — Losing Two Voters

In the same 3-voter group, 2 voters go down.

**Question:** Should consensus writes continue normally?

**Hint:** A majority protocol cannot commit with only one voter remaining.

### Exercise 5 — Step-Down vs. Crash

You only invoke a graceful leader step-down.

**Question:** Have you tested primary crash recovery?

**Hint:** No; those are different failure scenarios.

### Exercise 6 — N−1 Capacity

A 3-node cluster runs at 95% CPU before the fault.

**Question:** Why does losing one node easily cause cascading failure?

**Hint:** Lack of headroom; retries and recovery add extra load.

### Exercise 7 — Equal Counts

Source and recovered clusters both have 1 million records.

**Question:** Is that sufficient proof of zero data loss?

**Hint:** No; verify keys, versions, hashes, and business invariants.

### Exercise 8 — Unknown After Commit

Server commits an Order, ACK is lost, and the client retries with a new Order ID.

**Question:** What is the risk?

**Hint:** Duplicate business intent; use stable operation IDs and idempotency.

### Exercise 9 — MongoDB `w:1`

Primary ACKs a write at `w:1`, the write has not replicated yet, and the primary dies.

**Question:** Can the write roll back or be lost in some scenarios?

**Hint:** Yes; do not confuse `w:1` with majority durability.

### Exercise 10 — MongoDB Secondary

The old node returns in `SECONDARY` state.

**Question:** Must you wait for it to become `PRIMARY` before marking recovery complete?

**Hint:** Not necessarily; what matters is a valid role and completed catch-up.

### Exercise 11 — MongoDB Oplog Gap

A replica stays offline so long that the required oplog entries are gone.

**Question:** Can it catch up incrementally on its own?

**Hint:** It may require an initial sync/rebuild depending on the engine.

### Exercise 12 — Multi-Shard MongoDB

Shard S1 fails over while S2 stays healthy; a cross-shard transaction times out.

**Question:** Can you conclude the transaction aborted?

**Hint:** No; apply proper commit outcome handling.

### Exercise 13 — Cassandra CL

With RF=3 and `LOCAL_QUORUM`, one replica goes down in the same DC.

**Question:** Can writes still succeed?

**Hint:** Yes, if two valid replicas remain reachable and other operation requirements hold.

### Exercise 14 — Cassandra Hints

A node goes offline briefly and shows `UN` after restart.

**Question:** Does that prove repair is complete?

**Hint:** Not yet; check hinted handoff, repair, and data convergence.

### Exercise 15 — Cassandra Tombstones

Node N3 is offline when a record is deleted.

**Question:** What must the test verify after N3 returns?

**Hint:** Deletes/tombstones prevent the stale copy from resurrecting the record.

### Exercise 16 — Redis Sentinel

The old master returned `OK`, while the new replica has not received the write yet.

**Question:** Is zero data loss guaranteed when Sentinel promotes the replica?

**Hint:** No; consider async replication and persistence policies.

### Exercise 17 — Redis TTL

A key has a 20-second TTL and the node stays down for 30 seconds.

**Question:** Is the key disappearing after restart definitely data loss?

**Hint:** No; it may simply follow the expiration contract.

### Exercise 18 — Redis Cluster Routing

After failover, the SDK keeps receiving `MOVED` errors without refreshing topology.

**Question:** What needs checking?

**Hint:** Driver cluster awareness, redirections, and reconnection logic.

### Exercise 19 — OpenSearch Health

The cluster is green while Search is still missing 2 minutes of CDC updates.

**Question:** Is the system business-ready?

**Hint:** Not if freshness SLOs require projection convergence.

### Exercise 20 — Search Refresh

A write ACKs cleanly, yet `_search` does not show it immediately.

**Question:** Is the write definitely lost?

**Hint:** No; check refresh and visibility semantics.

### Exercise 21 — Managed DynamoDB

You use a proxy to block the Java client from reaching DynamoDB.

**Question:** Have you simulated a physical storage node dying?

**Hint:** No; you tested client-side network/service dependency handling only.

### Exercise 22 — Retry Storm

A thousand clients retry immediately after receiving `503`.

**Question:** What is the risk?

**Hint:** Amplification; apply backoff + jitter, bounded attempts, and admission control.

### Exercise 23 — Node Flapping

A node restarts 5 times, triggering an election each time.

**Question:** Beyond final health, what else must you measure?

**Hint:** Election counts, latency, resource leaks, backlogs, and duplicate effects.

### Exercise 24 — Reading from a Stale Follower

Write committed at v12 while the follower is still at v11.

**Question:** Is this data loss or replication lag?

**Hint:** Check authoritative reads; typically expected replica lag under contract.

### Exercise 25 — Deletes

Record X was deleted while N3 was offline. Post-recovery, Redis cache still returns X.

**Question:** Which layers need inspection?

**Hint:** Source, tombstones, invalidation, versions, and cache TTL.

### Exercise 26 — Different RTOs

Fault at 10:00; writes recover at 10:00:10; replica catches up at 10:01; Search ready at 10:02.

**Question:** What is the application RTO if the business requires Search?

**Hint:** 2 minutes based on the example milestones.

### Exercise 27 — Open vs. Closed Load

A closed-loop generator reduces offered RPS when the backend stalls.

**Question:** What is the effect on p99 analysis?

**Hint:** Coordinated omission; measure offered load independently.

### Exercise 28 — Quotas and Correctness

To pass an availability test, a team lowers write concern from majority to single replica.

**Question:** Is this valid?

**Hint:** It alters the durability contract and cannot count as passing the same test.

### Exercise 29 — Restoring an Old Node

After failover, an operator copies raw files from the old primary onto the new node.

**Question:** What is the risk?

**Hint:** Divergent history/corruption; always use supported sync/recovery tools.

### Exercise 30 — Designing End-to-End Fault Injection

A Java application uses a MongoDB replica set as the authoritative Order store, Cassandra for event history, Redis for caching, and OpenSearch for projections. The cluster serves 600 writes/s. Each Order has `tenantId`, `operationId`, and version; some operations mutate status or delete records.

**Requirements:**

1. Choose fault models: graceful follower stop, force primary kill, restart, and node flapping.
2. Specify write concern/CL, expected loss policy, and verifier design.
3. Build a multi-tenant dataset with stable operation IDs.
4. Design an `ACK`/`UNKNOWN`/`REJECTED` ledger and idempotency handling.
5. Measure election/failover, client reconnects, pool waits, and retry storms.
6. Run workloads at low load and N−1 load, recording offered vs. achieved throughput.
7. Wait for secondary catch-up, Cassandra hints/repair, and Search projection convergence.
8. Verify zero unauthorized loss, duplicates, stale versions, delete resurrection, or cross-tenant exposure.
9. Measure API RTO, business-ready RTO, and RPO against committed recovery points.
10. Define abort criteria, reporting, and rollback/repair plans.

**Hint:** Lock the durability contract before running. Never declare success just because nodes are `UP`; reconcile **operation ledger + authoritative state + business invariants + recovery timeline**.

## 67. References and Further Reading

When implementing in practice, consult documentation for your **exact engine version, driver, topology, and managed offering**:

- MongoDB replica set elections: https://www.mongodb.com/docs/manual/core/replica-set-elections/
- MongoDB replication and rollback: https://www.mongodb.com/docs/manual/replication/
- MongoDB write concern: https://www.mongodb.com/docs/manual/reference/write-concern/
- MongoDB Java Sync Driver: https://www.mongodb.com/docs/drivers/java/sync/current/
- MongoDB transactions: https://www.mongodb.com/docs/manual/core/transactions/
- Apache Cassandra architecture and operations: https://cassandra.apache.org/doc/latest/
- Cassandra nodetool: https://cassandra.apache.org/doc/latest/cassandra/managing/tools/nodetool/nodetool.html
- Redis replication: https://redis.io/docs/latest/operate/oss_and_stack/management/replication/
- Redis persistence: https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/
- Redis Sentinel: https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/
- Redis Cluster: https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/
- Elasticsearch shard recovery: https://www.elastic.co/docs/reference/elasticsearch/rest-apis/index-recovery
- OpenSearch cluster operations: https://docs.opensearch.org/
- DynamoDB availability and data protection: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html
- Couchbase high availability: https://docs.couchbase.com/server/current/learn/clusters-and-availability/high-availability.html
- Neo4j clustered deployment: https://neo4j.com/docs/operations-manual/current/clustering/
- AWS Fault Injection Service concepts: https://docs.aws.amazon.com/fis/latest/userguide/what-is.html
- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/
- Prometheus histogram and SLO practices: https://prometheus.io/docs/practices/histograms/

These links are starting references. Never share failover settings, write durability configs, CLI syntax, or transaction guarantees across different products without verifying exact version semantics.

## 68. Conclusion

**Stopping nodes, restarting, and monitoring data recovery is a correctness test under failure—not merely checking whether a process restarts.** Measuring it requires a clear fault model, pinned topology and consistency settings, continuous workloads, an independent test ledger accurately logging `ACK`/`UNKNOWN`/`REJECTED`, and explicit timestamps for elections, client recovery, replica catch-up, and business convergence.

Each NoSQL engine has distinct failure semantics. MongoDB replica sets must evaluate majority, rollbacks, and elections; Cassandra must evaluate RF, consistency levels, hints, repair, and tombstones; Redis must evaluate async replication, Sentinel/Cluster, and AOF/RDB; Elasticsearch/OpenSearch must evaluate shard promotion, allocation, and search visibility; managed DynamoDB should be tested via client/service dependency faults and API guarantees rather than claiming physical storage-node kills.

A test passes only when **operations protected under the durability contract remain intact, zero duplicate business effects occur, zero data resurrection or cross-tenant exposure happens, all unknown outcomes are reconciled, and the system recovers within the required recovery/SLO window**. Use those findings to fix driver retries, replication configs, N−1 capacity, repair runbooks, and observability—never trade away consistency for pretty success rates. **Reliability counts only when both the service and its data recover true to verified guarantees.**
