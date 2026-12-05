# Trade-offs Between Data Safety, Latency, and Availability in Couchbase

> **Chapter:** Write Durability  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **safety of an acknowledged mutation** (*write durability*), **latency**, and **write availability**.
2. Explain why waiting for more replicas or waiting for persistence increases data protection yet can also make writes slower, or even impossible to complete when a cluster is degraded.
3. Choose `NONE`, `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, or `PERSIST_TO_MAJORITY` based on the failures to tolerate, rather than choosing by the slogan "stronger is always better."
4. Analyze the impact of **replica count**, majority, failover, rebalance, disk/network saturation, and fallback options on write outcomes.
5. Distinguish **deterministic errors**, **durability-impossible errors**, and **ambiguous outcomes** to handle retries/idempotency safely.
6. Design SLIs/SLOs for p95/p99 write latency, success rate, RPO/RTO, and controlled failure-drill scenarios.
7. Apply write policies in the Java SDK, Spring Data entities, `CouchbaseTemplate`, and reactive APIs.
8. Present an architectural decision with **risks, measurements, and a rollback plan** rather than merely configuring an enum.

## 2. One Goal with Three Dimensions: Safe, Fast, and Available

Suppose `POST /orders` must save a new order to `commerce.sales.orders`. Product requires:

- **Safe:** after the API reports "order received," we do not want the mutation to disappear if a Data node fails under defined scenarios.
- **Fast:** HTTP API p99 stays within the latency budget.
- **Available:** the application continues accepting orders when a node is down.

These three desires can **conflict**. If a write only requires the active node to respond, wait time decreases, but quorum/persistence is not yet reached. If a write mandates majority, losing a replica can cause quorum-requiring operations to **fail to acknowledge success**, even though active is still reachable. If persistence on majority is required, slow disks can push p99 up.

~~~mermaid
flowchart TD
    Goal["Requirement: write order"]
    Safety["Data safety<br/>RPO / failure scenarios"]
    Latency["Latency<br/>p95 / p99 write latency"]
    Availability["Write availability<br/>success / error rate under failure"]
    Config["Choice of durability + replicas + timeout + workload"]
    Goal --> Safety
    Goal --> Latency
    Goal --> Availability
    Config --> Safety
    Config --> Latency
    Config --> Availability
~~~

No single application configuration guarantees simultaneously **zero data loss across all failures**, **low latency under all loads**, and **every mutation succeeding while any part of the cluster is down**. You must specify **which failures**, **what deadlines**, and **which acceptable states**.

### 2.1. Distinguish read availability from write availability

A cluster may still serve `get(id)` or return `SQL++` results, yet fail to complete `MAJORITY` mutations due to lacking the required replicas. Therefore:

- **Read availability:** can read APIs still serve?
- **Write availability:** can write APIs at the **requested durability level** still succeed?
- **Business availability:** does the overall flow (e.g., checkout) still satisfy the user contract?

Seeing a health check report UP is not enough to conclude that checkout can still write safely.

## 3. Three Milestones of the Write Path: Active, Replica, Persistence

Couchbase distributes documents into **vBuckets**, each having one **active** and, depending on configuration, **replicas**. An active vBucket resides on a Data node; different vBuckets have their actives on different Data nodes. There is no single cluster-wide "master node" receiving all writes.

~~~text
Document ID: tenant::42::order::1001
Bucket: commerce
Scope: sales
Collection: orders

vBucket V (illustrative):
  Data node A: active
  Data node B: replica
  Data node C: replica (if configured with 2 replicas)
~~~

~~~mermaid
flowchart LR
    App["Spring Data / Couchbase SDK"]
    Active["Data node A<br/>Active vBucket"]
    ReplicaB["Data node B<br/>Replica"]
    ReplicaC["Data node C<br/>Replica if any"]
    DiskA[("Disk A")]
    DiskB[("Disk B")]
    DiskC[("Disk C")]
    App -->|"KV mutation"| Active
    Active -->|"Replication"| ReplicaB
    Active -->|"Replication"| ReplicaC
    Active -->|"Persistence"| DiskA
    ReplicaB -->|"Persistence"| DiskB
    ReplicaC -->|"Persistence"| DiskC
    Active -.->|"Ack per effective durability"| App
~~~

Three distinct things exist:

1. **Active processes/acks the mutation:** not enough to claim it reached replicas or persisted unless the corresponding level was requested.
2. **Replicas acknowledge the mutation:** improves data preservation when active fails, though a replica receiving a mutation in memory has not necessarily persisted it.
3. **Persistence:** the mutation is durably stored to storage per Couchbase Server/bucket semantics; this is not an independent backup.

Replication/persistence can occur concurrently. **The durability level dictates which conditions must be met before returning success**, not a fixed schedule for every internal step.

### 3.1. A "successful" write can carry different meanings

- For regular writes without extra synchronous durability requested, the server can return success without waiting for majority/persistence.
- For `MAJORITY` writes, the majority threshold must be met per the durable write protocol.
- For levels requiring persistence, the corresponding persistence condition must also be met.
- On timeout, the client may **not know** whether the server completed the mutation.

Do not use fixed waits like `sleep(300 ms)` to "create durability." Use server-enforced options and handle outcomes per semantics.

## 4. Four Durability Levels and What They Protect

With Couchbase Java SDK 3.x, the commonly used enum is:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
~~~

| Level | Write condition that must be met | Common impact | Does NOT solve |
|---|---|---|---|
| **`NONE`** | No extra synchronous durability requested by mutation; subject to bucket minimum | Fewer wait conditions on write path | Losing mutations near failure, lack of quorum |
| **`MAJORITY`** | Majority of relevant data copies acknowledge mutation in memory per protocol | Waits for replication/quorum | Does not require persist on active |
| **`MAJORITY_AND_PERSIST_TO_ACTIVE`** | Majority acknowledged **and** active persists | Adds dependency on active persistence | Does not require every replica to have persisted |
| **`PERSIST_TO_MAJORITY`** | Persistence on majority of relevant data copies | May yield highest tail latency when storage is slow | Does not replace backups or transactions |

Higher levels impose more conditions before the server acks success, yet data can still be lost in **failures outside the guarantee scope**, such as valid accidental deletions, multi-failure-domain outages, or restoring from an overly old backup.

### 4.1. `NONE` does not mean "no replicas"

The server can still replicate and persist. `NONE` only means **the client does not wait for those synchronous durability milestones** before treating the mutation as complete, subject to server minimum policies.

### 4.2. What does `MAJORITY` protect?

If the active node fails after a majority write commits and an eligible replica still holds the data, the cluster has a basis to fail over without losing the mutation within the documented guarantee bounds. However, `MAJORITY` **does not require syncing to disk** before returning success.

### 4.3. Levels with persistence are not absolute guarantees

`MAJORITY_AND_PERSIST_TO_ACTIVE` ensures active has a persisted copy. `PERSIST_TO_MAJORITY` raises persistence requirements across multiple copies. Yet if an entire site is lost, data is deleted by a valid operation, or an older version must be restored, **backup/DR** is required rather than relying solely on single-mutation durability.

### 4.4. Non-linear cost

You cannot say every environment is always 2x or 3x slower when raising levels. Latency also depends on disk I/O, inter-Data-node networking, replica health, transaction contention, sizing, and concurrent load. Measure p95/p99 on representative workloads.

## 5. Majority and Replica Count: The Deciding Point for Write Availability

Current Couchbase Server documentation describes majority based on the configured replica count for a bucket. For configurations supporting synchronous durability in current docs:

| Replica count | Active + replica copies | Majority required | Notes |
|---|---:|---:|---|
| **0** | 1 | 1 | Single copy: quorum provides no protection against losing that Data node |
| **1** | 2 | 2 | Either copy becoming unavailable can prevent durable writes from completing on affected vBuckets |
| **2** | 3 | 2 | Mathematically still able to reach majority if only one of the three copies is unavailable |
| **3 or more** | Not supported for synchronous durability per current Server docs | — | Do not plan assuming a 3/4 majority |

**Important note:** the formula `floor(N/2)+1` helps explain quorum when N is the participating copies, yet **current Couchbase documentation limits durable writes to buckets with at most two replicas**. Therefore, do not extrapolate the table to 3 replicas as a supported configuration. Verify actual version/edition/bucket support during deployment.

### 5.1. Example with one-replica configuration

~~~text
A = active vBucket
B = replica vBucket
Required majority = 2

A and B healthy:
  MAJORITY -> can complete.

B fails:
  A still accepts KV connections,
  but mutations requiring MAJORITY may fail to reach quorum.
~~~

During this window, **regular writes** may still work within cluster limits, whereas **durable writes at the requested level** may return errors. That is the availability trade-off made to avoid pretending data is protected per contract.

### 5.2. Two replicas do not mean "surviving any two-node loss"

With one active and two replicas, arithmetic majority is two copies. Yet if active fails over, a replica is stale, the network partitions, or copies share a failure domain, outcomes depend on cluster state and recovery progress. Never promise "tolerates losing two nodes" merely because two replicas exist.

### 5.3. Quorum is per vBucket, not cluster-wide node count

An eight-Data-node cluster does not mean an order is replicated to all eight. A specific vBucket still has one active and the configured number of replicas; only those relevant copies participate in that mutation's durability condition.

## 6. When a Node Fails: Read Availability and Write Availability Diverge

Consider a vBucket with active A and replica B, with mutations using `MAJORITY`.

~~~mermaid
sequenceDiagram
    participant App as order-service
    participant A as Active vBucket A
    participant B as Replica B
    App->>A: insert(orderId, MAJORITY)
    A->>B: Replicate / wait for ack
    Note over B: Replica loses connectivity
    B--xA: No response ack
    A-->>App: Possible timeout / durability impossible
    Note over App: Do not auto-downgrade durability and return success
~~~

The application must know: **failing to confirm the safety level does not mean the document definitely does not exist**. Some errors indicate the operation could not complete; some have ambiguous outcomes. Classify according to the actual exception/result.

### 6.1. Active fails, replica survives

If active A fails after a mutation committed with majority, a replica holding the data can be promoted via failover when eligible. Yet whether failover is enabled, how long it takes, and what guarantees the cluster retains afterward are topology/operations questions.

### 6.2. Replica fails, active still serves

Some KV operations not requiring synchronous durability may still succeed; operations requiring majority may be impacted. Do not use a successful `get(id)` to conclude `insert(..., MAJORITY)` is also guaranteed to succeed.

### 6.3. Slow disk, normal replicas/network

`MAJORITY` may not wait for persistence, whereas `MAJORITY_AND_PERSIST_TO_ACTIVE` and `PERSIST_TO_MAJORITY` depend on durable I/O. Under disk saturation, write p99 can spike sharply specifically for operations requiring persistence.

### 6.4. Network or response loss

The server can commit and then lose the response. This is an **ambiguous outcome** on the client, even when the requested durability level was satisfied. Never retry with a new business ID.

## 7. Exceptional Case: Durability-Impossible Fallback

According to current Couchbase Server documentation, buckets have an operational option `durabilityImpossibleFallback` in certain environments to **allow reporting success for some durable writes when majority is unavailable**.

This removes a **write availability** blocker, but breaks the core guarantee the application thinks it is receiving: a write reporting success **no longer means the requested quorum was achieved** while fallback is active. Couchbase warns that the safety level of such writes may be equivalent to regular writes without synchronous durability.

### 7.1. Illustrative trade-off matrix

Suppose a bucket has 1 replica and one Data node has failed over:

| Mode | Mutation requiring `MAJORITY` | Impact |
|---|---|---|
| Fallback **off** | May fail to complete due to missing quorum | Preserves contract: does not report success when guarantee is unmet |
| Fallback **on** and case supported | Server may report success despite insufficient majority | Preserves partial write capability, yet **increases risk of data loss** |
| Node holding active also unavailable | Cannot assume fallback saves all writes | Still depends on vBucket owner and cluster state |

**This is not a default fix to turn on** for timeouts. In critical systems, enabling fallback can cause APIs to return success at a real guarantee weaker than business requirements. Moreover, transactions relying on durable writes also face degraded data guarantees.

### 7.2. Policy when fallback must be considered

1. Document **who has authority to approve** degrading guarantees.
2. Specify **which data categories** can tolerate mutation-loss risk.
3. Track duration enabled, affected vBuckets, mutation counts, and business impact.
4. Set explicit alerts so application teams know the contract has changed.
5. Have a plan to **disable fallback and restore redundancy** as soon as appropriate.
6. Audit/reconcile business records written during the degraded period.

This option should only be operated by cluster owners following a runbook; this lesson **does not recommend developers enabling it on their own in production**. Availability and configuration details depend on the actual version/deployment.

## 8. CAP and PACELC: Ways of Thinking, Not Formulas Replacing APIs

In distributed systems, people sometimes say "if you want consistency, sacrifice availability." You can use that spirit to understand why **not reporting success without quorum** is a choice that protects the safety contract.

However, do not apply CAP slogans directly to explain every detail of Couchbase:

- **CAP** addresses consistency/availability under network partitions in a specific model, and does not directly define each `DurabilityLevel` or RPO.
- **PACELC** reminds us that **even without partitions**, reducing latency often requires trading off coordination/consistency requirements.
- **Durability**, **transaction isolation**, **business invariants**, and **GSI freshness** are not the same concept.

In this lesson, the practical question is: **how many copies must acknowledge a mutation before success, and what should be returned if not enough copies exist?** Use Couchbase's concrete conditions instead of simply labeling a cluster "AP" or "CP."

## 9. RPO, RTO, SLO: Turning Slogans into Measurable Requirements

### 9.1. Recovery Point Objective — RPO

**RPO** is the amount of data (typically expressed as time or transaction scope) an organization can tolerate losing after an incident/recovery.

Examples:

- Rebuildable caches: can tolerate losing some recent mutations.
- Confirmed orders: require not losing durably acknowledged orders under **a single Data node failure scenario** within the defined guarantee scope.
- Recovery from losing an entire region: requires dedicated DR and cross-region replication/backups, which cannot be inferred solely from `PERSIST_TO_MAJORITY` inside one cluster.

### 9.2. Recovery Time Objective — RTO

**RTO** is the target time to restore service after an incident. Writes with very high durability that stall for long periods when replicas are short may not fit checkout RTO. You need both a redundancy restoration plan and an operational plan when writes are blocked.

### 9.3. Application SLIs/SLOs

| Metric | Example internal target (illustrative) | What to measure |
|---|---|---|
| **Write p95/p99** | KV write p99 < 250 ms when healthy | From application and SDK |
| **API p99** | POST /orders p99 < 800 ms | Full validation/DB/response |
| **Write success rate** | ≥ 99.9% over defined measurement window | Errors by type and cluster state |
| **Ambiguous rate** | Keep near 0; every case reconciled | Requests with unclear outcomes |
| **Durability compliance** | 100% of critical writes use approved level | Code paths, policy, and telemetry |
| **RPO/RTO** | Per defined node/zone/DR scenarios | Failure drills and restore tests |

These numbers are **illustrative only**, not figures published by Couchbase. Each SLO must specify the sample, healthy/degraded window, percentile, and calculation period.

### 9.4. Do not average to promise p99

An endpoint with multiple sequential mutations must consider the **tail latency** of each step and correlations across steps. Do not add individual operation p99s as an exact formula for HTTP p99; measure end-to-end requests under representative workloads.

## 10. Latency Budget for the Write Path

Example checkout with an 800 ms p99 budget (illustrative only):

~~~text
Client -> API gateway -> Order service
  Auth + validate                  ~40 ms (illustrative)
  Query/lookup business state      ~80 ms
  KV mutation with durability      must measure in practice
  Event/response                   ~30 ms
  Network + GC + tail headroom     remainder
~~~

If the API requires `PERSIST_TO_MAJORITY` and peak-hour disk/network load pushes mutation p99 up, the endpoint may breach its SLO even while data remains well protected. Do not simply drop the level right away, because doing so **shifts cost from latency into data-loss risk**.

### 10.1. Five ways to reduce latency without changing the durability contract

1. **Reduce unnecessary sequential round trips**: embed related data in documents when appropriate; avoid N+1 queries.
2. **Place the app close to the cluster** or in an appropriate region/network to lower RTT.
3. **Optimize document size and write amplification**; avoid rewriting huge JSON blobs when targeted APIs fit.
4. **Fix real bottlenecks:** replica/network/disk saturation, capacity, failure domains.
5. **Bound concurrency/retry storms**; use connection reuse and sensible timeouts.

Reactive execution helps serve concurrent I/O, yet it does not shorten the time the server must wait on replicas/disks for **a single durable write**.

## 11. Availability Must Be Measured per Operation and Level

Suppose the cluster just lost a node:

~~~text
GET /orders/{id}           -> may succeed
SELECT ... WHERE status    -> may run, depending on Query/Index
INSERT order with NONE     -> may succeed
INSERT order with MAJORITY -> may fail due to missing quorum
~~~

This is not a contradiction. Operations have **different service dependencies and acknowledgment conditions**.

### 11.1. Analysis table by failure scenario

| Incident | Data risk | Latency impact | Write availability impact |
|---|---|---|---|
| **Replica B loses connectivity**, 1-replica bucket | Non-quorum writes carry higher risk | Retries/waits increase | Durable writes for affected vBuckets may fail to complete |
| **Active fails** | Pending/ambiguous mutations need verification | Failover/rerouting adds latency | Temporary disruption before new owner serves |
| **Disk saturation on active** | Does not automatically imply data loss | Persistence-level p99 rises | Timeouts when budget is exceeded |
| **Disk saturation on replica** | Affects persist-to-majority | Tail latency increases | May fail to satisfy level |
| **Network jitter** | Responses can be lost after commit | p99/timeouts increase | Client may see ambiguous errors |
| **Rebalance** | Rare ambiguous mutations possible | Load/RTT shifts temporarily | Verify durability and retries |
| **Valid accidental deletion** | Replicas propagate deletion as well | Not directly relevant | Writes may succeed, yet data is wrong |
| **Entire region lost** | Requires out-of-cluster DR/backups | High RTO without planning | Local cluster cannot serve |

The table describes trends. Actual outcomes depend on version, bucket type, replica placement, failover mode, and network.

## 12. Choose Levels by Business Value, Not Entity Names

| Data category | Regenerability | Suggested RPO for discussion | How to choose the level? |
|---|---|---|---|
| Search result cache | Rebuildable | Tolerates losing some recent writes | `NONE` can be reasonable if no stronger policy applies |
| Login session | User can re-authenticate | Often tolerates some loss, though UX must be weighed | Compare cost against `MAJORITY` |
| Shopping cart | Partially recoverable | Depends on UX/business | Check replica count requirements |
| Draft order | Can ask user to re-enter | Medium risk | `MAJORITY` can be a baseline to evaluate |
| Confirmed order | Hard to regenerate accurately | Clear requirements for failure scenarios | Compare `MAJORITY` and persistence levels |
| Payment state | Very sensitive to drift | Strict RPO and reconciliation | Durability + idempotency + workflow consistency |
| Audit event | Legal/retention dependent | Can be strict | Durability together with backup/retention, never alone |

This is **not a mandatory configuration table**. A session holding unsaved work may be more critical than a cache, and an order might be safely reconstructed if an upstream system maintains an authoritative log. Understand whether data can be **accurately regenerated**, not merely "another record exists to look at."

### 12.1. Less critical writes do not mean irresponsibility

If using a lighter level for caches, you still need TTLs, backfills, clear sources of truth, and rebuild mechanisms when a node fails. Do not accept an unrecoverable user event and secretly treat it like a cache.

### 12.2. Critical writes need more than just a level

A payment record may use a strong persistence level, yet preventing double charges also requires:

- Stable IDs/idempotency keys.
- A business state machine and appropriate CAS or transactions.
- A reconciliation system with the gateway.
- Backup/restore and DR.
- Monitoring of ambiguous mutations.
- Procedures for handling inability to write durably during an incident.

## 13. Decision Table from Requirements to Configuration

Before selecting a level, answer these questions:

1. **Under which failures may a mutation already reported as successful NOT be lost?** Active restart, single-node loss, multi-node loss, zone loss, or region loss?
2. **How many replicas exist, and which failure domains do they reside in?**
3. **Is storage persistence needed, or majority acknowledgment only?**
4. **When quorum cannot be reached, must the system return an error, queue, or allow writes at a lower guarantee per policy?**
5. **What are the write p99 and HTTP deadline?**
6. **Can records be reconciled or regenerated from another source?**
7. **Who has authority to approve changing RPO during an incident?**
8. **Do backups/DR cover failures beyond the cluster's scope?**

### 13.1. Example of a reviewable decision

~~~text
Use case: confirm PAID order
Risk: mutation reported as success must not be lost on a single Data node failure
Target: API p99 < 800 ms at defined load
Data topology: bucket with 2 replicas, appropriate failure domains
Selected candidate: PERSIST_TO_MAJORITY
Fallback: disabled in normal operations
On quorum failure: return checkable status, queue reconciliation
Retry: idempotency key + stable document ID
Review: app owner + DBA/SRE + product
Validation: load test and failure drill in staging
~~~

All numbers and choices above are **decision-making examples**, not default recommendations for every system. Benchmark realistically before rollout.

## 14. Two Ways to Provide Availability Without "Pretending" a Write Is Durable

When a durable write cannot complete, the application does not necessarily have to use fallback or downgrade levels to keep the UI working.

### 14.1. Return a pending status if the business allows

For instance, checkout may return a result **without confirming completed payment**, along with an operation ID to look up once infrastructure recovers—but only if there is a **reliable source of request state** outside the failing write path.

Do not return HTTP 201 "order durably saved" when guarantees are absent. If the application cannot even persist the operation ID reliably, it must clearly state it cannot accept the request and instruct retrying with the same idempotency key.

### 14.2. Design a queue/workflow ahead of incidents

If an independent, durable upstream queue is operated properly, the application can accept commands into the queue and process Couchbase upon recovery. However:

- Queue acks have **their own contract**, never to be called Couchbase write success.
- Duplicate delivery is possible; consumers must be idempotent.
- The queue itself also needs availability, retention, security, and DR.
- UI status must distinguish **request received** from **order write completed**.

This is an architectural change with real cost, not a one-line setting. When requirements are simpler, explicit failure + idempotent retries may fit better.

## 15. Java SDK: Selecting Levels per Mutation

Couchbase Java SDK 3.x lets you set `DurabilityLevel` directly on options. Example using collection `commerce.sales.orders`:

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

String orderId = "tenant::42::checkout::checkout-abc";

JsonObject order = JsonObject.create()
        .put("tenantId", "42")
        .put("status", "NEW")
        .put("total", 1490000);

// orders: Collection configured to connect to commerce.sales.orders
var result = orders.insert(
        orderId,
        order,
        insertOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

Notes:

- `insert` is **create-only**; an existing ID raises an error rather than silently overwriting.
- `MAJORITY` requests replication acknowledgment; it does not guarantee active persisted.
- If the cluster cannot satisfy the durability level, the request may fail and should not automatically report HTTP 201.
- `orderId` is stable per checkout so retries do not generate different random IDs.

### 15.1. CAS and persistence in a single operation

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;
import com.couchbase.client.core.msg.kv.DurabilityLevel;

var before = orders.get(orderId);

if (!"NEW".equals(before.contentAsObject().getString("status"))) {
    throw new IllegalStateException("Order is no longer in NEW status");
}

var next = before.contentAsObject().put("status", "PAID");

var result = orders.replace(
        orderId,
        next,
        replaceOptions()
                .cas(before.cas())
                .durability(DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE)
);
~~~

This example enforces two independent conditions:

1. **CAS:** the document was not modified by another writer since it was read.
2. **Durability:** the accepted mutation achieves majority and active persistence.

Even when both succeed, the application must still verify external payment outcomes outside Couchbase and enforce idempotency at the gateway; a KV replace does not create a cross-system transaction.

### 15.2. Choosing `PERSIST_TO_MAJORITY`

~~~java
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

orders.upsert(
        "tenant::42::checkpoint::1001",
        JsonObject.create().put("state", "COMMITTED"),
        upsertOptions().durability(DurabilityLevel.PERSIST_TO_MAJORITY)
);
~~~

`upsert` can overwrite an existing ID's body, so it is unsuitable for create-once flows without extra control logic. Strong persistence does not substitute for picking the right operation.

### 15.3. TTL does not eliminate durability trade-offs

~~~java
import java.time.Duration;
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

sessions.upsert(
        "session::abc123",
        sessionBody,
        upsertOptions()
                .expiry(Duration.ofMinutes(30))
                .durability(DurabilityLevel.MAJORITY)
);
~~~

The session still expires after the TTL duration even though the mutation achieved majority. `expiry` manages lifecycle; `durability` manages acknowledgment conditions. Do not use TTL instead of backups, or durability to prevent documents from expiring.

### 15.4. Timeouts are part of the design

The SDK and server have mutation/durability-related timeouts. Choose deadlines based on real workloads; timeouts that are too short cause more ambiguous outcomes, while extremely long timeouts prevent APIs from meeting SLOs. Do not tweak timeouts just to make a success-rate chart look prettier.

## 16. Spring Data Couchbase: Setting Defaults on Entities

Spring Data helps map documents and perform CRUD via repositories. On supported versions:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document(durabilityLevel = DurabilityLevel.MAJORITY)
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String status;
    private Long total;

    // Constructors and accessors omitted.
}
~~~

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

~~~java
OrderDocument saved = orderRepository.save(order);
~~~

**Entity defaults** fit well when most mutations on an entity share the same level. Spring Data carries durability metadata on `@Document`; however, `save` does not expose the effective level at the call site, and bucket minimum may be stronger.

`@Version` uses CAS, **not** durability. `@Scope`/`@Collection` select the keyspace, not the replica count.

### 16.1. Overriding for a single operation with CouchbaseTemplate

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public class CriticalOrderWriter {

    private final CouchbaseTemplate template;

    public CriticalOrderWriter(CouchbaseTemplate template) {
        this.template = template;
    }

    public OrderDocument persistCriticalOrder(OrderDocument order) {
        return template
                .upsertById(OrderDocument.class)
                .withDurability(DurabilityLevel.PERSIST_TO_MAJORITY)
                .one(order);
    }
}
~~~

`withDurability(...)` specifies a distinct level for the template operation instead of the entity default. Yet `upsertById` can still replace an existing document. For unique order creation, consider `insertById`; for updates needing CAS/business transitions, pick the appropriate method.

### 16.2. When entity and operation have different requirements

| Layer | Illustrative value | Note |
|---|---|---|
| Entity `@Document` | `MAJORITY` | Default for Spring Data mapping path |
| Template at PAID endpoint | `PERSIST_TO_MAJORITY` | Override for specific operation |
| Bucket minimum | `MAJORITY` | Server policy remains in effect |
| SDK direct write | May pass no option | Does not read Spring Data annotations automatically |

According to current documentation, if both client and bucket specify a level, the server enforces the stronger one. When policies disagree, verify support and effective behavior for the version/bucket type.

### 16.3. Do not change policy spontaneously during an incident

If a critical endpoint uses `PERSIST_TO_MAJORITY` and hits timeouts, do not immediately switch to `MAJORITY` in an exception handler. Changing the level means **accepting different failure/data-loss semantics**; it requires product/SRE review, not merely a code tweak.

## 17. Reactive: High Throughput Does Not Eliminate Quorum Wait Time

Reactive Spring Data Couchbase and the Couchbase Java SDK enable asynchronous pipelines:

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {
}
~~~

Java SDK reactive mutation example:

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import com.couchbase.client.java.kv.MutationResult;
import reactor.core.publisher.Mono;

Mono<MutationResult> write = orders.reactive().insert(
        orderId,
        order,
        insertOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

Reactive reduces thread blocking while waiting on I/O, yet a durable mutation still must achieve quorum/persistence per its level. **Increasing subscriptions does not make replicas faster**; excessive concurrency can even increase queueing, p99 latency, and timeouts.

### 17.1. Watch out for retryWhen

When a write publisher is re-subscribed, the mutation may run again. If the server committed yet the response was lost, the retry can hit duplicates/CAS conflicts or trigger new side effects.

Rules:

1. Compute `orderId`/idempotency key **before** subscription.
2. Do not generate a new ID inside a retryable callback.
3. Classify duplicates, CAS conflicts, ambiguous timeouts, and connection errors.
4. Cap retry counts, backoff, deadlines, and concurrency.
5. When outcomes are uncertain, **read/reconcile** instead of looping endlessly.

Reactive is a programming style and I/O management choice, not a durability level.

## 18. When Write Outcomes Are Uncertain: Safety Must Include Idempotency

Suppose the client runs `insert(orderId, MAJORITY)`:

~~~mermaid
sequenceDiagram
    participant API as order-service
    participant SDK as Java SDK
    participant A as Active Data node
    participant B as Replica
    API->>SDK: insert(orderId, MAJORITY)
    SDK->>A: Mutation
    A->>B: Replicate / wait for ack
    B-->>A: Majority satisfied
    Note over A,B: Mutation may have completed
    A--xSDK: Response lost due to failure
    SDK-->>API: Timeout / ambiguous result
~~~

From the client's perspective, a timeout can happen **before or after commit**. Uncertain outcomes must be handled as a distinct state, not lumped into "deterministic failure."

### 18.1. Outcome classification table

| Outcome | What can be inferred | How to handle |
|---|---|---|
| Clear success | Operation completed per effective level | Continue workflow |
| Duplicate ID on `insert` | Document with same ID already exists | Read and compare payload/idempotency |
| CAS mismatch | Document was modified | Re-read, check business invariants |
| Durability impossible | Requested level cannot be met under current conditions | Report error/alert, coordinate with operations |
| Durability ambiguous/timeout | Uncertain whether mutation committed | Check by ID, reconciliation |
| Document not found on re-read | Possibly not written, or ongoing issue/unclear state | Do not conclude with certainty that the previous operation never occurred |

Spring Data may translate SDK exceptions into `DataAccessException` types depending on API and version; check exception translation at the right abstraction.

### 18.2. Fixed idempotency key

~~~text
POST /checkout
Idempotency-Key: checkout-abc

orderId = tenant::42::checkout::checkout-abc
All retries of the same checkout use this orderId.
~~~

Do not do the following:

~~~text
Attempt 1 insert order::random-A -> timeout
Attempt 2 insert order::random-B -> success
Two orders may exist for one checkout
~~~

To prevent duplicates:

- Stable ID for the same business command.
- Use `insert` for create-only; if the ID exists, verify it is the same request.
- Store or compare fingerprints so a key cannot be reused with a different payload.
- Bound retries; if unverifiable, route to reconciliation.
- For payment gateways, use **gateway idempotency** and separate workflow state.

### 18.3. Pre-retry verification flow

~~~mermaid
flowchart TD
    A["Receive request with idempotency key"]
    B["Generate stable ID"]
    C["INSERT with required durability"]
    D{"Result?"}
    S["Success -> return order"]
    U["Duplicate -> read and reconcile"]
    X["Ambiguous -> check by ID"]
    H{"Matching record exists?"}
    Y["Return existing result"]
    N["Conditional retry or reconciliation"]
    A --> B --> C --> D
    D -->|"Success"| S
    D -->|"Duplicate"| U
    D -->|"Timeout/ambiguous"| X
    U --> H
    X --> H
    H -->|"Yes"| Y
    H -->|"Unclear"| N
~~~

Do not emit emails/charges or external events assuming "write failed" while the outcome remains ambiguous.

## 19. Durability, Transactions, and Business Consistency Do Not Replace Each Other

If an order must reserve inventory:

~~~text
1. insert order::1001
2. replace inventory::sku-A1
3. insert payment-record::1001
~~~

Three separate commands, even if all use `PERSIST_TO_MAJORITY`, **do not create atomicity across all three**. If step 3 fails, steps 1 and 2 may already have committed.

If multiple Couchbase documents must succeed/roll back together, consider **Couchbase Transactions** per version/SDK and supported conditions.

- Transactions have their **own** durability, timeout, isolation, and retry semantics.
- Transaction callbacks can execute again. Do not call non-idempotent external payments/emails/brokers inside callbacks.
- CAS helps prevent lost updates on a single document, but does not replace multi-document transactions.
- High durability does not make a broken business rule valid.

### 19.1. Impact on availability

A transaction spanning multiple mutations and requiring strong durability can be more sensitive to failover/contention than a single KV mutation. Hence designing **compact aggregates** and limiting unnecessary transactions can help latency/availability, though mandatory invariants must never be split solely to boost throughput.

### 19.2. External system failures

A durable Couchbase mutation does not guarantee a gateway charged exactly once; a Couchbase transaction does not span external systems either. Saga/outbox patterns and idempotency are needed when business flows cross multiple services.

## 20. GSI Freshness and Read Availability Are Separate Issues

An order writes with `PERSIST_TO_MAJORITY` successfully, yet a SQL++ query:

~~~sql
SELECT META(o).id AS id, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "42"
  AND o.status = "PAID";
~~~

may not see the document immediately if GSI has not caught up to the mutation in the Data Service.

| Need | Mechanism |
|---|---|
| Read exact order when ID is known | KV `get(id)` or repository `findById` |
| List tolerates lag | SQL++ `not_bounded` |
| Need index to catch up to mutations before query | `request_plus` |
| Only need to see known mutation tokens | `consistentWith(MutationState)` |

Do not raise durability to fix index lag, nor enable `request_plus` aiming to increase write safety. Waiting on indexes can increase **query latency**, whereas durability affects **mutation latency and ack conditions**.

During incidents, the Query/Index Service and Data Service can also degrade differently. Read and write SLIs should be measured separately.

## 21. Backup/DR and Durability: Two Different Recovery Layers

Replicas and synchronous durability protect cluster-layer failure scenarios. They are **not** independent backups and do not guarantee restoring state prior to accidental deletion.

| Mechanism | Role | Does NOT automatically guarantee |
|---|---|---|
| Data replicas | Partitioned copies for HA | Recovery from accidental deletion |
| Synchronous durability | Mutation acknowledgment condition before success | Zero data loss across all failures |
| Backup/restore | Restore data from restore points | Zero downtime or automatic zero RPO |
| XDCR/DR (when supported) | Cross-cluster/region replication/recovery | Cross-region transactions or historical backups |
| Business reconciliation | Fix business state drift after uncertain outcomes | Replacing server-enforced durability |

For example, an invoice was written with `PERSIST_TO_MAJORITY`, yet a valid out-of-scope deletion ran: the delete mutation can be replicated normally. Only backups/restores or dedicated audit logs can help recover.

### 21.1. Self-managed server and Capella

- **Self-managed:** operations teams own deeper responsibility for nodes, replicas, storage, topology, backups, and DR.
- **Capella:** the service manages many infrastructure components; application teams still must choose levels, timeouts, backup policies where available, networking, RBAC, and RPO/RTO targets.

Do not assume Capella automatically applies the strongest durability to every SDK mutation, or automatically recovers from every accidental deletion.

## 22. Observability: Seeing "Under What Conditions Success Was Returned"

Metrics should be organized by **business**, **application**, **SDK**, and **cluster**.

### 22.1. Application layer

- HTTP API p50/p95/p99, success rate/error rate.
- KV mutation counts by operation type and requested durability.
- Duplicate/CAS conflict/durability impossible/ambiguous errors.
- Retry counts, deadlines exceeded, requests awaiting reconciliation.
- Business duplicates, double charges, orders in stuck states or invalid transitions.
- Correlation IDs and incident timestamps, without logging passwords/PII.

### 22.2. Cluster layer

- Active/replica vBucket health, available replica count.
- Data Service CPU, memory, disk latency/IOPS, network.
- Failover/rebalance, index/query health, and queues/backlogs.
- Durable write timeout rate/latency where telemetry supports it.
- Backup success, restore duration, and DR readiness.
- Status of guarantee-relaxing settings like fallback, if present.

Exact metric names and dashboards depend on server version, Capella tier, and SDK; do not invent a metric name merely because it sounds plausible.

### 22.3. Reconcilable log template

~~~text
timestamp=2026-11-25T03:10:00Z
service=order-api
operation=KV_INSERT
keyspace=commerce.sales.orders
requestId=checkout-abc
documentIdHash=redacted
requestedDurability=MAJORITY
outcome=AMBIGUOUS
attempt=1
elapsedMs=...
sdkException=...
~~~

Log is a sample only. Do not include passwords, payment tokens, or JSON bodies containing PII in logs.

## 23. Benchmarking All Three Dimensions on Representative Workloads

Do not compare durability levels using a single insert command on an idle cluster. Benchmark together:

| Variable held constant | Example |
|---|---|
| Data model | Same keyspace and document sizes |
| Load | Same ops/s, concurrency, insert/replace ratio |
| SDK | Same version, connection reuse, and retry policy |
| Cluster | Same topology, replicas, storage, and network |
| Key distribution | Same hot-key ratio vs. wide distribution |
| Metrics | p95/p99, throughput, timeouts, ambiguous, CPU/disk/network |
| Environment | Healthy and authorized degraded scenarios |

### 23.1. Test run matrix

| Test | What to observe |
|---|---|
| `NONE`, healthy cluster | Baseline throughput/latency and default ack |
| `MAJORITY`, healthy cluster | How much does waiting for replication increase latency? |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | How does active storage affect p99? |
| `PERSIST_TO_MAJORITY` | How do disk/network across multiple copies impact latency? |
| 1 replica, one member lost | How do durable writes handle missing quorum? |
| 2 replicas, one member lost | What are actual majority conditions and availability? |
| Coordinated failover/rebalance | Do ambiguous outcomes and retries spike? |
| Increasing concurrency | Does saturation, tail latency, or queue buildup occur? |
| Network jitter | Do deadlines/idempotency prevent duplicates? |

Do not benchmark with fallback **enabled** in production to experiment; if evaluating this mechanism, use a test cluster and an approved runbook.

### 23.2. Verify business outcomes, not just server metrics

A checkout test should confirm:

- One idempotency key does not spawn two orders.
- Operations return success only when meeting the selected contract.
- On ambiguous timeouts, a pending-reconciliation state exists rather than returning a false conclusion.
- While the cluster has not recovered, levels are not downgraded contrary to policy.
- After failover/restore, verify RPO/RTO for critical data.

## 24. Case Study A — Checkout Cannot Write After Losing a Replica

### Context

The bucket has one replica. The Order API uses `MAJORITY`. Replica B loses connectivity, while active A still accepts KV requests.

**Common mistake:** an operator sees active is healthy and asks developers to drop the level to `NONE` so "the API stops erroring."

Analysis:

1. With one replica, majority requires both active and replica in the illustrative configuration.
2. Dropping the level alters the guarantee delivered to customers.
3. If accepted orders cannot be safely regenerated, reporting weaker success can be worse than returning an error/"unable to accept."
4. Check replication, failure domains, capacity, and recovery plans.
5. If permitted, you may accept requests into an **independent durable queue** with a "processing" status, without calling it an order committed in Couchbase.

**Lesson:** write availability must be measured **together with durability requirements**, not merely TCP reachability to the Data Service.

## 25. Case Study B — p99 Rises After Enabling PERSIST_TO_MAJORITY

### Context

Before the change, the order creation API used `MAJORITY` and met p99 latency. After switching to `PERSIST_TO_MAJORITY`, p99 increased noticeably.

Investigation path:

1. Check whether the change was applied at entity, per-operation, or bucket minimum.
2. Compare equal workloads, data sizes, topology, and concurrency.
3. Monitor disk I/O on active/replicas, replication lag, and network.
4. Check if other queries/transactions increased load.
5. Measure SDK and HTTP deadlines, plus ambiguous outcome counts.
6. If RPO requires this level, optimize storage/network capacity or architecture rather than immediately dropping the level.
7. Only change the level after an explicit decision on data-loss targets.

**Lesson:** requiring persistence on majority may be right for safety, yet requires sufficient capacity to hit SLOs.

## 26. Case Study C — Server Commits, Client Times Out, Duplicate Order Created

### Context

The client creates `order::random-A` with `MAJORITY`, yet the response is lost after the server completes. Seeing a timeout, the API generates `order::random-B` and retries.

Both mutations can succeed, creating **two orders for one checkout**. Good durability cannot fix an idempotency bug.

Redesign:

1. Use one checkout `Idempotency-Key` across all attempts.
2. Derive a stable document ID from tenant + checkout ID.
3. Use `insert` for create-once; on duplicate, read and verify payload.
4. If state is unclear, log for reconciliation.
5. If using a payment gateway, use gateway idempotency and separate workflow states.
6. Track ambiguous outcomes and double charges instead of KV success alone.

**Lesson:** well-protected data combined with buggy retry logic can still cause severe business harm.

## 27. Practice Exercises

### Exercise A — Choosing trade-off direction

A session API lets users re-login if sessions are lost. A payment API must never produce an unreconcilable "paid" state. State differences in RPO, latency, candidate durability levels, and recovery mechanisms.

### Exercise B — Majority

For buckets with 0, 1, and 2 replicas, fill in the copies required for majority per current Couchbase documentation. Explain why a 1-replica bucket losing a Data node can halt durable writes on affected vBuckets.

### Exercise C — Availability

`get(id)` still succeeds, yet `insert(... MAJORITY)` fails after a replica failure. Why is this not a contradiction? Show how to distinguish read availability, write availability, and business availability.

### Exercise D — Fallback

Explain the risks of enabling `durabilityImpossibleFallback`. Under what conditions are approval, auditing, and disabling required? Why can you not claim fallback "stays as safe as MAJORITY"?

### Exercise E — Java code

Write `insert` using `MAJORITY` and `replace` combining CAS + `MAJORITY_AND_PERSIST_TO_ACTIVE`. Which risk does each condition solve?

### Exercise F — Spring Data

An entity `@Document(durabilityLevel = MAJORITY)` and an operation `withDurability(PERSIST_TO_MAJORITY)` coexist. Distinguish default, override, and bucket minimum. Does a direct SDK command automatically read the annotation?

### Exercise G — Reactive retry

A `Mono` is re-subscribed after an ambiguous timeout. Design a stable ID, retry budget, and reconciliation to avoid creating duplicates.

### Exercise H — SQL++ and durability

`findById` sees the order, yet SQL++ `WHERE status="PAID"` does not see it yet after a durable write. Is this a durability bug or index freshness? Pick the appropriate API/scan consistency.

### Exercise I — SLO and RPO

Write an architecture decision covering: tolerated failure scenarios, RPO/RTO, p99 write SLA, replica policy, candidate level, benchmarking method, owner, and rollback.

### Exercise J — Failure drill

Design a drill losing one replica in a test cluster. What must be monitored, how do you verify requests returned success per contract, and how do you handle ambiguous outcomes?

## 28. Implementation Checklist

- [ ] Define tolerated failure types and RPO/RTO for each critical dataset.
- [ ] Distinguish durability, latency, and write availability in SLOs.
- [ ] Choose levels based on actual replication/persistence, not data names.
- [ ] Verify bucket type, server/SDK version, and supported replica count.
- [ ] Do not assume buckets with 3+ replicas have Sync Writes as a valid configuration per current docs.
- [ ] Check bucket minimum durability and per-operation options.
- [ ] Do not enable fallback out of habit; if used, require approval and track guarantee degradation.
- [ ] Create stable IDs/idempotency keys for create-once; never retry with a new ID.
- [ ] Use CAS for concurrency, transactions for multi-document invariants.
- [ ] Do not use durability to replace TTL, SQL++ scan consistency, or backups.
- [ ] Measure write/API p95/p99, timeouts, ambiguous counts, retries, and throughput.
- [ ] Maintain observability on replicas/disk/network and failure-domain placement.
- [ ] For reactive, bound concurrency and retry/resubscribe side effects.
- [ ] Have failover, restore/DR, and reconciliation plans.
- [ ] Drill failure scenarios in authorized environments; never run arbitrary hard failovers in production.
- [ ] Review any level-change decision with the RPO owner and operations team.

## 29. Summary

In Couchbase, **data safety, latency, and write availability** are three goals that must be designed together. `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, and `PERSIST_TO_MAJORITY` require different replica/persistence acknowledgments; stronger conditions can lengthen write latency or prevent a mutation from confirming success when the cluster lacks members.

A good system is not one that **always returns success**, but one that returns success only when **the committed data contract is satisfied**. If quorum is missing, explicitly decide whether to return an error, wait, accept requests into an independent durable system, or permit an approved fallback—never silently drop levels and pretend RPO did not change.

In **Spring Data Couchbase**, entity defaults, `CouchbaseTemplate.withDurability(...)`, SDK mutation options, and bucket minimum all influence effective durability. Combine **CAS, idempotency, timeout classification, reactive backpressure, SQL++ scan consistency, backup/DR, and operational observability**, then verify with realistic workloads and failure scenarios. That is conscious trade-off engineering rather than simply picking the strongest enum.

## Official References

- [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): levels, replica limits, majority conditions, ambiguous handling, and durability-impossible fallback.
- [Couchbase Java SDK — Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): mutation options, Sync Writes, and durability choices.
- [Couchbase Java SDK — Data Modelling, Durability, and Consistency](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html): trading off write performance with acknowledgment levels.
- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `@Document` defaults and `CouchbaseTemplate.withDurability(...)`.

Examples and constraints reflect current reference documentation; before operating in production, cross-check against your **actual Couchbase Server/Capella version, bucket type, Java SDK, and Spring Data version**.
