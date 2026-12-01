# Conditional Updates and Checking the Current Version

A CRUD operation in NoSQL often looks simple: read a document by key, edit a few fields, then write it back. However, when multiple requests update the same record concurrently, a **read–check–write** without an atomic guarantee can cause the system to **lose updates (lost update)**, **oversell inventory**, **confirm the same order twice**, or corrupt business state.

A **conditional update** is an operation in which data is modified only if a condition on the current state still holds **at the exact moment of commit**. **Checking the current version (version check)** is a common form: the client is allowed to write only if the record has not changed since the client read it. This technique relates to **compare-and-set (CAS)** and **optimistic concurrency control (OCC)**.

Examples:

~~~text
Only modify the order if the current version is still 7.
Only decrement stock if available >= requestedQuantity.
Only transition Order to CONFIRMED if status is currently PENDING.
Only create username if canonical username does not already exist.
Only delete the document if no one edited it after the user read it.
~~~

The core point is that **the condition and the write action must be protected within the same atomic boundary of the authoritative storage system**. A separate read followed by an independent write cannot satisfy this requirement, even if both run very fast.

> **Scope note:** The MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, Cosmos DB, and HTTP examples illustrate common mechanisms. Syntax, consistency, transactions, limits, and costs depend on the specific product, version, and configuration. Pseudocode snippets are not universal syntax across all NoSQL systems.

## 1. The lost update problem

Suppose an Order document:

~~~json
{
  "tenantId": "T-10",
  "orderId": "O-100",
  "status": "DRAFT",
  "shippingAddress": "Address A",
  "coupon": null,
  "version": 7
}
~~~

Two staff members open the order at the same time:

~~~text
Time           Client A                       Client B
-----------------------------------------------------------------
T0             READ Order version=7           READ Order version=7
T1             Set shippingAddress = B        Set coupon = SALE
T2             PUT entire document version=8
T3                                            PUT entire document version=8

Final result may have coupon=SALE
but shippingAddress reverts to A.
~~~

Client B writes the entire copy it read before A made changes. A PUT command may be **atomic at the single-document level**, yet it does not stop a write based on stale state from overwriting the previous write.

### 1.1. Race between check and write

In an inventory scenario:

~~~text
available = 5

Request A: READ available=5 => enough to reserve 4
Request B: READ available=5 => enough to reserve 3
Request A: WRITE available=1
Request B: WRITE available=2
~~~

Both customers may receive a reservation success message, even though total demand is 7. The bug is not merely an incorrect final stock count—**two decisions were made based on a condition that was no longer true**.

This is the **time-of-check to time-of-use (TOCTOU)** problem. Even a tiny gap between check and action still leaves a race window.

### 1.2. Pushing the condition down to commit time

Instead of:

~~~text
current = read(key)
if current.version == 7:
    write(newValue)
~~~

the application must request a conceptual operation:

~~~text
conditionalUpdate(
    key = (T-10, O-100),
    condition = current.version == 7,
    changes = {
        shippingAddress: "Address B",
        version: 8
    }
)
~~~

If the version is already 8, the write is not applied. The client receives a condition-failed or conflict result.

~~~mermaid
flowchart TD
    A["Read record + version = 7"] --> B["Prepare intended changes"]
    B --> C["Conditional write: expectedVersion = 7"]
    C --> D{"Is current version still 7?"}
    D -->|Yes| E["Commit changes and new version"]
    D -->|No| F["Do not write, report conflict"]
    F --> G["Re-read, merge, or retry under control"]
~~~

## 2. Distinguishing closely related mechanisms

| Concept | Meaning | What it does not guarantee by itself |
|---|---|---|
| **Atomic write** | A write scope is applied all-or-nothing | Two writers will not lose updates if both read stale state |
| **Conditional update** | Writes only when current predicate holds | Invariants outside the predicate's scope |
| **Compare-and-set (CAS)** | Compares expected value/version and writes if matched | Multi-item transactions if CAS is single-item |
| **Optimistic concurrency control (OCC)** | Reads without holding long locks; detects conflicts at write time | Automatic merging of changes |
| **Pessimistic locking** | Holds access/lock to block other writers | Good latency, throughput, and availability at all loads |
| **Transaction** | Commits a group of operations within a guaranteed scope | Atomicity with external systems outside the transaction |
| **Version/revision/ETag** | Token identifying a version | Effectiveness if the backend skips checking on write |
| **Idempotency key** | Binds retries to the same intent | Protection between two distinct intents updating concurrently |

### 2.1. The optimistic concurrency cycle

1. Client reads state and version.
2. Domain layer computes changes from that state.
3. Client sends `expectedVersion` and changes.
4. Database evaluates the condition at write time.
5. On success, the system issues a new version.
6. On mismatch, the application handles the conflict.

OCC generally fits when contention is moderate. When thousands of writers edit the same item concurrently, many CAS attempts can fail and retry, worsening the hotspot.

### 2.2. Timestamps are not naturally safe versions

Some systems use an `updatedAt` field to represent the latest modification. However, timestamps have limited resolution, clocks across machines can drift, and two closely spaced writes can receive the exact same value. **Do not assume `updatedAt` is strong enough to serve as a lost-update prevention token** without proving its semantics.

Reliable versions are typically atomically incremented counters, database-issued revisions, or opaque ETags with appropriate protection scope.

## 3. Designing the version field

A document can store:

~~~json
{
  "tenantId": "T-10",
  "orderId": "O-100",
  "status": "DRAFT",
  "shippingAddress": "Address A",
  "version": 7
}
~~~

Operation:

~~~text
UPDATE Order
SET shippingAddress = "Address B",
    version = 8
WHERE tenantId = T-10
  AND orderId = O-100
  AND version = 7
~~~

This is pseudocode. The condition check and the update are executed **atomically** by the database mechanism.

### 3.1. Important contract

- Version is initialized with the record, e.g., starting at 1.
- Every change that can affect an aggregate invariant changes the version.
- Checking the version and writing state/version occur within one atomic operation.
- Clients only pass `expectedVersion` and must not bypass the check.
- APIs, background workers, consumers, and migrations all follow the same version policy or equivalent isolation.
- A policy exists for when a record is deleted and recreated with the same ID.
- Version has a stable data type and sufficiently large value range.

### 3.2. Numeric versions vs opaque tokens

When the application manages integer versions itself, a version can increment from 7 to 8. By contrast, a database-issued ETag is usually an **opaque** token; never increment it by 1 or parse its internals.

### 3.3. Shared version or per-field version?

One version for the whole Order detects every relevant change, though it also means two writers modifying independent fields can conflict. Per-field-group versions can reduce contention, yet are only safe when those groups **share no common invariant**. A coupon and shipping fee can both affect the same order total, so their versions cannot be split arbitrarily.

## 4. Outcomes of a conditional update

| Outcome | Meaning | Handling approach |
|---|---|---|
| **UPDATED** | Condition held, changes committed per DB ACK | Return new state/version |
| **VERSION_CONFLICT** | Record changed since client read | Refresh or controlled merge |
| **PRECONDITION_FAILED** | Current business state is invalid for operation | Report unmet business precondition |
| **NOT_FOUND** | No record matching the key | Do not auto-create if endpoint is update-only |
| **DUPLICATE_KEY** | Conditional create rejected | Verify idempotency or report duplicate |
| **UNKNOWN_OUTCOME** | Timeout; commit status uncertain | Reconcile by commandId |
| **RETRYABLE_FAILURE** | Throttling, transient node/network error | Bounded retry with backoff |
| **FORBIDDEN** | Unauthorized access | Do not treat as a conflict |

A filter combining `tenantId`, `orderId`, `version`, and `status` that fails to match could be due to **non-existent ID, wrong tenant, stale version, or changed status**. Do not assume every 0-matched update is a stale version.

### 4.1. Do not turn OCC into last-write-wins

If `saveIfVersion` fails and the application drops `expectedVersion` to unconditionally PUT the whole document, OCC has been defeated. Conflicts must be handled as meaningful outcomes, not errors to force-write at all costs.

## 5. MongoDB: filter alongside the update operation

An `updateOne` example:

~~~javascript
const result = await db.collection("orders").updateOne(
  {
    _id: "O-100",
    tenantId: "T-10",
    version: 7
  },
  {
    $set: {
      shippingAddress: "Address B"
    },
    $inc: {
      version: 1
    }
  }
);

if (result.matchedCount === 0) {
  // No document matched the entire filter.
  // Must distinguish not found, wrong tenant, stale version.
}
~~~

In MongoDB, a single-document update is atomic within supported scope. **The version condition must reside in the write command's filter**, not in a separate read query followed by an unconditional update.

### 5.1. Adding business state predicates

~~~javascript
const result = await db.collection("orders").updateOne(
  {
    _id: "O-100",
    tenantId: "T-10",
    version: 7,
    status: "DRAFT"
  },
  {
    $set: { status: "CONFIRMED" },
    $inc: { version: 1 }
  }
);
~~~

The command does not write if Order is no longer DRAFT. However, conditions depending on Inventory or Payment still must be verified at their own authoritative sources.

### 5.2. Upsert and OCC

If upsert is enabled on a filter containing `expectedVersion`, an existing record with a different version will fail to match and the command may attempt to insert a new record. The result depends on unique keys/indexes and may violate intent. Update-only endpoints should usually be kept distinct from create/upsert.

### 5.3. ODMs do not always manage versions uniformly

An ODM might auto-increment versions on `save`, yet not apply the same behavior to `updateOne`, `findOneAndUpdate`, or bulk writes. Always verify that the actual commands sent to the database include the condition.

### 5.4. Two updateOne calls do not form a shared transaction

If an invariant requires updating two documents together, separate per-document CAS is insufficient. You need a multi-document transaction with proper guarantees or a redesigned boundary.

## 6. DynamoDB: ConditionExpression

Amazon DynamoDB can check conditions during a single-item write:

~~~javascript
const params = {
  TableName: "Orders",
  Key: {
    PK: "TENANT#T-10",
    SK: "ORDER#O-100"
  },
  ConditionExpression: "#v = :old AND #st = :draft",
  UpdateExpression:
    "SET #address = :newAddress, #v = #v + :one",
  ExpressionAttributeNames: {
    "#v": "version",
    "#st": "status",
    "#address": "shippingAddress"
  },
  ExpressionAttributeValues: {
    ":old": 7,
    ":draft": "DRAFT",
    ":newAddress": "Address B",
    ":one": 1
  }
};
~~~

This illustrates a DocumentClient-style parameter structure. A low-level SDK may require different `AttributeValue` typing. Use the proper client and handle responses/errors per the actual API.

### 6.1. Conditional stock decrement

~~~text
Key: INVENTORY#SKU-A
Condition: available >= requestedQuantity
Update: available = available - requestedQuantity
~~~

When the condition and decrement execute atomically on the authoritative item, they prevent reserving more than `available` within that scope. Still, **retrying the same reservation after a timeout** can deduct twice unless an idempotency key/`reservationId` is safely recorded.

### 6.2. Condition failed is not throttling

Condition errors such as `ConditionalCheckFailedException` (depending on API) mean the predicate did not hold and should not be blindly retried like a network error. To retry, re-read state and re-evaluate the intent.

### 6.3. Multi-item and multi-region transactions

If an invariant spans multiple items, inspect an appropriate transaction API such as `TransactWriteItems` and its current limits. In multi-region architectures, single-region CAS does not automatically protect global invariants against writers in other regions; verify replication/conflict semantics.

## 7. Cassandra/ScyllaDB: Lightweight Transaction

Cassandra-family databases support conditional CQL statements within certain scopes, typically tied to **lightweight transactions (LWT)**:

~~~sql
CREATE TABLE order_state (
    tenant_id text,
    order_id text,
    status text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

A conditional statement:

~~~sql
UPDATE order_state
SET status = 'CONFIRMED',
    version = 8
WHERE tenant_id = 'T-10'
  AND order_id = 'O-100'
IF version = 7;
~~~

The result can include an **[applied]** field indicating whether the condition was applied.

### 7.1. LWT differs from normal timestamp-based writes

Standard writes in Cassandra/ScyllaDB can use write timestamps to reconcile versions. **Last-write-wins by timestamp does not check business invariants**, so it cannot replace LWT when a condition on current state is needed.

### 7.2. Scope and cost

LWT introduces extra coordination, latency, and contention. You cannot infer from a single-row `IF` clause that the engine supports arbitrary multi-partition transactions. Verify feature/batch capabilities, consistency levels, and benchmark under realistic workloads.

### 7.3. Timeout does not guarantee failure

If the client receives no ACK, the LWT may still have committed. Use `commandId`/idempotency or read-side state reconciliation before retrying an effectful operation.

## 8. Redis: WATCH and Lua

### 8.1. WATCH + MULTI/EXEC

~~~text
WATCH inventory:SKU-A
available = GET inventory:SKU-A

if available < requested:
    UNWATCH
    return INSUFFICIENT

MULTI
DECRBY inventory:SKU-A requested
EXEC
~~~

This is pseudocode. If the watched key changes before `EXEC`, the transaction can be aborted. The client must inspect the result and perform bounded retries. With Redis Cluster, failovers, or key expiration, review product/configuration-specific semantics and key scope.

### 8.2. Atomic scripts

~~~lua
local key = KEYS[1]
local amount = tonumber(ARGV[1])
local available = tonumber(redis.call("GET", key) or "0")

if amount == nil or amount <= 0 then
    return {err = "INVALID_AMOUNT"}
end

if available < amount then
    return 0
end

redis.call("DECRBY", key, amount)
return 1
~~~

Within Redis's supported scope, scripts execute atomically. However, this example is **not yet idempotent**: if the response is lost after decrementing, a retry can decrement again. You need a `reservationId` and result marker stored within the same reliable boundary, along with durability/failover evaluation.

### 8.3. A cache is not necessarily authoritative

If Redis is only a cache in front of Inventory in another database, a successful CAS on the cache does not prove the authoritative stock changed. Identify where final business decisions live.

## 9. ETag and revision tokens

Some document databases provide engine-issued revision tokens, such as Azure Cosmos DB for NoSQL with **_etag** and `If-Match` conditions for supported operations.

~~~text
READ Order -> etag = opaque-token-A

REPLACE/PATCH with If-Match = opaque-token-A

If the document has changed:
    precondition fails
~~~

Never treat an ETag as a timestamp or an integer to increment by 1. With transactional batches, logical partitions, and multi-region deployments, verify exact condition scope and consistency guarantees.

## 10. HTTP API: If-Match and precondition errors

A GET:

~~~http
GET /orders/O-100 HTTP/1.1
Authorization: Bearer ...

HTTP/1.1 200 OK
ETag: "order-rev-7"
Content-Type: application/json

{"orderId":"O-100","status":"DRAFT","version":7}
~~~

Client PATCH:

~~~http
PATCH /orders/O-100 HTTP/1.1
Authorization: Bearer ...
If-Match: "order-rev-7"
Content-Type: application/json

{"shippingAddress":"Address B"}
~~~

The server must authenticate permissions, validate the body, translate the token into a database condition, and write only when matched. If `If-Match` no longer matches, **HTTP 412 Precondition Failed** is appropriate. If the API requires the header and the client omits it, **428 Precondition Required** can fit. **409 Conflict** is often reserved for business conflicts per API contract.

### 10.1. Strong/weak ETag

`If-Match` uses strong comparison. Weak ETags prefixed with `W/` are not equivalent strong validators across all operations. If ETags prevent lost updates, issue tokens with appropriate semantics.

### 10.2. Headers are useless if the backend ignores them

If the server accepts `If-Match` yet performs an unconditional PUT, the mechanism is unsafe. The condition must be enforced at the commit boundary.

### 10.3. Scope of an ETag

If the token only changes when one field changes, while a command depends on another field, stale state may go undetected. An ETag must reflect changes relevant to the protected invariant.

## 11. Business state predicates

A version check answers **whether any change was committed since the read**. A state predicate checks **whether the command is still valid right now**.

Example:

~~~text
UPDATE Order
SET status = CONFIRMED,
    version = 8
WHERE id = O-100
  AND version = 7
  AND status = PENDING
~~~

If Order is already CANCELED, the command must not mark it CONFIRMED. Yet a condition like "sufficient stock has been reserved" may belong to a separate Inventory store; confirm it from the authoritative source rather than relying solely on a lagging projection.

### 11.1. Domain validation cannot be detached from commit

~~~text
READ Order
if status == PENDING:
    validateBusinessRules()
    WRITE status = CONFIRMED // No condition: still races.
~~~

After validation finishes, state can change. Critical preconditions must be protected by CAS or a transaction with appropriate isolation.

### 11.2. Conditional delete

A client reads a DRAFT Order at version 7, while someone else just confirmed it. The stale delete command must be rejected:

~~~text
DELETE Order O-100
IF version = 7 AND status = DRAFT
~~~

Cleaning up downstream systems like cache/search/archive still requires its own workflow; CAS at the source only protects deleting the authoritative record.

### 11.3. Conditional create

Creating a username requires verifying the canonical key does not exist yet via a unique index or conditional put. Query-before-insert is insufficient to stop two concurrent requests from creating duplicates.

## 12. Version vs idempotency

If a client successfully creates an Order but the response is lost:

~~~text
POST /orders
Idempotency-Key: req-7281

Attempt 1: creates O-100.
Attempt 2: resends same req-7281.
~~~

**Idempotency** ensures attempt 2 does not create O-101. **Version check** protects against two distinct modification commands operating on the same stale version.

| Risk | Primary mechanism |
|---|---|
| Retrying the same create command | Idempotency key |
| Two writers editing the same document | Version/CAS |
| Unique username | Conditional insert/unique key |
| Non-negative stock | Atomic predicate and reservationId |
| Committing multiple items | Properly scoped transaction |
| Publishing events after commit | Transactional outbox/CDC, idempotent consumer |

### 12.1. Unknown outcome

A request deducting 2 units from stock may have committed while the ACK was lost. If the client reads the new version and deducts 2 more, it has executed the same intent twice. You need a stable `commandId`/`reservationId` and the ability to look up prior outcomes.

### 12.2. Do not blindly retry

Condition failed is not a network failure. Retrying the exact same condition usually keeps failing; re-read state and re-evaluate the command. For timeouts with unknown outcome, retries require idempotency or reconciliation.

## 13. Conflict resolution strategies

### 13.1. Return conflict to the user

Appropriate when automatic merging is error-prone. The UI reloads the latest version, lets the user compare, and submits a fresh update intent.

### 13.2. Bounded retries

A command that is safe to reapply can use:

~~~text
for attempt in 1..MAX_ATTEMPTS:
    current = read()
    candidate = applyCommand(current, command)
    outcome = saveIfVersion(current.version, candidate)
    if outcome == SUCCESS:
        return SUCCESS
    if outcome != VERSION_CONFLICT:
        return handleOtherOutcome(outcome)
    wait with bounded backoff and jitter
return CONFLICT
~~~

Never retry infinitely. Thousands of writers competing on the same version can trigger a **retry storm**.

### 13.3. Merging must preserve invariants

User A changes address while User B changes coupon. Two different fields are not necessarily independent: a coupon can affect shipping fees and order total. A proper merge replays the business command against the new state rather than blindly combining two JSON patches.

### 13.4. Queue or single writer

For extremely hot aggregates, routing commands into a per-key queue or electing a single serializing owner can fit. Trade-offs include latency, backlog, failover, and ordering/idempotency guarantees.

## 14. Edge cases

### 14.1. ABA

~~~text
T0: status = DRAFT
T1: status = REVIEW
T2: status = DRAFT
~~~

An old client checking only `status == DRAFT` fails to detect intermediate changes. When all relevant updates must be noticed, use a version/generation token. Some commands only care about current value and may still be valid; identify the true invariant.

### 14.2. Delete then recreate with the same ID

Order O-100 at version 7 is deleted, and later a new entity reuses O-100 at version 1. Avoid letting stale clients accidentally modify the new entity; avoid reusing IDs or use a `generationId`/tombstone per policy.

### 14.3. Version overflow or type mismatch

Versions stored sometimes as numbers and sometimes as strings can cause wrong comparisons. Pick a sufficiently wide data type, standardize early, and manage migrations.

### 14.4. Background writer skipping version increments

A job updating `status` without bumping `revision` can silently defeat OCC. Every writer affecting the aggregate must follow the version policy or equivalent transaction mechanism.

### 14.5. Stale replicas

A read replica may return version 7 when the primary is already at 8. CAS at the authoritative source still rejects stale writes, but conflict rates rise. Consider read consistency, routing, and read-your-writes when UX demands it.

### 14.6. Multi-region

Two regions independently accepting local CAS and reconciling conflicts asynchronously do not automatically preserve global invariants. For inventory/balances, a single writer, pre-allocated quotas, or coordination may be required.

## 15. Single-item CAS does not protect cross-record invariants

Suppose a hospital requires at least one doctor on call at all times:

~~~text
Doctor A: onCall=true
Doctor B: onCall=true

A reads B is on call -> CAS A to false.
B reads A is on call -> CAS B to false.

Result: A=false, B=false; the rule is violated.
~~~

Each CAS may be valid on its own record; the "at least one on call" invariant spans **two records**. This is an example of **write skew**. You need a transaction with appropriate isolation or a shared aggregate/record holding the rule.

### 15.1. Money transfers

CAS deducting Account A followed by CAS crediting Account B does not automatically make a transfer transactional. A crash between the two steps leaves the process incomplete. You need an appropriate multi-item transaction or a durable stateful workflow/ledger with idempotency and reconciliation.

### 15.2. Uniqueness

Two requests check that `usernameKey` is free and then create two separate User records. Per-User CAS does not protect global uniqueness. There must be a single contention point keyed by canonical username, or an equivalent index/transaction.

### 15.3. External side effects

CAS-ing Order to CONFIRMED does not guarantee external emails or payments execute exactly once. Use a transactional outbox and idempotent workers alongside reconciliation tooling.

## 16. Case study: Order, Inventory, and Payment

~~~mermaid
flowchart LR
    O["Order aggregate"] --> I["Inventory aggregate"]
    O --> P["Payment aggregate"]
    O --> R["OrdersByCustomer read model"]
~~~

- Order owns state transitions/version.
- Inventory owns the invariant against over-reserving stock.
- Payment owns `paymentId`, capture/refund, and gateway state.
- Read model serves queries and may lag; it is not an authoritative decision source.

A saga might include:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RESERVING: ReserveInventory
    RESERVING --> RESERVED: Sufficient SKU held
    RESERVING --> CANCELING: Out of stock
    RESERVED --> PAYING: RequestPayment
    PAYING --> CONFIRMED: Payment confirmed
    PAYING --> CANCELING: Payment failed
    CANCELING --> CANCELED: Release/compensate
    CONFIRMED --> [*]
    CANCELED --> [*]
~~~

If `InventoryReserved` arrives late after Order is CANCELED, Order's conditional state transition must reject moving to RESERVED. The workflow must release the reservation idempotently.

**Reservation TTL does not automatically restore stock or refund money.** You need timeout handlers, durable state, and reconciliation.

## 17. Partition keys and contention

Common keys:

~~~text
Order:    (tenantId, orderId)
Stock:    (warehouseId, sku)
Username: (tenantId, canonicalUsername)
~~~

### 17.1. Hot keys

A flash-sale SKU can receive thousands of CAS writes/second, causing conflicts and retries. Options to evaluate:

- Direct atomic conditional decrement.
- Per-SKU queuing/rate limiting.
- Bounded retries with exponential backoff and jitter.
- Pre-allocating quotas across shards while ensuring total quota never exceeds stock.
- Waiting rooms if peak load must be throttled.

Simply splitting inventory records into random shards does not automatically protect total quantity.

### 17.2. Partitioning by tenant

Putting all Orders into a single `tenantId` partition can turn a large tenant into a hot partition. A composite key `tenantId + orderId` may better fit per-Order access, while customer order histories need separate indexes/read models.

### 17.3. Hotspots vs total capacity

A cluster may have plenty of spare CPU while one continuously updated aggregate becomes a bottleneck due to contention. Monitor conflicts, retries, and p99 **per key or key group**, not only node count.

## 18. Java example: repositories must truly perform CAS

A simple interface:

~~~java
public record OrderKey(String tenantId, String orderId) {}

public record Order(
    OrderKey key,
    long version,
    String status,
    String address
) {}

public sealed interface SaveResult
    permits SaveResult.Saved, SaveResult.Conflict,
            SaveResult.NotFound {

    record Saved(Order order) implements SaveResult {}
    record Conflict() implements SaveResult {}
    record NotFound() implements SaveResult {}
}

public interface OrderRepository {
    Order findById(OrderKey key);

    // Implementation must use an atomic conditional write.
    SaveResult saveIfVersion(
        OrderKey key,
        long expectedVersion,
        Order newState
    );
}
~~~

A flawed implementation:

~~~java
if (repository.findById(key).version() == expectedVersion) {
    repository.saveWithoutCondition(candidate);
}
~~~

A race remains between read and write. The repository must translate `expectedVersion` into a genuine database condition or protect it with a transaction under proper isolation.

### 18.1. Service using OCC

~~~java
public final class ChangeAddressService {
    private final OrderRepository repository;

    public ChangeAddressService(OrderRepository repository) {
        this.repository = repository;
    }

    public SaveResult changeAddress(
        OrderKey key,
        long expectedVersion,
        String newAddress
    ) {
        Order current = repository.findById(key);
        if (current == null) {
            return new SaveResult.NotFound();
        }

        if (!"DRAFT".equals(current.status())
                || current.version() != expectedVersion) {
            return new SaveResult.Conflict();
        }

        Order candidate = new Order(
            key,
            expectedVersion + 1,
            current.status(),
            newAddress
        );

        return repository.saveIfVersion(
            key, expectedVersion, candidate
        );
    }
}
~~~

This is a minimal illustration, not a full production service. Service-level checks help classify early, but only the repository's CAS operation closes the race. If a background writer modifies `status` without bumping `version`, add a `status` condition or unify the version policy.

## 19. PUT, PATCH, upsert, and delete

| Operation | Risk | Safeguard |
|---|---|---|
| PUT/replace document | Overwriting another writer's changes | Version/If-Match |
| PATCH a few fields | Logic may rely on stale state | Predicate/expectedVersion |
| Increment/decrement | Retries apply twice | Atomic update + idempotency |
| Create-if-absent | Two requests create same key | Unique/conditional create |
| Upsert | Wrong version filter creates unintended record | Separate create/update |
| DELETE | Stale client deletes modified record | Conditional delete |

### 19.1. Delete then resurrect

An old replayed CDC event or unconditional upsert can recreate a deleted document. You need deletion state/tombstones, revision/generation policies, or another authoritative mechanism to block stale events.

### 19.2. Multi-tenancy and access control

Conditions must use `tenantId` from the authenticated context, never trusting client-supplied `tenantId`. Do not leak information about another tenant's records via stale-version error messages.

## 20. Concurrency testing

| Test case | Expected result |
|---|---|
| Two writers with `expectedVersion=7` | Under whole-aggregate OCC, only one commits |
| Stock=5, two requests reserve 4 and 3 | Never over-reserve |
| Retry with same `reservationId` | Never deduct twice |
| Concurrent UPDATE and DELETE | Stale request does not delete newer version |
| Read stale replica version | Source CAS does not overwrite newer state |
| Timeout after commit | Same command never executes twice |
| Background writer changes state | Version or condition reflects change |
| Delete then recreate same ID | Old token cannot wrongly edit new generation |
| Write same aggregate from two regions | Invariants verified per topology |
| Thousands of CAS calls on one key | Backoff/rate limit prevents retry storms |

### 20.1. Two-writer barrier test

~~~text
1. Create Order version 7.
2. Both workers read version 7.
3. Use a barrier so both save operations execute concurrently.
4. Verify only one operation succeeds.
5. Read the authoritative source to verify version and state.
~~~

Checking only the response is not enough; verify the **final state**.

### 20.2. Unknown-outcome test

Simulate the server committing while the ACK is lost. A client retrying with the same `commandId` must receive the corresponding logical outcome or be reconciled without triggering a second business effect.

## 21. Observability and operations

| Metric | Meaning |
|---|---|
| Conditional write success rate | Ratio of conditions succeeding |
| Version conflict rate | Contention level per aggregate |
| Business predicate failures | Commands legitimately rejected due to state/stock |
| CAS/LWT p95/p99 latency | Cost of conditional updates |
| Retry count and backoff | Detect retry storms |
| Hot key/partition throughput | Identify isolated bottlenecks |
| Unknown-outcome commands | Requests requiring reconciliation |
| Duplicate commands prevented | Idempotency effectiveness |
| Invariant mismatch | Data corruption after incidents |
| Stale-read conflict rate | Impact of lagging replicas |

Classify condition failures into **VERSION_STALE**, **INVALID_STATE_TRANSITION**, **INSUFFICIENT_STOCK**, **DUPLICATE_KEY**, and others. They carry different meanings and should not share the same retry policy.

## 22. Common misconceptions

### "Reading version in Java before writing is enough"

No. If two commands are separate, another writer can interleave between them.

### "Atomic document updates prevent all lost updates"

No. Atomicity does not substitute for guarding against writers using stale snapshots.

### "Using updatedAt as a version is always safe"

Clock resolution and synchronization are not inherently precise or monotonic enough.

### "Checking status alone proves the record wasn't modified"

ABA and edits to other fields can invalidate that assumption.

### "Conflict is an error; just retry until it succeeds"

Conflicts can be valid business outcomes. Infinite retries cause load and can corrupt intent.

### "CAS guarantees a retried decrement won't deduct twice"

No. Retrying the same business intent still requires idempotency.

### "CAS on Order protects Inventory and Payment too"

No. Evaluate invariant scope and transactions for each authoritative source.

### "LWT is always as cheap as normal writes"

LWT typically carries extra coordination cost, especially on hot partitions.

### "Enabling upsert on every update is always convenient"

Upsert combined with a version filter can unexpectedly create new records.

### "Having If-Match automatically makes the backend safe"

Not unless the server pushes the condition down to the DB.

### "Local CAS in every region creates global consistency"

Not by default. Inspect replication and conflict resolution rules.

### "Splitting versions per field is always better"

If fields share an invariant, splitting versions can break required guarantees.

## 23. Conditional update design workflow

1. **Identify invariants** that must be protected.
2. **Choose the authoritative owner** and key.
3. **Choose conditions**: `expectedVersion`, `status`, `available`, or combinations.
4. **Choose DB operations** ensuring atomic check-and-write.
5. **Design a version policy** across all writers, including background jobs.
6. **Add idempotency** if the same command may be resent.
7. **Classify outcomes**: success, conflict, missing, timeout, validation.
8. **Choose a conflict strategy**: refresh, merge, bounded retry.
9. **Evaluate cross-record/region scope** to pick transactions or workflows.
10. **Test concurrency/failures** and monitor metrics.

Sample decision record:

~~~text
Use case: Change shipping address
Aggregate: Order
Key: (tenantId, orderId)
Precondition: status = DRAFT
Concurrency token: version
Atomic operation: update document if version and status match
Version policy: increment on each relevant commit
Conflict: return precondition failure; client refreshes
Idempotency: separate for external effects
Consistency: write at source of truth; stale reads may conflict
Monitoring: conflict rate, retry count, p99 latency
~~~

## 24. Practice exercises

### Exercise 1 — Two people editing one order

Order version 7 has address A and an empty coupon. Person A changes address to B, Person B applies coupon SALE, and both read version 7. Describe the lost update, CAS, and how to handle the conflict without losing data.

### Exercise 2 — Reserving inventory

Stock has 5 units, and two requests want to reserve 4 and 3. Write an atomic predicate, add `reservationId`, and describe reconciliation after a timeout.

### Exercise 3 — ABA

A record transitions DRAFT -> REVIEW -> DRAFT. Why might an old client checking only DRAFT miss the change? When is a version/generation token needed?

### Exercise 4 — MongoDB

Write `updateOne` with a filter including ID, tenant, `version=10`, and `status=DRAFT`; update the address and increment version. Explain `matchedCount=0` and the risks of upsert.

### Exercise 5 — DynamoDB

Design `ConditionExpression` and `UpdateExpression` to decrement stock when sufficient. How do you ensure retrying the same `reservationId` does not deduct twice?

### Exercise 6 — Cassandra LWT

Two writers try to transition Order version 4 to CONFIRMED and CANCELED. Write the CQL `IF version=4`, describe the contention outcome, and discuss LWT trade-offs.

### Exercise 7 — HTTP If-Match

GET returns ETag `rev-17`, and PATCH sends `If-Match: rev-17` while the source is already at `rev-18`. Choose the HTTP response, describe backend CAS, and distinguish missing `If-Match` from a stale token.

### Exercise 8 — Write skew

Two doctors are on call, and policy requires at least one doctor on call. Both requests turn off their shift after reading the other's status. Explain why per-doctor CAS is insufficient and propose a safeguard.

### Exercise 9 — Multi-region

Two regions accept inventory reservations concurrently while replication lags. Analyze the risks of local CAS and compare single-writer vs regional quotas.

### Exercise 10 — Retry storm

1,000 requests contend for a single stock item; many CAS attempts fail and retry immediately, while some requests time out after commit. Design bounded retries, idempotency, metrics, and a queuing approach.

---

**Conclusion:** Conditional updates turn a client's expectation into **a precondition that must still hold at commit time**. Version checks detect writes from stale state and reduce lost-update risk; business predicates protect states and stock within authoritative boundaries. Yet CAS does not replace idempotency, multi-item transactions, multi-aggregate workflows, or access control. To get NoSQL CRUD right in distributed settings, determine **where invariants live, which conditions are checked atomically, how conflicts and timeouts are handled, and what concurrency tests prove the system behaves correctly**.
