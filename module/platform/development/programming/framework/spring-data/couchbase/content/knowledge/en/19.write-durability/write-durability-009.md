# Testing Node Failures in a Controlled Lab Environment with Spring Data Couchbase

> **Chapter:** Write Durability  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer in Spring Data with document mapping, repositories, `CouchbaseTemplate`, and SQL++; designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Design a **failure drill** for Couchbase without confusing testing node failures with testing HTTP client timeouts.
2. Build an **isolated staging/lab** environment with eligible buckets, Data nodes, replicas, and workloads to evaluate Sync Writes.
3. Prepare a preflight checklist, approvers, stop conditions, rollback plan, and evidence sources before injecting faults.
4. Distinguish **node crash**, network loss, hard failover, graceful failover, auto-failover, node restart, recovery, and rebalance.
5. Calculate majority for 0, 1, and 2-replica buckets and recognize the unsupported Sync Writes limit on 3-replica buckets per current Server docs.
6. Verify **survival of acknowledged mutations**, **degraded-state write availability**, **latency**, and **recoverability** using separate criteria.
7. Use the Java SDK, Spring Data repositories, `CouchbaseTemplate`, and reactive APIs to drive workloads with stable IDs, log outcomes, and reconcile.
8. Understand why `AmbiguousTimeoutException` or `DurabilityAmbiguousException` proves neither that a mutation definitely committed nor that it definitely did not commit.
9. Build CAS/idempotency tests, monitor p95/p99, classify errors, audit duplicates, measure RPO/RTO, and verify replica restoration.
10. Translate lab findings into configuration proposals, runbooks, and acceptance criteria reviewable by DBA/SRE, QA, and business owners.

## 2. Safety Rule: Fault-Test in a Lab, Never in Production

This lesson describes **how to design and observe** fault injection in a Couchbase cluster **dedicated strictly to testing**. Actions that disrupt Data nodes may only be executed by authorized personnel following a runbook in a permitted environment. **Never run any node-stop, hard failover, or network isolation commands in production** to complete a lesson.

### 2.1. Permitted scope boundaries

A valid experiment should have:

- An **independent lab** Couchbase cluster sharing zero Data/Index services with production.
- **Synthetic** buckets and data containing no real customer records or secrets.
- Separate network/DNS, credentials, resources, and quotas.
- Coordinator: QA/test owner; cluster owner: DBA/SRE; application owner: developer.
- Agreed schedule and rollback; never arbitrarily prolong a fault.
- Pre-fault test snapshot/backup and rehearsed recovery steps.
- Bounded load so shared infrastructure is unaffected.
- Pre-agreed stop conditions before execution.

### 2.2. Non-negotiable stop conditions

Halt fault injection and switch to recovery if:

1. Any sign appears that test traffic leaked to production or a shared environment.
2. The cluster loses a viable recovery path under the plan.
3. Test data loss exceeds the allowed scenario and obstructs evidence collection.
4. CPU/disk/network reach dangerous levels that put node recovery at risk.
5. Rebalance/failover occurs outside the approved scope.
6. Monitoring, logs, or correlation are lost, making outcome classification impossible.
7. Any infrastructure owner requests a stop.

**The goal of a failure drill is not to keep the cluster down as long as possible**, but to induce a predefined event, measure impact, and **recover verifiably**.

## 3. What Must Be Proven: Four Different Contracts

Suppose an order-creation service targets:

~~~text
Bucket: commerce_test
Scope: sales
Collection: orders
Document key: tenant::lab::checkout::run-42-0001
~~~

A `insert(... MAJORITY)` mutation that succeeded before a node fault can be evaluated through four questions:

| Contract | Measurable question | Evidence |
|---|---|---|
| **Write durability** | Was the mutation acked by the SDK at the effective level? | `MutationResult`/response, bucket policy, logs |
| **Data survival** | After failover, is the acked document still accessible in its expected state? | KV get by ID, fingerprint/checksum |
| **Write availability** | Can new mutations still meet requirements while a Data node is missing? | Success/error rates split by level and vBucket |
| **Recovery** | How long until the service and initial redundancy return? | Routing, node/vBucket health, rebalance, RTO |

An experiment measuring only "HTTP endpoint returned 200" is **not enough** to conclude data survived node loss. Conversely, a `GET` failing during a two-second ownership switch is not enough to conclude data was permanently lost.

### 3.1. RPO and RTO must be bound to scenarios

- **RPO:** the portion of writes already reported as successful that the environment still accepts losing in a defined incident.
- **RTO:** time for the service to return to minimum serving criteria per SLO.
- **Redundancy recovery time:** time to restore **pre-fault replica count and placement**. This can exceed API RTO.

Never state RPO=0 or RTO=0 unconditionally without specifying **one Data node failure**, **two Data nodes**, **rack/zone loss**, or **full cluster loss**.

## 4. Minimum Lab Architecture and Input Variables

Couchbase uses vBuckets with one active and a bucket-configured number of replicas. To run quorum tests, look at **Data node count**, not just total node count.

~~~mermaid
flowchart LR
    Load["Test driver<br/>JUnit / Spring Boot"]
    SDK["Couchbase Java SDK"]
    A["Data node A<br/>Active V42"]
    B["Data node B<br/>Replica V42"]
    C["Data node C<br/>Replica V42"]
    Monitor["Metrics + event timeline"]
    Load --> SDK --> A
    A -->|"Replication"| B
    A -->|"Replication"| C
    A -.-> Monitor
    B -.-> Monitor
    C -.-> Monitor
    Load -.-> Monitor
~~~

Experiment configuration table:

| Lab group | Data nodes | Bucket replica count | Majority | Primary test |
|---|---:|---:|---:|---|
| **A — API learning** | 1 | 0 | 1/1 | Baseline write and read; **does not** verify HA |
| **B — one replica** | 2 | 1 | 2/2 | When one copy becomes unavailable, durable writes may fail majority |
| **C — two replicas** | 3 | 2 | 2/3 | Test one copy temporarily unavailable plus failover/recovery |
| **D — unsupported config** | ≥4 | 3 | Not applicable | Negative test for Sync Writes limit per current Server |

**Current Couchbase Server supports Sync Writes with at most two replicas.** A bucket configured with 3 replicas can serve regular replication, yet operations requesting synchronous durability are unsupported. This is a **negative test**, not a way to boost durability.

### 4.1. Three total nodes may not be enough

Example lab:

~~~text
Node A: Data + Query
Node B: Query + Index
Node C: Index

Actual Data nodes = 1.
~~~

Even though the UI displays three nodes, this lab **does not** have three Data copies for a 2-replica bucket. Query/Index replicas also do not participate in KV durable write majorities.

### 4.2. Configured replicas are not healthy replicas

`replicaNumber=2` is a placement target. It does not prove the cluster created active + 2 replicas right after adding a node or before rebalance. Before testing, verify **vBucket placement**, replica health, active ownership, and node service assignments.

### 4.3. Separate failure domains

Where possible, place Data nodes across distinct hosts/zones or Server Groups to evaluate failures by failure domain. Three containers on the same host are a **node/process availability experiment**, not proof of surviving physical host or zone loss.

## 5. Selecting Bucket Types and Durability Levels Before Fault Injection

Java SDK 3.x provides:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
~~~

| Level | Condition before success | Lab prerequisites |
|---|---|---|
| `NONE` | No extra synchronous durability requested by mutation (subject to bucket minimum) | Regular write baseline |
| `MAJORITY` | Majority of relevant copies acknowledge mutation in memory per protocol | Eligible replicas/quorum |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Majority and active persist | **Couchbase bucket** with persistence |
| `PERSIST_TO_MAJORITY` | Persist across majority of relevant copies | **Couchbase bucket**, eligible storage/replicas |

With an **Ephemeral bucket**, `MAJORITY` can be tested when topology supports it, yet levels requiring disk persistence are unsuitable. Never use an Ephemeral lab to draw conclusions about `PERSIST_TO_MAJORITY` on a Couchbase bucket.

### 5.1. Minimum durability on the bucket

A bucket may set a minimum level. When a client requests less than the minimum, the server still enforces the stronger level. This affects test design:

~~~text
Bucket minimum: MAJORITY
Client writes with DurabilityLevel.NONE

INVALID conclusion:
"This was definitely a NONE write."
~~~

Experiments must record both **client requested level** and **bucket minimum level**, not just the enum name in code. To compare `NONE` and `MAJORITY` baselines, use an appropriate verified bucket policy in an isolated lab.

### 5.2. Never downgrade levels in error handlers

If verifying `PERSIST_TO_MAJORITY` during node faults, never catch a timeout and retry with `NONE` to boost success rates. That is **a different experiment** with different data-loss risk.

## 6. Preflight: Experiment Charter Before Running

Example test charter:

~~~yaml
experimentId: cb-durability-node-fault-2026-11-25-01
environment: isolated-staging
owner:
  application: order-team
  cluster: database-sre
  observer: qa-team
scope:
  bucket: commerce_test
  scope: sales
  collection: orders
  service: order-api-lab
topology:
  dataNodes: 3
  replicas: 2
  bucketType: couchbase
  requiredDurability: MAJORITY
fault:
  target: one designated Data node
  kind: controlled-node-unavailability
  maxDurationSeconds: 90
successCriteria:
  preFaultAckedDocsSurvive: true
  noDuplicateBusinessCommands: true
  recoveryReplicaPlacementVerified: true
stopOn:
  - wrong-environment
  - unexpected-second-node-failure
  - loss-of-observability
  - cannot-recover-with-runbook
~~~

This is a **plan template, not a configuration read automatically by Couchbase or a test runner**. Timings/node counts are lab examples requiring authorized sign-off.

### 6.1. Assets to prepare

1. Lab node/service inventory and monitoring URLs.
2. Bucket snapshot, active/replica vBucket map, server groups.
3. Bucket type, `replicaNumber`, minimum durability, and fallback status.
4. Couchbase Server/Capella and Java SDK/Spring Data versions.
5. Seed data with known IDs, fingerprints, and CAS as needed.
6. Independent load generator with ops/s and concurrency caps.
7. Synchronized dashboards/clocks across the timeline.
8. Fault orchestration and rollback sequence controlled by DBA/SRE.
9. Owner per metric and test report storage location.
10. Clean-up rules for test data after completion.

### 6.2. Explicitly state "what is NOT tested"

A 3-Data-node lab on a single host does not test full host loss. A network isolation test proves only reaction to that network partition, not disk corruption. An intra-cluster failover test does not test regional DR loss.

Document these limits in the final report.

## 7. Classifying Fault Injection Before Execution

| Simulated fault | What does it resemble? | What cannot be inferred automatically? |
|---|---|---|
| **Restart Data process** | Temporary service loss, disk may survive | Permanent physical node/disk loss |
| **Stop a Data node in lab** | Node temporarily unavailable | Auto-failover definitely occurred |
| **Controlled network partition** | Client/cluster cannot reach a node | Data was lost; all partitions share identical semantics |
| **Lab admin-triggered hard failover** | Removes failed node from membership | Graceful handoff |
| **Lab admin-triggered graceful failover** | Planned role transfer | Sudden node crash |
| **Rebalance after topology change** | Moves/restores active and replica placements | Backups or historical recovery |
| **Throttle/block lab storage I/O** | Persistence bottleneck | Total disk failure or wrong durability level |
| **Drop response after commit in test proxy** | Client encounters ambiguous outcome | Real node failed over |
| **Kill HTTP client/request** | Caller stops waiting | Server rolled back KV mutation |

Do not lump all fault types into one "error / no error" chart. Each fault creates a **different scenario and different observation conditions**.

### 7.1. Who triggers the fault?

- DBA/SRE orchestrates **Data nodes, failover/rebalance, and disk/network** in the lab.
- Application QA/developers orchestrate **test drivers, request timeouts, and fault proxies**.
- Product/business owners approve **simulated data-risk levels** and acceptance criteria.

This lesson omits destructive commands that could be accidentally pasted into production. Concrete action buttons/scripts belong in a dedicated runbook with target-lab checks.

### 7.2. Never run two indistinguishable faults at once

If you simultaneously stop a Data node and throttle replica disk I/O and see timeouts, you cannot distinguish quorum loss from persistence bottlenecks. Start with **one fault at a time** after collecting a baseline, and only combine faults in approved advanced scenarios.

## 8. Organizing Tests into Phases with Clear Milestones

~~~mermaid
flowchart TD
    Pre["PREPARE<br/>Verify environment, backups, and telemetry"]
    Base["BASELINE<br/>Write and verify healthy data"]
    Inject["INJECT<br/>One node fault per runbook"]
    Observe["OBSERVE<br/>Error classes, latency, KV reads"]
    Recover["RECOVER<br/>Restore node and rebalance"]
    Verify["VERIFY<br/>Data, replica placement, business invariants"]
    Report["REPORT<br/>RPO, RTO, exceptions, limits"]
    Pre --> Base --> Inject --> Observe --> Recover --> Verify --> Report
~~~

### 8.1. PREPARE

Ensure permissions, lab-only isolation, zero out-of-scope traffic, and rollback readiness. Capture vBucket config/distribution **before** injecting the fault.

### 8.2. BASELINE

Write N documents with **stable IDs**, recording which mutations received SDK success. Verify KV reads and checksums/fingerprints. Record p95/p99, throughput, timeout counts, and replica health.

### 8.3. INJECT

DBA/SRE executes **one** approved action on the designated lab Data node. Record timestamps and evidence that the environment changed. Never equate "command ran" with "vBuckets failed over."

### 8.4. OBSERVE

Keep load low/bounded. Separate outcomes: success, explicit failures, ambiguous, duplicates, CAS conflicts. Re-read IDs that **succeeded before the fault** and record state.

### 8.5. RECOVER

Undo network/process faults and run recovery/rebalance per runbook as needed. Never wipe and recreate the cluster and call it "recovered" if the test measures real-fault RTO.

### 8.6. VERIFY and REPORT

Cross-check document IDs/fingerprints, confirm zero duplicate business commands, verify actual replica placement and service health. Report **untested scenarios** as well.

## 9. Separating Three Test Datasets by Timing

To interpret outcomes, create data with easily grouped names and IDs:

~~~text
run-42::before::0001 ... before::0100
run-42::during::0001 ... during::0100
run-42::after::0001  ... after::0100
~~~

| Group | When written | What it evaluates |
|---|---|---|
| **Before** | Before node fault; received `MutationResult` success | Survival of **acked** writes after failover |
| **During** | While node is missing/failing over/switching owners | Write availability, error classification, ambiguous outcomes |
| **After** | After recovery/rebalance | Restored write capability and redundancy |

### 9.1. Why save the `before` set?

Without storing the list of IDs confirmed before the incident, "reading many documents" does not prove **all acked writes** remained intact.

Store the `before` set with fingerprints, expected fields, and requested durability in a **reliable test artifact outside the faulted Couchbase bucket**. No sensitive data is needed.

### 9.2. Do not apply identical SLAs to every phase

`During` may produce expected errors when quorum is lacking. A successful test might be **the server refusing to acknowledge writes without meeting durability**. Never set "100% write success during fault" on a topology incapable of reaching majority.

## 10. Single Data-Node, No-Replica Lab: Baseline and Negative Guarantee

Lab A:

~~~text
Data nodes: 1
Bucket replicaNumber: 0
Majority: 1/1
~~~

A `MAJORITY` mutation can return success under 1/1 majority. Yet if the sole node is permanently lost, there is no replica to promote.

Therefore:

- Use this lab to validate Spring Data mapping, SDK options, keyspaces, and basic CRUD.
- **Never use it as proof of Data-node fault tolerance**.
- If a process-restart test preserves the Couchbase bucket's disk, data may still be visible after restart; that is **recovery from local storage**, not proof of replica failover.
- Avoid destroying real test-cluster data unnecessarily; use modeled failure analysis and document limits clearly.

### 10.1. Negative tests differ from failed tests

A finding like "no replica exists to save data if the sole node/disk vanishes" is a **recognized architectural boundary**, not a reason test automation must always fail red. Acceptance criteria must state expectations upfront.

## 11. Two Data-Node, One-Replica Lab: 2/2 Majority

Lab B:

~~~text
Node A: active vBucket V42
Node B: replica vBucket V42
Bucket replicaNumber=1
Required majority=2
~~~

**Normal:** A and B satisfy majority; `MAJORITY` mutations can complete.

**Replica B unavailable:** A may still serve KV; yet durable writes on the affected vBucket lack 2/2 and **must not be assumed able to report success at that level**.

### 11.1. The experiment must verify two things

1. **Pre-fault acked writes:** when failover/recovery conditions are valid, does data survive per level guarantee?
2. **New writes in degraded state:** how does the system handle missing majority? It may time out, report durability unavailable/impossible, or report ambiguous depending on timing.

The two are independent. Old data surviving does not mean majority writes can continue before the replica recovers.

### 11.2. Auto-failover eligibility on a two-node lab

Do not assume a two-Data-node cluster auto-fails over identically to larger clusters; Couchbase has specific membership, edition, auto-failover policy, and safety requirements. Use **actual failover state** in logs/UI as evidence rather than inferring from stopping one process.

### 11.3. Valid conclusion

"If a vBucket lacks one of its two copies, mutations requiring 2/2 majority cannot succeed at that level under normal conditions." Do not overgeneralize that **all endpoints** or **all vBuckets** failed simultaneously, or that rollback/restore occurred.

## 12. Three Data-Node, Two-Replica Lab: 2/3 Majority

Lab C:

~~~text
Node A: active V42
Node B: replica V42
Node C: replica V42
Required majority=2/3
~~~

Try making one replica unavailable in the lab and observe:

- If active and the other replica remain healthy, a `MAJORITY` mutation **can** still reach 2/3.
- If active is lost, the cluster may promote a replica after failover per policy/protocol, with a brief routing transition window.
- Pending writes or dropped responses during ownership changes can be **ambiguous**.
- After the fault, redundant copies may drop; recovery/rebalance is needed to restore redundancy.

### 12.1. Why not promise 2-node tolerance?

A mutation M is acked when A and B hold M, while C has not caught up yet. If **A and B** are removed before C receives M, M can be lost even though the client received `MAJORITY` success. This is durability's limit when losing the nodes holding the majority.

Treat this experiment as a **negative guarantee on multi-node failure sequences**, not an excuse to randomly break multiple nodes in production.

### 12.2. Node failure order determines the outcome

"One node failed" says too little:

- Did that node hold active or replica?
- Had the third replica received the mutation?
- Was only one node failed over, or multiple sequentially?
- Did active promotion and rebalance happen between faults?

The test report must log **fault timeline and replica state**, not merely how many nodes stopped.

## 13. Persistence Levels: Test Disk I/O Separately from Quorum Loss

For `MAJORITY_AND_PERSIST_TO_ACTIVE` or `PERSIST_TO_MAJORITY`, the lab must use a **Couchbase bucket** with supported persistence; Ephemeral buckets do not satisfy these two levels.

| Scenario | Variable perturbed | Evidence |
|---|---|---|
| `MAJORITY`, healthy replicas | In-memory replication ack | KV p95/p99 and success |
| `MAJORITY`, replica lost | Quorum achievability | Errors/timeouts on affected vBuckets |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Adds persistence on active | Active disk latency |
| `PERSIST_TO_MAJORITY` | Persistence across majority | Active/replica disk latency |
| Ephemeral + persist level | Unsupported level | Configuration error; no blind retries |
| Node restart keeping disk | Local storage recovery | Engine-level recovery, not DR |

Do not simultaneously change durability, throttle disks, and isolate nodes; otherwise quorum shortages and persistence bottlenecks become indistinguishable. Hold document size, concurrency, and key distribution constant when comparing p95/p99.

### 13.1. No fixed latency multiplier per level

`PERSIST_TO_MAJORITY` can be slower than `MAJORITY` because it waits on disks across multiple copies, yet there is no universal "N times slower" ratio across all clusters. Observe disk I/O, inter-Data-node networking, and pending writes under representative loads.

## 14. Hard Failover, Graceful Failover, Recovery, and Rebalance

| Event | State to prove | Must NOT infer |
|---|---|---|
| Stop node/process | Node unresponsive | Cluster auto-failed over |
| Hard failover | Node removed from membership; replicas may promote | Full replica count restored immediately |
| Graceful failover | Planned role handoff | Identical to sudden crash |
| Automatic failover | Cluster auto-failed over per policy | No need to verify `maxCount`/quorum |
| Node recovery | Node rejoins per protocol | Stale data on node automatically becomes authoritative |
| Rebalance | Data owners/copies redistributed | Historical backup recovery |

**Stopping a Data process and failover are two separate events.** To measure failover RTO, record node loss timestamp, Cluster Manager failover confirmation timestamp, and API service resumption timestamp.

### 14.1. API recovery does not mean redundancy recovery

Example: active A is lost, replica B is promoted, and the SDK resumes reads/writes. Yet redundant copy count may still be lower than when healthy. Distinguish:

- `T_api_recovery` — API meets minimum serving criteria.
- `T_replica_restoration` — after recovery/rebalance, vBucket copies match target.

These two milestones can be far apart. Experiments must report both.

### 14.2. Multi-node faults are a separate scenario

Couchbase docs warn that a majority-acked mutation can still be lost if **all Data nodes holding that mutation's majority are failed over before the third copy catches up**. Run this negative scenario only in a disposable lab with explicit approval; never force production to "prove" it by failing over two nodes.

Where supported by edition, review `maxCount` and `failoverPreserveDurabilityMajority`. Never disable policies just to force an outcome.

## 15. Inspecting Cluster State via Read-Only Sources

DBA/SRE should supply dashboards, snapshots, or read-only REST outputs where appropriate. The application tier does not need admin credentials.

| Attribute | Used to answer |
|---|---|
| Bucket type | Does it support persistence-requiring levels? |
| `replicaNumber` | How many Data replicas are desired? |
| Actual vBucket map | Which nodes currently hold active/replicas for test keys? |
| Data node count | Are there enough hosts to place copies? |
| Server Groups | Are copies separated across failure domains? |
| Minimum bucket durability | Does the server enforce a stronger level than the client? |
| Fallback state | Could success degrade to active ack? |
| Auto-failover policy | Will failover trigger automatically, and with what limits? |
| Rebalance status | Has the cluster finished redistributing? |

Example bucket-reading endpoint on self-managed server:

~~~text
GET /pools/default/buckets/commerce_test
~~~

Field names and APIs may differ by version/managed deployment. Never include admin passwords in logs, code examples, or shared artifacts; on Capella, use provided APIs/consoles. Never treat one healthy vBucket as representative of the entire bucket.

## 16. Java SDK: A Baseline JUnit Test, Not Fault Injection Yet

Java SDK 3.x example with `orders` already bootstrapped to `commerce_test.sales.orders`. Do not create or destroy clusters inside this unit test.

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.time.Duration;
import java.util.UUID;
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import org.junit.jupiter.api.Test;

class BaselineDurableWriteTest {
    private final Collection orders;

    // Test framework/fixture must provide the LAB Collection.
    BaselineDurableWriteTest(Collection orders) {
        this.orders = orders;
    }

    @Test
    void insertAndReadWhenClusterIsHealthy() {
        String id = "lab::baseline::" + UUID.randomUUID();
        String fingerprint = "fp-baseline-42";

        var body = JsonObject.create()
            .put("fingerprint", fingerprint)
            .put("runId", "run-42");

        var ack = orders.insert(
            id, body,
            insertOptions()
                .durability(DurabilityLevel.MAJORITY)
                .timeout(Duration.ofSeconds(8))
        );

        assertNotNull(ack);
        assertEquals(fingerprint,
            orders.get(id).contentAsObject()
                .getString("fingerprint"));
    }
}
~~~

**Limitation:** this is a baseline for wiring, KV mapping, and requested durability—it does not prove failover/HA. Plain JUnit needs an extension/factory to inject `orders`; Spring Boot Test requires appropriate bean/constructor bootstrapping.

`UUID.randomUUID()` generates an ID for **a new test command**, never regenerated across retries of the same business command.

## 17. Saving the List of Pre-Fault Acked Mutations

A small driver can build a deterministic dataset:

~~~java
import java.util.ArrayList;
import java.util.List;
import com.couchbase.client.java.json.JsonObject;

record AckedDoc(String id, String fingerprint) {}
List<AckedDoc> acked = new ArrayList<>();

String runId = "run-42";
for (int i = 0; i < 100; i++) {
    String id = "lab::" + runId + "::before::" + i;
    String fp = runId + "::fp::" + i;
    JsonObject body = JsonObject.create()
        .put("runId", runId)
        .put("fingerprint", fp)
        .put("status", "ACKED_BEFORE_FAULT");

    orders.insert(id, body,
        insertOptions().durability(DurabilityLevel.MAJORITY));
    // Only add after SDK returned explicit SUCCESS.
    acked.add(new AckedDoc(id, fp));
}
~~~

Store `acked` in a reliable test artifact **outside the faulted Couchbase bucket**, alongside timestamps, outcomes, and requested durability. If an attempt times out/turns ambiguous, place it into an `UNKNOWN` set; never falsely record it as acked.

### 17.1. Separate three sets: before/during/after

- `before`: explicitly acked before the fault — verifies survival.
- `during`: written during node failure/failover — evaluates write availability, timeouts, ambiguous outcomes.
- `after`: written after recovery/rebalance — verifies restored capability.

Never use total attempts sent as the denominator for acknowledged mutation survival rate.

### 17.2. Re-read every ID, do not just count total documents

After failover, run KV `get(id)` and verify fingerprint/state for the entire `acked` set. A SQL++ count query via GSI may be stale; total row counts also do not prove the exact critical IDs survived.

## 18. Spring Data Entities and Repositories in the Lab

A test entity:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document(durabilityLevel = DurabilityLevel.MAJORITY)
@Scope("sales")
@Collection("orders")
public class LabOrderDocument {
    @Id private String id;
    @Version private Long version;
    private String runId;
    private String fingerprint;
    private String status;
    // Constructors/getters/setters omitted.
}
~~~

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface LabOrderRepository
        extends CouchbaseRepository<LabOrderDocument, String> {
}
~~~

~~~java
LabOrderDocument saved = repository.save(order);
LabOrderDocument again = repository.findById(saved.getId())
    .orElseThrow();
~~~

`@Document(durabilityLevel = MAJORITY)` specifies the default when going through metadata mapping. `@Version` uses CAS, not durability. `findById` uses KV by ID without needing GSI.

### 18.1. Overriding one mutation via CouchbaseTemplate

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

LabOrderDocument saved = template
    .insertById(LabOrderDocument.class)
    .withDurability(DurabilityLevel.PERSIST_TO_MAJORITY)
    .one(order);
~~~

Example selects a level for a **specific operation**. It does not increase replica count or give an Ephemeral bucket persistence.

### 18.2. Do not conflate write-path semantics

- `repository.save`: CRUD abstraction and metadata mapping.
- `template.insertById`: create-only.
- `template.upsertById`: can create or overwrite per API semantics.
- SDK `orders.insert(id, JsonObject)`: does not read Spring entity annotations automatically.

When testing fallback/error translation, track which code path calls the server. A failure test on a direct SDK call does not prove the repository throws the exact same exception class.

## 19. Orchestrator and Test Driver: Two Separate Responsibilities

~~~mermaid
sequenceDiagram
    participant QA as QA Test Driver
    participant SRE as SRE Lab Orchestrator
    participant CB as Couchbase Lab
    participant Evidence as Evidence Store
    QA->>CB: before writes, requested durability
    CB-->>QA: success/error
    QA->>Evidence: Save ACKED IDs + fingerprints
    QA->>SRE: READY_FOR_FAULT(runId)
    SRE->>CB: Trigger ONE approved fault
    CB-->>SRE: Node/failover state
    SRE-->>QA: FAULT_OBSERVED(time,node,state)
    QA->>CB: during writes + KV reads
    QA->>Evidence: outcomes, timings, errors
    SRE->>CB: Recovery/rebalance
    SRE-->>QA: RECOVERY_VERIFIED
    QA->>CB: verify ACKED + after writes
    QA->>Evidence: Summary, RPO/RTO, invariants
~~~

The **Orchestrator** is owned by DBA/SRE and controls nodes/failovers per runbook. The **Test driver** generates quota-bounded load, reads/writes test data, and records evidence—it never runs node-disruption commands directly.

### 19.1. Do not embed hard failovers in ordinary JUnit tests

A `@Test` calling admin failover risks hitting the wrong environment if CI variables are misconfigured. If automated, use a dedicated tool with environment allowlists, separate credentials, dry-runs, target validation, stop conditions, and rollback.

### 19.2. Do not use sleep to "confirm failover"

`Thread.sleep(5000)` does not prove Cluster Manager failed over a node; transition to the `during` phase only with evidence from cluster membership, active owners, and the event timeline.

## 20. Classifying Write Outcomes During Node Failures

| Outcome | Meaning | Action |
|---|---|---|
| SDK success | Operation completed per effective level | Record in ACKED set |
| `AmbiguousTimeoutException` | May have committed while response was lost | Reconcile; do not change ID |
| `DurabilityAmbiguousException` | SyncWrite outcome uncertain | Do not assume deterministic rollback |
| `UnambiguousTimeoutException` | SDK confirmed current request caused no side effect | Budgeted retry if business rules permit |
| `DurabilityImpossibleException` | Cannot meet level/topology | Check replicas; do not auto-downgrade level |
| `DurabilityLevelNotAvailableException` | Level unsupported by server/bucket | Fix support/configuration |
| `DocumentExistsException` | Insert encountered existing ID | Read/compare fingerprint |
| `CasMismatchException` | Stale CAS; another update occurred | Re-read and evaluate state |
| `DurableWriteInProgressException` | Key has pending SyncWrite | Bounded backoff; check hot keys |

SDK exceptions may be translated/wrapped by Spring Data, so repository integration tests must inspect the abstraction and cause chain for the version in use.

### 20.1. Client timeouts are not database rollbacks

If a gateway returns 504 or WebFlux `Mono.timeout` cancels a subscription, the server may still commit the dispatched mutation. This distinction must appear in the report—never lump all timeouts into "write failed."

### 20.2. Write expected outcomes per fault

If 1 replica fails in a 1-replica bucket with fallback off, **inability to reach majority** is an expected durability failure. Conversely, a success written while fallback is enabled **does not prove majority was achieved** and must be tagged as degraded-guarantee.

## 21. Post-Failover Reconciliation via Stable IDs and Fingerprints

An order creation request in the lab has:

~~~text
Idempotency-Key: run-42-checkout-abc
Stable key:
tenant::lab::checkout::run-42-checkout-abc
Fingerprint:
hash(canonical business request)
~~~

If the initial `insert` gets an ambiguous timeout, the server **may have committed** before the response was lost. Retrying with a different key can create two documents. Proper sequence:

1. Preserve the exact `Idempotency-Key` and document ID.
2. Read KV in the exact bucket/scope/collection.
3. If the document exists, compare tenant, checkout ID, fingerprint, and status.
4. If matched, record that the business command already has a valid record; still reconcile external side effects.
5. If fingerprints differ, return conflict and investigate.
6. If read does not see it yet or Data Service is unavailable, **do not conclude with certainty the mutation won't commit**.
7. Bound retries/backoff and route unclear outcomes to reconciliation.

### 21.1. Java SDK: distinguishing three readback states

~~~java
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;

enum ReadbackState {
    MATCHED, NOT_VISIBLE_AT_CHECK, DIFFERENT_CONTENT
}

ReadbackState checkAfterFault(
        Collection orders, String id, String expectedFingerprint) {
    try {
        var json = orders.get(id).contentAsObject();
        return expectedFingerprint.equals(
                    json.getString("fingerprint"))
            ? ReadbackState.MATCHED
            : ReadbackState.DIFFERENT_CONTENT;
    } catch (DocumentNotFoundException e) {
        // Does not mean a pending SyncWrite
        // definitely will not commit in the future.
        return ReadbackState.NOT_VISIBLE_AT_CHECK;
    }
}
~~~

**Sample limitation:** connection timeouts/read failures other than `DocumentNotFoundException` must not be turned into `NOT_VISIBLE`; propagate them or record `UNAVAILABLE` in the workflow. This sample does not verify persistence/quorum of a previously ambiguous mutation—it only checks **currently observable content**.

### 21.2. Same key with different payload must not return success

If an `insert` retry hits `DocumentExistsException`, matching keys alone do not prove it is the same order. Fingerprints detect reuse of an idempotency key for a different business command. Hash a canonical representation rather than arbitrary JSON field ordering.

### 21.3. Reconcile external events

If a checkout calls a payment gateway or emits a Kafka event, external idempotency and explicit transaction references are needed. A durable Couchbase mutation **does not automatically ensure** a charge happened only once.

## 22. Reactive Testing: Do Not Multiply Requests on Subscriber Retry

A reactive mutation:

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import com.couchbase.client.java.kv.MutationResult;
import reactor.core.publisher.Mono;

Mono<MutationResult> create = orders.reactive().insert(
    stableOrderId,
    body,
    insertOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

The publisher runs the operation on subscription. With `retryWhen`, a new subscription can re-send the mutation when the earlier attempt already reached the server.

### 22.1. Unsafe pattern

~~~java
Mono<?> unsafe = Mono.defer(() ->
    orders.reactive().insert(
        java.util.UUID.randomUUID().toString(),
        body,
        insertOptions().durability(DurabilityLevel.MAJORITY)
    )
).retryWhen(reactor.util.retry.Retry.max(3));
~~~

`Mono.defer` can generate a new ID on every retry. One committed insert with a lost response can spawn multiple orders. Never use this pattern in real systems.

### 22.2. Retry only error groups confirmed safe

~~~java
String stableId = "tenant::lab::checkout::run-42-checkout-abc";

Mono<MutationResult> controlled = orders.reactive().insert(
    stableId,
    body,
    insertOptions().durability(DurabilityLevel.MAJORITY)
).retryWhen(
    reactor.util.retry.Retry.backoff(
        2, java.time.Duration.ofMillis(150)
    ).filter(error ->
        error instanceof
            com.couchbase.client.core.error.UnambiguousTimeoutException
    )
);
~~~

This is an illustrative snippet, not a full retry policy. Production needs overall deadlines, concurrency caps, SDK exception classification, monitoring, and reconciliation for ambiguous cases. `Mono.timeout` may stop waiting at the subscriber without guaranteeing the DB mutation rolled back.

### 22.3. Backpressure does not create quorum

Lowering concurrency can ease queueing and timeouts when a cluster is overloaded. Yet when a one-replica bucket loses a Data node, backpressure cannot conjure the second copy needed for 2/2 majority.

## 23. CAS and Concurrent Updates in a Failure Drill

Beyond insert survival, verify updates do not accidentally overwrite each other.

~~~text
T0: order.status=NEW, CAS=V1
T1: A reads V1 and wants to set PAID
T2: B reads V1 and wants to set CANCELLED
T3: A replaces with CAS V1 -> may commit
T4: A loses response during node failover
T5: B replaces with CAS V1 -> may mismatch
~~~

SDK example:

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

var previous = orders.get(orderId);
var current = previous.contentAsObject();

if (!"NEW".equals(current.getString("status"))) {
    throw new IllegalStateException("Invalid state transition");
}

orders.replace(
    orderId,
    current.put("status", "PAID"),
    replaceOptions()
        .cas(previous.cas())
        .durability(DurabilityLevel.MAJORITY)
);
~~~

Tests must verify:

- A writer using stale CAS V1 does not overwrite another committed update.
- On CAS mismatch after a timeout, re-read and compare business command IDs before concluding.
- Never drop CAS or blindly `upsert` to "bypass errors."
- If any attempt is ambiguous, route to reconciliation rather than assuming rollback.

### 23.1. Durability, CAS, and transactions are independent

`DurabilityLevel` sets mutation acknowledgment conditions; CAS protects single-document optimistic concurrency; Couchbase Transactions manage multi-document atomicity per their own semantics. Transactions also have timeout/retry/commit statuses that must be tested separately, especially since callbacks can re-run.

Never trigger non-idempotent emails, Kafka events, or gateway charges inside a retryable transaction callback.

## 24. SQL++/GSI Lag: Avoid False Data-Loss Conclusions

The Index Service receives changes from the Data Service asynchronously over DCP. Even after `orders.insert(... MAJORITY)` succeeds, a `NOT_BOUNDED` SQL++ query by `status` may not see the newly written row yet.

~~~text
KV get(orderId)      : document present.
SQL++ WHERE status=X : may not reflect it immediately.
~~~

In a failover experiment:

- **KV get by ID** is the primary method to audit `ACKED` documents.
- Field-based SQL++ tests **Query/Index availability and freshness**, a separate secondary measurement.
- `REQUEST_PLUS` can wait for indexes to catch up to the query timestamp; it may raise query p99 or time out.
- `consistentWith(MutationState)` uses a known token and does not help when a mutation was ambiguous without a successful token.
- `PERSIST_TO_MAJORITY` does not force GSIs to update before mutation responses.

### 24.1. Never use row count as sole evidence

If the `before` set had 100 acked IDs, `SELECT COUNT(*)` returning 100 does not prove those exact 100 IDs survived; other records could pad the count. Verify **each record's ID and fingerprint**.

### 24.2. Post-failover SQL++ errors can be independent of Data Service

Query/Index nodes may roll back/rebuild index snapshots or wait for DCP catch-up. Never raise write durability to fix Query Service lag; measure and investigate both paths separately.

## 25. Phase-by-Phase Observation Checklist

| Phase | Minimum evidence to retain |
|---|---|
| **PREPARE** | Environment ID, cluster version, bucket type, replica count, actual placement, fallback off, owner/approval |
| **BASELINE** | ACKED set, fingerprints, success/error counts, KV p95/p99, healthy replica status |
| **INJECT** | Fault kind/target/time, confirmation target is lab-only, orchestrator identity |
| **OBSERVE** | Node/vBucket state, request IDs, outcomes, ambiguous/errors, write availability, HTTP p99 |
| **RECOVER** | Node recovery time, failover/rebalance events, disk/network status |
| **VERIFY** | Pre-fault ACKED set intact, unknown outcomes reconciled, duplicate count, replicas restored |
| **REPORT** | Measured RPO/RTO, unproven areas, improvement actions, owners |

### 25.1. Secret-free log template

~~~text
experiment=run-42
phase=DURING
timestamp=2026-11-25T03:10:00Z
service=order-api-test
keyspace=commerce_test.sales.orders
operation=INSERT
documentKeyHash=masked
requestedDurability=MAJORITY
effectiveBucketMinimum=noted-in-test-charter
outcome=AMBIGUOUS
exceptionClass=AmbiguousTimeoutException
elapsedMs=...
attempt=1
reconciliationState=OPEN
~~~

These fields are a **recommended logging schema**, not a claim that the SDK emits all of them automatically. Never log passwords, payment tokens, PII, or full document bodies.

### 25.2. SLIs must split by operation and level

Measure `insert`, `replace`, `remove`, and any sub-document mutations separately. One aggregate p99 can hide failures affecting only `PERSIST_TO_MAJORITY` or a hot key. During faults, separate by phase and error class; never lump success, timeouts, and CAS conflicts together.

## 26. Outcome Expectations and Limits by Durability Level

| Observation | Defensible conclusion | Unwarranted conclusion |
|---|---|---|
| `MAJORITY` write succeeds before fault | Operation was acked at the effective level | All replicas persisted |
| One replica fails, 2/2 write fails | Cluster could not confirm required majority | Previously acked documents were all lost |
| 2 replicas, one lost, write can succeed | Can still reach 2/3 under suitable conditions | Guaranteed survival of two node losses |
| High `PERSIST_TO_MAJORITY` p99 | Depends on majority persistence | Must lower durability level |
| HTTP 504 after active failover | Caller did not receive confirmation | Mutation definitely did not commit |
| KV get sees record | Document currently observable | Earlier ambiguous write definitely met requested level when fallback may be on |
| `NOT_BOUNDED` SQL++ misses row | GSI may be stale | Durable write definitely failed |
| Rebalance completed | Admin operation finished | All business commands were reconciled |

### 26.1. Errors can be an expected outcome

When majority is missing and fallback is off, **not returning success in violation of the contract** is the exact behavior to verify. Never mark a test red solely because the API rejected mutations during a fault the cluster could not protect against.

### 26.2. Post-test presence does not prove all failure modes

If documents survive a process restart keeping disks, the experiment does not prove recovery when the entire host/disk is lost. Document specific limits in the report.

## 27. Recommended Test Matrix

| ID | Test name | Setup | Key assertion |
|---|---|---|---|
| F01 | Baseline majority | 2 Data nodes, 1 replica | KV read/write succeed when healthy |
| F02 | Replica unavailable | 1 replica, 2/2 quorum | Never silently ack writes missing majority |
| F03 | One replica temporarily down | 2 replicas, 2/3 quorum | Observe write path able to reach majority |
| F04 | Active fails mid-pending write | 2 replicas, one active fault | Ambiguous/retry/idempotency correct |
| F05 | Planned maintenance graceful failover | Lab per runbook | RTO/owner switch; not counted as hard crash |
| F06 | Rebalance recovery | Add/recover Data node | Replica placement matches target |
| F07 | Disk latency | Couchbase bucket, persist level | p99 and timeouts per storage |
| F08 | Duplicate after dropped response | Stable ID, simulate response drop | Zero duplicate orders per command |
| F09 | Post-failover CAS conflict | Two writers using CAS V1 | No illegal business state overwrite |
| F10 | Bucket minimum | Client level weaker than minimum | Never assume effective level equals weak request |
| F11 | Unsupported replica count | 3-replica bucket | Sync Writes unsupported per current docs |
| F12 | SQL++ index lag | KV success, GSI query | Never misdiagnose as data loss |
| F13 | Fallback mode (optional) | Isolated lab, approval | Success writes may have degraded guarantees |
| F14 | Out-of-cluster backup/restore | Separate restore target | RPO/RTO not conflated with failover |
| F15 | Two-majority-nodes failure | Disposable lab, separate approval | Document durable-write loss risk; no two-node tolerance promise |

You do not need to run every test at once. Prioritize F01–F06, F08, and F09 for applications; persistence/DR/multi-fault tests need matching labs, capacity, and coordinators.

## 28. Defining PASS/FAIL via RPO, RTO, and Business Invariants

A good failure drill does not pass merely because all APIs succeeded or a dashboard turned green. Criteria must match the **failure scenario**.

### 28.1. Figures to measure

| SLI | Definition | Do NOT confuse with |
|---|---|---|
| **Acked data survival** | `before` docs acked and matching fingerprint after recovery / total `before` acked | Total attempts sent |
| **Ambiguous reconciliation coverage** | Unknown outcomes with resolved status/owner / total unknown outcomes | Total timeout count |
| **Write availability** | Share of mutations completing at the right level in the defined phase | TCP connection success |
| **KV mutation p95/p99** | SDK latency by operation/level/phase | SQL++ query latency |
| **API recovery time** | Fault event until API meets serving criteria | Data node reboot timestamp |
| **Redundancy restoration time** | Fault until replica placements return to target | First HTTP 200 |
| **Scenario RPO** | Mutations acknowledged yet lost after a specific incident | Backup snapshot age alone |
| **Scenario RTO** | Time to restore committed service level | "A node shows Online" |

### 28.2. Example acceptance criteria — illustrative only

~~~yaml
experimentId: run-42
failureScenario: one-data-node-unavailable
requiredDurability: MAJORITY
criteria:
  preFaultAckedDocuments:
    survivingExpected: all
    verifyWith: KV-by-id-and-fingerprint
  duplicateBusinessCommands:
    allowed: 0
  ambiguousOutcomes:
    eachMustHave: resolved-or-reconciliation-owner
  writeAvailabilityDuringFault:
    expected: based-on-vbucket-quorum
  serviceRecoveryTarget:
    measuredNotAssumed: true
  redundancyRestored:
    requiredBeforeClosingExperiment: true
  stopOnUnexpectedSecondNodeFailure: true
~~~

Values like `survivingExpected: all` apply only when the failure scenario truly sits inside the protection boundary without contract-weakening fallbacks. Never apply that criterion to intentional majority-loss drills or replica-less buckets.

### 28.3. Do not sum p99 the wrong way

An HTTP API may combine multiple KV operations, queueing, and validation. HTTP p99 does not equal the sum of each step's p99 by a fixed formula because distributions correlate differently. Measure **end-to-end** and log request IDs for analysis.

## 29. Stop, Rollback, and Closing the Experiment

### 29.1. Runtime stop conditions

The coordinator must stop if:

- Fault affects clusters outside the lab allowlist.
- A second node drops unexpectedly.
- Monitoring is lost or event timestamps become indistinguishable.
- Disk/network/CPU cross danger thresholds per runbook.
- Node recovery fails within the approved window.
- Error/unknown outcome rates exceed the lab's safe investigation threshold.
- Any suspicion that the test runner is emitting business side effects to live services.

### 29.2. Rollback is more than restarting a node

Full recovery may include:

1. Remove network faults and restore the Data service per runbook.
2. Verify node membership and active vBucket ownership.
3. Run recovery/rebalance if the node was failed over.
4. Check replica counts and actual vBucket placements.
5. Wait for Data Service health and disk/network to return to baseline.
6. Re-run write/read smoke tests at the target durability level.
7. Reconcile `UNKNOWN_OUTCOME` items before deleting test data.
8. Clean up data and close the experiment only after saving independent evidence.

If the cluster cannot recover under the existing plan, **halt further testing and escalate**—never repeat destructive steps "to try your luck."

### 29.3. Closing an experiment requires three distinct states

- **Fault stopped:** the fault cause has been terminated.
- **Service recovered:** API meets serving criteria.
- **Data and redundancy verified:** acked data is reconciled and copies match configuration.

Only the third state suffices to close a proper durability failure drill.

## 30. Case Study A — Replica Lost, Test Driver Expected All Writes to Succeed

**Environment:** one-replica bucket on two Data nodes, 2/2 majority. QA stops the replica-holding node in the lab. KV gets for certain IDs can still respond via active.

**Result:** writes requiring `MAJORITY` on affected vBuckets miss quorum; the SDK throws timeouts or durability failures. A test asserting `assertSuccessForAllWrites()` will FAIL.

**Proper analysis:** this is expected behavior when majority cannot be met; never assume "because the app can still read, writes must always succeed too."

**Improvement:**

1. Separate tests for **before-acked survival** and **during-fault write availability**.
2. Never enable fallback or downgrade levels just to make assertions pass.
3. Record failure rates by type and verify SRE restores replicas/rebalance.
4. Evaluate RPO only on explicitly acked writes within the applicable failure scenario.

**Conclusion:** The test exposed an availability boundary, not weak Couchbase durability.

## 31. Case Study B — Three Nodes, Yet Tested the Wrong Topology

**Environment:** cluster shows three nodes: A runs Data, B runs Query, C runs Index. Bucket has `replicaNumber=2` in metadata.

**Mistake:** QA assumes active + two replicas exist and stops A to test failover. Yet only one actual Data node exists, leaving nowhere to place replicas.

**Consequence:** results cannot evaluate 2/3 majority or single Data-node fault protection. The original experiment **failed preflight validity**.

**Improvement:**

- Verify service assignments and active/replica vBucket placement before injection.
- Use three independent Data nodes for two-replica bucket tests.
- Verify rebalance completed with zero under-replicated vBuckets.
- Document cluster/tier/version/edition, not merely node count.

**Conclusion:** If input preconditions are wrong, neither "PASS" nor "FAIL" holds academic validity for the intended scenario.

## 32. Case Study C — Ambiguous Timeout Creates Two Orders

**Environment:** a `MAJORITY` order `insert` committed, yet the response was lost during Data node failover. The API timed out. The caller generated a new checkout ID and retried; the second insert succeeded.

**Consequence:** two orders for one business action; with a real payment gateway, potentially a double charge.

**Design fix:**

1. Client keeps `Idempotency-Key` across all HTTP retries.
2. Server derives stable document ID from tenant + checkout ID.
3. Use create-only `insert`; on duplicate, KV-read and compare fingerprint.
4. If ambiguous and unverified, hold for reconciliation with owner and SLA.
5. Payment gateway uses its own idempotency; never re-charge merely due to a Couchbase timeout.
6. Add a "drop response after commit" fault injection test in the lab to verify the contract.

**Conclusion:** Durable data on the server does not guarantee the caller knows the outcome, making idempotency mandatory for correctness.

## 33. Case Study D — Success Appears Without Majority Due to Fallback

**Environment:** a lab intentionally configures `durabilityImpossibleFallback`. One-replica bucket, one Data node failed over. Some mutations requesting `MAJORITY` receive server success without meeting majority.

**Mistake:** reporting "Couchbase still satisfies `MAJORITY` when a replica is lost."

**More accurate:** Under fallback mode, the server can report success with a guarantee **weaker than majority**. Tag every result with policy state and never use them as proof that Sync Writes reached quorum.

**Runbook must include:** RPO owner, active duration limit, audit, alerts, post-audit of writes during the degraded window, and steps to disable fallback once redundancy recovers.

**Conclusion:** Better availability can be bought with higher data-loss risk; failing to record policy invalidates test conclusions from the start.

## 34. Practice Exercises and Interview Questions

### A — Preflight design

Write a list of 10 items to collect before stopping a Data node in a lab. Give **two reasons to refuse running** even if a developer wants to see failures quickly.

### B — Calculate majority

Fill in majority for buckets with 0, 1, and 2 replicas. With 3 replicas, why can you not simply apply 3/4 and conclude Sync Writes are supported?

### C — Topology

A cluster has three nodes, yet only two run the Data Service. The bucket requests two replicas. Is the test "lose one node and keep 2/3" valid? What must be fixed?

### D — Before/during/after fault

Why must a test keep `before` acked, `during`, and `after` sets separate? May an ambiguous timeout be counted in the `ACKED` set?

### E — Failover vs. restart

A Data node stops for 30 seconds and returns. Why can you not call this a hard failover without membership and replica promotion evidence?

### F — Testing one replica

In a one-replica bucket, majority needs two copies. When the replica is unavailable, why can `get(id)` still work while `insert(MAJORITY)` fails?

### G — Testing two replicas

A is active, B/C are replicas; mutation M was acked on A+B while C lacks it. Which two sequential node losses can lose M? What majority limit does this illustrate?

### H — Java SDK

Write an `insert(... MAJORITY)` followed by `get(id)` baseline test. Why can you not declare failover RPO=0 from that test alone?

### I — Spring Data

An entity has `@Document(durabilityLevel=MAJORITY)` and `@Version`. Which annotation relates to replication, and which relates to CAS? Does a direct SDK `insert(id, JsonObject)` inherit entity annotations?

### J — Ambiguous timeout

Suppose `insert` times out right during node failover. A single KV get returns not-found. May you create another ID to retry? Outline the reconciliation workflow.

### K — Reactive resubscribe

Why can `Mono.defer(() -> insert(randomUUID(), body))` combined with retry create duplicates? How do you replace it with a stable ID and retry filter?

### L — Query/Index lag

After a successful `insert`, KV get sees the order yet `NOT_BOUNDED` SQL++ does not. Is this proof that durability failed? What should be used to verify survival?

### M — Persistence

Under equal load, `PERSIST_TO_MAJORITY` p99 rises in a slow-disk lab. What does this prove? Should you advise immediately lowering durability without checking RPO?

### N — Stop/rollback

Design stop conditions and rollback for a single Data node loss fault. Why must the test not be closed just because HTTP 200 returned?

### O — Report

Draft a report template covering: environment, version, fault timeline, client requested level, bucket minimum, fallback state, before-acked data survival, ambiguous reconciliation, API RTO, and replica restoration.

## 35. Safe Failure Drill Implementation Checklist

- [ ] Approvals, runbook, and an **isolated lab** cluster confirmed.
- [ ] Zero real customer data, secrets, or live external payments.
- [ ] Exact Data nodes, services, and failure domains identified.
- [ ] Confirmed `replicaNumber` **and actual vBucket placement**.
- [ ] Using 0–2 replica buckets for Sync Writes per current Server docs.
- [ ] Never using zero replicas to promise Data-node loss protection.
- [ ] Checked Couchbase vs. Ephemeral bucket before testing persistence levels.
- [ ] Checked bucket minimum durability and `durabilityImpossibleFallback`.
- [ ] Specified target Data node, fault kind, max duration, and stop conditions.
- [ ] Separated cluster admin orchestrator permissions from the application test driver.
- [ ] Created stable IDs/fingerprints and stored ACKED evidence outside the test bucket.
- [ ] Separated `before`, `during`, and `after` datasets.
- [ ] Never equated process stop with completed failover.
- [ ] Measured KV p95/p99, write availability, exceptions, SDK retries, and HTTP timeouts.
- [ ] Classified ambiguous, unambiguous, durability impossible, duplicate, and CAS conflict separately.
- [ ] Never retried with a new ID when mutation outcomes were unclear.
- [ ] Assigned a reconciliation owner and deadline for every unknown outcome.
- [ ] Verified survival via **KV ID + fingerprint**, not SQL++ count alone.
- [ ] Distinguished Query/Index lag from Data replication errors.
- [ ] After failover, verified both service recovery **and** replica restoration.
- [ ] Never enabled fallback or lowered durability just to improve success charts.
- [ ] Never ran multiple faults simultaneously without approval and a baseline.
- [ ] Tested backup/DR separately from intra-cluster failover.
- [ ] Documented evidence, conclusion limits, RPO/RTO, and actions in the report.
- [ ] Closed the experiment only after restoring node/topology and resolving outstanding unknown outcomes.

## 36. Summary

**Node fault testing in Couchbase must be a controlled experiment, not breaking a cluster and watching if the app stays up.** It requires an isolated lab, proper topology, synthetic data, stop conditions, DBA/SRE coordination, and an independent evidence store.

A high-quality test clearly separates **mutations acked before the fault**, **new mutations during missing quorum**, **API recovery time**, and **redundancy restoration time**. With a one-replica bucket, majority requires 2/2; with two replicas, majority requires 2/3 yet **does not protect against every sequence of two Data-node losses**. When a cluster cannot satisfy durability, refusing to return success at the promised level can be the exact right behavior.

With **Spring Data Couchbase**, `@Document(durabilityLevel = ...)`, `CouchbaseTemplate.withDurability(...)`, and Java SDK mutation options express requirements; **CAS, idempotency, retry budgets, reconciliation, Query/Index consistency, and backups/DR** protect other dimensions. Lab results are valid only when measured accurately, reconciled completely, and documented with both **guarantee scope and untested failure scenarios**.

## Official References

1. [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): majority/quorum, Sync Writes, failure scenarios, replica limits, and auto-failover.
2. [Couchbase Server — Failover](https://docs.couchbase.com/server/current/learn/clusters-and-availability/failover.html): hard/graceful failover, recovery, and rebalance.
3. [Couchbase Server — Automatic Failover](https://docs.couchbase.com/server/current/learn/clusters-and-availability/automatic-failover.html): auto-failover policies and service conditions.
4. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): mutation options, CAS, and durability.
5. [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): ambiguous/unambiguous timeouts, SDK retry/idempotence.
6. [Spring Data Couchbase — Template and Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): entity defaults and `withDurability(...)`.
7. [Couchbase Server — Server Group Awareness](https://docs.couchbase.com/server/current/learn/clusters-and-availability/groups.html): placement by failure domains.
8. [Couchbase Server — Bucket Settings (REST)](https://docs.couchbase.com/server/current/rest-api/rest-bucket-create.html): replica counts, minimum durability, and fallback in supported deployments.

Numerical figures, timings, and fault configurations are educational examples. Before applying, cross-check against your **actual Couchbase Server/Capella version, edition, bucket type, actual replica count, Java SDK, and Spring Data version**; in-depth academic QA belongs to STEP 6 separately, not STEP 4 Markdown authoring.
