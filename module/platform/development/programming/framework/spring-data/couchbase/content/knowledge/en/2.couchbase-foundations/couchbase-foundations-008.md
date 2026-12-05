# Distinguishing Atomicity, Consistency, and Write Durability in Couchbase

> **Chapter:** Couchbase Foundations  
> **Module:** `SPRING_DATA_COUCHBASE` — building the data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; applying bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs to control correctness, performance, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **atomicity**, **consistency**, and **durability** through real-world questions and failure scenarios.
2. State the atomicity boundary of a **single-document** operation and when **multi-document transactions** are needed.
3. Distinguish **business state consistency**, **CAS concurrency control**, **SQL++/GSI query freshness**, and **replica reads**.
4. Explain **synchronous durability** options and the impact of replication, persistence, failover, and timeouts.
5. Design retries and idempotency when write outcomes are **ambiguous** (*ambiguous outcomes*).
6. Choose the right access path in Spring Data Couchbase: repositories, `CouchbaseTemplate`, SDK transactions, SQL++, and reactive APIs.
7. Design tests so you never confuse "write succeeded" with "visible everywhere" or "zero chance of data loss."

## 2. Three Properties Serving Different Purposes

When designing an e-commerce system, you often hear: "Writes must be safe and consistent." That requirement must be broken down into concrete questions.

| Property | Primary Question | Order Example | Related Mechanisms |
|---|---|---|---|
| **Atomicity** | Must a group of changes **all succeed or none take effect**? | Creating an order and deducting stock must be treated as one unit | Single-document mutations, Couchbase Transactions for multiple documents |
| **Consistency** | Do read results and business state satisfy required invariants/freshness? | Never ship twice; after saving a PAID order, which screen must see it? | CAS, business rule checks, transaction isolation, KV reads, SQL++ scan consistency |
| **Durability** | Which failure modes will an acknowledged change survive? | The node writing an order crashes right after returning success | Data replicas, persistence, synchronous durability |
| **Isolation** (related) | How do concurrent operations observe and affect one another? | Two requests concurrently updating inventory count | CAS and transaction isolation semantics |

**No single option** makes all of the above "100% safe." For example:

- A `replace` operation is **atomic on one document**, yet does not protect a three-document workflow.
- CAS prevents **lost updates**, yet does not force GSIs to become immediately fresh after writes.
- `request_plus` makes SQL++ wait for GSIs to catch up, yet does not turn two `upsert` calls into a transaction.
- `MAJORITY` strengthens mutation durability, yet does not verify an order obeyed "never let stock go negative."
- Backups enable recovery after accidental deletes; they are **different** from data replicas and synchronous durability.

### 2.1. "Consistency" Has Multiple Meanings

Specify the exact context whenever using the word *consistency*:

1. **Business consistency:** data satisfies domain invariants, e.g., `availableStock >= 0`.
2. **Concurrency consistency:** concurrent updates do not overwrite one another as required, e.g., CAS.
3. **Query freshness:** how recently SQL++ results reflect mutations.
4. **Replica freshness:** whether a readable replica has caught up to the active copy.
5. **Transaction isolation:** how steps inside a transaction and concurrent operations observe one another.

These concerns are related but never interchangeable. This lesson uses precise terms rather than vague "consistent reads."

## 3. How the Couchbase Model Maps to These Three Properties

Couchbase organizes data as **bucket → scope → collection → document**. Within each bucket, Couchbase distributes documents across **vBuckets** on Data nodes.

~~~text
Bucket: commerce
├── Scope: sales
│   ├── Collection: orders
│   │   └── ID: order::1001
│   └── Collection: payments
│       └── ID: payment::1001
└── Scope: catalog
    └── Collection: inventory
        └── ID: inventory::sku-A1
~~~

- **ID-based KV operations** are routed by the SDK to the Data Service holding the active vBucket.
- A bucket may have **replica vBuckets** on other nodes for fault tolerance.
- **SQL++** typically uses the Query Service and Global Secondary Indexes (GSIs) on the Index Service when querying JSON fields.
- Indexes update from the mutation stream **asynchronously** relative to KV writes, so SQL++ results may miss recent writes when running without waiting on indexes.

~~~mermaid
flowchart LR
    App["Spring Data / Couchbase SDK"]
    Data["Data Service<br/>Active vBucket"]
    Replica["Data Service<br/>Replica vBucket"]
    Stream["Mutation stream"]
    Index["Index Service<br/>GSI"]
    Query["Query Service<br/>SQL++"]
    App -->|"KV write/read by ID"| Data
    Data -->|"Replication"| Replica
    Data -->|"Change feed"| Stream
    Stream -->|"Async index update"| Index
    App -->|"Query by attribute"| Query
    Query -->|"Index scan"| Index
    Query -->|"Fetch if needed"| Data
~~~

From the diagram, there are three distinct milestones:

~~~text
T0: Active Data Service accepts the mutation
T1: Replication/persistence satisfies the requested durability level (if set)
T2: Index Service GSI updates to serve field-based queries
~~~

**Never assume T0, T1, and T2 occur at the exact same instant.** When a mutation is acknowledged depends on the durability level, while GSI freshness remains a separate mechanism.

## 4. Atomicity: A Single Document Updates as One Unit

The natural unit of design in Couchbase is the **document**. A successful KV mutation such as `insert`, `replace`, `upsert`, or `remove` applies atomically to a single document according to that operation's semantics.

Consider document `order::1001`:

~~~json
{
  "status": "NEW",
  "total": 1490000,
  "currency": "VND",
  "items": [
    {"sku": "A1", "quantity": 2, "unitPrice": 745000}
  ]
}
~~~

If one `replace` updates both `status` and `total`, that operation is a single document mutation. Readers will not observe half of the body from the new write alongside half from the old body due to that single mutation.

### 4.1. `insert`, `replace`, and `upsert` Have Distinct Semantics

| KV Operation | Meaning | Common Misconceptions |
|---|---|---|
| `insert(id, body)` | Create only if ID does not exist | Fails on duplicate ID; does not "overwrite just in case" |
| `replace(id, body)` | Replace an existing document | Does not check whether business rules changed concurrently |
| `upsert(id, body)` | Create or overwrite entire document | Can overwrite newer writes if conditional checks are missing |
| `remove(id)` | Delete one document | Does not cascade-delete referencing documents in other collections |
| `mutateIn` (sub-document) | Operate on paths within one document | Steps apply to one document; does not create a multi-document transaction |

Even when a single-document mutation is atomic, the application must still handle not-found errors, duplicate IDs, permissions, TTL/expiry, and ambiguous outcomes during network interruptions.

### 4.2. Sub-Document Mutations Share the Single-Document Boundary

Suppose you need to update status and modification timestamp on **the same order document**. You can consider a multi-spec sub-document operation where supported by the API, instead of issuing two separate KV mutations.

~~~java
import static com.couchbase.client.java.kv.MutateInSpec.upsert;
import com.couchbase.client.java.kv.MutateInSpec;
import java.util.List;

// orders: Collection already pointing to commerce.sales.orders.
orders.mutateIn(
    "order::1001",
    List.of(
        upsert("status", "PAID"),
        upsert("updatedAt", "2026-11-25T03:00:00Z")
    )
);
~~~

This example updates two fields within **one document**. When business logic requires checking state before mutating, still pair it with CAS or an appropriate condition to avoid race conditions. A sub-document mutation does not make changes across inventory and payment documents atomic together.

## 5. Atomicity Alone Does Not Solve Concurrent Updates: The Role of CAS

Consider two concurrent requests:

~~~text
T0: order::1001.status=NEW, CAS=V1
T1: A reads NEW, CAS V1
T2: B reads NEW, CAS V1
T3: A writes status=PAID, new CAS V2
T4: B writes status=CANCELLED based on its read at T2
~~~

If B uses `upsert`/`replace` **without** checking version, A's change is overwritten (**lost update**). Each mutation is individually atomic, yet the resulting state violates system expectations.

**CAS (Compare-And-Swap)** is the document's opaque token for conditional updates.

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;

GetResult before = orders.get("order::1001");

JsonObject next = before.contentAsObject()
        .put("status", "PAID");

orders.replace(
    "order::1001",
    next,
    replaceOptions().cas(before.cas())
);
~~~

If the document changed since the read, the server rejects the write with a CAS mismatch error. When that happens:

1. Re-read the latest state.
2. Check whether the state transition is still valid under business rules.
3. Reject or perform bounded retries per rules; never strip the CAS check to force a write through.
4. Ensure repeated HTTP requests do not cause unintended side effects.

**CAS is not a multi-document transaction.** Nor is CAS a timestamp or global sequence counter; never increment CAS manually and never treat it as a GSI freshness watermark.

## 6. When Are Multi-Document Transactions Needed?

Completing an order might involve:

1. Creating `orders/order::1001`.
2. Decrementing `inventory/inventory::sku-A1`.
3. Creating `payments/payment::1001` or recording payment status.

If executed as three separate KV commands:

~~~text
1. insert order::1001       → succeeds
2. replace inventory::sku-A1 → succeeds
3. insert payment::1001     → fails
~~~

The database ends up partially modified. **Single-document atomicity does not guarantee all three steps succeed together.**

~~~mermaid
flowchart TD
    A["Start creating order"]
    B["Write order document"]
    C["Update inventory document"]
    D["Write payment document"]
    E["Complete"]
    X["If any step fails: partial state may exist"]
    A --> B --> C --> D --> E
    B -.-> X
    C -.-> X
    D -.-> X
~~~

When business rules demand that a group of Couchbase operations **commit or roll back together**, use **Couchbase Transactions** per supported APIs and conditions. Transactions span multiple documents and can cross collections/vBuckets, while carrying important constraints around performance, services, bucket types, versions, and error handling.

### 6.1. Java SDK: Multi-Document Transaction Example

The example below illustrates updating order status and inserting a payment record **both inside Couchbase**. It does not charge a real external payment gateway.

~~~java
import com.couchbase.client.java.json.JsonObject;

// orders and payments are two configured Collections.
// Assumes order::1001 already exists and payment::1001 does not exist yet.
cluster.transactions().run(ctx -> {
    var currentOrder = ctx.get(orders, "order::1001");
    JsonObject nextOrder = currentOrder.contentAsObject()
            .put("status", "PAID");

    ctx.replace(currentOrder, nextOrder);

    JsonObject payment = JsonObject.create()
            .put("orderId", "order::1001")
            .put("status", "RECORDED")
            .put("amount", 1490000);

    ctx.insert(payments, "payment::1001", payment);
});
~~~

This illustrates modern Couchbase Java SDK Transactions. Verify SDK versions and service configuration before using in production. In practice, **read and validate business rules inside the transaction**, ensure payment IDs do not cause unintended duplicates, and handle transaction exceptions properly.

### 6.2. The Callback May Be Re-Executed

An important characteristic of the transaction SDK is that its retry logic **may invoke the transaction lambda multiple times** upon conflicts or recoverable errors. Therefore:

- Never send emails, call payment gateways, write external audit logs, or publish non-idempotent events directly inside the callback.
- Never generate a fresh random ID inside each retry attempt if the ID must remain stable for the operation.
- Execute **external side effects** after transaction commit, or use an outbox/saga pattern with proper idempotency.

Transactions provide atomicity for supported Couchbase mutations within the transaction scope; **they do not automatically encompass REST APIs, Kafka, payment gateways, or external databases**.

### 6.3. Transactions Are Not Free

Each multi-document transaction incurs extra round trips, metadata/coordination overhead, and potential conflicts/timeouts. When a workflow's small payload fits naturally inside **a single document**, a single-document mutation is often simpler.

Do not automatically wrap every `save` in a transaction: clarify scope, invariants, contention, latency budget, and rollback requirements first.

## 7. Business Consistency: Invariants Must Be Enforced by Design

In ACID, "C" refers to transitioning from **one valid dataset state** to another valid state satisfying all invariants. Do not equate it with "every query reads the absolute latest version."

Inventory example:

~~~json
{
  "sku": "A1",
  "availableStock": 1
}
~~~

Two purchase requests arrive, each ordering one unit. If both read `availableStock=1` and both write `0`, the system accepts two orders despite having only one unit in stock.

Options to evaluate:

- Use **CAS**, check `availableStock >= quantity` before writing, and perform conditional retries.
- Use **a conditional mutation** if the operation and API support enforcing the invariant directly.
- Use **transactions** when reserving inventory and creating the order must be atomic across multiple documents.
- Use reservation models, idempotency, queues, or sagas when workflows span external systems.

Even if a transaction commits cleanly, **buggy business logic still produces invalid data**. Couchbase does not automatically enforce foreign keys, cascades, or relational constraints merely because SQL++ exists.

### 7.1. Schema and Constraints

Couchbase collections store flexible JSON documents. A `status` field can still be written with invalid data if the application fails to validate.

~~~json
{"status": "PAID", "total": -1000}
~~~

This mutation is valid at the storage layer while **nonsensical at the business layer**. Business consistency therefore requires:

1. Validating input data.
2. Defining valid state transitions.
3. Enforcing invariants inside an appropriate atomicity boundary.
4. Managing schema versions/migrations cleanly.
5. Testing concurrency and step-by-step failure scenarios.

## 8. Consistency When Reading KV by ID

For documents with a known ID, applications can use the Couchbase KV API:

~~~java
var read = orders.get("order::1001");
JsonObject body = read.contentAsObject();
~~~

This reads directly from the **Data Service** using the key and active vBucket; no GSI is needed. Under normal conditions, once a mutation is acknowledged and no intervening update/delete/failover occurred, a KV read against the active owner directly observes the written document.

Understand the boundaries:

- If **another writer modifies the document concurrently**, a subsequent read returns the newer state.
- If the document **exceeded its TTL**, was deleted, or was queried in the wrong keyspace, `get` returns not-found.
- If reading via a **replica read** API, the result may lag behind the active copy.
- During failover or network faults, requests may time out and require retries/deadlines; mutation durability partially determines survival across node crashes.

### 8.1. Replica Reads and Freshness

The Java SDK provides replica-read APIs such as `getAnyReplica` or `getAllReplicas` in supported versions. These can return data from replicas that have not yet caught up to the active copy.

**Having data replicas does not mean `get(id)` randomly reads from replicas by default.** Replica reads are an explicit API choice; use them only when business rules tolerate staleness and handle replica states properly.

For example, a product detail page may tolerate brief staleness; checking final payment status should generally not rely on potentially stale replica reads by default.

## 9. Consistency When Reading SQL++ by JSON Fields

To find paid orders for a tenant:

~~~sql
SELECT META(o).id AS orderId, o.status, o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "tenant-42"
  AND o.status = "PAID";
~~~

This query typically relies on a **GSI**:

~~~sql
CREATE INDEX ix_orders_tenant_status
ON `commerce`.`sales`.`orders`(tenantId, status);
~~~

GSIs are updated **asynchronously** by the Index Service from Data Service mutations. Therefore, right after `orders.upsert(...)` succeeds, default-mode SQL++ may not yet find the record if the index has not caught up.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Data as Data Service
    participant Idx as Index Service
    participant Query as Query Service
    App->>Data: KV insert(status=PAID)
    Data-->>App: Mutation succeeded
    Data-->>Idx: Async mutation feed
    App->>Query: SQL++ WHERE status=PAID
    Query->>Idx: IndexScan
    Idx-->>Query: Index may lag behind
    Query-->>App: Results per scan consistency
    Note over Idx: Index update processed
~~~

This phenomenon is known as **index lag** or **eventual index consistency**. It **does not prove the KV write failed**, and adding CAS to `save` does not force synchronous index updates.

### 9.1. Scan Consistency Modes

| Mode | General Meaning | Best Suited When |
|---|---|---|
| **`not_bounded`** | Query does not require indexes to catch up to a specific new mutation point before scanning | Lists tolerating brief update delay |
| **`request_plus`** | Waits for indexes to reflect mutations preceding the query request per server semantics | Must read data fresh as of query start time |
| **`at_plus` / `consistentWith`** | Waits for indexes to reach at least the supplied mutation tokens | Read-your-own-writes from one or more known mutations |

Scan consistency **does not create a cluster-wide transactional snapshot**, nor does it replace durability, CAS, or business invariants.

### 9.2. Java SDK: Requesting `REQUEST_PLUS`

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

var result = cluster.query(
    "SELECT META(o).id AS id, o.status " +
    "FROM `commerce`.`sales`.`orders` AS o " +
    "WHERE o.tenantId = 'tenant-42' AND o.status = 'PAID'",
    queryOptions()
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
~~~

`REQUEST_PLUS` can increase latency when the Index Service has a backlog. Use it selectively per requirement rather than enabling it globally without measuring SLOs.

### 9.3. Java SDK: Using `MutationState` from Known Writes

After a KV mutation, the SDK can return a **mutation token** inside `MutationResult`. The token captures the mutation's position in the vBucket stream—it is not CAS.

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.java.query.MutationState;

MutationResult write = orders.upsert(
    "order::1001",
    JsonObject.create()
        .put("tenantId", "tenant-42")
        .put("status", "PAID")
        .put("total", 1490000)
);

var queryResult = cluster.query(
    "SELECT META(o).id AS id, o.status " +
    "FROM `commerce`.`sales`.`orders` AS o " +
    "WHERE o.tenantId = 'tenant-42' AND o.status = 'PAID'",
    queryOptions().consistentWith(MutationState.from(write))
);
~~~

This uses Couchbase Java SDK 3.x style APIs; verify exact packages, methods, and token availability for your project's SDK/server version. The query waits for the index to reach the **known** mutation watermark, without making multiple writes atomic.

If you already know the document ID and only need to verify that specific order, `collection.get(id)` or returning the write result is usually simpler than running a field-based query.

## 10. Isolation: Behavior Under Concurrent Operations

**Isolation** answers "which state does an operation/transaction observe while other operations are in flight?" Never take isolation level assumptions directly from a relational database and apply them verbatim to Couchbase.

### 10.1. CAS Controls Conflicts When Updating One Document

CAS fits read → compute → write on a single document when lost updates must be prevented. It does not define isolation across a sequence of SQL++ queries spanning multiple collections.

### 10.2. Multi-Document Transactions Have Their Own Semantics

With Couchbase Transactions, the SDK coordinates transactional operations under supported isolation semantics. What queries inside a transaction and operations outside a transaction observe depends on the API, isolation rules, and commit phase.

Never assume every non-transactional query sees an **in-progress** workflow atomically, or that `request_plus` replaces transaction isolation.

### 10.3. Re-Checking Invariants Under Contention

If two buyers race for the last unit in stock, CAS or a transaction detects the conflict, but application code must **re-check available stock** on retry. Retrying blindly with a precomputed `"stock=0"` from the stale read defeats the business invariant despite atomicity.

### 10.4. Practical Rules of Thumb

- If an invariant lives **within one document**, consider a conditional mutation / CAS.
- If an invariant spans **multiple Couchbase documents**, consider transactions.
- If an invariant involves **external systems**, respect transaction boundaries and use sagas/outbox/idempotency.
- If you only need to **read the latest version of a document by ID**, prefer KV over a GSI query.

## 11. Durability: How Far Does an Acknowledged Write Survive?

When a KV mutation returns success, replication and persistence guarantees depend on **durability options**, replicas, bucket type, and Couchbase version.

Common **synchronous durability** levels in Couchbase:

| Level | General Requirement Before Acknowledging as Durable | Trade-Off |
|---|---|---|
| No extra synchronous durability requested | Acknowledged under default KV semantics | Lower coordination overhead; writes right before a crash might not meet strict replication/persistence goals |
| **`MAJORITY`** | Mutation replicated to a majority of involved data copies | Waits for replication; increases latency |
| **`MAJORITY_AND_PERSIST_TO_ACTIVE`** | Replicated to majority and persisted on active node | Adds storage I/O constraints on active |
| **`PERSIST_TO_MAJORITY`** | Persisted across a majority of copies per supported semantics | Stronger persistence guarantee in certain failure modes; higher latency cost |

**Verify exact semantics for your Couchbase Server version, bucket type, and replica configuration.** No durability level guarantees "zero data loss ever" against catastrophic disasters, operator mistakes, or application bugs.

### 11.1. Java SDK: Mutation with Durability

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.json.JsonObject;

orders.insert(
    "order::1001",
    JsonObject.create()
        .put("status", "NEW")
        .put("tenantId", "tenant-42")
        .put("total", 1490000),
    insertOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

This assumes `orders` is an initialized `Collection`. In production, choose durability levels based on RPO, latency budgets, and cluster fault tolerance; do not enable the heaviest level everywhere without measuring throughput.

### 11.2. Replicas Alone Do Not Guarantee Durability

Configuring one data replica on a bucket does not prove that **a mutation acknowledged by the active node has already reached the replica** at that exact moment unless synchronous durability is requested.

Replicas support high availability; durability options define write conditions that must succeed before acknowledgment. The two concepts complement each other.

### 11.3. Persistence vs. Backups

- **Persistence:** flushing data to storage media per server/bucket semantics.
- **Data replicas:** partition copies eligible for promotion when a node fails.
- **Backup/restore:** independent snapshots for recovering from accidental deletions or severe data loss.

Even a `PERSIST_TO_MAJORITY` mutation can be deleted by an accidental valid delete call; backup/restore provides an independent recovery layer. For bucket types/deployments without standard persistence, verify which durability levels are actually supported.

## 12. Failover, Rebalance, and Ambiguous Write Outcomes

Suppose the active vBucket for `order::1001` resides on Data node B, with a replica on A. B crashes immediately after the API sends a mutation.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant SDK as Couchbase SDK
    participant B as Data node B (active)
    participant A as Data node A (replica)
    participant M as Cluster management
    App->>SDK: insert order::1001
    SDK->>B: KV mutation
    Note over B: Server may write before response is received
    B--xSDK: Connection lost / timeout
    M->>A: Promote replica if eligible
    M-->>SDK: New vBucket map
    SDK-->>App: May report ambiguous error
~~~

Several realities are possible:

1. Request **never reached the server**: no mutation occurred.
2. Server **executed the mutation**, but the response was lost: mutation may exist.
3. Mutation was interrupted mid-ownership change: state must be verified against outcome/durability.

**A timeout does not prove "write failed."** This is one of the leading causes of duplicate records in distributed systems.

### 12.1. Re-Read Before Business Retries

When a client retries an order creation:

- Use a **deterministic document ID** or an idempotency key tied to the request.
- Prefer `insert` for create-once semantics; on duplicate key, verify which request the existing document belongs to.
- After an ambiguous write outcome, verify state by ID and business invariants before retrying.
- Never generate a fresh random ID on retries of the same request if that would create duplicate records.
- For payments, also protect external gateway calls with idempotency keys and tracked processing states.

### 12.2. Failover vs. Rebalance

**Failover** handles node/ownership outages; **rebalance** redistributes vBuckets and resources after topology changes. Both can cause transient timeouts and retries. The official SDK refreshes the vBucket map automatically; application code never hashes document IDs or picks Data nodes manually.

After failover, verify remaining replica counts, N-1 capacity, Query/Index Service health, and recovery/rebalance progress. Durability is only one piece of an availability strategy.

## 13. Atomicity, Consistency, and Durability Together in One Workflow

Consider a `POST /checkout` API coordinating order, inventory, and payment. Design it in clear phases:

~~~text
A. Receive request + idempotency key
B. Verify tenant authorization and payload contract
C. Run Couchbase transaction for internal order/inventory state
D. Call/record external payment gateway using a stable operation ID
E. Update final status and emit controlled events/notifications
F. Return result or processing status for client polling
~~~

Not every phase belongs inside a single Couchbase transaction. In particular, **Couchbase Transactions do not wrap external payment gateways or Kafka**.

| Risk | Example | Mitigation |
|---|---|---|
| **Partial writes** | Order created, inventory not decremented | Transactions when invariants span multiple Couchbase documents |
| **Lost updates** | Two requests edit the same order | CAS/optimistic locking and state transition checks |
| **Stale queries** | List misses just-paid order | KV by ID or appropriate SQL++ scan consistency |
| **Data loss on node crash** | Recent mutation lacks durable copy | Replicas and synchronous durability aligned with RPO |
| **Ambiguous timeouts** | Client unsure whether write succeeded | Deterministic IDs, idempotency, state verification |
| **External side effects** | Payment gateway charged twice | Gateway idempotency, saga/outbox, or compensating workflow |
| **Mass accidental deletes** | Valid API delete with wrong scope | Backups/restores, RBAC, operational safeguards |

### 13.1. Transaction Boundaries with External Systems

When writing to Couchbase and calling a payment gateway, never assume both systems share one atomic transaction. One design pattern is a **saga**: each step has explicit state, idempotency, retry rules, and compensating actions when needed.

Another pattern is the **transactional outbox** in the same data store: a Couchbase transaction writes both the business record and an outbox event, and a post-commit worker relays events to a message broker. Consumers must remain idempotent because event delivery can repeat.

This avoids calling payment gateways directly inside a transaction callback where SDK retries could execute it twice. Outbox does not guarantee external once-only execution without proper downstream idempotency.

### 13.2. Not Every Workflow Needs Multi-Document ACID Transactions

If each order is an aggregate stored cleanly inside **one small document**, a single KV mutation with CAS and appropriate durability can be simpler and faster.

Use multi-document transactions only when invariants and atomicity genuinely span multiple documents and the performance trade-off is acceptable.

## 14. Spring Data Couchbase: Mapping and Repositories

Spring Data Couchbase persists entities as documents through repositories and `CouchbaseTemplate`. Know whether each abstraction runs **KV or SQL++**, and whether transactional semantics are explicitly enabled.

### 14.1. Entity with CAS Optimistic Locking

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

    // Constructors and getters/setters omitted.
}
~~~

- `@Id` maps the document ID for KV access.
- `@Version` typically leverages CAS for optimistic locking.
- `@Scope`/`@Collection` specify the keyspace in supported Spring Data versions.
- `@Version` **does not automatically turn an entire service method into a transaction**.

Repository:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status);
}
~~~

Distinguishing access paths:

~~~java
// Read by ID: typically KV via Data Service.
var order = orderRepository.findById("order::1001")
        .orElseThrow();

// Query by field: typically SQL++ and GSI.
var paid = orderRepository.findByTenantIdAndStatus(
        "tenant-42", "PAID"
);
~~~

Spring Data-generated queries may include an entity discriminator such as `_class`; design SQL++ indexes from the actual executed query rather than guessing from method names.

### 14.2. `save` Does Not Automatically Create a Multi-Document Transaction

Suppose a service executes:

~~~java
orderRepository.save(order);
inventoryRepository.save(inventory);
paymentRepository.save(payment);
~~~

**Three separate calls do not automatically provide atomicity across three documents**, even when each individual call succeeds.

Depending on framework version, configuration, and transaction manager, some transaction integration may exist. However, **never assume** Spring `@Transactional` coordinates Couchbase multi-document transactions merely because you added the annotation. Verify your version's transaction manager, APIs, boundaries, rollback/retry semantics, and support matrix.

When illustrating transactions directly at the mechanism level, Couchbase Java SDK `cluster.transactions().run(...)` makes the boundary explicit.

### 14.3. `CouchbaseTemplate`

`CouchbaseTemplate` offers finer-grained entity control than repositories in supported versions. Choosing `CouchbaseTemplate` over repositories does not by itself:

- Turn a single mutation into a multi-document transaction.
- Make SQL++ work without GSIs.
- Make replicas instantaneously fresh.
- Automatically enforce strong durability on mutations.
- Turn CAS conflicts into business successes.

When specific durability or scan consistency is required, select template/SDK APIs exposing those explicit options and test real behavior.

## 15. Reactive APIs and Retry/Resubscribe Risks

`ReactiveCouchbaseRepository` and reactive templates shift programming to `Mono`/`Flux` and asynchronous execution. They **do not change** atomicity, consistency, or durability semantics on Couchbase Server.

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Flux;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    Flux<OrderDocument> findByTenantIdAndStatus(
            String tenantId, String status);
}
~~~

~~~java
Mono<OrderDocument> result =
        reactiveOrderRepository.findById("order::1001");
~~~

### 15.1. Retries Are Not Automatically Safe

Consider a write pipeline:

~~~java
Mono<OrderDocument> write =
        reactiveOrderRepository.save(order);
~~~

When applying retry operators to a side-effecting publisher, **resubscribing can re-execute the mutation**. If the server processed the first attempt before the response was lost, a retry can trigger duplicates, CAS conflicts, or unwanted side effects.

Safeguards:

1. Classify errors: CAS conflicts, duplicate keys, ambiguous timeouts, connectivity faults, validation errors.
2. Determine whether the operation is **idempotent** by ID and business key.
3. Cap retry attempts, backoff, and deadlines to prevent retry storms.
4. On ambiguous outcomes, inspect current state before re-applying business actions.
5. For reactive transactions, follow exact SDK/framework docs and never wrap callbacks containing external side effects in blind retries.

Backpressure controls traffic flow; it does not ensure atomicity or stronger durability.

### 15.2. Benefits and Limits of Reactive

Reactive APIs fit high-concurrency I/O pipelines when concurrency, timeouts, and resources are well-tuned. Still:

- A hot key still causes contention/CAS conflicts.
- GSIs still have asynchronous update lag.
- Clusters still experience failover/rebalance and ambiguous outcomes.
- Business invariants still require transactions/CAS or orchestrated workflows.

Never use "switching to reactive" as a fix for business consistency bugs.

## 16. Quick Decision Table

| If the Requirement Is... | First Tool to Consider | What Not to Expect |
|---|---|---|
| Update multiple fields in **one document** together | Single KV mutation or sub-document mutation | Modifying another document atomically |
| Prevent overwriting a concurrently modified version | CAS / `@Version` | CAS making GSIs immediately fresh |
| Commit multiple documents together | Couchbase Transactions | Wrapping external payment gateways automatically |
| Ensure SQL++ sees a just-completed write | `request_plus` or `consistentWith(MutationState)` | Turning queries into multi-document transactions |
| Read a just-written document when ID is known | KV `get(id)` | Eliminating indexes for field-based queries |
| Survive losing a Data node | Data replicas and proper failover setup | Replacing backups or durability needs |
| Acknowledge writes durably per RPO | Appropriate durability level | Immunity to logic bugs or accidental deletes |
| Retry `POST` order creation without duplicates | Deterministic ID/idempotency key, `insert`, state verification | Assuming timeouts always mean write failed |
| Recover from mass accidental deletion | Backup/restore, RBAC, and runbooks | Replicas automatically reverting to old versions |
| Increase I/O throughput | Reactive APIs, connection pooling, query tuning, load testing | Reactive automatically fixing race conditions |

## 17. Diagnosing Common Misconceptions

### 17.1. "Mutations are atomic, so why did we get duplicate orders?"

Each document mutation is atomic, yet two requests can generate **two distinct document IDs**. Inspect idempotency design before blaming atomicity.

### 17.2. "We enabled CAS, so why doesn't the listing page show the order?"

CAS only checks document versions during updates. The listing page likely queries via SQL++/GSI that has not caught up yet; check scan consistency and index lag.

### 17.3. "We configured replicas, so why did the latest mutation vanish after a node crash?"

Verify whether synchronous durability was requested and succeeded, whether replicas were eligible, how failover proceeded, and whether the API returned an ambiguous outcome. Having data replicas alone does not prove every mutation was replicated durably before returning.

### 17.4. "We turned on `request_plus`, so why is inventory still wrong?"

`request_plus` makes queries read indexes current as of request start; it does not fix **business logic or race conditions** when updating inventory. Review invariants, CAS, or transactions.

### 17.5. "We used a transaction, so why was the payment gateway called twice?"

Transaction callbacks can retry; external side effects are outside Couchbase transactions. Enforce gateway idempotency and use post-commit workflows, outbox, or sagas.

### 17.6. "We have backups, so can we drop replicas?"

Backup/restore does not provide online high availability when a Data node crashes. Define RTO/RPO and availability requirements before changing replica settings.

## 18. Testing Each Property Independently

Build targeted tests instead of relying solely on a single "save then find" end-to-end test.

| Test Scenario | How to Execute | What to Verify |
|---|---|---|
| **Single-document atomicity** | Mutate two fields in one operation, inject failure | No half-applied state from a single mutation |
| **CAS conflict** | Two requests read the same CAS and attempt updates | Stale-CAS conditional write is rejected |
| **Multi-document transaction** | Execute a transaction that fails partway | No partial commit per transaction semantics |
| **Business invariant** | Two requests concurrently buy the last 1 unit in stock | System never accepts two orders violating the invariant |
| **KV read-after-write** | Write then read the exact ID | State matches acknowledged write when no concurrent edits occur |
| **SQL++ freshness** | KV write followed by queries across scan consistencies | Observe differences without fixed sleeps pretending indexing finished |
| **Data replica failure** | Failover drill in an appropriate test environment | Measure availability, outcomes, and RTO/RPO |
| **Durability** | Request durability and simulate planned fault | Verify ack/error and post-recovery state |
| **Ambiguous timeout** | Drop response after server processes mutation | Retry creates no duplicate business records |
| **External side effect** | Force transaction callback / payment retry | No double charge lacking idempotency |
| **Reactive resubscribe** | Resubscribe a mutation pipeline | Side effects remain controlled per rules |
| **Backup restore** | Restore dataset in an isolated environment | Accurate data, permissions, indexes; measure RTO |

### 18.1. Metrics to Observe

- CAS conflict rate, duplicate `insert` errors, and optimistic locking exceptions.
- KV mutation latency, timeouts, ambiguous outcomes, and durability failures.
- Query p95/p99 latency, index lag, and `request_plus` wait times.
- Transaction commits/rollbacks/retries, transaction duration, and conflicts.
- Data replica health, failover/rebalance events, and N-1 capacity headroom.
- Business metrics such as duplicate orders, negative stock, and double charges—end-state correctness matters more than any single server gauge.

Specific metric names and error behaviors vary by Couchbase Server, Capella, Java SDK, and Spring Data version. When analyzing metrics, clearly separate **Data Service issues**, **SQL++/Index Service issues**, and **business logic bugs**.

## 19. Practice Exercises

### Exercise A — Naming the Three Properties

A service must:

1. Update both `status` and `total` within one document.
2. Minimize the risk of losing an acknowledged write if a Data node fails.
3. Ensure a SQL++ page immediately sees a newly saved order.

Identify the respective **atomicity**, **durability**, and **query freshness** requirements. Explain why enabling CAS alone solves none of the three by itself.

### Exercise B — Lost Updates Without Breaking Single-Document Atomicity

Two requests both read `stock=1` and both write `0` without CAS. Each individual mutation is atomic, yet the business accepts two orders. Why? Propose CAS plus a state re-validation rule.

### Exercise C — Multiple Documents

An app creates an order, decrements inventory, and records payment status across three Couchbase documents. The third step fails after the first two succeeded. Propose how to structure a transaction for the Couchbase mutations, and explain the boundary when the payment gateway lives outside Couchbase.

### Exercise D — Durability Levels

Compare `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, and `PERSIST_TO_MAJORITY` by replication/persistence requirements, latency, and failure scenarios. Why are backups still required?

### Exercise E — KV vs. SQL++

After `save(order)`, `findById(id)` finds the document, while `findByTenantIdAndStatus` misses it. Explain the mechanism, propose `request_plus`/`MutationState` or ID-based KV reads, and explain why `@Version` does not fix this automatically.

### Exercise F — Ambiguous Timeouts

A client sends `insert(order::1001)`, hits a timeout, generates `order::1002`, and retries successfully. Analyze the duplicate risk, then redesign using an idempotency key and post-error state verification.

### Exercise G — Reactive Callbacks

A pipeline wraps the entire order-creation and HTTP gateway call in `retryWhen`. Which side effects can execute twice? Redesign so Couchbase mutations, external payments, and event publishing have clear retry semantics.

## 20. Project Application Checklist

- [ ] Define **business invariants** before choosing CAS or transactions.
- [ ] Distinguish single-document atomicity from multi-document atomicity.
- [ ] Use `insert`/deterministic IDs whenever creation must be idempotent.
- [ ] Use CAS/`@Version` for contended read-modify-write flows.
- [ ] Use multi-document transactions only when truly needed; avoid external side effects inside callbacks.
- [ ] Never assume Spring `@Transactional` covers Couchbase without verifying transaction integration.
- [ ] Distinguish ID-based KV operations from attribute-based SQL++/GSIs.
- [ ] Choose scan consistency per freshness SLA: `not_bounded`, `request_plus`, or `consistentWith`.
- [ ] Configure durability per RPO goals, replica count, and supported bucket types.
- [ ] Maintain failover plans, N-1 capacity, and independent backup/restore procedures.
- [ ] Handle ambiguous timeouts with state verification and idempotency.
- [ ] For reactive flows, classify errors, bound retries, and prevent accidental resubscription of side effects.
- [ ] Monitor CAS conflicts, transaction retries, query lag, durability failures, and business duplicates.
- [ ] Verify Spring Data/Couchbase SDK/Couchbase Server behavior against your exact versions.

## 21. Conclusion

**Atomicity** defines which changes must commit together or not at all; **consistency** defines whether reads and writes satisfy required invariants and freshness; **durability** defines which failures an acknowledged mutation must survive. In Couchbase, a **single-document** mutation has its own atomic boundary, CAS handles concurrent updates, and **Couchbase Transactions** serve multi-document atomic units of work.

For queries, ID-based KV reads and GSI-backed SQL++ queries exhibit distinct freshness characteristics: `not_bounded`, `request_plus`, and `consistentWith(MutationState)` control index catch-up and **never** replace transactions or durability. Replicas and synchronous durability mitigate node failures, **idempotency** resolves ambiguous write outcomes, and **backups** provide recovery beyond intra-cluster HA.

When coding with **Spring Data Couchbase**, define the exact boundary of each repository/template call, use `@Version` for its intended role, avoid assuming `@Transactional` or reactive APIs grant new guarantees without explicit configuration, and test atomicity, query consistency, durability, and retries separately. Sound design clearly states **what can be lost, what is waited for, and which mechanism recovers it** before promising "safe writes" to users.
