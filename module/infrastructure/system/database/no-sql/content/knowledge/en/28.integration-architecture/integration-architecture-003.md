# Designing the Data Access Layer and Avoiding Out-of-Contract Product Semantics Leakage

A Java service stores orders in a document NoSQL database. Initially, the business service calls the driver directly to find documents, update statuses, and handle exceptions. When a few large tenants need to move to another cluster or switch storage technology, the team discovers that business code knows too much about BSON, collection names, sessions, indexes, cursors, and product-specific retry rules. Every infrastructure change ripples into edits across dozens of services.

A commonly proposed fix is to create `Repository<T>` with `save()`, `findById()`, and `delete()`, hiding the entire database behind it. Yet an overly generic interface can be dangerous too: is `save()` atomic across multiple records? Does `findById()` always read the latest data? Does `delete()` erase immediately? Does a timeout prove a write did not commit? If callers invent guarantees the backend does not provide, the abstraction has **leaked semantics by concealing critical limitations**.

In this lesson from the **Integration and Architecture** chapter of **Database No SQL**, the goal is to design a data access layer meaningful to the business: **hiding unnecessary SDK details while honestly declaring data guarantees**. We will build ports/adapters, repository and query contracts, express transactions/conditional writes/read consistency/unknown commits, compare implementations across multiple NoSQL systems, test contracts, and prepare for migrations.

> **Core principle:** A good abstraction does not promise that MongoDB, DynamoDB, Cassandra, Cosmos DB, and Redis are identical. It **defines the behavior the application needs**, verifies the backend can satisfy it, and fails or changes architecture when a product cannot meet the contract.

## 1. What Is "Product Semantics Leakage"?

An abstraction leaks when consumers are forced to depend on implementation details, or when the interface fails to express differences that change application outcomes.

### 1.1. Leakage type one: SDK types bleeding into the domain

~~~java
public interface OrderRepository {
    org.bson.Document findOne(org.bson.Document filter);
    com.mongodb.client.result.UpdateResult update(
        com.mongodb.client.ClientSession session,
        org.bson.Document filter,
        org.bson.Document update
    );
}
~~~

Callers must understand BSON, MongoDB sessions, update operators, and `UpdateResult`. This is little more than a renamed driver wrapper, not a domain contract.

### 1.2. Leakage type two: hiding mandatory semantics

~~~java
public interface OrderRepository {
    void save(Order order);
}
~~~

The signature looks simple, yet says nothing about:

- Does `save` overwrite the whole document, patch, or upsert?
- Is there an `expectedVersion` to prevent lost updates?
- Is success a local ACK or a durable commit?
- On timeout, could the operation still have committed?
- Is there a transaction with Inventory/Outbox?
- How does the write path choose partition/shard/tenant?

If business code implicitly assumes strong transactions, the port makes a false implicit promise. This kind of leakage is **even more dangerous** than exposing SDK types.

### 1.3. Separating what to hide from what must be explicit

| Should stay in adapter/infrastructure | Must appear in contract or capability policy |
|---|---|
| Driver classes, BSON, AttributeValue | Business intent and commit preconditions |
| Collection/table names, request routing | Logical identity/tenant scope |
| Connection pools, endpoint discovery | Write authority, availability, failover behavior |
| Vendor exception classes and error labels | Known success, known reject, unknown outcome |
| Wire-format continuation tokens | Paging order, snapshot bounds, token validity |
| Serializers and index mappings | Data types, precision, version semantics |
| Native retries / retry-after headers | Deadlines, retry budgets, idempotency |
| Implementation of TTL/CDC | Expiry, retention, event ordering/delivery contracts |

Hiding details **does not mean eliminating constraints**. Whenever behavior affects invariants, the application must know or be protected by an explicit contract.

## 2. Defining Boundaries via Ports & Adapters

A reference architecture:

~~~mermaid
flowchart TD
    API["HTTP / gRPC Endpoint"] --> APP["Application Use Case"]
    APP --> CMD["Command Port / Aggregate Repository"]
    APP --> QUERY["Query Port / Read Model"]
    CMD --> ADAPTER["NoSQL Command Adapter"]
    QUERY --> QADAPTER["Query Adapter"]
    ADAPTER --> SDK["Vendor Driver"]
    SDK --> DB["Authoritative Database"]
    QADAPTER --> READDB["Search / Projection / Cache"]
~~~

The application **defines the operations it requires**. Infrastructure implements those contracts. A composition root selects the appropriate adapters per deployment configuration.

### 2.1. Dependency direction

~~~text
domain/application code
    defines port interfaces and domain types

infrastructure code
    imports ports and vendor SDKs

bootstrap/composition
    constructs adapters and wires dependencies
~~~

Keep `domain` free of imports from `com.mongodb`, `software.amazon.awssdk`, `com.azure.cosmos`, or `com.datastax` if the goal is domain independence.

### 2.2. A data access layer does not need to be a giant library

In a small app, a package holding ports and adapters is enough. Do not introduce extra network hops or microservices merely to prove "clean architecture." Logical boundaries matter more than module counts.

### 2.3. A repository does not necessarily map 1-to-1 to a collection

`OrderRepository` typically represents the **Order aggregate**: status, lines, totals, and outbox intent that must change within one consistency boundary. Physical storage might be one document, multiple items in one partition, or a transaction within supported scope.

### 2.4. Commands and queries can traverse different data

Confirming an order must use the authoritative source. Searching orders by customer name can use an asynchronous search index. The two access paths have **different semantics**, so separating their ports is better than forcing both into one generic `find()`.

## 3. Design Contracts from Use Cases, Not Driver CRUD

Start from requirements:

~~~text
ConfirmOrder:
    only PENDING -> CONFIRMED
    no duplicate confirmation for same commandId
    durable confirmation and outbox intent
    explicit COMMITTED, REJECTED or PENDING outcome

ReserveStock:
    available stock never becomes negative
    one reservation per stable business command
    concurrent writers cannot both spend same stock

GetOrderForDecision:
    tenant authorization required
    read consistency sufficient for business decision

SearchOrders:
    eventual indexing accepted
    bounded query, pagination, documented lag
~~~

Only afterward choose matching MongoDB/DynamoDB/Cosmos/CQL/Redis primitives.

### 3.1. Contracts include what is not guaranteed

For example:

~~~text
SearchOrders guarantees:
    returns only data caller may view
    bounded pages with a documented sort order

SearchOrders does not guarantee:
    immediate visibility after ConfirmOrder
    existence proof from a missing search result
    transactional consistency with Inventory
~~~

Negative guarantees prevent other services from misusing a read model.

### 3.2. Distinguishing business results from infrastructure results

`OUT_OF_STOCK` is a business rejection. `PERMISSION_DENIED` is access control. `RETRYABLE_UNAVAILABLE` is a transient condition. `UNKNOWN_COMMIT` means the client has not verified the outcome—it does **not** mean the server rolled back.

### 3.3. Abstractions do not invent invariants

A `transferMoney()` method does not make two Account updates atomic if the backend only supports single-document writes. Either the adapter uses a capable primitive or the application needs a different workflow/transaction architecture.

## 4. Matrix of Guarantees to Align Before Writing Interfaces

| Contract dimension | Mandatory question |
|---|---|
| Identity | Is the entity ID unique per tenant/partition? |
| Authorization | From which trusted context does tenant scope come? |
| Atomicity | One item, one document, a logical partition, or multiple shards? |
| Isolation | Snapshot, serializable, or single-key conditional only? |
| Conditional update | Are CAS/version/ETag/predicates checked at commit? |
| ACK/durability | Success implies survival across which failures? |
| Read consistency | Strong, session, eventual, and within what scope? |
| Idempotency | Where is the stable `commandId` stored and checked? |
| Ambiguous results | How are timeouts after commit handled? |
| Secondary indexes | Synchronous or eventually updated? |
| Pagination | What snapshot or cross-shard semantics does the token carry? |
| Query access | Is a partition key required; is fan-out bounded? |
| Expiry/delete | Does TTL delete immediately or in the background; how do tombstones work? |
| CDC/events | Per-partition order, at-least-once, and replay capability? |
| Multi-region | Single or multiple writers, and what conflict rules apply? |
| Schema evolution | How are older-version documents read? |
| Capacity | Hot keys, rate limits, throttling, and retry hints? |

### 4.1. Do not use `supportsTransactions=true` without scope

Better:

~~~text
atomicity:
    scope = SINGLE_LOGICAL_PARTITION
    maxOperations = documented API limit
    crossRegionCommit = NOT_SUPPORTED
~~~

These values are examples; derive them from the actual version, API, and topology.

### 4.2. Capabilities must bind to use cases

A backend may support transactions across a few items while not supporting merging ten million documents. A system may have strong single-key consistency while secondary indexes are eventual. Never infer from the label "transactional database" that every query or operation shares identical guarantees.

### 4.3. Fail fast when the backend falls short

If `ConfirmOrder` requires writing Order and Outbox atomically while an adapter only issues two independent writes, the system must reject that configuration/capability or change the data model. Never return `COMMITTED` under a false promise.

## 5. An Intent-Driven Port: Reserving Inventory

Java 17+ model:

~~~java
public record ReserveStockCommand(
    String commandId,
    String tenantId,
    String sku,
    long quantity,
    String orderId
) {}

public record ReservationReceipt(
    String reservationId,
    String sku,
    long reservedQuantity,
    long inventoryVersion
) {}

public sealed interface ReserveStockResult
    permits ReserveStockResult.Committed,
            ReserveStockResult.Rejected,
            ReserveStockResult.Pending {

    record Committed(ReservationReceipt receipt)
        implements ReserveStockResult {}

    record Rejected(String businessCode)
        implements ReserveStockResult {}

    record Pending(String commandId)
        implements ReserveStockResult {}
}

public interface InventoryReservationPort {
    ReserveStockResult reserve(ReserveStockCommand command);

    ReserveStockResult resolveByCommandId(
        String tenantId, String commandId
    );
}
~~~

This is an application-owned interface; it exposes no native classes or partitioner key-construction details.

### 5.1. Document the semantic contract alongside the interface

~~~text
reserve(cmd):
    Preconditions:
      - caller is authorized for tenant
      - quantity > 0, valid sku/orderId

    Guarantees:
      - reservation cannot exceed available authority
      - same (tenantId, commandId) and same immutable payload
        cannot reserve stock twice
      - a COMMITTED receipt is durable according to deployment contract

    Outcomes:
      COMMITTED: reservation is confirmed
      REJECTED: command did not reserve under specified reason
      PENDING: system cannot yet confirm final outcome

    Reusing same commandId with different payload:
      reject as idempotency mismatch
~~~

### 5.2. `Pending` differs from business rejection

If the server committed but the response was lost, the application does not yet know the outcome. Returning `REJECTED` can prompt the user to issue a new command and reserve stock twice. `Pending` enables reconciliation via the stable `commandId`.

### 5.3. Idempotency does not come from naming a field

The adapter must enforce `commandId` together with the mutation inside an atomic boundary or equivalent protocol. Decrementing stock and then writing a `processed-command` record separately still allows double reservation if a crash occurs between the two steps.

### 5.4. Domain results do not replace diagnostic data

`ReserveStockResult` suffices for business flow; `requestId`, error labels, retries, and partition IDs still belong in the adapter's structured telemetry rather than stuffed into domain codes.

## 6. Application Services Depend on Ports, Not SDKs

~~~java
public final class ReserveStockService {
    private final InventoryReservationPort port;

    public ReserveStockService(InventoryReservationPort port) {
        this.port = port;
    }

    public ReserveStockResult execute(ReserveStockCommand command) {
        if (command.commandId() == null
                || command.commandId().isBlank()) {
            return new ReserveStockResult.Rejected("INVALID_COMMAND_ID");
        }
        if (command.quantity() <= 0) {
            return new ReserveStockResult.Rejected("INVALID_QUANTITY");
        }

        ReserveStockResult result = port.reserve(command);
        if (result instanceof ReserveStockResult.Pending) {
            return port.resolveByCommandId(
                command.tenantId(), command.commandId()
            );
        }
        return result;
    }
}
~~~

**Example limitations:** The service does not yet authenticate tenant/principal, nor does it include end-to-end deadlines, telemetry, or durable pending reconciliation. `resolveByCommandId` may continue returning `Pending`. Production code must connect to authorization and durable workflows rather than treating a single lookup as a guaranteed resolution.

### 6.1. Never `get` then `decrement` outside an atomic boundary

~~~text
Client A reads stock=2.
Client B reads stock=2.
A reserves 2.
B also reserves 2.
~~~

If the adapter performs separate read-then-write steps, both can oversell. The authoritative source must evaluate the condition and perform the mutation atomically, or use an escrow/ownership protocol.

### 6.2. Same key with different payload

`commandId=C1, quantity=2` and `commandId=C1, quantity=5` are not the same intent. The dedup store must record a payload fingerprint / canonical intent and reject mismatches.

## 7. Avoid `GenericRepository<T>` That Overpromises

~~~java
interface GenericRepository<T> {
    T findById(String id);
    void save(T item);
    void delete(String id);
    java.util.List<T> findAll();
    void saveAll(java.util.List<T> items);
}
~~~

The signature looks portable, yet `findAll()` may scan the whole cluster; `saveAll()` may be a bulk write with partial success; `save()` may upsert or overwrite without CAS; `delete()` may leave tombstones or rely on background TTL.

### 7.1. Questions the interface leaves unanswered

- Which partition/tenant scope does the ID carry?
- At what durability level is a single write ACKed?
- Is `saveAll` all-or-nothing or item-by-item?
- Can reads hit a lagging follower?
- Are lost-update guards and unique constraints enforced?
- Do two calls participate in the same transaction manager?

### 7.2. Bad abstractions are often "patched" with flags

~~~java
save(entity, upsert, majority, requireFsync,
     transactional, ignoreConflict, strongRead);
~~~

These flags create baffling combinations, some meaningless on the backend. Use-case operations and capability-specific ports are far cleaner.

### 7.3. Ports scoped by aggregate/intent are more accurate

~~~text
OrderCommandPort.confirmIfPending(command)
InventoryPort.reserve(command)
OrderQueryPort.search(criteria)
SessionStore.invalidate(sessionId)
~~~

They describe the behavior callers need and let adapters pick valid primitives.

### 7.4. When generic CRUD is enough

For small configuration datasets, simple single-owner use cases, or bounded read-only datasets, a generic repository remains reasonable. Avoid building heavy frameworks when there are no hard invariants; just do not reuse that same abstraction for ledgers, inventory, and multi-shard workflows.

## 8. Set Boundaries by Aggregate and Transaction Scope

An Order has:

~~~text
Order header
Order lines
Status transitions
OrderOutboxIntent
~~~

If status, lines, and intent must remain consistent, place them in the same aggregate/transaction scope or implement transactions per contract.

### 8.1. Repository is not synonymous with table

An Order aggregate might live in one document, a group of items in one partition, or a few collections inside a supported transaction. `OrderRepository` is a domain boundary, not a wrapper over an `orders` collection.

### 8.2. Multi-shard transactions are a distinct capability

If Inventory lives on shard X and Order on shard Y, two independent commits do not create an atomic checkout. Use a product-supported distributed transaction or a workflow/saga with explicit states and compensation.

### 8.3. `@Transactional` is not a magic spell

Framework annotations only apply according to the actual transaction manager, driver, backend, and propagation rules. Two adapters pointing at two different databases do not join the same ACID transaction just by sharing one method.

### 8.4. Isolation differs from durability

A majority durable ACK does not automatically prevent write skew; snapshot isolation is not automatically serializable. Contracts must state which invariants need protection and which primitives enforce them.

### 8.5. Never hide transaction downgrades

An adapter that does not support atomic Order+Outbox must not silently replace it with two independent writes while still reporting `COMMITTED` under the stated contract.

## 9. Conditional Writes and Optimistic Concurrency

A proper update evaluates version or business predicates at commit:

~~~text
IF Order.id=O-100
   AND tenantId=T1
   AND status=PENDING
   AND version=7
THEN
    status=CONFIRMED
    version=8
ELSE
    no mutation; report condition not met
~~~

### 9.1. Do not split read and write

~~~java
Order order = port.load(id);
if (order.status().equals("PENDING")) {
    port.save(order.withStatus("CONFIRMED"));
}
~~~

Two requests can pass the `if` concurrently. The interface should expose `confirmIfPending`, `saveIfVersion`, or a conflict-protected transaction.

### 9.2. Distinguish CAS failure outcomes

A native update returning `matchedCount=0` could mean not-found, wrong tenant, stale version, or a failed state predicate. The adapter must not guess blindly; return a clear outcome or use an appropriately authorized authoritative read to classify it.

### 9.3. Retrying a conflict is not blind overwriting

If `expectedVersion=7` is stale, the service may read 8, recompute the business decision, and try `expectedVersion=8` if still valid. Never strip the `If-Match`/version condition just to force the operation to succeed.

### 9.4. Entity version is not cluster-wide causal ordering

A scalar version works well with a single authority / OCC; two independent regions can both produce `version=8` during a partition. When multi-writer is permitted, the contract must specify conflict resolution and causal semantics.

## 10. MongoDB Adapter: A Conditional Implementation Example

Document:

~~~json
{
  "_id": "T1/SKU-A",
  "tenantId": "T1",
  "sku": "SKU-A",
  "available": 10,
  "version": 7
}
~~~

Conceptual atomic conditional mutation:

~~~javascript
db.inventory.updateOne(
  {
    _id: "T1/SKU-A",
    tenantId: "T1",
    available: { $gte: 2 },
    version: 7
  },
  {
    $inc: { available: -2, version: 1 }
  }
);
~~~

### 10.1. What it protects

Because MongoDB's API executes condition + update atomically on a single document, two concurrent requests carrying the same expected version cannot both succeed as blind writes would.

### 10.2. What it does not yet protect

The snippet does not record `processedCommandId` together with the mutation, so **it is not idempotent if the ACK is lost and the request is retried**. If the port promises idempotency, the adapter must use a transaction with a dedup record or an atomic document/protocol pattern with proper retention.

### 10.3. Read concern and write concern

`w:1`/majority, journaling, read preferences, and transaction commit concerns are product knobs that must map accurately to the deployment contract. An adapter must not claim a local ACK protects committed history across all failovers.

### 10.4. Error mapping

Duplicate keys, write conflicts, network ambiguity, and permission denials should not collapse into a single `DatabaseFailed` exception. Map them to meaningful domain/infrastructure outcomes and keep native details in diagnostics.

## 11. DynamoDB Adapter: Key-Based Access and Conditions

An item:

~~~text
PK=TENANT#T1
SK=INVENTORY#SKU-A
available=10
version=7
~~~

Conceptual update expression:

~~~text
SET available = available - :qty,
    version = version + :one
CONDITION available >= :qty AND version = :expected
~~~

This is intent pseudocode, not a complete SDK request; real implementations require expression attribute names, initialization, and exact API data types.

### 11.1. Do not "hide" the partition key so thoroughly that routing breaks

The domain knows `tenantId` and `sku`; the adapter builds PK/SK. If a query lacks the required access key, the port must state the restriction or use another read model rather than silently falling back to a full-table scan.

### 11.2. Deduplication records and transactions

Within supported API limits, a transactional write can update Inventory and conditionally create a `ProcessedCommand`. You must test **atomicity, payload mismatches, retries, and unknown outcomes**—not just the happy path.

### 11.3. GSIs have separate consistency

Reading via an eventually consistent GSI is unsuitable for enforcing business quotas at write time. When strong preconditions are needed, use the authoritative item or transaction path.

### 11.4. Cross-region semantics differ

Regional success is not automatically a global linearizable commit. Switching a deployment to Global Tables / multi-writer requires re-evaluating conflict, replication, and transaction guarantees—not merely changing an endpoint.

## 12. Cosmos DB, Cassandra/ScyllaDB, and Redis

### 12.1. Cosmos DB for NoSQL

ETags plus conditional `If-Match` enable per-item OCC; transactional batches and stored procedures are scoped to a single logical partition per API rules. An adapter must not promise atomicity across Order and Outbox on two different full partition keys without a genuinely supporting primitive.

### 12.2. Cassandra/ScyllaDB

Partition keys and clustering keys dictate access patterns and co-located data. Normal writes have consistency levels distinct from LWT/conditional CQL. A `saveIfVersion` port must use an appropriate atomic conditional mechanism rather than turning `SELECT` then `UPDATE` into fake CAS.

### 12.3. Redis

Individual commands/scripts are atomic on the primary, yet primary–replica replication/promotion carries its own durability and failover semantics. If the abstraction promises never to lose a confirmed reservation on primary loss, verify the backend actually satisfies that under failure rather than only testing script atomicity on a healthy single node.

### 12.4. Sharing a port does not force every vendor to behave identically

A Redis cache adapter may fit `CachePort`; Cassandra fits time-series access patterns; MongoDB fits document aggregates; multiple systems can coexist in one architecture with clear roles.

### 12.5. Do not infer guarantees from product labels

"Document," "wide-column," "managed," "quorum," and "supports transactions" are insufficient descriptions. Verify contracts against the exact API, version, configuration, topology, and fault model.

## 13. Read Consistency: Source of Truth Differs from Search and Cache

A system has:

~~~text
Order source database
    -> CDC/outbox
    -> Search index
    -> Cache
~~~

After `ConfirmOrder` commits, search may still reflect `PENDING`.

### 13.1. Define two distinct read ports

~~~java
public interface OrderAuthoritativeReadPort {
    OrderState getForDecision(
        String authorizedTenantId,
        String orderId
    );
}

public interface OrderSearchPort {
    OrderSearchPage search(OrderSearchCriteria criteria);
}
~~~

The first port serves business decisions and reconciliation; the second serves search experiences with documented projection lag.

### 13.2. Do not funnel every read path into `findById`

A single generic method blinds services to whether data came from a leader, follower, GSI, cache, or search index. That is **hiding the wrong semantics**.

### 13.3. Session / read-your-writes

If a user just wrote data and the subsequent GET must see their own write, the application may need session context, causal tokens, or a backend-supported authoritative read mode. Never assume "same user" automatically grants database session consistency.

### 13.4. Strong reads do not mean cross-shard transactions

A linearizable point read still does not yield an atomic snapshot across two aggregates. Ports must declare both consistency and transaction scope accurately.

### 13.5. Do not treat absence in search as proof

If search has not indexed an Order yet, do not recreate the Order or conclude the source write failed. Reconcile against the source using the proper read mode.

## 14. Bounded Query Ports: Do Not Expose an Unbounded Query DSL

A contract:

~~~java
public record OrderSearchCriteria(
    String authorizedTenantId,
    String status,
    long fromEpochMillis,
    long toEpochMillis,
    int limit,
    String pageToken
) {}

public record OrderSummary(
    String orderId,
    String status,
    long createdAtEpochMillis
) {}

public record OrderSearchPage(
    java.util.List<OrderSummary> items,
    String nextPageToken,
    Long projectionAsOfEpochMillis
) {}

public interface OrderSearchPort {
    OrderSearchPage search(OrderSearchCriteria criteria);
}
~~~

### 14.1. Limits, sorting, and access patterns

`limit` should be capped; time ranges bounded; sort keys need tie-breakers (e.g., `createdAt` + `orderId`). If a query lacks a partition/index key, the adapter could scatter/gather across the cluster; the contract must constrain workloads or prescribe a dedicated read model.

### 14.2. Opaque page tokens

Tokens may hold native continuation tokens, shard positions, last sort keys, or snapshot generations. Callers **must not** parse or fabricate tokens; they simply pass them back within the same query scope.

### 14.3. Bind tokens to identity

Never allow a page token from tenant `T1` to resume a query in `T2`. Bind tokens to filters, sort order, tenant, schema/routing epoch, and expiration as appropriate.

### 14.4. Pagination consistency

If inserts or deletes occur while paging, the backend may offer snapshot consistency or only best-effort ordering. Never promise a clean point-in-time snapshot if the adapter lacks a mechanism for it.

### 14.5. Fan-out and tail latency

A whale tenant spans 64 buckets; listing newest Orders may require querying 64 buckets and performing a k-way merge. The adapter must cap concurrency, deadlines, and cost. Naming a method `search` does not authorize unbounded full scans.

## 15. Domain Models, DTOs, and Persistence Documents

An anti-pattern:

~~~java
@Document("orders")
public class Order {
    @Id public String id;
    @Indexed public String tenantId;
    public String status;
}
~~~

One class acts as API DTO, domain entity, and persistence schema. Over time, every caller couples to database annotations, field names, and schema migrations.

### 15.1. Each representation has its own responsibility

~~~text
HTTP Request DTO
    -> Application Command
    -> Domain Aggregate/Value Objects
    -> Persistence Document or Row
~~~

You do not need an explosion of classes for trivial data, yet for core entities, separating mappings protects invariants and reduces SDK coupling.

### 15.2. Persistence fields may exist purely for indexing

Documents store `tenantBucket`, `ttlEpoch`, `sortKey`, `schemaVersion`, `searchTokens`. The Order domain model does not need to understand hashing or indexing strategies to decide state transitions.

### 15.3. Conversions can corrupt data

`Decimal128`, JSON numbers, DynamoDB number strings, CQL timestamps, and binary types differ in precision and limits. Money should not silently convert to `double`; timestamps need explicit timezone/precision; Unicode normalization and null/missing semantics must be consistent.

### 15.4. Mapping failures are not "not found"

If a document exists but fails to decode under a new schema version, the adapter must classify it as a schema/config error and alert operations—never return `Optional.empty()` and trick the service into creating a duplicate entity.

## 16. Managing Schema Evolution

A v1 record:

~~~json
{"schemaVersion":1,"orderId":"O-100","total":120000}
~~~

and a v2 record:

~~~json
{
  "schemaVersion":2,
  "orderId":"O-100",
  "totalMinor":120000,
  "currency":"VND"
}
~~~

### 16.1. Readers support multiple versions or migrate

An adapter can read v1 and map to `Money` **only if v1's currency is known from data or contract**. Never guess the currency from the current deployment region and pretend it is exact.

### 16.2. Rolling deployments

Because multiple service instances may write old and new schemas concurrently, use expand–contract, compatibility tests, and versioned mappers. If an old writer performs a full replace on a v2 document, newly added fields can be wiped out.

### 16.3. Partial updates differ from full replacements

`replaceOne` of an entire document from a stale object can drop fields added by another writer. Conditional `PATCH` with CAS/version is often safer for many use cases, while watching out for cross-field invariants.

### 16.4. Changing a Java interface does not migrate data

Swapping a repository implementation from MongoDB to DynamoDB does not move historical records, indexes, tombstones, or CDC checkpoints. Migration is a separate engineering workflow.

## 17. Identity, Tenant Isolation, and Routing

In multi-tenancy:

~~~text
Entity identity = (tenantId, entityType, entityId)
~~~

`O-100` can exist in two tenants. Repositories must never read or write across tenants just because of an ID lookup.

### 17.1. `tenantId` comes from an authenticated context

A user can send `/tenants/T1/orders/O-100`, yet the service must verify the principal is authorized for `T1`. Never treat URL paths or query strings as authorization.

### 17.2. Ports should represent required context

~~~java
public record AuthorizedTenantContext(
    String tenantId,
    String principalId
) {}
~~~

This is an illustrative type; **passing a type does not enforce authorization by itself**. Authorization must be enforced along read/write paths and within the exact resource scope.

### 17.3. Cache keys must never omit tenant

`cache.get(orderId)` can leak data if two tenants share an ID. Scope cache entries and tokens by tenant, permissions, and serialization version as appropriate.

### 17.4. Tenant placement can change

A whale tenant moves from a shared cluster to a dedicated cluster. Adapters can consult a tenant directory returning cluster, region, and routing epoch; the domain sees only a logical tenant ID, while authority and residency contracts remain explicit.

### 17.5. Fencing when changing owners

A stale router cache may keep pointing to the old source. The data plane needs epoch/ownership validation to reject stale writers; routing cache TTLs are not strong enough fencing.

### 17.6. Data residency

Do not automatically fail over into a disallowed region just because the adapter abstracts cluster addresses. Region constraints belong in deployment/security policies and must be tested.

## 18. Distributed Failures: Commit Outcomes Must Be Modeled

Example:

~~~mermaid
sequenceDiagram
    participant APP as Application
    participant DB as NoSQL Authority
    APP->>DB: Reserve(commandId=C100)
    DB->>DB: Commit mutation + dedupe
    DB--xAPP: Success response lost
    Note over APP: Timeout, outcome unknown
    APP->>DB: ResolveByCommandId(C100)
    DB-->>APP: Previously committed receipt
~~~

No transport API tells a client reliably at which step a response was lost purely from a `SocketException`.

### 18.1. Knowing a commit differs from not knowing

~~~text
KNOWN_COMMITTED
KNOWN_REJECTED_OR_ABORTED
UNKNOWN_OUTCOME
~~~

`UNKNOWN` represents **client-side ignorance**; the database may have committed long ago.

### 18.2. Safe retries must preserve identity

`commandId` must remain stable across retries, and the authority must record and query outcomes by that ID. Generating a fresh UUID on every retry turns one intent into multiple mutations.

### 18.3. Never use an eventual index to verify absence

A read model not yet showing `commandId` does not prove the intent failed to commit. Query the authoritative source per its consistency contract or hold workflow state as `Pending`.

### 18.4. Timeouts do not automatically cancel server operations

A client canceling an HTTP call after a deadline does not guarantee the database transaction rolled back. If the backend may still complete, the application must store enough state to reconcile.

### 18.5. Retention of deduplication metadata

If the command registry expires via TTL after 1 hour while clients can retry after 24 hours, the same `commandId` could be accepted again. Define a documented idempotency window, reject overly stale commands, or keep a durable ledger.

## 19. Normalizing Errors Without Erasing Root Causes

An internal application error taxonomy:

~~~java
public enum DataFailureKind {
    INVALID_INPUT,
    NOT_AUTHORIZED,
    BUSINESS_PRECONDITION,
    VERSION_CONFLICT,
    TRANSIENT_TOPOLOGY,
    THROTTLED,
    TRANSACTION_ABORTED,
    UNKNOWN_COMMIT,
    UNSUPPORTED_CAPABILITY,
    STORAGE_CONFIGURATION
}
~~~

### 19.1. Categorize to choose the right action

| Failure | Typical action |
|---|---|
| `INVALID_INPUT` | Fix payload/schema |
| `NOT_AUTHORIZED` | Stop, verify valid permissions |
| `BUSINESS_PRECONDITION` | Return meaningful rejection |
| `VERSION_CONFLICT` | Re-read/revalidate or report conflict |
| `TRANSIENT_TOPOLOGY` | Refresh route, bounded retry when safe |
| `THROTTLED` | Respect retry hints, backoff/jitter |
| `TRANSACTION_ABORTED` | Retry whole transaction if protocol permits |
| `UNKNOWN_COMMIT` | Resolve `commandId`, do not blindly retry |
| `UNSUPPORTED_CAPABILITY` | Fail fast / change configuration |
| `STORAGE_CONFIGURATION` | Alert operations, do not infinite-loop |

### 19.2. HTTP/gRPC/vendor codes are only input evidence

`409` can mean duplicate, CAS conflict, or business rule violation. `429` means throttling that may persist for a long time. `504` after a mutation may mask a successful commit. Classifiers must not hardcode `retry=true` from a single status code.

### 19.3. Transaction abort differs from unknown commit

If the API confirms an attempt aborted, the entire **read–validate–write unit** can be retried. If a commit response was lost, follow the SDK's commit retry/resolution protocol and reconcile rather than assuming abort.

### 19.4. Keep native diagnostics in infrastructure

Error labels, request IDs, substatuses, `retry-after`, and topology versions are still needed in logs and traces. Domains only consume distinctions with business meaning; do not strip debugging metadata while mapping exceptions.

### 19.5. Never log secrets

Do not embed access tokens, full PII documents, or payment data inside exception messages just to aid retries. Choose safe IDs and structured metadata.

## 20. Retry Ownership and Total Budgets

A request passes through layers:

~~~mermaid
flowchart TD
    C["Caller"] --> GW["Gateway"]
    GW --> SVC["Application Service"]
    SVC --> REPO["Adapter"]
    REPO --> SDK["SDK auto retry"]
    SDK --> DB["NoSQL"]
~~~

If every layer retries up to three times, total attempts can **multiply** across the chain.

### 20.1. Assign who retries what

- SDK handles documented topology/transport retries.
- Adapter maps vendor errors and optional infrastructure retries when safe.
- Service retries the **whole transaction unit** on known aborts when re-reading is needed.
- Workflows handle long-lived pending/unknown outcomes via durable queues.
- Gateway/API enforces end-to-end deadlines and returns honest statuses.

### 20.2. Backoff and jitter

A pattern:

\[
d_k = \min(d_{\max},d_0\cdot 2^{k-1})
\]

Combine with random jitter so clients do not retry simultaneously when a cluster recovers. Respect server `Retry-After` headers when present and never sleep past the deadline.

### 20.3. Circuit breakers and admission control

When a shard loses quorum or a hot key throttles persistently, adding retries only worsens overload. Use rate limits, concurrency caps, circuit breakers, and retry budgets—especially in multi-tenant SaaS.

### 20.4. Never retry external side effects inside transaction callbacks

Some SDKs automatically re-run transaction callbacks. If a callback calls a payment gateway or sends an email, that side effect can run multiple times. Persist an outbox/intent atomically and execute external effects idempotently afterward.

## 21. TTL, Delete, and Lifecycle Are Not Identical Operations

`delete()` might mean hard delete, logical tombstone, soft delete, or a background erasure request.

### 21.1. TTL cleanup differs from expiry policy

A token expiring at 12:00 may remain physically stored at 12:05 because the TTL daemon runs asynchronously. Authentication must check `expiresAt` on the request path; TTL only reclaims storage.

### 21.2. Tombstones prevent resurrection

In replication, if a record is deleted on one replica while an older copy sits on an offline replica, missing delete markers can resurrect the record during sync. Ports need explicit lifecycle semantics rather than blindly calling native delete.

### 21.3. Privacy erasure

Erasing user data may require deleting from caches, search, backups, CDC/object storage, and older versions according to retention and legal-hold policies. A `repository.deleteById` call does not prove erasure compliance is complete.

### 21.4. Distinct domain operations

~~~text
DeactivateCustomer -> business state transition.
EraseCustomerData  -> compliance/lifecycle workflow.
DeleteCacheEntry   -> best-effort cache invalidation.
~~~

Do not lump all three under one vague semantic contract.

## 22. `CachePort` Should Stay Separate from `SourceOfTruthPort`

Caches cut latency and cost, yet a **cache miss** never implies an entity does not exist.

### 22.1. Cache-aside

~~~text
read cache
    if hit and freshness acceptable: return
    if miss: read authoritative source
    populate cache according to TTL/invalidation policy
~~~

### 22.2. Negative caching

Caching "not found" too long can hide a newly created entity. Use bounded TTL/invalidation and distinguish authoritative absence from projection lag.

### 22.3. Stale-while-revalidate has specific boundaries

Catalog UIs can tolerate stale data; Inventory reservation must never rely on stale `available` counts to return `RESERVED`. Separate the ports and consistency policies.

### 22.4. Cache invalidation can fail

The source commits first while CDC/event invalidation lags. If a caller requires a strong read, bypass/validate the cache or take the authoritative path. Never silently downgrade guarantees for speed.

## 23. Outbox, Events, and CDC Are Separate Contracts

A business action:

~~~text
Update Order status=CONFIRMED.
Publish OrderConfirmed event.
~~~

Calling the database and then the broker sequentially leaves a failure window: the DB commits while publish fails, or the event goes out before the transaction completes.

### 23.1. Transactional outbox

When Order + Outbox intent share a supported atomic transaction scope, the application ensures event intent cannot be lost relative to Order state. Publishers deliver asynchronously and consumers deduplicate by `eventId`.

### 23.2. Never label two separate writes atomic

If the backend lacks a shared transaction, design a saga, durable intent, or CDC mechanism. Grouping two calls inside `OrderRepository.confirm()` does not change storage semantics.

### 23.3. Native CDC events are not integration event schemas

Do not let downstream services import `MongoChangeStreamDocument` or native DynamoDB stream types to interpret Orders. The adapter/integration layer translates them into **domain events** with schema versions, stable `eventId`, `aggregateId`/version, and documented meaning.

### 23.4. Ordering scope

CDC is typically ordered within a single partition/stream, not globally ordered across all shards. Consumer contracts must state ordering, replay, and retry semantics clearly.

### 23.5. At-least-once effects

Publishers can redeliver after a lost ACK. Consumers require idempotency, dedup retention, checkpoints, and reconciliation; do not assume exactly-once external side effects.

## 24. Bulk Writes Must Distinguish Partial Success from Transactions

An import API for 10,000 records may return:

~~~json
{
  "batchId":"import-42",
  "items":[
    {"itemId":"r1","state":"COMMITTED"},
    {"itemId":"r2","state":"THROTTLED"},
    {"itemId":"r3","state":"INVALID_INPUT"},
    {"itemId":"r4","state":"UNKNOWN"}
  ]
}
~~~

### 24.1. `saveAll()` is not necessarily all-or-nothing

Some APIs support transactional batches within strict bounds; others return per-item results. Ports must invoke the right operation or expose per-item outcomes.

### 24.2. Retry per item according to status

Do not rewrite `r1`; back off boundedly on `r2`; fix input for `r3`; reconcile `r4` by stable ID. Retrying the whole batch with new IDs can duplicate data.

### 24.3. Durable checkpoints

An import worker needs `importId`, per-item outcomes, dedup keys, and checkpoints to resume after crashes. Adapters should not swallow partial outcomes and return only a boolean.

### 24.4. Ordering

Bulk APIs may execute in parallel and out of order. If multiple updates touch the same aggregate, enforce version/sequence guards instead of relying on list position.

## 25. Schema and API Evolution of Ports

Changing:

~~~java
void save(Order order);
~~~

to:

~~~java
SaveOrderResult saveIfVersion(
    Order order, long expectedVersion
);
~~~

is a semantic change, not just adding a parameter.

### 25.1. Older clients must adapt

Callers must handle `VERSION_CONFLICT`. Read models must expose versions within the right scope. Existing documents lacking a version need a verified migration or default policy.

### 25.2. Rolling deployments

Old and new writers can run simultaneously. If an old writer still performs blind replaces, CAS in the new service is not enough to protect data. Use feature gates, write-path migrations, or fail-closed guards.

### 25.3. SDK upgrades can also be breaking semantic changes

A driver changing retry defaults, session behavior, or exception classifications can alter business outcomes even without changing Java interfaces. Run contract/integration tests on every new version.

### 25.4. Contract versions must be governed

Switching a port/endpoint from eventual to strong reads can raise latency or unavailability; switching strong to eventual downgrades semantics. Review these as API changes, not mere infrastructure tuning.

## 26. Product Migration Is Not Just Swapping an Adapter Bean

Example: moving selected tenants from MongoDB to DynamoDB:

~~~mermaid
flowchart TD
    R["Define contract / capability"] --> M["Design target data model"]
    M --> B["Backfill snapshot with checkpoint"]
    B --> C["CDC/catch-up changes and tombstones"]
    C --> V["Reconcile keys/versions/command outcomes"]
    V --> F["Fence old writers, switch routing epoch"]
    F --> T["Run contract/failover tests on target"]
    T --> E["Retire source per retention"]
~~~

### 26.1. Access patterns may need redesign

Flexible MongoDB aggregations/filters do not map automatically to DynamoDB Queries lacking a partition key. New indexes or read models are required; abstractions reduce code coupling, yet cannot conjure nonexistent query capabilities.

### 26.2. Single source authority during migration

Write A succeeding while write B times out is a partial dual-write. Without an atomic distributed protocol, use a single authority + CDC/outbox or an idempotent workflow with explicit states.

### 26.3. Cutover requires fencing

When the directory moves `tenant T -> cluster B, epoch 18`, services caching epoch 17 must not keep writing to A. Data-plane ownership enforcement is mandatory.

### 26.4. Backfills include deletes

If a document is deleted after the snapshot without propagating its tombstone, the target can resurrect the old record. CDC checkpoints and retention must ensure delete continuity.

### 26.5. Rollbacks also require data movement

After cutover, the target accepts new writes. Flipping routing straight back to the old source risks losing them. Plan reverse catch-up/reconciliation, owner fencing, and data recovery.

### 26.6. Contract tests on both sides

Verify atomicity, ACKs, unknown outcomes, tenant isolation, pagination, schema evolution, index lag, and transaction scope; **comparing identical JSON from a single GET is nowhere near enough**.

## 27. Capability-Specific Ports Instead of "Native Features Everywhere"

Not every vendor capability must be banned. Redis sorted sets, MongoDB aggregations, DynamoDB streams, or Cassandra clustering can deliver major gains.

### 27.1. Wrap around the use case

~~~java
public interface LeaderboardReadPort {
    LeaderboardPage topPlayers(
        String tenantId, String seasonId, int limit
    );
}
~~~

A Redis adapter can use sorted sets; another adapter can use a materialized ranking. Callers know leaderboard semantics without touching `ZREVRANGE` or Redis key names.

### 27.2. Purposeful infrastructure extensions are acceptable

Admin tooling or specialized analytics sometimes need direct native SDK access in a dedicated module with bounded permissions, throughput, and ownership. Do not force every case through a generic repository if it creates costly scans or fake semantics.

### 27.3. Explicit unsupported contracts

If an adapter does not support realtime leaderboards, it should declare the capability unsupported or use a designed projection—never fall back to `findAll()` + sorting the whole database on every request.

### 27.4. Ports do not yield absolute portability

Choosing a NoSQL data model depends heavily on access patterns and partition constraints. Ports reduce the **blast radius of code changes** when switching backends, yet never eliminate data migration, indexing strategies, or performance implications.

## 28. Observability Should Not Pollute Domain Types

| Metric or trace | Goal |
|---|---|
| Operation name | `reserveStock`, `searchOrders` |
| Domain final outcome | Committed/Rejected/Pending |
| Native error class/category | On-call analysis of vendor issues |
| Retry attempts/budget | Detect retry amplification |
| Rate limits/throttling | Noisy neighbors, hot partitions |
| p95/p99 latency | Track real SLOs |
| Routing epoch/stale routes | Migration/failover health |
| Version conflicts | OCC contention |
| Pending command backlog | Unknown-commit reconciliation |
| CDC/outbox lag | Downstream projection health |
| Read consistency mode | Distinguish stale reads from data loss |
| Tenant/region distribution | Compliance and capacity |

### 28.1. Business metrics differ from backend metrics

`databaseUp=true` does not guarantee Checkout succeeds. Measure business final outcomes and end-to-end p99, not just SDK request counts.

### 28.2. Traces and command identity

One `commandId` stays stable for the intent; each HTTP attempt has its own request/trace ID. Telemetry must link them to locate the initial commit when an ACK goes missing.

### 28.3. Protect sensitive data

Never log full tokens, payment data, or PII. With millions of tenants/entities, avoid unbounded-cardinality metric labels per ID; use safe sampling, top-K, or traces per policy.

### 28.4. Preserve diagnostics across mappings

Mapping an SDK exception to an internal taxonomy does not mean discarding native request IDs, substatuses, or `retryAfter`. Store them in infrastructure diagnostic envelopes separate from public API responses.

## 29. Contract Testing Instead of Only Mocking Data Access

An in-memory fake helps test application flow, yet **cannot prove** transactions, durability, consistency, or partition correctness on real NoSQL systems.

Distinguish two layers:

1. **Application tests:** fake ports return controlled outcomes to test service logic.
2. **Adapter contract/integration tests:** the same guarantees run against the real backend or an equivalent test deployment.

### 29.1. Adapter test matrix

| Test | What to verify |
|---|---|
| Double submit stable `commandId` | No double mutation |
| Same ID, different payload | Idempotency mismatch rejected |
| Concurrent `expectedVersion` | No lost updates |
| Lost ACK after commit | `PENDING`/resolve, no second write |
| Leader failover | ACKed writes survive within fault model |
| Tenant A accessing B | Denied, no data leak |
| Stale projection | Source read keeps guarantees |
| Query page token switching tenant/filter | Rejected / no leak |
| Partial batch | Per-item outcomes |
| Slow TTL cleanup | Expiry policy still holds |
| Delete/CDC replay | No document resurrection |
| Schema v1/v2 | Mapping preserves precision/fields |
| Unsupported transaction scope | Fails closed |
| Hot partition/throttling | Backoff and budgets respected |

### 29.2. JUnit contract test skeleton

~~~java
public interface ReservationFixture {
    InventoryReservationPort port();
    void reset(String tenantId, String sku, long available);
    long authoritativeAvailable(String tenantId, String sku);
}
~~~

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

abstract class InventoryPortContractTest {
    protected abstract ReservationFixture fixture();

    @Test
    void sameCommandDoesNotDecrementTwice() {
        var f = fixture();
        f.reset("T1", "SKU-A", 10);

        var cmd = new ReserveStockCommand(
            "cmd-1", "T1", "SKU-A", 2, "O-100"
        );
        assertInstanceOf(
            ReserveStockResult.Committed.class,
            f.port().reserve(cmd)
        );
        assertInstanceOf(
            ReserveStockResult.Committed.class,
            f.port().reserve(cmd)
        );
        assertEquals(8, f.authoritativeAvailable("T1", "SKU-A"));
    }

    @Test
    void differentIntentWithSameCommandIdIsRejected() {
        var f = fixture();
        f.reset("T1", "SKU-A", 10);
        f.port().reserve(new ReserveStockCommand(
            "cmd-1", "T1", "SKU-A", 2, "O-100"
        ));
        var conflicting = f.port().reserve(
            new ReserveStockCommand(
                "cmd-1", "T1", "SKU-A", 3, "O-100"
            )
        );
        assertInstanceOf(
            ReserveStockResult.Rejected.class,
            conflicting
        );
        assertEquals(8, f.authoritativeAvailable("T1", "SKU-A"));
    }
}
~~~

`ReservationFixture` is an illustrative abstraction without an implementation, so this code is not a standalone runnable suite. Production requires integration tests for race conditions, permission/tenant scopes, unknown outcomes, and failovers.

### 29.3. Testing the happy path does not prove consistency

Two sequential requests pass on almost any database. To prove CAS, run **two concurrent writers from the same `expectedVersion`** and verify final state.

### 29.4. Fault injection and commit ambiguity

Let the DB commit and then **drop the response**, rather than only throwing a timeout before sending the request. Verify the port returns `Pending`/resolves properly without double-reserving.

### 29.5. Quorum/region fault models

If a port promises durable ACKs across node failures, test under the matching topology and write concern. Killing a process differs from losing a host or storage domain; a single passing test does not replace formal vendor guarantees.

## 30. Case Study 1: Driver-Coupled Checkout

Initially:

~~~java
public final class CheckoutService {
    // Pseudocode: vendor-specific types leak into business service.
    private com.mongodb.client.MongoCollection<org.bson.Document> orders;

    public void confirm(String orderId) {
        org.bson.Document order = orders
            .find(new org.bson.Document("_id", orderId))
            .first();
        orders.updateOne(
            new org.bson.Document("_id", orderId),
            new org.bson.Document("$set",
                new org.bson.Document("status", "CONFIRMED"))
        );
    }
}
~~~

Issues:

- No tenant/permission verification.
- Non-atomic read–then–write.
- No status or `expectedVersion` check.
- No idempotency for command retries.
- No outbox intent or transaction scope.
- Service imports MongoDB classes directly.

### 30.1. Replacement approach

~~~text
CheckoutApplicationService
    receives authorized tenant and ConfirmOrder command
    calls OrderConfirmationPort.confirm(command)
    handles Committed, Rejected, Pending

MongoOrderConfirmationAdapter
    maps tenant/order identity to shard key
    issues atomic condition/transaction as needed
    enforces dedupe and outbox contract
    translates vendor errors and diagnostics
~~~

### 30.2. Practical benefits

The checkout use case is independent of collection names and SDKs. When a whale tenant moves to another backend, the service preserves its business contract **if** the new adapter genuinely meets the requirements.

### 30.3. What the abstraction does not do

It does not move data, fix indexes, or conjure transaction capabilities on the new backend. Migration and topology design remain separate engineering projects.

## 31. Case Study 2: Search Misused as Authority

Source Order committed version 8 while the search index only processed version 7. A service called a generic `repository.findById()`; the implementation quietly switched to search for speed. It did not find the new Order, assumed the Order did not exist, and created a duplicate.

### 31.1. Contract breach

The port failed to distinguish **authoritative reads** from **eventual projection reads**. A performance optimization silently altered correctness guarantees.

### 31.2. Architectural fix

~~~text
OrderAuthoritativeReadPort:
    for decisions and command outcome reconciliation

OrderSearchPort:
    for UI discovery; eventual, with lag/asOf

OrderCommandPort:
    for versioned mutation/idempotency
~~~

### 31.3. Test evidence required

Inject projection lag; `ConfirmOrder` must never rely on search absence. Search may return stale data per contract; the authoritative decision path must uphold invariants.

## 32. Case Study 3: Moving a Counter to Redis Changes Durability

An application had `CounterPort.increment()`, previously backed by a DB with durable replicated ACKs within its defined fault model. It later switched to a Redis primary–replica adapter for speed without changing the interface. When the primary ACKed locally and died before replicating, counters were lost on promotion depending on configuration.

### 32.1. Same signature, different guarantees

`long increment(String key)` says nothing about which crashes or failovers writes survive. This is a **semantic breaking change** even though the Java code compiles.

### 32.2. Assigning roles by domain

If the counter can be replayed from a durable event stream or serves purely telemetry, Redis may fit. If the counter is a balance or strict quota, use an authoritative ledger/conditional operation with the matching durability contract.

### 32.3. Retries do not solve it automatically

After a network timeout, retrying `INCR` can increment twice if the first command committed; if failover lost the write, retrying creates a divergent history. You need stable command identity, authoritative outcome resolution, and a failure-model review.

## 33. Common Anti-Patterns

### "Having an interface means backend-agnostic"

Not if the interface exposes native SDK types or makes false implicit promises.

### "Hide all consistency so the domain stays simple"

If callers do not know a read is eventual, they may use stale data for critical decisions.

### "`saveAll()` is atomic by default"

False across many bulk APIs; require explicit transaction scopes or per-item results.

### "`findAll()` works at any scale"

Risks full scans, fan-out, and unbounded cost.

### "`save()` is a safe upsert by default"

Upserts can create unintended records or overwrite unread state.

### "On CAS conflict, drop the version and write again"

Causes lost updates from other writers and breaks invariants.

### "`@Transactional` works across every NoSQL system"

Not unless the transaction manager and operation scope genuinely support it.

### "Timeout means not written"

The server may have committed and lost the ACK.

### "Having `commandId` in the request is enough for idempotency"

The server must record/deduplicate atomically with the mutation or equivalent protocol.

### "SDK retry equals business exactly-once"

No. Side effects outside the DB and command semantics can still duplicate.

### "Cache miss means entity not found"

No; distinguish the authoritative source from caches and projections.

### "TTL is an exact deletion schedule"

TTL cleanup can lag; enforce business expiry explicitly.

### "A native transaction always spans partitions"

Scope depends on backend/API; never assume from the name.

### "Same `tenantId` means same shard/transaction"

No. A whale tenant can span multiple buckets/partitions.

### "Switching databases is just changing the connection string"

No. Data models, indexes, backfills, CDC, and cutover all require work.

### "Dual-writing two databases is a transaction"

No. Partial success and ambiguous outcomes can occur.

### "Using a versionless read model to check uniqueness"

An eventual index cannot replace an authoritative uniqueness guard.

### "Domain events are raw change-stream payloads"

That locks consumers to vendor schemas and may lack business semantics.

### "An adapter passing unit tests is correct"

No. Atomicity, concurrent writes, failover, stale reads, and durability need integration and fault tests.

### "Hide every native feature for maximum portability"

Sacrifices NoSQL strengths and invites dangerous full-scan fallbacks. Use deliberate coupling inside an extension layer.

## 34. Checklist for Designing the Data Access Layer

1. **Define use cases:** which commands/queries need interfaces?
2. **Record identity:** tenant, aggregate, `commandId`, and version scope.
3. **Define success:** at what ACK boundary and under which fault model?
4. **Define known rejects and unknown outcomes:** never collapse everything into `false`.
5. **Specify atomicity:** document/item/partition/multi-shard/region.
6. **Specify isolation:** serializable, snapshot, CAS, or domain guard.
7. **Pick read guarantees:** authoritative/session/eventual.
8. **Specify index/query shapes:** partition keys, max pages, ordering, fan-out.
9. **Deduplicate intent:** stable command IDs, same-key-different-payload policy.
10. **Assign retry ownership:** SDK, adapter, service, workflow.
11. **Enforce deadlines/backoff:** prevent retry amplification.
12. **Separate DTO/domain/persistence mappings** when schemas evolve.
13. **Enforce tenant authorization on every path:** read/write/cache/batch.
14. **Define TTL/delete/retention:** never treat physical cleanup as business state.
15. **Separate source from search/cache:** projection lag must not break invariants.
16. **Outbox/events:** ordering, delivery semantics, idempotent consumers.
17. **Capability validation:** fail fast when backends lack required features.
18. **Contract tests:** concurrent CAS, ambiguous outcomes, idempotency.
19. **Resilience tests:** quorum loss, failover, throttling, stale routing.
20. **Migration runbooks:** backfill, CDC, fencing, epochs, reconciliation.
21. **Observability:** business outcomes, version conflicts, native diagnostics.
22. **Document deliberate coupling:** keep native features inside clear ownership boundaries.

### 34.1. Contract template for design reviews

~~~yaml
port: InventoryReservationPort
intent: "reserve quantity of SKU for an order"

identity:
  tenant: "authorized tenant scope"
  entity: "InventoryItem"
  commandId: "stable across retries"

correctness:
  businessGuard: "available >= requested quantity"
  atomicityScope: "<verified backend API scope>"
  isolation: "<required and supported isolation>"
  idempotency: "same tenant, commandId and immutable intent"
  mismatchedPayload: "reject"

success:
  response: "Committed with reservation receipt"
  durability: "<ACK and fault-model guarantee>"

failures:
  knownRejected: "no reservation applied"
  unknownCommit: "Pending, authoritative reconciliation"
  permissionDenied: "terminal until authorization changes"

reads:
  authoritative: "<guarantee and route>"
  search: "eventual; not for reservation decisions"

adapter:
  productVersion: "<verified vendor/version>"
  topology: "<regions, partitions, replicas>"
  capabilities: "<transaction, CAS, consistency>"

evidence:
  contractTests: "<run id>"
  failureTests: "<run id>"
  documentation: "<versioned reference>"
~~~

This template only guides reviews—it is not a verified production config. Every placeholder must be backed by evidence from the real deployment and API.

## 35. Practical Exercises

### Exercise 1 — Detecting leakage

An `OrderRepository` accepts a `Bson` filter and `ClientSession` and returns `UpdateResult`. Point out the leaked driver details, then design a `confirmIfPending` operation returning a business-meaningful result.

### Exercise 2 — Generic repositories

Explain why `saveAll()`, `findAll()`, and `save()` cannot share identical default semantics across all NoSQL systems. List risks around transactions, pagination, fan-out, and blind overwrites.

### Exercise 3 — Writing a semantic contract

Design a `ReserveStock` port with quantity guards, tenant scope, stable `commandId`, durable ACKs, `COMMITTED`/`REJECTED`/`PENDING`, and outcome lookup.

### Exercise 4 — CAS and concurrency

Two writers both read Order version 7. Write the conditional update logic and explain why two separate `get()` and `save()` calls do not prevent lost updates.

### Exercise 5 — Unknown commit

The database commits, yet the response is lost during leader failover. Design a reconciliation state machine using `commandId` and returning honest API responses.

### Exercise 6 — MongoDB

An adapter receives `matchedCount=0` from a conditional update. When is it not-found, wrong tenant, version conflict, or business predicate failure? How do you avoid leaking another tenant's data?

### Exercise 7 — DynamoDB

Design a conditional stock decrement together with a dedup record within a supported transaction scope. Classify throttling, condition failures, and post-write timeouts.

### Exercise 8 — Cosmos DB

Order and Outbox sit on two different full logical partition keys. Can two transactional batches be treated as atomically combined? If not, how must the architecture change?

### Exercise 9 — Cassandra/ScyllaDB

A service runs `SELECT version` followed by an unconditional `UPDATE`. Analyze the race and replace it with an appropriate conditional/LWT primitive, noting coordination costs.

### Exercise 10 — Redis

A `CounterPort` is migrated to Redis primary–replica. Build a table of ACK/durability/failover differences and decide which domains can accept them.

### Exercise 11 — Authoritative vs. eventual reads

Source Order is at version 8 while the search index is at version 7. Design two read ports and select the right port for dashboards, checkout, and post-command verification.

### Exercise 12 — Query contracts

Design `OrderSearchCriteria` with tenant, time range, status, limit, sort, and an opaque cursor. State max fan-out, token scoping, pagination consistency, and index requirements.

### Exercise 13 — Cache misses

A service treats an empty return from `CachePort.get()` as non-existence and creates a new record. Design cache-aside fallback, negative caching, and a strong read path.

### Exercise 14 — Multi-tenant security

`T1` and `T2` share the same `OrderId`. Design keys, authorization context, cache keys, and tests preventing cross-tenant reads.

### Exercise 15 — Idempotency collisions

Two requests share `(tenantId, commandId)` with different quantities. Describe how to canonicalize payloads, persist intents, and reject improper reuse.

### Exercise 16 — Transaction scope

Order lives on shard X and Inventory on shard Y. Why does placing both calls in one repository method not make checkout atomic? Propose a transaction coordinator or saga/escrow.

### Exercise 17 — Outbox

The database updates Order successfully while broker publishing fails. Design atomic outbox intent, publisher retries, and idempotent consumers.

### Exercise 18 — TTL

A session expires at 12:00 while TTL purges the row at 12:05. How do you ensure authorization stops on time while still leveraging TTL cleanup?

### Exercise 19 — Schema v1/v2

Document v1 uses `total`, while v2 uses `totalMinor` + `currency`. Build reader/writer mappings, rollback-safe deployments, and a policy against guessing currency.

### Exercise 20 — Partial batches

An import returns 2 committed, 1 throttled, 1 invalid, and 1 unknown. Design per-item results, checkpoints, and retries by stable ID.

### Exercise 21 — Capability registry

A backend supports single-item atomicity but not cross-partition transactions. Design capability metadata and fail-fast checks when a use case mandates atomic Order+Outbox.

### Exercise 22 — Adapter migration

Migrate a tenant from MongoDB to DynamoDB. Plan backfill, CDC, tombstones, version checks, routing epochs, fencing, verification, and failback.

### Exercise 23 — Error taxonomy

Classify 412, 429, 403, post-write timeouts, duplicate commands, and known transaction aborts into proper business outcomes and infrastructure actions; do not simply set `retry=true` for all.

### Exercise 24 — Contract testing

Design a shared test suite for two adapters covering double submits, same-key-different-payload, concurrent CAS, stale reads, tenant isolation, ACK loss, partial batches, and unsupported capabilities. State the limits of in-memory fakes.

### Exercise 25 — Architecture review

A document claims: "Just use `GenericRepository` to be database-independent; `@Transactional` always protects every write; a cache miss means not found; a timeout is a rollback; switching databases only takes changing the connection string." Rebut each claim and propose design corrections.

---

**Conclusion:** The data access layer is a **contract boundary**, not merely a wrapper renaming driver calls. It shields the domain from BSON, `AttributeValue`, CQL, native cursors, and vendor error codes, yet **must never hide** atomicity, isolation, durability, read consistency, partition scope, idempotency, TTL, and unknown commits. Ports should emerge from **business intent and aggregate invariants**; adapters should only be implemented when the underlying product genuinely has the capability to fulfill them. Query ports must separate the source of truth from search and caches, and migrations require backfills, CDC, fencing, reconciliation, and contract tests. A shared interface is only trustworthy when **both adapters uphold the declared guarantees**, including under concurrency and failure scenarios.
