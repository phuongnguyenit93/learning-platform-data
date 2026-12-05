# Post-Failover Recoverability and Limits of Durability Requirements in Couchbase

> **Chapter:** Write Durability  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++; coordinating buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe **failover** from the perspectives of active vBuckets, replicas, Data nodes, and Couchbase Java SDK routing.
2. Distinguish **hard failover**, **graceful failover**, **automatic failover**, **recovery**, and **rebalance**.
3. Explain why a mutation acknowledged at `MAJORITY` or a persistence level has a basis to survive **certain failures**, yet carries no absolute guarantee across every fault sequence.
4. Distinguish SyncWrites in **prepare/pending**, **committed** mutations, responses reaching the client, and states promoted/rolled back when active ownership changes.
5. Calculate majority for 0/1/2-replica buckets; know that Sync Writes on 3-replica buckets **are not supported** per current Couchbase Server documentation.
6. Analyze the risk of losing newly committed mutations when **multiple Data nodes holding the majority are failed over** before the third copy catches up.
7. Understand `maxCount`, `failoverPreserveDurabilityMajority`, and `durabilityImpossibleFallback` in supported deployments.
8. Design retries/idempotency, ambiguous outcome handling, CAS, and business reconciliation for Spring Data Couchbase.
9. Choose metrics, failure tests, and recovery runbooks against explicit RPO, RTO, and SLOs.
10. Distinguish intra-cluster HA/durability from backups/restores and DR after site/region loss.

## 2. Scenario: API Returned Success, Active Node Fails Unexpectedly

A Spring Boot system receives orders at:

~~~text
Bucket: commerce
Scope: sales
Collection: orders
Key: tenant::42::checkout::checkout-abc
~~~

~~~json
{
  "docType": "ORDER",
  "tenantId": "42",
  "checkoutId": "checkout-abc",
  "status": "CONFIRMED",
  "total": 1490000,
  "schemaVersion": 1
}
~~~

The application calls:

~~~java
orders.insert(
    "tenant::42::checkout::checkout-abc",
    orderBody,
    insertOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

The SDK receives success. Seconds later, the Data node holding the document's **active vBucket** fails. We need to know:

- On **which data copies** was the mutation acknowledged?
- Which node holds an eligible replica to promote to active?
- Could subsequent failovers remove other nodes holding the new mutation?
- Is there enough majority for **subsequent mutations**?
- Do in-flight mutations have deterministic or ambiguous outcomes?
- After failover, has the cluster rebalanced and restored the desired replica count?
- If the entire cluster is lost, how do backups/DR meet RPO/RTO?

That is the lesson's scope: **protecting acknowledged mutations within a defined failure scenario**, never promising "never lose data."

## 3. Actual Data Placement: Active and Replica vBuckets

Couchbase distributes document IDs into **vBuckets**. Each vBucket has one **active** copy and may have multiple **replicas** across different Data nodes.

~~~mermaid
flowchart LR
    App["Spring Data / Java SDK"]
    Router["SDK vBucket routing map"]
    A["Node A<br/>Active V42"]
    B["Node B<br/>Replica V42"]
    C["Node C<br/>Replica V42"]
    App --> Router
    Router -->|"KV write by ID"| A
    A -->|"Replication"| B
    A -->|"Replication"| C
~~~

Other vBuckets may have their actives on B or C. Therefore:

- Couchbase has no single cluster-wide master node.
- The Data Service handles KV; Query/Index nodes do **not** count toward Data replica majority.
- Configuring many Data nodes does not mean each document is copied to all of them.
- Missing/lagging replicas or unrebalanced nodes cause actual placement to differ from configuration.
- The SDK updates its cluster map after failover to route to the new active owner.

### 3.1. Replica count and actual placement

A bucket set to `replicaNumber=2` desires one active and two replicas per vBucket. If Data nodes are lacking, replicas are unplaced, or the cluster is rebalancing, actual copy counts may differ from desired counts.

Do not infer from "Replicas: 2" in the UI that a mutation currently has three copies. Inspect **vBucket distribution, replica health, and server groups**.

### 3.2. Failure domains

Three Data nodes inside the same rack/power feed do not protect well against rack loss. Copies should be placed across independent failure domains to the extent topology allows. **Server Groups** provide node-placement awareness, yet do not replace a DR site or backups.

## 4. How Do Failover, Recovery, and Rebalance Differ?

| Concept | Purpose | What to watch out for |
|---|---|---|
| **Node restart** | Node pauses/restarts temporarily | Drops connections, affects replicas, may retain disk |
| **Hard failover** | Removes failed node from serving membership | Promotes replicas, impacts pending mutations, leaves reduced redundancy |
| **Graceful failover** | Controlled handoff of roles/data while node still serves | Less disruptive, yet still monitor in-flight mutations |
| **Automatic failover** | Cluster automatically triggers failover per policy | Failure detection delay, `maxCount`, majority preservation |
| **Recovery** | Brings a failed-over node back per server-supported mode | Stale data on that node does not become authoritative automatically |
| **Rebalance** | Redistributes active/replica vBuckets | Data movement, ownership changes, I/O and network load |
| **Backup/restore** | Restores data from an independent restore point | Different RPO/RTO from intra-cluster failover |

### 4.1. Hard failover is not a backup

Hard failover helps the cluster use replicas to keep serving when a node goes down; it does not provide historical snapshots against accidental deletion or full-site loss.

### 4.2. Graceful failover is not immune to network risk

Graceful failover hands over cleanly while the node remains healthy enough to participate. Even so, in-flight requests can experience routing shifts, timeouts, or dropped responses. Do not omit idempotency simply because maintenance is planned.

### 4.3. Completing failover is not full recovery

Once a replica is promoted to active, the cluster may resume serving, yet **it is missing a redundant replica copy**. Recovery/adding nodes and rebalance are needed to return to the target fault tolerance.

## 5. Sync Writes: Prepare, Commit, Response, and Failure Windows

A mutation using synchronous durability can pass through logical milestones:

~~~mermaid
sequenceDiagram
    participant Client as Java SDK
    participant A as Active V42
    participant B as Replica V42
    Client->>A: INSERT + DurabilityLevel.MAJORITY
    A->>A: Pending/prepare
    A->>B: Replicate prepare / progress
    B-->>A: Acknowledge
    Note over A,B: Durability conditions met
    A->>A: Commit
    A-->>Client: MutationResult success
~~~

The diagram shows **logical dependencies**, not an immutable packet order across all versions. Replication, persistence, and commit/cleanup steps can proceed concurrently.

### 5.1. Prepare/pending is not a committed write

While a SyncWrite remains pending, a reader can see the **previous committed value**; another mutation on the same key can hit `SYNC_WRITE_IN_PROGRESS`. Failover or timeout can lead to commit/abort/recovery per protocol.

Do not return "order created" just because active received the request without success at the required level.

### 5.2. Commit and client response are two different milestones

The server can commit, yet the response is lost due to failover/network. The SDK reports ambiguous even though the document exists.

Conversely, when the SDK receives success at the effective level without guarantee-weakening policies, the application has grounds under the **durability level contract**—without inferring safety against every future outage.

### 5.3. Six points where failover can strike

~~~text
A. Client has not sent the mutation yet.
B. Request reached active, not prepared yet.
C. SyncWrite pending, waiting on replica/disk.
D. Mutation met conditions and committed.
E. Response emitted, client has not received it yet.
F. Client received success, HTTP returned.
~~~

At C, an abort or uncertain outcome can occur. At D/E, response loss can leave the client unaware the server committed. At F, you must still analyze **which copies hold the mutation** and subsequent node failovers.

## 6. Majority with 0/1/2 Replicas, Limit at 3

Per current Couchbase Server documentation, **Sync Writes support buckets configured with at most two replicas**. A bucket can configure three replicas for standard replication, yet you must not assume Sync Writes apply there.

| Configured replicas | Expected copies | Majority needed | Limit |
|---|---:|---:|---|
| **0** | 1 active | **1** | No replica for failover if the sole node is lost |
| **1** | 1 active + 1 replica | **2** | Majority requires both copies under normal conditions |
| **2** | 1 active + 2 replicas | **2** | Two copies satisfy majority; third copy may still lag |
| **3** | 1 active + 3 replicas | Not applicable | **Sync Writes not supported** per current Server docs |

### 6.1. 1/1 majority does not protect against Data node loss

With `replicaNumber=0`, `MAJORITY` can reach 1/1. Yet if the sole node is completely lost, there is no replica to promote. Never use that result to promise surviving a node failure.

### 6.2. One replica: 2/2 majority

~~~text
A active + B replica
Needs 2/2.

A/B healthy: can complete.
B offline: A remains, but lacks quorum.
A fails: must serve from eligible replica after failover.
~~~

Certain KV reads or writes not requiring sync durability may continue working, whereas a `MAJORITY` mutation cannot complete per contract.

### 6.3. Two replicas: 2/3 majority

~~~text
A active, B and C replicas.
Needs 2/3.

Mutation M on A+B: reaches majority even if C lags.
Mutation M on A+C: reaches majority even if B lags.
Only A has M: not enough for majority.
~~~

Adding a replica can improve the ability to reach quorum when one copy is unavailable; it does not mean surviving **any two** node failures.

## 7. After One Active Failover: What Can Be Protected?

Suppose mutation M committed with `MAJORITY`:

~~~text
V42:
  A (active): has M
  B (replica): has M
  C (replica): has not received M yet

SDK reported success.
~~~

If **only A** fails, copy B holding the mutation has a basis to serve data after failover when cluster recovery protocols, promotion, and membership permit.

~~~mermaid
flowchart LR
    A["A active<br/>has M"]
    B["B replica<br/>has M"]
    C["C replica<br/>lacks M"]
    Loss["A fails"]
    New["New active per recovery protocol"]
    A --> Loss --> New
    B -->|"Copy received M"| New
    C -.->|"C needs catch-up if lagging"| New
~~~

**Never write custom logic to pick the newest replica**; the server determines ownership/state after failover per supported metadata and protocols.

### 7.1. Availability can dip even when data survives

The SDK may take time updating its cluster map, locating the new active, and retrying appropriately. An HTTP 503/timeout during failover **does not prove** a previously acked mutation disappeared.

### 7.2. Redundancy must be restored after promotion

If B becomes active, redundant replica count may have dropped. Subsequent writes must be evaluated against actual topology and minimum durability; serving a read does not mean the cluster has returned to its T0 HA posture.

## 8. Critical Limit: Losing the Nodes Holding the Entire Majority

Suppose a bucket has two replicas:

~~~text
A active: has mutation M
B replica: has mutation M
C replica: has not received M yet

Client received MAJORITY success thanks to A+B.
~~~

If **both A and B** are failed over before C receives the mutation, C may lack M. If only C remains serving, the mutation previously reported as successful **can be lost**.

This is a pivotal limit:

- `MAJORITY` requires **2/3**, not **3/3**.
- `PERSIST_TO_MAJORITY` requires persistence on a majority, **not forcing the third copy to have persisted**.
- "Having two replicas" does not mean "surviving any two Data node losses."
- Multiple failovers can behave completely differently from a single failover.
- Certain auto-failover settings are designed to avoid removing too many copies holding durable writes.

### 8.1. Why can't retries resurrect lost data?

If all copies holding M were removed or permanently lost, the client cannot simply retry and recover **full history, CAS, and business side effects**. You need majority-preservation policies, backups/DR, audit logs, and business reconciliation.

### 8.2. RPO must be stated with failure scenarios

"RPO=0 for one Data node loss" differs from "RPO=0 when losing two Data nodes or an entire AZ." Safety must be tied to **failure type and failure sequence**, not just planned copy count.

## 9. How Do the Four DurabilityLevels Support Recovery Differently?

| Level | Condition before success | Post-failover considerations |
|---|---|---|
| **`NONE`** | No extra synchronous durability requested, subject to bucket minimum | Writes may ack before replication/persistence; wider risk window |
| **`MAJORITY`** | Majority acknowledged mutation | Extra copy exists when one fails, yet does not mandate persistence or full replica catch-up |
| **`MAJORITY_AND_PERSIST_TO_ACTIVE`** | Majority + persistence on active | Active has persisted copy yet that node/disk could be permanently lost; replicas need not persist |
| **`PERSIST_TO_MAJORITY`** | Persistence across majority | Reduces some risk on node/process/disk failure, yet still does not cover all multi-node/site failures |

### 9.1. Process restart vs. disk loss

If a node restarts while storage survives, persisted copies can recover per engine semantics. If the disk/host is permanently lost, data persisted only on that lost device cannot serve immediately; surviving replicas or a restore are required.

### 9.2. Persistence is not a backup

A valid accidental `remove` with a high durability level can replicate/persist the deletion even more strongly. Backups/versioned restores or audits are the answer to logical data loss, not raising durability.

### 9.3. Both Capella and self-managed require verification

Managed services automate much of failover and recovery, yet applications still must understand effective write levels, replica topology/tiers, and RPO. Do not assume moving to Capella automatically turns every mutation into the highest durability level.

## 10. Auto-Failover: Trading Early Recovery Against Preserving Majority

In supported editions/versions, Couchbase provides options:

- `maxCount`: limits consecutive auto-failovers/nodes per policy.
- `failoverPreserveDurabilityMajority`: aims to avoid auto-failing over a Data node when doing so could remove a majority holding recent durable mutations.

### 10.1. Example of sequential failover risk

A+B just acknowledged M; C does not have M yet. If A fails, the cluster is already degraded. Auto-failing over B immediately before C catches up can eliminate all copies holding M.

### 10.2. Preserving majority can reduce short-term availability

A policy retaining a node to prevent data loss can block certain failovers or require admin intervention. This is a trade-off:

| Priority choice | Benefit | Cost |
|---|---|---|
| Fast, aggressive failover | Can shorten service outage | Can remove multiple copies carrying new mutations |
| Limit auto-failover | Preserves more copies during cascading incidents | Requires manual intervention sooner |
| Preserve durability majority | Prioritizes not losing acknowledged durable writes | Can delay service recovery/failover |
| Manual failover without checking quorum | Can act fast | Risk of picking the wrong node and worsening loss |

Do not guess defaults or semantics across all editions; verify against your exact deployment and Server/Capella documentation.

### 10.3. Manual intervention runbook

Before removing a second Data node in an already degraded cluster, DBA/SRE must know active/replica placement, which node holds the newest data, preserve-majority policy, failure logs, and business RPO. Developers must never request production hard failovers just to "see what happens."

## 11. Hard Failover and Graceful Failover Have Different Premises

**Hard failover:** typically happens when a node can no longer communicate data. Unreplicated mutations cannot be "flushed out" from a dead node.

**Graceful failover:** can hand over roles in a controlled manner while the node remains operational, suited for planned maintenance. Still, it is not completely immune to routing changes, timeouts, and dropped responses.

In both scenarios, applications must be ready for:

- SDK cluster map updates.
- KV timeouts or request cancellations during the handoff window.
- Mutations committed on server while the client sees ambiguous.
- CAS mismatches when another writer just updated state.
- Rebalance adding load and brief disruptions.
- Business retries from HTTP callers.

**Never assume graceful failover makes pending writes incapable of turning ambiguous.**

## 12. Recovery and Rebalance After Failover

~~~text
T0: Cluster A/B/C; bucket has 2 replicas.
T1: A fails; replica promoted.
T2: SDK receives updated cluster map and resumes serving.
T3: Cluster may still be missing a redundant Data copy.
T4: DBA/SRE recovers or adds a node.
T5: Rebalance restores desired placement.
T6: Verify active/replica vBuckets, disk/network, and tests.
~~~

Truths:

- **T2 is not T6**: traffic recovering does not mean full redundancy is back.
- While copies are missing, new durable writes may fail due to quorum.
- Rebalance can shift routing and increase p95/p99; some outcomes may be ambiguous.
- Recovering a node does not make stale data on it more authoritative than the new active.
- Inspect failure-domain placement after rebalance, not just node count.

### 12.1. N-1 load limits

A cluster designed to survive one Data node failure needs CPU/RAM/disk/network headroom on remaining nodes. Otherwise, failover may succeed functionally yet latency/timeouts spike and critical writes miss SLOs.

### 12.2. Temporarily shedding load does not mean lowering durability

You can throttle cache refreshes, batch jobs, or concurrency during cluster degradation while keeping order/payment levels intact. Changing levels alters data-loss risk and must be reviewed.

## 13. Durability-Impossible Fallback and Losing the Majority Contract

Some Couchbase versions/deployments provide the bucket option `durabilityImpossibleFallback` (e.g., `fallbackToActiveAck` mode) to allow some writes to be acknowledged based on active ack when majority is unavailable.

This **can boost write availability while weakening data guarantees**:

- Clients can receive success before the desired majority was met.
- Recovery after active loss may lack copies holding that mutation.
- Enabling fallback does not fix every outage; if the active owner cannot serve either, it does not conjure new nodes.
- Transactions relying on durable writes also face degraded guarantees under fallback mode.

### 13.1. Fallback is not a retry policy

| Measure | Impact | Limitation |
|---|---|---|
| Restore replicas/rebalance | Rebuilds quorum conditions | Takes time and capacity |
| Add Data nodes/placement | Increases topological fault tolerance | Does not replace backups |
| Lower client level | Relaxes acknowledgment conditions | Alters RPO |
| Enable bucket fallback | Can ack while lacking quorum | Cannot claim majority was achieved |
| Increase timeout | Allows waiting longer | Does not fix missing replicas |
| Independent durable queue | Changes contract to "command accepted" | Requires a new workflow and idempotency |

If fallback must be used, require an RPO owner, approval, audit trail, time limit, metrics, a disable plan, and reconciliation. Never enable it by default just to "stop API timeouts."

## 14. Different Questions: Durability, Failover, DR, and Business Outcomes

| Question | Primary mechanism | Scope |
|---|---|---|
| At which level was the mutation acked? | `DurabilityLevel` / bucket minimum | Before success response |
| After active failure, does a copy still hold the mutation? | Replica state, promotion, failover policy | Intra-cluster |
| After multi-node/site loss, where do we recover from? | Backup/restore, DR/XDCR when supported | Outside one cluster or failure domain |
| Response lost—does business know the outcome? | Stable ID, idempotency, reconciliation | Across client, server, and external systems |
| Do SQL++ queries see the new state? | DCP/GSI and scan consistency | Query/Index Service |
| Could another writer overwrite state wrongly? | CAS, transactions, business rules | Business logic layer |

A `PERSIST_TO_MAJORITY` mutation does not create a DR site; `REQUEST_PLUS` does not make an earlier mutation more durable; CAS does not replace replication.

## 15. Persistence Levels and Limits When Data Sources Fail

### 15.1. `MAJORITY_AND_PERSIST_TO_ACTIVE`

Provides majority acknowledgment plus active persistence. If active loses **its disk as well**, active persistence is gone on that node, though replicas may still hold the mutation. Do not assume replicas persisted under this level.

### 15.2. `PERSIST_TO_MAJORITY`

Requires persistence across a majority; strengthens protection against certain memory/process failures. Yet the third copy is not required to persist, so losing multiple copies holding the mutation can still exceed protection bounds.

### 15.3. Accidental deletion or business corruption

An erroneous delete/edit mutation can replicate/persist cleanly; durability has no "undo" button. Backups/retention, business audits, restore points, and access controls are the required layers.

### 15.4. RPO must be scenario-bound

Never claim "RPO=0 for all incidents" from a level alone. Classify single-node loss, losing two majority copies, rack/zone loss, site loss, accidental deletion, and restoring from another copy.

## 16. Ambiguous Timeouts When Active Fails Over Mid-Flight

~~~mermaid
sequenceDiagram
    participant API as Order service
    participant SDK as Couchbase Java SDK
    participant A as Active V42
    participant B as Replica V42
    API->>SDK: INSERT orderId + MAJORITY
    SDK->>A: KV mutation
    A->>B: Replicate / confirm
    B-->>A: Conditions met
    Note over A,B: May have committed
    A--xSDK: Response lost when A fails
    SDK-->>API: Timeout / ambiguous outcome
~~~

**Timeout does not mean unwritten**. The SDK cannot tell for sure whether the server committed if the request was dispatched before the response was lost.

| Outcome | What can be concluded | Action |
|---|---|---|
| `MutationResult` success | Operation completed per effective durability contract | Continue workflow |
| `AmbiguousTimeoutException` | Unknown whether side effect occurred | Reconcile by ID |
| `DurabilityAmbiguousException` | Uncertain SyncWrite outcome | Do not assume rollback |
| `UnambiguousTimeoutException` | SDK has grounds to know this request caused no side effect | Budgeted retry and business checks |
| `DurabilityImpossibleException` | Level currently unachievable | Inspect bucket/replicas; do not auto-downgrade |
| `DocumentExistsException` | Insert encountered an existing ID | Compare business request fingerprint |
| `CasMismatchException` | Version changed | Re-read and compute business transition |
| SQL++ missing row | GSI may not have caught up | KV read/query consistency; do not treat as data loss |

SDK exceptions may be translated by Spring Data into other forms; verify **cause chains and versions** in integration tests.

### 16.1. Wrong retries create duplicates

~~~text
Wrong:
  Attempt 1 insert order::random-A -> ambiguous
  Attempt 2 insert order::random-B -> success
  Can create two orders for a single checkout.

Right:
  Document ID = tenant::42::checkout::checkout-abc
  Retry keeps the exact same ID and request fingerprint.
  On duplicate, read/reconcile business state.
~~~

### 16.2. One not-found does not finish reconciliation

While a SyncWrite is pending or the cluster is failing over, a single KV `get(id)` not finding the document is not enough to conclude the old mutation will not commit afterward. Set a reconciliation deadline, keep a fixed ID, and emit no new side effects from uncertainty.

## 17. Java SDK: Explicit Durability Requests Before Failover Testing

Couchbase Java SDK 3.x lets you set level and timeout per mutation. Assume `orders` points to collection `commerce.sales.orders`.

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

import java.time.Duration;
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;

String orderId = "tenant::42::checkout::checkout-abc";

JsonObject orderBody = JsonObject.create()
        .put("docType", "ORDER")
        .put("tenantId", "42")
        .put("checkoutId", "checkout-abc")
        .put("status", "CONFIRMED")
        .put("total", 1490000);

MutationResult result = orders.insert(
        orderId,
        orderBody,
        insertOptions()
                .durability(DurabilityLevel.MAJORITY)
                .timeout(Duration.ofSeconds(8))
);
~~~

Purpose of the example:

- `insert` is a **create-only** operation, detecting duplicate document IDs.
- `MAJORITY` requires SyncWrite majority; **does not confirm all three replicas** in a 2-replica bucket.
- `timeout(8s)` is an illustrative per-operation SDK deadline, **not a promise the server finishes in eight seconds**.
- When failover coincides with a running request, the outcome can be undetermined.
- `orderId` is stable so retries do not generate new IDs.

### 17.1. When majority persistence is desired

~~~java
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

orders.upsert(
        "checkpoint::settlement::2026-11-25",
        JsonObject.create().put("status", "DONE"),
        upsertOptions().durability(DurabilityLevel.PERSIST_TO_MAJORITY)
);
~~~

This code requires a compatible storage engine/bucket type, replica count, node availability, and server version. `upsert` can replace an existing document; use it for checkpoints if business logic allows, never unchecked for create-once orders.

### 17.2. `MAJORITY_AND_PERSIST_TO_ACTIVE` and CAS

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

var previous = orders.get(orderId);
var previousBody = previous.contentAsObject();

if (!"CONFIRMED".equals(previousBody.getString("status"))) {
    throw new IllegalStateException("Cannot transition status");
}

var updated = previousBody.put("status", "FULFILLED");

var saved = orders.replace(
        orderId,
        updated,
        replaceOptions()
                .cas(previous.cas())
                .durability(DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE)
);
~~~

- CAS detects if the document was modified by another writer since reading.
- Durability confirms replication/persistence per level.
- Business rules govern whether `CONFIRMED → FULFILLED` is valid.
- After failover, CAS and state may change; re-read on conflict rather than dropping CAS to force `upsert`.

### 17.3. The SDK handles routing, not all business logic

The SDK updates its cluster map and retries eligible requests when owners shift. It does not know "whether two checkouts are the same business action" or "whether the payment gateway already charged."

**SDK retry/reconnect ≠ business exactly-once.**

## 18. Spring Data Couchbase: Entity Mapping with Durability and CAS

On supported Spring Data Couchbase versions, set defaults on the entity:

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
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String docType;
    private String tenantId;
    private String checkoutId;
    private String status;
    private Long total;
    private String requestFingerprint;

    // Constructors/getters/setters omitted.
}
~~~

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

~~~java
OrderDocument saved = orderRepository.save(order);
~~~

When mutations go through Spring Data mapping, `@Document(durabilityLevel = MAJORITY)` is the **default level** per supported APIs.

Still:

- It does not create replicas, add Data nodes, or change bucket minimum.
- It does not guarantee mutations outside the repository also use `MAJORITY`.
- `@Version` is CAS/optimistic locking, not durability.
- A `save` exception after failover may require outcome classification; never infer "no entity returned = definitely not written."
- SDK exception names may be translated/wrapped by Spring Data; check versions and `cause`.

### 18.1. Repository does not show the level at the call site

~~~java
OrderDocument result = orderRepository.save(order);
~~~

There is no level parameter here. If you need clear code-level visibility for every critical write, use **template overrides** or explicit SDK adapters alongside bucket minimum checks.

### 18.2. Order creation should use create-only semantics

When an idempotency key must forbid creating a second order, `save`/upsert may not be the clearest choice. Consider fluent `insertById` or SDK `insert`, then handle duplicates via fingerprint checks.

## 19. CouchbaseTemplate: Overriding Levels for a Critical Mutation

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public final class CriticalOrderWriter {

    private final CouchbaseTemplate template;

    public CriticalOrderWriter(CouchbaseTemplate template) {
        this.template = template;
    }

    public OrderDocument insertCritical(OrderDocument order) {
        return template
                .insertById(OrderDocument.class)
                .withDurability(DurabilityLevel.PERSIST_TO_MAJORITY)
                .one(order);
    }
}
~~~

In Spring Data versions supporting fluent templates, `withDurability` picks a **per-operation** level instead of entity metadata defaults. Bucket minimum can still constrain the effective level.

**Note:** `insertById` fits create-only semantics, yet does not resolve ambiguous outcomes or verify whether a duplicate belongs to the same checkout. You still need business idempotency.

### 19.1. Direct SDK paths do not read Spring annotations

~~~java
// Using Couchbase Java SDK Collection:
orders.insert(orderId, jsonBody);
~~~

This call does not read `@Document(durabilityLevel = ...)` on `OrderDocument`. It is governed by SDK mutation options, defaults, and bucket minimum. If an application mixes repositories/templates with direct SDK calls, test **both write paths**.

### 19.2. Stronger levels can lower write availability during failover

Suppose an entity defaults to `MAJORITY` while one endpoint selects `PERSIST_TO_MAJORITY`. When disks or replicas degrade during failover, the stronger endpoint may slow down or fail more often. That is a design trade-off, not a Java bug when the server cannot satisfy the contract.

## 20. Reactive: Failover Does Not Make Retries Exactly-Once

The reactive Couchbase Java SDK returns `Mono`:

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

import com.couchbase.client.java.kv.MutationResult;
import reactor.core.publisher.Mono;

Mono<MutationResult> write = orders.reactive().insert(
        orderId,
        orderBody,
        insertOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

A publisher runs only upon subscription. With `retryWhen`, a new subscription can re-send the mutation, even if the previous mutation committed and its response was lost.

### 20.1. Anti-pattern example with random IDs inside `Mono.defer`

~~~java
Mono<?> unsafe = Mono.defer(() ->
        orders.reactive().insert(
                java.util.UUID.randomUUID().toString(),
                orderBody,
                insertOptions().durability(DurabilityLevel.MAJORITY)
        )
).retryWhen(reactor.util.retry.Retry.max(3));
~~~

On retry/resubscribe, the lambda inside `Mono.defer` can run again and generate a **different ID**. One HTTP checkout can create multiple orders after a timeout.

### 20.2. Stable ID and highly selective retries

~~~java
String stableId = "tenant::42::checkout::checkout-abc";

Mono<MutationResult> controlled = orders.reactive()
        .insert(
                stableId,
                orderBody,
                insertOptions().durability(DurabilityLevel.MAJORITY)
        )
        .retryWhen(
            reactor.util.retry.Retry.backoff(
                    2, java.time.Duration.ofMillis(150)
                )
                .filter(error ->
                    error instanceof
                    com.couchbase.client.core.error.UnambiguousTimeoutException
                )
        );
~~~

This only **illustrates filtering retries when the SDK determined the request caused no side effects**. Production requires overall deadlines, exception translation, monitoring, and application-layer duplicate/ambiguous handling.

**Never unconditionally retry an `AmbiguousTimeoutException` or `DurabilityAmbiguousException` by generating a new request/business ID.**

### 20.3. WebFlux cancellation does not roll back the server

`Mono.timeout(...)` or an HTTP client disconnecting can cancel the caller's subscription. It does not guarantee Couchbase rolled back a previously dispatched mutation. Thus an idempotency key must span WebFlux, service adapters, and reconciliation.

## 21. Business Idempotency After Failover: What Does It Protect?

Suppose a client sends `POST /checkout` with:

~~~text
Idempotency-Key: checkout-abc
tenantId: 42

Stable document ID:
tenant::42::checkout::checkout-abc
~~~

The record should store minimal reconciliation data:

~~~json
{
  "docType": "ORDER",
  "tenantId": "42",
  "checkoutId": "checkout-abc",
  "requestFingerprint": "sha256:...",
  "status": "CONFIRMED",
  "total": 1490000
}
~~~

If the first `insert` is ambiguous, the second attempt still uses **the same ID**. On `DocumentExistsException`:

1. Read the document by ID via KV.
2. Verify tenant, checkout ID, and request fingerprint.
3. If matched, return the result of the already-processed command per business rules.
4. If fingerprints differ, return conflict; never reuse one key for two distinct commands.
5. If unreadable during an incident/failover, keep an **unverified** state and emit no new payments/side effects.

### 21.1. Fingerprints must be canonical

Hashing raw JSON can differ due to field ordering, formatting, or number representation despite identical business meaning. Canonicalize business fields or store a clearly specified comparison field set. Never put passwords/payment tokens or PII into idempotency keys/logs.

### 21.2. Retention of idempotency records

If an idempotency record's TTL expires before a client can perform a late retry, the same command can trigger a new side effect. Pick retention long enough for your SLA/replay window, rather than setting a 5-minute TTL on a flow reconciled hours later.

### 21.3. Distinguish application retries from external retries

Gateways/mobile clients may re-send `POST` after receiving 504; the SDK also retries internally per protocol. Idempotency must span **both loops**, not just tweak the SDK's `RetryStrategy`.

## 22. Reconciliation Workflow for Uncertain Mutation Outcomes

A sensible flow:

~~~mermaid
flowchart TD
    A["Receive request + idempotency key"]
    B["Compute stable document ID and fingerprint"]
    C["INSERT with selected durability"]
    D{"Result?"}
    S["Clear success"]
    E["Duplicate -> KV get + fingerprint"]
    U["Ambiguous -> KV verify / reconciliation"]
    F["Durability impossible -> report infra error"]
    Q{"Matching business state?"}
    Y["Return existing result"]
    N["Unverified -> retain command for reconciliation"]
    X["Different fingerprint -> conflict"]
    A --> B --> C --> D
    D -->|"Success"| S
    D -->|"Duplicate"| E
    D -->|"Ambiguous"| U
    D -->|"Level unachievable"| F
    E --> Q
    U --> Q
    Q -->|"Yes"| Y
    Q -->|"Mismatch"| X
    Q -->|"Unclear"| N
~~~

**KV readback is not an all-proving oracle**. If the server still has a SyncWrite pending or the cluster is unstable, a single `get(id)` miss is not enough to prove the original mutation will never commit.

Reconciliation may require:

- Request ID, stable document ID, and fingerprint.
- Business command status, attempt count, and last timestamp.
- Mutation exception/SDK error context details.
- Gateway transaction reference or external source of truth.
- Backoff, total deadline, ownership, alerts, and case closure procedures.
- A **reliable** command store if processing must resume after process crashes.

### 22.1. Do not return `202 Accepted` without somewhere to hold the command

If Couchbase cannot confirm the write and the application lacks an independent durable inbox/queue, `202 Accepted` meaning "accepted for later processing" can be false. Return an "outcome unverified; reuse the same idempotency key" contract or an appropriate error—never pretend it was saved.

### 22.2. Do not re-charge gateways just because Couchbase timed out

Payment gateways are outside a Couchbase KV mutation. Use gateway idempotency and reconcile provider receipts/transaction IDs. Strong durability does not guarantee external side effects happen once.

## 23. CAS After Failover: Do Not Force Writes with Stale Metadata

CAS enables optimistic concurrency detection. Example:

~~~text
T0: order.status = CONFIRMED, CAS=V1
T1: Request A reads V1, prepares FULFILLED
T2: Request B also reads V1, prepares CANCELLED
T3: A calls replace(CAS V1) -> server may commit
T4: A's response lost during active failover
T5: B or A retries with CAS V1 -> may mismatch
~~~

On `CasMismatchException`:

- Do not assume A committed or failed.
- Re-read current state and validate business transitions.
- If already `FULFILLED` with A's exact command reference, you can confirm A achieved its goal after verification.
- If currently `CANCELLED`, obey the state machine and never blindly upsert `FULFILLED`.
- If unreachable during the incident, continue reconciliation.

### 23.1. CAS mismatch differs from durability failure

CAS mismatch indicates a stale version precondition. A durability error indicates ack/replication/persistence conditions failed or are unclear. Two exceptions lead to two triage paths.

### 23.2. CAS does not replace transactions

CAS protects one document. When orders and inventory must update atomically, consider Couchbase Transactions per SDK/server semantics; never substitute "two writes both using `PERSIST_TO_MAJORITY`."

## 24. Multi-Document Transactions and Failover

A business flow may require:

~~~text
1. Insert order::1001
2. Update inventory::sku-A1
3. Insert payment-record::1001
~~~

Three separate KV mutations with high durability **do not create atomicity**. If step 3 fails, steps 1/2 may already have committed.

Couchbase Transactions provide a multi-document boundary where supported, yet:

- Transactions have their **own** timeouts, retry/commit semantics, and durability configuration.
- Transaction callbacks can re-run on conflicts.
- Failover/network loss can force callers to reconcile transaction status.
- Never run non-idempotent external payments/emails/Kafka inside a retryable callback.
- Couchbase transactions do not span external systems.

**Durability protects acknowledged mutations; transactions protect atomicity within their scope; idempotency protects business command replays.**

## 25. After Failover, SQL++ May Not Yet See Existing Mutations

The Data Service and Index Service have different recovery paths. GSIs receive changes via **DCP** asynchronously, so after a successful KV mutation:

~~~text
KV get(id) -> new document committed.
SQL++ WHERE status = "CONFIRMED" -> row may not be visible yet.
~~~

After failover, the Index Service may also need to roll back/rebuild snapshots compatible with the new owner or catch up on DCP. That is **query freshness/index availability**, not proof that a durable mutation was lost.

### 25.1. Choose the right API when reconciling

| Goal | Suitable approach |
|---|---|
| ID known, inspect document after timeout/failover | KV `get(id)` and compare fingerprint/state |
| List tolerates lag | SQL++ `NOT_BOUNDED` |
| Query needs index caught up to request time | `REQUEST_PLUS` |
| Query needs to see known mutation tokens | `consistentWith(MutationState)` |
| Recover accidental deletions | Backup/restore/audit, not query consistency |

### 25.2. Do not treat `REQUEST_PLUS` as proof of persistence

`REQUEST_PLUS` waits for fresh indexes at query time; it does not confirm replicas persisted before mutation success. Conversely, `PERSIST_TO_MAJORITY` does not force GSIs to catch up automatically.

### 25.3. Queries can also time out due to failover

If the Index Service is catching up, a `REQUEST_PLUS` query can slow down or time out even though the Data Service safely persisted the mutation. Measure query p99/timeouts separately from KV durable timeouts.

## 26. TTL and Deletes Can Change Reconciliation Results

A session/order document with TTL/expiry metadata can legitimately expire. Failover does not disable TTL.

- `expiry` governs lifecycle.
- `DurabilityLevel` governs mutation ack conditions.
- `@Version`/CAS governs update preconditions.
- Index scan consistency governs GSI freshness.

For idempotency records or audit metadata, choose TTLs long enough for retry and reconciliation windows. A document deleted or expired after a successful mutation **does not mean durability failed**.

### 26.1. Accidental deletions can be "very durable"

If a wrong `remove` command commits and replicates/persists, replicas reflect the deletion as well. Only appropriate backups, audits, retention, and restore policies can revert to pre-deletion state.

## 27. Backup, XDCR, and DR: Scope Beyond Intra-Cluster Failover

| Mechanism | Protects against what? | Must NOT be treated as |
|---|---|---|
| Data replicas | Loss of a Data node/active vBucket per topology | Historical backup |
| Synchronous durability | Mutation acked per majority/persistence | Zero data loss across all failure types |
| Auto-failover | Reduces downtime when a node stops serving | Full-site disaster recovery |
| Rebalance/recovery | Restores placement and redundancy | Automatic fix for business duplicates |
| Backup/restore | Recovers from restore points upon data loss/deletion/corruption | Proven RPO/RTO without testing |
| XDCR/cross-cluster replication (when supported) | DR, cross-cluster sync per its semantics | Cross-region SyncWrite transaction/quorum |
| Business reconciliation | Reconciles order/payment states after dropped responses | Replacement for server-enforced durability |

### 27.1. RPO per node failure vs. RPO per region loss

An application may target zero loss of acked mutations under a single Data node failure, yet losing zero transactions when **an entire region goes dark** requires a DR solution meeting that RPO. XDCR typically replicates asynchronously; measure replication lag and cross-cluster failover capability.

### 27.2. Restore tests are required proof

Never infer from "backup job succeeded" that restores meet RPO/RTO. Test restores into an isolated environment, verifying integrity and business reconciliation; avoid test-restoring directly over production.

## 28. Observability: Track Data Recovery and Write Availability Separately

### 28.1. Application and SDK side

- Mutation counts by keyspace and requested durability.
- KV write p50/p95/p99 before, during, and after failover.
- Rates of `AmbiguousTimeout`, `DurabilityAmbiguous`, `DurabilityImpossible`, CAS conflicts, and duplicates.
- SDK retry attempts/reasons, total operation elapsed time.
- Count of business commands in `NEEDS_RECONCILIATION`.
- HTTP 5xx/timeouts, caller retry rates, duplicate orders/double charges.
- Remaining error budget, paused critical writes count.

### 28.2. Cluster side

- Data node availability and active/replica vBucket placement.
- Under-replicated/missing replicas, pending recovery/rebalance.
- Auto-failover events, `maxCount`, preserve-majority policy.
- Bucket minimum durability and fallback state if any.
- Disk I/O latency, CPU/memory/network, queues/backlogs.
- Index/DCP health to distinguish post-failover query lag.
- Backup success, restore RPO/RTO, and DR replication state.

Exact metric names and endpoints depend on Couchbase Server/Capella and SDK versions; check existing dashboards rather than asserting nonexistent metric names.

### 28.3. Reconcilable logs without leaking secrets

~~~text
timestamp=2026-11-25T03:10:00Z
service=order-service
operation=KV_INSERT
keyspace=commerce.sales.orders
requestId=checkout-abc
documentIdHash=redacted
durabilityRequested=MAJORITY
outcome=AMBIGUOUS
attempt=1
sdkException=AmbiguousTimeoutException
latencyMs=...
clusterEvent=failover-observed
reconciliationStatus=OPEN
~~~

This format is illustrative, not a claim that the SDK supplies every field automatically. Never log passwords, raw payment tokens, or document bodies containing PII.

## 29. Operations Runbook: Failover Just Occurred

Runbooks must be tailored by system owners. This is a **verification and decision framework**, not a command to arbitrarily hard-failover production.

### Phase A — Detect and isolate

1. Identify time of node failure and affected nodes/services.
2. Identify buckets and vBuckets with actives/replicas on that node.
3. Classify hard/graceful/auto failover; capture topology and policy settings.
4. Note ongoing rebalances and any mutation errors right before/after the event.
5. Separate Data Service unavailability from Index/Query-only failures.

### Phase B — Protect newly committed data

1. Inspect remaining replicas, active promotions, quorum, and missing copies.
2. **Before failing over additional nodes**, assess risk of eliminating an entire majority holding new mutations.
3. Check `failoverPreserveDurabilityMajority`, `maxCount`, and manual intervention runbooks.
4. Never enable `durabilityImpossibleFallback` out of habit; if proposed, obtain RPO owner approval.
5. Never declare critical writes succeeded based solely on timeouts/ambiguous responses.

### Phase C — Restore service and redundancy

1. Recover the Data node or add a node with sufficient capacity per procedure.
2. Rebalance so active/replica distribution reaches target topology.
3. Monitor disk/network load and write p95/p99 during recovery.
4. Check Index Service/GSI after Data failover if the app relies on SQL++.
5. Run `insert/get/replace` smoke tests on target keyspaces at the right durability.
6. Verify backups/DR if the outage exceeded cluster scope.

### Phase D — Business post-incident audit

1. Collect ambiguous requests around the failover window.
2. Run reconciliation by stable IDs, fingerprints, and gateway references.
3. Detect duplicates, lost updates, missing orders, and double charges.
4. Record actual RPO/RTO against targets.
5. Fix capacity, topology, alerts, and retry budgets if gaps are found.

## 30. Controlled Failover Testing in Staging

**Never** hard-failover production to complete an exercise. Tests require an environment authorized to isolate nodes/networks, with DBA/SRE ownership and rollback.

| Test | Topology/condition | What must be verified |
|---|---|---|
| **0 replicas** | One Data node, `MAJORITY` | 1/1 provides no copy to promote if the node is lost |
| **1 healthy replica** | Two Data nodes | 2/2 majority; measure latency and status |
| **1 offline replica** | Node holding replica unreachable | Durable writes may fail quorum; do not falsely report success |
| **2 healthy replicas** | Three Data nodes | 2/3 majority; one lagging replica may still succeed |
| **Fail over one active** | Mutation reached majority, another copy survives | Check data state after promotion/recovery |
| **Both majority-holding nodes removed** | Very cautious failure drill | Understand acked-yet-third-copy-stale limit; simulate only in lab |
| **Response dropped after commit** | Staging proxy/fault injection | Zero duplicates created; reconciliation succeeds |
| **Rebalance during writes** | Controlled maintenance | SDK routing, ambiguous outcomes, retry rates |
| **Slow disk** | Persist levels | p99, timeouts, and storage metrics |
| **Approved fallback in test** | Majority unavailable | Confirm contract changed and know how to disable |
| **Post-failover queries** | GSI/DCP recovery | Do not confuse index lag with lost KV mutations |
| **DR restore** | Restore to isolated cluster | Measure RPO/RTO and business integrity |

### 30.1. Business-layer acceptance criteria

A successful test must verify:

- Never two orders for the same idempotency key.
- Never two charges from one checkout.
- Ambiguous requests are not forced into "unwritten."
- If failover breaks majority, critical writes do not silently change levels.
- After recovery/rebalance, active/replica placements match target.
- RPO/RTO evidence aligns with declared failure scenarios.

### 30.2. Do not just stop the app and call it a failover test

Stopping a Java service or setting low HTTP timeouts mainly causes caller-side errors; it does not show how the cluster promoted actives. True failover testing requires node/vBucket evidence from DBA/SRE.

## 31. Case Study A — Active Node Fails After Order Was Acked

**Context:** two-replica bucket, A active, B/C replicas. Mutation M achieved `MAJORITY` on A+B; A fails.

Evaluation:

1. B holds M, giving a basis to preserve the mutation across a single node failure.
2. The cluster must promote an eligible owner and the SDK updates routing.
3. KV reads may time out briefly during handoff; this does not mean the document was lost.
4. After failover, the cluster needs recovery/rebalance to recreate redundancy.
5. N-1 capacity, p99, and health must be measured.

**Lesson:** data recovery, availability restoration, and redundancy restoration are **three distinct milestones**.

## 32. Case Study B — Both Copies Holding Mutation Are Failed Over

**Context:** mutation M was acked on A+B; C was lagging. A and then B are failed over sequentially.

Even though the initial request received `MAJORITY` success, C may lack M. This goes beyond the single-copy loss scenario normally protected by majority.

Risk mitigations:

- Place Data copies across independent failure domains.
- Review auto-failover `maxCount` and preserve-majority policies.
- Avoid subsequent manual failovers before understanding replica state.
- Test backups/DR for multi-node/site failures.
- After incidents, reconcile acked business commands.

**Lesson:** never say "two replicas mean surviving any two node losses."

## 33. Case Study C — API Times Out While Node Promotes

**Context:** mobile sends `POST /checkout` with a fixed key; the SDK sends a `MAJORITY` mutation. Active fails before the response reaches mobile; the API times out.

**Mistake:** creating a new checkout ID and charging the gateway again.

**Correct:** keep the idempotency key, verify KV with the stable ID and fingerprint, classify ambiguous, and retain for reconciliation if uncertain. The gateway must receive its own idempotency key.

**Lesson:** server durability does not create business exactly-once; dropped responses can occur right during failover.

## 34. Case Study D — Enabling Fallback When Replica Goes Down

**Context:** one-replica bucket, replica offline, durable writes erroring. An operational proposal suggests turning on `fallbackToActiveAck` to keep accepting orders.

Evaluation:

1. Can sustain writes, yet **majority is no longer guaranteed** for some successes.
2. If orders must not be lost after a node failure, the business owner must approve the new RPO.
3. If unacceptable, return an error/not-accepted status or use a pre-built independent durable workflow queue.
4. Require alerts, time limits, audits, redundancy restoration, disabling fallback, and reconciliation.

**Lesson:** boosting availability by weakening durability is a business decision, not a harmless code optimization.

## 35. Practice Exercises

### Exercise A — vBuckets and failover

Sketch an A/B/C topology with active V42 on A and replicas on B/C. When A fails, what must happen for KV by ID to serve again? Does the SDK manually pick which node holds the document?

### Exercise B — Majority

With 0, 1, and 2 replicas, compute majority. Why can a 3-replica bucket not use Sync Writes by default per current docs?

### Exercise C — Guarantee on single-copy loss

Mutation M achieved `MAJORITY` on A+B. If A is lost and B survives, why is there a basis to preserve M? Which service and redundancy recovery steps still remain?

### Exercise D — Losing the entire majority

A+B hold M, C does not. A+B are failed over. Can M be lost even though the SDK received success? Why does `PERSIST_TO_MAJORITY` also not force C to have persisted?

### Exercise E — Auto-failover policies

Compare `maxCount` and `failoverPreserveDurabilityMajority`. Which caps failover count, and which aims to protect majority? How can each choice impact availability?

### Exercise F — Hard vs. graceful

When can graceful failover be used? Why can hard failover not ask a dead node to ship remaining pending mutations?

### Exercise G — Java SDK

Write `orders.insert(id, body, insertOptions().durability(MAJORITY))` and `replace` combining CAS with `MAJORITY_AND_PERSIST_TO_ACTIVE`. State the two problems CAS and durability solve.

### Exercise H — Spring Data

An entity has `@Document(durabilityLevel=MAJORITY)`. Can you infer from that alone that the bucket has enough healthy replicas? If a direct SDK write passes no options, which level may apply?

### Exercise I — Reactive retry

A `Mono.defer` generates a new ID per subscription and retries on timeout. What can happen if the first attempt committed while the response was lost? Design a stable ID and proper retry filter.

### Exercise J — Ambiguous timeout

`POST /orders` hits an ambiguous error. A single `get(id)` returns not-found. Can you conclude the old mutation could not have committed? Propose a reconciliation workflow.

### Exercise K — Post-failover GSI

KV `get(id)` sees the new body, yet `NOT_BOUNDED` SQL++ does not. Why does this not prove durable write failure? When is `REQUEST_PLUS` used?

### Exercise L — DR

Write two distinct RPOs: one for single Data node loss, one for full region loss. Which case does intra-cluster durability address? Where are backup/XDCR/restore tests needed?

### Exercise M — Degraded cluster

After auto-failover, read APIs work, yet `PERSIST_TO_MAJORITY` writes time out. Outline how to triage replicas/disk/network, retry budgets, and escalation timing.

### Exercise N — Runbook

Design a staging failure drill with A/B/C: successful mutation, single-node failover, recovery/rebalance, redundancy verification. Which metrics, acceptance criteria, rollback, and owners are needed?

## 36. Pre-Production Checklist

- [ ] Document approved failure scenarios, RPO, and RTO in writing.
- [ ] Know Data vBucket active/replica placement, not just node counts.
- [ ] For Sync Writes per current docs, use 0–2 replica buckets; never assume 3 replicas are supported.
- [ ] Understand 1/1, 2/2, and 2/3 majorities along with limits when copies are missing.
- [ ] Never promise 0 replicas survive losing the sole Data node.
- [ ] Distinguish pending, committed, and SDK-received responses.
- [ ] Never infer from `MAJORITY` success that all replicas received/persisted.
- [ ] Account for the risk of losing the entire set of Data nodes holding majority.
- [ ] Review auto-failover `maxCount` and `failoverPreserveDurabilityMajority` per edition/version.
- [ ] Never manually fail over additional nodes holding new mutations without understanding risk.
- [ ] Treat `durabilityImpossibleFallback` as a guarantee degradation requiring approval.
- [ ] After failover, perform recovery/rebalance and verify actual replica placement.
- [ ] Maintain N-1 capacity and monitor disk/network latency during recovery.
- [ ] Spring Data entity defaults do not replace bucket policies/topology.
- [ ] Ensure direct SDK writes specify explicit durability options when needed.
- [ ] Use CAS for concurrent updates, transactions for multi-document invariants.
- [ ] Use stable IDs, fingerprints, and idempotency for retries after ambiguous outcomes.
- [ ] Never treat HTTP timeouts/Reactor cancellations as Couchbase rollbacks.
- [ ] Never use `NOT_BOUNDED` SQL++ as proof a write does not exist.
- [ ] Distinguish Data replicas, GSI replicas, XDCR, and backups.
- [ ] Maintain backups/DR, restore drills, and business reconciliation for outages beyond cluster scope.
- [ ] Measure KV p95/p99, durability errors, failover/rebalance events, and under-replication.
- [ ] Run failure drills only in authorized environments with owners and rollback.

## 37. Summary

**Failover restores serving availability; durability defines the conditions a mutation must satisfy before acknowledgment.** In Couchbase, a mutation succeeding at `MAJORITY` generally has an extra copy to withstand a single Data node failure under matching topology/protocol. Yet with a two-replica bucket, majority is only **2/3**: if both nodes holding a new mutation fail over before the third copy catches up, data can still be lost.

Persistence levels increase protection against certain failures yet do not make every replica persist, nor do they replace backups/DR. Auto-failover policies, majority preservation, replica placement, recovery/rebalance, and N-1 capacity govern real-world recoverability.

With **Spring Data Couchbase**, separate `@Document.durabilityLevel`, `CouchbaseTemplate.withDurability`, SDK mutation options, and bucket minimum from business idempotency, CAS, and transactions. When a mutation response is lost during failover, never assume failure: use stable IDs, read/reconcile, bounded retries, and reconciliation. Sound design defines not only an enum, but also **failure scenarios, runbooks, metrics, drills, and verified RPO/RTO**.

## Official References

1. [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): Sync Writes, majority, persistence, guarantees, and failover limits.
2. [Couchbase Server — Auto-Failover Settings](https://docs.couchbase.com/server/current/rest-api/rest-cluster-autofailover-enable.html): `maxCount` and `failoverPreserveDurabilityMajority` policies in supported environments.
3. [Couchbase Server — Server Group Awareness](https://docs.couchbase.com/server/current/learn/clusters-and-availability/groups.html): placement and failure domains.
4. [Couchbase Server — Creating and Editing Buckets](https://docs.couchbase.com/server/current/rest-api/rest-bucket-create.html): replica count, durability minimum, and fallback in supported versions.
5. [Couchbase Java SDK — KV Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): mutation options and `DurabilityLevel`.
6. [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): ambiguous timeouts, retry/idempotence, and error contexts.
7. [Spring Data Couchbase — Template and Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): entity metadata and `withDurability(...)`.

This lesson uses illustrative examples to teach design and operational methodology. Before applying, verify the exact **Couchbase Server/Capella version, edition, bucket type, topology, Java SDK, and Spring Data version** in your project; STEP 6 will conduct a separate academic Content QA pass.
