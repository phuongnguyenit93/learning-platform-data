# Testing Failure Domain Loss and Observing Remaining Data Coverage

A distributed NoSQL system may keep running when one server fails yet still stop serving part of its data if the replicas for that data share the same failure domain. The question a test must answer is not merely "is the cluster still alive?", but: **after a failure domain disappears, which keys or data partitions remain readable and writable under the promised consistency level, for how long, and at what service quality?**

For example, a sharded cluster has three data groups. Two groups retain enough replicas to elect a primary, while the third loses a majority of its replicas when an availability zone goes down. The API may keep returning success for keys in the first two groups while timing out continuously on keys in the third. Looking only at the overall success rate, the operations team could miss that **an entire key range is no longer served**.

This lesson belongs to the **Fault and Load Testing** section of the NoSQL Database module and guides how to define failure domains, map data placement, isolate one domain in an authorized environment, measure availability across data ranges, and verify recovery and correctness afterward.

## 1. What Is a Failure Domain?

A **failure domain** is a set of components likely to fail together from a common cause. Failure-domain boundaries can include:

| Failure Domain Tier | Example | Typical Impact |
|---|---|---|
| Process | A single database process stops | Loss of one replica; clients must reconnect |
| Host/VM/container host | A host loses power or hits a kernel panic | Every process/volume tied to that host loses connectivity |
| Rack | A shared rack or top-of-rack switch fails | Multiple nodes isolated simultaneously |
| Availability zone (AZ) | An entire zone stops serving | Multiple hosts, replicas, and endpoints in that zone affected |
| Datacenter | Power, network, or DC storage fails | Most resources in that DC become unreachable |
| Region | Loss of a geographic region or primary dependency path | Service must fail over across regions or degrade per design |
| Shared dependency | DNS, control plane, identity service, KMS, load balancer | Nodes across multiple zones can fail together |

A failure domain is an **actual dependency boundary**, not merely a label in configuration. Three containers labeled as three AZs yet scheduled on the same physical host still share a host failure domain. Conversely, a deployment across three separate hosts sharing one storage array also shares a single point of failure.

When designing a test, identify both the **expected lost domain** and **dependencies that may suffer collateral impact**. For example, cutting one AZ may simultaneously take out application pods, local DNS resolvers, database replicas, and network paths to the message broker.

## 2. Survival Guarantees Depend on Data Placement

NoSQL fault tolerance does not rest solely on how many nodes stay running. It depends on where replicas of **each slice of data** sit, leader election mechanics, consistency levels, client placement, and operational configuration.

### 2.1. Replication and Sharding Solve Different Problems

- **Replication** keeps multiple copies of the same dataset to improve fault tolerance and, depending on settings, serve reads.
- **Sharding/partitioning** splits data into distinct subsets to distribute storage and traffic.
- A cluster commonly combines both: *each shard* is a replica group, and each group may maintain its own leader/quorum.

```mermaid
flowchart TB
    API["Application and routers"] --> S1["Shard 1 / Partition P1"]
    API --> S2["Shard 2 / Partition P2"]
    API --> S3["Shard 3 / Partition P3"]
    S1 --> A1["Replica P1 in AZ-A"]
    S1 --> B1["Replica P1 in AZ-B"]
    S1 --> C1["Replica P1 in AZ-C"]
    S2 --> A2["Replica P2 in AZ-A"]
    S2 --> B2["Replica P2 in AZ-B"]
    S2 --> C2["Replica P2 in AZ-C"]
    S3 --> A3["Replica P3 in AZ-A"]
    S3 --> A4["Replica P3 in AZ-A"]
    S3 --> B3["Replica P3 in AZ-B"]
```

In this diagram, `P1` and `P2` place three replicas across three AZs. `P3` also has three replicas, yet **two sit in AZ-A**, leaving `P3` vulnerable when AZ-A disappears. Having nine replicas in total does not tell you whether `P3` retains quorum after the outage.

### 2.2. Quorum and Consistency Levels

Suppose a replica set has **three voting members** and requires a majority to elect a primary. Majority is:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

For \(N=3\), majority is 2. When AZ-A is lost:

| Group | Three-Member Placement | Reachable Members | Majority Outcome |
|---|---|---|---|
| P1 | A, B, C | B and C | Retains 2/3 |
| P2 | A, B, C | B and C | Retains 2/3 |
| P3 | A, A, B | B | Only 1/3 left |

`P1` and `P2` **can** continue accepting writes through a valid primary after election; `P3` **lacks a majority** to elect a new primary in this illustrative layout. A surviving replica might still hold data for weaker reads, yet that does not mean the API can still write or meet strong read guarantees.

Do not extrapolate one product's majority rule to every NoSQL engine:

- **MongoDB replica set:** elections, voting members, write concern, read preference, and read concern govern exact behavior. Sharded clusters also depend on config servers and `mongos`.
- **Apache Cassandra/ScyllaDB:** replication factor and consistency levels such as `LOCAL_QUORUM` dictate how many replicas must respond within that datacenter; do not mechanically apply MongoDB's primary model.
- **Redis Cluster:** availability per hash slot depends on that shard's primary/replicas and failover mechanics; asynchronous replication can affect writes acknowledged right before the outage.
- **DynamoDB and other managed NoSQL services:** the provider manages placement and infrastructure recovery. Evaluate documented behaviors and test customer-controllable failure points rather than assuming you can "shut down an AZ" of the service itself.

A cluster can be **available at the control plane** while failing to serve specific partitions. Conversely, a cluster re-electing a primary may pause briefly and then recover fully. Tests must separate the two states.

## 3. Define "Data Still Served" Before Testing

Never treat "an open TCP connection" or "HTTP 200 returned" as proof that a key is still served correctly.

For a set of keys or partitions \(K\), classify separately:

1. **Reads still served:** read requests for a key return accurate results under the chosen consistency policy within deadline.
2. **Writes still served:** valid write requests are acknowledged under the required durability level within deadline.
3. **Degraded yet served:** operations succeed with elevated latency, extra retries, or an approved fallback path.
4. **No longer served:** systematic errors, timeouts, quorum loss, or data unreachable via the tested API.
5. **Undetermined:** client does not know whether a write committed; must never be lumped into "write failed."

Two distinct questions matter greatly:

**Availability:** can clients still access data through the promised interface?

**Durability:** does data previously acknowledged as successful still exist after the outage and recovery?

A temporarily unreadable shard has not necessarily lost data. Equally, a successful read from a lagging replica does not necessarily reflect the latest write. Measurements must state **consistency level, read path, deadline, and acceptance criteria**.

### 3.1. Measuring Key-Space Coverage

Given a test key set \(K=\{k_1,\ldots,k_n\}\), define:

\[
A_{\mathrm{read}}(t)=
\frac{\left|\{k\in K:\operatorname{read}(k,t)\ \text{meets contract}\}\right|}{|K|}
\]

\[
A_{\mathrm{write}}(t)=
\frac{\left|\{k\in K:\operatorname{write}(k,t)\ \text{meets contract}\}\right|}{|K|}
\]

These two ratios measure **coverage of the sampled key set** at time/window \(t\), not system-wide availability SLOs. When partition sizes or traffic skew, compute a weighted coverage with weights \(w_k\):

\[
A_{\mathrm{weighted}}(t)=
\frac{\sum_{k\in K}w_k\,\mathbb{1}[\text{operation on }k\text{ meets contract}]}
{\sum_{k\in K}w_k}
\]

In reports, state clearly whether weights represent **keys, records, storage bytes, or traffic**. Never claim "70% of data stayed available" just because 7/10 probes succeeded if the sample does not mirror real data distribution.

### 3.2. Success Over Time vs. Across the Key Space

Every test needs multiple views:

| Perspective | Question | Example |
|---|---|---|
| Over time | How long was the system disrupted? | Primary election interrupts writes for a window |
| Across key space | Which slice of data was affected? | All keys on shard `P3` cannot be written |
| By client/location | From where can clients still call? | Clients in AZ-B succeed; clients in AZ-A fail |
| By operation | Are reads and writes affected identically? | Replica reads work while majority writes fail |
| By consistency level | Is the data contract upheld? | Eventual reads succeed while latest-state reads fail |

Aggregate success rates can appear inflated if the workload happens to hit the broken shard lightly. Always measure **per partition and per operation type**, not just cluster-wide averages.

## 4. Preparing the Placement Map and Representative Key Set

Before injecting faults, map out what remains if one exact domain disappears.

### 4.1. Capture Actual Topology

Collect from the test cluster:

- Nodes, roles, test IPs or endpoints, region/AZ/rack, and health status.
- Which nodes host each shard/partition; which replicas hold election votes vs. non-voting or read-only roles.
- For each partition: replication factor, quorum/election rules, read/write policies, and pre-test sync state.
- Routing tier: load balancers, routing services, `mongos`, config servers, service discovery, DNS, proxies.
- Where clients run; whether clients exist in surviving domains to run probes.
- Shared dependencies that could widen blast radius: KMS, auth, network, queues, storage, or control plane.

Never infer replica distribution from an outdated architecture diagram. Verify live placement, because autoscaling, rebalances, decommissions, or prior failovers may have shifted things.

### 4.2. Tagging Test Data

Seed synthetic data across **every shard/partition under test**, for example:

```json
{
  "_id": "fault-run-17-p1-key-001",
  "partitionId": "P1",
  "runId": "fault-run-17",
  "anchor": "seed-p1-001",
  "writeProbe": null,
  "version": 1
}
```

Do not simply mint keys with different prefixes and **assume** they land on different shards. With hashed shard keys or automatic partitioning, inspect actual routing metadata or use fixtures that target specific partitions. Some NoSQL stores do not let clients pin replica placement: in that case, use verified metadata/routing to label outcomes.

Include:

- **Read-only anchor keys:** values written and verified pre-fault to detect missing data or stale reads.
- **Write-probe keys:** dedicated documents updated repeatedly, isolated from real business flows.
- **Sample business keys:** a small set of conditional updates, unique/idempotency writes, or transactions if those paths are critical.
- **Sufficient samples per partition:** not just one key cluster-wide; pick keys reflecting real data distribution and hotspots.

Save the `key → partition → replica placement` map alongside `runId` to compare against post-incident results.

### 4.3. Expected Model When AZ-A Disappears

Suppose 100 sample keys span three groups:

| Group | Sample Keys | Replica Placement | Predicted Majority Writes After Losing AZ-A |
|---|---:|---|---|
| P1 | 40 | AZ-A, AZ-B, AZ-C | Can continue on B, C |
| P2 | 30 | AZ-A, AZ-B, AZ-C | Can continue on B, C |
| P3 | 30 | AZ-A, AZ-A, AZ-B | Lacks majority; expected unwritable |
| **Total** | **100** | | **70 keys likely remain writable** |

`70/100` is a **prediction for the sample set**, not a pre-test verdict. If config servers, routers, or auth also depend on AZ-A, `P1` and `P2` could become unserved despite surviving replicas. If weak secondary reads are allowed, `P3` reads may differ from write predictions.

## 5. Authorization and Boundaries of the Experiment

Dropping an entire failure domain can affect many processes and users. Execute only on topologies the test team **is authorized to disrupt**, such as a dedicated sandbox/staging cluster holding synthetic data with all dependencies inside approved bounds.

An execution contract should record:

```yaml
runId: "fault-run-17"
objective: "Lose AZ-A, measure read/write coverage per partition"
environment: "staging-isolated"
target:
  clusterId: "nosql-fault-cluster-01"
  namespace: "fault-run-17"
  providerAccount: "account-test"
failureDomain:
  type: "availability-zone"
  id: "az-a"
  allowedTargets:
    - "replica-p1-a"
    - "replica-p2-a"
    - "replica-p3-a1"
    - "replica-p3-a2"
data:
  type: "synthetic"
  runIdField: "fault-run-17"
  partitions: ["P1", "P2", "P3"]
workload:
  readRps: 15
  writeRps: 5
  maxConcurrentClients: 8
  requestDeadlineMs: 2000
fault:
  injectionMethod: "approved-sandbox-failure-controller"
  maxDurationSeconds: 90
  automaticRevert: true
stopWhen:
  - "Target mismatches approved list"
  - "Fault affects out-of-scope namespace"
  - "Loss of observability into surviving components"
  - "Approved error/resource thresholds exceeded"
cleanup:
  - "Restore failure domain"
  - "Verify cluster returns to expected state"
  - "Delete synthetic data after saving evidence"
```

Names, parameters, and limits are **illustrative only**. This specification does not grant permission by itself; the runner must validate real target resources and environment-owner approval.

### 5.1. Fault Injection Techniques

| Technique | What It Can Prove | Limitations |
|---|---|---|
| Stop one DB process in an isolated cluster | Reaction to losing one replica | Does not simulate full AZ loss if peers in that zone stay up |
| Network-isolate nodes of one zone via test controller | Whether surviving zones keep serving | Must scope CIDRs/pods/namespaces accurately; differs from power/storage loss |
| Shut down dedicated test VMs or nodes | Tolerance to losing multiple co-located components | Needs automated recovery and isolation from non-test assets |
| Disable test service endpoint via proxy | How app handles endpoint failover | Does not prove underlying replica placement survived |
| Simulate faults in client adapter | Retries, timeouts, circuit breakers, fallback responses | Does not prove the cluster kept quorum |

If the goal is **losing an AZ**, killing one replica and calling it a "zone outage" misrepresents the failure mode. At the same time, physical destruction isn't required: a fault controller severing communication to every replica in the test AZ suffices to test availability hypotheses, provided remaining differences are noted.

On managed services prohibiting internal manipulation, test **loss of client access from one zone**, application-zone outages, or supported regional failover; name the fault accurately rather than claiming you tested the provider's internal AZ failure.

## 6. Procedure for Testing Failure Domain Loss

```mermaid
flowchart TD
    A["Verify scope and topology"] --> B["Seed and verify representative data"]
    B --> C["Run per-partition read/write baseline"]
    C --> D{"Steady state and signals valid?"}
    D -->|No| H["Stop, fix preconditions"]
    D -->|Yes| E["Isolate approved failure domain"]
    E --> F["Measure transition and degraded state"]
    F --> G{"Stop condition breached?"}
    G -->|Yes| I["Abort fault and recover"]
    G -->|No| J["Fault duration expires"]
    J --> I
    I --> K["Measure recovery and check invariants"]
    K --> L["Save report, clean up"]
```

### Phase 0 — Preflight

Verify cluster identity, target zone to isolate, all components inside it, namespace, and test data. Record pre-test topology and replica/quorum state. Ensure operators can **disable the fault from outside the isolated domain**; a "restore" button living inside the downed AZ is unreliable.

Assign an owner, observability channels in a surviving zone, and a time limit. Confirm out-of-scope dependencies do not share the target network or cluster in ways that could suffer collateral damage.

### Phase 1 — Baseline

Run modest, approved load across all partitions. Capture at least:

- Read/write contract compliance rate per partition, not just averages.
- p50/p95/p99 latency, timeouts, and per-error-type rates.
- Primary/leader status, replica sync/lag, write concern or consistency level.
- Connection pools, route/slot ownership, queued requests, retry counts.
- Invariants on synthetic data and durably acknowledged records.

If the baseline is already failing, stop so pre-existing defects are not blamed on the simulated outage.

### Phase 2 — Losing One Domain

From a control plane outside the isolated domain, activate the registered fault and record the exact timestamp. Do not simultaneously alter shard keys, replication factors, client retry policies, or load levels; changing multiple variables ruins root-cause analysis.

Continue probing from **clients in surviving zones**. If all test clients also sit inside the isolated zone, "cannot connect" proves only that clients lost their network path, telling you nothing about whether data in other zones remained served.

Record two separate windows:

1. **Transition:** time to detect node loss, run elections, shift routes, and reconnect.
2. **Steady-state fault:** post-transition, which partitions continue satisfying the contract while the fault remains active.

If no steady phase exists because the fault duration was shorter than convergence time, report that instead of guessing.

### Phase 3 — Recovery

Disable the injector or restore nodes/network per approved procedure. Monitor:

- Whether replicas and quorums return to expected state.
- Whether read/write coverage returns to baseline within committed time.
- Whether replication lag, backlogs, caches, and routes catch up.
- Whether pre-fault ACKed documents remain intact and `UNKNOWN` writes are resolved.
- Whether duplicates, wrong overwrites, ordering bugs, or reconnect retry storms occur.

Consider recovery complete only when **both data and application** stabilize. A node showing "healthy" on a dashboard is insufficient if a subset of keys remains unserved through the API.

## 7. Measuring Read and Write Coverage by Data Range

### 7.1. Structure of a Probe Result

Each probe should log:

| Field | Meaning |
|---|---|
| `runId` | Experiment ID isolating test traffic |
| `timestamp`, `phase` | Baseline, transition, steady fault, post-recovery |
| `clientZone` | Domain from which the client issued the probe |
| `key`, `partitionId` | Target key and partition |
| `operation` | `READ` / `WRITE` / `CAS` / `TXN` |
| `consistency` | Read concern, write concern, consistency level, or API contract |
| `result` | `PASS`, `DEGRADED`, `FAIL`, `UNKNOWN` |
| `errorType` | Timeout, no leader, unavailable, throttled, conflict, stale data, etc. |
| `latencyMs` | Client-measured elapsed time, including retries if any |
| `attempts` | Driver/service attempt count |
| `observedVersion` | Value/version observed on read |

`UNKNOWN` is critical for writes: timeouts can occur **after the server committed**, so never treat a client exception as proof a write failed.

### 7.2. Probe Logic Example

The example below illustrates the Java MongoDB driver against a pre-seeded synthetic collection. It injects no infrastructure faults and should run only after confirming the target is the proper test environment.

```java
import com.mongodb.MongoException;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import java.util.List;
import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

record ProbeKey(String partitionId, String id, String anchor) {}

public final class PartitionCoverageProbe {
    private final MongoCollection<Document> probes;

    public PartitionCoverageProbe(MongoDatabase database) {
        this.probes = database.getCollection("fault_probes")
                .withReadPreference(ReadPreference.primary())
                .withReadConcern(ReadConcern.MAJORITY)
                .withWriteConcern(WriteConcern.MAJORITY);
    }

    public void sample(List<ProbeKey> keys, String runId) {
        for (ProbeKey key : keys) {
            try {
                Document item = probes.find(eq("_id", key.id()))
                        .maxTime(2, TimeUnit.SECONDS)
                        .first();

                boolean readOk = item != null
                        && key.anchor().equals(item.getString("anchor"));

                // Each key belongs to the test dataset; repeated $set with the
                // same value avoids multiplying side effects after a timeout.
                UpdateResult write = probes.updateOne(
                        eq("_id", key.id()),
                        set("lastProbeRun", runId));

                boolean writeOk = write.getMatchedCount() == 1;
                System.out.printf(
                        "partition=%s key=%s read=%s write=%s%n",
                        key.partitionId(), key.id(), readOk, writeOk);
            } catch (MongoException e) {
                System.out.printf(
                        "partition=%s key=%s result=UNKNOWN_OR_FAILED cause=%s%n",
                        key.partitionId(), key.id(),
                        e.getClass().getSimpleName());
            }
        }
    }
}
```

This is a **conceptual sample**, omitting scope guards, metric exporters, overall request timeouts, pacing schedules, post-timeout commit reconciliation, and connection tuning. In a full test harness:

- Use only seeded keys verified to belong to the test namespace.
- Record latency and timestamps per operation independently; prevent one stalled read from halting the entire sequential probe loop.
- Classify read and write outcomes **separately** instead of catching both under one exception handler.
- Enforce client/application deadlines aligned with service contracts; query `maxTime` alone does not bound network or server-selection phases.
- Log every `UNKNOWN` error and reconcile post-recovery; `$set` makes test-field retries safe without replacing idempotency on real business mutations.

For DynamoDB, use `GetItem`/`UpdateItem` or conditional `PutItem` on a test table; for Cassandra, query by partition key at the defined consistency level; for Redis Cluster, seed keys covering each hash-slot group and run permitted commands. The key rule is **binding probes to real partitions and consistency constraints**.

### 7.3. Sample Results Table

Suppose we probe the 100 keys from Section 4.3 after the transition window:

| Partition | Keys | Reads Meeting Contract | Writes Meeting Contract | Notes |
|---|---:|---:|---:|---|
| P1 | 40 | 40 | 40 | Elected new primary, resumed serving |
| P2 | 30 | 30 | 30 | Retained quorum on B/C |
| P3 | 30 | 0 | 0 | No valid primary via tested API |
| **Total** | **100** | **70/100 = 70%** | **70/100 = 70%** | Applies only to sampled keys and defined contract |

During the **transition window**, `P1` or `P2` may temporarily fail probes, pushing window coverage below 70%. If secondary reads are allowed, `P3` might return stale values; report `eventual/stale read success` separately rather than equating it with strong reads.

Another useful view is a "heat map":

```text
              Baseline   AZ-A Lost (transition)   AZ-A Lost (steady)   Recovery
P1 / READ       OK            FAIL/RETRY              OK                  OK
P1 / WRITE      OK            FAIL/RETRY              OK                  OK
P2 / READ       OK            OK/RETRY                OK                  OK
P2 / WRITE      OK            OK/RETRY                OK                  OK
P3 / READ       OK            FAIL                    FAIL                OK
P3 / WRITE      OK            FAIL                    FAIL                OK
```

This is illustrative; fill it from real run data. Notably, if `P3` remains readable under weaker settings, add a freshness column and state the exact read path.

## 8. Metrics to Collect During Failure Domain Loss

### 8.1. Client-Side Metrics

- Request success rate by partition/key range and client zone.
- Contract-compliant `READ` and `WRITE` rates, p50/p95/p99 latency, retry counts.
- Specific error codes: timeout, no leader, server-selection failure, throttling, connection reset, conflict.
- In-flight requests, queue depth, connection pool wait time.
- Time from **fault start to first error**, first error to steady serving, and restore to baseline.
- Writes with `UNKNOWN` outcomes queued for post-fault verification.

### 8.2. Cluster-Side Metrics

- Surviving members/replicas and leader election state.
- Current quorum per replica group.
- Replication lag, oplog/commit-log/apply backlog depending on engine.
- Shard/partition ownership, routing metadata, count of leaderless partitions.
- CPU, memory, disk I/O, network, and connection counts on **surviving nodes**; failover shifts extra load onto them.
- Client retry rates hitting the cluster; uncontrolled retries can topple surviving domains.

### 8.3. Recovery Metrics

Two concepts to define clearly:

- **RTO (Recovery Time Objective):** target time to restore service after disruption. Define both start timestamp and "recovered" criteria—e.g., all partitions meeting SLO continuously over a window.
- **RPO (Recovery Point Objective):** acceptable data loss during recovery; verify against durably acknowledged writes.

Never declare "recovered" from one successful response. If `P1` recovers in 8 seconds while `P3` takes 4 minutes, recovery time for the full dataset is when **`P3`** meets recovery criteria, unless business SLAs explicitly partition SLOs by shard.

## 9. Combining Load to Find Fault-Tolerance Limits

A system may survive an AZ failure at low traffic yet collapse when traffic from the lost AZ shifts onto surviving nodes. That is why two stages help:

**Survivability test:** hold modest, steady load to verify replication, quorum, and routing behave as designed.

**Post-fault capacity test:** raise load to **approved** levels to verify surviving components have enough CPU, network, I/O, connections, and read/write capacity.

Suppose pre-fault the system serves 300 req/s evenly across three AZs (~100 each). When one AZ drops and all traffic shifts to the two remaining AZs, each may need to handle ~150 req/s. This is an illustrative average calculation—never assume real routing balances evenly or every shard stays servable.

Specify every dimension of the scenario:

| Aspect | Questions to Lock Down |
|---|---|
| Workload | Read/write ratio? Payload sizes? |
| Key distribution | Uniform, Zipf/hot keys, or concentrated on a few partitions? |
| Client location | Running in surviving zones; fallback endpoints available? |
| Load level | Baseline, post-failover load, and maximum permitted cap |
| Retries | Max attempts, backoff, jitter, idempotency, deadlines |
| Duration | How long in transition vs. steady fault? |
| Stop conditions | Resource thresholds, out-of-scope error spillover, loss of observability |

When combining faults and load, do not jump to blaming quorum if requests fail due to client pool exhaustion. Analyze both **datastore errors** and **service saturation**. Both can happen together, yet their fixes differ completely.

## 10. Additional Scenarios Worth Testing

### 10.1. Losing a Primary-Hosting Domain vs. Secondary-Only Domain

Losing an AZ holding primaries triggers elections and rerouting, disrupting writes. Losing an AZ holding only secondaries causes less immediate disruption yet cuts remaining fault tolerance and can raise replication lag. Comparing both under equal load reveals transition times and retry tuning needs.

Never treat "losing a secondary caused zero errors" as zero impact. After the first failure, the system may be **one more fault away from losing quorum**—a reduced-redundancy state reports must highlight.

### 10.2. Losing the Domain Hosting Routers or Control Plane

If every API/router connects through an endpoint living solely in AZ-A, losing AZ-A cuts clients off from `P1`/`P2` even though their data replicas survived. Verify:

- Do routers/load balancers have instances in surviving domains?
- Do DNS/service discovery return healthy endpoints?
- Are shard ownership metadata and auth/KMS still reachable?
- Does the client library refresh topology and retry within deadline?

This is a **data-serving path failure**, distinct from shard quorum loss.

### 10.3. Losing a Domain During Rebalance or Repair

In some systems, replicas are actively moving or repairing when a fault hits. Replica placement may be mid-transition and differ from assumptions. Capture live topology right before injecting the fault; if background maintenance runs, document it or test it as an explicit scenario.

Never replace checking **that all partitions hold eligible replicas and finished syncing** with merely checking "all nodes are healthy."

### 10.4. Writes ACKed Pre-Fault and Unknown Outcomes

Maintain two verification sets:

- **Durably acknowledged pre-fault:** must survive recovery under the durability contract.
- **Client timeouts around the fault:** may or may not have committed; reconcile via request/idempotency keys, and never lump them automatically into data loss.

For ordering workflows, verify both "zero duplicate orders" and "zero double inventory decrements." One readable shard does not prove multi-shard transactions work if another participating shard lost quorum.

### 10.5. Split-Brain and Weak Read Modes

A system that halts writes on quorum loss prevents two sides from accepting conflicting mutations. Thus **write failures inside a quorum-lost region can be correct behavior**. Tests must prove fail-closed enforcement and that two valid primaries/leaders never accept conflicting writes simultaneously.

In systems permitting multi-region writes or eventual consistency, test conflict resolution, tombstones, and versioning after healing. Never apply "zero failed requests" as a universal pass bar across every consistency model.

## 11. Practice Scenario: Losing AZ-A in a Three-Shard Cluster

**Context:** A product catalog app stores three partitions `P1`, `P2`, `P3` on a test cluster. `P1`/`P2` place replicas in A/B/C; `P3` places two replicas in A and one in B. The app reads/writes through routers in B and C. Synthetic data holds 100 keys split `P1: 40`, `P2: 30`, `P3: 30`.

**Contract:** Reads hit primary with appropriate read concern; writes require majority ACK; all operations carry client deadlines. The test affects only registered test resources in AZ-A of an isolated environment.

### Execution Requirements

1. Record shard configs, replica roles, and placement; confirm quorum, routers, and config servers keep running when AZ-A is isolated.
2. Seed keys tagged with `runId`, verify mapping to `P1`/`P2`/`P3`, and record anchor values for every key.
3. Run baseline across several consecutive windows; record per-partition read/write coverage and p95/p99.
4. Trigger the AZ-A fault via an approved, auto-reverting controller; continue probing from B/C.
5. During the fault, capture transition vs. steady-state coverage and error types; separate definite failures from `UNKNOWN` outcomes.
6. Disable the fault, wait for replica sync, and measure recovery times per shard and for the entire dataset.
7. Reconcile pre-fault ACKed records, resolve `UNKNOWN` writes, and verify zero duplicate test records or lost updates.
8. Produce a report with coverage tables, latency-over-time charts, fault timeline, failure reasons, and cleanup steps.

### Example Results Table to Fill Post-Run

| Phase | P1 Read/Write | P2 Read/Write | P3 Read/Write | Notes |
|---|---|---|---|---|
| Baseline | 100% / 100% | 100% / 100% | 100% / 100% | All sample keys meet contract |
| 0–10 s post-fault | From measurements | From measurements | From measurements | Election may be in progress |
| 10–90 s | From measurements | From measurements | From measurements | Measure steady degraded state |
| Post-restore | From measurements | From measurements | From measurements | Observe until stabilized |

These time intervals are illustrative; never preset election or recovery durations before observing real evidence. Adjust window sizes so sample counts remain meaningful for p95/p99.

### Analysis Questions

1. Why can two surviving replicas in B/C protect `P1`, while one surviving replica in B cannot protect `P3`?
2. If `P1` stays writable while p99 latency multiplies severalfold, should you report "available" or "degraded"? How does the SLO contract decide?
3. If 70% of sample keys remain readable/writable, can you conclude "70% of production data stayed available"? What weights and facts are missing?
4. A write timed out right as AZ-A dropped, and post-recovery the record exists. How should a data-loss evaluation classify this?
5. If the sole router lives in AZ-A, why are surviving replicas in B/C still insufficient to keep the API serving?
6. How do you prove the test genuinely isolated all of AZ-A rather than merely stopping one process?

## 12. Post-Run Conclusion Report Template

A useful report captures enough context for others to reproduce results and separate design defects from test-environment issues:

```yaml
runId: "fault-run-17"
environment: "staging-isolated"
topologySnapshot: "artifact://run-17/topology"
fault:
  domain: "az-a"
  type: "isolated-zone-network"
  start: "2026-11-14T10:00:00Z"
  end: "2026-11-14T10:01:30Z"
workload:
  requestDeadlineMs: 2000
  readRps: 15
  writeRps: 5
  partitions: ["P1", "P2", "P3"]
coverage:
  baseline: "artifact://run-17/baseline.csv"
  transition: "artifact://run-17/transition.csv"
  duringFault: "artifact://run-17/during-fault.csv"
  afterRecovery: "artifact://run-17/recovered.csv"
observed:
  quorumByPartition: "artifact://run-17/quorum.json"
  latencyAndErrors: "artifact://run-17/metrics"
  ambiguousWrites: "artifact://run-17/ambiguous-writes.csv"
assertions:
  acknowledgedDataRetained: "PENDING_EVIDENCE"
  requiredCoverage: "PENDING_EVIDENCE"
  recoveryWithinObjective: "PENDING_EVIDENCE"
cleanup:
  injectorDisabled: "PENDING_EVIDENCE"
  clusterRestored: "PENDING_EVIDENCE"
  syntheticDataRemoved: "PENDING_EVIDENCE"
```

`PENDING_EVIDENCE` reminds operators to mark `PASS` only after observing and reconciling real data. `artifact://` paths illustrate storage locations rather than pre-existing links.

### Common Misinterpretations

| Inaccurate Interpretation | What Else Must Be Checked |
|---|---|
| "Cluster is green, so all data is served" | Check per-shard/partition coverage and API paths |
| "Two of three nodes survived, so we're fine" | Do those two belong to the **same replica group** and hold votes? |
| "An older read succeeded, so data is fully available" | Check consistency level, freshness, and write capability |
| "30% probe failures means 30% data loss" | Unavailable does not mean lost; do probes represent real data? |
| "Stopping one pod proved single-AZ tolerance" | A pod is one process; an AZ holds multiple shared dependencies |
| "Fault was turned off, so recovery is done" | Did quorum, backlogs, latency, and invariants return to baseline? |
| "Zero errors despite no primary" | Are reads hitting caches/stale replicas or skipping affected keys? |
| "Every timeout is a failed write" | Reconcile writes with undetermined commit outcomes |
| "Steady total RPS is enough" | One hot shard may be 100% down while others stay healthy |

**The core deliverable of this test** is a time-indexed map: *which failure domain dropped, which partitions retained replicas/quorum, which keys continued meeting read/write contracts, why regions degraded, and how long recovery took*. Combining this map with data invariants and load limits gives the team solid evidence to judge whether the NoSQL system survives failure-domain loss as promised.
