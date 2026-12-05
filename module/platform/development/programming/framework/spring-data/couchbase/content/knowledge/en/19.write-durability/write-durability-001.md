# Write Acknowledgment on Primary Node, Replication, and Persistence in Couchbase

> **Chapter:** Write Durability  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase data access layer via document mapping, repositories, `CouchbaseTemplate`, and SQL++; applying knowledge of buckets/scopes/collections, CAS, TTL, transactions, indexes, and reactive APIs to choose the right durability guarantees for data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between **the node holding the active vBucket accepting a mutation**, **replicas receiving the mutation**, and **data being persisted**.
2. Understand why **a successful write call** does not necessarily prove that the mutation is on disk or on enough replicas, if the corresponding durability level was not requested.
3. Distinguish between **synchronous durability** levels: `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, and `PERSIST_TO_MAJORITY`.
4. Analyze write costs and success conditions with multiple active/replica vBuckets, during node failures, or during cluster rebalance.
5. Read Java SDK code using `InsertOptions`, `ReplaceOptions`, and `DurabilityLevel`; recognize the limitations of the Spring Data repository abstraction.
6. Handle timeouts, durability errors, and **ambiguous write outcomes** properly using stable IDs, CAS, and idempotency.
7. Build a business requirements matrix, fault tests, and observability metrics for **RPO, write latency, and availability**.

## 2. Three Distinct Milestones of a Write Operation

Suppose an application creates an order:

~~~text
Collection: commerce.sales.orders
Document ID: tenant::42::order::1001

Body:
{
  "tenantId": "42",
  "status": "NEW",
  "total": 1490000
}
~~~

When calling `collection.insert(id, body)`, Couchbase needs to route the mutation to the Data Service holding the **active vBucket** corresponding to the document ID. From the active vBucket, the change may be **replicated to replicas** and **persisted to storage** depending on the bucket type, cluster state, and durability level.

Three non-identical events:

- **Accepted on active:** active processes/accepts a mutation according to the operation's semantics.
- **Replicated:** the relevant data copies on other Data nodes have received the mutation up to the required point.
- **Persisted:** the mutation reaches the durable write milestone on storage according to the storage engine mechanism and deployment version.

~~~mermaid
flowchart LR
    C["Spring Data / Couchbase Java SDK"]
    A["Active vBucket<br/>Data node A"]
    R["Replica vBucket<br/>Data node B"]
    DA[("Storage node A")]
    DB[("Storage node B")]
    C -->|"KV Mutation"| A
    A -->|"Replication"| R
    A -->|"Persistence"| DA
    R -->|"Persistence"| DB
    A -.->|"Ack to client per durability level"| C
~~~

The diagram illustrates only one replica. **The internal execution order is not a rigid sequence** like "write to RAM first, then write to replica, then write to disk." Those activities can progress concurrently; what you need to learn is **which conditions must be met before the client is notified of success**.

### 2.1. "Primary node" means active vBucket, not a fixed master

Couchbase distributes a bucket across multiple **vBuckets**. Each vBucket has one **active** instance on a Data node and may have **replicas** on other Data nodes. A single node holds active instances for one set of vBuckets and holds replicas for another set.

Therefore, the phrase "write on the primary node" in this lesson refers to **the Data node holding the active vBucket that contains the document**; there is no single cluster-wide node that receives all write operations like a shared primary server.

Illustrative example:

| Document ID | Illustrative vBucket | Active | Replica |
|---|---|---|---|
| `order::1001` | V7 | Node A | Node B |
| `order::1002` | V19 | Node B | Node C |
| `order::1003` | V28 | Node C | Node A |

The values V7/V19/V28 are for explanation only and are **not** actual hash results. The official Couchbase SDK uses the cluster/vBucket map to select the active owner; the application does not compute document placement itself or route connections to a supposed "master" node.

## 3. When Is a Write Considered Successful?

**The success outcome depends on the acknowledgment condition requested by the application.** You should not read a success response and infer that every durability goal has been achieved.

| Scenario | What can be inferred after a success response | What should not be assumed |
|---|---|---|
| KV mutation without extra synchronous durability requested | The mutation was processed/acked per default operation semantics | All replicas have received it or all copies have persisted |
| Mutation requesting `MAJORITY` completes successfully | Acknowledgment condition met by a majority of relevant data copies | Every copy has been persisted to disk |
| Mutation requesting `MAJORITY_AND_PERSIST_TO_ACTIVE` completes successfully | Majority reached and persistence on active per this level's semantics | Every replica has persisted |
| Mutation requesting `PERSIST_TO_MAJORITY` completes successfully | Persistence condition met on a majority of relevant copies | Independent backup exists or immune to accidental deletion |

It is necessary to distinguish between **the server accepted it** and **the client received the response**. A response can be lost over the network right after the server finishes processing; the client may see a timeout even though the mutation completed.

### 3.1. Default ack is not a persistence acknowledgment across all copies

For operations that do not request synchronous durability, the active node returning success may happen **before** replicas/persistence reach the milestones desired by the business. This may suit caches or regenerable data, but requires careful consideration for finance, payments, or hard-to-recover order states.

Not requesting extra durability **does not mean Couchbase does not replicate or does not persist**. It only means the application **does not make those synchronous durability conditions a requirement to return success**.

### 3.2. Durability is different from read consistency

An order written with `PERSIST_TO_MAJORITY` may still not appear immediately in a SQL++ query relying on GSI in `not_bounded` mode. Secondary indexes are updated asynchronously. Conversely, a `request_plus` query can wait for the index to catch up, but it **does not make a previous mutation more durable**.

Therefore, ask two separate questions:

1. **Is the write durable enough as required?** → durability.
2. **Can field-based queries see that write yet?** → SQL++ scan consistency.

## 4. How Do Replication and Persistence Differ?

**Replication** ensures one or more other Data nodes have a copy of the mutation according to the bucket's replica design. **Persistence** relates to durably storing data on a node's storage device via the storage engine mechanism.

| Aspect | Replication | Persistence |
|---|---|---|
| Direct purpose | Have data copies on other nodes when a Data node fails | Limit loss of changes if a process/node restarts or memory state is lost, within guarantee bounds |
| Dependencies | Replica count, placement, inter-Data-node communication | Bucket type, storage engine, disk/I/O, and related configuration |
| Failure domain | Ideally spread across multiple independent nodes/infrastructure | Persisted copy still bears the risk of the device/zone containing it |
| When missing | Failover may lack eligible copies | Restart/recovery may lack the latest changes on storage |
| Does not replace | Backup/DR, transactions, correctness | Data replicas, backup/DR, query freshness |

A replica having received a mutation in memory **does not necessarily** prove it has persisted the mutation. Similarly, active having persisted does not mean the mutation already has a copy on another Data node.

### 4.1. Why separate the two concepts?

Consider two failure types:

**Scenario A — Active Data node is completely lost:** if an eligible replica remains operational, the cluster has a basis to promote a replica. How many mutations survive depends on the replica's state and which durability requirements completed.

**Scenario B — Database process on active restarts:** persistence can help the node recover data from storage. However, the persisted copy on this node itself **does not replace** the ability to keep serving from another node while it is unavailable.

No single mechanism guarantees every aspect of availability and durability. Configuration must match **the failure types the organization wants to tolerate**.

### 4.2. Bucket type and storage engine

Couchbase has different bucket/engine types and persistence capabilities depending on the version. For a bucket with persistence, durability levels requiring persist have a different meaning than for a bucket without the same disk-persistence capability.

Do not apply `PERSIST_TO_MAJORITY` to an environment where the bucket type or configuration does not support that level. When choosing a durability level, verify **Couchbase Server/Capella, bucket type, storage engine, replica count, and SDK version**.

## 5. Synchronous Durability: Client Requests Stronger Conditions

Couchbase supports **synchronous durability** for eligible mutations: the client sends the request along with a durability level; the server only confirms success at that level when the relevant conditions are satisfied.

Here, "synchronous" does not mean the entire system halts to process every write one by one. It means **the returned result of the current operation depends on the mutation reaching the requested durability milestone**.

### 5.1. Four options to distinguish

| Request from application | Majority of data copies acknowledge mutation? | Active must persist? | Majority of data copies must persist? |
|---|---|---|---|
| No extra synchronous durability requested | No condition placed at this level | No condition placed at this level | No condition placed at this level |
| `MAJORITY` | Yes | Not required by this level | Not required by this level |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Yes | Yes | Not required by this level |
| `PERSIST_TO_MAJORITY` | Yes per this level's semantics | Majority persistence condition | Yes |

The table shows **the minimum threshold of the requested level**, not a claim that non-required replicas will not be replicated or persisted. Exact conditions depend on server/bucket/version support.

### 5.2. Interpreting each level

**`MAJORITY`**

The server requires the mutation to receive acknowledgment from **a majority of the vBucket's data copies participating in durability** per Couchbase's mechanism. The primary goal is to confirm the mutation has been accepted on enough copies, without adding a requirement to persist on active or replicas.

**`MAJORITY_AND_PERSIST_TO_ACTIVE`**

In addition to the majority condition, the mutation must be persisted on **active**. This is useful when you need both majority replication and persistence on the owner handling the write. It does not require every replica to have persisted.

**`PERSIST_TO_MAJORITY`**

The mutation must meet the persistence requirement on a **majority** of the relevant copies. It can increase protection against failure scenarios that require data to already reside on storage across multiple copies, at the trade-off of potentially higher write latency due to disk I/O and replication.

### 5.3. There is no "strongest level is always best" for all data

Higher durability usually comes with higher coordination/storage constraints. Write-heavy workloads can experience impacts on p95/p99 latency, timeouts, and throughput.

Choose according to business needs:

- Caches regenerable from another source: lower extra durability can be reasonable.
- Confirmed orders, business ledgers, or hard-to-recover state: consider stronger durability.
- Sessions: depends on tolerance for re-login, cost, and recoverability.
- Audit/retention: durability must be evaluated **together with** backup/restore and compliance requirements; a mutation level alone does not solve everything.

## 6. How Many Copies Is a Majority?

The **majority** concept is a number of copies greater than half of the copies involved in the durability/vBucket configuration. Simple conceptual model:

~~~text
majority = floor(N / 2) + 1

N = number of data copies participating in the majority calculation
    according to vBucket topology/replicas and server semantics
~~~

Illustrative examples when all expected members are available:

| Active + replicas | Illustrative N | Minimum majority |
|---|---:|---:|
| 1 active, no replicas | 1 | 1 |
| 1 active + 1 replica | 2 | 2 |
| 1 active + 2 replicas | 3 | 2 |
| 1 active + 3 replicas | 4 | 3 |

**This is only a model to understand quorum**, not an algorithm replacing cluster configuration/SDK behavior. Determining eligible members and durable write state depends on the server and actual topology status.

### 6.1. "One replica" does not always allow fault tolerance during durable writes

Suppose active A and replica B: `MAJORITY` requires both in the N=2 example. If B loses connectivity, active may still serve certain other operations, but **cannot automatically complete mutations at the requested majority level**.

At the same time, failover/cluster membership has its own management process; it does not automatically "reduce quorum" just because a request is timing out. Operations teams must restore redundancy and capacity.

### 6.2. Two replicas do not mean guaranteed survival of two node losses

With N=3, the arithmetic majority is 2. However, which node is lost, whether active remains, how far replicas have replicated/persisted, failure domains, and failover state all matter.

Do not turn the majority table into a slogan like "with two replicas, every write survives two node failures." Fault-tolerance requirements must be **defined by scenarios and tested**.

## 7. Timeline of a Durable Write

A mutation requesting synchronous durability can be understood logically in stages:

1. The SDK routes the mutation to the active vBucket.
2. Active checks operation preconditions (ID already exists, CAS, permissions, availability state).
3. The system coordinates the mutation through the durable write mechanism, replicas, and persistence according to the level.
4. When required conditions are satisfied, the mutation is completed/committed per server semantics.
5. The SDK receives success or an error/timeout.

~~~mermaid
sequenceDiagram
    participant App as Spring Data / Java SDK
    participant A as Active vBucket (A)
    participant B as Replica vBucket (B)
    participant DiskA as Storage A
    App->>A: INSERT id + durability=MAJORITY
    A->>B: Propagate durable mutation state
    B-->>A: Acknowledge per durability protocol
    Note over A,B: Majority reached per configuration
    opt If level requires persistence
        A->>DiskA: Persist via storage mechanism
    end
    Note over A,B: All conditions of requested level completed
    A-->>App: Success after durable write completes
~~~

The diagram is an **educational model**, not an exact depiction of every internal message order: prepare, replicate, persist, commit/abort, and response steps may have specific rules in Couchbase Server. In practice, when a level requires persistence, that condition must be met **before returning success**—do not interpret the `opt` block as disk writes happening after success.

### 7.1. Mutations awaiting durability

A durable write can temporarily be in a prepared/pending acknowledgment state and may fail to complete if replicas are unavailable, on timeout, or during topology changes. The SDK/server provides corresponding error reporting mechanisms.

The application **must not check "the document is already visible" to conclude that a previous durable write committed with sufficient durability** when the outcome remains ambiguous. It must handle the situation according to API semantics, ID, and business state, and log for investigation if verification is not possible.

## 8. Java SDK: Specifying Durability on a Mutation

Java SDK 3.x example for collection `commerce.sales.orders`:

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

// orders is a Collection connected to commerce.sales.orders.
String id = "tenant::42::order::1001";

JsonObject body = JsonObject.create()
        .put("tenantId", "42")
        .put("status", "NEW")
        .put("total", 1490000);

orders.insert(
        id,
        body,
        insertOptions()
                .durability(DurabilityLevel.MAJORITY)
);
~~~

Here:

- `insert` creates the document only if the ID does not already exist; suitable for avoiding overwriting an existing record.
- `DurabilityLevel.MAJORITY` requests the corresponding synchronous level.
- If the system cannot satisfy the condition, the operation may fail or yield an ambiguous outcome, rather than silently downgrading behind the application's back.

### 8.1. Durable write and CAS together

When transitioning an order from `NEW` to `PAID`, the application needs to **prevent lost updates** and **set a durability level**:

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;
import com.couchbase.client.core.msg.kv.DurabilityLevel;

var old = orders.get(id);
var next = old.contentAsObject()
        .put("status", "PAID");

var saved = orders.replace(
        id,
        next,
        replaceOptions()
                .cas(old.cas())
                .durability(DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE)
);

System.out.println("CAS after write: " + saved.cas());
~~~

In the example:

- **CAS**: protects the update based on the version read. If the document is modified between `get` and `replace`, the operation can report a CAS mismatch.
- **Durability**: constrains confirmation that the mutation was accepted.
- **Business validation**: you must still validate the `NEW → PAID` state transition, preventing a stale request from canceling a paid order merely because it used a valid CAS.

None of the three parts replaces the other two on its own.

### 8.2. TTL and durability do not replace each other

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

`expiry` defines the document's lifetime; `durability` defines the mutation acknowledgment condition. A session written durably at the majority level **will still expire** when the TTL ends. Do not enable durability to "keep documents from being deleted," and do not use TTL as a substitute for backup.

## 9. From Spring Data Couchbase Down to the Java SDK

Spring Data Couchbase helps map entities and perform operations via `CouchbaseRepository` / `CouchbaseTemplate`. It does not create an immutable write-durability guarantee for every project automatically, because behavior still depends on **framework version, SDK, bucket configuration, and mutation options**.

### 9.1. Document mapping

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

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

    // Constructor, getters/setters omitted.
}
~~~

### 9.2. Repository

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

~~~java
OrderDocument result = orderRepository.save(order);
~~~

Calling `save` is convenient, but you must distinguish:

- `@Version` typically uses CAS to prevent overwrites in optimistic locking.
- `save` returning success confirms the operation under the currently active configuration; **do not infer** that it is `PERSIST_TO_MAJORITY`.
- If the organization enforces a **bucket minimum durability level** on a supported version, effective behavior may be constrained by server policy.
- If you want to enforce different levels per use case, choose a Spring Data/SDK API that supports explicit durability configuration for your **actual version**.

### 9.3. When low-level mutation options are needed

A service can use Spring Data for standard mapping/queries and use the **Couchbase Java SDK Collection** for critical write operations requiring specific options. Keep keyspace, JSON mapping, CAS, and testing consistent, avoiding mixing two persistence paths with incompatible serialization.

Business example:

~~~text
order-service:
  read by ID             → Spring Data repository
  list paid orders       → Spring Data SQL++ query
  create critical order  → Java SDK insert + durability option
  update order status    → Java SDK replace + CAS + durability option
~~~

Using the SDK directly is an architectural choice, **not a mandatory rule**: Spring Data APIs may support corresponding configuration depending on the version. Do not invent an unverified annotation/method name and claim it works across all versions.

## 10. Per-Operation Durability and Bucket Minimum Policy

In supported versions/deployment modes, a bucket can have a **minimum durability level** configured. This means an operation cannot arbitrarily choose a level lower than the applied bucket policy.

| Where configuration lives | Who usually decides | What to check |
|---|---|---|
| **Bucket minimum durability** | DBA/SRE/platform aligned with business | Does it fit all collections/workloads sharing the bucket? |
| **Mutation options** | Application team | Which level does each use case need? Does the SDK pass it properly? |
| **Replica count/placement** | DBA/SRE | Is the level feasible during node loss? |
| **Timeout/deadline** | Application and operations | Is it sufficient for target latency without hanging indefinitely? |

A bucket holding temporary caches and payment ledgers has very different requirements. If minimum durability is too strict for all mutations, cache latency/availability may also suffer. Conversely, relying solely on application configuration while ignoring bucket policy makes governance difficult when multiple services share data.

**Good contract:** align on durability levels by data category, actual configuration, replica capability, and monitoring criteria before deployment.

## 11. Relationship Between Durability, Replica Count, and Cluster State

Suppose a bucket has **1 replica** and three Data nodes A, B, C. A given vBucket has active on A and replica on B; C may hold actives/replicas of other vBuckets.

When A and B are healthy:

- `MAJORITY` for the example vBucket may require acknowledgment from both A and B.
- `MAJORITY_AND_PERSIST_TO_ACTIVE` additionally requires active persistence.
- `PERSIST_TO_MAJORITY` requires persistence across a majority.

When B loses connectivity, the application may be unable to complete mutations requiring high levels; do not strip durability levels in the middle of an incident just to make the endpoint return 200.

### 11.1. Plan for node loss

Questions to review with DBA/SRE:

1. After a Data node failure, which eligible copies remain for each vBucket?
2. Is automatic failover configured and active in this scenario?
3. Does the cluster still have enough Data/Query/Index Services and N-1 capacity to serve?
4. How will pending/ambiguous mutations be investigated?
5. When will rebalance/recovery restore the desired redundancy level?
6. Are backups and DR plans independent of in-cluster replicas?

A cluster that has successfully failed over may still be in a **degraded redundancy** state, making a subsequent failure more dangerous. Do not declare "HA is fully restored" merely because the API is returning responses again.

### 11.2. Failure domains matter more than node counts

A replica on another node sharing the same power supply/rack can fail together with active. Failure-domain awareness / server groups configuration, where supported, is significant.

Developers need to know availability and durability targets; operations teams are responsible for actual placement, backups, and drills.

## 12. Errors, Timeouts, and Ambiguous Write Outcomes

The area most likely to cause data/business loss is **misunderstanding timeouts**.

~~~mermaid
sequenceDiagram
    participant App as Client API
    participant SDK as Couchbase Java SDK
    participant Data as Active Data node
    participant Rep as Replica Data node
    App->>SDK: INSERT with durability=MAJORITY
    SDK->>Data: Send mutation
    Data->>Rep: Replicate/wait for ack
    Rep-->>Data: Condition satisfied
    Note over Data: Mutation may have completed
    Data--xSDK: Response lost over network
    SDK-->>App: Timeout / ambiguous outcome
~~~

From the client's perspective, an operation may:

1. **Never reach active**: no mutation occurred.
2. **Complete, but the response is lost**: data may already be on the server at the requested level.
3. **Be interrupted while waiting for durability**: the outcome must be evaluated per exception/status and server semantics.
4. **Fail deterministically** due to precondition violations such as duplicate document ID or CAS mismatch.

Therefore, a timeout is not proof that "no document exists." On the other hand, a durability error should not be silently converted into success if the application lacks sufficient confirmation.

### 12.1. Distinguishing deterministic failures from ambiguous errors

| Outcome type | Example | Handling approach |
|---|---|---|
| Clear success | SDK returns `MutationResult` for the operation | Continue workflow at the requested level |
| Rejected due to duplicate ID | `insert` encounters an already existing document | Read/reconcile request; handle duplicate |
| CAS mismatch | `replace` uses a stale version | Re-read and check business rules |
| Durability impossible | Replica/topology/level incompatible | Alert and coordinate with operations; do not auto-downgrade level |
| Timeout/ambiguous outcome | Response or commit status unclear | Verify via ID/idempotency and reconciliation |
| Not found on read after timeout | ID does not exist yet or state cannot be verified | Do not assume with certainty in all scenarios that the previous mutation never happened |

Specific SDK exception names may include durability failure/ambiguous categories, but **safe retryability must be based on error and operation semantics**, not merely on whether an exception is a Timeout subclass.

### 12.2. A dangerous example

~~~text
POST /orders, request-id = checkout-abc

Attempt 1: insert order::random-A → server may have completed
           client receives timeout
Attempt 2: insert order::random-B → success
Result: potentially two orders for a single checkout
~~~

Fix this with a stable business identifier:

~~~text
Order ID = tenant::42::checkout::checkout-abc
Retries still use this exact same ID.
~~~

If the first attempt already created the document, the next `insert` may report a duplicate; the application re-reads, reconciles the payload/state, and returns the existing result instead of creating another record.

## 13. Idempotency Workflow for Critical Writes

One way to implement an order creation flow:

~~~mermaid
flowchart TD
    A["Receive request + idempotency key"]
    B["Generate stable document ID"]
    C["INSERT + appropriate durability"]
    D{"Result?"}
    S["Success → record order"]
    E["Document exists → read/reconcile"]
    X["Ambiguous timeout → check state"]
    V{"Matching record for request?"}
    Y["Return existing result, no duplicate"]
    N["Controlled retry or flag for reconciliation"]
    A --> B --> C --> D
    D -->|"Success"| S
    D -->|"Duplicate"| E
    D -->|"Ambiguous"| X
    E --> V
    X --> V
    V -->|"Yes"| Y
    V -->|"Unclear"| N
~~~

The design also needs:

- **Payload fingerprint** or verification condition so the same idempotency key cannot be reused for a different request payload.
- **Retry limits and deadlines**; avoid causing a retry storm while the cluster is failing over.
- **Workflow state** for payments/orders, avoiding concluding "paid" solely because an `order` document exists.
- **Monitoring of unverified requests** for reconciliation and alerting.

For payment systems external to Couchbase, idempotency must also be added at the payment gateway; database durability **does not automatically guarantee** that an HTTP charge is executed only once.

## 14. CAS, Transactions, and Durability Are Three Independent Axes

A workflow may require all three:

| Mechanism | What does it protect? | What does it NOT protect automatically? |
|---|---|---|
| **CAS / `@Version`** | Detects updates based on a stale document version | Persisting mutations across node failures; multi-document atomicity |
| **Couchbase Transactions** | A group of multi-document mutations with transaction semantics | External payment/email systems; backups |
| **Synchronous durability** | Mutation replication/persistence acknowledgment level | Lost updates due to missing CAS; business invariants; query index freshness |

For example, creating an order and decrementing inventory requires multi-document atomicity. If both mutations must have a specific durability level, you must use the transaction API/configuration appropriate for the SDK/server version, **without assuming that adding a durability option to a standalone mutation makes an entire transaction equally durable**.

### 14.1. Transactions should not contain external side effects

Transaction callbacks in the SDK can be re-executed on retry. Do not invoke non-idempotent payments, email sends, or event publishing directly inside the callback.

If coordination between the database and a message broker is required, consider a transactional outbox/saga with idempotent consumers and reconciliation mechanisms; this is a **multi-system distributed problem**, beyond the scope of a single Couchbase durable write.

## 15. SQL++ Freshness vs. Write Durability: Never Equate Them

After a mutation has achieved `MAJORITY` or `PERSIST_TO_MAJORITY`, the Query Service may still query via a GSI that has not caught up yet.

~~~text
T0: KV insert order::1001, durability satisfied
T1: SQL++ WHERE status="PAID", scan consistency=not_bounded
T2: Index Service has not updated the new order's entry yet
T3: Index Service catches up with the mutation
~~~

At T1, the query may not see the order yet. This is not necessarily a durability problem.

When the ID is known, prefer KV:

~~~java
var order = orders.get("tenant::42::order::1001");
~~~

When querying by fields is necessary, choose the appropriate scan consistency:

| Query option | Meaning |
|---|---|
| `not_bounded` | Does not require the index to catch up to a recent mutation milestone |
| `request_plus` | Waits for GSI to catch up to mutations prior to the query timestamp per server semantics |
| `consistentWith(MutationState)` | Waits for one or more known mutations from SDK results |

**Do not use `request_plus` to "replace" durability.** A query seeing the data does not prove that the strongest replication/persistence conditions were satisfied.

## 16. TTL Is Not Write Durability

TTL/expiry is about **when a document expires**. Durability is about **which level confirmed the mutation**. A session with a 30-minute TTL can still be written at the `MAJORITY` level, yet it will expire per the TTL policy.

An invoice requiring long-term retention probably should not have a short TTL, yet simply omitting TTL does not create backups, replicas, or strong durability.

Evaluate together:

- Mutation TTL.
- Bucket or collection MaxTTL/retention policy by version.
- Mutation durability level.
- Backup/restore and regulatory requirements.
- Impact of updates on expiry (preserving vs. resetting TTL).

Do not treat `expiresAt` in JSON as proof that the server applied expiry metadata, or use CAS as proof of persistence.

## 17. Reactive Writes: Outcomes Can Still Be Ambiguous

`ReactiveCouchbaseRepository`, reactive templates, or the reactive SDK execute I/O via `Mono`/`Flux`, but **do not change Data Service, replica, and persistence principles**.

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {
}
~~~

~~~java
Mono<OrderDocument> loaded =
        reactiveOrderRepository.findById("tenant::42::order::1001");
~~~

Pay special attention to `retryWhen`:

- A repeated subscription can **re-execute the side effect** of a mutation publisher.
- If the first mutation succeeded but the response was lost, a retry can create conflicts or duplicate business writes.
- Backpressure does not prove durability; high concurrency can leave the server waiting on many durable writes simultaneously.
- Limit timeouts, backoff, and retry counts; classify CAS conflict/duplicate/ambiguous errors separately.

For a critical order creation flow, design **ID/idempotency first**, then decide whether to use synchronous or reactive APIs.

## 18. Performance Cost of Durability

Higher durability levels can increase the number of conditions the server must wait for, so **latency distribution** and **throughput** may change depending on workload.

Contributing factors:

1. **Replica count and placement:** number of nodes involved and the network between them.
2. **Disk I/O:** especially when persistence is required on active or majority.
3. **Node health:** unavailable replicas, rebalance, or failover.
4. **Document size and write rate:** larger payloads and high concurrent mutations.
5. **Collection/bucket type and storage engine:** capabilities, write path, and supported durability levels.
6. **Transaction load:** multiple documents/round trips can increase contention.
7. **SDK timeout and retry behavior:** deadlines that are too short cause more ambiguous errors; too long can leave requests hanging relative to SLOs.

### 18.1. Do not decide based on a "single-call" benchmark

Measuring only a single insert command in an idle environment does not reflect production conditions. Measure:

| Metric | Why it matters |
|---|---|
| KV write p50/p95/p99 | Reveals tail latency caused by replication/persistence |
| Throughput ops/s | Checks load-handling capacity against requirements |
| Durability timeout/error rate | Detects levels exceeding current capability |
| Ambiguous outcome count | Assesses reconciliation workload |
| Replica/active health | Determines whether required copy counts can be satisfied |
| Disk I/O and network | Detects bottlenecks during persistence/replication |
| API business latency | Observes impact on checkout, login, order confirmation |

Results should be measured under **the same workload, document size, and topology** when comparing durability levels.

### 18.2. Do not lower durability to fix an incident without evaluating RPO

If `PERSIST_TO_MAJORITY` causes p99 to spike, you cannot jump to the conclusion that "switching back to default is the right fix." First check disk/network/replica health, traffic bursts, timeouts, and resources.

Only lower the level after business and operations owners agree to **the corresponding change in data-loss risk**.

## 19. Classifying Application Errors vs. Infrastructure Errors

| Symptom | Diagnostic question | Initial handling |
|---|---|---|
| `insert` reports ID already exists | Did the client retry with the same idempotency key? | Read/reconcile document; do not blindly change the ID |
| `replace` reports CAS mismatch | Did another writer modify the document? | Check business state before retrying |
| Durability impossible/unavailable | Do replicas/bucket/topology support the level? | Check configuration and coordinate with DBA/SRE |
| Durability timeout/ambiguous | Did the server complete the mutation or not? | Log request ID, verify document and workflow |
| Write p99 spikes after node failure | Did replica/active owners change? | Inspect failover, redundancy, disk/network, retries |
| KV sees document but SQL++ does not | Index lag or wrong query predicate? | Check GSI and scan consistency; do not alter durability |
| Document disappears after TTL | Was expiry metadata set? | Check TTL, keyspace, and lifecycle; do not immediately blame durability loss |
| Write succeeds but business state is wrong | Are validation/CAS/transaction boundaries right? | Fix business invariants; durability does not patch broken logic |
| Missing recent operations after restore | What is the backup RPO and snapshot schedule? | Distinguish restore points from durability/replicas |
| Reactive retry creates duplicate mutations | Did the publisher resubscribe? Is the ID stable? | Add idempotency, cap retries |

You do not need to log full order JSON or secrets to investigate. Use **request/correlation ID, redacted document ID, operation type, durability level, latency, and exception class**.

## 20. Application Runbook When Critical Writes Time Out

This is an **application-layer** procedure, not a production cluster operations guide:

1. Record `requestId`/idempotency key, operation type, document ID, durability level, and trace.
2. Classify the error: deterministic rejection (duplicate/CAS) or ambiguous outcome?
3. For an ambiguous outcome, attempt to check state via **KV by ID** when the system can serve; if still unverifiable, leave the workflow in a reconciliation-needed state.
4. Do not trigger external side effects (charge/email/event) based on the assumption that "timeout means not written."
5. Perform bounded retries using **the same idempotency key** and business rules; do not generate a new ID for the same action.
6. If infrastructure issues are suspected, escalate to DBA/SRE with timestamp, rate, SDK timeout/error, and business impact.
7. After the cluster recovers, run reconciliation for requests without clear confirmation.
8. Track the count of remaining ambiguous requests; do not mark an incident closed while these remain unresolved.

### A useful log template

~~~text
time=2026-11-25T03:10:00Z
service=order-api
operation=KV_INSERT
keyspace=commerce.sales.orders
requestId=checkout-abc
documentIdHash=sha256-prefix-redacted
durability=MAJORITY
outcome=AMBIGUOUS
attempt=1
latencyMs=...
exceptionClass=...
~~~

This is a suggested format, not a built-in SDK log. Avoid logging passwords, session tokens, payment details, or sensitive document bodies.

## 21. Testing Durability Properly

Some tests can be written at the integration layer; failure tests require **an authorized drill environment**—do not run failover in production to "verify a lesson."

| Test case | Action | What to verify |
|---|---|---|
| Default write | `insert` without setting synchronous durability | Operation succeeds, but test does not infer majority persistence |
| `MAJORITY` | Write with one/two replicas on test cluster | Correct outcome when quorum is available; latency and errors when a member is lost |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Write while storage operates normally | Latency and outcome per active persistence condition |
| `PERSIST_TO_MAJORITY` | Write on a supported bucket | Ability to reach majority persistence or clear error |
| CAS + durability | Two writers read the same CAS then replace | One writer hits conflict; only valid write is confirmed |
| Replica unavailable | Simulate controlled failure | Durability failure/timeout, no silent success outside semantics |
| Ambiguous timeout | Drop response after write in test | Does not create two orders from one idempotency key |
| Rebalance/failover | Run per lab runbook | Observe availability, outcome, and recovery time |
| SQL++ after durable write | Write then query with GSI | Distinguish durability from `request_plus`/MutationState |
| Backup/restore | Restore in an isolated environment | Actual RPO, data, and permissions after recovery |

### 21.1. Business tests matter more than just asserting HTTP 200

An order creation test should assert:

- The same `Idempotency-Key` does not create two orders.
- The existing record has a valid payload/tenant.
- No invalid state transitions occur after a CAS conflict.
- On timeout, the API returns a checkable status instead of a false confirmation.
- Mutations confirmed as durable use the configured level; no silent downgrade.
- Metrics record latency and ambiguous outcomes.

Do not verify persistence by sleeping a fixed few milliseconds and calling only SQL++: that **measures index freshness**, not the durable write protocol.

## 22. Practice Exercises

### Exercise A — Distinguish the three milestones

A mutation is accepted by the active node, but replicas have not received it and storage has not persisted it when the client receives a default success. Explain why this can happen and why you cannot conclude the data is protected against an active node failure at that moment.

### Exercise B — Calculate majority

Consider a model with one active and two replicas. What is the minimum number of copies forming a majority? If one replica loses connectivity, do all durable writes fail? Distinguish the mathematical condition from actual owner, membership, and topology status.

### Exercise C — Choose durability level

Compare the three levels `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, and `PERSIST_TO_MAJORITY` by:
- Replica acknowledgment condition.
- Persistence requirement.
- Expected latency impact.
- Risks and bucket types to verify.

### Exercise D — CAS and durability

Two APIs concurrently update `order::1001`: A updates to `PAID`, B updates to `CANCELLED`. If B read a stale CAS, does setting `PERSIST_TO_MAJORITY` on `replace` prevent B from causing a lost update? What conditions are required?

### Exercise E — SQL++ does not see the write

An order is written with `MAJORITY` successfully. `findById(id)` sees the order, but a SQL++ query filtering `status="PAID"` does not see it yet. Is this a durability bug? Show how to check GSI and scan consistency.

### Exercise F — Handle ambiguous outcome

A client sends `insert("order::1001", ...)`, receives a timeout, and plans to switch to ID `order::1002` to retry. Why is this dangerous? Propose an idempotency key, document reconciliation, and API response when verification is not yet possible.

### Exercise G — Spring Data repository

The code `orderRepository.save(order)` returns the entity. From that alone, can you assert that the mutation reached `PERSIST_TO_MAJORITY`? State the configurations to check and API options if per-operation durability is required.

### Exercise H — Performance under failure

During peak hours, durable write p99 increases after failover of a Data node. List the application and cluster metric groups needed before deciding to add nodes, change replicas, or adjust the durability level.

## 23. Durable Write Design Checklist

- [ ] Identify which data must survive node loss, process restart, storage loss, or cross-zone failure.
- [ ] Distinguish accepted-on-active, replication, and persistence.
- [ ] Choose durability levels based on RPO and workflow, not inferred from default "insert success."
- [ ] Verify bucket/storage engine type, SDK/server version, and level support.
- [ ] Align bucket minimum durability policy with per-operation options.
- [ ] Verify replica count, placement, failure domains, and N-1 capacity.
- [ ] Measure write p95/p99, throughput, durability timeouts, and ambiguous outcomes.
- [ ] Use `insert` with a stable ID for creations needing duplicate prevention; use CAS for concurrent updates.
- [ ] Do not use CAS instead of durability or durability instead of transactions.
- [ ] Do not use `request_plus` instead of durability; SQL++ index freshness is a different goal.
- [ ] With retries/reactive flows, avoid resubscribing non-idempotent mutations.
- [ ] Handle ambiguous timeouts via state verification and reconciliation.
- [ ] Maintain backup/restore and DR drills independent of data replicas.
- [ ] Prepare an escalation runbook to DBA/SRE before the cluster lacks replicas.
- [ ] Write integration/failure tests in authorized environments to verify RPO/RTO.

## 24. Summary

**Write acknowledgment on active, replication to replicas, and persistence to storage are distinct milestones.** With Couchbase, the requested durability level determines which conditions must be satisfied before a mutation is reported as successful. `MAJORITY` requires majority acknowledgment; `MAJORITY_AND_PERSIST_TO_ACTIVE` adds persistence on active; `PERSIST_TO_MAJORITY` requires persistence across a majority under supported configurations.

In **Spring Data Couchbase**, repositories, `CouchbaseTemplate`, and the Java SDK all operate on the same Data Service, but the ability to specify durability explicitly depends on the API and configuration. When implementing, combine **stable IDs, CAS, retries/idempotency, replica health, and durability levels matching RPO**. Do not confuse write durability with SQL++/GSI freshness, transaction atomicity, or backup/DR. Good design does not just demand a "successful" write—it specifies **under what conditions it succeeds, what failures it tolerates, and what the application must do when the outcome is undetermined**.
