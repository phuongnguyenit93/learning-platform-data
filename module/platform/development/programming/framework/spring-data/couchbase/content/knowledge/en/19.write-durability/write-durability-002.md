# DurabilityLevel and Supported Acknowledgment Levels in Couchbase

> **Chapter:** Write Durability  
> **Module:** `SPRING_DATA_COUCHBASE` — building the data access layer with Spring Data Couchbase, document mapping, repositories, `CouchbaseTemplate`, and SQL++; coordinating durability with CAS, TTL, transactions, indexes, and reactive APIs to meet performance, consistency, and operational requirements.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain that **`DurabilityLevel`** is a mutation's requirement for **write acknowledgment conditions**, not a read mode or backup guarantee.
2. Correctly distinguish the four common options in the Couchbase Java SDK: **`NONE`**, **`MAJORITY`**, **`MAJORITY_AND_PERSIST_TO_ACTIVE`**, and **`PERSIST_TO_MAJORITY`**.
3. State the difference between **mutation acceptance on active**, **acknowledgment from replicas**, and **persistence to storage**.
4. Calculate majority in a simple active/replica model, while recognizing the limits of this calculation when a cluster is degraded.
5. Apply `DurabilityLevel` in `insert`, `upsert`, `replace`, and supported mutation APIs without confusing it with `@Version`/CAS.
6. Properly handle **durability impossible/not available** errors, timeouts, and **durability ambiguous** outcomes using idempotency/reconciliation.
7. Decide the required level based on **RPO, latency SLOs, business value, bucket type, and topology**, instead of choosing the "strongest" option for every operation.
8. Identify what needs to be verified across Spring Data Couchbase, the Java SDK, and Couchbase Server/Capella before going to production.

## 2. What Question Does DurabilityLevel Answer?

Suppose a user clicks **Pay** and the application writes a document:

~~~text
Bucket: commerce
Scope: sales
Collection: orders
ID: tenant::42::order::1001

JSON:
{
  "tenantId": "42",
  "status": "PAID",
  "total": 1490000
}
~~~

As soon as the SDK receives a success result from the Data Service, we want to know: **how many data copies have acknowledged this mutation, and where has it been persisted?**

`DurabilityLevel` expresses the **acknowledgment level** that a write operation requests. Couchbase uses the **synchronous durability** mechanism (*Sync Writes*, where supported) to coordinate the mutation so that the conditions of the chosen level are satisfied before completing the operation with success.

Crucially, "the server wrote successfully" can carry different meanings depending on whether the client **did not** or **did** request synchronous durability. You must not infer the durability of a write merely from receiving HTTP 200 from an application API.

### Three separate milestones

~~~mermaid
flowchart LR
    App["Spring Data / Java SDK"]
    Active["Active vBucket on Data node A"]
    Replica["Replica vBucket on Data node B"]
    DiskA[("Storage node A")]
    DiskB[("Storage node B")]
    App -->|"KV mutation"| Active
    Active -->|"Replicate"| Replica
    Active -->|"Persist"| DiskA
    Replica -->|"Persist"| DiskB
    Active -.->|"Success when requested level is met"| App
~~~

- **Active accepted / acknowledged:** the Data node holding the active vBucket has accepted/processed the mutation per the protocol.
- **Replicated / acknowledged:** the relevant replicas have received and acknowledged the mutation up to the required milestone.
- **Persisted:** data is durably written according to the environment's storage engine/bucket mechanism.

These tasks can progress concurrently, rather than a rigid chain of "write RAM → replica → disk." The durability level specifies **which conditions must be met**; it does not provide a wall-clock guarantee or an independent backup.

## 3. Active vBucket Is Not a Cluster-Wide "Master Node"

Couchbase distributes documents based on document ID into **vBuckets**. Each vBucket has one **active** and may have **replicas**, distributed across other Data nodes according to topology.

~~~text
Illustrative example (not the actual vBucket hash):

              Node A        Node B        Node C
vBucket V7    active        replica       replica
vBucket V9    replica       active        replica
vBucket V21   replica       replica       active
~~~

Therefore, "writing to active" means writing to the **active of the vBucket containing that specific ID**, not that every write operation in the cluster goes through a single primary server.

The Couchbase SDK routes KV operations using the cluster/vBucket map. Spring Data developers **do not** determine the target node manually from a tenant name or ID prefix.

### Relevance to durability

A request for `MAJORITY` or `PERSIST_TO_MAJORITY` is evaluated against the data copies participating in the durable write for the **relevant vBucket**. Participating nodes and ability to satisfy the condition can differ during node failover, replica unavailability, or cluster rebalance.

Thus, having more Data nodes cluster-wide does not mean an individual document automatically has more copies. What matters is the **replica configuration and the state of the copies for that vBucket**.

## 4. Four DurabilityLevel Values to Know

In the modern Java SDK, the common choices are:

| Value | Core condition | What is **not** automatically guaranteed |
|---|---|---|
| **`NONE`** | Requests no additional synchronous durability conditions from the levels below | Do not infer that a majority of replicas acknowledged or a majority persisted |
| **`MAJORITY`** | Mutation receives acknowledgment from a **majority** of relevant data copies | Does not separately require active/majority persistence at this level |
| **`MAJORITY_AND_PERSIST_TO_ACTIVE`** | Majority reached **and** active persists the mutation | Does not require every replica to persist |
| **`PERSIST_TO_MAJORITY`** | Mutation reaches persistence on a **majority** of relevant copies | Does not mean every copy, every region, or an independent backup is updated |

**Note:** The table describes minimum commitments. The system may replicate or persist **more** than the requested level requires. Do not interpret "not required" as "does not happen."

### 4.1. `NONE`

`NONE` does not request additional synchronous durability conditions. That **does not mean** the database disables replication or never writes to disk. It only states that the operation does not require waiting for stronger synchronous milestones before returning success, subject to any other active bucket/server policies.

Cases to consider: regenerable caches, temporary data, or operations that can tolerate loss near the time of an incident per an agreed RPO.

Do not choose `NONE` just because you want a faster API if losing a mutation causes major damage and is hard to reconcile.

### 4.2. `MAJORITY`

The mutation must receive acknowledgment from a majority of the relevant data copies. This level aims for the presence of the mutation on enough copies per the protocol, but **does not** mandate persisting to storage on active or replicas at this level.

If a Data node fails before enough copies acknowledge, the operation may fail to meet the requested level. Do not treat active receiving the request as a durable success.

### 4.3. `MAJORITY_AND_PERSIST_TO_ACTIVE`

The mutation must satisfy two conditions:

1. **Majority** acknowledgment reached.
2. **Persisted on active** per server semantics.

This differs from `MAJORITY` because it includes a specific persistence requirement at active. However, do not conclude that replicas have all persisted.

### 4.4. `PERSIST_TO_MAJORITY`

The mutation must achieve **persistence on a majority** of data copies per supported mechanisms. This adds a storage persistence constraint across multiple copies compared to merely waiting for replica acknowledgments.

In environments with slow disk I/O, this level can noticeably increase write latency. Even so, it does not guarantee every node, every failure domain, every geographic region, or every backup has the data.

### 4.5. Avoid overly simplistic rankings

It is fair to say levels with persistence conditions are **generally more expensive** than levels requiring only majority acknowledgment, but you should not assume every level always produces the same latency ordering across all workloads, or that `PERSIST_TO_MAJORITY` means "persisted on every node."

Read the **specific conditions** rather than merely memorizing the enum list in a strong/weak order.

## 5. How Is "Majority" Calculated?

To learn the quorum concept, assume a vBucket has `N` participating data copies:

~~~text
majority(N) = floor(N / 2) + 1
~~~

Examples when all expected members are available:

| Illustrative configuration | Total copies N | Majority threshold |
|---|---:|---:|
| 1 active + 1 replica | 2 | 2 |
| 1 active + 2 replicas | 3 | 2 |
| 1 active + 3 replicas | 4 | 3 |

For example, `1 active + 2 replicas` has a majority of **2 copies**. All three copies do not need to respond if the requested level only requires the corresponding majority.

However, this is an **explanatory mathematical model**, not a way for developers to calculate on their own whether the server completed a durable write. In practice, you must account for Couchbase version, replica configuration, membership, vBucket state, and failure/recovery protocols.

### 5.1. One replica is not enough to "comfortably lose a node" in all cases

With `1 active + 1 replica`, majority per the table is **2**. If the replica becomes unreachable, a durable write requiring majority may be unable to meet the desired level while the failure remains unresolved.

Merely because the application can still connect to active does not mean a request with `MAJORITY` must always be acked.

### 5.2. Two replicas do not mean all failures are safe

With N=3, majority=2 is the mathematical threshold, but actual protection depends on:

- Which node failed and whether active remains available.
- Which replicas have received/persisted the mutation.
- How copies are distributed across failure domains.
- Failover and membership state after the incident.
- Timeouts or uncommitted durable writes.

Do not turn "2/3 majority" into a promise that "all writes are safe against any kind of two-node failure."

## 6. Selection Table by Acknowledgment Condition

To avoid confusing **replication acknowledgment** with **persistence**, we can summarize as follows:

| DurabilityLevel | Majority acknowledgment | Persistence on active | Majority persistence |
|---|---|---|---|
| `NONE` | Not required by level | Not required by level | Not required by level |
| `MAJORITY` | Required | Not required by level | Not required by level |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Required | Required | Not required by level |
| `PERSIST_TO_MAJORITY` | Per majority persistence requirement | Do not separate into assumptions outside specific semantics | Required |

The table presents **logical** differences; it is not a guide for directly monitoring individual replicas by counting acks yourself. When the SDK returns a successful `MutationResult`, the application should trust the API contract of the **effective** level; if it receives a timeout or error, it must not unilaterally transition state to success.

### Level selection examples

- Updating a temporary cache that has another data source to rebuild from: no extra synchronous durability may be needed.
- Creating an order that must survive a Data node failure: review replicas, `MAJORITY`, and defined failure scenarios.
- Critical mutations requiring persistence on active: consider `MAJORITY_AND_PERSIST_TO_ACTIVE`.
- Cases requiring storage persistence across a majority of copies: evaluate `PERSIST_TO_MAJORITY` alongside its latency cost.

You cannot determine the right level solely from a name like "order" or "payment." **RPO, SLOs, and recovery processes** are the deciding inputs.

## 7. The Durable Write Protocol from the Application's Perspective

With synchronous durability, Couchbase has a mechanism to coordinate mutations to relevant copies and complete when conditions are met. Internal details may include prepare, replication, persistence, and commit/abort phases depending on server version.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant SDK as Couchbase Java SDK
    participant A as Active vBucket
    participant B as Replica vBucket
    App->>SDK: INSERT + DurabilityLevel.MAJORITY
    SDK->>A: Mutation and durability request
    A->>B: Coordinate mutation per durable write protocol
    B-->>A: Progress acknowledgment
    Note over A,B: Completes only when majority condition is met
    A-->>SDK: Success or error per semantics
    SDK-->>App: MutationResult or exception
~~~

At levels requiring persistence, the corresponding persistence condition must be satisfied **before the SDK receives a success result**. Do not interpret the diagram as a mandatory packet ordering for every version or every topology.

### 7.1. What happens when a level cannot be reached?

For example, a replica is offline, disks lack serving capacity, or the cluster is changing topology. The operation may encounter **durability impossible/not available** errors, timeouts, or ambiguous outcomes depending on the situation.

Key point: when the client requests a level, it should not expect the server to silently report success at a weaker level just because an incident occurred. In practice, verify the effective level on the bucket and the SDK error type.

### 7.2. Why not have application code manually "wait for replicas"?

Adding `Thread.sleep(200)` after a mutation does not prove replicas received it or data persisted. Use an official durability level to state **the required condition**; when unmet, receive an explicit error or an ambiguous state to handle, rather than waiting for an arbitrary duration.

## 8. Java SDK: Package, Enum, and Write Operations

In Couchbase Java SDK 3.x, `DurabilityLevel` is imported from the package:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
~~~

Enum value names:

~~~java
DurabilityLevel.NONE
DurabilityLevel.MAJORITY
DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE
DurabilityLevel.PERSIST_TO_MAJORITY
~~~

This is an **enum option**, not a Java annotation used to automatically protect every entity. Each operation or an appropriate configuration policy must specify the applied durability level.

### 8.1. Preparing a Collection

~~~java
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

// Assumes Cluster is already configured with credentials, TLS, and environment timeouts.
Bucket bucket = cluster.bucket("commerce");
Collection orders = bucket.scope("sales").collection("orders");
~~~

This snippet assumes a connected `Cluster` variable `cluster` and an existing keyspace. Do not create a new `Cluster.connect` per HTTP request; reuse the SDK/Spring lifecycle.

### 8.2. `insert` with `MAJORITY`

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;

String orderId = "tenant::42::order::1001";

JsonObject body = JsonObject.create()
        .put("tenantId", "42")
        .put("status", "NEW")
        .put("total", 1490000);

MutationResult inserted = orders.insert(
        orderId,
        body,
        insertOptions().durability(DurabilityLevel.MAJORITY)
);

System.out.println("CAS = " + inserted.cas());
~~~

`insert` is advantageous for creation workflows: if the ID already exists, the operation will not arbitrarily overwrite the document. Combining a stable ID with `MAJORITY` controls duplicates while requesting the write acknowledgment level. **Two mechanisms solve two different problems.**

### 8.3. `replace` with CAS and `MAJORITY_AND_PERSIST_TO_ACTIVE`

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.kv.GetResult;

GetResult old = orders.get(orderId);
var updated = old.contentAsObject()
        .put("status", "PAID");

var result = orders.replace(
        orderId,
        updated,
        replaceOptions()
                .cas(old.cas())
                .durability(DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE)
);

System.out.println(result.cas());
~~~

- **CAS** requires that the document still matches the version that was read.
- **Durability** requires that the accepted mutation achieve majority and active persistence.
- **Business validation** must still verify the state transition before writing.

If `replace` fails due to a CAS mismatch, that is an update conflict—**not** proof that the cluster failed to meet the durability level.

### 8.4. `upsert` with `PERSIST_TO_MAJORITY`

~~~java
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.json.JsonObject;

var settings = JsonObject.create()
        .put("tenantId", "42")
        .put("type", "CHECKPOINT")
        .put("state", "COMPLETED");

checkpoints.upsert(
        "checkpoint::task-1001",
        settings,
        upsertOptions().durability(DurabilityLevel.PERSIST_TO_MAJORITY)
);
~~~

This example assumes `checkpoints` is a configured collection. `upsert` creates a new document or replaces the body of an existing ID; if used for business logic that must prevent overwrites, CAS/versioning or a more suitable command is required. High durability **does not automatically turn upsert into insert-only**.

### 8.5. `NONE`: no extra synchronous durability requested

~~~java
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;
import com.couchbase.client.core.msg.kv.DurabilityLevel;

cache.upsert(
        "cache::product::A1",
        cachedBody,
        upsertOptions().durability(DurabilityLevel.NONE)
);
~~~

This example illustrates the `NONE` value, not encouragement to overuse it to lower system requirements. If the bucket has a minimum durability level, verify the **effective semantics**; passing `NONE` must not be understood as bypassing the server's minimum policy.

### 8.6. Other mutation APIs

APIs such as `remove`, `mutateIn`, or asynchronous/reactive variants may support durability options depending on the SDK version. Do not assume by default that one method/overload always has the same options: check documentation for your **SDK 3.x minor version**, operation type, and server compatibility.

## 9. DurabilityLevel and Bucket Minimum Durability Policy

Alongside per-operation levels, some Couchbase Server/Capella versions allow setting a **minimum durability level** on a bucket. In that case, the effective choice may be constrained by the minimum policy.

~~~text
Example policy design:

Bucket commerce:
  minimum durability = MAJORITY (assumed)
Order service:
  insert order   -> requests MAJORITY
Cache service:
  upsert cache   -> sends NONE
~~~

If two workloads have different requirements yet share a bucket, check whether minimum durability causes the cache workload to receive a stronger level or causes misconfigured operations. How non-compliant levels are handled must be verified against the actual server/SDK.

Do not guess that every request will be "automatically upgraded" or "immediately rejected" across all versions. The right approach is: **app code and bucket policy must be checked together**, rather than reading only one side.

### 9.1. Responsibilities between application and operations

| Decision | Usually led by whom? | What to cross-check |
|---|---|---|
| Which mutations are critical? | Application/product team | RPO and cost of data loss |
| Per-operation durability level | Application team | SDK API, bucket policy, latency |
| Bucket minimum durability | DBA/SRE/platform + application | Shared workloads, support matrix |
| Replica count/placement | DBA/SRE | Ability to complete majority during node loss |
| Timeouts/alerting | Joint | Endpoint SLOs, failure scenarios |

A per-operation decision may be insufficient if the bucket lacks replicas or the environment does not support persistence modes.

## 10. Support Constraints You Must Verify

`DurabilityLevel` is an enum in the SDK, but **it does not mean every deployment can execute every level**.

Conditions to verify:

1. **Couchbase Server version:** is synchronous durability present in the version in use?
2. **Java SDK version:** do the current method and overload accept durability options?
3. **Bucket type:** Couchbase buckets with persistence, Ephemeral buckets, or other bucket types have different capabilities.
4. **Storage engine:** requested persistence levels must be compatible with the storage type.
5. **Replica configuration:** are there enough members per majority semantics and target fault tolerance?
6. **Cluster state:** offline replicas, rebalance, disk pressure, and network splits affect completion capability.
7. **Framework layer:** does Spring Data/`CouchbaseTemplate` pass the durability option or only use default/configured policy?
8. **Managed deployment:** Capella has specific constraints/options depending on cluster type, cloud, tier, and version.

### 10.1. Buckets without conventional persistence

Do not apply a level requiring persistence onto a bucket/engine **that does not support that persistence milestone**. An unsupported level should be treated as a design/configuration error rather than retried indefinitely.

Do not claim every non-persistent bucket rejects all synchronous durability: each level has different conditions. Verify the support matrix on the real environment.

### 10.2. Missing or unready replicas

If majority cannot be reached, mutations requesting the corresponding level may time out or fail as impossible to satisfy. Do not silently switch to `NONE` in the middle of an incident without accepting the change in data-loss risk.

### 10.3. Environment upgrades or migrations

When migrating from self-managed Couchbase Server to Capella or upgrading the server, re-test critical write operations with **the exact effective levels**, timeouts, replica status, and readbacks.

Merely changing a connection string does not prove minimum bucket durability, replica count, and storage capabilities match the old environment.

## 11. Cost: Stronger Durability Changes the Write Path

Synchronous durability can cause a mutation to wait for more conditions before responding. Therefore, assess the impact on:

- **Write latency p50/p95/p99**, especially when replicas/disks/networks are slow.
- **Throughput** under high concurrent mutations.
- **Write availability** when a critical member is unavailable.
- **Timeout and retry rates** when the application has a deadline shorter than the time the server can complete in.
- **Disk/network load** for levels with persistence on active or majority.
- **Endpoint tail latency** if a single HTTP request performs multiple sequential mutations.

~~~mermaid
flowchart LR
    W["KV mutation request"]
    D["Applied DurabilityLevel"]
    N["Replica / network health"]
    P["Persistence / disk I/O"]
    L["Latency + timeout"]
    R["RPO / fault tolerance"]
    W --> D
    D --> N --> L
    D --> P --> L
    D --> R
~~~

This is a **dependency relationship**, not a quantitative chart. You cannot conclude how many times slower a specific level will always be without measuring real workloads.

### 11.1. How to benchmark sensibly

Keep variables comparable:

| Variable | Examples to hold constant |
|---|---|
| Keyspace | Same bucket/scope/collection, same policies |
| Documents | Average size and size distribution |
| Workload | Ratio of insert/upsert/replace/remove, hot keys |
| Topology | Nodes, replicas, failure domains |
| Concurrency | Requests/s and in-flight requests |
| Network | Application in the same region and configuration |
| SDK | Version, connection reuse, retry policy |
| SLO | p95/p99 latency, timeout rate, throughput |

Measure `NONE`, `MAJORITY`, and persistence levels with the same benchmark and then **combine results with data-loss requirements**, rather than picking whichever level has the lowest latency.

### 11.2. When p99 spikes suddenly

Before changing levels:

1. Check for node failure/rebalance or replica backlog.
2. Measure disk I/O, saturation, CPU/memory, and network.
3. Identify whether the latency spike hits persistence mutations or all operations.
4. Check whether timeouts/deadlines are too short.
5. Check application concurrency/retry storms.
6. If a level change is needed, evaluate the new RPO/availability together with the business.

## 12. Deterministic Errors and Ambiguous Outcomes

One of the most serious causes of business duplicates is the assumption:

> "The client timed out, so the mutation definitely was not written."

This is false in distributed systems. The server may complete the durable write while the response is lost due to the network or the client deadline.

~~~mermaid
sequenceDiagram
    participant App as order-api
    participant SDK as Java SDK
    participant A as Active Data node
    participant R as Replica
    App->>SDK: insert(orderId, body, MAJORITY)
    SDK->>A: KV Mutation
    A->>R: Replicate/confirm
    R-->>A: Condition satisfied
    Note over A,R: Durable write may have completed
    A--xSDK: Response lost due to network failure
    SDK-->>App: Timeout / ambiguous outcome
~~~

### 12.1. Distinct outcome categories

| Outcome | What can be inferred | Application action |
|---|---|---|
| `MutationResult` success | Operation completed per contract and effective level | Record, continue workflow |
| Duplicate ID on `insert` | A document with the same ID exists | Reconcile payload/idempotency; do not blindly swap IDs |
| CAS mismatch on `replace` | Document version changed | Re-read and check business rules |
| Durability impossible/unavailable | Level cannot be satisfied in current state | Log, analyze bucket/replicas, coordinate with operations |
| Timeout / durability ambiguous | Uncertain whether the request committed | Check by ID, reconcile, conditional retry |
| SQL++ query does not see document yet | Possibly index lag, wrong query/filter | Check KV and scan consistency; do not immediately blame durability |

Specific SDK exception names may include categories like `DurabilityAmbiguousException`, `DurabilityImpossibleException`, or unsupported-level errors, depending on version. **Do not write a single catch-all exception handler that retries indefinitely.**

### 12.2. A dangerous non-idempotent retry

~~~text
POST /checkout (requestId=checkout-abc)

Attempt 1:
  insert("order::random-001") -> server completes,
  response lost -> client timeout

Attempt 2:
  insert("order::random-002") -> success

Result may be two orders for the same checkout.
~~~

Setting `PERSIST_TO_MAJORITY` **does not** prevent duplicates in the example above. A stable ID/idempotency is required.

## 13. Idempotency When Writing with DurabilityLevel

A basic design:

~~~text
idempotencyKey = tenantId + "::" + checkoutId
orderId = "order::" + idempotencyKey

Every retry of the same checkout uses that orderId.
~~~

~~~mermaid
flowchart TD
    A["Receive request + Idempotency-Key"]
    B["Compute stable document ID"]
    C["INSERT with appropriate DurabilityLevel"]
    D{"Outcome"}
    E["Success → return result"]
    F["Duplicate → read/reconcile"]
    G["Ambiguous → check state"]
    H{"Document matches request?"}
    I["Return existing result"]
    J["Controlled retry or wait for reconciliation"]
    A --> B --> C --> D
    D -->|"Success"| E
    D -->|"Duplicate"| F
    D -->|"Ambiguous"| G
    F --> H
    G --> H
    H -->|"Yes"| I
    H -->|"No/unclear"| J
~~~

A stable ID is an important condition, though not enough for every system. Also needed:

- Compare **request fingerprint**: the same key must correspond to the same business data.
- Do not generate a new ID when retrying the same checkout.
- Do not treat the existence of a document as proof that external payment has completed.
- Store `PENDING/CONFIRMED/FAILED` or an equivalent workflow state for reconciliation if needed.
- Cap retries and maintain a dead-letter/reconciliation path for requests with undetermined outcomes.

### 13.1. When retrying `replace` with CAS

You cannot simply fetch the new CAS and overwrite with content computed from the old version. You must **re-read and evaluate business rules from the new state**. If the state is already `PAID`, you may return an idempotent success after reconciliation; if the state is invalid, you must reject.

### 13.2. Should a durability failure auto-downgrade the level?

Not by default. Downgrading from `PERSIST_TO_MAJORITY` to `NONE` is a decision that changes RPO/data protection guarantees. Only do this when business policy and operational procedures allow it, with clear metrics/logging.

## 14. Synchronous Durability and CAS: Two Independent Guarantees

`CAS` verifies whether the document is still at the exact version the application read. Durability level verifies whether the **accepted** mutation meets replication/persistence conditions.

| Scenario | CAS | Durability |
|---|---|---|
| Two requests concurrently modify an order | Detects stale reads | Does not decide who is allowed to edit |
| Active node fails right after write | Does not protect data by itself | Level and replicas/persistence affect survival |
| Re-inserting the same ID after timeout | `insert`/stable ID, reconciliation | Durability alone does not solve duplicates |
| Field query does not see document yet | CAS does not force fresh GSI immediately | Durability also does not force fresh GSI immediately |

A payment system may need **both CAS and durability** because it must protect both business state and data state after node failures.

## 15. Synchronous Durability and Multi-Document Transactions

A single KV mutation on one document has its own atomic boundary. If the business must update **orders** and **inventory** as one unit, consider **Couchbase Transactions**.

~~~text
Order creation workflow:
  - insert order::1001
  - replace inventory::sku-A1
  - insert payment-record::1001
~~~

Three separate mutations, even if all use `PERSIST_TO_MAJORITY`, **do not form a multi-document transaction**. If the second mutation fails after the first succeeds, partial state can still exist.

### 15.1. Transactions have their own durability configuration

Transaction APIs in the Couchbase SDK have their own way of configuring/handling durability and retries depending on version. Do not simply add an operation-level option outside a transaction and assume the entire transaction shares that contract.

Verify:

1. Which transaction manager/API is used in Spring Data or the Java SDK?
2. What is the effective durability level of the transaction?
3. Do the server/bucket support it?
4. How many times can the callback retry, and how are side effects handled?
5. Which API statuses are timeouts/conflicts mapped to?

### 15.2. Do not call external systems inside a transaction callback

Couchbase transactions do not automatically include email, Kafka, or payment gateways. The callback can be retried by the SDK. Use idempotency/saga/outbox patterns for external side effects per system requirements.

**Durability does not replace multi-document atomicity, and transactions do not create backups/DR automatically.**

## 16. Durability and SQL++/GSI Freshness

Example:

~~~text
T0: insert order::1001 with PERSIST_TO_MAJORITY → success
T1: SQL++ WHERE status = "PAID" → order not present yet
T2: Index Service updates GSI
T3: Subsequent SQL++ sees the order
~~~

This can happen due to **asynchronous GSI updates**, not durability failure. KV reads by ID via the Data Service do not depend on the Index Service to locate the document.

### Three query scan consistency options

| Query level | When appropriate | Any relation to durability? |
|---|---|---|
| `not_bounded` | Lists tolerating delayed updates | Does not change durable write conditions |
| `request_plus` | Index needs to catch up to mutations prior to request | Waits for index, does **not** increase durability |
| `consistentWith(MutationState)` | Need to see specific known mutations | Waits for index token, does **not** replace sync-write level |

So do not use `request_plus` to compensate for weak writes, or turn on strong durability just to "fix" a query that hasn't seen a newly written document yet.

## 17. Durability and TTL: Durable Data Can Still Expire

`TTL/expiry` is a **lifecycle policy**. A session written with `MAJORITY` and a 30-minute TTL will still expire per its TTL. A strong level does not turn a session into permanent data.

~~~java
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;
import java.time.Duration;

sessions.upsert(
        "session::abc123",
        sessionBody,
        upsertOptions()
                .expiry(Duration.ofMinutes(30))
                .durability(DurabilityLevel.MAJORITY)
);
~~~

Different concerns:

- `expiry`: how long the document lives.
- `durability`: at what level the write is acknowledged.
- `preserveExpiry`/`touch` (when API-supported): modifies or preserves expiration.
- `CAS`: avoids overwriting from a stale version.
- Backup/restore: independent data recovery for incidents beyond replica scope.

Do not use durability levels instead of backups, and do not use a JSON `expiresAt` field instead of Couchbase expiry metadata.

## 18. Spring Data Couchbase: Does the Repository Set DurabilityLevel Automatically?

Spring Data provides entity/repository abstractions:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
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
OrderDocument stored = orderRepository.save(order);
~~~

Understand that:

1. `@Id` serves as document identification.
2. `@Version` is typically mapped by Spring Data Couchbase to **CAS/optimistic locking**, **not durability level**.
3. `repository.save` does not imply "the level used was `PERSIST_TO_MAJORITY`" just because it returned an entity.
4. Bucket minimum durability configuration, Spring Data/SDK versions, and current options determine the **effective level**.
5. If a specific level is needed for an operation, verify which Spring Data/`CouchbaseTemplate` or Java SDK method supports passing a durability option.

### 18.1. Using the Java SDK for write paths needing specific options

A pragmatic architecture:

~~~text
OrderRepository / CouchbaseTemplate:
  - Entity CRUD and lookup by ID
  - Derived queries / SQL++

Java SDK Collection (when needed):
  - insert order with DurabilityLevel.MAJORITY
  - replace order with CAS + MAJORITY_AND_PERSIST_TO_ACTIVE
  - write checkpoint with PERSIST_TO_MAJORITY
~~~

Not every project must use the SDK directly; corresponding Spring Data APIs/configurations may exist depending on the version. What matters is **never assuming an unverified annotation or property**.

### 18.2. Be careful when mixing entity mapping and SDK JSON

If the repository stores entity-typed fields or special mapping conventions, directly calling `upsert` on a `JsonObject` is not strictly equivalent to `repository.save`. Test:

- Document keyspace/id.
- `_class` field or framework-managed discriminator, if present.
- Field conversion, naming, date/time, and schemaVersion.
- CAS and expiry.
- Repository-generated SQL++ queries.

The goal is to leverage durability options while preserving a consistent **data contract**.

## 19. Reactive SDK and DurabilityLevel

Reactive programming helps manage concurrent I/O with `Mono`/`Flux`, yet the server still must enforce the same durability conditions.

Illustrative example with the reactive Java SDK:

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.kv.MutationResult;
import reactor.core.publisher.Mono;

Mono<MutationResult> write =
        orders.reactive().insert(
                orderId,
                body,
                insertOptions().durability(DurabilityLevel.MAJORITY)
        );
~~~

The command executes only when the publisher is subscribed to per Reactor mechanics. The snippet assumes `orders`, `orderId`, and `body` were created earlier and the API matches the SDK version.

### 19.1. Resubscription means a new mutation can happen

If a subscriber times out and the pipeline has `retryWhen(...)`, the side-effecting publisher may be re-subscribed. If the prior mutation committed but the response was lost, the retry must not assume "no order exists."

Strategy:

- Use a stable ID and `insert` for create-once semantics.
- Classify duplicate, CAS, and ambiguous errors.
- Limit retries/backoff with a clear deadline.
- Reconcile document and business state when needed.
- Bound concurrency to avoid too many pending durable writes.

**Reactive does not make durability stronger, nor does it cause writes to finish before conditions are met.**

## 20. DurabilityLevel and Timeout Layers

A durable write operation can be affected by multiple deadline sources:

- **SDK/operation-side timeout**.
- **Maximum time allowed by the server to satisfy the durable write** per protocol/configuration.
- **HTTP/API deadline** at the service layer.
- **Network, proxy timeouts, and retry mechanisms**.
- **Transaction timeout** if the mutation belongs to a transaction.

Do not arbitrarily set an HTTP deadline shorter and think the server canceled the mutation as soon as the caller stopped waiting. The client may lose visibility into the final state.

### Example latency budget

~~~text
API POST /checkout: SLO p99 < 800 ms (illustrative example)
  validate request:      ~20 ms
  business checks:       ~60 ms
  durable KV mutation:   must measure real p99
  serialize response:    ~10 ms
  network + headroom:    remainder
~~~

This is only an allocation model, not Couchbase figures. Observe real requests and avoid setting identical durability timeouts for every endpoint without accounting for sequential mutations.

### When a timeout error occurs

1. Record operation, level, requestId, and latency.
2. Distinguish deterministic errors from ambiguous ones.
3. Do not create a new record before verifying the idempotency key.
4. If the cluster lacks replicas or disk is overloaded, escalate to operations with evidence.
5. Track reconciliation after the system recovers.

## 21. Observability and Alerting at Application and Cluster Layers

### 21.1. Application-side metrics

- Mutation counts by `DurabilityLevel` and keyspace.
- Write p50/p95/p99, timeout/ambiguous outcome rates.
- CAS mismatches, duplicate IDs, and retry counts.
- Remaining deadline budget when caller finishes.
- Number of checkouts/orders with unverified outcomes after timeout.
- Business metrics: duplicate orders, invalid states, double charges.

### 21.2. Cluster-side metrics

- Data Service health, active/replica vBucket availability.
- Replica replication health and under-replicated/missing redundancy states.
- Disk write latency/IOPS, CPU, memory, and network.
- Failover, recovery, rebalance, node replacement.
- Durability-related errors/timeouts where telemetry exists.
- Backup/restore and DR readiness.

Actual metric names, APIs, and telemetry sources depend on Couchbase Server/Capella version. Do not infer that a single "cluster healthy" metric alone proves every request achieved its requested durability level.

### 21.3. Structured log template

~~~text
timestamp=2026-11-25T03:10:00Z
service=order-api
operation=KV_INSERT
keyspace=commerce.sales.orders
requestId=checkout-abc
documentIdHash=redacted
requestedDurability=MAJORITY
result=AMBIGUOUS
attempt=1
elapsedMs=...
sdkException=...
~~~

Do not log passwords, session tokens, payment credentials, or sensitive document bodies. If server correlation is needed, use valid context/tracing per the SDK and your organization's logging standards.

## 22. Triage: Which Errors to Fix in Code, Which to Escalate to Operations

| Symptom | Application-side check | When DBA/SRE is needed |
|---|---|---|
| `insert` duplicate | ID/idempotency, payload mismatch | When spikes in duplicates cannot be explained by business traffic |
| CAS conflict | Concurrent writers, business transitions | If hot-key contention triggers retry storms |
| Durability impossible | Level, bucket type, replica constraints | Verify topology/replicas and serving capability |
| Durability ambiguous | Timeout budget, network, reconciliation | Node/network issues or high pending writes |
| Write p99 spikes when persist enabled | Workload, concurrency, client timeout | Disk/network saturation or replica backlog |
| KV write succeeds, SQL++ doesn't see it | GSI/index lag and scan consistency | If index backlog or node failure |
| Data past TTL | Expiry metadata, did updates reset TTL? | Abnormal bucket/collection policy |
| Data missing after restore | Restore point, RPO | Backup/DR runbook and incident scope |

**Do not resolve this by increasing timeouts indefinitely**, nor by lowering durability without reviewing RPO. Scale resources only after identifying the bottleneck in Data/replicas/storage/network.

## 23. Testing DurabilityLevel

Tests must run in an environment **authorized for fault injection**—never perform a production hard failover just to complete an exercise.

| Test | Setup | Expected behavior |
|---|---|---|
| `NONE` | Write to valid bucket | Operation follows default semantics; do not assert majority persistence |
| `MAJORITY` | Healthy replicas/topology | Can complete when majority is met; measure latency |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Persistence supported | Verify success per level or categorized error |
| `PERSIST_TO_MAJORITY` | Supported bucket/engine and sufficient copies | Success/timeout per policy; measure disk I/O |
| Bucket does not support level | Incompatible test config | Fail clearly, no silent downgrade |
| Replica temporarily unavailable | Run on planned test cluster | Appropriate error/delay; no false success |
| CAS + durability | Two writers read the same stale CAS | Conflict detected, newer data not overwritten |
| Ambiguous timeout | Simulate dropped response after commit | One idempotency key does not create two orders |
| SQL++ after durable write | Default query and `request_plus` | Distinguish index freshness from persistence |
| Reactive retry | Resubscribe mutation pipeline | No duplicate thanks to stable ID |
| Backup/restore | Restore into isolated environment | Measure RPO/RTO; do not treat replicas as backups |

### 23.1. Do not use sleep to prove durability

A test like "insert → sleep(500 ms) → SQL++ query → row exists" **does not prove** persistence across a majority of nodes. It can even pass/fail due to asynchronous GSI updates.

Durability is verified primarily through **operation contracts/results**, environment support, and controlled failure testing.

## 24. Real-World Scenario 1 — Creating an Order When a Replica Is Lost

**Context:** a bucket has one active and one replica for the order's vBucket. The API creates orders with `MAJORITY`. The replica becomes unreachable.

Questions to ask:

1. Can the majority condition be met when only active is responding?
2. If the SDK receives a durability error, may the application return HTTP 201?
3. Should you immediately switch to `NONE` to preserve throughput?
4. When the cluster recovers, how are ambiguous requests handled?

**Analysis:** When the requested condition cannot be satisfied, returning success violates the contract. The app must log the error, reconcile IDs, and protect idempotency. Operations must restore replicas/capacity. Lowering the level is **a business requirement change**, not a default retry tactic.

## 25. Real-World Scenario 2 — Durable Write Succeeds, Yet List View Misses It

**Context:** an order is written with `PERSIST_TO_MAJORITY` successfully. A list page filtering `status="PAID"` via SQL++ does not see the new document, whereas KV `get(id)` finds it.

This can be **index lag**: GSI updates asynchronously relative to the Data Service. Diagnose by:

1. Checking document ID/keyspace and body via KV.
2. Checking SQL++ predicates, permissions, and GSI.
3. Testing queries with `request_plus` or `consistentWith(MutationState)` when supported.
4. Measuring Query/Index Service latency; do not alter `DurabilityLevel` just to "refresh the query."

**Conclusion:** durability and SQL++ freshness are two different axes.

## 26. Real-World Scenario 3 — Payment Charged Twice

**Context:** the payment API sends a `PERSIST_TO_MAJORITY` mutation, receives a timeout, then calls the payment gateway again and inserts a new order under a different ID.

The **double charge** risk is not solved by strong durability:

- The first mutation may have completed while its response was lost.
- The retry with a different ID created a second document.
- The external payment API is not inside a Couchbase transaction.

Redesign:

1. Use a fixed idempotency key in both the order service and the payment gateway as supported by the gateway.
2. Separate order/payment workflow states for verification.
3. Use a stable ID, `insert`, and duplicate reconciliation.
4. When the outcome is ambiguous, route the workflow to reconciliation.
5. Do not emit additional payment side effects until deterministic retry rules are in place.

## 27. Practice Exercises

### Exercise A — Reading the acknowledgment level table

A `MAJORITY` mutation succeeded. Can you conclude that active persisted? If a `MAJORITY_AND_PERSIST_TO_ACTIVE` mutation succeeded, can you conclude that all replicas persisted? Explain.

### Exercise B — Calculating quorum

A vBucket has 1 active and 2 replicas. What is the majority in the simple model? When one replica becomes unavailable, can majority still be satisfied mathematically? Why must you still check actual cluster state?

### Exercise C — Java SDK code

Write `orders.insert(...)` with `DurabilityLevel.MAJORITY` and `orders.replace(...)` with both CAS + `MAJORITY_AND_PERSIST_TO_ACTIVE`. Explain the two different things the two parameters protect.

### Exercise D — Choosing levels by data type

Analyze choices for product price caches, login sessions, confirmed orders, business ledgers, and audit events. For each, state RPO, regenerability, latency SLO, and backup/retention; do not choose solely from document type names.

### Exercise E — Retry mistake

A service hits a timeout, changes the ID, and calls `upsert` a second time. Why can this create two records? Propose an idempotency key and reconciliation process.

### Exercise F — Spring Data repository

Calling `orderRepository.save(order)` returns an entity. Is there sufficient basis to conclude `PERSIST_TO_MAJORITY` was applied? List what to check in Spring Data version, SDK, and bucket policy.

### Exercise G — Incompatible environment

The application requests `PERSIST_TO_MAJORITY` on a bucket that does not support the corresponding persistence. State the expected result and proper handling, instead of infinite retries or auto-downgrading levels.

### Exercise H — Reactive retry

Why can `retryWhen` re-execute a side-effecting mutation? How do you distinguish duplicates, CAS conflicts, and ambiguous timeouts in a checkout workflow?

### Exercise I — Durability vs. query consistency

An order writes durably with success, yet default SQL++ does not see it. Propose KV-by-ID, `request_plus`, or MutationState paths per UI need without changing the durability level.

### Exercise J — Failure drill

Design a test on a staging cluster that isolates a replica and measures write p99, timeouts, and ambiguous outcomes with `MAJORITY`. Specify safety preconditions, rollback, and metrics to observe.

## 28. Implementation Checklist

- [ ] Distinguish `NONE`, `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, and `PERSIST_TO_MAJORITY` by actual conditions.
- [ ] Identify which business flows need high durability based on RPO and cost of data loss.
- [ ] Verify SDK/Server/bucket type/storage engine support the desired level.
- [ ] Cross-check bucket minimum durability level against per-mutation options.
- [ ] Confirm replica count, placement, failure domains, and fault-tolerance capability.
- [ ] Use `insert` + stable ID for create-once flows; do not use unconditional upsert to mask duplicates.
- [ ] Use CAS/`@Version` for concurrent updates; do not treat durability as lost-update prevention.
- [ ] Use transactions when multi-document atomicity is needed; do not call external side effects inside transaction callbacks.
- [ ] For ambiguous timeouts, implement idempotency and reconciliation; do not assume the write failed.
- [ ] For reactive flows, control subscribe/retry, concurrency, and deadlines.
- [ ] Measure p50/p95/p99, throughput, durability errors, and replica/storage health.
- [ ] Do not use `Thread.sleep` or SQL++ queries to "prove" a mutation persisted.
- [ ] Distinguish durability from TTL, scan consistency, and backup/restore.
- [ ] Do not auto-downgrade durability during replica failures without RPO change approval.
- [ ] Maintain failover/recovery testing procedures in authorized environments in coordination with DBA/SRE.

## 29. Summary

`DurabilityLevel` expresses the **acknowledgment condition requested by a Couchbase mutation**. `NONE` requires no extra synchronous durability; `MAJORITY` requires majority acknowledgment; `MAJORITY_AND_PERSIST_TO_ACTIVE` adds active persistence; and `PERSIST_TO_MAJORITY` requires persistence across a majority. Availability and effective behavior depend on Couchbase Server/Capella, bucket type, storage engine, replica topology, SDK, and bucket policy.

In **Spring Data Couchbase**, distinguish `@Version`/CAS from durability, check the actual configuration of repositories/`CouchbaseTemplate`, and use Java SDK options when supported per-operation levels are needed. Even a strongly durable write can still encounter ambiguous timeouts; therefore **stable IDs, idempotency, reconciliation, error-aware retries, and observability** are essential.

**Choosing the right DurabilityLevel means knowing where you are waiting for acknowledgment, what latency price you are willing to pay, and which failures you want to protect data against** — not just adding an enum to a write operation and assuming all consistency, transaction, and recovery concerns are solved.
